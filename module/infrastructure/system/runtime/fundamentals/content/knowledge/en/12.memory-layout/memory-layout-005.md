# Address Reservation, Resource Commitment, and Actual Memory Usage

A program can request a very large memory region without writing data to every part of it. The operating system can allow a process to **reserve a virtual address range**, and only later **commit memory resources** for part or all of that range. Even after memory is committed, physical pages may still not reside in RAM until the program actually accesses them. Therefore, numbers such as "allocated," "committed," "virtual size," and "RAM in use" describe different aspects.

This lesson belongs to the **Memory Layout** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module. In this module, runtime refers to the mechanisms supporting programs and software in general during execution, not belonging to any single language. This lesson explains the relationship between **virtual address space**, **address reservation**, **memory resource commitment**, and **pages actually resident in RAM**. Operating systems have different terminology and contracts; the Windows/Linux examples below illustrate platform-specific behavior, not universal rules for all systems.

After this lesson, you will be able to:

- Distinguish virtual addresses, memory pages, reserved memory, committed memory, and resident memory.
- Explain why a large address region does not mean an equivalent amount of physical RAM is occupied.
- Describe demand paging, page faults, commit accounting, swap/pagefile, and copy-on-write.
- Distinguish how reserve/commit is represented across certain operating systems.
- Understand why a successful allocation does not guarantee all subsequent memory touches will succeed.
- Read memory metrics and diagnose errors caused by address space limits, commit limits, or RAM pressure.

## 1. Four Concepts to Separate

When people say a program "asks for 1 GB of memory," that statement may refer to several different operations:

1. **Virtual address space reservation:** setting aside a range of virtual addresses for the process to use later.
2. **Memory commitment (commit):** asking the system to account for the ability to provide backing/resources for the region under the OS contract.
3. **Page mapping:** establishing the relationship between virtual addresses and physical pages, files, or another data source.
4. **Making pages resident:** the data pages are actually present in physical RAM at the time of observation.

These steps are related but **do not necessarily happen at the same time**. Some operating systems combine multiple steps into one API; some allow reserving first and committing piecemeal. A committed region may not yet be resident, and a file-mapped region may not yet need data read into RAM.

| Concept | Question it answers | Does it mean physical RAM is already used? |
|---|---|---|
| **Virtual address reservation** | Which virtual address range has the process set aside? | No |
| **Commit / committed memory** | For which region has the system recorded a resource/backing commitment? | Not necessarily |
| **Mapping** | Which physical pages or data source is the virtual address linked to? | Not necessarily; mapping may not be resident |
| **Resident memory** | Which pages are currently present in RAM? | Yes, at the time of measurement |
| **Working set** | What set of resident pages is recorded as active per OS definition? | Yes, though calculation depends on the platform |

### 1.1. Intuitive Example

Suppose a process needs a 1 GiB virtual address region:

```text
Process requests reserving a 1 GiB virtual address range
                │
                ▼
       Reserve address region
                │
                ▼
   Commit resources for part of the region
                │
                ▼
   Program touches only a few pages
                │
                ▼
 OS handles page faults and brings needed pages into RAM
```

If the program only accesses 32 MiB inside the reserved region, the amount of resident RAM can be much smaller than 1 GiB. Actual figures also depend on page size, metadata, shared data, allocation strategy, and OS activity.

### 1.2. An Address Region Is Not a Contiguous Range of RAM

Contiguous virtual addresses in a process can map to physical pages at many scattered locations. The operating system and virtual memory hardware perform the translation via page tables or equivalent mechanisms.

Therefore:

- A contiguous virtual address region does not require physical RAM pages to be contiguous.
- Two processes can see identical virtual addresses that map to different physical pages.
- Two processes can also map the same physical page when sharing mechanisms permit.
- A reserved virtual address does not automatically possess data or backing RAM.

## 2. Virtual Address Space and Address Reservation

The **virtual address space** is the set of addresses a process can reference according to architecture and operating system rules. In the common model, each process has a separate protected address space, though it may share certain mappings with other processes.

### 2.1. What Is Address Reservation Good For?

Reserving an address region means the system holds that address range for the process according to platform mechanisms. This is useful when:

- A large, virtually contiguous address region is needed to manage data structures.
- You want to partition space into regions for heaps, arenas, or specialized memory.
- You need to guarantee an address range is not taken for another purpose before committing piecemeal.
- You want to place guard regions or spare regions for later growth.
- A runtime needs to manage a structured address space without immediately consuming backing for the whole region.

**Reservation does not mean allocating RAM.** It primarily solves an address-space problem: which range is held, which ranges remain free, and what regions can be used for other purposes.

### 2.2. Contiguous Ranges and Virtual Space Fragmentation

A process may have plenty of total free address regions yet lack a single contiguous range large enough for a new request. When that happens, reserving a large region can fail even though total free address space looks high overall.

Conceptual example:

```text
Virtual address space:
| region A | free | region B | small free | region C | free |

Total free regions may add up to 200 MiB,
but there is no single contiguous 128 MiB gap.
```

This is **virtual address space fragmentation**. It differs from heap fragmentation managed by an allocator, and from physical RAM fragmentation. A system can have ample RAM yet still fail to find a virtual address range satisfying a specific request.

### 2.3. 32-bit and 64-bit Virtual Addresses

Address width affects the size of the address space a process can represent. A 32-bit process has a finite address space that is typically far smaller than that of a 64-bit process. Not all representable range is available to applications: the OS, configuration, kernel space, mappings, and platform limits can reduce the usable portion.

A 64-bit process usually has a vastly wider address space, making large reservations easier and reducing certain address-fragmentation issues. Yet **a wide address space does not create extra physical RAM**, nor does it remove commit limits, quotas, or container/VM memory limits.

### 2.4. Guard Regions and Spare Regions

A runtime or OS may set aside an address region as a **guard region** or guard page. Accessing that region can raise a protection fault, helping detect stack overflows or out-of-bounds accesses.

A guard page does not necessarily have physical backing like a normal data page. It can be configured with no-access permissions or special protection mechanisms. Its primary role is creating a fault-detection boundary, not storing application data.

## 3. What Is Memory Commitment (Commit)?

In some operating systems, **commit** is a memory resource commitment concept. When the system accepts a commit for a region, it records an obligation to be able to provide suitable backing for those pages under platform policy. Backing sources may involve RAM and paging-backed storage, though details vary by OS.

Commit lets the system track the total amount of memory it has promised to serve, rather than looking solely at currently resident RAM.

### 3.1. Committed Does Not Mean Already in RAM

A committed page may not have been touched by the program yet. When the page does not yet need data, the system may not need to assign a physical page frame in RAM for it. Only when the program first reads/writes does demand paging or an equivalent mechanism bring the page into the needed state.

Thus, you can simultaneously observe:

- High **committed bytes**.
- Significantly lower **resident/working-set bytes**.
- Some pages never accessed at all.

### 3.2. Commit Limit and Commit Charge

On operating systems with explicit commit accounting, two metrics are often mentioned:

- **Commit charge:** the amount of commitment the system has granted for memory regions within the accounted scope.
- **Commit limit:** the total commitment limit the system can accept given its configuration and backing resources.

When commit charge approaches the commit limit, new commit requests may fail or the system must apply memory-pressure policies. This can happen even when some processes do not currently have all their pages resident in RAM.

Do not treat commit limit as "amount of free RAM." It is a metric of commitment/backing under the OS contract. Naming, calculation, and observability vary across platforms.

### 3.3. Why Does the System Need Commit Accounting?

If the OS accepted unlimited allocation requests without accounting for backing capacity, multiple processes could all believe they can use more memory than the system can support. When they all touch those pages, the system could hit severe pressure.

Commit accounting is a way to control **the amount of promised resources**. It does not guarantee every future memory operation will succeed under all circumstances, because quotas, container limits, device errors, mappings, permissions, and other conditions still apply.

## 4. Distinguishing Reservation, Commit, and Residency with a Diagram

