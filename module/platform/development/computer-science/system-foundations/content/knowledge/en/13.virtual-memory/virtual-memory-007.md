# Demand Paging, Prepaging, and Shared Pages

Not every byte of a program needs to reside in RAM the moment a process starts running. A large application may contain many functions, libraries, and data regions of which only a fraction is used at any given time. If the operating system loaded all pages upfront, it could waste RAM and time reading data the program might never need.

**Demand paging** allows the operating system to bring a page into RAM only when the process actually accesses that page. When an address is accessed while the page is not yet present in physical memory, the CPU raises a **page fault** for the kernel to handle. The kernel determines where the valid page resides, loads or creates its contents, updates the page table, and lets the instruction resume.

To reduce latency when upcoming pages can be predicted, the operating system or runtime can perform **prepaging**: bringing a group of pages into RAM before the program requests each one individually. In addition, multiple processes can map the same physical page via **shared pages**, such as read-only library code or shared memory regions used to exchange data.

These three mechanisms solve related yet distinct problems:

- Demand paging defers loading a page until needed.
- Prepaging loads predicted future pages ahead of time to reduce future page faults.
- Shared pages allow multiple virtual mappings to reference the same physical frame, reducing duplicate RAM usage or supporting inter-process communication.

## 1. Virtual pages and physical pages

In a virtual memory system, processes use virtual addresses. The MMU (Memory Management Unit) translates virtual addresses to physical addresses based on page tables managed by the operating system.

A process's address space is divided into **virtual pages**. RAM is divided into **page frames** of matching size. When a virtual page is present in RAM, the page table holds the information needed to identify the corresponding physical frame and its access permissions.

Illustrative example:

    Process A virtual address space
    +---------------------+
    | Virtual page 0      | ----+
    +---------------------+     |
    | Virtual page 1      | --+ |
    +---------------------+   | |
    | Virtual page 2      |   | |
    +---------------------+   | |
                              | |
                              v v
    RAM                   +-----------+
                          | Frame 4   | <- page 0
                          +-----------+
                          | Frame 7   | <- page 1
                          +-----------+
                          | Frame 9   | <- another page
                          +-----------+

A virtual page does not always have a corresponding frame in RAM. It may:

- Not yet have an allocated frame because it has not been accessed.
- Have its contents in a mapped file or backing store.
- Have been pushed out to swap space if it is a swappable anonymous page.
- Be a demand-zero page that will be created and initialized on first access.
- Be invalid according to the process's address ranges or access permissions.

A common page size on many systems is 4 KiB, though architectures and operating systems may support multiple page sizes. Examples in this lesson use 4 KiB pages for illustration, not as a mandatory assumption.

### 1.1. Page table entry

A page table entry (PTE) may contain:

- The physical frame address or page locator information.
- A present/valid bit indicating whether the mapping is currently present in RAM as represented by the architecture.
- Read, write, and execute permissions.
- A user/supervisor bit or privilege rights.
- Accessed/referenced and dirty/modified bits on architectures that support them.
- Additional state supporting copy-on-write, sharing, or operating system management.

PTE details differ across architectures. When a page is not present, the operating system may use metadata outside the PTE or a custom encoding to determine how to restore the page.

### 1.2. TLB and page faults are two different things

The TLB (Translation Lookaside Buffer) is a cache of virtual-to-physical mappings. If a mapping is absent from the TLB, the CPU can consult the page table. A **TLB miss** is not automatically a page fault: if the PTE is valid and the page is in RAM, hardware can load the mapping into the TLB and proceed.

A **page fault** occurs when the access requires kernel intervention—such as a non-resident page, unsuitable permissions, or COW handling. A page fault can be valid and resolved successfully; it does not mean the program has crashed.

## 2. What is demand paging?

Demand paging is a policy of loading a page into RAM only when an access requires that page. When a process starts, the operating system can set up virtual address regions and mapping metadata without reading all corresponding contents into RAM.

For example, a program has a large executable with many functions. At startup, the loader sets up mappings for the executable's segments and libraries. When the CPU first executes a function in a non-resident page, a page fault occurs and the kernel loads the code page from the file-backed mapping into RAM.

Demand paging helps:

- Reduce startup time if only part of the program is used.
- Reduce RAM dedicated to untouched pages.
- Allow running programs with address spaces larger than current physical RAM.
- Share and cache file-backed pages across multiple processes.

