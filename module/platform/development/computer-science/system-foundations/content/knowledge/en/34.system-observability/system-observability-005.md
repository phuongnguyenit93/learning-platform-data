# Distinguishing Virtual Memory, RSS, Page Cache, and Truly Available Memory

When a Linux machine reports very little RAM as free, it does not necessarily mean the system is running out of memory. The kernel commonly uses idle RAM to cache previously read file data, metadata, and reclaimable pages. When applications need RAM, a portion of clean cache can be freed to allocate pages to processes. Conversely, a process with a huge virtual address space is not necessarily consuming much physical RAM, because many regions are only mapped or reserved without corresponding physical pages.

To read memory metrics accurately, distinguish at least four concepts:

- **Virtual memory / address space:** the address space a process sees and uses to reference code, data, stack, heap, libraries, and mapped regions.
- **RSS (Resident Set Size):** the amount of a process's pages currently resident in physical RAM.
- **Page cache:** RAM used by the kernel to cache file contents and support I/O; part of it can be reclaimed when needed.
- **MemAvailable (estimated available memory):** Linux's estimate of how much RAM can be allocated to new applications without significant swapping, taking cache and certain reclaimable areas into account.

These metrics represent different perspectives. You cannot treat VIRT as used RAM, you cannot sum RSS across all processes to derive exact machine RAM usage, and you should not view the page cache as wasted memory. This lesson uses Linux as the primary example because Linux exposes rich metrics via /proc and familiar tools; naming and calculation rules on other operating systems may differ.

## Learning Objectives

After this lesson, you will be able to:

1. Explain virtual address spaces and how the MMU/page tables map virtual addresses to physical RAM.
2. Distinguish VIRT/VSZ from RSS and understand why a large address space does not imply high RAM usage.
3. Explain which types of resident pages make up RSS and why shared pages can be double-counted across processes.
4. Distinguish RSS, PSS, and process-private memory conceptually.
5. Describe the page cache, clean/dirty pages, and memory reclaimability.
6. Distinguish the page cache from CPU caches and other cache types.
7. Read MemFree, Cached, Buffers, SReclaimable, Swap, and MemAvailable in /proc/meminfo.
8. Explain why low free RAM can still be a completely normal state.
9. Recognize memory pressure, page faults, swap activity, and OOM risks.
10. Use free, ps, /proc/PID/status, smaps_rollup, and vmstat to investigate memory.
11. Distinguish host memory metrics from memory limits inside containers/cgroups.
12. Build a diagnostic workflow when a machine or process appears to consume too much RAM.

## 1. Why Are There So Many Memory Metrics?

### 1.1. One Machine, Multiple Perspectives

An operating system must answer different questions:

- Which addresses can a process reference?
- How many of a process's pages are actually sitting in RAM?
- How much RAM holds reusable file data?
- How much RAM can be allocated immediately or after reclaiming cache?
- Is the system forced to push pages out to swap or read pages back from disk?
- Is a container approaching its memory limit even while the host has spare RAM?

Each question calls for its own metric. For example, VIRT relates to virtual address space size; RSS describes resident pages of one process; MemAvailable describes a system-wide estimate. These metrics cannot substitute for one another.

### 1.2. Quick Comparison Table

| Metric / Concept | Scope | Meaning | Does Not Mean |
| --- | --- | --- | --- |
| Virtual address space / VIRT / VSZ | One process | Size of mapped or reserved virtual address regions as reported by tools | Physical RAM currently in use |
| RSS | One process | Pages currently resident in RAM and accounted to the process | Exclusive RAM owned solely by the process |
| PSS | One process | RSS with shared pages proportionally divided | A system-wide metric that can sum all resource types |
| Page cache | System-wide | RAM pages caching file contents to accelerate I/O | RAM that cannot be given to applications |
| MemFree | System-wide | RAM pages currently unused | Total RAM available for new allocations |
| MemAvailable | System-wide | Estimate of RAM allocatable without significant swapping | Guarantee that every allocation request will succeed |
| Swap used | System-wide or per-process depending on tool | Swap space holding pages evicted from RAM | Total RAM in use |

### 1.3. Low Free RAM Is Not Automatically an Error

The kernel puts idle RAM to work as cache to reduce reads from storage devices. If data is read again, caching speeds up access. If an application needs RAM, the kernel can reclaim suitable cache pages.

Therefore, on a healthy machine, MemFree can be low while MemAvailable remains plentiful. Inspect MemAvailable, swap-in/swap-out, page faults, OOM events, application latency, and cgroup limits together before concluding the system is out of RAM.

## 2. Virtual Memory and Process Address Space

