# Read, Write, Execute Permissions and Page-Level Protection

## 1. Why does memory need access permissions?

A process can contain machine code, constant data, global variables, heap, stack, and file-mapped regions. The CPU needs to know which regions are allowed to be read, written, or executed. If a program bug overwrites instructions, modifies read-only data, or jumps into a non-code data region, the system can crash or be exploited.

The operating system and hardware work together to assign access permissions to memory regions. The common mechanism is **page-level memory protection**: the virtual address space is divided into pages; each page mapping carries permission and access attribute information.

Three fundamental permissions are commonly described as:

- **Read (R):** permits reading data from the page.
- **Write (W):** permits writing or modifying the page contents.
- **Execute (X):** permits the CPU to fetch and execute instructions from the page.

In practice, how permissions are represented and checked depends on the CPU architecture. Some ISAs have separate R/W/X bits; other architectures represent execution rights via a disallow-execute bit such as NX. Beyond R/W/X, systems also check user/supervisor rights, page state, privilege mode, and other protection attributes.

In **Computer Science System Foundations**, this topic connects virtual memory, the MMU, page tables, processes, the operating system, and security. Understanding page permissions helps explain segmentation faults, page faults, preventing execution of data, and how processes are isolated.

## 2. Virtual addresses, pages, and the MMU

Each process usually has its own virtual address space. The CPU generates virtual addresses when executing load, store, or instruction fetch operations. The **Memory Management Unit (MMU)** translates virtual addresses to physical addresses and checks access permissions.

The address space is divided into page-sized regions. Base page size is commonly 4 KiB on many systems, though architectures may support other sizes and huge pages.

~~~mermaid
flowchart TD
    CPU["CPU generates virtual address"]
    TLB["TLB: look up cached translation and permissions"]
    PT["Page table in memory"]
    MMU["MMU checks permissions and translates address"]
    RAM["Physical page frame"]
    FAULT["Page fault / protection fault"]

    CPU --> TLB
    TLB -->|"Hit: translation cached"| MMU
    TLB -->|"Miss: walk page table"| PT
    PT --> MMU
    MMU -->|"Permitted"| RAM
    MMU -->|"Invalid or forbidden"| FAULT
~~~

The MMU uses page tables managed by the kernel. Each Page Table Entry (PTE) typically contains:

- Physical page frame number or page locator information.
- Present/valid status.
- Read, write, or execute permissions as represented by the architecture.
- User/supervisor permissions or privilege level.
- Status bits such as accessed and dirty.
- Cache, global, protection key, or other architectural attributes.

The TLB (Translation Lookaside Buffer) caches address translations and part of their corresponding permissions. When mapping permissions change, the system must ensure stale translations in the TLB are not misused; TLB invalidation may require coordination across multiple cores.

## 3. Read, write, and execute permissions

A memory region is typically granted a set of permissions. The following table describes their conceptual meanings:

| Permission | Permitted operation | Example |
|---|---|---|
| R | Read data | Reading constants, reading variables |
| W | Write data | Updating variables, writing to a buffer |
| X | Fetch and execute instructions | CPU running machine code in that region |

Some common combinations:

| Permissions | Typical usage |
|---|---|
| R-- | Constants or read-only data |
| RW- | Mutable data such as heap and stack |
| R-X | Program code and libraries |
| RWX | Both writable and executable; generally avoided or tightly restricted |

Dashes indicate ungranted permissions in this illustrative notation. This is an easy-to-understand model, not a uniform PTE syntax across all CPUs.

### 3.1. Reading data

A load instruction requests a read from a virtual address. The MMU checks whether the mapping is valid and whether the current mode has read permission. If the page is not accessible, the CPU raises an exception for the kernel to handle.

On some architectures, read permission is not represented as an independent bit like in the conceptual R/W/X table. For example, x86 typically uses present, user/supervisor, and read/write states; a present page is fundamentally readable subject to privilege rules. Thus, you must distinguish the conceptual permission model from the actual bits in a PTE.

### 3.2. Writing data

A store instruction requests a write to a virtual address. If the page is read-only, the write can trigger a protection fault. The kernel can terminate the process, deliver an error signal, or perform special handling if the page is marked copy-on-write.

Write permission is especially important for shared pages. A library can be mapped simultaneously by multiple processes in read-only mode; no individual process can arbitrarily modify that shared content.

