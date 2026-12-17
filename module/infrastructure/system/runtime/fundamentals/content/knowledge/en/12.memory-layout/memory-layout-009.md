# Virtual Addresses, Resident Memory, and Swap Memory

A process can see a very large address space while only a fraction of its pages reside in RAM at any moment. Some pages have not been brought into physical memory yet; some used pages may have been written out to swap storage; and some pages may be evicted from RAM because they can be re-read from the original file. Therefore, **virtual address space size**, **resident memory**, and **swap memory** describe different aspects of memory usage.

This lesson belongs to the **Memory Layout** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. The goal is to understand how the operating system and execution environment manage memory pages, why a process can have a virtual size larger than the RAM it uses, and what happens when the system comes under memory pressure.

## 1. Three Quantities That Cannot Be Used Interchangeably

### 1.1. Virtual Address Space

The **virtual address space** is the range of addresses a process or execution context can reference. In systems with virtual memory, address regions can be designated for code, data, heap, stack, libraries, mapped files, and other reserved regions.

Virtual size typically describes the total virtual address range mapped or reserved per the measuring tool's definition. An address region can exist without corresponding physical RAM pages yet; it may also be a reserved region, file-mapped region, or region with restricted permissions.

**Virtual size is not the amount of RAM the process occupies.** Reserving a large virtual address region does not mean the OS has allocated all that capacity as resident RAM.

### 1.2. Resident Memory

**Resident memory** is the portion of a process's memory whose pages are currently kept in physical RAM. Some tools report this under **Resident Set Size (RSS)** or a working set metric.

Resident memory can include:

- The process's private code and data pages.
- Heap/stack pages currently in use.
- Shared library pages.
- File-mapped pages that are currently resident.
- Other pages mapped by the system into the process space.

RSS can include shared pages. Therefore, summing RSS across multiple processes can count the same physical page multiple times.

### 1.3. Swap Memory (Swap / Pagefile)

**Swap** is storage space used by the operating system to hold certain memory pages when they are not kept in RAM. On some OSes, this area is a swap partition or swap file; on others, common terms are pagefile or paging file.

Swap is typically used to back private memory pages that cannot simply be discarded, such as modified anonymous pages. When a page moved out to storage needs to be accessed again, the OS may need to read it back into RAM.

**Swap is not a second RAM bank with RAM-like speed.** Storage devices typically have vastly higher latency than RAM; repeated accesses to pages requiring swap-in can severely degrade performance.

### 1.4. Quick Distinction Table

| Quantity | What does it describe? | Is it physical RAM in use? |
| --- | --- | --- |
| Virtual size | Virtual address range used/reserved per tool | Not necessarily |
| RSS | Resident pages attributed to the process | Yes, though may include shared pages |
| PSS | Shared pages proportionally apportioned to the process, on supporting systems | Yes, calculated to avoid double-counting shared pages |
| Working set | Set of resident pages per OS definition and measurement window | Usually yes, though exact semantics vary by OS |
| Swap usage | Amount of page contents currently held in swap space | No; resides on swap storage |
| Commit charge | Amount of memory the system has committed to back per OS rules | Not equal to resident RAM |

## 2. A Virtual Address Region Can Be in Multiple States

Not every virtual address region is managed the same way. For example:

- **Reserved:** addresses are set aside for later use, without necessarily having backing store or physical pages.
- **Committed/allocated:** the system has accepted an allocation commitment under its policy; pages may still not be resident.
- **Resident:** page contents are currently in RAM.
- **Swapped/pagefile-backed:** page contents are kept in swap space when not resident.
- **File-backed but not resident:** pages can be re-read from a file or backing source when accessed.
- **Unmapped/invalid:** addresses have no valid mapping in the current context.

Terminology and the reserved/committed distinction vary across operating systems. Do not assume all systems have the exact same state set or APIs.

Conceptual diagram:

```mermaid
flowchart TD
    A["Process virtual address region"] --> B{"Page accessed / has backing?"}
    B -->|"Unallocated or untouched"| C["Reserved / non-resident"]
    B -->|"Yes"| D{"Where is the page now?"}
    D -->|"RAM"| E["Resident page"]
    D -->|"Swap/pagefile"| F["Swapped page"]
    D -->|"Backing file"| G["File-backed, re-readable"]
    E -->|"Reclaimed by policy"| H["Reclaim / writeback / swap-out"]
    H --> F
    H --> G
    F -->|"Accessed again"| I["Swap-in to RAM"]
    G -->|"Accessed again"| J["Read/load page from file"]
    I --> E
    J --> E
```

The diagram shows common paths; not every page passes through all states. Clean code pages from an executable can be re-read from the file; modified anonymous pages may need swap; untouched pages may not need RAM yet.

## 3. Anonymous Pages and File-Backed Pages

To understand swap, distinguish the backing source of a page.

### 3.1. Anonymous Memory

**Anonymous memory** is a memory region without a regular file as its direct content source. Examples include the heap, stack, and certain private allocations.

When an anonymous page is created, the OS can allocate a RAM page when the process actually accesses it. If the page is modified and later reclaimed from RAM, the system may need to save its contents to swap/pagefile to restore it accurately when the process accesses it again.

### 3.2. File-Backed Memory

**File-backed memory** consists of pages whose contents are tied to a file or another backing object. Examples:

- Code pages of an executable or library.
- Memory-mapped files.
- File data held by the OS in the page cache.

If a file-backed page is clean and can be re-read from its backing source, the OS can usually drop the page from RAM without writing its contents to swap. When needed, the page is re-read from the file.

If a file-backed page was modified under a writable mapping mode, the system may need writeback to the file before reclaiming. Details depend on mapping mode and filesystem.

| Page type | Example | When reclaimed from RAM |
| --- | --- | --- |
| Anonymous | Heap, stack, private buffers | Contents may be written to swap/pagefile |
| Clean file-backed | Library code pages, unmodified file pages | Can be dropped and re-read from file |
| Modified file-backed | Modified mapped pages | May require writeback before reclaim |
| Shared memory | Inter-process exchange region | Depends on backing type and sharing mechanism |

Do not conclude every page evicted from RAM goes to swap. Some can be discarded because they can be reconstructed from files or other data sources.

## 4. RSS, PSS, and Working Set

### 4.1. RSS

**Resident Set Size** is the amount of resident pages attributed to a process as measured by the OS/tool. RSS is useful for tracking physical memory held by a process from its own viewpoint.

Key limitation: if two processes map the same shared library page, each process's RSS may count that page. When summing RSS, the total can exceed the actual RAM occupied by those pages.

### 4.2. PSS

**Proportional Set Size (PSS)** is a metric provided by some systems that proportionally splits shared pages among the sharing processes. For example, if one physical page is shared by four processes, each process may be billed one-quarter of that page in PSS.

PSS helps estimate resident memory more fairly when many pages are shared. Not every OS or tool provides this metric.

### 4.3. Working Set

**Working set** usually refers to the set of currently resident pages attributed to a process under a specific OS definition/measurement window. On some platforms, working set is a directly observable metric; on others, the term is used in memory analysis under a different model.

The working set changes with workload. When a program shifts to processing a new dataset, the working set can grow; when older regions stop being accessed, some pages may be reclaimed.

### 4.4. Example of Double-Counting Shared Pages

Suppose:

- Process A has 100 MB of private resident pages and shares 40 MB of pages with B.
- Process B has 60 MB of private resident pages and shares that same 40 MB with A.

If RSS counts all shared pages for each process:

| Metric | Process A | Process B | Total |
| --- | ---: | ---: | ---: |
| Private pages | 100 MB | 60 MB | 160 MB |
| Shared pages counted in RSS | 40 MB | 40 MB | 80 MB |
| RSS | 140 MB | 100 MB | 240 MB |