### 2.1. What Is a Virtual Address?

Programs typically operate with **virtual addresses**. Each process has its own address space under the operating system's protection model. When the CPU executes a memory read or write, the MMU (Memory Management Unit) and page tables help translate virtual addresses to physical addresses or determine that a page lacks a valid mapping.

~~~text
Process A                            Physical RAM
Virtual address                      Page frame
┌───────────────┐                    ┌───────────────┐
│ 0x1000        │ ── page table ───> │ Frame 42      │
│ 0x2000        │ ── page table ───> │ Frame 17      │
│ 0x3000        │ ── not resident    │ no frame yet  │
└───────────────┘                    └───────────────┘

Process B has its own page table.
The same virtual address in A and B does not necessarily point to the same data.
~~~

Virtual addresses enable:

- Memory isolation between processes.
- Allocating logically contiguous regions even when physical RAM is fragmented.
- Mapping files and libraries into the address space.
- Demand paging and swapping.
- Enforcing read/write/execute permissions per region.

### 2.2. Common Regions in an Address Space

A native process typically has mappings such as:

~~~text
High virtual addresses
┌────────────────────────────────────┐
│ Stack                              │
├────────────────────────────────────┤
│ Shared libraries / mmap regions    │
├────────────────────────────────────┤
│ Heap                               │
├────────────────────────────────────┤
│ BSS                                │
├────────────────────────────────────┤
│ Data                               │
├────────────────────────────────────┤
│ Text / executable code             │
└────────────────────────────────────┘
Low virtual addresses
~~~

This diagram is conceptual. Actual order and placement depend on architecture, ABI, ASLR, linker, runtime, and application-created mappings. Stacks for multiple threads may have separate mappings; shared libraries and file mappings can reside at various locations.

### 2.3. Mapping Does Not Equal Consuming RAM

A process can reserve a large address region without touching those pages. For instance, an application uses `mmap` to create a 4 GiB virtual address region; this does not mean 4 GiB of physical RAM is allocated immediately.

Some pages are allocated only when the process touches them. This is demand paging. For file-backed mappings, pages can be read from the file upon access. For anonymous regions, the kernel can allocate zero-filled pages as needed. Allocation details depend on the operating system and overcommit policy.

### 2.4. VIRT and VSZ on Linux

Tools such as `ps` and `top` commonly display VIRT or VSZ. On Linux, these correspond closely to the total size of the virtual address space that the process has mapped or accounted toward virtual memory size.

VIRT/VSZ can include:

- Executable code and data.
- Heap and stack.
- Shared libraries.
- File mappings via `mmap`.
- Reserved address regions that are not yet resident.
- Mappings shared with other processes.

Consequently, VIRT/VSZ does not indicate how much physical RAM a process is using. A process having tens of GiB of VIRT while its RSS is only a few hundred MiB is completely normal—for example, when it reserves large address regions or maps a large file while touching only part of it.

### 2.5. Virtual Memory Is Not Just Swap

In casual conversation, people sometimes use “virtual memory” to mean RAM plus swap or a page file. In operating system architecture, virtual memory is broader: it is the mechanism for addressing, mapping, protection, and page management. Swap is merely one supporting mechanism for storing the contents of certain non-resident pages outside RAM.

A process can have a huge address space even when swap is 0. Conversely, a system can use swap while the processes' VIRT totals are not especially large.

## 3. RSS: Process Pages Currently in RAM

### 3.1. What Is RSS?

**Resident Set Size (RSS)** is the amount of physical memory currently resident in RAM accounted to a process. RSS reflects pages that are actually resident, rather than the entire address space a process could reference.

RSS typically includes resident pages such as:

- Anonymous pages: heap, stack, and data not directly backed by a file.
- File-backed pages: executable code, shared libraries, and `mmap`-ed files.
- Shared memory pages: resident shared memory regions.

On Linux, `/proc/PID/status` includes fields like `VmRSS`, `RssAnon`, `RssFile`, and `RssShmem`. Summary figures in `status` may not be exact at every instant due to kernel performance optimizations in counter updates; for finer analysis, use `smaps` or `smaps_rollup`.

### 3.2. RSS Is Not Exclusive Memory

Suppose two processes both load the same shared library. The library's code pages can be mapped and used concurrently in RAM by both processes.

~~~text
Process A RSS ─────┐
                   ├── both reference the same physical page
Process B RSS ─────┘

If you add RSS(A) + RSS(B), the shared physical page may be counted twice.
~~~

Because of this, the sum of RSS across all processes can exceed the actual physical RAM in use. Do not sum the `RSS` column of `ps` to conclude how much unique RAM the machine is consuming.