```mermaid
flowchart TD
    A["Application / runtime requests memory region"] --> B["Reserve virtual address range"]
    B --> C{"Commit backing immediately?"}
    C -- "Yes" --> D["Commit / record commitment"]
    C -- "Not yet" --> E["Hold address region, uncommitted"]
    E --> F["Commit partially when needed"]
    D --> G["Pages may still not be resident"]
    F --> G
    G --> H{"Program accesses page?"}
    H -- "No" --> G
    H -- "Yes" --> I["Page fault / demand paging handling"]
    I --> J["Map or allocate appropriate physical page"]
    J --> K["Page resident in RAM"]
```

This diagram is an explanatory model. On one OS, APIs may combine reserve and commit; on another, the commit concept may be managed differently or not exposed directly to applications.

| Stage | What the system has done | What cannot yet be concluded |
|---|---|---|
| Reserve | Held the requested virtual address range | Cannot conclude backing or RAM exists |
| Commit | Recorded resource commitment per OS policy | Cannot conclude all pages are already in RAM |
| Mapping | Linked virtual addresses to a page source | Pages may not yet be read into RAM |
| First touch | Program accesses a page for the first time | Requires OS page fault or equivalent handling |
| Resident | Page is present in RAM at measurement time | Does not guarantee the page stays in RAM forever |

## 5. Demand Paging and Page Faults

**Demand paging** is the mechanism of loading or creating a page when the program needs to access it, rather than forcing the entire memory region into RAM right when the mapping is created.

When a program accesses a virtual address, hardware checks the mapping and permissions. If the page lacks a valid mapping in its current state, a **page fault** may occur for the OS to handle.

### 5.1. A Page Fault Is Not Always a Program Bug

A page fault is a hardware exception used to signal that an access needs OS attention. There are several causes:

- The page is valid but not yet loaded into RAM.
- The page maps to a file and data must be read from storage.
- An anonymous page needs a frame allocated and possibly initialized to default values.
- Copy-on-write needs to create a private copy before writing.
- The access violates permissions or uses an invalid address.

The earlier cases can be handled normally; the last case can lead to a memory access error or process termination.

### 5.2. Soft Faults and Hard Faults

On some systems, people distinguish:

- **Soft/minor fault:** requires updating a mapping or handling a page without reading data from slow storage; for example, the page is already in cache or copy-on-write creates a new mapping.
- **Hard/major fault:** requires performing I/O to fetch page contents from storage, swap/pagefile, or another data source.

Names and counting vary by tool/OS. A page fault does not automatically mean a disk read; check fault types and related I/O metrics.

### 5.3. Lifecycle of an Anonymous Page

Conceptual example for a private memory region:

```text
Reserve / create mapping
        │
        ▼
Page not yet resident
        │
        │ program writes to page for the first time
        ▼
Page fault
        │
        ▼
OS allocates/maps physical page
        │
        ▼
Page is resident and holds data
        │
        ├── May remain in RAM
        └── May be reclaimed/evicted per memory policy
```

For a new anonymous region, the system can guarantee newly read pages have default values per API contract, usually zero bytes. Allocation and zero-fill may be optimized using a shared zero page, copy-on-write, or similar mechanisms.

## 6. When Is Memory Actually Used in RAM?

A page usually becomes resident when an operation needs its contents and the OS sets up an appropriate physical mapping. This can be a first read/write, a page fault, loading data from a file, or explicitly warming pages.

### 6.1. First Touch

**First touch** is the first time a process actually accesses a page. With demand paging, this can incur costs:

- Raising a page fault.
- Allocating a physical page frame or locating an existing page.
- Initializing/zero-filling the page if needed.
- Reading data from a file or swap if needed.
- Updating the page table and access-permission state.

Therefore, reserve/commit operations can be fast, while a loop writing across a large memory region can take much longer because it forces many pages to become resident.

### 6.2. Reads and Writes Can Differ

Reading a new page and writing to a new page can go through different paths:

- A read-only access may map to a shared zero page or file-cache page.
- On write, the system may need to allocate a private page due to copy-on-write.
- A dirty page may need to be written back to a backing store upon reclamation, depending on mapping type.

Thus, a read-only benchmark over a memory region does not necessarily reflect the allocation and write costs of a real workload.

### 6.3. RAM Can Be Reused

Residency is not a permanent state. Under memory pressure, the operating system can:

- Reclaim clean file-backed pages that can be re-read from the file.
- Page out rarely used anonymous pages to swap/pagefile if supported.
- Discard regenerable caches.
- Trim a process's working set.
- Enforce limit policies or terminate a process in severe cases.

A page can be resident at one point and later no longer resident; when accessed again, the system may have to reload or recreate it.

## 7. Memory Commitment on Windows: Reserve and Commit

Windows provides an API model that separates **reserve** and **commit** fairly explicitly in virtual memory management operations.

### 7.1. MEM_RESERVE

With mechanisms like `VirtualAlloc`, the `MEM_RESERVE` flag can be used to reserve a virtual address region in the process's address space. This region is held for later commits, yet the reserve operation itself does not commit backing for the entire region.

Consequences:

- The address region will not be given to another mapping in the process per system rules.
- The entire region cannot yet be considered committed memory.
- You cannot conclude the entire region occupies an equivalent amount of physical RAM.

### 7.2. MEM_COMMIT

`MEM_COMMIT` asks the system to commit resources for pages in the region. Windows manages **system commit charge** and **commit limit**; a commit can fail if commitment capacity is insufficient under system limits.

Committed pages are not necessarily in RAM immediately. Accessing the pages causes the OS to allocate or map physical pages when needed.

### 7.3. Pseudocode Illustration

```text
// Pseudocode illustrating the VirtualAlloc idea on Windows
base = reserve_virtual_region(size = 1 GiB)

if base is invalid:
    handle_address_reservation_failure()

commit_range(base + 0 MiB, size = 64 MiB)

if commit_failed:
    handle_commit_failure()

// Only when pages are accessed do they need to be handled/resident.
write_to_pages(base, first_64_MiB)
```

This is pseudocode illustrating the two stages, not complete compilable code. In real APIs, use proper flags, page-align addresses/sizes, check errors, and free regions using the appropriate API.

### 7.4. Decommit and Release

Windows also distinguishes **decommitting** committed pages from **releasing** a reserved address region:

- **Decommit:** releases the commitment of pages per API while keeping the reserved address region to commit again later.
- **Release:** returns the reserved address region to the system per API rules.

The two operations are not equivalent. If you only decommit, the address range may still belong to the reservation; if you release, the address region is no longer held under the old reservation.

This naming is Windows-specific. Other operating systems have different APIs and corresponding concepts.

## 8. Linux and Overcommit: Allocation Does Not Mean Guaranteed Backing

Linux uses virtual address spaces, mappings, demand paging, and its own memory management mechanisms. However, its common API model does not expose reserve/commit as a `MEM_RESERVE`/`MEM_COMMIT` pair like Windows.

### 8.1. mmap and Lazy Allocation

A program can use `mmap` to create a mapping in the address space. With an anonymous mapping, the system can allocate an address range and set up the mapping without creating RAM pages for every location immediately. When the program touches pages, page faults can trigger physical page allocation.

Heap allocation libraries such as the system allocator may also use `brk`, `mmap`, or other internal strategies. An application-level allocation call does not necessarily correspond to a separate physical page request to the kernel.

### 8.2. What Is Overcommit?

**Memory overcommit** is a policy allowing the system to accept total virtual memory/commit requests that may exceed what RAM and swap can serve concurrently, depending on mode and heuristics.

This can be useful because many programs reserve or allocate memory regions without ever touching the whole region. If the system only accounts for RAM actually used immediately, it can utilize resources more flexibly.

However, overcommit creates risk: if multiple processes simultaneously touch all the memory they requested, the system may lack capacity to provide it. Allocations or accesses can then fail; the system may trigger out-of-memory policies, including selecting a process to terminate in environments with an OOM killer.

### 8.3. Overcommit Modes on Linux

Linux has the `vm.overcommit_memory` setting with commonly described modes:

| Mode | General meaning |
|---|---|
| 0 | Heuristic overcommit: kernel uses heuristics to decide whether to accept requests |
| 1 | Always overcommit: accepts commitments more permissively, without strict checking like mode 2 |
| 2 | Strict overcommit: enforces commit limits calculated from RAM and swap plus configuration rules |

