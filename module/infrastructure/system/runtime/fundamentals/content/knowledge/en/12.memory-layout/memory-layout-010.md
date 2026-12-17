# Reading a Process Memory Map and Interpreting Metric Groups

When a program runs, it does not occupy just a single block of RAM. The operating system gives the process a **virtual address space**; inside that space lie multiple mapped regions with different purposes and data sources. Some hold instructions, some hold static data, heap, thread stacks, shared libraries, file mappings, and regions serving the runtime or operating system.

Monitoring tools can display dozens of numbers such as **Virtual Size (VSZ/VSS), Resident Set Size (RSS), Working Set, Private Bytes, PSS, USS, Commit, Swap, and Page Faults**. These numbers measure different aspects. Looking at just one number and concluding "the application is using that much RAM" or "there is a memory leak" easily leads to misdiagnosis.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independent of Programming Language**. Runtime here means the runtime of programs and software in general, not belonging to one specific language. The goal is to read a process memory map, understand what each region represents, interpret metric groups accurately, and connect them to application, runtime, OS, and hardware behavior.

## 1. Starting from the Process Address Space

An ordinary process does not access physical RAM by choosing physical addresses itself. It works with **virtual addresses** within an address space established and protected by the operating system.

When the CPU executes a memory read or write instruction, memory management hardware (MMU) and OS-managed mapping structures translate virtual addresses into physical locations or determine that a page needs to be loaded or allocated. This mechanism provides isolation: two processes can use the exact same virtual address while mapping to different physical pages.

~~~mermaid
flowchart TD
    P["Process A<br/>Virtual address space"] --> T["Page tables / mapping"]
    T --> R["RAM physical pages"]
    Q["Process B<br/>Virtual address space"] --> U["Page tables / mapping"]
    U --> R
    T -.->|"May map shared pages"| R
    U -.->|"May map the same pages"| R
~~~

The diagram illustrates how two separate address spaces can map to a shared physical page, such as a shared library code page or shared memory. Other regions of each process can map to private pages.

**Virtual memory does not equal used RAM.** A virtual address region can be reserved or mapped without having corresponding physical pages in RAM. Conversely, pages can remain resident in RAM because they were accessed recently, even when the application no longer holds many logical objects in the heap.

## 2. What Regions Typically Make Up a Process Memory Map?

The conceptual diagram below depicts a typical application process. Low/high addresses and exact arrangement depend on OS, architecture, loader, and runtime; the figure is not a fixed address map.

~~~mermaid
flowchart TB
    subgraph VA["Process virtual address space (illustrative)"]
        direction TB
        K["Kernel-reserved region / space inaccessible to process"]
        ST["Thread stacks<br/>frames, local vars, return state"]
        MM["Memory mappings<br/>file mapping, shared memory, anonymous mapping"]
        SH["Shared libraries / runtime modules"]
        HP["Heap / dynamic allocation region<br/>allocator, objects, buffers"]
        DS["Data and BSS<br/>static vars / global data"]
        RO["Read-only data<br/>constants, data tables"]
        TX["Text / code<br/>machine instructions"]
        G["Guard pages / protected regions"]
        K --- ST --- MM --- SH --- HP --- DS --- RO --- TX --- G
    end
~~~

The diagram lists common groups only; actual ordering can differ and multiple regions of the same kind may be interleaved.

### 2.1. Text / Code Segment

Region holding machine instructions of the executable or loaded modules. Code pages are usually mapped read and execute; multiple processes can share code pages of the same executable or library if contents are unchanged.

The code segment does not necessarily get read completely into RAM when the process launches. The OS can use demand paging: pages are brought in only when actually accessed.

### 2.2. Read-Only Data

Holds read-only data such as constants, lookup tables, or literals placed in the image. Depending on format and platform, some data may be merged with the code region or other mappings.

### 2.3. Data and BSS

- **Data segment:** typically holds global or static variables with non-zero initial values in the image.
- **BSS:** typically represents global/static variables initialized to zero or lacking explicit initial data; the loader sets up the appropriate initial state.

Exact names and boundaries depend on executable format and toolchain. Not every runtime surfaces them as clearly identifiable separate mappings.

### 2.4. Heap

