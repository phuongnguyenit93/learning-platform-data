# Virtual Addresses, Physical Addresses, and the Purpose of Address Spaces

When a program reads a variable or calls a function, the CPU needs to know where the data or machine instructions reside in memory. However, programs typically work with **virtual addresses**, while memory hardware accesses RAM through **physical addresses**. The CPU's memory management unit, working together with the operating system, translates between these two types of addresses.

That mechanism creates a **virtual address space** for each process. It gives a program a private, well-organized memory model that is protected from other processes. As a result, multiple programs can run concurrently even when they use the exact same virtual address values.

This lesson belongs to the **Virtual Memory** chapter in the computer science system foundations track. The focus is on distinguishing virtual addresses from physical addresses, understanding how paging maps addresses, and explaining why the operating system needs a separate address space for each process.

## 1. What is a memory address?

An address is a value used to identify a location within an address space. In modern computer systems, memory is typically **byte-addressable**: each address points to one byte. A multi-byte variable occupies a contiguous range of addresses in the program's representation.

For example, if a data region starts at address 0x1000 and is 4 bytes long, the bytes of that region may reside at 0x1000, 0x1001, 0x1002, and 0x1003.

An address must be understood together with the **address space** it belongs to. The value 0x1000 by itself does not tell you which physical location in RAM that byte resides in. It could be:

- A virtual address used by a process's instruction.
- A physical address after hardware address translation.
- An address in another address space, such as a device address space or another process's address space.

Therefore, you should not treat every address number seen in a debugger, pointer, or hardware manual as the same kind of address.

## 2. Virtual addresses and physical addresses

A **virtual address** is an address that code running inside a virtual address space uses to access memory. A pointer in a typical program holds a virtual address value. The CPU generates this address when performing operations such as reading a variable, writing an array element, or fetching the next instruction.

A **physical address** is an address in the physical address space that hardware uses to identify the access target at the memory layer. For normal RAM accesses, a physical address identifies a location in main memory. Some physical address ranges may also be reserved for devices or memory-mapped I/O register regions, depending on the architecture and platform.

| Criterion | Virtual address | Physical address |
|---|---|---|
| Who typically uses it? | Process code, compiler, runtime, and operating system | Memory hardware and system components that need physical addresses |
| Scope | Belongs to a specific virtual address space | Belongs to the system's physical address space |
| How it is mapped | Translated through memory mapping structures and the MMU | Identifies the target location after translation |
| Can values overlap across processes? | Yes; the same value can have different meanings in each process | A physical address at a given moment identifies one location in physical space |
| Does a program need to know it directly? | Yes, through pointers and addresses in its own space | Usually not needed in ordinary applications |

A program can use virtual address 0x400000 without needing to know which physical page frame the corresponding data resides in. The operating system and hardware handle the mapping.

## 3. A process's virtual address space

A **virtual address space** is the set of virtual addresses that a process can use according to the CPU architecture and operating system configuration. It creates a private memory model for the process. Address regions may be mapped to RAM, to file contents, to shared regions, to devices, or remain unmapped.

A typical process layout contains regions with different purposes:

- **Code region (*text/code*):** contains the program's machine code; typically mapped with read and execute permissions.
- **Data region (*data* and *BSS*):** contains global and static variables. `data` typically holds nonzero-initialized data; `BSS` is for data initialized to zero according to the program format's convention.
- **Heap:** the dynamic allocation region, such as memory requested via `malloc` in C or the corresponding allocation mechanism in a runtime.
- **Memory mappings:** may contain shared libraries, memory-mapped files, or allocated anonymous regions.
- **Stack:** contains function call frames, local variables, and information supporting program control flow. Each thread typically has its own stack.

The diagram below only illustrates the conceptual regions. Exact positions, growth directions, gaps, and layout depend on the operating system, architecture, loader, and security mechanisms such as ASLR.

~~~mermaid
flowchart TB
    TOP["Higher virtual addresses"]
    STACK["Thread stack"]
    GAP["Unmapped gap / guard region"]
    MAP["Shared libraries and memory mappings"]
    HEAP["Heap"]
    DATA["Data and BSS"]
    TEXT["Code (text)"]
    BOTTOM["Lower virtual addresses"]
    TOP --> STACK --> GAP --> MAP --> HEAP --> DATA --> TEXT --> BOTTOM
~~~

Not every address in the virtual space can be accessed. A process is only allowed to use regions that are validly mapped and satisfy protection conditions. Accessing an unmapped region or accessing with invalid permissions can trigger a **page fault** and ultimately lead to a program error if the operating system cannot handle it validly.

## 4. Why are separate address spaces needed?

Virtual address spaces provide several important benefits.