However, the actual physical pages of the group total **100 + 60 + 40 = 200 MB**, not 240 MB. If the two processes share equally, PSS can apportion 20 MB to each:

| Metric | Process A | Process B | Total |
| --- | ---: | ---: | ---: |
| Private pages | 100 MB | 60 MB | 160 MB |
| Proportional share of shared pages | 20 MB | 20 MB | 40 MB |
| PSS | 120 MB | 80 MB | 200 MB |

This is a simple two-process example; real systems have many processes, many mappings, and varying accounting policies.

## 5. How Does Swap/Pagefile Work?

When the system needs RAM for other work, the kernel may choose pages unlikely to be accessed soon to reclaim. For anonymous pages whose content must be preserved, the system can write the data to swap/pagefile. When the process accesses them again, the pages must be brought back to RAM.

### 5.1. Swap-Out

General process:

1. The system detects memory pressure or a need to reclaim RAM.
2. The kernel selects reclaimable pages according to policy.
3. If a page has contents needing preservation and lacks a suitable backing file, the kernel writes the contents to swap/pagefile.
4. The kernel updates mapping state and RAM frame management.
5. The physical frame can be reused for another page or task.

### 5.2. Swap-In

When a program accesses a swapped-out page:

1. CPU raises a page fault because the page is non-resident.
2. Kernel identifies the page to retrieve from swap/pagefile.
3. Kernel finds or allocates a physical frame.
4. Contents are read back into RAM.
5. Page table and related state are updated.
6. The faulting instruction resumes per system mechanisms.

Diagram:

```mermaid
sequenceDiagram
    participant P as Process
    participant MM as Memory Manager
    participant R as RAM
    participant S as Swap / pagefile
    P->>R: Access resident page
    MM->>MM: Select page to reclaim
    MM->>S: Write anonymous page contents to swap
    MM->>R: Reclaim frame
    Note over P,S: Later the process accesses the page again
    P->>MM: Access virtual address
    MM->>S: Read swapped page
    S-->>R: Load contents into frame
    MM-->>P: Update mapping and resume
```

This is a generalized flow. Operating systems may use various algorithms, memory compression, page caches, or background read/write mechanisms; not every page is swapped out immediately under pressure.

## 6. Page Reclaim: Reclaiming RAM Does Not Always Require Swap

**Page reclaim** is the family of OS mechanisms used to recover RAM frames from reclaimable pages. Swap is only one possibility.

Reclaimable RAM sources:

- Clean file-backed pages can be dropped from RAM because they can be re-read from the file.
- Modified file-backed pages can be written back to the file before dropping.
- Some anonymous pages can be written to swap/pagefile.
- Caches can be shrunk or discarded per policy.
- Unreferenced pages can be reclaimed when eligible.

This explains why a system can have large amounts of RAM used by the page cache yet still allocate memory to applications: clean cache can normally be reclaimed when needed. **RAM currently in use does not mean all RAM is locked down by applications and unfreeable.**

### 6.1. Clean Pages and Dirty Pages

- **Clean page:** contents in RAM match the backing store or a reconstructible source. The page can be dropped from RAM without writing out new contents.
- **Dirty page:** page has been modified relative to its backing store. Before reclamation, the system may need to write back to a file or write to swap depending on page type.

Not every dirty page goes to swap. A dirty file-backed page is usually written back to the file; a dirty anonymous page may need swap/pagefile if the system wants to reclaim RAM while preserving its contents.

## 7. Memory Pressure and What Happens When RAM Is Scarce

**Memory pressure** arises when demand to keep pages resident grows high relative to available RAM and reclaim capacity. The OS may react by:

- Reclaiming page cache and clean file-backed pages.
- Writing less-active anonymous pages to swap/pagefile.
- Compressing some pages in RAM if the platform supports it.
- Slowing allocations or waiting for resources.
- Rejecting allocations or terminating processes per policy when demand cannot be met.

### 7.1. Commit and Overcommit

Some operating systems distinguish **virtual allocation** from **commitment** — the level of memory the system has committed to back under its policy.

