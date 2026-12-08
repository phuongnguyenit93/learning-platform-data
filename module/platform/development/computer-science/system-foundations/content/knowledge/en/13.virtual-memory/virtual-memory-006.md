# Valid Page Faults, Access Violations, and the Page Fault Handling Process

When a program reads or writes a virtual address, the CPU and MMU must determine whether that address is mapped to RAM and check access permissions. If the operation cannot complete under the current page table, hardware raises a **page fault** to transfer control to the kernel. A page fault does not mean the program has a bug: it can be a normal step of demand paging, loading a page from a file, allocating a zero-filled page, or copy-on-write. Only when the kernel determines the access is invalid or unrecoverable does the program receive an error such as **SIGSEGV** on Linux.

The key is distinguishing three things: **an address that does not yet have a resident physical page**, **an address with a mapping that requires special handling**, and **an access that violates permissions or falls outside valid regions**. The same hardware exception can lead to the kernel successfully loading a page, copying a page, growing a stack, or terminating the process.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects virtual addresses, page tables, the TLB, the MMU, physical memory, filesystems, swap, and operating system protection mechanisms. We will trace the path of a page fault, distinguish valid faults from access violations, examine `mmap()`/`mprotect()` examples, and learn how to diagnose memory errors in real programs.

## 1. What is a page fault?

A **page fault** is an exception raised when the CPU cannot complete a memory access under the current mapping state and permissions. In a paging system, the MMU translates virtual addresses to physical addresses using page tables; if translation or permission checking fails, the CPU signals the kernel.

A page fault can occur when:

- A page belongs to a valid address region but has not yet been loaded into RAM.
- A page is mapped to a file whose contents are not yet in the page cache.
- A page was swapped out and must be read back in.
- A page is marked copy-on-write; the first write needs to create a private copy.
- The stack needs to grow within limits permitted by the operating system.
- An access violates read/write/execute permissions or the address does not belong to any valid mapping region.

Therefore, a page fault is a **notification and recovery mechanism**, not a name for every programming bug. The kernel inspects the cause and decides whether it can resolve the fault or must report an error to the process.

### Page fault vs. TLB miss

The TLB is a cache storing virtual-to-physical address translations. If the CPU does not find a translation in the TLB, the MMU can perform a page-table walk to locate the mapping. If the page table holds a valid mapping and matching permissions, the MMU loads the translation into the TLB and resumes the access without raising a page fault.

A page fault can occur when a page-table walk detects an invalid mapping or disallowed permissions; some protection faults can also be detected from translations and permissions already cached in the TLB. Thus:

- **TLB miss:** translation not found in the TLB; can be resolved entirely in hardware.
- **Page fault:** exception signaling that the current mapping or permissions are insufficient to complete the access; the kernel must inspect and handle it.

Frequent TLB misses can slow down memory accesses, but do not mean page faults or disk reads are occurring.

## 2. Virtual addresses, page tables, and access permissions

Each process typically has its own virtual address space. This space is divided into pages; physical RAM is divided into page frames. The page table describes which virtual page maps to which frame and its corresponding access permissions.

A page-table entry (PTE) typically contains or references:

- The present/valid state of the mapping.
- The physical frame number or mapping information.
- Read, write, and execute permissions.
- User/supervisor attributes.
- Accessed and dirty states (architecture-dependent).
- Other cache, sharing, or protection attributes.

~~~text
Virtual address
      |
      v
  Page table
      |
      +-- PTE present + permission OK --> Physical frame --> RAM
      |
      +-- PTE not present / permission fault
                         |
                         v
                    Page fault
                         |
                         v
                    Kernel handler
~~~

A non-present PTE does not necessarily mean the address is invalid. The kernel may know the page belongs to a valid region and can reconstruct its contents from a file, swap, or by allocating a zero-filled page. A present PTE also does not mean every operation is allowed: for instance, a read-only page will raise a fault if the program writes to it.

### Virtual Memory Area (VMA)

On Linux, the kernel manages virtual address regions using Virtual Memory Area (VMA) structures. Each region describes a contiguous address range with attributes such as:

- Start and end addresses.
- Read, write, execute permissions.
- Mapping type: anonymous or file-backed.
- File and offset if it is a file-backed mapping.
- Sharing, privacy, and related policy attributes.

A VMA describes a **valid address region and its semantics**. A PTE describes mapping state at the page level. A VMA can exist while some pages inside it do not yet have present PTEs; the first access can trigger a valid page fault.

## 3. Classifying page faults: valid vs. invalid

In practice, faults should be classified by whether the kernel can resolve the access.

### Valid fault (resolvable fault)

The address belongs to a valid mapping region and the operation can be satisfied once the kernel completes an action:

- Allocate a new physical page and zero-fill it for anonymous memory.
- Read page contents from a file or the page cache.
- Read back a page that was swapped out to secondary storage.
- Create a private copy due to copy-on-write.
- Update permission state or page tables according to valid rules.
- Grow the stack if the access falls within permitted bounds.

After resolving the fault, the kernel updates the mapping/PTE and the CPU retries the faulting instruction.

### Invalid fault (unresolvable fault)

The address does not belong to a valid mapping region, or the operation violates permissions that the kernel has no valid mechanism to allow:

- Dereferencing a NULL pointer or an uninitialized pointer.
- Accessing an address region that was `munmap()`ed.
- Writing to a read-only mapping without copy-on-write.
- Executing code from a non-executable (NX) page.
- Accessing user memory out of bounds or via a bad address.

The kernel typically delivers a signal or exception to the process, such as Linux `SIGSEGV`. Certain scenarios involving file mappings can lead to `SIGBUS`, such as accessing a region of a file mapping beyond the currently valid file extent or encountering backing device errors.

### The same hardware fault can have different outcomes

A write to a read-only PTE can be:

- **Valid:** the page is marked copy-on-write; the kernel allocates a private copy and then permits the write.
- **Invalid:** the mapping is genuinely read-only; the kernel denies it and reports an access violation.

Therefore, you cannot conclude "writing to a read-only page is always a program bug" without knowing the mapping policy.

## 4. General path when a page fault occurs

A memory access typically passes through these steps:

1. A CPU instruction generates a virtual address to read, write, or execute.
2. The MMU checks the TLB; on a miss, it performs a page-table walk.
3. If the mapping or permissions are not satisfied, hardware raises a page-fault exception.
4. The CPU enters the exception handler at the appropriate privilege level and saves necessary state; if the fault occurred in user mode, the CPU switches to kernel mode.
5. The kernel identifies the faulting address, access type, and process context.
6. The kernel looks up the virtual memory area and checks whether the address/permissions are valid.
7. If the fault is recoverable, the kernel allocates or loads the page, updates the PTE, and synchronizes the TLB as needed.
8. The kernel returns to the interrupted context (user mode or kernel mode); the CPU retries the faulting instruction.
9. If unrecoverable, the kernel reports an error to the process or handles a kernel error depending on context.

~~~mermaid
flowchart TD
    A["CPU accesses virtual address"] --> B["MMU: TLB lookup / page-table walk"]
    B --> C{"Mapping and permissions valid?"}
    C -->|Yes| D["Access RAM"]
    C -->|No| E["Page-fault exception"]
    E --> F["Kernel saves state, reads fault address"]
    F --> G{"Address in valid region?"}
    G -->|No| H["Report error to process: SIGSEGV/SIGBUS..."]
    G -->|Yes| I{"Cause recoverable?"}
    I -->|Yes| J["Allocate/load/copy page, update PTE"]
    J --> K["Update or invalidate TLB if needed"]
    K --> L["Return and retry instruction"]
    I -->|No| H
~~~

The kernel does not necessarily read from disk on every page fault. Some faults only need a RAM page allocated, metadata updated, or an existing page copied. If I/O is needed, the process may have to sleep waiting on the device and be woken up when data is ready.

## 5. What does hardware report to the kernel?

A page fault is a hardware-generated exception, though details depend on the CPU architecture.

### Example on x86/x86-64

On x86, page faults use exception vector 14. The CPU stores the faulting linear address in the CR2 register and provides an error code describing the access type/fault condition. The kernel uses this information together with page table and VMA state to classify the fault.