### Process isolation and protection

Each process has its own memory mappings and access permissions. An ordinary process cannot arbitrarily read or write another process's private data simply by guessing an address. The MMU checks mappings and access permissions before allowing a memory operation to complete.

For example, if process A and process B both have a pointer with value 0x700000, that does not mean they are accessing the same physical byte. Each process can have a different page table, so that virtual address can map to two different physical page frames. Read, write, and execute permissions can also differ.

### Hiding RAM layout and supporting relocation

A program can be loaded at different physical locations while still using the same virtual address layout. The operating system changes the mapping to link virtual addresses to where the data actually resides. Programs do not need to compute the RAM location of each variable themselves.

This also lets the operating system place non-contiguous physical pages while presenting a contiguous virtual address region to the process.

### Supporting shared memory

Two or more processes can map different virtual addresses to the same physical page. This is used for shared libraries, inter-process shared memory regions, and certain optimizations during process creation.

With *copy-on-write* (COW), processes can initially reference a shared read-only page together. When one process needs to write, the operating system creates a private copy when needed and updates the mapping. Thus, the system avoids copying data upfront when no modifications have occurred.

### Flexible allocation and supporting memory larger than active RAM

An address space can be large and sparse: only part of the address regions are mapped or resident in RAM at any given time. The operating system can load pages on demand, reclaim infrequently used pages, or use files to back page contents. This is part of virtual memory and **demand paging**.

That **does not mean** a computer can access infinite memory or that every byte in the virtual space resides in RAM. Usable capacity is limited by the architecture, operating system configuration, storage resources, and allocation policies.

## 5. Paging: splitting an address into page number and offset

A common implementation of virtual memory is **paging**. The virtual address space is divided into fixed-size blocks called **pages**. Physical memory is divided into blocks of the same size called **page frames** (or *frames*).

Virtual pages and page frames have the same size, so a page can be mapped to a physical page frame. Pages of the same process do not have to reside in contiguous frames.

A virtual address is split into two parts:

\[
\text{VA}=(\text{VPN},\text{offset})
\]

Where:

- **VPN** (*virtual page number*): the virtual page number.
- **Offset**: the byte offset within the page.

When a page has size \(2^k\) bytes, the offset occupies the low \(k\) bits of the address. The remaining bits form the VPN in the simple address model.

After looking up the mapping, the hardware obtains the **PFN** (*physical frame number*) of the corresponding page frame. The physical address is formed by combining the PFN with the same offset:

\[
\text{PA}=(\text{PFN},\text{offset})
\]

The offset does not change during translation because the byte being accessed remains at the same relative position within the page.

~~~mermaid
flowchart LR
    VA["Virtual address"] --> SPLIT["Split VPN and offset"]
    SPLIT --> VPN["VPN"]
    SPLIT --> OFF["Offset"]
    VPN --> PT["Look up page table"]
    PT --> PFN["PFN"]
    PFN --> JOIN["Combine PFN with offset"]
    OFF --> JOIN
    JOIN --> PA["Physical address"]
~~~

## 6. Example of translating a virtual address to a physical address

Suppose a system uses **4 KiB** pages:

\[
4\text{ KiB}=4096\text{ bytes}=2^{12}\text{ bytes}=0x1000.
\]

Therefore, the offset occupies the low 12 bits. Consider the virtual address:

~~~text
VA = 0x00012345
~~~

We split the address:

~~~text
VPN    = 0x12
offset = 0x345
~~~

Suppose the process's page table indicates that virtual page 0x12 currently maps to physical page frame 0x2A. Then:

~~~text
PFN    = 0x2A
offset = 0x345
PA     = 0x2A345
~~~

We can verify this with the formula:

\[
\begin{aligned}
\text{PA}
&=\text{PFN}\times\text{page size}+\text{offset}\\
&=0x2A\times0x1000+0x345\\
&=0x2A345.
\end{aligned}
\]

This is an illustrative example of a valid mapping. In a real system, the PFN and access permissions come from page table structures managed by the operating system; a program does not choose the PFN itself.

### Multiple virtual pages can reside in non-contiguous physical frames

Suppose three consecutive virtual pages of a process are mapped as follows:

| Virtual page (VPN) | Physical frame (PFN) | Note |
|---:|---:|---|
| 0x10 | 0x08 | First physical frame |
| 0x11 | 0x2A | Non-adjacent frame |
| 0x12 | 0x05 | Frame at another location |

To the program, the virtual addresses across the three pages remain contiguous. The hardware translates each address through its corresponding mapping. Because of this, the operating system does not need to find a contiguous physical RAM region large enough for the entire virtual region of the process.

## 7. How do the page table and MMU perform translation?