### 3.3. RssAnon, RssFile, and RssShmem

On Linux, `/proc/PID/status` can expose three components:

- **RssAnon:** resident anonymous pages, usually including heap and stack.
- **RssFile:** resident file-backed pages, such as executables, libraries, and file mappings.
- **RssShmem:** resident shared memory pages, depending on mapping type and kernel classification.

These three fields help explain where RSS comes from. They do not always add up identically to `VmRSS` due to update timing and kernel accounting rules.

### 3.4. PSS: Proportional Set Size for Shared Pages

**Proportional Set Size (PSS)** splits shared pages proportionally across each process sharing them. For example, if a physical page is mapped by three processes, each process receives about one-third of that page's size in its PSS.

~~~text
A shared region of 3 pages, 12 KiB total
Process A maps the region: PSS counts ~4 KiB
Process B maps the region: PSS counts ~4 KiB
Process C maps the region: PSS counts ~4 KiB

Total PSS allocated for the pages = 12 KiB
~~~

PSS is more useful than RSS when estimating resident memory attributed to each process without double-counting shared pages. PSS is still an accounting metric; it does not capture all kernel overhead, system-wide cache, or cgroup limits.

### 3.5. USS and Private Memory

Some tools like `smem` also report **USS (Unique Set Size)**, which approximates the total resident pages used solely by that process. USS is useful for estimating how much memory would be freed if the process exited, though classification depends on the tool and mapping types.

As a quick summary:

- RSS: all resident pages accounted to the process, including shared pages.
- PSS: shared portion divided proportionally across sharing processes.
- USS: private, unshared resident portion as defined by the tool.

No single metric answers every memory question.

## 4. What Is the Page Cache?

### 4.1. The Kernel Uses RAM to Cache File Data

When an application reads a file, the kernel can keep recently read data pages in RAM. Subsequent reads can be served from the page cache instead of reading from SSD/HDD again.

The **page cache** is a kernel-level cache for file contents. It helps:

- Reduce repeated physical I/O.
- Speed up file reads.
- Back file-backed `mmap` regions.
- Batch and defer writes via writeback mechanisms.
- Utilize idle RAM to improve I/O performance.

For example, when reading a 2 GiB log file, the kernel may pull part or most of the file's pages into RAM. This data can stay cached after the application closes the file so future reads are faster.

### 4.2. Page Cache Is Not the Same as RSS

Page cache and RSS represent two different views:

- Page cache accounts for file data pages retained in memory by the kernel.
- RSS accounts for resident pages mapped and attributed to a specific process.

If a file is read via `read()`, data can sit in the page cache without appearing as file mappings in the process's RSS. If a file is `mmap`-ed, resident file pages are mapped into the process and can appear in `RSS`/`RssFile`.

A single physical page can simultaneously be part of the page cache and be mapped into one or more processes. Therefore, do not add page cache and total RSS as if they were always disjoint sets of pages.

### 4.3. Clean Pages and Dirty Pages

The page cache can contain:

- **Clean pages:** contents in RAM match data on backing storage. The kernel can usually discard these pages and re-read from the file when needed.
- **Dirty pages:** contents in RAM have been modified and not yet fully written back to backing storage. The kernel must perform writeback before safely reclaiming them in many cases.

~~~text
File on storage
       │
       │ read
       ▼
Page cache (clean)
       │
       │ application modifies data via mapping/write
       ▼
Page cache (dirty)
       │
       │ writeback
       ▼
Storage updated
~~~

Dirty pages cannot be discarded as easily as clean pages if data integrity must be preserved. The kernel writes them out to storage before reclaiming.

### 4.4. Cache Is Reclaimable, Not Always Free of Cost

Clean page cache can usually be reclaimed relatively quickly. However, reclaiming cache can trigger subsequent read I/O later, reducing performance. Dirty pages require writeback; metadata, slab, and other kernel areas also have their own reclaim rules.

Thus, “reclaimable” does not mean “completely free and always instantly reclaimable.” MemAvailable is an estimate accounting for these factors, not a naive sum of all caches.

### 4.5. Page Cache vs. CPU Cache

| Cache Type | Location | What It Stores | Goal |
| --- | --- | --- | --- |
| Page cache | Kernel-managed RAM | File data pages | Reduce storage I/O |
| L1/L2/L3 CPU cache | Inside/near CPU | Cache lines from RAM | Reduce memory access latency |
| Application cache | Process or service RAM | Application results/data | Avoid repeated computation or queries |
| DNS cache | Resolver/client/server | Name resolution results | Reduce DNS queries |

When tools report `buff/cache`, they normally refer to kernel memory used for caches and buffers, not the size of CPU L1/L2/L3 caches.