Calculation details and exceptions depend on kernel version/configuration. Do not use this table to infer that every successful `malloc` guarantees sufficient RAM, or that mode 2 makes every subsequent access incapable of failing.

### 8.4. Pseudocode with mmap

```text
// Pseudocode illustrating the idea on a system with mmap
region = map_anonymous_region(size = 1 GiB)

if mapping_failed:
    handle_mapping_failure()

// Touch only the first 64 MiB
touch_pages(region, range = first_64_MiB)

// Remaining pages may still not be resident.
```

This pseudocode omits full `mmap` flags, permissions, alignment, error checks, and signal handling. It only illustrates that **address mapping and making every page resident are two separate things**.

## 9. Runtime Allocators and OS Commitment

Applications rarely request individual pages directly from the kernel for every small object. They call a runtime/library allocator; the allocator manages a heap or arenas and requests larger regions from the OS only when needed.

```mermaid
flowchart TD
    A["Application requests object allocation"] --> B["Allocator / runtime heap"]
    B --> C{"Free space in arena?"}
    C -- "Yes" --> D["Return region to application"]
    C -- "No" --> E["Request more region from OS"]
    E --> F["OS: mapping / reservation / commit per platform"]
    F --> G["Pages handled when accessed"]
    G --> B
    D --> H["Application reads/writes object"]
```

### 9.1. Three Layers of Allocation

| Layer | Example request | What is managed |
|---|---|---|
| **Application** | Create an object or 4 KiB buffer | Data lifetime and logical ownership |
| **Allocator/runtime** | Obtain a block from heap or arena | Block size, free lists, caches, fragmentation |
| **Operating system** | Map, reserve, commit, or allocate pages | Address space, backing, pages, and memory protection |

An application may free an object while the allocator retains the heap region for reuse. Hence, freeing bytes in the application does not necessarily reduce RSS or commit charge immediately.

Conversely, an allocator may return some unneeded pages to the OS, reducing memory usage. This depends on allocator strategy, free-region size, and platform APIs.

### 9.2. Logical Allocation Does Not Equal Physical Allocation

When an application creates 10 million small objects, the allocator may serve them from a few large arenas. The kernel does not necessarily receive 10 million separate requests. Nor does each object occupy a separate physical page; many objects can fit in the same page.

Thus, when analyzing memory, ask what is being measured:

- Total size of live objects?
- Heap capacity held by the allocator?
- Committed bytes?
- Resident pages?
- Memory shared with other processes?

## 10. File Mapping, Shared Memory, and Copy-on-Write

Not every memory page is an anonymous region allocated by the process itself. Operating systems also support file mappings, libraries, and shared regions.

### 10.1. File-Backed Mapping

A file can be mapped into a process's address space. The program accesses an address region as if reading data in memory; the OS can load corresponding pages from the file when needed.

Benefits:

- Allows accessing large datasets piecewise.
- OS manages page caching and I/O.
- Multiple processes can map the same file.
- Can reduce data copying between application buffers and the kernel in some scenarios.

However, mapping does not mean the entire file is already in RAM. Unaccessed pages may not be resident.

### 10.2. Copy-on-Write

**Copy-on-write (COW)** allows multiple mappings to initially reference shared data/pages in an appropriate mode. When one party writes, the system creates a private copy or equivalent before permitting the modification, avoiding altering the data seen by other parties.

For instance, after creating a child process via a COW-supporting mechanism, parent and child can initially share references to many pages. When one party writes to a page, the OS can allocate a private page and copy its contents before writing.

```mermaid
flowchart TD
    A["Initially: processes A and B both reference page P"] --> B["B writes to page P"]
    B --> C["Page fault / copy-on-write handling"]
    C --> D["Create private page P2 for B"]
    D --> E["A keeps using P; B uses P2"]
```

COW makes creating mappings/processes efficient because it avoids copying every page immediately. However, as more pages are written, RAM usage and copy overhead can rise.

### 10.3. Shared Memory

Multiple processes can map the same shared memory region to exchange data. In that case, the processes can share the corresponding physical pages per platform mechanisms.

Shared memory requires clear synchronization protocols and access permissions. If two processes write concurrently without coordination, data can suffer race conditions. Sharing physical pages does not automatically create business-level consistency.