Some fundamental bits in the error code:

| Bit | Common name | High-level meaning |
|---|---|---|
| P (bit 0) | Present | 0: fault due to non-present page; 1: protection violation on an existing mapping |
| W/R (bit 1) | Write/Read | 1: write access; 0: read access |
| U/S (bit 2) | User/Supervisor | 1: access from user mode; 0: access from supervisor mode |
| RSVD (bit 3) | Reserved bit | 1: invalid reserved bit detected in a page-table entry |
| I/D (bit 4) | Instruction fetch | 1: fault during instruction fetch for execution |

Modern CPUs add bits related to protection keys, shadow stacks, SGX, or other features. Do not assume the error code consists solely of these five bits on every CPU.

### Other architectures

ARM/AArch64 and other architectures also have translation faults, access-flag faults, and permission faults, though syndrome encodings, fault address registers, and exception flows differ from x86. The general principle remains the same: hardware supplies the faulting address and access type; the kernel checks mappings and permissions to decide recovery.

## 6. Demand-zero: allocating a page on first touch

When an application requests an anonymous memory region, the operating system can simply record the virtual address range without allocating physical frames right away. The first time the program reads or writes a page, a page fault occurs. The kernel allocates a new frame, clears its contents to zero to avoid leaking another process's data, sets the PTE, and resumes.

This is **demand-zero paging**. It lets the operating system avoid dedicating RAM to pages the application declares but never uses.

For example, a process allocates a 1 GiB memory region but only touches 10 MiB. With on-demand allocation, the operating system only needs to allocate the touched pages, plus overhead and auxiliary pages.

Some systems share a single read-only zero page for reads of unwritten anonymous memory; when a write occurs, the kernel allocates a private page. This is an implementation optimization, not a mandatory requirement of every operating system.

### Example with anonymous mmap on Linux

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    size_t length = 16 * 1024 * 1024;
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }

    char *memory = mmap(NULL, length,
                        PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS,
                        -1, 0);
    if (memory == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    printf("page size = %ld bytes\n", page_size);
    memory[0] = 42;  // first touch may trigger a demand-zero fault
    printf("first byte after write = %d\n", memory[0]);

    if (munmap(memory, length) != 0) {
        perror("munmap");
        return 1;
    }
    return 0;
}
~~~

`mmap()` succeeding does not mean all 16 MiB already have private physical frames. Untouched pages may not be physically backed yet. The first read/write to each page can trigger a fault and allocate pages on demand. Exact behavior depends on the kernel, overcommit settings, page size, and active optimizations.

## 7. File-backed page faults: loading data from files

A memory region can be mapped from a file using `mmap()`. The kernel can create a VMA for the file-backed region without immediately reading all data into RAM. When the program touches a non-resident page, a page fault causes the kernel to look up the corresponding page in the page cache or read from the filesystem/storage.

High-level flow:

1. Compute the file offset corresponding to the virtual page.
2. Verify that the file and mapping are still valid.
3. Look up the page in the page cache.
4. If absent, ask the filesystem/block layer to read the data.
5. Once data is ready, map the frame into the page table.
6. Resume the faulting instruction.

If the page is already in the page cache, the fault can be resolved without reading from the storage device. If it must wait on I/O, this is typically counted as a major page fault on Linux.

### MAP_SHARED and MAP_PRIVATE

- `MAP_SHARED`: processes mapping the same file can observe changes according to shared mapping rules; writes can dirty pages in the page cache and be written back to the file under system policy.
- `MAP_PRIVATE`: changes by the process are private; writing to a file-backed page can trigger copy-on-write to create a private anonymous page.

Do not assume a write to `MAP_SHARED` means the data is already durable on the device. Durability also depends on `msync()`, `fsync()`, the filesystem, and the storage contract.

## 8. Swap-in: reloading a page pushed out to secondary storage

When RAM pressure rises, the operating system can reclaim some pages. Modified anonymous pages can be written out to swap; the PTE can then store information enabling the kernel to locate the page in swap rather than a current RAM frame.

If the process accesses that page again:

1. The MMU raises a page fault because the page is no longer present.
2. The kernel recognizes the swap entry state.
3. The kernel locates the corresponding slot and requests reading the data from swap.
4. Data is loaded into a RAM frame.
5. The kernel updates the PTE and TLB.
6. The process resumes.

Swap-in usually requires I/O, making page faults much slower than demand-zero or copy-on-write. If the system continually swaps pages out and back in because the working set exceeds RAM, it can fall into **thrashing**: most time is spent paging rather than doing useful work.

Not every non-present page is in swap. A page may be reconstructed from a file, allocated zero-filled, or have no valid mapping.

## 9. Copy-on-write: a valid page fault on write

Copy-on-write (COW) allows multiple mappings to share a physical page as long as none modifies it. When a process needs to write, the kernel creates a private copy and switches that process's mapping to the copy.

A classic example is `fork()` on Unix-like systems:

1. The parent process calls `fork()`.
2. The child process receives a logically similar address space to the parent.
3. Many pages can be mapped by both processes to the same physical frame and marked read-only to trap writes.
4. When either side writes, the CPU raises a protection page fault.
5. The kernel identifies the mapping as COW, allocates a new frame, and copies the contents.
6. The kernel updates the writer's PTE to writable/private; the other side continues using the old page.

~~~mermaid
flowchart TD
    A["fork(): parent and child"] --> B["Map the same frame"]
    B --> C["PTE read-only / COW"]
    C --> D["Child writes to page"]
    D --> E["Protection page fault"]
    E --> F["Kernel allocates new frame and copies data"]
    F --> G["Child maps new frame, writable"]
    B --> H["Parent keeps using original frame"]
~~~

COW is an important example showing that a protection fault is not necessarily an access violation. Hardware only knows the write is disallowed by the current PTE; the kernel knows it is a COW mapping and can resolve it validly.

### COW with MAP_PRIVATE

A `MAP_PRIVATE` file mapping can also use COW. Initially, pages are read from the file and shared via the page cache; when the process writes, the kernel creates a private anonymous page for the process. Modifications are not written back to the original file through this mapping.

## 10. Stack growth and guard pages

A thread's stack typically grows upward or downward per architectural convention. The kernel can allocate additional pages when an access touches a valid stack expansion region. A guard page is placed to detect accesses beyond the stack limit or protected region.

A page fault near the end of the stack can be:

- A valid fault to grow the stack within permitted bounds.
- A stack overflow if the access hits the guard region or resource limit.
- A bad pointer access unrelated to stack growth.

Not all architectures or operating systems expand stacks the same way. On Linux, the stack region is described in a VMA and the kernel applies limits/heuristics to avoid mistaking an arbitrary distant access for a valid stack growth request.

## 11. Access violation: memory access errors

An access violation occurs when a read, write, or execute operation is not permitted. Common causes include:

- **Invalid address:** a pointer points to an unmapped address.
- **Read-only violation:** writing to a read-only page that is not COW.
- **Execute violation:** executing code on an NX/no-execute page.
- **User/supervisor violation:** user mode accessing a kernel-only page.
- **Use-after-free:** a program continues using a pointer after the memory region was freed or its mapping revoked.
- **Buffer overrun:** accessing past an object's bounds, potentially hitting an unmapped region or another region without suitable permissions.

Hardware only detects violations at page/permission granularity. A logic bug such as writing past the end of an array while staying on the same page may not raise a page fault; the program can silently corrupt data. Therefore, page protection does not replace object-level bounds checks and memory error detectors.

### Example: writing to a read-only region

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    char *p = mmap(NULL, (size_t)page_size,
                   PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS,
                   -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    p[0] = 'A';
    if (mprotect(p, (size_t)page_size, PROT_READ) != 0) {
        perror("mprotect");
        munmap(p, (size_t)page_size);
        return 1;
    }

    puts("Mapping is now read-only.");
    /* p[0] = 'B';  // uncomment to demonstrate SIGSEGV */

    munmap(p, (size_t)page_size);
    return 0;
}
~~~