## 5. MemFree, Cached, and MemAvailable on Linux

### 5.1. MemFree

`MemFree` in `/proc/meminfo` is the amount of RAM currently unused. It is a helpful metric, yet does not reflect total allocation capacity because the kernel can reclaim caches and other reclaimable areas.

Low `MemFree` does not allow concluding the machine is running out of RAM. Check `MemAvailable` and signs of memory pressure.

### 5.2. Cached and Buffers

In `/proc/meminfo`:

- **Cached:** memory used as page cache as reported by the kernel; some memory types are tracked separately.
- **Buffers:** memory used for block device buffers and related metadata.
- **SReclaimable:** part of the kernel slab that can be reclaimed under suitable conditions.
- **Shmem:** shared memory/tmpfs usage as accounted by the kernel.

These fields follow specific accounting rules and should not be mechanically added or subtracted. The `free` tool typically aggregates them into the `buff/cache` column.

### 5.3. MemAvailable

**MemAvailable** is the Linux kernel's estimate of how much memory can be allocated to new processes without significant swapping. This estimate accounts for free pages, part of the page cache, reclaimable slab, and kernel watermarks/reserves.

`MemAvailable` is more useful than `MemFree` when judging how much usable RAM remains on a machine. However:

- It is an estimate, not a guarantee every allocation will succeed.
- A large, contiguous, or specialized allocation can fail even with substantial `MemAvailable`.
- Fragmentation, NUMA locality, cgroup limits, kernel reserves, and allocation types affect allocation success.
- `MemAvailable` is a host-wide metric; a container can hit its cgroup limit while the host has plenty left.

### 5.4. Example `free` Output

~~~text
               total        used        free      shared  buff/cache   available
Mem:            16Gi        5.0Gi       1.0Gi       0.5Gi       10Gi        10Gi
Swap:            4Gi        0.0Ki       4.0Gi
~~~

These are illustrative numbers, not measurements from a specific machine.

How to read it:

- `MemFree` is around 1 GiB, which does not mean only 1 GiB of RAM remains for applications.
- `buff/cache` is around 10 GiB, part of which is reclaimable.
- `available` around 10 GiB shows the kernel estimates plenty of allocatable RAM remains.
- Swap is unused in this example; that alone does not prove the system never experienced memory pressure.

The `used` column of `free` is computed by the tool according to its `procps` version definition; do not equate it with `MemAvailable`. The `available` column is a dedicated estimate read from kernel data. When investigating, prioritize reading `available` alongside `/proc/meminfo` fields rather than relying on a single `used` number.

### 5.5. Inspecting `/proc/meminfo`

~~~sh
cat /proc/meminfo
~~~

Notable fields:

~~~text
MemTotal
MemFree
MemAvailable
Buffers
Cached
SwapCached
Active
Inactive
Dirty
Writeback
AnonPages
Mapped
Shmem
Slab
SReclaimable
SUnreclaim
SwapTotal
SwapFree
~~~

General meanings:

- `AnonPages`: anonymous pages mapped into user space.
- `Mapped`: file-backed pages mapped into user space.
- `Active`/`Inactive`: page lists grouped by activity status in the kernel's management/reclaim mechanism.
- `Dirty`/`Writeback`: pages needing or undergoing writeout to backing storage.
- `Slab`: kernel memory for data structures, split into reclaimable and unreclaimable parts.
- `SwapCached`: pages that currently have an associated copy in the swap cache.

Fields vary across kernel versions. Consult the relevant kernel documentation when exact field definitions are needed.

## 6. Swap and Page Faults

### 6.1. What Is Swap?

Swap is storage space the kernel can use to hold certain anonymous pages evicted from RAM when freeing memory. On Linux, swap can be a partition or a swap file.

Swap helps systems absorb memory pressure beyond physical RAM, though storage access is far slower than RAM. If the system continuously swaps in and swaps out, applications can slow down noticeably.

Not all file-backed pages need to be written to swap: clean file pages can simply be re-read from their original file when needed. Anonymous pages lack file backing and may need swap to preserve their contents.

### 6.2. Swap Used Is Not Automatically an Incident

A machine might have rarely used pages moved out to swap in the past while currently having plenty of `MemAvailable` and negligible swap activity. Therefore, looking at `Swap used` alone is insufficient to conclude the machine is thrashing.

Observe activity over time such as swap-in/swap-out rates, page faults, latency, and RAM usage.

### 6.3. Minor and Major Page Faults

When a process accesses a page without an appropriate resident mapping, the CPU raises a page fault for the kernel to handle. A page fault is not necessarily a program bug.

