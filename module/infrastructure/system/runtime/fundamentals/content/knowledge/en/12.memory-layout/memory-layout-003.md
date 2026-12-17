# Addresses, Valid Ranges, and Memory Region Access Permissions

When a program reads or writes data, it must specify the **address** of the memory region to access. However, having an address does not mean the program is permitted to use it. The memory region may be unmapped, outside the object's bounds, past its lifetime, read-only, or belong to a region the current process has no permission to access.

Understanding memory layout and access boundaries helps explain errors such as invalid address access, out-of-bounds reads/writes, writing to read-only regions, executing data as instructions, or accessing another process's memory.

This lesson belongs to the **Memory Layout** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime here refers to the runtime of **programs and software in general**, not tied to any single programming language. Examples focus on systems with virtual addressing and general-purpose operating systems; the end of the lesson covers embedded environments or systems without an MMU.

## 1. What Is a Memory Address?

A **memory address** is a value used to identify a location in an address space that the processor or execution environment can reference. A read/write operation typically requires a starting address and the size of the data to access.

Conceptual example:

~~~text
Read 4 bytes starting at address A
Write 8 bytes starting at address B
~~~

An address is a way to identify a location; it does not by itself describe:

- Whether that location is currently mapped into memory.
- Whether that region belongs to the current process.
- Whether that region still exists within the data's lifetime.
- Whether the intended operation is a read, write, or execute.
- Whether the access size fits completely within the valid range.

Therefore, distinguish a **representable address** from an **address permitted to be accessed in a specific context**.

## 2. Virtual Addresses and Physical Addresses

On many modern systems, ordinary programs work with **virtual addresses**. Memory management hardware, typically through an MMU and page tables set up by the operating system, translates virtual addresses into physical addresses or determines that the access is invalid.

| Concept | Meaning |
| --- | --- |
| **Virtual address** | An address in the address space seen by a process or execution context. |
| **Physical address** | The address of a location in physical memory or a system-mapped device. |
| **Address space** | The set of addresses and mapped regions a process/context can reference. |
| **Address translation** | The process of mapping a virtual address to a physical address or determining an invalid access. |

Two processes can use the exact same virtual address value yet map to different physical regions. This gives each process its own address space and limits the chance of one process accidentally accessing another process's data.

~~~mermaid
flowchart LR
    A["Process A<br/>virtual address 0x1000"] --> TA["Page table / MMU"]
    B["Process B<br/>virtual address 0x1000"] --> TB["Page table / MMU"]
    TA --> PA["Physical page frame X"]
    TB --> PB["Physical page frame Y"]
~~~

The diagram illustrates that the same virtual address value can map differently depending on the address space. In practice, mappings can change over time and some pages may be intentionally shared.

### 2.1. Why Are Virtual Addresses Needed?

Virtual addresses help the system:

- **Isolate processes:** each process can have its own address space.
- **Simplify layout:** programs do not need to choose physical locations for every data region themselves.
- **Manage memory flexibly:** the OS can map, unmap, or move pages on demand.
- **Share in a controlled manner:** multiple processes can map the same library or shared region.
- **Protect access:** read, write, execute permissions and privilege levels can be checked on access.

A virtual address does not mean the data is always resident in physical RAM at the moment the program uses it. A page may be loaded on demand, mapped to a file or device, or temporarily lack a resident physical copy.

### 2.2. Do Not Treat Virtual Addresses as Physical Addresses

An ordinary application program is not allowed to take a virtual address and treat it as a physical RAM address. Mapping mechanisms are managed by the system; accessing devices or physical memory requires appropriate interfaces, privileges, and mechanisms.

In embedded systems or bare-metal environments, a program may work more directly with physical addresses, yet still must adhere to the hardware memory map and access permissions.

## 3. Process Address Space

In a general-purpose operating system, each process typically has a **virtual address space**. Regions inside can be used for code, data, stack, heap, libraries, and other mapped regions.

A conceptual diagram:

~~~mermaid
flowchart TB
    H["High virtual addresses"]
    K["Kernel space / protected region<br/>user space cannot access directly"]
    L["Shared libraries / mapped regions"]
    S["Thread stacks"]
    G["Unmapped gap / free space"]
    M["Heap / dynamic allocation"]
    D["Static and global data"]
    C["Code / text"]
    B["Low virtual addresses"]
    H --- K --- L --- S --- G --- M --- D --- C --- B
