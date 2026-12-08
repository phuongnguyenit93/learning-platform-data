# MMU, Paging, and Address Translation via Page Tables

## 1. Why is address translation needed?

A program typically accesses memory using addresses that it sees within its own address space. However, the actual data and instructions reside in RAM at physical locations managed by the operating system and hardware. If every program had to know the physical location of every memory region itself, running multiple programs concurrently, relocating programs in RAM, and protecting memory regions between processes would be very difficult.

**Virtual memory** gives each process its own address space. The CPU generates virtual addresses when executing instructions; the memory management hardware translates those addresses into physical addresses before accessing RAM. This mechanism allows processes to use the same virtual address while mapping to different physical regions, and allows a virtual region to map to physical pages at any suitable location.

The hardware component that performs address translation is the **MMU** (Memory Management Unit). The MMU uses data structures set up by the operating system, primarily the **page table**, and typically has a dedicated cache called the **TLB** (Translation Lookaside Buffer) to speed up translation.

In Computer Science System Foundations, the MMU and paging connect knowledge of binary addresses, the CPU, registers, RAM, and the operating system. Understanding the path of an address from the CPU through the TLB and page table makes it possible to explain why TLB misses, page faults, and memory access errors occur, as well as the performance costs of working with virtual memory.

## 2. Virtual addresses and physical addresses

A **virtual address** (VA) is an address used by machine instructions and programs within a process's address space. A **physical address** (PA) is an address used by the memory system to access RAM after translation.

For example, two processes can both access virtual address `0x00401000`. For process A, this address may map to physical page frame 20; for process B, it may map to physical page frame 900. Each process has its own page table, so the same VA does not necessarily point to the same RAM region.

A virtual address is not a fixed RAM location. It is the name of a location in an address space that the MMU interprets according to the active page table. The operating system manages these mappings when creating a process, allocating memory regions, loading programs, mapping files, or reclaiming resources.

### 2.1. Private address spaces

A process's virtual address space typically contains regions such as:

- Program code and mapped libraries.
- Global data and static data regions.
- Heap, typically used for dynamic allocation.
- Thread stacks.
- File-mapped regions or shared memory regions.
- Regions reserved for the operating system kernel, if the architecture and configuration allow them to appear in the same address space.

These regions represent a logical organization. They do not have to lie contiguously in physical RAM. A contiguous virtual region can map to multiple scattered physical page frames; some pages may not be loaded into RAM until the program accesses them.

Private address spaces isolate processes. An ordinary process cannot arbitrarily read or write another process's memory, because page tables and access permissions are controlled by the operating system. Shared memory can still be created when the operating system intentionally maps the same physical pages into the virtual spaces of multiple processes.

## 3. Paging and page frames

**Paging** divides the virtual address space into fixed-size blocks called **pages**. Physical RAM is also divided into blocks of the same size called **page frames** (or *frames*).

When a virtual page is mapped into RAM, the page table stores the corresponding physical page frame information. Because pages and page frames have the same size, the MMU can preserve the offset portion within the page during address translation.

A common page size is 4 KiB on many architectures, though architectures may support larger sizes such as 2 MiB or 1 GiB. The exact size and how pages are selected depend on the ISA, MMU, operating system, and hardware configuration.

### 3.1. Splitting an address into page number and offset

With 4 KiB pages:

~~~text
4 KiB = 4096 bytes = 2^12 bytes
~~~

Therefore, the low 12 bits of an address form the **page offset**. The remaining bits form the **virtual page number** (VPN).

~~~text
Virtual address
+--------------------------+----------------+
| Virtual page number (VPN)| Page offset    |
+--------------------------+----------------+
| Upper address bits       | Low 12 bits    |
+--------------------------+----------------+
~~~

When translation succeeds, the MMU replaces the VPN with the physical frame number (PFN), while the page offset remains unchanged:

~~~text
Physical address
+--------------------------+----------------+
| Frame number (PFN)       | Page offset    |
+--------------------------+----------------+
| Frame location in RAM    | Low 12 bits    |
+--------------------------+----------------+
~~~

With a power-of-two page size, this split corresponds to dividing the address by the page size to get the VPN and taking the remainder as the offset.

### 3.2. Address translation example