- **Minor fault:** handled by the kernel without reading from storage, such as completing a mapping, copy-on-write, or allocating a zero-filled page.
- **Major fault:** requires I/O to load page contents from storage or swap into RAM.

High counts of minor faults can be normal during application startup or memory allocation. Major faults are not always errors either, though frequent major faults on hot paths can inflate latency.

### 6.4. Copy-on-Write

After `fork` on Linux, parent and child can initially reference the same physical pages via copy-on-write (COW). When either process writes to a COW-shared page, the kernel creates a private copy on demand.

This explains why:

- VIRT of both processes can be large.
- Each process's RSS may count shared pages in a way that causes totals to overlap.
- PSS reflects sharing more reasonably.
- After writing to many pages, actual resident anonymous memory increases.

## 7. Memory Pressure and Memory Reclamation

### 7.1. How Does the Kernel Reclaim Pages?

When applications need more physical pages, the kernel can:

- Allocate free pages.
- Reclaim clean file-backed pages since they can be re-read from files.
- Write dirty pages to backing storage and reclaim them when appropriate.
- Reclaim certain reclaimable slab caches.
- Swap out some anonymous pages if policy and conditions allow.

Reclamation costs CPU and I/O. If a workload repeatedly accesses pages just reclaimed, the system must read them back, causing churn.

### 7.2. Memory Pressure

Memory pressure arises when memory demand competes with available RAM and reclamation capacity. Symptoms can include:

- `MemAvailable` staying low over a sustained period.
- Continuous increases in swap-in/swap-out.
- Rising major page faults on critical applications.
- Increased time spent in reclaim/writeback.
- Rising application latency or falling throughput.
- Kernel-recorded OOM kills or cgroup memory events.

Do not apply a fixed `MemFree` threshold across all machines. A database server with a large cache can run well with low `MemFree`; another machine with low `MemAvailable` and swap churn may be in serious trouble.

### 7.3. OOM Killer

When the kernel cannot satisfy memory demand after reclamation attempts and related conditions, it may invoke Out-Of-Memory (OOM) handling. Linux can choose a process to terminate in order to free memory.

In containers/cgroups, a cgroup can hit `memory.max` and trigger an OOM inside the cgroup even when the host still has RAM. Thus, distinguish host OOMs from cgroup OOMs.

### 7.4. Cache Pressure and Writeback

If a workload writes heavily, `Dirty` and `Writeback` can rise. The kernel must flush data to storage. If the storage device writes slower than dirty pages are generated, applications can be throttled or stall waiting on writeback.

In this case, adding RAM does not always fix the root cause; inspect write rates, storage latency, filesystems, and how the application batches writes.

## 8. Observing Process Memory on Linux

### 8.1. `ps` and `top`

~~~sh
ps -eo pid,comm,vsz,rss,%mem --sort=-rss | head
~~~

- `VSZ`: virtual memory size, usually displayed in KiB.
- `RSS`: resident set size, usually displayed in KiB.
- `%MEM`: ratio of RSS to total RAM used as the denominator by the tool.

This quickly finds processes with large RSS. Remember that RSS can double-count shared pages across processes, so it is not a measure of exclusive memory.

In `top`, you can inspect `VIRT`, `RES`, and `SHR` per process. `RES` corresponds closely to RSS; `SHR` is `top`'s reported estimate of shared memory, not an exact PSS calculation in all cases.

### 8.2. `/proc/PID/status`

~~~sh
cat /proc/1234/status
~~~

Replace `1234` with the actual PID. Notable fields:

~~~text
VmPeak
VmSize
VmHWM
VmRSS
RssAnon
RssFile
RssShmem
VmData
VmStk
VmExe
VmLib
VmSwap
~~~

- `VmSize`: address space size as reported by the kernel.
- `VmRSS`: current RSS.
- `VmHWM`: high-water mark of RSS.
- `VmPeak`: high-water mark of `VmSize`.
- `VmSwap`: swap usage attributed to the process.
- `RssAnon`/`RssFile`/`RssShmem`: RSS breakdown by page type.

Units are typically displayed as `kB` per procfs convention. Aggregated values like `VmRSS` may not be exact due to kernel update optimizations.

### 8.3. `/proc/PID/smaps_rollup`

~~~sh
cat /proc/1234/smaps_rollup
~~~

`smaps_rollup` aggregates metrics across a process's mappings. Fields can include:

- `Rss`.
- `Pss`.
- `Pss_Anon`, `Pss_File`, `Pss_Shmem` on supported kernels.
- `Shared_Clean`, `Shared_Dirty`.
- `Private_Clean`, `Private_Dirty`.
- `Anonymous`.
- `Swap` and `SwapPss` on supported kernels.

