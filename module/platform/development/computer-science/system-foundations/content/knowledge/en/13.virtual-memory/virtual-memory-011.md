# Swap, Memory Pressure, Out-of-Memory Conditions, and OOM Behavior

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners study how computer systems represent data, execute programs, manage memory, and coordinate resources to sustain performance and reliability. This lesson belongs to the **Virtual Memory** chapter and focuses on what happens when processes demand more memory than available physical RAM: the operating system reclaims pages, moves some pages to swap space, experiences memory pressure, and handles out-of-memory (OOM) situations.

## 1. Why do computers need swap?

Each process typically works with a virtual address space. This space gives the illusion that the process has a private, contiguous address range potentially larger than the RAM currently assigned to it. The operating system and memory management unit (MMU) map virtual address pages to physical page frames, or determine that a page's contents are not currently in RAM and must be reloaded.

RAM has finite capacity, while multiple processes can simultaneously allocate regions, retain data, map files, and use buffers. As demand increases, the operating system must decide which pages should stay in RAM, which can be reclaimed, and which must be saved elsewhere for later use.

**Swap** is secondary storage space the operating system can use to hold the contents of certain memory pages, typically anonymous pages that cannot simply be re-read from a backing file. Swap can be a partition or a file on a storage device. On Linux, swap can also be provided by `zram`, where pages are compressed and stored in RAM rather than written directly to disk.

Swap gives the operating system room to manage pages that have not been used recently. It does not turn an SSD or HDD into RAM of equal speed: storage device accesses typically have orders of magnitude higher latency than RAM. If programs repeatedly need pages that were moved to swap, the system must read them back, raising latency and lowering throughput.

## 2. Which memory pages can be reclaimed?

Not all memory regions are handled alike. An important distinction is between file-backed pages and anonymous pages.

| Page type | Examples | How the OS can reclaim it |
|---|---|---|
| File-backed, clean | Executable pages, shared libraries, read-only mapped files | Can be dropped from RAM; when needed again, read contents from original file |
| File-backed, dirty | File buffer pages modified but not yet written to device | Must be written back before dropping or handled per storage mechanism |
| Anonymous | Heap, stack, private process data without a backing file | Can be kept in RAM or written to swap for later restoration |

Clean pages can be reloaded from their original source, so they do not need to occupy swap space. Anonymous pages generally lack an equivalent persistent copy in a file; if the operating system wants to free a physical frame while preserving contents, it needs somewhere to store them, such as swap.

Operating systems also use idle RAM as a page cache for recently read or soon-to-be-written file data. Therefore, seeing RAM nearly full does not automatically mean the machine is critically short on memory. Much of it may be cache that can be reclaimed when applications need RAM. Distinguish memory actively used by processes, reclaimable memory, non-immediately-reclaimable memory, and swap activity levels.

## 3. How does swap work?

An anonymous page can go through the following simple lifecycle:

```mermaid
flowchart TD
    A[Page is in RAM] --> B[Memory pressure increases]
    B --> C{Keep page in RAM?}
    C -->|Infrequently used, swappable| D[Write page contents to swap]
    C -->|Can be re-read from file| E[Reclaim page frame]
    C -->|Actively used| F[Keep in RAM]
    D --> G[RAM frame is freed]
    G --> H[Process accesses page again]
    H --> I[Page fault because page is not in RAM]
    I --> J[Read page from swap into frame]
    J --> K[Update mapping and resume execution]
```

Detailed progression typically includes:

1. A process accesses data in a page located in RAM. The operating system tracks access patterns to estimate which pages are likely to be used again.
2. When frames are needed, the memory manager looks for reclaimable pages. Clean file-backed pages can be dropped to be re-read later; anonymous pages can be written out to swap.
3. Once contents are safely stored and mappings updated, the physical frame can be reused for another purpose.
4. If the process accesses the swapped-out page again, the CPU raises a page fault. The OS page fault handler sees the page resides in swap, allocates a frame, reads the contents into RAM, and updates the page table.
5. The process resumes from the faulting instruction once the page is ready.

A page fault does not mean a program bug. A page fault can be valid and handled normally by the operating system. Minor page faults are usually resolved without reading data from a storage device—for example, when a mapping can be established from data already in RAM. Major page faults require I/O, such as reading a page from a file or swap, so they usually take longer.

Selecting pages to reclaim does not rely solely on an "oldest page" rule. Operating systems use variants of page replacement algorithms, recent access information, dirty state, I/O costs, and other objectives. Some pages may be reclaimed and reloaded repeatedly if access patterns shift constantly.

## 4. What is memory pressure?