In return, the first access to a page can incur page fault latency and, if storage must be read, I/O latency.

### 2.1. Types of pages that can be demand-paged

**File-backed pages:** page contents come from an executable, shared library, or memory-mapped file. If a clean page is evicted from RAM, the operating system can usually re-read it from the backing file.

**Anonymous pages:** pages without direct file backing, commonly used for the heap, stack, or anonymous memory regions. When allocating a page for the first time, the operating system can provide a zero-filled page. If the page is pushed out of RAM and its contents must be preserved, the system can use swap or an equivalent mechanism.

**Demand-zero pages:** pages logically allocated whose initial contents must be zero. The operating system can defer allocating a private frame until the first access; multiple zero pages may reference a single read-only zero page prior to being written, depending on the implementation.

### 2.2. Lazy allocation

Lazy allocation defers physical resource allocation until actually needed. For instance, an application requests a large heap region without touching every page. The kernel can record that the address range is logically allocated without immediately assigning physical frames for the whole region.

When the program writes to a page lacking a frame, a page fault triggers frame allocation, appropriate initialization, and mapping updates. This avoids wasting RAM on unused regions.

Do not confuse allocating virtual addresses with having all RAM committed immediately. Also do not assume all operating systems and allocators commit memory identically; overcommit and commit-charge policies vary across platforms.

## 3. Path of a page fault

When the CPU accesses a virtual address and encounters a condition needing handling, it transfers control to the kernel via the corresponding exception/trap. The kernel checks the address, permissions, and mapping state.

High-level flow:

    Instruction accesses virtual address
              |
              v
       MMU checks mapping
              |
       Page not resident
              |
              v
          Page fault
              |
              v
       Kernel verifies region
          /             \
      Invalid          Valid
          |               |
          v               v
     Report error    Locate page contents
                      /       \
                 RAM/cache    Storage/zero
                      \       /
                       v     v
                   Allocate frame
                       |
                       v
                  Update PTE
                       |
                       v
                Resume instruction

Actual steps vary by fault type, architecture, filesystem, swap, and memory policies.

### 3.1. Verifying address and permissions

First, the kernel determines whether the accessed address belongs to a valid region of the process. Then it checks the access type:

- Reading from a readable region.
- Writing to a writable region.
- Executing instructions from an executable region.

If a program writes to a read-only page or executes from a disallowed region, the fault can become a protection error rather than a valid page load request. On Unix-like systems, the process typically receives a signal such as `SIGSEGV` or `SIGBUS` depending on the cause and platform semantics.

### 3.2. Locating or creating page contents

If the region is valid but the page is not yet resident, the kernel identifies the content source:

- File-backed page: look up in the page cache; if missing, read from file/storage.
- Never-used anonymous page: allocate a zero-filled page.
- Swapped-out anonymous page: read contents from swap.
- COW page: create a private copy on write, or handle per active sharing rules.

If no free frames remain, the kernel may need to select another page to reclaim. If the selected page is dirty and lacks an up-to-date backing copy, the system may need to write contents out to storage before reusing the frame.

### 3.3. Updating the mapping and resuming

Once contents are in a frame, the kernel updates the page table entry with the frame address and appropriate permissions. Depending on the architecture, the TLB may be updated or the next access will reload the translation.

The faulting instruction is typically re-executed after successful handling. From the program's viewpoint, execution continues as if data were ready, even though latency for that access may be high.

## 4. Minor page faults and major page faults

Operating systems usually distinguish page faults requiring storage I/O from faults that can be resolved without reading the page from a storage device.

**Minor page fault (soft fault):** the kernel handles the fault without reading page data from storage. Examples:

- Mapping a page already in the page cache into the process's address space.
- Allocating a zero-filled page from RAM.
- Handling certain mapping updates or copy-on-write where needed data is already in RAM.

**Major page fault (hard fault):** requires I/O to retrieve page contents from storage, such as reading a file-backed page absent from the page cache or reading an anonymous page from swap.

Exact names and counters depend on the operating system. On Linux, tools can report minor/major faults according to kernel and process accounting.

### 4.1. Not all page faults are equally slow

A minor fault still involves trapping into the kernel, checking metadata, and allocating or updating mappings. It is typically cheaper than a major fault, yet not free.

A major fault can be much slower because it waits on storage. However, if data is cached at a device tier or I/O completes quickly, observed latency can vary.