After `mprotect(PROT_READ)`, the mapping no longer has write permission. Uncommenting the write line will typically cause the program to receive `SIGSEGV` on Linux. This is an error demonstration; run it in a test process because the process may be terminated.

## 12. From page fault to SIGSEGV, SIGBUS, and application exceptions

On Linux, when the kernel cannot resolve a fault in user address space, it can send a signal:

- **SIGSEGV:** invalid address access or protection violation.
- **SIGBUS:** bus error or certain file-mapping access errors, such as a page lying beyond the current file size.

A signal handler can be installed to log or take limited actions, but you should not arbitrarily try to keep running after a serious memory error. Program data and state may already be corrupted.

On Windows, memory access errors are typically represented as exceptions such as `STATUS_ACCESS_VIOLATION` (`0xC0000005`). Error-reporting mechanisms differ across operating systems, though the underlying cause is still usually an invalid address or invalid access permission.

### Why SIGSEGV does not always mean hardware segmentation

The name `SIGSEGV` comes from segmentation violation, yet on modern paged systems, the signal can be sent after many kinds of page faults. The signal name is an operating system interface; it does not imply the CPU is necessarily using classic hardware segmentation.

## 13. Major faults and minor faults on Linux

Linux typically classifies page faults according to whether I/O is required to bring data into RAM:

- **Minor page fault:** the kernel resolves the fault without reading data from a storage device. Examples include allocating a zero-filled page, COW, or finding the needed page already in the page cache.
- **Major page fault:** I/O is required to load the page, such as reading a page from a file or swap.

The names minor/major describe I/O cost in operating system statistics, not bug severity. A minor fault still incurs kernel overhead and can affect latency; a major fault is not always extremely slow if the device or data is cached at another layer, but often carries significant I/O wait potential.

### Viewing fault statistics

`getrusage()` can report minor and major fault counts for a process:

~~~c
#include <sys/resource.h>
#include <stdio.h>

int main(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        perror("getrusage");
        return 1;
    }

    printf("minor faults: %ld\n", usage.ru_minflt);
    printf("major faults: %ld\n", usage.ru_majflt);
    return 0;
}
~~~

These counters are typically cumulative from process start or per the selected scope; to measure a specific section, sample before and after that section and take the difference. Check operating system documentation because exact accounting details can vary.

## 14. Page faults in user mode and kernel mode

A page fault can occur while the CPU is executing user code or kernel code. The two cases have different consequences:

- **User-mode fault:** the kernel usually checks the VMA and either loads the page or sends a signal to the process.
- **Kernel-mode fault:** can be a valid kernel access to a non-resident user memory region, or a serious bug where the kernel dereferences a bad pointer.

Kernels usually have special handling paths for copying data between user space and kernel space, such as `copy_from_user()`/`copy_to_user()` on Linux. These functions must handle invalid user pointers or non-ready pages without letting an application bug crash the kernel.

If the kernel accesses an invalid kernel address outside safely handled regions, the system can trigger an oops or panic. Thus, page faults do not always affect only the faulting user process.

## 15. TLB, page table updates, and synchronization after fault handling

When the kernel allocates a frame or changes permissions, it updates the page table. However, CPUs may still hold stale translations in their TLBs. The kernel must ensure cached translations do not cause subsequent accesses to use outdated mappings or permissions.

Synchronization steps can include:

- Writing the new PTE with appropriate memory ordering.
- Invalidating the relevant TLB entry on the current CPU.
- Issuing a TLB shootdown to other CPUs using the same address space when needed.
- Synchronizing page-table updates per architectural requirements.
- Reclaiming a frame only after ensuring no CPU or device can still access the old mapping.

In multi-threaded processes, multiple CPUs can share an address space. Page table updates therefore require coordination with other CPUs to prevent one thread from continuing to use a stale translation after permissions were revoked.

TLB shootdown overhead can be substantial if the system frequently modifies mappings across many CPUs. This is one reason kernels try to batch page table updates and avoid unnecessary changes.

## 16. Page faults and performance

A page fault is usually much more expensive than a normal RAM access because it requires trapping into the kernel, checking mappings, updating page tables, and potentially waiting for I/O. Cost depends on the cause:

| Fault type | Typical work required | Relative cost |
|---|---|---|
| Demand-zero | Allocate frame, zero-fill, update PTE | Kernel overhead; usually no storage I/O |
| COW | Allocate frame, copy contents, update mapping | Depends on page size and copy cost |
| File-backed, page cache hit | Locate cached page and map into process | No storage read on cache hit |
| File-backed, cache miss | Read data from filesystem/storage | May wait on I/O |
| Swap-in | Read page from swap and update mapping | Can have high I/O latency |
| Protection violation | Check permissions then report error | Process may stop; mapping not recovered |

### Working set and thrashing

The working set is the set of pages a workload actively needs over a time interval. If the processes' working sets exceed available RAM, the operating system may continuously reclaim and reload pages. Major faults rise, I/O increases, throughput drops, and latency spikes.

Ways to reduce pressure:

- Reduce the number of processes or concurrency level.
- Reduce memory footprint and avoid retaining unnecessary data.
- Improve locality, access data in clusters, and reuse pages.
- Adjust memory limits or add RAM when appropriate.
- Consider huge pages for workloads with suitable patterns, without treating them as a universal fix.

## 17. Huge pages and page size

Page size affects the number of PTEs, TLB reach, and mapping management cost. Large pages can reduce the number of page table entries and increase the address range covered by the TLB, yet can also waste memory if the workload touches only a small fraction of a page.

Huge pages can reduce TLB pressure in workloads accessing large, contiguous memory regions. However:

- Allocating large pages requires suitable contiguous physical RAM or Transparent Huge Pages.
- Copy-on-write on large pages can incur higher copy costs.
- Fragmentation and reclamation can become more complex.
- Not every mapping or workload benefits.

Page faults still occur with huge pages if the mapping is not resident or permissions are violated. Multi-level paging mechanics and handling depend on the architecture, kernel, and configuration.

## 18. Diagnosing page faults on Linux

### Viewing process memory maps

~~~bash
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
~~~

`maps` lists address ranges, `rwx` permissions, shared/private type, offsets, and file backing. `smaps` provides further statistics such as RSS, PSS, dirty pages, and huge page information per region.

### Viewing memory status and faults

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/stat
~~~

`status` shows human-readable memory fields such as `VmSize`, `VmRSS`, `VmData`, `VmStk`, and `VmSwap` if present. `stat` contains numeric fault counters; when parsing programmatically, handle the `comm` field format properly as it may contain spaces and parentheses.

### Using time and resource usage

~~~bash
/usr/bin/time -v ./program
~~~

On many Linux distributions, the output includes `Minor (reclaiming a frame) page faults` and `Major (requiring I/O) page faults`. These are cumulative counts for the run and do not pinpoint the exact line of code causing faults.

### Using perf

~~~bash
perf stat -e page-faults,minor-faults,major-faults ./program
~~~

Supported events and permissions in `perf` depend on the kernel, PMU configuration, and security policies. Check supported events on the target machine. If you need to locate fault sites, appropriate profiling/tracing can be used, keeping overhead in mind.

### Checking error logs

~~~bash
dmesg | tail -n 50
journalctl -k -b
~~~

The kernel may log OOM kills, device errors, page allocation failures, or fatal faults. Not every valid page fault is logged; lack of logs does not mean no faults occurred.

## 19. Hands-on example: observing demand paging

The following program allocates an anonymous memory region and touches one byte in each page. It prints the page fault count before and after to illustrate demand paging.

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <sys/resource.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static long minor_faults(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        perror("getrusage");
        exit(1);
    }
    return usage.ru_minflt;
}

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }
    size_t pages = 4096;
    size_t length = pages * (size_t)page_size;

    char *p = mmap(NULL, length, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    long before = minor_faults();
    for (size_t i = 0; i < pages; ++i) {
        p[i * (size_t)page_size] = 1;
    }
    long after = minor_faults();

    printf("page size: %ld\n", page_size);
    printf("minor faults during touch: %ld\n", after - before);

    munmap(p, length);
    return 0;
}
~~~

Compile and run:

~~~bash
cc -O0 -Wall -Wextra -o demand_fault demand_fault.c
./demand_fault
~~~