~~~

This is an illustrative diagram, not a fixed layout. Ordering, growth directions, kernel region, library placement, and gaps depend on the operating system, architecture, ASLR, and how the process is created. Some regions may not exist in every process.

### 3.1. Code / Text Region

The code region usually contains machine instructions mapped for CPU execution. This region is typically set to read and execute permissions; in secure designs, arbitrary writes to executing code should not be permitted.

Some systems may use shared code regions across multiple processes. In that case, permissions and mappings are configured so processes use the code according to OS policy.

### 3.2. Static and Global Data Regions

Static data regions typically hold values whose lifetime is tied to the program or module. There may be a region for initialized data and a region for data starting at zero. Details depend on the executable format and toolchain.

Multiple threads within the same process can access global data. If multiple threads modify a value concurrently, synchronization or an appropriate data ownership rule is required.

### 3.3. Heap

The heap is a region commonly used for dynamic allocation. Data can be created at runtime and outlive a specific function call.

The heap is not synonymous with "all dynamic memory" at the hardware level; it is a memory-region management model used by an allocator/runtime or application. An application may have multiple arenas, pools, or separate allocation regions.

Common bugs include:

- Accessing an object after it has been freed.
- Freeing the same region multiple times.
- Failing to free unused data, leading to memory leaks.
- Writing past the bounds of an allocated region.
- Using a pointer that no longer points to a valid object.

### 3.4. Thread Stacks

Each thread typically has its own stack to hold function call frames, return addresses, and local data per execution conventions. A stack has a capacity limit; overly deep recursion or excessively large local allocations can overflow the stack.

A multithreaded process therefore usually has multiple stacks, each attached to a thread. These stacks typically reside in the same process address space, while their contents and lifetimes are separate.

### 3.5. Mapped Regions and Libraries

The system can map shared libraries, files, shared buffers, or other resources into the address space. A mapped region can have its own management and permissions, not necessarily being heap or stack.

For example, a file-mapped region can allow a program to access file contents like in-memory data; the OS is responsible for mapping and page handling according to platform mechanisms.

## 4. Memory Pages and Address Translation

### 4.1. Pages and Page Frames

In a paged virtual memory system, the address space is typically divided into **pages** (virtual pages) of a platform-fixed size. Physical memory is managed as corresponding **page frames**.

The *page table* describes how virtual pages are mapped, along with certain attributes and permissions. A common page size may be a few kilobytes, though the exact number depends on architecture and configuration; some systems also support large pages.

### 4.2. MMU and TLB

The **MMU (Memory Management Unit)** is hardware that supports address translation and checks certain access attributes. The **TLB (Translation Lookaside Buffer)** is a cache of address translation results to avoid performing a full page table walk on every access.

General flow:

~~~mermaid
flowchart TD
    A["CPU generates virtual address and read/write/execute operation"] --> B["Check TLB"]
    B --> C{"Valid translation present?"}
    C -- "Yes" --> D["Check permissions and access"]
    C -- "No" --> E["Walk page table"]
    E --> F{"Page mapped and permissions match?"}
    F -- "Yes" --> G["Update TLB"]
    G --> D
    F -- "No" --> H["Page fault / exception"]
    D --> I["Access data or code"]
~~~

Simplified diagram. Depending on the architecture, some permission checks may happen concurrently with translation; the TLB caches permission information as well; a page fault may be handled by the OS or result in a program error.

### 4.3. A Page Not Yet in RAM Is Not Necessarily a Program Bug

A valid virtual page may not yet be loaded into physical RAM. On access, the CPU may raise a page fault so the OS can:

- Load the page from a file or storage area.
- Allocate a new page frame and initialize its content.
- Handle copy-on-write.
- Update the mapping and allow the instruction to be re-executed.

Therefore, **a page fault is not always a fatal error**. It is a mechanism signaling that the access requires further processing. If the address is invalid or permissions disallow it, the OS may report an error to the process.

### 4.4. Granularity of Protection

Memory permissions at the MMU level are usually enforced per page or mapped region, whereas program objects can be much smaller than a page.

For example, two 16-byte objects may reside in the same readable/writable page. If the program writes past the first object into the second while remaining inside the permitted page, hardware may not detect that object-boundary violation.