### 3.3. Executing instructions

Instruction fetch is also a memory access and must obey execute permission. If a page contains data but execution is forbidden, the CPU is not allowed to fetch instructions from it.

The X permission prevents programs from executing code from data-only regions. On many architectures, this mechanism is implemented via an NX/XD (No Execute / Execute Disable) bit or equivalent attributes.

## 4. User and supervisor permissions

R/W/X permissions are not enough to isolate processes. The system must also distinguish accesses from user mode and privileged mode (supervisor/kernel mode).

- **User mode:** application code runs with restricted privileges and may only access mapped pages permitted at user level.
- **Supervisor/kernel mode:** the kernel runs with elevated privileges and can access memory regions used for system management according to architectural rules.

A PTE typically has an attribute distinguishing kernel-only pages from user-accessible pages. When user code accesses a kernel page, the MMU blocks the access and raises an exception.

~~~mermaid
flowchart TD
    U["Instruction in user mode"]
    K["Instruction in kernel / supervisor mode"]
    PTE["PTE: permissions and privilege level"]
    ALLOW["Allow access"]
    DENY["Protection fault"]

    U --> PTE
    K --> PTE
    PTE -->|"User-accessible page and matching permissions"| ALLOW
    PTE -->|"Kernel-only page or insufficient permissions"| DENY
~~~

The kernel typically has its own address space or protected kernel mappings in page tables. Some systems map part of the kernel in the process's address space marked supervisor-only; some configurations use separate page table techniques to reduce attack surface. Details depend on the operating system and architecture.

## 5. Page Table Entries and how hardware represents permissions

A PTE is an entry in a page table structure describing how a virtual page is mapped. Exact bits differ across ISAs and paging modes.

| Conceptual attribute | Role |
|---|---|
| Present / Valid | Mapping exists and can be used in its current state |
| Read / Write | Controls reading or writing according to the architecture |
| Execute / NX | Permits or forbids instruction fetch |
| User / Supervisor | Separates user accesses from privileged accesses |
| Accessed | Records that the page has been accessed |
| Dirty | Records that the page has been written |
| Global | Allows certain translations to persist across address space switches per architectural rules |
| Protection key | Adds an extra permission control mechanism on some architectures |

Not every architecture includes all of the fields above. The kernel configures PTEs via privileged operations; user programs cannot arbitrarily modify page tables.

### 5.1. Example on x86-64

In x86-64 paging, common bits include:

- P (Present): the mapping entry is valid.
- R/W: distinguishes writable from read-only.
- U/S: distinguishes user from supervisor.
- NX: when enabled and supported by the CPU, forbids execution from the page.

x86 does not use a simple three-bit R/W/X tuple matching the conceptual table. Write capability and user/supervisor access also depend on CPU control state—for instance, the WP bit in CR0 affects whether supervisor mode must obey read-only page permissions. Modern operating systems typically configure this mechanism to harden kernel protection.

### 5.2. Examples on ARM and RISC-V

On AArch64, access permissions are derived from attributes such as AP (Access Permission), PXN/UXN, or XN to control execution across privilege levels. Exact naming and detailed semantics depend on the translation regime.

On RISC-V, a PTE has R, W, X, and U bits. R/W/X represent read, write, and execute permissions; U identifies user-accessible pages. Certain bit combinations are invalid per the specification and are treated as page faults. The kernel must follow ISA rules when constructing PTEs.

These examples show that the same protection goal can be expressed with different fields. When reading CPU documentation, always consult the manual for the exact ISA and active paging mode.

## 6. NX/XD and the W^X principle

**NX (No Execute)** or **XD (Execute Disable)** is a mechanism for marking pages so they cannot be used for instruction execution. ARM has similar XN attributes.

If a page contains input data, buffers, or heap, the operating system typically marks it non-executable. When the CPU attempts to fetch instructions from such a page, hardware raises an exception instead of executing data as code.

**W^X (Write XOR Execute)** is a design principle requiring that a memory region not have both write and execute permissions simultaneously. A page is usually in one of two states:

- Writable, non-executable (RW-): data/code can be generated or modified.
- Read-only, executable (R-X): code can run, but contents cannot be altered.

This principle reduces the risk of an attacker writing arbitrary code into a buffer and executing directly from it. W^X is a protection policy; the system must coordinate page permissions, the loader, runtimes, and other mechanisms to enforce it consistently.