A **page table** is a data structure that describes how virtual pages map to physical page frames along with their associated protection attributes. The operating system creates and updates this structure; the hardware uses it to translate addresses when a process accesses memory.

A **page-table entry** (PTE) typically contains or points to information such as:

- The physical page frame number or information about the page.
- A present/valid bit indicating whether the page is currently mapped in an accessible way.
- Read, write, and execute permissions.
- Privilege information, such as whether the page is only accessible in kernel mode.
- Management status bits such as accessed or dirty, depending on the architecture.

The **MMU** (*Memory Management Unit*) is the hardware unit that manages address translation and permission checking. With paging, the high-level processing flow is:

1. The CPU generates a virtual address from the executing instruction.
2. The MMU checks the **TLB** (*Translation Lookaside Buffer*), a small cache storing recent address translations.
3. If the TLB has a matching entry and the access permissions are valid, the MMU uses the stored PFN to form the physical address.
4. If the TLB does not have a matching entry, the hardware performs a *page-table walk* to find the mapping. The translation may be placed into the TLB for reuse.
5. If there is no valid mapping or access permissions are violated, the CPU raises a memory-related exception, commonly called a *page fault*.

~~~mermaid
flowchart TD
    CPU["CPU generates virtual address"] --> TLB["TLB lookup"]
    TLB --> HIT{"Valid translation found?"}
    HIT -->|Yes| CHECK["Check permissions"]
    HIT -->|No| WALK["Page-table walk"]
    WALK --> FOUND{"Valid mapping found?"}
    FOUND -->|Yes| FILL["Update TLB"]
    FILL --> CHECK
    FOUND -->|No| FAULT["Page fault / exception"]
    CHECK --> ALLOW{"Access permitted?"}
    ALLOW -->|Yes| PHYS["Form physical address"]
    ALLOW -->|No| FAULT
    PHYS --> MEM["Access memory"]
~~~

A **TLB miss does not mean a page fault**. A TLB miss only indicates that the translation is not yet in the TLB cache; the page table may still contain a valid mapping. A page fault occurs when translation or permission checking detects a situation requiring special handling.

When a page fault occurs, the operating system may:

- Load the page contents from a file or backing storage if it is a valid page that is not yet resident in RAM.
- Allocate a new physical page and set up the mapping, for example for an on-demand allocated memory region.
- Perform a copy-on-write page copy if the mapping uses copy-on-write.
- Deny access and terminate the process or deliver an error to the program if the address is invalid or violates permissions.

Therefore, a page fault **is not always a program bug**. Some page faults are normal mechanisms for the operating system to load or prepare pages. The outcome depends on the cause of the fault and the operating system's policies.

## 8. Multi-level page tables and why a TLB is needed

If a flat page table were used for an entire large address space, that structure could consume a large amount of memory, even when a process only uses a few small regions. Systems typically use a **multi-level page table** or similar structures so that only the branches serving currently mapped regions need to be created.

In a multi-level model, the VPN bits are divided into index parts. The hardware uses each part to traverse the table levels until it reaches the final entry containing the PFN and page attributes. The number of levels and bit splitting depend on the CPU architecture.

Conceptual example:

~~~mermaid
flowchart TD
    VA["Virtual address: VPN + offset"] --> L1["Level 1 index"]
    L1 --> L2["Level 2 page table"]
    L2 --> L3["Final-level page table"]
    L3 --> PTE["PTE: PFN + permissions"]
    PTE --> PA["Physical address: PFN + offset"]
~~~

A page-table walk can require multiple memory reads. The **TLB** reduces this cost by caching a number of recent translations. If a program repeatedly accesses a small set of pages over a period of time, many accesses can find the translation in the TLB and avoid walking the page table from the start.

When the operating system changes a mapping, the relevant TLB entries must be updated or invalidated according to the architecture's rules. Otherwise, the CPU could use a stale translation. Switching between processes also requires ensuring translations belong to the right address space; some architectures support address space identifiers to reduce the need to flush the entire TLB on every switch.

## 9. Two processes with the same virtual address but different physical addresses

Suppose processes A and B both read virtual address 0x00401000. The page tables may map them as follows:

| Process | Virtual address | Virtual page | Physical frame |
|---|---|---:|---:|
| A | 0x00401000 | 0x401 | 0x120 |
| B | 0x00401000 | 0x401 | 0x8C0 |

With 4 KiB pages in the example, the two processes use the same offset within the page but access two different physical frames. The same pointer value can therefore point to completely different contents.

Conversely, if the operating system wants to share a data region, it can map the same physical frame into two address spaces. In that case, the virtual addresses in the two processes may even differ while referring to the same physical data.