The heap is a region or set of regions serving dynamic allocation. The runtime allocator can acquire regions from the OS and subdivide them into smaller blocks for objects, buffers, and data structures.

A process may have multiple heaps or arenas. The runtime's logical heap does not necessarily correspond to a single mapping in the OS memory map. An allocator may retain regions acquired from the OS for reuse even after application objects are freed.

### 2.5. Thread Stacks

Each OS thread usually has its own stack to hold call frames, local variables, return addresses, and necessary execution state. New threads can increase virtual address space reserved for stacks and can increase resident RAM when stacks are touched.

Stacks usually have size limits and may have guard pages to detect out-of-bounds accesses. Reserved stack size does not necessarily equal currently resident RAM.

### 2.6. Memory Mappings

The OS can map files, libraries, shared memory, or anonymous regions into the address space. Mappings can be private or shared, read-only or writable, file-backed or anonymous.

A large file mapping does not mean the whole file has been read into RAM. Only accessed pages become resident; pages can also be reclaimed from RAM when the system needs memory.

### 2.7. Shared Libraries and Runtime Modules

Shared libraries are typically loaded as separate mappings. Read-only code portions can share physical pages across multiple processes; writable data usually requires per-process state unless explicitly shared.

The runtime may also be statically linked into the executable, dynamically loaded as a library, or embedded in a host process. Thus, seeing no mapping named "runtime" does not prove a program has no runtime.

### 2.8. Guard Pages and Protected Regions

Certain address regions are left inaccessible or given special permissions to catch stack overflows, invalid accesses, or guard boundaries. They can show up in virtual memory maps without corresponding to large physical RAM usage.

## 3. Reading a Map by Address, Permissions, and Backing

A memory map typically has multiple columns. Presentation varies across tools and OSes, yet common fields to inspect include:

| Field | Meaning | Questions when reviewing |
| --- | --- | --- |
| **Address range** | Start and end virtual addresses of the mapping. | Where is each region located? Any unusual overlaps? |
| **Size** | Size of the address region or mapping. | Is this virtual size or resident size? |
| **Permissions** | Read, write, execute, or sharing flags. | Why is this region writable/executable? |
| **Private / shared** | How the mapping or pages are shared per tool definition. | How much is truly private? |
| **Backing / path** | Backing file or object for the mapping; may be anonymous. | Did this come from an executable, library, file, or dynamic allocation? |
| **Offset** | Position in the backing file, if any. | Which part of the file does this mapping represent? |
| **Resident / dirty** | Whether pages are in RAM or have been modified. | Which regions consume real RAM, and which need writeback? |

For example, a Linux memory map may have lines similar to:

~~~text
7f1200000000-7f1200200000 rw-p 00000000 00:00 0
7f1201000000-7f1201100000 r--p 00000000 08:01 12345 /usr/lib/example.so
7f1201100000-7f1201180000 r-xp 00100000 08:01 12345 /usr/lib/example.so
7f1201180000-7f12011a0000 rw-p 00180000 08:01 12345 /usr/lib/example.so
~~~

This is an illustrative example, not output from a specific machine. In `/proc/PID/maps`:

- The first column is the virtual address range.
- Permission characters typically denote read/write/execute and private/shared mapping.
- Offset, device/inode info, and path appear if the mapping is file-backed.
- Anonymous mappings may lack a file path.

Do not conclude an `rw-p` mapping is the application heap solely from permissions. It could be an allocator arena, anonymous mapping, stack, buffer, or another data region. Combine address, size, backing, `smaps` details, and runtime activity.

## 4. What Is Virtual Size (VSZ/VSS)?

**Virtual Size** or **Virtual Memory Size** describes total virtual address space calculated per the tool's rules. On Linux, VSZ usually denotes the process's total virtual address space; VSS is a common term in some other tools/definitions.

Virtual size may include:

- Mapped code/data regions.
- Heap and anonymous mappings.
- Reserved stacks.
- Shared libraries.
- Memory-mapped files.
- Reserved but non-resident address regions.
- Other mappings depending on OS.

Therefore, a large VSZ **does not mean** the process occupies an equal amount of physical RAM.