When analyzing performance, do not just count total page faults. Look at:

- How many faults are minor vs. major.
- Whether faults occur during startup or steady state.
- Whether pages are loaded from executables, file mappings, or swap.
- I/O wait time and storage read count.
- Whether the working set exceeds RAM or faces reclaim pressure.

## 5. Demand paging and page replacement

Demand paging saves RAM by loading only needed pages. Yet if RAM cannot hold all actively used pages, the operating system must choose pages to reclaim.

Commonly studied page replacement policies include:

- FIFO: evict the page loaded earliest.
- LRU: evict the page unused for the longest time, or an approximation of LRU.
- Clock/Second Chance: use reference bits to estimate recently used pages.
- Working-set based: attempt to retain pages belonging to the recent working set.

Modern operating systems typically use more complex algorithms and heuristics than textbook models. Clean pages can be dropped and re-read from files; dirty pages may need writing back to storage or swap before reclamation.

### 5.1. Working set

The **working set** is the set of pages a process needs within an observation window. If most of the working set stays in RAM, the process can run with few major faults. If the working set exceeds available RAM, the system may continuously reclaim and reload needed pages.

When that happens, **thrashing** occurs: most system time is spent paging/reclaiming and waiting on I/O, while useful work makes little progress.

Demand paging does not prevent thrashing on its own. The operating system must manage multiprogramming levels, reclamation, swap, and RAM allocation; applications may need to shrink their working sets or improve locality.

## 6. Prepaging

Demand paging waits until an access to load a page. That avoids loading unnecessary data, though the first touch to a page incurs a page fault. If the system has information indicating a group of pages will soon be used, it can perform **prepaging**: loading several pages into RAM before each one is individually requested.

For instance, when a process starts, the operating system or runtime can use access history to predict code and data pages that will soon be used. For sequential file I/O, the kernel can read ahead subsequent pages into the page cache.

### 6.1. Ways to perform prepaging

Prepaging can rely on:

- **Prior run history:** recording page access patterns during startup or specific tasks.
- **Contiguity:** when a page is requested, loading several neighboring pages because programs often show spatial locality.
- **Application hints:** the application or runtime knows upcoming data regions and asks the system to prefetch them.
- **File read-ahead:** during sequential reads, the operating system increases read-ahead into the page cache.
- **Prefetch on process resume:** the system can preload part of a known working set, depending on the environment.

Prepaging does not necessarily mean loading an entire executable or full address region. The system can load only a predicted subset.

### 6.2. Demand paging vs. prepaging

| Criterion | Demand paging | Prepaging |
|---|---|---|
| Load timing | When an access needs the page | Before a demand access occurs |
| Goal | Avoid loading unused pages | Reduce faults and latency on subsequent accesses |
| Unused data | Usually takes no frames until needed | May occupy RAM if predictions miss |
| Dependence on prediction | Low | Higher |
| Primary cost | Fault at access time | Upfront I/O and RAM |
| Best suited for | Unpredictable patterns or shifting working sets | Workloads with stable locality and history |

The two approaches are not mutually exclusive. An operating system can use demand paging as the baseline mechanism while performing read-ahead or prepaging on nearby pages.

### 6.3. Benefits of prepaging

- Reduces major faults as a workload starts up.
- Hides part of storage latency by reading before the application needs the data.
- Exploits sequential I/O and batches multiple read requests.
- Improves response time when future page predictions are accurate.

### 6.4. Costs and risks

Prepaging can cause:

- **Overfetch:** loading pages the program never uses.
- **Cache pollution:** predicted pages displace useful active data.
- **Memory pressure:** preloaded pages increase RAM pressure.
- **I/O contention:** read-ahead competes for bandwidth with critical I/O.
- **Startup cost:** startup can slow down if too much is loaded before execution.

If predictions are wrong, the system has paid the read and frame allocation cost yet still incurs page faults for the pages actually needed. Therefore, prepaging must balance prediction accuracy against the cost of wasted data.

### 6.5. Read-ahead example

An application reads a large file sequentially:

    read block 0
        |
        v
    Kernel detects sequential access
        |
        v
    Read ahead blocks 1, 2, 3, ...
        |
        v
    Application requests block 1
        |
        v
    Data may already be in page cache

This is an example of prepaging/read-ahead at the file cache layer. It is not the same as CPU hardware prefetching cache lines from DRAM. Each layer predicts a different unit of data and has its own mechanism.