Thus, OS page protection **does not replace object bounds checking** in the application or runtime.

## 5. Valid Range of a Memory Region

When saying an address is valid, ask **valid at which layer**. There are at least the following layers:

| Check layer | Question |
| --- | --- |
| **Address representation** | Is the value a representable address in the current mode/architecture? |
| **Mapping** | Does the address belong to a currently mapped region? |
| **Page/region permissions** | Is the read, write, or execute operation permitted? |
| **Object bounds** | Do all bytes to be accessed lie within the object/region the program is allowed to use? |
| **Lifetime** | Does the object still exist and has it not been freed or reclaimed? |
| **Alignment and access requirements** | Does the address satisfy alignment and size requirements of the operation/architecture? |
| **Synchronization and ownership** | Does the access violate sharing, locking, or data ownership rules? |

An address may pass the mapping check yet still be invalid at the object bounds or lifetime layer. For example, a pointer may point to a location still inside a mapped heap page, while the original object at that location has already been freed.

### 5.1. Address Regions Are Commonly Described as Half-Open Intervals

A common convention represents a region starting at address `base` with length `size` as the interval:

~~~text
[base, end)

end = base + size
~~~

This notation means:

- Address `base` is included in the region.
- Address `end` is the endpoint, not part of the region.
- The number of bytes in the region is `end` minus `base`.
- A zero-length region contains no bytes.

Half-open intervals make length calculation and adjacent-region merging easier. For example, region A is `[1000, 1100)` and region B is `[1100, 1200)`; the two regions are adjacent without overlapping.

This is a common descriptive convention; real APIs may take `base + size`, `base + limit`, or some form of handle.

### 5.2. The Access Must Fit Completely Within Bounds

If an operation needs to read or write `size` bytes starting at `address`, checking only the first byte is not enough. **The entire access range** must lie within the permitted region.

For a valid region `[base, end)`, the conceptual condition is:

~~~text
address >= base
address <= end
access_size <= end - address
~~~

Here you must check that `address` does not exceed `end` before computing `end - address`. If you compute `address + access_size` first and the addition overflows an integer, the check can yield the wrong result.

One way to check object bounds by offset:

~~~text
if offset > object_size:
    reject

if access_size > object_size - offset:
    reject

otherwise:
    access is within the object range
~~~

For example, in a 100-byte buffer, offset 96 with a 4-byte read fits completely within bounds; offset 98 with a 4-byte read exceeds bounds even though the first byte is still inside.

This condition only checks arithmetic bounds. The program must still verify that the object is alive, operation permissions, alignment, and other rules.

## 6. Memory Region Access Permissions

A memory region can be granted different permissions. Three common permissions:

| Permission | Meaning | Example |
| --- | --- | --- |
| **Read (R)** | Reading data is permitted. | Reading constants or input data. |
| **Write (W)** | Writing/modifying data is permitted. | Updating variables or buffers. |
| **Execute (X)** | Executing instructions from that region is permitted. | CPU fetching instructions from the code region. |

Permissions can be combined: R, RW, RX, or other configurations depending on the platform. A read-only region should not be written to; a data region does not necessarily have execute permission.

### 6.1. Permissions Depend on the Operation

An address can be valid for reading but invalid for writing. For example, a region holding constant data may be mapped read-only. Similarly, data on the heap is usually permitted for read/write but should not be executed as instructions.

Thus asking "is this address valid?" is not enough. You must ask:

- How many bytes are being accessed?
- Is it a read, write, or execute?
- What privilege level is the CPU running at?
- Does the region belong to the current address space?
- What permissions are configured for that region?

### 6.2. User and Kernel Permissions

Many operating systems distinguish *user space* and *kernel space* or corresponding privilege levels. Ordinary application code runs at a lower privilege level and cannot arbitrarily access kernel data/code.

When an application needs OS services, it uses APIs and system call mechanisms. The kernel performs privileged operations after validating parameters, permissions, and relevant state.

Do not treat a kernel address as an address an application can use directly. How kernel regions are mapped into the address space, if at all, does not mean user mode is allowed to access them.

### 6.3. W^X and NX Rules

A common protection principle is **W^X (Write XOR Execute)**: a memory region should not be simultaneously writable and executable in the same permission state, if the platform model supports this policy.