For example, a process can reserve several gigabytes of virtual address space for gradual use while having touched only a small fraction. On 64-bit systems, wide address spaces make large reservations rarely reflect immediate RAM pressure directly.

### 4.1. When Is VSZ Useful?

VSZ can help spot:

- A process creating many mappings or reserving huge address regions.
- Heap/stack/arena expansion trends.
- Growing numbers of libraries or file mappings.
- Address space approaching architectural or process limits.

However, VSZ is insufficient to answer "how much more RAM does the machine need for this process?" To assess RAM pressure, examine resident/working set, private memory, commit, and system status.

## 5. RSS: Pages Resident in RAM

**Resident Set Size (RSS)** is the total amount of process pages currently resident in RAM per tool definition. RSS typically includes private pages and shared pages mapped by the process.

Important point: if two processes map the same shared library page, each process's RSS may count that entire page. Summing RSS across two processes can count the same physical page multiple times.

RSS helps approximate: **"How many pages are in RAM and mapped into this process?"** Yet it is not always the private RAM exclusively consumed by that process.

RSS can increase when:

- The process touches more code or data pages.
- The heap allocates and uses additional pages.
- Thread stacks grow in residency.
- File mappings are read further.
- Shared libraries or shared memory are accessed.
- The runtime builds caches or retains objects.
- The OS changes page residency states.

RSS can drop when pages are reclaimed, mappings are unmapped, memory is freed, or the process stops holding regions. However, allocators may retain OS-acquired regions, so freeing objects does not always lower RSS immediately.

## 6. PSS and USS: How Is Shared RAM Accounted For?

To avoid counting every shared page in full for each process, some tools provide:

- **PSS (Proportional Set Size):** shared pages are divided proportionally among the processes sharing them; private pages are counted in full for the process.
- **USS (Unique Set Size):** the process's private resident memory, not shared with other processes per tool definition; typically corresponds to private resident pages.

For example, suppose a 4 KiB physical page is mapped by three processes. Each process may have 4 KiB counted in RSS for that page, whereas PSS apportions roughly 4/3 KiB to each process. Summing PSS across processes on the same system avoids double-counting shared pages, provided metrics are collected concurrently under the same definition.

| Metric | Private resident pages | Shared resident pages | Meaning |
| --- | --- | --- | --- |
| **RSS** | Counted in full | Usually counted in full per process | Resident size mapped into the process. |
| **PSS** | Counted in full | Split proportionally by sharing process count | Estimated resident portion apportioned to the process. |
| **USS** | Counted in full | Not counted | Estimated private resident memory of the process. |

Exact definitions can vary by tool. PSS and USS are not available on every platform or API. USS also does not mean all committed private memory; it typically focuses on the private resident portion.

### 6.1. Summation Example

Suppose processes A and B both map a library with 20 MiB of shared pages; each process also has 30 MiB of private resident pages.

- A's RSS: roughly 50 MiB.
- B's RSS: roughly 50 MiB.
- Total RSS: roughly 100 MiB.
- If only A and B share that 20 MiB portion, each process's PSS is roughly 30 + 10 = 40 MiB.
- Total PSS is roughly 80 MiB.
- Each process's USS is roughly 30 MiB.

Actual numbers depend on which pages are shared, how many processes map them, residency state, and tool calculation. The example simply illustrates why **total RSS can exceed unique physical pages**.

## 7. Working Set, Private Bytes, and Commit on Windows

Windows uses different terminology. When viewing Task Manager, Resource Monitor, Performance Monitor, or memory-map analysis tools, check what each column measures.

| Common term | General meaning | Do not confuse with |
| --- | --- | --- |
| **Working Set** | Process pages currently resident in RAM per Windows definition. Can include private and shareable pages. | Total virtual address space or private memory. |
| **Working Set – Private** | Private portion of the process's working set per counter/tool. | Total private committed bytes. |
| **Private Bytes** | Private memory committed to the process per Windows counter definition. | Amount of RAM currently resident. |
| **Commit Size / Private Commit** | One way of displaying committed memory, depending on tool. | Physical RAM currently used. |
| **Virtual Size** | Virtual address space used or reserved per tool definition. | Working Set. |

Column names can vary across Windows versions and tools. Read specific counter descriptions before comparing numbers across two sources.