### 6.1. Just-in-time compilation

A JIT runtime may need to generate machine code while the program runs. A safer approach is:

1. Allocate a memory region with read/write permissions but no execute permission.
2. Write the generated machine code into that region.
3. Switch the region's permissions to read/execute, removing write permission.
4. Perform any instruction cache synchronization operations required by the architecture.
5. Jump to the code after the permission transition completes.

You should not leave JIT code regions in RWX state long-term. Some runtimes use dual mappings to the same backing memory or special OS-provided mechanisms; doing so must comply with the platform's security policies.

## 7. Page permissions across process regions

A process typically contains multiple regions with different purposes and permissions:

| Region | Typical contents | Common permissions |
|---|---|---|
| Text segment | Machine instructions | R-X |
| Read-only data | Constants, string literals | R-- |
| Data/BSS | Mutable global variables | RW- |
| Heap | Dynamic allocations | RW-, NX |
| Stack | Local variables and call frames | RW-, NX |
| Shared library code | Shared library machine code | R-X |
| Memory-mapped file | Depends on mapping purpose | R--, RW-, or other permissions |

These permissions are common configurations, not immutable rules. The loader and operating system set up mappings based on ELF program headers, file attributes, the ABI, and security policies.

### 7.1. ELF segments and sections

In an ELF executable, program headers describe the segments mapped by the loader into the address space. Flags `PF_R`, `PF_W`, and `PF_X` indicate the desired read, write, and execute permissions of a segment. Section headers serve organization and linking; the loader relies primarily on program headers when loading a program.

For example:

- Code segments are typically R-X.
- Mutable data segments are typically RW-.
- Read-only data segments can be R--.

Segments are aligned according to page requirements. If two segments with different permissions were to share a single page due to alignment, the loader or linker must arrange them properly so broader permissions are not accidentally granted.

## 8. Page faults and protection faults

A **page fault** is an exception raised when a virtual address access cannot complete under the current mapping state. A page fault does not always mean a program bug; the kernel may handle it legitimately and let the CPU retry the instruction.

Two important cases:

1. **Page not present:** the address belongs to a valid region, but the page has not been loaded into RAM. The kernel can load the page from a file or swap, allocate a zero-filled page, and update the PTE.
2. **Protection violation:** the page has a mapping, but the current operation is not allowed—for example, writing to a read-only page or executing an NX page. The kernel usually rejects it, unless it is an intentional mechanism such as copy-on-write.

~~~mermaid
flowchart TD
    A["CPU accesses virtual address"]
    B{"Valid mapping exists?"}
    C{"Permissions allow operation?"}
    D["Not-present fault"]
    E["Protection fault"]
    F["Kernel checks VMA and cause"]
    G["Load/allocate page / update PTE"]
    H["Reject, report error to process"]
    I["Retry instruction"]

    A --> B
    B -->|"No"| D --> F
    B -->|"Yes"| C
    C -->|"No"| E --> F
    C -->|"Yes"| I
    F -->|"Valid case"| G --> I
    F -->|"Illegal access"| H
~~~

On Linux, an invalid user memory access typically causes the process to receive `SIGSEGV`; on Windows, the application may receive an access violation. Specific error reporting depends on the operating system and fault type.

## 9. Copy-on-write: a read-only page that becomes writable after fault handling

Copy-on-write (CoW) is a technique allowing multiple mappings to temporarily share the same physical page. When a write occurs, the system creates a private copy for the writer.

For example, when a process calls `fork`:

1. Parent and child processes can initially reference the same physical pages.
2. Private writable mappings are typically marked read-only under the CoW mechanism.
3. If one process writes to a page, the MMU raises a protection fault.
4. The kernel recognizes this as a valid CoW fault, allocates a new physical page, and copies the contents.
5. The kernel updates the writing process's PTE to writable, pointing to the new copy.
6. The store instruction is retried and writes to the private page.

~~~mermaid
flowchart TD
    P["Parent and child both reference page A"]
    RO["CoW PTE: temporarily read-only"]
    WRITE["One process attempts a write"]
    FAULT["Protection fault"]
    COPY["Kernel allocates page B and copies contents"]
    UPDATE["Update writing process's PTE to B, enable W"]
    DONE["Write to page B; other process still uses A"]

    P --> RO --> WRITE --> FAULT --> COPY --> UPDATE --> DONE