**NX (No-eXecute)** or an equivalent bit allows marking pages as non-executable. This helps prevent arbitrary data on the stack/heap from becoming instructions executed by the CPU.

W^X/NX is a risk-reduction layer, not a guarantee that a program has no security vulnerabilities. An application can still be exploited via existing legitimate code, logic bugs, or legitimately privileged execution mechanisms.

## 7. MMU, Page Table, and Per-Page Permissions

A page table entry may store information about:

- Whether the virtual page is currently mapped.
- The corresponding physical page frame.
- Read/write/execute permissions per architecture.
- The privilege level permitted to access.
- Presence state, dirty/accessed flags, or other attributes.

Bit details and interpretation depend on the ISA/MMU. The OS sets up page tables and changes permissions as needed, such as when loading libraries, allocating memory regions, or setting pages read-only.

When an operation violates permissions or lacks an appropriate mapping, the CPU may generate a **page fault** or equivalent exception. The kernel determines whether it can handle it by updating mappings or must report an error to the process.

### 7.1. A Page Fault Can Be Handled or Become an Error

| Situation | Possible behavior |
| --- | --- |
| Valid page not yet resident | OS loads/allocates the page and lets the instruction retry. |
| Copy-on-write page | OS creates a private copy on write, then updates the mapping. |
| Unmapped address | Access is usually rejected and may lead to a process error. |
| Write to a read-only page | May raise a fault; if no valid handling mechanism applies, the process receives an error. |
| Executing an NX page | Usually rejected and raises an exception/fault. |
| Access past object boundary within an RW page | May not raise a page fault; requires bounds checking at the program/runtime layer. |

Error names and OS handling vary. A page fault is a hardware/system event requiring handling, not by itself a complete diagnosis of the business root cause.

## 8. Alignment and Access Size

Some architectures or instructions require addresses to be aligned to the data size. For example, accessing a multi-byte value may require an address divisible by 4 or 8 depending on the type and instruction.

If an address does not meet the requirement:

- Some CPUs allow unaligned access, though it may be slower.
- Some instructions or architectures may raise an exception.
- Some environments/compilers enforce stricter rules at the data-type level.

Do not rely on a specific CPU accepting unaligned accesses to conclude a program is portable. Data exchanged between components should follow the ABI and data formats that specify alignment clearly.

Furthermore, an address can be mapped with RW permissions yet the operation can still be invalid due to alignment, access type, size, or synchronization rules.

## 9. Access Permissions and Object Lifetime

Page-level permissions do not guarantee that the object a program intends to use is still alive. For example:

1. The program allocates a 64-byte buffer.
2. The buffer lies in a heap page with read/write permissions.
3. The program frees the buffer.
4. The allocator may keep the heap page mapped with RW permissions for reuse.
5. The old pointer still holds an address value, yet the original object no longer exists under the allocator/runtime contract.

If the program keeps using the old pointer, that is a **use-after-free**. The access might not trigger an immediate page fault because the page is still valid at the MMU level; however, program behavior has violated object lifetime and can corrupt newly allocated data at the same location.

Related errors:

- **Out-of-bounds access:** accessing outside the range of an object or buffer.
- **Use-after-free:** using an object after its lifetime has ended.
- **Double free:** freeing the same region multiple times.
- **Dangling pointer/reference:** keeping a reference to an object that is no longer valid.
- **Uninitialized read:** reading data not yet initialized as required.
- **Data race:** concurrent data access lacking necessary synchronization.

This is why **page mapping, memory region permissions, object bounds, and data lifetime** must be treated as distinct check layers.

## 10. Distinguishing OS Protection from Program-Level Checks

| Protection layer | What can it detect/prevent? | What does it not guarantee? |
| --- | --- | --- |
| **MMU / page permissions** | Unmapped page access, writing read-only pages, executing NX pages, or privilege violations. | Does not always detect out-of-bounds object access if still within a valid page. |
| **Allocator / memory manager** | Manages allocation, deallocation, and some region errors depending on mechanism. | Does not automatically prevent every stale-pointer access or every object overwrite. |
| **Runtime / bounds checking** | Can check indices, bounds, or lifetimes according to the data model. | Does not automatically protect native/outside-runtime regions without corresponding mechanisms. |
| **Compiler instrumentation** | Can detect some out-of-bounds, use-after-free, or memory bugs at runtime. | Does not catch every bug on every execution path; requires appropriate config and support. |
| **Application logic** | Checks business permissions, ownership, and operation validity. | Does not replace hardware/OS protection mechanisms. |