A process with high Private Bytes yet low Working Set may have many committed private regions currently non-resident in RAM. Conversely, Working Set can rise due to accessed file-backed or shared pages while Private Bytes changes little.

## 8. Commit, Reserve, and Resident Are Three Distinct Concepts

A virtual memory region can pass through different states:

1. **Reserve:** set aside a virtual address range for later use; does not necessarily have physical backing or commit.
2. **Commit:** OS accepts an obligation to provide backing for the memory region under its management model. Backing can be RAM or pagefile/equivalent.
3. **Resident:** pages are currently present in physical RAM.

A committed page is not necessarily resident. A reserved region is not necessarily committed. Thus, commit and RSS metrics cannot substitute for each other.

~~~mermaid
flowchart TD
    A["Virtual address range"]
    A --> B["Reserved"]
    B --> C["Committed"]
    C --> D["Resident in RAM when loaded/touched"]
    D --> E["May be reclaimed / paged out"]
    E --> F["May be reloaded on access"]
~~~

This is a generalized model; exact terms and mechanisms depend on the OS. Some platforms have commit mechanisms differing from Linux overcommit, and Windows counter names should not be applied directly to Linux or vice versa.

### 8.1. Why Does Commit Matter?

Commit helps reveal **memory resource commitments** and the risk that the system cannot satisfy further allocations, even when current RSS is not yet large. If commit charge approaches the system limit, processes may hit allocation errors or the system may face pagefile/backing pressure.

On Linux, overcommit and cgroup memory accounting follow a different model from Windows commit. When reading metrics, distinguish:

- Mapped virtual memory.
- Touched and resident memory.
- Anonymous/file-backed memory.
- Swap.
- Container/cgroup memory limits.
- Commit accounting if provided by tools/OS.

## 9. Page Faults: When Accessing Non-Resident Pages

A **page fault** occurs when the CPU accesses an address whose mapping/page state requires OS handling. A page fault is not automatically a program error. Many page faults are a normal part of virtual memory.

Two common groups on Linux:

- **Minor (soft) fault:** OS handles it without reading data from a storage device, e.g., page already in RAM or needing mapping/COW setup.
- **Major (hard) fault:** requires an I/O operation to retrieve the page from backing store, such as reading a file or swap.

On other platforms, classification and counters may differ. A page fault can be valid and fast; large numbers of major faults can signal I/O pressure or a working set that does not fit in RAM.

### 9.1. Copy-on-Write Can Also Cause Page Faults

After fork-like process creation, parent and child may map pages via copy-on-write. When one writes, the OS handles the fault, creates a page copy, and updates the mapping. This is expected behavior, not automatically a bug or leak.

### 9.2. Page Faults and Memory Leaks Differ

- Page faults measure page-access events requiring OS intervention.
- A memory leak is memory resources no longer needed yet still retained/unreclaimed by design.
- High page fault rates can come from large working sets, random access, file mappings, or COW.
- A memory leak can cause RSS/commit to climb steadily without necessarily causing immediate major page faults.

Read multiple metrics together and observe over time.

## 10. Swap and Pagefile

**Swap/pagefile** is where the operating system can store certain memory pages when not keeping them in physical RAM, per platform management mechanisms. When a process re-accesses a page moved out of RAM, the OS may need to read the page back in.

Swap does not mean "memory the process is actively using," nor is it automatically an error sign. Infrequently used pages may be moved out of RAM to make room for hotter pages. However, continuous swap-in/swap-out activity can severely degrade performance.

Distinguish:

- **Swap used:** amount of swap/pagefile occupied per counter.
- **Swap I/O:** rate of reading/writing pages in/out of swap.
- **RSS:** currently resident pages of the process.
- **Commit:** memory commitment per OS model.
- **Memory pressure:** system state lacking capacity to satisfy memory demand, potentially leading to reclaim, swap, or process kills.

A process whose RSS drops while swap rises has not necessarily freed logical data. Pages may simply have been paged out. Conversely, high swap used without notable swap I/O may be cold pages sitting in swap for a long time.

## 11. Runtime Heap and OS Metrics