## 7. Shared pages

A **shared page** is a physical page mapped into the address spaces of multiple processes. Each process can see that page at a different virtual address, yet their page table entries can point to the same physical frame.

Diagram:

    Process A virtual address space       Process B virtual address space
    +--------------------------+          +--------------------------+
    | Private page A1          |          | Private page B1          |
    +--------------------------+          +--------------------------+
    | Shared virtual page      | --+  +--> | Shared virtual page      |
    +--------------------------+   |  |   +--------------------------+
                                   |  |
                                   v  v
                              +-------------+
                              | RAM frame 5 |
                              | Shared data |
                              +-------------+

The two processes' virtual addresses do not need to match. What matters is that the final mappings reference the same physical frame and access permissions are set appropriately.

### 7.1. Why use shared pages?

Shared pages can:

- Reduce duplicate RAM usage when multiple processes use the same read-only library code.
- Share file-backed data through the page cache.
- Allow processes to exchange data via shared memory.
- Reduce data copying cost compared to passing multiple copies through pipes or sockets in certain workloads.
- Support copy-on-write during process creation or private mappings.

Shared pages do not mean all data of two processes is shared. Each process still retains private pages for its stack, heap, and isolated state.

## 8. Shared library code pages

A program can load a shared library such as the C library or a graphics library. Multiple processes using the same library can map identical code pages to the same physical frames.

Code is typically mapped read-only and executable. Because contents do not need modification, multiple processes can safely read a single copy in RAM.

Example:

    Process A ----+
                 |
    Process B ---+----> Shared library code frames
                 |
    Process C ---+

Data pages may follow different rules. Mutable library data typically needs per-process private regions or synchronized sharing; you cannot assume every library segment shares a single frame.

### 8.1. File-backed pages and the page cache

When a file is memory-mapped or loaded as a library, the kernel can keep file-backed pages in the page cache. Multiple processes mapping the same file region can share that cached data instead of keeping separate copies per process.

If a clean page is reclaimed, its contents can be re-read from the file. If a mapping is writable and data was modified, writeback policies depend on the mapping type and filesystem.

### 8.2. Position-independent code

Shared libraries are typically compiled so they can be loaded at different virtual addresses, such as position-independent code (PIC). As a result, the same code pages can be mapped at different locations in each process's address space without altering the shared code contents.

If the loader had to patch a shared code page specifically for one process, direct sharing might no longer apply. Data requiring relocation or mutable state is typically handled with separate private pages or appropriate relocation mechanisms.

## 9. Shared memory for inter-process communication

**Shared memory** is an IPC mechanism allowing two or more processes to access a shared region of physical memory mapped into their separate address spaces.

High-level steps:

1. One process creates or opens a shared memory object.
2. The process maps the object into its address space.
3. Another process opens the same object and maps it.
4. Processes read/write data through the shared region.
5. Processes use synchronization primitives to coordinate access.

POSIX example:

~~~c
int fd = shm_open("/app-shared", O_CREAT | O_RDWR, 0600);
ftruncate(fd, 4096);

void *shared = mmap(
    NULL, 4096,
    PROT_READ | PROT_WRITE,
    MAP_SHARED,
    fd, 0
);
~~~

This snippet omits error checking, ownership, unlinking, and synchronization. Another process can call `shm_open` with the same name and `mmap` that object. Object lifecycle and access permissions must be managed carefully.

### 9.1. Shared memory does not synchronize itself

Two processes writing to the same memory region can create race conditions without coordination rules. Shared memory only provides a shared data region; it does not turn reads/writes into atomic transactions.

Synchronization mechanisms can include:

- Process-shared mutexes or semaphores.
- Atomic operations consistent with the memory model and platform.
- Process-shared condition variables if supported by configuration.
- Ring buffers with clear producer/consumer protocols.
- Sequence numbers or protocols to detect updates in progress.

You must define who owns each data region, when data is considered complete, and how to recover if a process crashes while holding a lock.

### 9.2. Shared memory and cache coherence

On multi-core systems with cache coherence, hardware coordinates so cores observe writes to the same cache line according to the architecture's consistency model. However, cache coherence does not replace mutexes, atomics, or language-level memory ordering.

A program still has a data race if threads or processes access shared data without following synchronization rules. Use primitives supported for inter-process sharing and ensure synchronization objects are placed in shared memory per platform requirements.