## 11. Resident Memory, Working Set, and Easily Confused Metrics

A process can have many memory metrics, each reflecting a different aspect. Exact names and calculations vary across tools/operating systems.

| Metric | General meaning | Why be cautious |
|---|---|---|
| **Virtual size / VAS** | Total virtual address region mapped or managed in the process per tool definition | Can include large non-resident reservations |
| **Committed bytes / private bytes** | Amount of memory recorded as committed or private per platform definition | Inconsistent across OSes; verify exact counter name |
| **RSS (Resident Set Size)** | Resident pages attributed to the process | May include shared pages and not reflect exclusive RAM |
| **PSS (Proportional Set Size)** | Proportionally splits shared pages across processes in some tools | Not available or computed identically on every platform |
| **Working set** | Set of resident pages recorded by the OS as belonging to the process's working set | Can vary over time and with trim policies |
| **Private bytes** | Memory counted as private to the process per Windows or equivalent tools | Does not equal exact size of live application objects |
| **Peak working set / peak RSS** | Highest resident level recorded during the measurement period | Does not reflect current level |

Do not sum the RSS of all processes to deduce physical RAM used without accounting for shared pages; the same page can be counted in multiple processes' RSS. Metrics like PSS attempt to apportion shared memory, though you still must understand how the tool computes it.

### 11.1. Large Virtual Size Does Not Mean a Memory Leak

A runtime may reserve a large address region for a heap or arena. If that region is uncommitted or non-resident, virtual size can be huge while actual RAM usage is much lower.

To conclude a memory leak, examine trends in:

- Live objects or heap in-use.
- Commit/private memory.
- RSS/working set.
- Number of mappings and regions held by the allocator.
- Intentional caches and data.

An increase in a single metric alone is insufficient to conclude a memory leak.

### 11.2. Rising RSS Is Not Necessarily Application Heap

RSS can increase due to:

- Loading additional libraries or modules.
- Accessing more pages of a file mapping.
- Page caches or native buffers.
- Creating stacks for new threads.
- COW creating page copies.
- Heap/arena growth.

Therefore, classify memory sources before changing limits or tuning the allocator.

## 12. Memory Pressure and Page Reclamation

Under RAM pressure, the OS must balance processes and system caches. It may reclaim less-used pages or require appropriate backing.

### 12.1. Reclaim and Paging

Some pages can be discarded and re-read from a file when needed; anonymous pages may need swap/pagefile or equivalent mechanisms if their content must be preserved after eviction from RAM. Dirty pages may need to be written out to a backing store before reclamation.

Paging can make an otherwise ordinary memory access very slow if it must read from a storage device.

### 12.2. Thrashing

**Thrashing** is a condition where the system spends too much time moving pages into/out of memory instead of doing useful work. Signs may include:

- High major page faults or paging I/O.
- Latency spiking even though CPU is not achieving corresponding productive work.
- Processes constantly waiting on memory or storage.
- Throughput dropping as process/workload count increases.

Solutions may include reducing concurrency, bounding the working set, optimizing data access, adding RAM, or adjusting storage architecture. Simply increasing swap may delay hitting out-of-memory, yet cannot replace RAM for workloads needing continuous access.

### 12.3. OOM and Allocation Failures

When unable to satisfy memory demand, the system may:

- Reject commit/mapping/allocation requests.
- Return errors to the allocator or API.
- Raise errors on page access per platform policy.
- Trigger a mechanism selecting and terminating a process to free resources.
- Enforce container/cgroup or VM-specific limits.

On Linux, the OOM killer is a mechanism that can be triggered when the system cannot continue allocating memory under current state and policy. In containers, a cgroup memory limit can cause a workload to be OOM-killed while the overall host still has free RAM. On Windows, commit limit or other limits can cause commits/allocations to fail.

**Do not assume the same API will fail at the same point on every OS.** With overcommit, a mapping/allocation call may succeed initially while the system runs into trouble when pages are actually touched.

## 13. Example: Reserving 1 GiB While Using Only 64 MiB

Suppose an application needs an address region large enough for a growing data structure. It reserves 1 GiB, yet initially uses only 64 MiB.