The layers complement each other. A safe program typically combines application/runtime checks, clear ownership design, bug-detection tools, and system memory protection.

## 11. ASLR and Changing Region Locations

**Address Space Layout Randomization (ASLR)** is a technique that varies the positions of certain regions in the address space across runs or according to system policy. Randomized regions may include executables, libraries, stack, heap, or mapped regions.

ASLR makes predicting specific addresses beforehand harder, thereby increasing the difficulty of certain memory-bug exploits.

Key points to remember:

- Programs should not assume a variable or library always resides at the same absolute address.
- Code must use linking/relocation mechanisms and addresses provided by the environment.
- ASLR does not fix out-of-bounds, use-after-free, or access permission bugs.
- Randomization degree and covered regions depend on OS, architecture, and configuration.

For ordinary application code, use pointers/handles supplied by the runtime and APIs; do not hard-code memory addresses from a single run.

## 12. File Mapping and Shared Memory Regions

A file can be mapped into the address space so a program reads or writes data via memory operations. This mechanism is commonly called a **memory-mapped file**.

A mapped region can be:

- Read-only to access file contents.
- Read/write with changes reflected according to system mechanisms.
- Mapped by multiple processes concurrently to exchange data.

Mapping does not mean every change is immediately written durably to the device. Flush timing, synchronization, and power-loss guarantees depend on the API, filesystem, and configuration.

With shared memory, processes/threads need synchronization to avoid reading partially written data or observing inconsistent state. Memory region permissions only answer who can read/write at the system level; they do not by themselves define a synchronization protocol.

## 13. Systems Without an MMU or Embedded Environments

Not every platform has virtual memory and page tables like general-purpose computers. In small embedded systems or bare-metal environments:

- The CPU may access physical addresses or device regions according to a memory map.
- Firmware must know RAM, ROM/Flash regions, device registers, and reserved regions.
- An **MPU (Memory Protection Unit)**, if present, can protect regions by attributes, though it usually does not perform address translation like an MMU.
- Some devices lack hardware memory protection; a pointer bug can overwrite data regions or device registers.

Thus, the concept of valid addresses still matters, while enforcement and protection mechanisms differ. Programs must adhere to the memory map, device access permissions, and specific hardware limits.

## 14. Example: Checking a Buffer Before Reading

Suppose a program receives a 128-byte buffer and needs to read a field starting at an input-provided offset.

~~~text
function read_field(buffer, buffer_size, offset, field_size):
    if offset > buffer_size:
        return INVALID_RANGE

    if field_size > buffer_size - offset:
        return INVALID_RANGE

    return read_bytes(buffer, offset, field_size)
~~~

The second condition uses subtraction after verifying `offset` does not exceed `buffer_size`. This avoids `offset + field_size` overflowing an integer in some arithmetic types.

Examples:

| Buffer size | Offset | Field size | Result |
| ---: | ---: | ---: | --- |
| 128 | 0 | 16 | Within valid range |
| 128 | 112 | 16 | Within valid range |
| 128 | 120 | 16 | Out of range |
| 128 | 129 | 1 | Offset outside buffer |
| 128 | 128 | 0 | Empty interval at endpoint; reads 0 bytes |

This check does not verify that the buffer is still alive, readable, properly aligned, or not concurrently modified by another thread. It only verifies that **the requested byte range lies within the declared arithmetic bounds**.

## 15. Example: An Address That Is Mapped Yet Still Invalid

Suppose an allocator allocates a 24-byte object inside a heap page with RW permissions:

~~~text
Memory page:
  mapped
  read/write permissions

Object:
  starts at address A
  size 24 bytes
  valid range [A, A + 24)
~~~

If the program reads 4 bytes at `A + 20`, the entire operation lies within the object's range. If it reads 8 bytes at `A + 20`, the operation crosses past the end of the object.

In both cases, the addresses may still lie within the same RW page. Thus hardware may permit the second access even though the program violated object boundaries. An appropriate bounds-checking mechanism or sanitizer can detect this bug.

This example shows:

**An accessible page does not mean every object inside that page can be accessed arbitrarily.**