## 10. MAP_SHARED and MAP_PRIVATE

On POSIX, `mmap` maps a file or object into a process's address space. Two common flags are `MAP_SHARED` and `MAP_PRIVATE`.

### 10.1. MAP_SHARED

With `MAP_SHARED`, modifications made through the mapping are visible to other mappings of the same backing region according to platform synchronization rules. For file mappings, changes can also be written back to the file.

Example:

~~~c
void *p = mmap(
    NULL, length,
    PROT_READ | PROT_WRITE,
    MAP_SHARED,
    fd, 0
);
~~~

Processes mapping the same file region with `MAP_SHARED` can observe each other's changes. However, if multiple processes update the same data, the application still needs synchronization to prevent races and ensure ordering.

A change being visible in RAM does not mean it is durable on storage. `msync` with `MS_SYNC` can request flushing the mapped region to the file per platform contract; applications must check for errors and consider `fsync` when file metadata or durability guarantees are needed.

### 10.2. MAP_PRIVATE

`MAP_PRIVATE` creates a mapping with copy-on-write semantics. Processes may initially read the same file-backed pages, yet when a process writes to a page, the system creates a private copy for that process. These private modifications are not written back to the backing file and do not become visible through other private mappings.

Example:

~~~c
void *p = mmap(
    NULL, length,
    PROT_READ | PROT_WRITE,
    MAP_PRIVATE,
    fd, 0
);
~~~

Even though `PROT_WRITE` is allowed, that does not make the mapping shared. Writes can trigger COW page faults to create private pages.

### 10.3. Comparison

| Criterion | MAP_SHARED | MAP_PRIVATE |
|---|---|---|
| Initial pages | Can be shared with other mappings of same backing | Can be shared for reading before writes |
| On write | Changes affect the shared region | Creates a private copy via COW |
| Other processes see changes | Visible through shared mappings, subject to sync | Private modifications are not visible |
| Writeback to file | Possible, per mapping and sync semantics | Private changes are not written to backing file |
| Use cases | IPC, updating shared file mappings | Mapping files for private edits/reads, private data regions |

## 11. Copy-on-write during process creation via fork

On Unix-like systems, `fork` creates a child process whose initial address space has contents similar to the parent process. Immediately copying all of RAM would be very expensive.

Operating systems typically use **copy-on-write (COW)**:

1. Parent and child initially reference the same physical frames containing private pages.
2. Both processes' page tables are configured to track sharing and disallow direct writes to shared pages.
3. If both only read, frames can continue being shared.
4. When one process writes, the CPU raises a page fault because write permission is not granted.
5. The kernel allocates a new frame, copies the old page's contents, updates the writing process's page table, and grants write permission on the private copy.
6. The remaining process continues referencing the old frame.

Diagram:

    After fork, before writes:
       Process Parent PTE ----+
                              +----> Physical frame A
       Process Child PTE -----+

    Child writes to page:
       Process Parent PTE ---------> Physical frame A

       Process Child PTE ----------> Physical frame B (copy)

COW makes `fork` faster because only pages that are actually written need copying. If the child calls `exec` immediately after `fork`, many private pages may never need to be copied.

### 11.1. COW vs. shared memory

Both COW and shared memory can cause multiple processes to reference the same frame temporarily, yet their goals and semantics differ:

- COW shares initially to avoid copying; when one side writes, it gets a private copy.
- Shared memory lets parties see a common data region and coordinate reads/writes via synchronization protocols.

Do not use COW as an IPC mechanism to communicate post-`fork` updates. If the parent writes to a COW page, the child does not automatically see that new content.

### 11.2. COW and shared libraries

Read-only library code pages can be shared long-term across many processes. Some library data pages may be mapped privately and initially shared from the page cache; when the loader or application writes to a private region, COW creates a private copy.

Thus, immutable code is shared, while mutable state is separated per process.

## 12. Shared pages and protection permissions

Physical sharing does not mean every process has the same permissions. Each mapping can have its own permissions:

- Read-only: read only.
- Read-write: read and write.
- Execute: allow instruction execution.
- No-execute: disallow instruction execution.

For example, two processes can map the same code frame with read-execute permissions. If one process tries to write, a page fault can lead to a protection error. A shared memory region can be mapped read-write for authorized processes.

The kernel manages frame references, mapping permissions, and backing object lifetimes. When a process unmaps or exits, a frame can only be freed once no mappings or references still require it.