**Memory pressure** arises when allocatable memory demand exceeds what the system can comfortably supply. When that happens, the operating system must work harder to reclaim caches, write back dirty pages, move anonymous pages to swap, or reject allocation requests.

Memory pressure can arise before RAM hits zero free bytes. For instance, the system may have some free RAM left, yet most remaining pages are heavily active and hard to reclaim; or a group of processes in a container may hit its own memory limit even while the host still has RAM. Thus, evaluating memory health requires examining available RAM, allocation rates, reclaim activity, swap I/O, and group limits.

Common symptoms include:

- Applications respond slowly, with wait times rising without matching CPU busyness.
- Swap read/write activity increases; storage devices may become busy with page-ins and page-outs.
- The operating system continuously reclaims caches or scans pages to find usable frames.
- I/O-requiring page faults increase, forcing processes to wait on data frequently.
- Some memory allocation requests fail or processes are terminated by the system.
- Throughput drops even while incoming work stays constant.

No single metric alone proves a machine is under memory pressure. For example, high used swap may simply reflect idle pages moved out earlier; if current swap-in and swap-out rates are low, the system may still run stably. Conversely, a machine using almost no swap can still suffer severe pressure if allocation limits are hit or available RAM drops abruptly.

## 5. Working sets and thrashing

A process's **working set** is the set of pages the process actively needs during an observation window. If the aggregate working set of active processes exceeds allocatable RAM, the operating system must continually page out some pages and reload others.

When this becomes severe, the system falls into **thrashing**: most time and I/O go toward moving pages rather than performing useful work. Processes slow down and complete less work while memory and storage device activity spike.

For example, a machine might run multiple data-analysis processes simultaneously, each scanning a large dataset. If the combined frequently accessed pages exceed RAM, process A's pages may be evicted when process B runs; when A resumes, the system must reload A's pages and potentially evict B's. That loop slows the machine even while processes remain active.

Thrashing differs from merely having swap in use. A system using swap where swapped-out pages are rarely needed again can remain stable. Key signs of thrashing are continuous paging activity accompanied by rising latency and falling work completion.

Ways to reduce thrashing include reducing concurrent tasks, bounding memory usage, adding RAM, processing data in batches, improving access locality, and avoiding running many large-working-set processes simultaneously. Simply adding swap space usually does not fix the root cause: it may delay running out of backing space without making RAM accesses faster.

## 6. Out-of-memory conditions and OOM

**Out of memory (OOM)** describes the state where the operating system cannot satisfy a memory request within current limits and policies. OOM does not necessarily mean total RAM and swap are both zero. A request can fail because a process exceeded its own limit, address space is exhausted, overcommit policy denied the commitment, or the system cannot find suitable resources.

Several situations must be distinguished:

| Situation | What happens | Observable outcome |
|---|---|---|
| Out of allocatable RAM | Not enough allocatable frames left after reclaim | Heavy reclaim, swapping, or OOM |
| Out of swap or swap unavailable | Nowhere suitable to store additional reclaimed anonymous pages | Pressure rises and OOM risk increases |
| Hit container/cgroup limit | Process group exceeds configured memory limit | A process in the group can be OOM-killed even while host has RAM |
| Process or address space limit | Request exceeds limits like `RLIMIT_AS` or available address space | Allocator may fail with errors like `ENOMEM` |
| Overcommit policy refusal | OS declines to commit more memory under policy | Allocation request can be denied before physical RAM runs out |