The key point is that the **mapping**, not the numeric value of the virtual address, determines which physical byte is accessed.

## 10. Access permissions: read, write, and execute

Virtual address spaces also provide the foundation for enforcing memory protection. Mapping entries are typically associated with access permissions, such as:

- **Read:** permits reading contents.
- **Write:** permits modifying contents.
- **Execute:** permits the CPU to fetch and execute instructions from that region.
- **User/Supervisor:** specifies whether the region can be accessed from user mode or only in privileged mode.

For example, the code region is typically mapped as readable and executable but not writable; a data region may allow reading and writing but not execution. Exact permission settings depend on the operating system and architecture.

These permissions support the principle of least privilege: an accidental write to the code region or an access to kernel data from user mode can be blocked by hardware. They also help reduce the exploitability of memory bugs.

## 11. Distinguishing easily confused concepts

| Concept | Meaning | Should not be confused with |
|---|---|---|
| Virtual address space | The set of virtual addresses and regions used by a process | Total physical RAM |
| Page | Fixed-size block in the virtual address space | Physical page frame |
| Page frame | Physical block equal in size to a page | A variable or a process |
| Page table | Structure storing mappings and page attributes | TLB |
| TLB | Address translation cache | Full page table |
| TLB miss | Translation not found in the TLB | Page fault |
| Page fault | Exception when a mapping or permission requires handling | Always a fatal application error |
| Physical address | Address after translation | The address an application pointer naturally holds |

Another misconception is thinking that a wider virtual address space means the computer has a corresponding amount of RAM. Address width describes architectural address representation capability; implemented address bits, valid address ranges, operating system limits, and installed RAM are different factors. A 64-bit architecture does not mean every process is granted the entire \(2^{64}\) bytes.

## 12. Practical scenario: how is a program pointer translated?

Suppose a program has a pointer `p` pointing to an element in an array. When the CPU executes an instruction to read the contents at `p`, the high-level process is:

1. The program supplies the pointer value in the process's virtual address space.
2. The CPU generates the virtual address to read, potentially including address arithmetic based on registers and offsets.
3. The MMU looks up the TLB or page table to find the physical frame and check read permission.
4. If the mapping is valid, the hardware forms the physical address and accesses the data.
5. If the page is not ready or permissions do not match, an exception is passed to the operating system to handle.

The following C snippet illustrates how a program uses a pointer without having to know the physical page frame itself:

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *p = malloc(4 * sizeof *p);
    if (p == NULL) {
        return 1;
    }

    p[0] = 10;
    p[1] = 20;
    printf("%d\n", p[0] + p[1]);

    free(p);
    return 0;
}
~~~

In the example, `p` is a pointer used by the program in its virtual address space. `malloc` asks the runtime and operating system to provide a suitable memory region; the physical pages backing that region may be allocated or brought into RAM according to the system's mechanisms. The C code does not need to compute a PFN or assemble a physical address.

## 13. Limitations to keep in mind

A virtual address space is a powerful abstraction, but it does not eliminate hardware and operating system limits:

- Address translation and permission checking have a cost; the TLB helps reduce common-case cost.
- Page tables require memory to store mappings, and the operating system must manage them during allocation, reclamation, or permission changes.
- If the system runs short of RAM, paging in and paging out to storage can significantly increase latency.
- Invalid accesses or permission violations can still cause a program to fail.
- Large page sizes can reduce management overhead and improve TLB efficiency in some cases, but can also increase waste from allocating in large blocks.
- Not every physical address corresponds to RAM usable by applications; some regions have special hardware meanings.

When analyzing performance, distinguish between access time on a TLB hit, page-table walk cost on a TLB miss, and page fault handling cost. These are three situations with very different costs.

## 14. How to reason through an address translation problem

When given a virtual address, page size, and mapping table, follow this sequence:

1. **Determine the page size.** If a page is \(2^k\) bytes, the offset has \(k\) bits.
2. **Split the virtual address.** The low bits form the offset; the remaining part is the VPN.
3. **Look up the mapping.** Find the VPN in the page table to obtain the PFN and check status/permissions.
4. **Form the physical address.** Combine the PFN with the offset or compute \(\text{PFN}\times\text{page size}+\text{offset}\).
5. **Consider invalid cases.** If there is no mapping or permissions do not allow the access, do not fabricate a physical address; consider the page fault mechanism.

**Key takeaway:** A program uses virtual addresses in its own address space. The MMU translates virtual addresses into physical addresses based on page tables and access permissions; the TLB caches frequently used translations to speed this up. This organization provides isolation, protection, sharing, and allocation flexibility while allowing the operating system to manage RAM without forcing each program to know the actual physical layout.