~~~

A read-only PTE during the CoW phase does not mean the program is permanently barred from writing. The kernel uses the fault to distinguish legitimate writes needing page separation from truly illegal writes.

CoW saves memory and time on `fork` because pages are only copied if written. If the child process only reads or quickly `exec`s another program, many pages never need to be copied.

## 10. Memory permissions and the mmap/mprotect system calls

On Unix-like operating systems, an application can request memory mappings with specific permissions via `mmap`. The `mprotect` function changes the permissions of an existing mapping within the bounds and conditions permitted by the operating system.

Linux/POSIX-like example demonstrating allocating a read/write page, writing data, and then switching it to read-only:

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        return 1;
    }

    void *p = mmap(NULL, (size_t)page_size,
                   PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS,
                   -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    ((uint32_t *)p)[0] = 42;

    if (mprotect(p, (size_t)page_size, PROT_READ) != 0) {
        perror("mprotect");
        munmap(p, (size_t)page_size);
        return 1;
    }

    printf("%u\n", ((uint32_t *)p)[0]);

    munmap(p, (size_t)page_size);
    return 0;
}
~~~

After `mprotect` succeeds, reads remain allowed; writes to the page will raise a fault according to the operating system mechanism. The example uses `MAP_ANONYMOUS`, which is common on Linux and many Unix-like systems, though it is not a flag mandated by standard POSIX on all systems.

Points to note:

- The starting address must be page-aligned; the length specifies the range and the operating system applies permissions to all pages intersecting that range. On Linux, length must be nonzero.
- If a region spans multiple pages, changing permissions can affect all pages in the range.
- `mprotect` can fail if the mapping range or permission combination is invalid.
- Execute permissions may be restricted by system policies, SELinux, seccomp, or runtime configurations.
- Permission changes may require updating page tables and invalidating TLB entries on involved cores.

## 11. Page permissions are not file permissions

File access permissions and memory page permissions are two different layers.

- File permissions (such as Unix mode bits) control opening files and filesystem operations.
- Mapping permissions control how a process accesses pages after the file is mapped into the address space.
- Page permissions are a hardware protection layer enforced when the CPU loads, stores, or fetches instructions.

A readable file can be mapped read-only; a file opened read/write can have a specific mapping that only allows reading. Conversely, a file may have been opened and mapped, yet the mapping permissions are altered via `mprotect`.

With memory-mapped files, sharing flags like `MAP_SHARED` or `MAP_PRIVATE` govern how writes are reflected to the backing file and how processes observe changes. They do not replace the R/W/X permissions of the mapping.

## 12. Guard pages, stacks, and region protection

An operating system can place an unmapped or no-access page adjacent to a stack region to detect stack overflow. That page is called a **guard page**.

When the stack grows past its limit and touches the guard page, the CPU raises a fault. The kernel can report an error to the process or grow the stack if it is a valid dynamic stack region meeting OS conditions.

Guard pages are also useful around sensitive heap regions or buffers to detect out-of-bounds accesses. They do not replace bounds checking in programs, but turn some access bugs into easier-to-detect faults.

Some allocators place inaccessible regions between allocations; sanitizers or debugging tools may also use guard regions to catch use-after-free and out-of-bounds errors.

## 13. ASLR and additional protection layers

**Address Space Layout Randomization (ASLR)** varies the positions of certain address regions on each execution or process creation—such as the stack, heap, shared libraries, and mappings. The goal is to make it harder to guess exact addresses when exploiting memory bugs.

ASLR complements page permissions:

- NX prevents executing code from non-executable pages.
- W^X avoids pages that are both writable and executable.
- ASLR makes memory locations harder to predict.
- Stack canaries help detect some forms of stack buffer overflows.
- RELRO protects certain linker structures after relocation.
- CFI or control-flow integrity mechanisms restrict valid jump targets.

No single mechanism guarantees a program cannot be exploited. ASLR's effectiveness depends on entropy, randomness quality, and avoiding address leaks. NX does not stop every exploit; attackers may try to reuse existing code if the program still has vulnerabilities.

## 14. Huge pages and protection granularity

The MMU typically supports base pages and large pages (huge pages). Large pages reduce the number of page table entries and can improve TLB performance for large, contiguous memory regions.