Suppose the system uses 4 KiB pages and the page table maps:

~~~text
VPN 0x12345  ->  PFN 0x00ABC
~~~

The CPU generates the virtual address:

~~~text
VA = 0x12345ABC
~~~

We split the address:

- VPN = `0x12345` (upper bits).
- Offset = `0xABC` (low 12 bits).

The MMU looks up the page table and finds PFN `0x00ABC`. The physical address is:

~~~text
PA = PFN × 4096 + offset
   = 0x00ABC000 + 0xABC
   = 0x00ABCABC
~~~

The offset is preserved because the byte's position within the page does not change when the virtual page is placed in a physical frame. The part that changes is the virtual page number being replaced by the frame number.

## 4. Page tables

A **page table** is a data structure that maps virtual page numbers to physical frame numbers and stores access control attributes. The operating system creates and updates page tables; the MMU reads page tables when it needs to translate an address not yet cached in the TLB.

A page table entry is called a **PTE** (Page Table Entry). Depending on the architecture, a PTE may contain:

- The physical frame number or corresponding mapping information.
- Valid/present bit.
- Read, write, and execute permissions (R/W/X).
- User or supervisor mode access permissions.
- Accessed/referenced bit indicating the page has been accessed.
- Dirty bit indicating the page has been written.
- Cache, sharing, or other architectural attributes.

Not all architectures use the same PTE format or the same bit names. Some fields may be updated by hardware and some managed by the operating system; exact meanings follow the specific architecture.

The MMU also needs to know the location of the root page table for the current address space. The CPU usually has an architectural register holding the address or locator of this root structure; the operating system updates it when switching address spaces. For example, x86 uses the CR3 register, while RISC-V uses the satp register. Names and encodings depend on the ISA.

### 4.1. PTE and access permissions

Suppose a PTE describes:

~~~text
PFN = 0x00ABC
Present = 1
Read = 1
Write = 0
Execute = 1
User = 1
~~~

This page is present in memory and can be read and executed in user mode, but cannot be written under this assumed configuration. If the program tries to write to the page, the MMU detects a permission violation and raises an exception to the CPU. The operating system can handle the exception, such as reporting a memory protection error to the process.

Access permissions can vary by region. Code pages are typically permitted to be read and executed but not written; data pages may be read and written but not executed. Proper permission settings help prevent unintended code modification or execution of data.

### 4.2. Non-present pages

A PTE marked not present in RAM does not necessarily mean the address was never allocated. The operating system may mark a page as logically valid in the virtual address space while not currently resident in RAM. When a process accesses it, the MMU raises a page fault so the operating system can decide whether to load the page from a file, bring it in from swap space, allocate a new page, or deny access.

Conversely, an address not belonging to any valid virtual region of the process can lead to an invalid memory access error. Operating systems typically distinguish between a valid-but-non-resident page and an unpermitted address.

## 5. How does the MMU translate addresses?

The MMU sits on the CPU's memory access path. At a high level, virtual address translation via paging proceeds as follows:

1. The CPU generates a virtual address when executing a load, store, or instruction fetch.
2. The MMU splits the address into VPN and offset.
3. The MMU looks up the TLB for a cached translation.
4. On a TLB hit, the MMU retrieves the PFN and corresponding permissions, then combines the PFN with the offset to form the physical address.
5. On a TLB miss, the hardware performs a page-table walk to read the page table levels in memory.
6. If a valid mapping and appropriate permissions are found, the translation is loaded into the TLB and the memory access proceeds.
7. If there is no valid mapping or permissions do not allow the operation, the CPU receives an exception such as a page fault or protection fault for the operating system to handle.

~~~mermaid
flowchart TD
    A["CPU generates virtual address"] --> B["MMU splits VPN and offset"]
    B --> C{"TLB hit?"}
    C -->|Yes| D["Get PFN and permissions from TLB"]
    C -->|No| E["Page-table walk"]
    E --> F{"Valid mapping and sufficient permissions?"}
    F -->|Yes| G["Update TLB"]
    G --> D
    F -->|No| H["Raise exception"]
    H --> I["OS handles page fault"]
    D --> J["Combine PFN with offset"]
    J --> K["Access physical address"]
    I --> L["Resume or report error to process"]
~~~