For example, a process can reserve a very large virtual address region without touching the pages. The OS can allow the reservation because not all of that region immediately requires RAM or backing.

**Overcommit** is a policy permitting total virtual requests/commitments to exceed certain available physical or backing limits, assuming not all regions are used simultaneously. If that assumption fails, the system can hit severe pressure and must reject allocations or trigger out-of-memory handlers.

The concepts of reserve, commit, commit limit, and overcommit vary across OSes. Do not use a virtual size number to deduce the exact amount of memory committed by the system.

### 7.2. Thrashing

**Thrashing** happens when the system spends excessive time reclaiming, writing pages out to storage, and loading pages back in, while useful work makes very little progress.

A typical cycle:

1. The active page set exceeds what fits in RAM.
2. The OS reclaims some pages to provide frames for other pages.
3. The program soon accesses those recently reclaimed pages again.
4. The system must reload them, potentially evicting yet other pages.
5. Paging I/O spikes, latency rises, and throughput falls.

Thrashing can leave the CPU doing little actual computation while the application becomes very slow from constantly waiting on memory I/O.

### 7.3. Out of Memory and OOM

When unable to satisfy a memory request, the OS may:

- Return an allocation error to the application.
- Reject a new commit or mapping.
- Trigger a mechanism selecting a process to terminate, such as an OOM killer on some systems.
- Throttle or terminate processes exceeding quota/cgroup/job limits.

Exact behavior depends on OS and configuration. **Full swap does not always crash the whole machine immediately**, and not every allocation failure stems from swap exhaustion. Causes can also include process limits, address-space fragmentation, container quotas, or allocator limits.

## 8. Reading Memory Metrics Correctly

When observing a process or server, know which quantity the tool reports.

| Metric | Common meaning | Warning when interpreting |
| --- | --- | --- |
| Virtual size / VSize | Total virtual address space per tool definition | Can include reservations, mappings, and non-resident pages |
| RSS / resident set | Resident pages attributed to process | May double-count shared pages when summing across processes |
| PSS | Proportional split of shared pages | Not available on every platform; check docs for calculation |
| Private dirty | Modified private pages | Can be hard to reclaim without suitable backing |
| Shared clean | Unmodified shared pages | Can be shared across processes and easier to reclaim |
| Swap usage | Process pages currently kept in swap/pagefile per tool | Does not indicate full RAM pressure or swap-in/out rate |
| Page faults | Accesses needing fault handling | Distinguish minor/major or fault type per OS |
| Commit charge | Memory committed per system policy | Not equivalent to RSS or resident RAM |

### 8.1. Minor and Major Page Faults

On some systems, page faults are categorized as:

- **Minor/soft fault:** requires mapping or state handling without reading data from a storage device, e.g., a page already in RAM but not yet mapped into the process as needed.
- **Major/hard fault:** requires an I/O operation to fetch data from storage, such as reading a page from a file or swap.

Names and counting vary across platforms/tools. A major fault is not necessarily a program bug; it can be normal paging activity. However, high and continuous major faults can raise latency.

### 8.2. Swap Usage Alone Does Not Tell the Full Performance Story

A machine with non-zero swap usage is not necessarily having trouble. Infrequently used pages may have been swapped out earlier and never touched again. Conversely, a machine using zero swap yet nearly out of RAM and constantly reclaiming caches can still be under memory pressure.

To evaluate properly, examine simultaneously:

- Available RAM and resident trends.
- Swap-in/swap-out rates or paging I/O.
- Major page faults and I/O wait time.
- Process working sets and workload characteristics.
- Application queues, latency, and throughput.
- VM/container/job memory limits.

## 9. Numerical Example: Large Virtual Size with Smaller RSS

Suppose a process has the following regions (illustrative numbers):