### 13.1. Different Measurements

| State | Reserved address region | Committed memory | Estimated resident |
|---|---:|---:|---:|
| After reserve | 1 GiB | 0 MiB (in a separate reserve/commit model) | Near 0 MiB for this region |
| After commit 64 MiB | 1 GiB | 64 MiB | May still be low before touching pages |
| After writing 64 MiB | 1 GiB | 64 MiB | Roughly 64 MiB plus overhead/metadata |
| After using another 128 MiB | 1 GiB | 192 MiB | Depends on pages actually accessed and kept resident |

These figures are **illustrative under a separate reserve/commit model**, not exact predictions for every OS. In environments with overcommit or different APIs, commit accounting may differ.

### 13.2. What Happens If the Entire 1 GiB Is Touched?

If the application gradually commits and writes the whole region:

- Commit demand rises.
- More pages become resident.
- Physical RAM usage can rise significantly.
- Memory pressure may push the OS to reclaim or page.
- If commit, cgroup, or VM limits are insufficient, operations can fail.

Reserving a large region prepares address space; it does not guarantee physical resources for every part of the region as workload grows.

## 14. Why Does a Successful Allocation Not Guarantee Using It to Completion?

A successful allocation only proves that **conditions at that API layer and moment** met the contract. Other conditions can change:

- Pages are not yet resident and must be allocated on first touch.
- The system is overcommitting and other processes also increase usage.
- A container/cgroup has a limit lower than total host RAM.
- A VM is RAM-constrained or subject to hypervisor ballooning/reclaim.
- Mappings can change or backing resources can fail.
- The process may hit address space or commit limits later.

Thus, critical applications should handle allocation and access errors per platform contract, bound concurrent data volume, and have load-shedding strategies.

### 14.1. Do Not Use Reserve as a Promise of RAM

If an application needs assurance that an important data region can be used, reserving addresses alone is insufficient. You must understand the OS's commit/backing APIs, process/VM/container limits, and the system's real capacity to supply resources.

Even a successful commit does not mean data is already in RAM, nor does it replace handling I/O, device, or other limit errors.

### 14.2. Pre-Touching Memory

Some applications proactively touch each page before serving real workload traffic. This can:

- Expose page fault/zero-fill overhead early.
- Make part of the needed region resident.
- Reduce certain latency surprises during real processing phases.

However, pre-touching also has CPU/RAM costs and can put the system under memory pressure sooner. It does not guarantee pages will remain resident permanently; the OS can still reclaim them later. Only use it with clear performance rationale and actual measurement.

## 15. Analyzing Failures by Layer

| Symptom | Potentially involved layer | Questions to check |
|---|---|---|
| Cannot reserve a large region | Address space | Is there enough contiguous address range? Any fragmentation or architectural limits? |
| Reserve succeeds but commit fails | Commit accounting/backing | What are current commit charge, commit limit, and quotas? |
| Commit succeeds, RSS rises on write | Demand paging/residency | Which pages are touched? Are there COW or file-backed mappings? |
| Mapping succeeds, first read is very slow | Page fault/I/O | Must pages be read from a file or swap? |
| RAM rises after creating many threads | Stack/allocator | How are stacks reserved/committed? Are there unnecessary threads? |
| High RSS despite low heap in-use | Mapping/cache/native memory | Are there file mappings, libraries, allocator arenas, or shared regions? |
| Process OOM-killed in container | Cgroup/quota | What are the container limit, memory usage, and memory events? |
| Machine paging continuously | System memory pressure | What are working set, swap, process count, and access patterns? |

### 15.1. Investigation Procedure

1. **Identify the metric being viewed:** virtual size, commit, private bytes, RSS, PSS, working set, or heap in-use?
2. **Identify the allocation layer:** application, allocator/runtime, OS mapping, or shared memory?
3. **Check region state:** reserved, committed, mapped, resident, dirty, or file-backed?
4. **Check policies:** overcommit, commit limit, swap/pagefile, cgroup/VM limits, and permissions.
5. **Observe page faults and I/O:** does first touch read storage, is there COW, is paging rising?
6. **Compare over time:** observe metrics before and after workload, rather than relying on one snapshot.
7. **Test representative workloads:** read-only, first write, repeated writes, freeing, and reallocating to separate costs.