### 12.1. Page reference count

Operating systems typically need to track how many mappings or management objects still reference a frame. Reference counting prevents freeing a frame while another process is still using it.

Reference counting is a conceptual model; real kernels may have multiple reference types, pins, mappings, and page cache states. A page pinned for DMA or I/O may not be reclaimable like ordinary pages.

## 13. How demand paging, prepaging, and shared pages work together

All three mechanisms can operate together:

1. Two processes open the same shared library.
2. The kernel sets up file-backed mappings in both address spaces.
3. When one process executes a non-resident code page, demand paging brings the page from storage or page cache.
4. The other process can reuse that already-resident physical frame via its corresponding mapping.
5. The kernel can read ahead subsequent pages if access patterns suggest they will soon be used.
6. If a private region is written, COW creates a private copy.

Thus, demand paging decides **when** to bring a page into RAM; prepaging decides **whether to bring some pages in early**; shared pages decide **whether multiple mappings can share a physical frame**.

## 14. Performance impact

### 14.1. Startup time and working set

Demand paging can cut startup time because only genuinely needed pages are loaded. However, if a program immediately touches many pages, it can incur many page faults during startup.

Prepaging can reduce those faults when predictions are accurate, though preloading too many pages can increase startup time and RAM consumption.

### 14.2. Shared RAM

Shared pages reduce total RAM needed when multiple processes use the same libraries or file-backed data. For example, ten processes mapping the same library code page can share one physical frame instead of ten independent copies, provided the page can be shared safely.

When measuring memory, each process's RSS (Resident Set Size) may include shared pages it maps. Summing RSS across multiple processes can double-count shared pages. PSS (Proportional Set Size) divides shared pages proportionally by reference count to estimate each process's share of RAM.

### 14.3. COW and write cost

COW saves copying cost when most pages are only read. If many pages are written shortly after `fork`, the system must allocate frames and copy contents; the savings diminish and many page faults can occur.

A workload that spawns many processes and then modifies most of the heap can incur substantial COW overhead. Measure copied pages and memory pressure, not just `fork` duration.

### 14.4. Thrashing and mispredicted prepaging

If prepaging brings many unused pages into RAM, it can evict pages belonging to the active working set. Processes must then reload needed pages, causing extra I/O and faults. This is one path to excessive paging activity and thrashing.

## 15. Observation tools on Linux

Linux provides several tools and interfaces to observe page faults, mappings, and resident memory.

### 15.1. vmstat

~~~sh
vmstat 1
~~~

Columns may include:

- `si`/`so`: amount of swap-in and swap-out per interval.
- `r`/`b`: number of runnable and blocked processes.
- `free`/`buff`/`cache`: memory information per tool conventions.
- CPU columns: `user`, `system`, `idle`, `wait`.

`vmstat` helps observe memory pressure and swap activity over time, though it does not pinpoint the exact process or address causing page faults.

### 15.2. getrusage and /usr/bin/time

Some systems report minor/major page fault counts via `getrusage` or the `time` utility:

~~~sh
/usr/bin/time -v ./memory_app
~~~

Fields such as `Minor (reclaiming a frame) page faults` and `Major (requiring I/O) page faults` help separate faults not needing storage from faults needing I/O, as tracked by the tool and kernel.

### 15.3. pmap and smaps

~~~sh
pmap -x <PID>
cat /proc/<PID>/smaps
~~~

`pmap` displays mapping regions and process-level memory figures. `smaps` provides more detail per region such as RSS, PSS, shared/private clean/dirty pages, and page size information on Linux.

Metrics can change while being read; reading `smaps` is not a transactional snapshot of the entire process state.

### 15.4. mincore

On Linux/POSIX, `mincore` can query whether pages of a mapping region are currently resident, subject to platform semantics and permissions. `mincore` does not guarantee pages stay resident immediately after returning; the kernel can reclaim pages afterward.

## 16. Observing shared pages and mappings in practice

An exercise can create two processes mapping the same file:

1. Create a file several pages in size.
2. Process A `mmap`s the file with `MAP_SHARED` and writes a value.
3. Process B `mmap`s the same file region with `MAP_SHARED`.
4. B reads the value written by A after synchronization between both sides.
5. Repeat with `MAP_PRIVATE` and observe that B does not see A's private changes.
6. Use `pmap` or `smaps` to inspect mappings and shared/private accounting.