| Region | Virtual address size | Resident pages | Swapped or re-readable pages |
| --- | ---: | ---: | ---: |
| Executable and libraries | 500 MB | 180 MB | Remainder may be unloaded or re-readable from file |
| Anonymous heap | 1,200 MB | 350 MB | 100 MB currently held in swap |
| Stack and other private data | 300 MB | 120 MB | Untouched or reclaimed portion |
| File mappings | 2,000 MB | 150 MB | Mostly non-resident; re-readable from file |
| **Total** | **4,000 MB** | **800 MB** | **100 MB swap** |

In this example:

- Virtual size is 4,000 MB based on the listed address ranges.
- RSS is approximately 800 MB assuming those pages are billed to the process.
- Swap usage is 100 MB.
- You cannot add 4,000 + 800 + 100 MB and call that total physical memory used by the process; those quantities describe different states.

If the process accesses a swapped heap page, the OS must bring that page back into RAM. RSS may rise after swap-in. If it accesses a non-resident file-mapped page, the system can read the page from the file instead of swap.

## 10. What Happens When a Process Is Rarely Used?

Suppose a machine runs multiple applications while one process is untouched for a long time. The OS may reclaim part of that process's pages to free RAM for more active processes.

When the user returns:

1. Some pages remain resident and are accessed quickly.
2. File-backed pages can be re-read from the file.
3. Swapped anonymous pages may have to be read from swap/pagefile.
4. Unallocated or untouched pages can be allocated on first access.
5. Some pages may be reclaimed again if memory pressure stays high.

That is why an application just brought back to the foreground can respond sluggishly for a short while: its working set must be reloaded. This differs from the program having to restart completely.

## 11. Ways to Reduce Memory Pressure in Software

A runtime or application can reduce memory pressure by:

- Bounding caches and queues rather than retaining data indefinitely.
- Releasing buffers, mappings, and handles when no longer needed.
- Streaming data or processing in small batches instead of loading whole large files.
- Touching or initializing data regions only when needed.
- Reducing payload copies; using shared memory or zero-copy when benefits are worthwhile and protocols are safe.
- Limiting concurrency so too many working sets are not active simultaneously.
- Using data structures with good locality to reduce active page count.
- Monitoring private and shared memory, not just a single RSS number.
- Setting sensible limits for containers, workers, or processes and testing near those limits.

Memory optimization requires balance. Too small a cache can increase I/O; too large a cache can push other useful pages out of RAM. Freeing data too eagerly can increase allocations and recomputation. Measure under real workloads.

## 12. Diagnosing Issues Related to Virtual Memory and Swap

| Symptom | Possibilities to check | Diagnostic questions |
| --- | --- | --- |
| Virtual size rises while RSS stays nearly flat | Reserved regions, large mappings, lazy allocation | How many pages are actually touched? Which regions are only reserved? |
| RSS climbs continuously | Heap, caches, mappings, resource leaks | Are private or shared pages growing? Is data retained intentionally? |
| Swap usage high yet machine responds well | Rarely used pages swapped out earlier | Is there active swap-in/out right now? Does the workload re-access those pages? |
| Swap-in/out spikes sharply | Working set exceeds RAM or workload shifts continuously | Is there thrashing? Which process grew its working set? |
| Major page faults rise | Loading pages from files or swap | Are faults from file-backed or anonymous pages? What is I/O latency? |
| Allocation fails despite free RAM | Commit limit, quota, virtual space, fragmentation, or allocator | Which layer failed? Does the process/container have its own limit? |
| Application slow after idle period | Working set was reclaimed | Do many pages need swap-in or re-reading from files? |
| OOM kill or process termination | Memory pressure, cgroup/job limits, commit | Which process exceeded limits? Where did memory growth come from? |

### Analysis Procedure

1. **Specify metric and tool:** virtual size, RSS, PSS, working set, swap, commit, or page faults.
2. **Observe trends over time:** a single snapshot cannot show whether pages are actively thrashing in swap or sitting idle there.
3. **Separate private and shared pages:** inspect shared mappings, libraries, and PSS if available.
4. **Identify backing source:** anonymous, file-backed, shared memory, or special regions.
5. **Correlate with workload:** request count, data sizes, worker count, caches, queues, and idle-to-active transitions.
6. **Check limits:** host RAM, swap/pagefile, commit limit, container quotas, and process limits.
7. **Find root cause:** rising allocations, unbounded caches, retained data, oversized working set, or workload exceeding machine capacity.