`smaps_rollup` is usually better than `status` when estimating PSS and inspecting shared pages. Reading `smaps` is heavier than lightweight summary fields; avoid polling it too frequently across thousands of processes on a busy system.

### 8.4. `/proc/PID/maps`

~~~sh
cat /proc/1234/maps
~~~

`maps` lists virtual address regions, permissions, and backing files if any. It helps identify whether a process maps:

- Executables.
- Shared libraries.
- Heap.
- Stack.
- File mappings.
- Anonymous mappings.

`maps` describes mappings, not the full resident page breakdown. To see RSS/PSS per mapping, use `smaps` or aggregated `smaps_rollup`.

## 9. Observing System-Wide Memory

### 9.1. `free -h`

~~~sh
free -h
~~~

This is a quick way to check `total`, `used`, `free`, `shared`, `buff/cache`, `available`, and `swap`. When evaluating remaining allocatable RAM, focus on `available` rather than `free` alone.

### 9.2. `vmstat`

~~~sh
vmstat 1
~~~

`vmstat` prints periodic metrics, useful for observing trends:

- `free`: free RAM.
- `buff/cache`: buffer/cache regions depending on version/display mode.
- `si`/`so`: swap-in / swap-out activity.
- `bi`/`bo`: block input / output.
- `r`: runnable processes.
- `b`: blocked processes.
- `wa`: CPU time waiting on I/O per the tool's calculation.

The first line of `vmstat` is often the average since boot on many platforms; subsequent lines reflect the sampling interval. Read the man page for your version to confirm units and calculations.

### 9.3. `sar` and `pidstat`

If `sysstat` is installed:

~~~sh
sar -r 1
pidstat -r -p 1234 1
~~~

`sar` tracks system-wide memory over time. `pidstat` reports per-process memory activity periodically. These tools help distinguish steady memory growth, spikes, and brief highs.

### 9.4. OOM Logs

On Linux systems using `systemd`, check kernel logs:

~~~sh
journalctl -k
dmesg -T
~~~

Look for messages about OOM killer, memory cgroups, allocation failures, or reclaim. Access permissions and log retention depend on system configuration.

## 10. Memory in Containers and Cgroups

### 10.1. Host Spare RAM Does Not Mean Container Has Quota

Linux containers rely on cgroups to limit and account for resources. A container can have `memory.max` set to 2 GiB even on a host with 64 GiB of RAM.

If the cgroup approaches 2 GiB, processes inside the container can undergo reclaim or trigger a cgroup OOM while host `MemAvailable` remains high.

### 10.2. Cgroup v2

On systems using cgroup v2, common files are:

~~~sh
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

- `memory.current`: memory currently charged to the cgroup.
- `memory.max`: hard limit; `max` indicates no limit set.
- `memory.high`: threshold triggering stronger reclaim/throttling under cgroup policy.
- `memory.stat`: breakdown by memory types such as `anon`, `file`, `kernel`, and other components depending on kernel version.
- `memory.events`: event counters such as `high`, `max`, `oom`, and `oom_kill` depending on version.

The actual cgroup path of a process may be deeper under `/sys/fs/cgroup`; locate the PID's cgroup via `/proc/PID/cgroup` rather than assuming every container uses the root cgroup.

### 10.3. Cgroup Memory Is Not Identical to RSS

`memory.current` can charge multiple types of memory to the cgroup, including anonymous memory and file cache attributed to the cgroup, plus certain kernel components depending on kernel version. Therefore, `memory.current` is not simply one process's RSS.

In `memory.stat`, `anon` and `file` fields show what is consuming the quota. File cache may be reclaimable under certain conditions yet still count toward cgroup memory usage. A cgroup can hit limits even when part of its usage is reclaimable cache.

### 10.4. Containers and OOM

When a cgroup hits `memory.max`, the kernel attempts to reclaim within the cgroup and then triggers a cgroup OOM if demand cannot be met. `memory.events` and kernel logs help identify this event.

Do not conclude the host is out of RAM just because a container reports `OOMKilled`. Equally, do not assume a container is safe just because host `MemAvailable` is high.

## 11. Practical Diagnostic Examples

### 11.1. Scenario A: Low MemFree but High MemAvailable

Suppose:

~~~text
MemTotal:       16 GiB
MemFree:         0.8 GiB
Cached:          7.0 GiB
SReclaimable:    1.2 GiB
MemAvailable:    8.5 GiB
SwapFree:        4.0 GiB
~~~