Runtime allocators usually manage memory at a higher layer than the OS. When an application requests an object or buffer, the allocator may take a block from an existing pool/arena. When the object is freed, the block may return to the pool rather than immediately back to the OS.

~~~mermaid
flowchart TD
    A["Application requests object"]
    R["Runtime allocator"]
    P["Pools / arenas / free lists"]
    O["OS virtual memory / mappings"]
    H["RAM physical pages"]
    A --> R
    R -->|"Block available"| P
    R -->|"Need more region"| O
    O --> H
    A -->|"Free object"| R
    R -->|"Reuse block"| P
~~~

This produces distinct metrics:

- **Live bytes:** data of objects still kept alive by the application/runtime.
- **Allocated bytes:** memory the allocator assigned to active blocks, potentially including overhead.
- **Reserved bytes:** regions held ready by the allocator for future allocations.
- **Committed bytes:** regions with OS-committed backing per platform model.
- **Resident bytes:** portions of pages currently in RAM.

These numbers are not equal. For instance, live objects drop after GC or application frees, yet the allocator keeps arenas for reuse. Then live bytes drops while RSS stays nearly flat.

### 11.1. Garbage Collection and RSS

A runtime with a garbage collector reclaims unreachable objects. Yet GC does not necessarily return all heap pages to the OS right away. It may retain the heap to cut future allocation overhead, compact objects, or reuse free regions.

Thus:

- Dropping heap used signals live data decreased.
- Heap committed/reserved may remain high.
- RSS may not drop immediately.
- If memory pressure rises, the runtime or OS may have mechanisms to shrink/release more regions.
- If live heap grows steadily across equivalent workload cycles, check retention, caches, and leaks.

Do not judge GC solely by RSS after one collection.

## 12. Shared Memory and File-Backed Memory

A process can map data from files or shared memory regions. These regions must be distinguished from private heap.

### 12.1. File-Backed Mapping

A file-backed mapping links a virtual address range to file contents. When the process reads a page, the OS can bring the file page into the page cache and map it into the process. Multiple processes reading the same file can share physical pages.

If a process modifies a mapping under private copy-on-write mode, modifications can create private pages rather than writing to the file. Shared writable mappings follow different rules and can modify shared data or the backing file per API.

### 12.2. Shared Memory

Shared memory lets multiple processes map the same physical memory region or shared object. It is useful for high-performance IPC, yet requires clear synchronization and ownership rules.

### 12.3. Why Do File Mappings Increase RSS?

A large file mapping can have huge virtual size even before all of it is read. As the application accesses more pages, RSS can grow. If pages are file-backed and shareable, PSS apportions the shared part; each process's RSS may count shared pages.

When analyzing memory, examine which mappings are anonymous, file-backed, private, or shared, instead of blaming every growing region on a heap leak.

## 13. Thread Stacks and Impact on Memory Footprint

Each OS thread normally needs a stack. As thread count grows, a process can increase virtual size significantly because each stack reserves an address region. Resident RAM grows depending on how much stack is actually used.

For example, 200 threads with 1 MiB stack reservations each can increase virtual address reservations by roughly 200 MiB, without implying 200 MiB of physical RAM is used. Some systems commit stacks in specific ways; check platform-accurate counters.

Signs to watch:

- Thread count rising continuously.
- Virtual size scaling with thread count.
- RSS rising as threads touch more stack pages.
- Stack overflow or thread-creation failures upon hitting limits.
- Worker pools sized larger than real demand.

Tasks/coroutines do not necessarily have a separate OS stack per task. A runtime may store continuations/frames on the heap or use stackful coroutines with separate stack regions. Therefore, distinguish **thread count** from **task count**.

## 14. Reading Metrics in a Concrete Scenario

Suppose a process has the following illustrative metrics:

| Metric | At T0 | After 10 minutes |
| --- | ---: | ---: |
| Virtual size | 2,400 MiB | 3,100 MiB |
| RSS | 420 MiB | 680 MiB |
| PSS | 310 MiB | 470 MiB |
| USS | 190 MiB | 350 MiB |
| Runtime live heap | 120 MiB | 135 MiB |
| Runtime reserved heap | 300 MiB | 520 MiB |
| Thread count | 24 | 40 |
| Swap resident/usage attributed | 0 MiB | 0 MiB |