Applications must handle allocation failures. For example, in C, `malloc` returns a null pointer when it cannot allocate memory:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 1024;
    int *values = malloc(count * sizeof *values);

    if (values == NULL) {
        perror("malloc");
        return EXIT_FAILURE;
    }

    values[0] = 42;
    printf("%d\n", values[0]);
    free(values);
    return EXIT_SUCCESS;
}
```

Checking `malloc`'s return value is necessary, yet does not always prove all physical memory is already backed. On systems supporting overcommit, reserving address space may succeed upfront; physical pages are only needed when the program actually touches them. Therefore, a successful allocation does not guarantee all future accesses will succeed if the system enters memory pressure.

## 7. Overcommit and when errors surface

In virtual memory systems, reserving an address range for a process and ensuring physical resources exist to hold every page of that range are two separate steps. The operating system can allow processes to create mappings or request allocations upfront, then allocate physical pages only as individual pages are touched. This improves RAM utilization because not every requested region is accessed.

**Memory overcommit** is a policy allowing total memory committed by processes to exceed the RAM and swap that could back it under certain conditions. It leverages the fact that processes often do not use all requested memory simultaneously. However, if many processes touch their committed memory at the same time, the system may be unable to satisfy it and must deny allocations or trigger OOM handling.

On Linux, `vm.overcommit_memory` controls system-wide overcommit policy. Value `0` uses heuristic estimation; `1` permits liberal overcommit; `2` enforces stricter commit limits based on resources calculated per policy. Exact calculations also depend on `vm.overcommit_ratio` or `vm.overcommit_kbytes` and swap configuration. This is a system-wide setting with broad impact and should not be altered casually just to work around one memory-hungry application.

Because physical allocation can be deferred, errors can surface at a different time than the `malloc` call: the process's allocation request may be accepted, yet fail later when touching a page and the system cannot supply resources. Depending on the operating system, policy, and mapping type, requests may fail synchronously, the process may receive a signal, or the kernel may invoke its OOM mechanism.

## 8. The OOM killer on Linux

When Linux cannot reclaim enough memory to continue meeting demand, the kernel can invoke the **OOM killer** to select and terminate one or more processes, freeing resources. Its goal is to protect system operability when normal allocation can no longer proceed.

The OOM killer weighs multiple factors when choosing a process, including memory usage and OOM priority scores. You should not oversimplify this as the kernel always killing the largest process. `oom_score` reflects a relative evaluation score; `oom_score_adj` lets you adjust selection preference. Lower adjustments make a process less likely to be chosen, while higher values increase likelihood. Protecting a critical process via score adjustments requires care because if it is spared, another process will be killed instead.

OOM can occur system-wide or within a specific resource limit. With cgroups, the kernel can handle OOM within the constrained group's scope. For example, a container with a low `memory.max` can hit its limit and experience an OOM kill while the host machine still has free RAM. This explains why checking only host-wide RAM is insufficient for diagnosing container OOMs.

On some Linux systems, `systemd-oomd` is a user-space service that monitors memory pressure and can proactively terminate a cgroup before the kernel reaches a severe OOM state. This mechanism differs from the kernel OOM killer, though both aim to help the system recover when memory resources fall short.

An OOM kill terminates a process abruptly. Applications can lose unsaved data, running tasks are interrupted, or services must be restarted by a process supervisor. Therefore, addressing OOM is not merely about adding swap; applications must be designed to bound usage, handle allocation errors, persist recoverable state, and set proper resource limits.

## 9. Monitoring memory pressure on Linux

When investigating a slow Linux machine or signs of OOM, observe multiple metrics over the same time window. The following commands are a starting point:

```bash
# Summary of RAM and swap
free -h

# List active swap devices
swapon --show

# Observe memory and swap activity at one-second intervals
vmstat 1

# Read detailed memory metrics
cat /proc/meminfo

# Read Pressure Stall Information (PSI) if supported by the kernel
cat /proc/pressure/memory