Illustrative figures. `MemFree` is low, yet `MemAvailable` is 8.5 GiB. The kernel is using RAM as cache and can reclaim part of it. If swap activity is low, latency is normal, and no OOM events occur, this is usually not severe RAM exhaustion.

### 11.2. Scenario B: Large VIRT but Small RSS

A process shows:

~~~text
VSZ:  20 GiB
RSS:  300 MiB
PSS:  220 MiB
~~~

The process has a huge address space, yet only a small fraction is resident. It may have reserved large address regions, `mmap`-ed a large file while touching little of it, or hold shared mappings. Do not conclude the process is occupying 20 GiB of RAM.

### 11.3. Scenario C: Sum of RSS Exceeds Physical RAM

Suppose ten processes all share a library with 100 MiB of resident pages. Each process's RSS may count those pages. When summing RSS, those 100 MiB can be counted repeatedly.

Use PSS or mapping analysis tools to estimate shared usage; inspect `MemAvailable` and `/proc/meminfo` for system-wide memory health.

### 11.4. Scenario D: Healthy Host but Container OOM

The host has 20 GiB `MemAvailable`, yet a container has `memory.max` of 1 GiB and `memory.current` near 1 GiB. The container can still be OOM-killed because its own quota is exhausted. Inspect `memory.stat`, `memory.events`, and cgroup limits to find the source of usage.

## 12. Investigation Workflow When “RAM Looks Almost Full”

A practical workflow:

1. **Identify scope:** host, container, VM, or a specific process.
2. **Check system-wide memory:** `free -h` and `/proc/meminfo`; focus on `MemAvailable`, `SwapFree`, `Dirty`, `Writeback`, and caches.
3. **Check trends:** `vmstat 1` or `sar -r`; look for swap-in/out, steadily falling free memory, and rising I/O.
4. **Find top consumers:** sort `ps` by RSS; do not sum RSS for unique RAM totals.
5. **Analyze the process:** read `/proc/PID/status` and `smaps_rollup`; compare RSS/PSS, anonymous/file-backed, and swap.
6. **Inspect mappings:** use `/proc/PID/maps` or `smaps` to spot file mappings, heap, shared libraries, and unusual regions.
7. **If in a container:** identify cgroup via `/proc/PID/cgroup`; inspect `memory.current`, `memory.max`, `memory.stat`, and `memory.events`.
8. **Check kernel logs:** search for OOM kills, allocation failures, or reclaim warnings.
9. **Correlate with the application:** inspect leaks, unbounded caches, growing queues, accumulating buffers, and workload shifts.
10. **Make measured changes:** adjust cache limits, concurrency, or memory limits and monitor before/after.

### 12.1. Choosing Metrics by Question

| Question | Metrics to Check First |
| --- | --- |
| Does the process have a huge address space? | `VIRT`/`VSZ`, `VmSize`, `maps` |
| How many resident pages does the process hold? | `RSS`, `VmRSS`, `smaps_rollup` |
| How is memory shared among processes? | `PSS`, `Shared`/`Private` fields |
| How much RAM can the host still allocate? | `MemAvailable` |
| How much RAM is used as file cache? | `Cached`, `Buffers`, `SReclaimable`, and related fields |
| Is the system experiencing swap churn? | `vmstat` `si`/`so`, `sar`, swap counters |
| Is a container nearing its limit? | `memory.current`, `memory.max`, `memory.events` |
| Were there OOM kills? | `journalctl -k`, `dmesg`, cgroup `memory.events` |

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| VIRT 10 GiB means the process uses 10 GiB of RAM | VIRT describes address space size, not resident RAM |
| RSS is exclusive RAM owned by the process | RSS can count shared pages across multiple processes |
| Summing RSS of all processes equals total machine RAM | Shared pages get double-counted; kernel memory and page cache must be considered separately |
| Page cache is wasted RAM | Cache speeds up I/O and parts of it are reclaimable |
| Low MemFree means the machine is nearly out of RAM | Check MemAvailable and signs of memory pressure |
| Swap used > 0 means the system is having an incident | Check active swap-in/out, latency, and memory pressure |
| Every page fault is a bug | Minor/major page faults are part of paging; inspect type and impact |
| Page cache and CPU cache are the same | Page cache is kernel-managed in RAM; CPU cache lives in/near the CPU |
| Container sees free RAM on host so it cannot OOM | Cgroups enforce separate memory limits |
| Available memory guarantees any allocation will succeed | MemAvailable is an estimate; allocation also depends on type and allocation constraints |

## 14. Self-Check Exercises

### Exercise 1: VIRT and RSS

A process shows VSZ 12 GiB but RSS 400 MiB. Can we conclude the process has occupied 12 GiB of RAM?