However, protection permissions usually apply to the entire mapped page. If two data regions need different permissions but fall within the same huge page, the system may have to split the mapping or accept coarser protection granularity.

For example, a 2 MiB page containing both code and data would make it difficult to apply R-X to one part and RW- to the rest while keeping a single large-page mapping. The kernel and loader must lay out or split mappings appropriately to uphold protection policies.

Thus, huge pages represent a trade-off between address translation performance, memory footprint, and permission granularity.

## 15. TLB and permission changes

The TLB caches address translations along with permission attributes. If the kernel modifies a PTE's permissions while a core still uses a stale TLB entry, the CPU could continue enforcing old permissions for a period of time.

Therefore, when changing mappings or permissions, the kernel must use proper synchronization mechanisms:

1. Update the page table.
2. Invalidate the relevant TLB translation on the current core.
3. If the mapping is used on other cores, send a TLB shootdown request or equivalent mechanism.
4. Ensure cores do not continue accessing with old permissions before the operation is considered complete.

TLB shootdowns have a cost, especially on multi-core systems. Operating systems try to batch or optimize mapping changes to reduce synchronization overhead.

## 16. Diagnosing memory permission errors

When a program encounters a segmentation fault or access violation, investigate with these questions:

1. Was the failing instruction a load, store, or instruction fetch?
2. Which virtual address was accessed?
3. Does the page have a valid mapping?
4. What are the current R, W, X permissions?
5. Did the access occur in user or supervisor mode?
6. Was the fault not-present or a protection violation?
7. Is the memory region related to CoW, stack growth, a memory-mapped file, or JIT?
8. Is there a use-after-free, out-of-bounds access, bad pointer, or corrupted data?

On Linux, useful tools include:

~~~sh
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
dmesg
~~~

In GDB:

~~~text
run
bt
info registers
x/i $pc
info proc mappings
~~~

`/proc/<pid>/maps` shows mapping regions and common permission flags such as `r`, `w`, `x`, `p`, or `s`. `/proc/<pid>/smaps` provides additional detail on each region. Appropriate permissions are required to inspect another process's information.

When investigating, distinguish page permission errors from application logic bugs. For instance, writing to a read-only region may be a design bug; however, a CoW fault following `fork` is valid behavior handled by the kernel.

## 17. Common design mistakes and misconceptions

- **"A page fault is always a fatal error."** Demand paging and CoW can generate valid page faults that the kernel handles.
- **"A read-only page can never be written."** CoW can use protection faults to allocate a writable copy and retry the instruction.
- **"R/W/X are represented identically on every CPU."** Permission encoding depends on the ISA; x86 uses NX to forbid execution, while RISC-V has dedicated R/W/X bits.
- **"File permissions completely determine memory access permissions."** File permissions and mapping permissions are two separate control layers.
- **"NX alone is enough to protect a program."** NX must be combined with W^X, ASLR, input validation, memory safety, and other mechanisms.
- **"Each variable has its own set of permissions."** The MMU typically enforces permissions per page; multiple variables can share one page.
- **"Changing a PTE takes effect immediately on all cores."** TLBs can hold stale translations; the kernel must coordinate and invalidate appropriately.
- **"Huge pages are always better."** Large pages reduce TLB pressure but make permission and memory management granularity coarser.

## 18. Key takeaways

- The MMU translates virtual addresses to physical addresses and checks access permissions via page tables.
- R/W/X permissions control reading data, writing data, and fetching instructions for execution.
- PTEs hold physical frame addresses alongside status and permission bits; representations differ across x86, ARM, and RISC-V.
- User/supervisor permissions separate application pages from kernel-only regions.
- NX/XD/XN prohibit execution from data pages; W^X avoids pages that are simultaneously writable and executable.
- Page faults can result from non-present pages or permission violations; the kernel classifies and handles them by cause.
- Copy-on-write intentionally uses protection faults to create private page copies upon write operations.
- `mmap` and `mprotect` allow programs to request or change mapping permissions within OS limits.
- Guard pages, ASLR, RELRO, and other mechanisms add defense-in-depth layers.
- Page table modifications must coordinate with the TLB, including other cores sharing the same mapping.
- Permissions are managed at page granularity, so protection granularity depends on page size and mapping layout.