# Search for OOM messages in kernel logs (access may be restricted)
dmesg -T | grep -i -E 'oom|killed process'
```

Notable fields and columns:

| Metric | Meaning | Interpretation |
|---|---|---|
| `MemAvailable` in `/proc/meminfo` | Estimate of RAM allocatable to applications without significant swapping | Usually more informative than raw free RAM |
| `SwapTotal`, `SwapFree` | Total and remaining free swap | Shows remaining swap capacity, not current swap rate |
| `si`, `so` in `vmstat` | Swap-in and swap-out volume per interval | Sustained rises alongside high latency merit investigation |
| `r` and `b` in `vmstat` | Runnable processes and processes waiting on I/O | Rising I/O waits can accompany swap or other storage activity |
| `pgmajfault` in `/proc/vmstat` | Cumulative major page faults | Compare rate of increase over time, not just total count |
| `some` and `full` in memory PSI | Time tasks are stalled waiting on memory contention | Rising values show pressure is actively impacting tasks |

PSI (Pressure Stall Information) helps observe how much time tasks are stalled due to resource shortages. For memory PSI, `some` reflects time at least one task is delayed due to memory pressure; `full` reflects time all non-idle tasks are stalled simultaneously. Not all kernels expose all PSI files, so verify system support.

To inspect cgroup v2 memory limits, read the corresponding files in the process's or container's cgroup directory:

```bash
cat memory.current
cat memory.max
cat memory.events
```

`memory.current` shows the cgroup's current usage; `memory.max` is the hard limit, where `max` indicates no limit is set at that level; `memory.events` records events such as hitting `high`, `max`, OOM, and OOM kill. Exact paths depend on how the system mounts and organizes cgroups, so locate the right cgroup before reading these files. Cgroup v1 uses different interfaces and metric names.

Do not conclude OOM solely from `free -h` or percentage of RAM used. Combine usage with swap rates, page faults, PSI, cgroup limits, and kernel logs. Time-series data is usually far more helpful than a single point-in-time snapshot.

## 10. Workflow for investigating an OOM incident

When a service becomes slow, fails allocations, or restarts unexpectedly, walk through these steps:

1. **Determine scope:** does the issue affect the whole host, a single process, or a container/cgroup? Record start time and affected processes.
2. **Check usage:** inspect available RAM, free swap, process memory, and cgroup limits. Determine whether usage grew gradually or spiked suddenly.
3. **Check pressure:** inspect `si`/`so`, major page faults, PSI, and I/O wait times. Sustained high swap activity with rising latency suggests working sets exceed available RAM.
4. **Read logs:** look for kernel OOM messages, the selected process name, cgroup limits, and OOM events. Determine whether this is system-wide OOM or group-scoped OOM.
5. **Find allocation causes:** check for memory leaks, unbounded caches, growing inputs, concurrency levels, batch sizes, and limit configurations.
6. **Choose mitigations:** reduce concurrency, cap usage, fix leaks, process data in batches, add RAM, or adjust swap appropriately. Changing overcommit or OOM priorities requires understanding broader impacts before applying.
7. **Verify after adjustment:** monitor the same set of metrics under similar load and compare latency, throughput, swap I/O, PSI, and OOM event counts.

Example: an image-processing service running in a container is terminated, yet the host still reports plenty of RAM. If the cgroup's `memory.events` shows `oom_kill` incrementing and `memory.current` approaching `memory.max`, the immediate cause may be the container hitting its memory limit. Adding RAM to the host may not change the outcome if the cgroup limit stays the same. Review the limit, actual usage, and whether the service can process images in batches.

## 11. Common mitigations and their limits

| Mitigation | When helpful | Limitations or trade-offs |
|---|---|---|
| Add RAM | Legitimate workload working set exceeds current RAM capacity | Increases cost; does not fix leaks or unbounded growth |
| Add swap | Provides extra space for idle pages and gives the system more headroom | Slower than RAM; continuous swapping can severely slow the system |
| Reduce concurrency | Multiple processes with large working sets contend for RAM | Can lower peak throughput if restricted too far |
| Set memory limits | Prevents one service from exhausting host or cluster resources | Too-low limits cause group OOMs even when host has RAM |
| Fix leaks and bound caches | Usage climbs steadily over time or fails to drop after load ends | Requires profiling and identifying retained references |
| Batch processing | Temporary dataset or working set is too large | Can increase I/O passes or total processing time |
| Use `zram` | Leverages compression to expand effective swap space on certain devices | Consumes CPU for compression/decompression and remains bounded by RAM |

Swap is an aid to memory management, not a substitute for controlling working sets. If an application continually accesses a dataset larger than RAM, adding swap may only delay severe slowdown. If the root cause is a leak, unbounded data growth, or excessive concurrency, address the cause in the application or deployment configuration.

## 12. Self-check

**Scenario 1:** A machine has 32 GB of RAM; `free -h` shows low free RAM, yet `MemAvailable` remains fairly large, 2 GB of swap is used, and `vmstat` shows `si`/`so` near 0 for many minutes. Can we conclude the machine is thrashing?

**Hint:** Insufficient evidence. RAM may be holding reclaimable caches; used swap does not prove active continuous swapping. Monitor latency, PSI, and rising swap-in/swap-out rates.

**Scenario 2:** A container is OOM-killed while the host has plenty of available RAM. What can explain this?

**Hint:** The container may have hit its cgroup memory limit. Check `memory.current`, `memory.max`, `memory.events`, and logs to identify the OOM scope.

**Scenario 3:** A service runs normally after startup, slows down gradually over several hours, and is then OOM-killed. What causes should be checked?

**Hint:** Inspect usage trends over time, memory leaks, unbounded caches, growing queues, concurrency levels, and working set size. Cross-check OOM logs with memory limits to separate application bugs from deployment limits.

**Scenario 4:** A group of processes has a working set larger than available RAM, and the system continually reads pages from swap while writing others out. Why might adding more swap capacity fail to improve speed?

**Hint:** The bottleneck is that active pages do not fit in RAM, causing thrashing. More swap increases page storage capacity without lowering I/O cost or making RAM faster.

By understanding the relationships among virtual pages, RAM, swap, working sets, allocation limits, and OOM, learners can explain why a machine can hit OOM while swap still has space, why swap being used does not automatically indicate trouble, and why adding swap sometimes fails to improve performance. This forms the foundation for analyzing performance and reliability across operating systems, applications, and containers.