This is a conceptual model. Implementation details can vary across architectures; for example, some systems have a hardware page walker, and some architectures support multiple page types or multiple stages of address translation.

## 6. TLB: a cache for address translations

If the CPU had to read page tables in RAM for every memory access, address translation overhead would be huge. The **TLB** is a small, fast cache storing recent virtual address translations along with associated attributes. The TLB reduces how often a page-table walk must be performed.

### 6.1. TLB hit and TLB miss

- A **TLB hit** occurs when the required translation is already in the TLB. The MMU can quickly obtain the PFN and access permissions.
- A **TLB miss** occurs when the translation is not found in the TLB. The hardware or architectural mechanism must look up the page table to find the translation.

A TLB miss is not the same as a page fault. If the page table has a valid mapping and appropriate permissions, the page-table walk succeeds, the translation is loaded into the TLB, and the instruction continues. A page fault occurs when translation or permission checking detects a condition requiring operating system handling.

TLBs are often organized into one or more levels, may be separated for instructions and data, or have shared structures. Details depend on the CPU.

### 6.2. Why is the TLB effective?

Programs typically exhibit **locality**: over a period of time, they repeatedly access a small set of pages. For example, a loop iterating over an array may continuously access many elements residing within the same few pages. While the corresponding translations remain in the TLB, most accesses avoid page-table walks.

TLB effectiveness depends on TLB size, page size, the number of active processes, memory access patterns, and how the CPU manages contexts. A program performing random accesses across a large set of pages may incur more TLB misses than a program with good locality.

### 6.3. ASID/PCID and context switches

When switching from one process to another, the operating system may change the root page table used by the MMU. If the TLB only stores VPNs without distinguishing address spaces, translations from the old process could be mistakenly used for the new process.

Some architectures support **ASID** (Address Space Identifier) or **PCID** (Process-Context Identifier) to tag translations in the TLB with an address space identifier. This allows translations belonging to different processes to coexist while remaining distinguishable. Without an appropriate tagging mechanism, the operating system needs to invalidate (flush) relevant TLB entries when changing page tables or contexts.

When the operating system modifies page mappings, it must also ensure stale translations are no longer used on CPUs. On multi-core systems, this may require a TLB shootdown mechanism to ask other cores to invalidate relevant TLB entries.

## 7. Multi-level page tables

If a flat page table were used for the entire virtual address space, the table could be enormous even when a process only uses a few small regions. A **multi-level page table** splits the lookup into multiple steps. Each level holds pointers to tables at the next level; only the needed branches have to be created.

Illustrative example of a hypothetical architecture using 32-bit virtual addresses and 4 KiB pages:

- The low 12 bits are the page offset.
- The remaining 20 bits are the VPN.
- The VPN is split into two indices of 10 bits each.
- Each table level has 1024 entries; if each entry is 4 bytes, one table occupies 4096 bytes, exactly one page.

~~~text
32-bit virtual address
+------------------+------------------+----------------+
| Level 1 index    | Level 2 index    | Page offset    |
| 10 bits          | 10 bits          | 12 bits        |
+------------------+------------------+----------------+
~~~

The MMU uses the level 1 index to select an entry in the root table. That entry leads to a level 2 table. The MMU uses the level 2 index to select the PTE, obtain the PFN, and combine it with the offset.

With VA `0x12345ABC` from the earlier example:

- VPN is `0x12345`.
- Level 1 index is `0x48`.
- Level 2 index is `0x345`.
- Offset is `0xABC`.

~~~mermaid
flowchart TD
    A["Root page table register"] --> B["Level 1 table"]
    B -->|Level 1 index| C["Level 2 table pointer"]
    C --> D["Level 2 table"]
    D -->|Level 2 index| E["PTE: PFN and permissions"]
    E --> F["Combine PFN with page offset"]
    F --> G["Physical address"]
~~~

The 10-10-12 example only illustrates how address fields are split; it is not a universal layout for all CPUs. 64-bit architectures typically have more page table levels, implemented virtual address widths may be smaller than register widths, and the exact bit split depends on the ISA and MMU configuration.

### 7.1. Trade-offs of multi-level page tables