**Hint:** No. VSZ is virtual address space size; only part of the mappings may be resident in RAM.

### Exercise 2: RSS and Shared Libraries

Two processes both map an 80 MiB library. Why might their combined RSS count roughly 160 MiB for that library?

**Hint:** Each process's RSS can include all mapped resident pages, including shared ones. PSS divides the shared portion proportionally.

### Exercise 3: MemFree and MemAvailable

A machine has MemFree 500 MiB and MemAvailable 6 GiB. Should we conclude only 500 MiB of RAM remains usable?

**Hint:** No. MemAvailable estimates reclaimable cache/slab and accounts for kernel reserves.

### Exercise 4: Page Cache

An application reads a 3 GiB file, yet its RSS increases only slightly. Why can page cache still grow significantly?

**Hint:** `read()` brings file data into the page cache without mapping all pages into the process's address space. Page cache is a system-wide kernel metric.

### Exercise 5: Dirty Pages

Why cannot the kernel always discard a dirty page immediately like a clean page?

**Hint:** Dirty pages contain modifications not yet written to backing storage. The kernel needs writeback or data-preservation handling before reclaiming them.

### Exercise 6: Swap Used

A machine has 1 GiB of swap used, yet `vmstat` shows `si`/`so` near 0 during observation. Is the machine definitely thrashing?

**Hint:** No. Rarely used pages may have been moved to swap earlier. Check swap activity over time and latency.

### Exercise 7: Minor and Major Faults

A newly started process incurs many minor page faults. Does that necessarily mean it is constantly reading from disk?

**Hint:** No. Minor faults can be resolved without storage I/O, such as allocating zero-filled pages or completing copy-on-write.

### Exercise 8: PSS

A shared region of three pages totaling 12 KiB is shared by three processes. How much PSS is attributed to each process in the ideal example?

**Hint:** Roughly 4 KiB per process.

### Exercise 9: Container OOM

The host has 10 GiB MemAvailable, yet a container gets OOMKilled when `memory.current` hits `memory.max` of 1 GiB. Do these two facts contradict each other?

**Hint:** No. MemAvailable is a host-wide figure; `memory.max` is a separate cgroup limit.

### Exercise 10: Choosing Tools

You need to know whether a process uses mostly private RAM or mainly shared libraries. Should you inspect RSS or PSS?

**Hint:** PSS along with Shared/Private fields in `smaps_rollup` are better suited for assessing shared versus attributed memory.

## 15. Key Terms

| Term | Meaning |
| --- | --- |
| **Virtual memory** | Mechanism for virtual addressing, mapping, and page protection |
| **Address space** | Set of address ranges a process can reference |
| **MMU** | Hardware translating virtual addresses and enforcing access permissions |
| **Page table** | Structure mapping virtual pages to physical frames or page states |
| **VIRT / VSZ** | Virtual memory size reported by tools for a process |
| **RSS** | Size of resident pages accounted to a process |
| **PSS** | RSS with shared pages divided proportionally |
| **USS** | Private resident memory of a process as computed by tools |
| **Anonymous page** | Page without a direct backing file, such as heap/stack |
| **File-backed page** | Page mapped from a file or backing object |
| **Page cache** | Kernel-managed cache of file data pages |
| **Clean page** | Page whose content matches backing storage and is usually reclaimable |
| **Dirty page** | Modified page needing writeback to preserve data |
| **MemFree** | Amount of RAM currently unused |
| **MemAvailable** | Estimate of RAM allocatable without significant swapping |
| **Swap** | Storage used to hold certain pages not resident in RAM |
| **Page fault** | CPU/kernel-handled event when accessing a page without a suitable resident mapping |
| **Minor fault** | Page fault resolved without reading data from storage |
| **Major fault** | Page fault requiring I/O to load a page into RAM |
| **Memory pressure** | Condition where memory demand triggers reclaim, swap, or performance degradation |
| **OOM killer** | Mechanism terminating a process when the system/cgroup cannot satisfy memory demand |
| **Cgroup memory** | Memory accounting and limits for a group of processes |

When reading system memory, start from the question you need to answer. VIRT/VSZ shows virtual address space scope; RSS shows a process's pages resident in RAM; PSS helps allocate shared pages; page cache shows the kernel using RAM to accelerate I/O; MemAvailable estimates additional host allocation headroom. **Low free RAM can be normal if cache is reclaimable and MemAvailable is adequate; memory pressure is confirmed only by also inspecting reclaim, swap activity, page faults, latency, and resource limits.** For containers, always check cgroup metrics too, because container limits can trigger OOMs even when the host still has plenty of RAM.