This is hypothetical data. A well-grounded reading:

- Virtual size rose 700 MiB: additional mappings or address regions were reserved/committed per tool accounting.
- RSS rose 260 MiB: more pages are resident.
- PSS and USS also rose noticeably: both apportioned resident and private resident portions increased.
- Live heap rose only 15 MiB: live runtime objects do not explain the entire RSS increase.
- Reserved heap rose 220 MiB: the allocator retained more regions to serve allocations.
- Thread count rose by 16: thread stacks and per-thread data may contribute.
- No swap reported: this memory has not currently been moved to swap per active counters.

**Cannot conclude a memory leak yet.** Check which mappings grew, which allocator arenas grew, which component created threads, whether caches are bounded, and whether metrics drop after load ends or across repeated workload cycles.

## 15. Reading Trends Over Time Instead of One Snapshot

A single snapshot only shows state at one moment. Diagnosis requires time-series metrics tied to load and application events.

| Observed pattern | Hypothesis to verify |
| --- | --- |
| RSS rises at startup then stabilizes | Loading code/data, initial caches, allocator arenas, or lazy initialization. |
| Live heap and USS rise together each cycle | Object retention, unbounded cache, or leak. |
| Live heap drops yet RSS stays flat | Allocator retains arenas, GC hasn't returned pages, or page residency remains high. |
| VSZ rises while RSS stays nearly flat | Large reservations/mappings untouched or mostly non-resident. |
| RSS rises while PSS changes little | Possible growth in shared pages; inspect mappings and sharing process count. |
| Thread count and VSZ rise together | Thread creation, stack reservation, or worker leak. |
| Major faults and swap I/O rise | RAM pressure, working set doesn't fit, or accessing cold mappings. |
| Anonymous private memory climbs steadily | Heap/allocator, anonymous mappings, or other private regions; classify mappings. |
| File-backed RSS rises during data reads | Page cache/file mappings becoming resident; not necessarily a heap leak. |

Mark milestones: process start, deployment, load ramp, cache warm-up, GC, thread-pool resize, file mapping, restart, and shutdown. When curves shift, correlate with those events.

## 16. Distinguishing Memory Leak, Cache Growth, and Allocator Retention

These three phenomena can all raise memory metrics, yet causes and remedies differ.

### 16.1. Memory Leak or Unintended Object Retention

Data no longer needed remains held by references, registries, queues, callbacks, caches, or handles. Live heap or private memory can climb across equivalent workload cycles without returning to baseline.

Inspect object retention, reference graphs, allocation profiles, queue backlogs, listeners/subscriptions, and native resources.

### 16.2. Intentional Cache Growth

Caches retain data to reduce latency or I/O. They may grow up to a bound and stabilize, or use TTL/eviction policies. Without bounds, a cache can produce uncontrolled memory growth even if not a leak in the lost-reference sense.

Inspect cache size, hit/miss rates, evictions, TTLs, cardinality, and memory budgets.

### 16.3. Allocator Retention

Objects were freed, yet the allocator retains blocks or arenas for reuse. Runtime live bytes drops while RSS does not drop correspondingly. This can be normal optimization behavior; however, excessive allocator retention or fragmentation can push footprint past budget.

Inspect allocator allocated/free/reserved/committed metrics, fragmentation, and ability to return regions to the OS.

| Sign | Leak/retention | Cache growth | Allocator retention |
| --- | --- | --- | --- |
| Live objects | May rise | Rises with cache entries | May drop |
| Cache metrics | Not necessarily | Usually rises correspondingly | Not necessarily |
| Free blocks in allocator | May be low | May be low if cache holds objects | May rise |
| RSS | May rise | May rise | May stay high |
| When workload stops | Usually stays held unintentionally | May stay held per TTL/eviction | Retains arenas for reuse |
| Investigation direction | Reference/retention graphs | Cache policy and cardinality | Allocator stats and fragmentation |

Do not draw conclusions from RSS alone. Combine runtime metrics, OS mappings, and behavior across multiple cycles.

## 17. Memory Fragmentation and Gaps Between Used/Reserved

**Fragmentation** happens when free memory is split into regions inconvenient for allocation requests. Distinguish:

- **Internal fragmentation:** allocated block is larger than actually needed; surplus sits inside the block.
- **External fragmentation:** total free space suffices yet is split into many pieces with no contiguous piece fitting the request.
- **Allocator overhead:** metadata, alignment, free lists, and management structures add size.
- **Page-level fragmentation:** how OS pages are allocated/reclaimed and regions laid out affects utilization efficiency.

An allocator can report high total free bytes yet still fail a large contiguous request. Conversely, a large reserved heap is not necessarily wasteful if those regions are reused effectively.

When analyzing, distinguish:

- Bytes actually used by the application.
- Bytes assigned by the allocator to blocks.
- Bytes retained by the allocator.
- Bytes committed by the OS.
- Bytes resident in RAM.

## 18. Reading Memory in Containers and Resource-Limited Environments

In containers or resource-managed environments, a process sees its own virtual memory and RSS, yet actual limits also depend on **cgroup/container memory accounting** or equivalent mechanisms.

A container may have a memory limit lower than the host's physical RAM. In that case:

- Individual process RSS does not fully reflect cgroup memory charge.
- Page cache/file-backed memory can count toward the container limit per platform policy.
- Shared pages may be billed per cgroup accounting rules.
- A container can be OOM-killed even when the host still has free RAM.
- One process may not be the sole memory consumer inside the cgroup.

Check both process metrics and container-level metrics: current usage, limit, peak, memory events, reclaim, OOM counters, and swap policy. Counter names vary across versions and platforms.

**Do not sum RSS of all processes and compare directly against the container limit** without understanding how shared pages and page cache are accounted. Cgroup-level accounting metrics are usually the right lens for "how much memory budget does the container have left?"

## 19. Collecting Metrics Across Several Platforms

The commands below are observation examples on systems where an operator has access permissions. Tool names and capabilities may vary by OS version.

### 19.1. Linux

~~~bash
# Process overview: VSZ, RSS, thread count
ps -o pid,ppid,comm,vsz,rss,nlwp -p 1234

# Virtual address regions and mapping permissions
cat /proc/1234/maps

# Detailed per-mapping stats, including RSS/PSS and private/shared
cat /proc/1234/smaps

# Aggregated summary of certain process metrics
cat /proc/1234/smaps_rollup

# System-wide memory overview
free -h
~~~

Usage notes:

- `ps` gives a high-level snapshot; verify units and columns per tool.
- `maps` helps classify mappings by address, permissions, and backing.
- `smaps` provides detailed per-mapping metrics, often useful for finding growing RSS/PSS/private regions.
- `smaps_rollup` aggregates regions if the kernel supports it.
- `free` provides a system-wide view, not a substitute for process metrics.

Reading `/proc` requires proper permissions and the PID in the right namespace/container. Metrics can shift while being read because the process is still running.

### 19.2. Windows

You can start with Task Manager or Resource Monitor to view:

- Working Set.
- Private Working Set or private memory if provided by the tool.
- Commit Size.
- Handle count and thread count.
- Memory changes over time.

Performance Monitor provides per-process and system counters. Mapping-analysis tools such as VMMap can break down private data, heap, stack, image, mapped files, and shareable pages. Verify counter definitions for the tool version in use.

### 19.3. macOS and Other Platforms

Activity Monitor and system tools can provide memory footprint, resident/physical footprint, compressed memory, swap, and mapped regions depending on version. Terms do not necessarily map 1:1 to Linux RSS/PSS/USS.

**Do not compare two platforms merely by matching column names.** First determine which pages a counter includes, how shared memory is handled, and what units/sampling intervals are used.

## 20. A Systematic Procedure for Reading Memory Maps

When receiving a memory map report or monitoring tool capture, follow a sequence:

1. **Identify the target:** PID/process, container, host, timestamp, and program version.
2. **Identify metric types:** virtual, resident, private, shared, commit, swap, or runtime heap.
3. **Read the overview:** VSZ/VSS, RSS/Working Set, PSS/USS, or equivalent counters.
4. **Break down mappings:** code, data, heap, stack, shared libraries, file mappings, anonymous mappings.
5. **Check backing and permissions:** file-backed vs. anonymous, private vs. shared, read/write/execute.
6. **Correlate runtime metrics:** live heap, allocator reserved/committed, GC, caches, object retention, and thread count.
7. **Inspect trends:** compare multiple snapshots under equivalent workloads.
8. **Check system pressure:** available memory, swap I/O, page faults, container limits, and OOM events.
9. **Form an evidence-backed hypothesis:** pinpoint which region/metric is growing and what cause needs verification.
10. **Re-measure after changes:** adjust caches, workers, allocator, or workload and measure the same way.

### 20.1. Template for Recording an Analysis

~~~text
Process / PID:
Host / container:
OS / architecture:
Application / runtime version:
Timestamp and workload:

Virtual address metrics:
  VSZ / VSS:
  Mapping count:
  Largest mappings:

Resident metrics:
  RSS / Working Set:
  PSS:
  USS / Private Working Set:

Commit and paging:
  Private Bytes / Commit:
  Swap:
  Minor / Major page faults:

Runtime metrics:
  Live heap:
  Allocated bytes:
  Reserved / committed heap:
  Cache size:
  Thread count:

Observed trend:
  Regions increasing:
  Regions stable/decreasing:
  Events correlated:

Hypothesis:
Evidence:
What remains unverified:
~~~

This template helps avoid mixing OS metrics with allocator/runtime metrics and keeps conclusions comparable across measurements.

## 21. Misconceptions to Avoid

**"VSZ equals RAM in use."** No. VSZ/VSS describes virtual address space per tool; many regions are non-resident.

**"RSS is the RAM exclusively used by the process."** No. RSS can count shared pages in full for each process.

**"Sum of RSS across all processes equals physical RAM used."** No. Shared pages can be counted multiple times; there are also the kernel, page cache, and other system components.

**"PSS and USS exist on every OS."** No. These metrics have definitions and support levels varying by platform/tool.

**"When heap used drops, RSS must drop."** No. The allocator may keep arenas, the OS may keep pages resident, or the runtime may not yet return regions to the OS.

**"A page fault is a memory access error."** No. Page faults are normal virtual memory mechanisms; distinguish types and causes.

**"High swap used means active heavy swapping."** No. Check swap I/O and trends over time.

**"Thread stack reservation is RAM already used."** No. Address space reserved for stacks and resident stack pages are two different quantities.

**"An anonymous region in a memory map means heap."** No. Anonymous mappings can be heap arenas, stacks, shared memory, buffers, or other regions.

**"If a container has a 1 GiB limit, process RSS sums exactly to 1 GiB."** No. Cgroup accounting, page cache, and shared pages follow their own rules.

**"One snapshot with higher RSS proves a leak."** No. Analyze live objects, caches, allocator retention, mappings, threads, and trends under equivalent workloads.

## 22. Key Takeaways

A process memory map describes **virtual address space and mappings**: code, static data, heap, stacks, libraries, file mappings, shared memory, and guard regions. These regions can be allocated, reserved, committed, and loaded into RAM at different times.

Key metrics answer different questions:

- **VSZ/VSS:** how much virtual address space does the process have per tool definition?
- **RSS/Working Set:** how many pages are currently resident in RAM?
- **PSS:** what is the proportionally apportioned resident share?
- **USS/Private Working Set:** what is the process's private resident portion?
- **Commit/Private Bytes:** how much memory has been committed or privately allocated per OS model?
- **Swap/Page Faults:** are pages moved out of RAM or requiring OS handling on access?
- **Runtime heap metrics:** how many objects does the application still retain, and how much region has the allocator allocated or kept?

Three diagnostic principles:

1. **Do not equate virtual addresses with physical RAM.** Large mappings are not necessarily large resident sets.
2. **Do not sum or compare metrics with different definitions.** Shared pages, commit, and page cache make numbers differ across processes, containers, and hosts.
3. **Read the memory map, runtime metrics, and time-series trends together.** Only by correlating mappings, allocator state, live objects, threads, workload, and system pressure can you distinguish warm-up, cache growth, allocator retention, paging, and memory leaks.

This way of reading applies to processes and software runtimes in general. It is independent of programming language, because every operating system and runtime must manage memory regions, pages, and execution resources for programs to run.