Multi-level tables save memory when the address space is sparse because child tables are created only when needed. However, a page-table walk may have to read multiple table levels, increasing the number of memory accesses on a TLB miss. The TLB mitigates this cost by caching recently used translations.

Some systems use inverted page tables, hash tables, or other structures to manage mappings. This lesson focuses on the common multi-level page table model, though the general principle remains that the MMU needs a structure mapping virtual addresses to physical addresses along with access permissions.

## 8. Page faults and the role of the operating system

A **page fault** is an exception raised when the CPU/MMU cannot complete a page access under the current mapping and permissions. When this happens, the CPU transfers control to the operating system's exception handler. The operating system inspects the faulting address, access type (read, write, or execute), memory region state, and PTE information to decide the next step.

Some common scenarios:

| Scenario | Possible behavior |
|---|---|
| Page belongs to a valid virtual region but is not loaded in RAM | OS allocates a frame or loads data from file/swap, updates the PTE, and allows execution to continue |
| First access to a demand-zero allocated region | OS allocates a new page and initializes contents according to the region's rules |
| Page is in RAM but operation violates permissions | OS denies the operation and may send a signal/error to the process |
| Address does not belong to any valid virtual region | OS typically reports a memory access error to the process |
| Copy-on-write page is written for the first time | OS creates a private copy, updates the mapping, and resumes the write instruction |

A page fault is not always a program bug. Demand paging and copy-on-write intentionally rely on page faults to allocate or split pages at the right moment. However, accessing an invalid address or violating permissions is typically an error that must be reported to the application.

### 8.1. Page fault handling cycle

A typical handling flow:

1. The CPU issues a virtual address access and the MMU detects that the page is not present or permissions are insufficient.
2. The CPU saves necessary state and transfers to the operating system's exception handler.
3. The operating system determines whether the address belongs to a valid memory region and identifies the fault cause.
4. If resolvable, the operating system finds or allocates a page frame, loads data if needed, and updates the page table.
5. The operating system invalidates stale TLB translations when necessary.
6. The faulting instruction is resumed; if it cannot be resolved, the operating system reports an error to the process.

If a page must be loaded from a storage device, latency can be orders of magnitude greater than accessing RAM. A program causing continuous page faults can suffer severe performance degradation.

## 9. Access permissions, protection, and memory sharing

Page tables do not merely translate addresses; they are also a memory protection mechanism. The MMU checks PTE permissions before allowing an operation:

- **Read**: read data from the page.
- **Write**: modify the page contents.
- **Execute**: fetch instructions from the page for execution.
- **User/Supervisor**: restrict which privilege mode may access it.

These mechanisms help prevent user programs from writing to kernel memory or executing data on pages marked non-executable. Operating systems combine them with other protection mechanisms to isolate processes.

### 9.1. Copy-on-write

When creating a child process with a mechanism such as `fork()` on Unix, the operating system can have the parent and child initially reference the same physical pages while marking appropriate pages as read-only. When one side attempts to write, a page fault occurs; the operating system creates a copy of the page for the writer, updates its page table, and resumes the operation. This mechanism is called **copy-on-write (COW)**.

COW avoids copying the entire memory region immediately upon process creation, because many pages may never be modified. It saves time and memory in suitable cases, but requires proper updates to permissions, mappings, and the TLB.

### 9.2. Shared memory

The operating system can map the same physical page frame into the address spaces of multiple processes. Each process may see that page at a different virtual address, yet the virtual addresses point to the same physical data.

Shared memory enables fast data exchange between processes, but requires synchronization primitives such as mutexes, semaphores, or atomic operations if multiple parties access it concurrently with writes. The MMU provides mapping and access permissions; it does not resolve application-level data races by itself.

## 10. Large pages and performance impact

Beyond base pages, some architectures support **huge pages** or **large pages**, meaning pages of larger sizes. For example, a system may support 2 MiB or 1 GiB pages alongside 4 KiB pages, depending on the architecture and mode.

Large pages can:

- Reduce the number of PTEs needed to manage the same amount of memory.
- Increase the amount of memory covered by one TLB entry, reducing TLB misses in suitable workloads.
- Reduce the number of lookup levels or steps in some configurations.

In return, large pages can waste RAM when an application uses only a small portion of a page, make flexible allocation and reclamation harder, or cause physical memory fragmentation. Thus, huge pages are useful for certain large workloads with good locality, but are not optimal for every program.