## 16. Procedure for Diagnosing Memory Access Errors

When a program reports an access error or crashes at an address, check in order:

1. **Identify the operation:** did the error occur on read, write, or execute?
2. **Identify address and size:** where did the operation start and how many bytes did it need?
3. **Check mapping:** does the region belong to the current address space and is it currently mapped?
4. **Check permissions:** does the region permit that operation and current privilege level?
5. **Check object bounds:** does the entire access fit within the object/buffer?
6. **Check lifetime:** was the object allocated, is it alive, and has it not been freed?
7. **Check alignment/access type:** do address and size match instruction/ABI rules?
8. **Check concurrency:** could another thread be freeing or modifying that region?
9. **Check address origin:** was the address truncated, cast improperly, or used after a mapping change?

| Symptom | Possibilities to examine |
| --- | --- |
| Fault at address near 0 | Null pointer or invalid address calculation. |
| Error writing to read-only region | Mapping permissions disallow write or region is protected. |
| Error executing data | NX page or address is not valid executable code. |
| Bug occurs only under heavy load | Out-of-bounds, stack overflow, out of memory, or race condition. |
| Crash after freeing an object | Use-after-free or access via stale reference. |
| Data corruption despite no page fault | Possible write past object while staying inside a valid page. |
| Bug appears on only one architecture | Alignment, type sizes, memory ordering, or non-portable address assumptions. |

An address in an error message is usually a clue, not a conclusion. Combine stack traces, region info, mapping permissions, input data, and object lifetime timing.

## 17. Common Misconceptions

**"If an address has a valid numeric value, it can be accessed."** No. It may be unmapped, lack appropriate permissions, or fall outside a live object's bounds.

**"A virtual address is the physical RAM location."** No on systems with virtual memory. The MMU and OS manage the mapping.

**"Two processes with the same virtual address are sharing data."** Not necessarily. Each process can map that address to different physical regions.

**"If there is no page fault, the access is definitely valid."** No. An out-of-bounds object access that stays inside an RW page may go undetected by hardware.

**"An RW page means code can be executed there."** No. Write and execute permissions are separate attributes; the page may have NX set.

**"Freeing heap memory immediately unmaps the page."** No. The allocator may retain the page for reuse. The old pointer is still invalid even though the page remains mapped.

**"A page fault is always a crash."** No. The OS can handle valid faults like page loading or copy-on-write and resume the instruction.

**"The MMU protects every object boundary."** No. Hardware permissions typically apply per page/region; object boundaries require additional mechanisms.

## 18. Self-Check Questions

**Scenario 1.** Two processes both read virtual address `0x1000`. Can we conclude they read the same physical byte?

No. Each process's page table can map that address to different physical page frames. Only when the system configures appropriate shared mappings can they access a common physical region.

**Scenario 2.** A memory region is mapped RW. Can the program execute code from that region?

We cannot conclude that. Write permission does not automatically include execute permission. If the region has NX or lacks X permission, execution will be rejected.

**Scenario 3.** A 32-byte buffer sits in an RW heap page. The program writes 40 bytes starting from the beginning of the buffer. Why might no page fault occur?

Because the 8 bytes beyond the buffer may still lie within the same mapped, writable page. This is an object-bounds error that page protection does not necessarily detect.

**Scenario 4.** After freeing an object, the page containing it remains mapped. Is the old pointer still valid?

Not according to object lifetime. The allocator may retain the page for reuse, yet the original object has expired; accessing via the old pointer is a use-after-free.

**Scenario 5.** A page fault occurs when reading a page of a mapped file for the first time. Did the program make an invalid access?

Not necessarily. The OS may load the page from the file into RAM and let the instruction continue. Check the fault handling outcome and mapping state.

## Summary

An address identifies the location a program wants to access, but whether it can be used depends on multiple layers: **address-space mapping, read/write/execute permissions, object bounds, data lifetime, alignment, and synchronization rules**. On systems with virtual memory, addresses used by applications are usually virtual addresses mapped by the MMU and operating system; they are not identical to physical addresses.

Page-level protection provides system-level isolation and access control, but does not catch every object-level bug. A region can be mapped with RW permissions while a pointer still overruns a buffer or points to a freed object. To analyze memory errors accurately, inspect **address, access size, permissions, bounds, and lifetime** rather than looking at a single pointer value alone.