When running this, use proper synchronization to avoid reading while the other side writes. Do not use arbitrary `sleep` calls as a correctness synchronization mechanism.

## 17. Practice: demand paging and prepaging

You can observe demand paging by allocating a large memory region while accessing only part of it:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    size_t size = 256UL * 1024 * 1024;
    unsigned char *data = malloc(size);
    if (data == NULL) {
        perror("malloc");
        return 1;
    }

    printf("Allocated %zu bytes; press Enter to touch pages\n", size);
    getchar();

    long page_size = sysconf(_SC_PAGESIZE);
    for (size_t offset = 0; offset < size; offset += (size_t)page_size) {
        data[offset] = 1;
    }

    printf("Touched one byte per page; press Enter to exit\n");
    getchar();
    free(data);
    return 0;
}
~~~

This program illustrates touching at least one byte per page to force the system to handle each corresponding page. `malloc` succeeding does not necessarily mean all 256 MiB immediately have physical frames. Results also depend on the allocator, overcommit policy, zero-page optimizations, and the environment.

You can:

1. Run the program and pause at the first `getchar`.
2. Observe the process's RSS/PSS.
3. Press Enter to touch every page.
4. Observe how page faults and RSS change.
5. Compare minor/major faults using appropriate tools.

To test prepaging, you can use a large file mapping and read sequentially; observe read-ahead and the page cache. Do not conclude all pages were preloaded from a single read, as the kernel can adjust policies by workload.

## 18. Observing memory on Windows

Windows also uses demand paging and working sets to manage resident pages. Tools include:

- Task Manager displays Memory and per-process usage.
- Resource Monitor can show hard faults/sec and per-process memory details.
- Performance Monitor offers counters related to `Page Faults/sec`, `Pages Input/sec`, `Working Set`, and `Memory`.
- RAMMap from Microsoft Sysinternals helps analyze how RAM is used, including file-backed pages, standby lists, and page types.

### 18.1. Working set

On Windows, a process's **working set** is the set of pages currently resident and counted in the process's working set as defined by the system. The working set can change as the operating system trims or adds pages.

A process with a small working set does not necessarily have a small logical footprint; part of its data may be in standby/cache or paged out. Conversely, a large working set does not automatically prove a memory leak.

### 18.2. Hard faults are not always errors

In Windows tools, a hard fault usually means a page must be read from storage to satisfy an access. That page may come from the pagefile or a file-backed mapping such as an executable/DLL; it is not necessarily a hardware failure or program bug.

Similarly, a soft fault can be resolved without reading from storage—for example, when a page is already in RAM but not currently in the process's working set.

## 19. Lifecycle of a shared mapping

A shared mapping requires managing both the backing object and each process's mapping.

For file mappings on POSIX:

1. Open a file or create a shared memory object.
2. Set the appropriate size if needed.
3. Call `mmap` to create the mapping.
4. Authorized processes map the same backing region.
5. Synchronize data access and handle errors.
6. Call `munmap` when the mapping is no longer needed.
7. Close the file descriptor.
8. With POSIX shared memory, call `shm_unlink` when ready to remove the object name after processes have opened it per an appropriate protocol.

Removing the object name and freeing physical frames do not necessarily happen at the same moment. The kernel reclaims the backing only when no references or mappings still need it.

### 19.1. Mapping size and offset

For file-backed `mmap`, the offset usually must satisfy page-size alignment requirements. If you need to map a region starting at an unaligned offset, the application can map starting from a rounded-down offset and add the delta when accessing.

Applications must ensure the file is large enough for the mapped region. Accessing outside the valid range or after the file is truncated can raise a signal or error depending on the operating system.

### 19.2. Permissions and security

Shared memory is a data region accessible by multiple processes, so you must:

- Choose appropriate file/object permissions.
- Restrict which processes are permitted to open or map it.
- Avoid storing secrets in shared memory regions broader than necessary.
- Define how to handle a process crashing mid-update.
- Initialize data and synchronization state before publishing the region to consumers.
- Consider whether data persists in RAM after a process exits.

## 20. Shared pages, page cache, and COW in an integrated example

Suppose two processes A and B both load a dynamic library:

1. The loader sets up file-backed mappings for the library's segments.
2. When A executes a non-resident code page, demand paging brings the page from the file into page cache/RAM.
3. B executes the same page and can map that already-resident frame instead of creating a private code copy.
4. Code pages are protected read-execute, so both read and execute together.
5. A private data region can initially reference a shared backing page.
6. When B writes to the private page, COW creates a private frame for B.
7. A continues seeing the contents of the old page.