Do not conclude "memory leak" solely because RSS increased; growth may stem from caches, warm-up, or working-set expansion. Check whether memory grows unboundedly, whether it can be reclaimed, and how it correlates with load.

## 13. Environments Without Swap

Not every system has swap/pagefile:

- Some servers or containers are configured with swap disabled.
- Embedded devices may have only RAM and flash with fixed memory policies.
- Real-time systems may avoid paging to preserve predictable latency.
- Some environments may use memory compression or other reclaim mechanisms.

Without swap, the system can still reclaim clean file-backed pages, shrink caches, reject allocations, or terminate processes when RAM runs low. Having no swap does not mean all virtual memory regions must be resident; untouched pages can still remain unallocated of frames.

In real-time systems, having a page evicted to storage and re-read later can introduce unacceptable latency. Therefore, software with strict timing requirements often designs memory and page-locking/allocation-limit policies matched to platform capabilities.

## 14. Common Misconceptions

**"Virtual size is the amount of RAM the process is using."** Incorrect. Virtual size describes address ranges; many pages may be non-resident or merely reserved.

**"RSS is all the process's private memory."** Incorrect. RSS often includes shared pages; PSS or private metrics may be better when apportioning cost.

**"High swap usage always means the machine is slow."** Not necessarily. Rarely used pages can sit in swap without generating continuous I/O. Check swap-in/out and actual latency.

**"Every page evicted from RAM is written to swap."** Incorrect. Clean file-backed pages can be re-read from files; caches can be discarded.

**"A page fault is a program bug."** Incorrect. Faults can be normal mechanisms for loading pages, performing COW, or handling memory mappings.

**"If free RAM exists, allocation will definitely succeed."** Incorrect. Address space, commit policies, quotas, permissions, fragmentation, and allocator limits still apply.

**"Without swap, you cannot have virtual memory."** Incorrect. Virtual memory and swap are separate concepts; a system can use virtual mappings without swap space.

## 15. Self-Check

**Question 1.** A process has 8 GB virtual size and 900 MB RSS. Is there a contradiction?

**Answer:** No. Virtual address regions can be much larger than currently resident pages; some regions may be untouched, reserved, or file-backed.

**Question 2.** Two processes' RSS values both count the same 20 MB of library pages. Summing both RSS values can count those pages how many times?

**Answer:** Potentially twice. Only one shared physical copy exists, yet each process's RSS may count the full pages.

**Question 3.** A clean library code page is reclaimed from RAM. Must the OS write it to swap?

**Answer:** No. If it can be re-read from the library file, the system can drop the page and reload it when needed.

**Question 4.** A modified anonymous heap page is swapped out. When the program accesses it again, what can happen?

**Answer:** A page fault can trigger the kernel to read the page from swap/pagefile into a RAM frame, update the mapping, and resume the access instruction.

**Question 5.** A machine has 2 GB swap usage, yet current swap-in/out is near zero. Can we conclude the machine is thrashing?

**Answer:** No. Occupied swap space does not indicate current paging rate. Thrashing requires checking continuous paging activity and its impact on application progress.

**Question 6.** Can a machine configured without swap still use virtual memory?

**Answer:** Yes. The system can still map virtual addresses, page, use file-backed mappings, and reclaim clean pages without swap.

**Key takeaway:** **Virtual size** indicates address range; **resident memory** indicates pages currently in RAM; **swap/pagefile** holds certain pages moved out of RAM so they can be restored. To understand memory pressure, distinguish anonymous vs. file-backed pages, RSS vs. PSS, swap usage vs. paging rate, and working set vs. reserved address regions. These quantities help accurately analyze performance and memory behavior in the runtime of programs/software in general.