Do not immediately increase memory limits just because virtual size is large. First determine whether that region is actually resident, committed, or causing pressure.

## 16. Memory in VMs and Containers

Address reservation and commit still happen at the process layer, yet underlying environments can add constraints.

### 16.1. In VMs

The guest OS manages process address spaces and pages from the VM's perspective. The hypervisor and host manage physical RAM assigned to the VM, along with mechanisms like ballooning or reclaim depending on the platform.

A process inside a guest may see available RAM per VM configuration, yet the physical RAM the host must provide also depends on:

- RAM allocated or reserved for the VM.
- RAM overcommit at the hypervisor layer, if enabled.
- Other VMs sharing the host.
- Ballooning, host-level swapping, and reclaim policies.
- Memory reserved for virtual devices or management components.

Therefore, **a successful commit inside a guest does not mean the host cannot experience memory pressure**. Observe both the guest OS and the host/hypervisor.

### 16.2. In Containers

Containers normally share the kernel of the host running the container. Process address regions and memory pages are still managed by that kernel, yet the process group can be bounded via cgroups or equivalent mechanisms.

For example, a host has 32 GiB of RAM while a container is allowed only 1 GiB. A process can reserve a 4 GiB address region because reservation does not necessarily consume RAM. Yet when it commits/touches enough pages to exceed the container limit, the workload can hit allocation failures or be handled according to memory-limit policy.

Points to remember:

- **Host having free RAM** does not mean a container is allowed to use more.
- **Large virtual size** does not necessarily count against memory limits the same way RSS/charge is counted.
- **Container memory usage** may count certain caches or shared memory per cgroup/tool definitions.
- Inspect limits and metrics in the workload's exact cgroup/namespace.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Reserving 1 GiB means 1 GiB of RAM is already occupied." | Reserve mainly holds virtual addresses; RAM is not necessarily allocated yet. |
| "Committing 1 GiB means 1 GiB is resident." | Commit and residency are two separate concepts. |
| "Virtual size is the amount of RAM the process uses." | Virtual size can include untouched regions, file mappings, and spare regions. |
| "A page fault is always a program bug." | Page faults can be normal demand paging; only some cases are invalid accesses. |
| "If allocation succeeds, every subsequent touch is guaranteed to succeed." | Overcommit, quotas, memory pressure, and other limits can cause failures later. |
| "Linux has the same reserve/commit API as Windows." | Linux has its own mapping and overcommit model; do not apply Windows semantics directly. |
| "Freeing an object makes RAM drop immediately." | The allocator may retain arenas for reuse; the OS reclaims only under suitable conditions. |
| "Summing RSS across processes equals RAM used." | Shared pages can be counted in multiple RSS values; check PSS and system metrics. |
| "A container gets RAM equal to total host RAM." | Containers can have separate memory limits that are much lower. |
| "Pre-touching guarantees pages stay in RAM." | The OS can still reclaim pages later. |

## 18. Key Takeaways and Application

When reading a memory number or investigating an allocation failure, ask five questions:

1. **Are we talking about addresses or data?** Has a virtual address region been reserved, or have data pages been accessed?
2. **Is it committed?** Under what contract has the OS recorded backing/commitment?
3. **Is it resident?** Is the page currently in RAM, or might it be loaded/created on first touch?
4. **Who is managing it?** Allocator/runtime, kernel, VM/hypervisor, or cgroup/container?
5. **Which metric is being measured?** Virtual size, commit charge, private bytes, RSS, PSS, working set, or heap in-use?

**Address reservation** handles holding a virtual address space range. **Commit** is the concept of committing resources/backing under OS policy. **Residency** reflects pages present in RAM at the time of measurement. These three concepts are related yet cannot substitute for one another.

In **RUNTIME_FUNDAMENTALS**, understanding these layers helps explain why an application can hold a large address region without using much RAM, why a successful allocation can still fail on access, and why virtual/commit/resident metrics differ. These principles apply to programs and software in general, independent of programming language.