Model:

    Library file
        |
        v
    Page cache / RAM frame
        ^                 ^
        |                 |
    Process A          Process B
    RX code mapping    RX code mapping

    Private data page:
        A ----+----> Old frame
              |
        B ----+
              |
              +-- B writes --> New private frame for B

This example shows how shared pages and COW can coexist in one application. Machine code can be shared long-term, while mutable data is separated upon writes.

## 21. When should each mechanism be used?

| Need | Usually suitable mechanism | Notes |
|---|---|---|
| Large program using only part of code/data | Demand paging | First touch can incur a fault |
| Upcoming page group known in advance | Prepaging/read-ahead | Misprediction causes wasted I/O and RAM pressure |
| Multiple processes running same read-only library | Shared file-backed pages | Code pages need appropriate protection permissions |
| Exchanging large data between processes | Shared memory | Requires synchronization protocol |
| Low-cost child process creation | COW after `fork` | Writing many pages triggers copies |
| Mapping a file for shared updates | `MAP_SHARED` | Requires synchronization and durability handling |
| Reading a file while keeping edits private in RAM | `MAP_PRIVATE` | Edits are not written back to backing file |

## 22. Common misconceptions

- **A page fault is not necessarily a program bug.** It is often a normal mechanism to load or set up pages.
- **A TLB miss does not mean a page fault.** A TLB miss can be resolved via a page-table walk when the page is resident and validly mapped.
- **A minor page fault does not mean zero time spent.** The kernel still handles the exception and updates state.
- **A major page fault is not necessarily a hardware error.** It simply indicates I/O is needed to fetch a page from storage.
- **Demand paging does not load the entire memory region at startup.** Pages are brought into RAM when needed, possibly combined with read-ahead.
- **Prepaging does not guarantee every preloaded page is used.** Overfetching can cause cache pollution and memory pressure.
- **Shared virtual addresses do not need to match across processes.** Different virtual addresses can map to the same physical frame.
- **A shared page does not have to be read-only.** It can be shared read-write if mappings and permissions permit.
- **`MAP_PRIVATE` does not share write changes.** It uses COW semantics to create private copies.
- **`MAP_SHARED` does not automatically synchronize concurrent operations.** Applications still need locks, atomics, or producer/consumer protocols.
- **COW after `fork` is not shared memory for communicating updates.** When one side writes, it receives a private copy.
- **RSS values of multiple processes cannot simply be summed to find unique RAM.** Shared pages may be counted multiple times; PSS allocates proportionally.
- **The page cache is not the same as CPU cache.** The page cache holds file contents in RAM; CPU caches hold cache lines near cores.
- **Prepaging is not the same as CPU hardware prefetch.** One operates on virtual/file pages; the other predicts cache lines at the microarchitectural level.
- **Snapshots or shared mappings do not replace backups.** They serve different purposes and protection scopes.

## 23. Self-check

1. What is demand paging and how does it reduce startup cost?
2. How do file-backed, anonymous, and demand-zero pages differ in content source?
3. When does an access trigger a page fault? Through what steps does the kernel handle a valid fault?
4. How does a TLB miss differ from a page fault?
5. How do minor and major page faults differ in I/O requirements?
6. What is a working set? Under what conditions does thrashing occur?
7. How does prepaging differ from demand paging in page load timing?
8. Why can prepaging improve performance yet also cause overfetch and memory pressure?
9. How do shared pages allow multiple processes to share physical frames?
10. Why can shared library code usually be shared across processes?
11. How do `MAP_SHARED` and `MAP_PRIVATE` differ when a process writes to a mapping?
12. Why does `MAP_SHARED` still require synchronization and durability mechanisms?
13. How does COW after `fork` work when parent or child writes to a page?
14. How does COW differ from shared memory in purpose and semantics?
15. How do RSS and PSS differ when many shared pages exist?
16. Why are page cache, CPU cache, and storage read-ahead distinct concepts?
17. When should demand paging, prepaging, shared memory, or COW be used?

By answering these questions, learners can trace the path of a page fault, distinguish minor/major faults, explain how the operating system predicts and preloads pages, and analyze how multiple processes share physical frames through file mappings, shared memory, and copy-on-write.