Virtual memory performance depends on many factors: TLB hit rate, number of page table levels, CPU caches, locality, page size, page fault count, and whether the system must read data from storage. A TLB miss typically adds page-table lookup work; a page fault requiring data from an SSD/HDD can be far more expensive.

## 11. Synthesis example: reading an array element

Suppose a process has an array in the heap. The CPU executes an instruction to read the `i`-th element. The compiler computes the element's virtual address from a base address and offset. The MMU receives that virtual address, splits the VPN and offset, and looks up the TLB.

On a TLB hit, the MMU obtains the PFN and read permission, and combines the PFN with the offset to form the physical address. Cache or RAM returns the data to the CPU. On a TLB miss, the MMU consults the page table; if the PTE is valid, the translation is placed in the TLB. If the page is not yet present, a page fault occurs and the operating system can load the page containing that element into RAM.

~~~mermaid
sequenceDiagram
    participant P as Program
    participant C as CPU
    participant M as MMU / TLB
    participant O as Operating System
    participant R as RAM
    P->>C: Read array element at VA
    C->>M: Request VA translation
    M->>M: Look up TLB; if miss, walk page table
    alt Valid mapping
        M->>R: Access physical address
        R-->>C: Return data
    else Page not present
        M->>O: Page fault
        O->>R: Allocate/load frame and update PTE
        O-->>C: Resume instruction
        C->>M: Retry VA translation
        M->>R: Access physical address
        R-->>C: Return data
    end
~~~

This example shows that a simple language-level read can involve multiple hardware and operating system steps. When both data and translation are already in cache/TLB, accesses are fast; when a TLB miss or page fault occurs, cost increases.

## 12. Common misconceptions

| Statement | Accurate understanding |
|---|---|
| A virtual address is a RAM address | Virtual addresses are translated by the MMU via page tables before accessing physical memory |
| Every process has a contiguous region of RAM | A virtual space can map to scattered physical frames |
| A TLB miss means a page fault | A TLB miss only means the translation is not in the TLB; a page-table walk may find a valid mapping |
| A page fault is always a program error | Demand paging and copy-on-write use page faults as a normal mechanism |
| Page tables only store physical frame numbers | PTEs also contain present bits, access permissions, and other attributes |
| Virtual pages and physical frames have different sizes | In ordinary paging, corresponding pages and frames have the same size |
| Only one TLB entry on one core needs clearing when changing a mapping | Multi-core systems must ensure stale translations on all relevant cores are invalidated |
| Larger pages are always faster | Larger pages reduce TLB pressure in some workloads but can increase waste and fragmentation |

## 13. Self-check

1. What does the MMU do, and which component manages the page table?
2. With 4 KiB pages, how many low bits of an address form the page offset? Why?
3. If VA is `0x12345ABC` and the PTE maps VPN `0x12345` to PFN `0x00ABC`, what is the PA?
4. How does a TLB miss differ from a page fault?
5. Why do multi-level page tables save memory for sparse address spaces?
6. When can a page fault be handled normally, and when does it become a process error?
7. How do ASID/PCID help during context switches?
8. What are the benefits and trade-offs of huge pages?

**Answer hints:** The MMU translates VA to PA and checks permissions, while the OS creates/manages page tables; a 4 KiB page has `2^12` bytes so it needs 12 offset bits; PA in the example is `0x00ABCABC`; a TLB miss leads to a page-table lookup whereas a page fault is an exception when a mapping or permission cannot be satisfied; multi-level tables only need to create branches in use; demand paging and COW can resolve page faults, whereas invalid addresses or permission violations generally raise errors; ASID/PCID distinguish translations belonging to each address space; huge pages increase TLB reach but can cause waste and fragmentation.

## 14. Conclusion

The MMU translates virtual addresses into physical addresses using information in page tables. Paging splits addresses into a VPN and an offset; PTEs map VPNs to PFNs and store access permissions; multi-level page tables allow managing large address spaces without a huge flat table. The TLB caches recent translations to speed up lookups, while page faults return control to the operating system when a page is not present or an access violates rules. Understanding the relationships among these components explains process isolation, memory sharing, and how virtual memory affects system performance.