Observed fault counts can differ from the page count because the kernel may allocate in batches, use huge pages, have auxiliary mappings, or apply other optimizations. To make experiments easy to interpret, run a fresh process, keep region size moderate, and record page size, kernel, huge page configuration, and before/after counters.

## 20. Common misconceptions when reading page faults

| Misconception | Accurate understanding |
|---|---|
| Every page fault is a program bug | Demand-zero, file-backed paging, swap-in, and COW are recoverable faults |
| A TLB miss is a page fault | A TLB miss can be resolved via page-table walk without entering the kernel |
| A non-present PTE means the address is definitely invalid | The mapping may be valid while the page is non-resident or in swap/file state |
| Writing to a read-only page is always an access violation | A COW mapping can raise a valid protection fault that the kernel resolves |
| SIGSEGV always means the CPU uses segmentation | The signal is an OS interface; the cause can be page protection or an invalid mapping |
| Minor faults take no time | They still involve an exception, kernel work, and page table/TLB updates |
| A major fault is always a severe error | Major describes needing I/O statistically, not bug severity |
| Touching one byte always causes one fault and one frame | Batch allocation, page size, caching, and huge pages can change observed counts |
| Adding RAM fixes every SIGSEGV | SIGSEGV caused by bad pointers or invalid permissions is not fixed by adding RAM |
| Every memory bug appears at the exact faulting line | Memory corruption can happen earlier and only trigger an invalid access later |

## 21. Workflow for investigating access violations

When a program crashes due to a memory access error, investigate in order:

1. **Gather information:** signal/exception, fault address, access type (read/write/execute), PID/TID, and stack trace.
2. **Identify the memory region:** use a debugger and `/proc/<pid>/maps` to see which mapping contains the address.
3. **Check permissions:** does the region have `r`, `w`, `x`; were there recent `mprotect()` or `munmap()` calls?
4. **Check object lifetime:** was the pointer freed, out of scope, or invalidated?
5. **Check bounds:** did indices, offsets, buffer sizes, or pointer arithmetic go out of bounds?
6. **Check concurrency:** could one thread free or change a mapping while another thread accesses it?
7. **Distinguish causes:** null dereference, use-after-free, buffer overrun, stack overflow, bad file mapping, or COW?
8. **Reproduce under control:** use sanitizers, debuggers, or small tests to isolate; do not rely on adding RAM or randomly changing timing.

Tools such as AddressSanitizer, UndefinedBehaviorSanitizer, Valgrind, or debuggers can catch many object-level bugs before they cause page faults. They complement MMU page protection.

## 22. Checklist for analyzing a page fault

- [ ] Which valid VMA/mapping does the fault address belong to?
- [ ] Is the operation a read, write, or execute?
- [ ] Is the page already present in the page table?
- [ ] Is this demand-zero, file-backed, swap-in, COW, or stack growth?
- [ ] Is storage I/O required, or can it be resolved from RAM/page cache?
- [ ] Do the current permissions allow the operation?
- [ ] If the fault was recovered, have the PTE and TLB been updated synchronously?
- [ ] If unrecoverable, did the process receive `SIGSEGV`, `SIGBUS`, or an equivalent exception?
- [ ] How did minor/major fault counters change during the measurement window?
- [ ] Are there signs of the working set exceeding RAM or thrashing?
- [ ] Is the error page-level protection or an object/buffer-level logic bug?
- [ ] Can it be reproduced with a debugger or sanitizer?

## 23. Connection to virtual memory and process protection

Page faults are the meeting point between memory management hardware and operating system memory policies. The MMU checks mappings and permissions; the CPU raises an exception when it cannot proceed; the kernel uses VMAs, page tables, filesystems, swap, and allocators to decide whether to allocate pages, load data, copy for COW, or deny access.

A valid fault can be the normal cost of demand paging. A protection fault can be a necessary step for copy-on-write. An unrecoverable access violation usually indicates a bad pointer, revoked mapping, or unsuitable permissions. Understanding these distinctions clearly separates paging latency from genuine memory bugs, while explaining how the operating system protects address spaces between processes.
