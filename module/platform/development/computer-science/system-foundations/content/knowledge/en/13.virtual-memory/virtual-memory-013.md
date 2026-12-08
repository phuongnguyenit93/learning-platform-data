# Huge Pages, Memory Pinning, and Performance Trade-Offs

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, virtual memory lets each process work with its own address space while the operating system maps virtual pages to physical page frames. Page size and the ability to keep pages resident in RAM directly affect address translation overhead, memory management, and program latency. Two techniques often used to optimize specialized workloads are **huge pages** and **memory pinning**.

Huge pages combine many small pages into a larger mapping unit, which can reduce pressure on the TLB and page tables. Memory pinning keeps critical pages in RAM or keeps their physical locations stable to serve operations needing predictable latency or DMA. Both techniques carry costs: they can increase memory usage, reduce operating system flexibility, and make allocation harder. Therefore, apply them only after understanding access characteristics and measuring the actual bottleneck.

## 1. Reviewing memory pages and the TLB

The CPU typically generates virtual addresses. The memory management unit (MMU) translates virtual addresses into physical addresses based on page tables set up by the operating system. The address space is divided into pages; physical RAM is divided into page frames of matching size. Page tables store mapping information and access permissions such as read, write, and execute.

Page table lookups can require multiple memory reads. The CPU uses a **Translation Lookaside Buffer (TLB)** to cache recent address mappings, avoiding walking the entire page table structure on every access.

- **TLB hit:** the needed mapping is already in the TLB; the CPU can proceed quickly.
- **TLB miss:** the mapping is not in the TLB; hardware must perform a page-table walk or rely on OS support in some architectures.
- **TLB reach:** the total amount of address space covered by the TLB at one time, roughly the number of TLB entries multiplied by the corresponding page size.

For example, if a TLB has 64 entries for one page size, with 4 KiB pages it covers about 256 KiB of addresses; with 2 MiB pages, the same entry count can cover about 128 MiB. This is an illustrative calculation, as CPUs usually have multiple TLBs with different entry counts, levels, and page types.

When an application accesses a large dataset and frequently switches across many pages, TLB misses can become a significant share of access overhead. Huge pages let a single TLB entry represent a wider address range.

## 2. What are huge pages?

A **huge page** is a memory page larger than the system's base page size. On many x86-64 Linux systems, the base page is typically 4 KiB and common huge page sizes include 2 MiB or 1 GiB. Actual supported sizes depend on CPU architecture, kernel configuration, and hardware; not every machine supports every size.

On architectures supporting huge-page mappings, the MMU can map a large address region with a single entry at a higher level in the page table hierarchy. For instance, one 2 MiB page equals 512 4 KiB pages. Instead of 512 small page mappings, the system can represent that region with one huge page mapping.

```mermaid
flowchart TB
  subgraph Small["Mapping with 4 KiB pages"]
    A["2 MiB address region"] --> B["512 mappings of 4 KiB pages"]
  end
  subgraph Huge["Mapping with 2 MiB huge page"]
    C["2 MiB address region"] --> D["1 mapping of a 2 MiB huge page"]
  end
  B --> E["More address translation entries"]
  D --> F["Fewer address translation entries"]
```

Huge pages do not make RAM physically faster and do not automatically reduce all types of cache misses. The main benefit is reducing the number of mappings to manage and expanding the address region covered by the TLB. For suitable workloads, this can cut TLB misses, reduce page-table walk overhead, and shrink memory used by page tables.

## 3. Types of huge pages on Linux

Linux provides two common mechanisms: Transparent Huge Pages (THP) and HugeTLB. They share similar goals yet differ in allocation style and level of control.

### Transparent Huge Pages (THP)

THP lets the kernel automatically use huge pages for suitable memory regions without requiring applications to change ordinary allocation calls. The kernel can allocate huge pages on creation or collapse adjacent small pages into huge pages when conditions allow.

Characteristics of THP:

- Easy to test because applications generally do not need specialized APIs.
- The kernel can choose suitable regions automatically and can split huge pages back into small pages when needed.
- Finding sufficiently large physical regions, compaction, or collapsing pages can add extra work.
- Behavior and configuration modes vary by kernel version; some systems support multi-size THP.

On Linux, THP status is commonly inspected at:

```bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
```

The `enabled` file reports the THP mode, such as `always`, `madvise`, or `never` depending on the kernel. The `madvise` mode typically lets applications explicitly request THP for a memory region. The `defrag` file describes how the kernel handles assembling huge-page regions when memory compaction is needed. Avoid changing system-wide settings without understanding their impact on other workloads.

Applications can call `madvise()` with `MADV_HUGEPAGE` to advise the kernel to prefer THP for an address range, or `MADV_NOHUGEPAGE` to advise against using THP for that range. This is advice to the kernel, not a guarantee that huge pages will be allocated.

### HugeTLB (explicit huge pages)

HugeTLB provides huge pages managed through a dedicated pool. Administrators or applications configure how many huge pages to reserve, and then map them into processes. On Linux, applications typically use `mmap()` with the `MAP_HUGETLB` flag, or use the `hugetlbfs` filesystem to access the pool.

Characteristics of HugeTLB:

- Applications and administrators have explicit control over huge page usage.
- A number of pages can be pre-reserved to lower the risk of allocation failures during peak load.
- Memory reserved for the pool may become unavailable to ordinary allocations, even when the application has not used all of it.
- Sizes, alignment, and allocation failures must be handled; pool reservations can reduce flexible RAM available to the rest of the system.

THP works well for testing benefits with minimal application changes. HugeTLB fits workloads needing explicit control over huge-page capacity and willing to manage a pool. Both should be tested on the target kernel and hardware.

| Criterion | THP | HugeTLB |
|---|---|---|
| Usage model | Kernel automatically or via application hints | Application requests pages from HugeTLB pool |
| Application changes | Usually minimal or none | Usually requires corresponding mapping API/configuration |
| Capacity management | Kernel decides based on state and policy | Pool is explicitly configured and tracked |
| Flexibility | Can collapse or split pages depending on conditions | Pool pages are dedicated, less flexible |
| Key risks | Compaction, allocation latency, fragmentation | Over-reserving RAM or running out of pool pages |

## 4. Performance benefits and trade-offs of huge pages

Huge pages can improve performance when a program accesses a large data region frequently with adequate locality. Key benefits include:

1. **Increased TLB reach:** each TLB entry covers a larger address range, which can reduce TLB misses.
2. **Reduced page-table walk cost:** fewer mappings need lookup, cutting page-table structure reads.
3. **Smaller page table memory:** fewer mapping entries can reduce RAM consumed by page tables.
4. **Potential throughput gains:** workloads bottlenecked on address translation can process more data per unit time.

However, huge pages are not always beneficial:

- **Waste from coarse allocation:** if an application uses only a small fraction of a 2 MiB page, the rest still occupies that physical region. Waste depends on data layout and utilization.
- **Pressure finding suitable physical regions:** huge pages generally require contiguous physical RAM of matching size. Memory fragmentation can make allocation harder.
- **Compaction-induced latency:** the kernel may have to migrate pages to assemble a large enough region. This work can raise allocation latency or affect other processes.
- **More expensive copy-on-write:** after `fork()`, when a process writes to a shared region, splitting or copying a huge page can incur higher copying or mapping-split overhead; details depend on the kernel.
- **Less flexible for sparse data:** a region with many empty gaps or scattered accesses may fail to use the large size well.
- **Interaction with NUMA:** pages allocated on a node distant from the consuming CPU can increase remote memory accesses. Huge pages do not fix NUMA placement by themselves.

Thus, sequential-scan or dense-access workloads over large datasets can benefit, whereas workloads allocating many small regions, sparse data, or latency-sensitive allocators may not fit.

## 5. What is memory pinning?

**Memory pinning** is a term used for mechanisms that keep memory pages in a stable state for a specific purpose. In practice, at least two distinct usages should be separated:

- **Memory locking:** asking the operating system to keep pages of a memory region in RAM and prevent them from being paged out to swap. On Linux, applications can use `mlock()`, `mlockall()`, and unlock via `munlock()` or `munlockall()`.
- **Physical page pinning:** holding references to physical pages and restricting their migration or release while a device or kernel component is using them. This mechanism commonly appears in DMA, GPU, or RDMA paths; the Linux kernel provides APIs such as `pin_user_pages()` when user pages must be pinned.

The two mechanisms are related yet not synonymous. Locking pages with `mlock()` focuses on RAM residency. Physical page pinning serves the requirement of keeping pages stationary so another component can safely reference those exact physical pages. Do not infer that any `mlock()`ed region is physically pinned in the sense required by DMA drivers.

### Why is memory pinning needed?

Some workloads require data to remain in RAM or need stable physical addresses while devices transfer data:

- **Real-time applications:** avoid unpredictable delays caused by pages being swapped out and reloaded.
- **DMA devices:** devices read or write directly to RAM without CPU byte-by-byte copying. Kernel/drivers must set up valid DMA mappings and keep involved pages stable throughout the transaction.
- **GPUs and hardware accelerators:** pinned host memory can support more efficient host-device transfers in certain APIs and configurations.
- **RDMA and high-speed networking:** network devices can access registered memory regions for direct data transfer under supported mechanisms.

Memory pinning does not make the CPU execute instructions faster on its own. It satisfies a residency or page-stability requirement; overall performance improves only if that requirement sits on the application's critical path.

## 6. Costs and risks of memory pinning

RAM is a finite resource. When a process locks or pins many pages, the operating system has fewer options to reclaim, migrate, or reuse those pages.

- **Reduced reclaimable RAM:** locked pages cannot be reclaimed normally while locked. If processes lock too much memory, the system may run short of RAM for caches and other applications.
- **Increased memory pressure:** the operating system may have to reclaim or swap other pages, slowing down the rest of the system.
- **Increased fragmentation and blocked migration:** physically pinned pages can hinder compaction, NUMA balancing, or forming contiguous physical regions.
- **Allocation limits:** Linux enforces limits such as `RLIMIT_MEMLOCK`; some operations require the `CAP_IPC_LOCK` capability. `mlock()` can fail if limits are exceeded or resources are insufficient.
- **Operational and security risks:** a buggy or misconfigured process can pin excessive RAM, degrading the whole system. Sensitive data locked in RAM also needs proper lifecycle and access protection.
- **Management overhead:** registering, unregistering, and managing pinned buffers also consumes time and resources.

Therefore, pin small, bounded regions with clear lifecycles. Avoid locking the entire address space of a large process without concrete measurement justifying it.

## 7. Huge pages vs. memory pinning: different yet combinable

The two techniques affect two different aspects of virtual memory:

| Aspect | Huge pages | Memory pinning |
|---|---|---|
| Primary goal | Reduce mapping count and increase TLB reach | Keep pages in RAM or keep physical pages stable |
| Primary effect | Size of mapping unit | Reclaimability/movability and residency duration |
| Potential benefits | Fewer TLB misses, fewer page-table walks | Avoid swap or meet DMA/device requirements |
| Typical costs | Fragmentation, waste of unused parts, compaction | RAM tied up, reduced reclaimability, pin limits |
| Question to measure | Is the application bottlenecked by TLB/page walks? | Is swap latency or page stability truly critical? |

A memory region can use huge pages and be locked or pinned simultaneously if supported by the OS, APIs, and devices. However, combining both can sharply reduce flexibility: the system must both supply large physical regions for huge pages and keep those pages out of normal management paths. Splitting huge pages, migrating pages, or reclaiming memory may also be restricted while pages are pinned. Exact behavior depends on page type, kernel, and APIs used.

## 8. Observing status and measuring performance on Linux

Before changing configuration, record memory state and establish a baseline for comparison.

Useful inspection commands:

```bash
# Overview of huge pages and HugeTLB memory
grep -E 'HugePages|Hugepagesize|Hugetlb|AnonHugePages' /proc/meminfo

# Transparent Huge Pages mode
cat /sys/kernel/mm/transparent_hugepage/enabled

# Locked memory info for a process
grep -E 'VmLck|VmRSS|VmSwap' /proc/<PID>/status

# Details for process mappings
grep -E '^(Size|KernelPageSize|MMUPageSize|Rss|AnonHugePages|Locked):' /proc/<PID>/smaps
```

Key metrics to understand:

- `HugePages_Total`, `HugePages_Free`, and `HugePages_Rsvd` describe the HugeTLB pool; `Hugepagesize` reports the default HugeTLB page size.
- `AnonHugePages` reports anonymous memory currently mapped with huge pages as accounted by the kernel.
- `VmLck` reports how much of the process's memory is locked.
- In `smaps`, `KernelPageSize`, `MMUPageSize`, `AnonHugePages`, and `Locked` show per-mapping details. Field interpretation can vary by mapping type and kernel version.

To assess CPU impact, use `perf stat` and supported TLB counters. For example:

```bash
perf list | grep -i tlb
perf stat -e dTLB-loads,dTLB-load-misses ./app
```

Event names differ across processors; check `perf list` and CPU documentation before use. If an event is unsupported or permission-restricted, select an available equivalent event. Do not inspect TLB misses alone: measure runtime, throughput, percentile latency, RAM usage, page faults, and background load as well.

A meaningful comparison keeps input data, thread count, affinity, NUMA policy, application version, and background load constant. Run multiple trials to reduce noise. Test one change at a time—for example, enable THP first, then test buffer pinning—to isolate which technique makes the difference.

## 9. Example technique selection

A data-analytics service keeps a large index in RAM and queries tens of gigabytes of data continuously. Profiling reveals CPU time is noticeably impacted by TLB misses and page-table walks.

In this situation, you can test THP on the appropriate data region or test HugeTLB if the application can manage a pool. The team should monitor page distribution, TLB misses, query latency, and allocation latency impact. If data is partitioned across multiple CPUs or NUMA nodes, also keep pages placed near the CPUs using them.

Another service receives data from an accelerator over DMA. The driver needs buffers to remain stationary while the device reads or writes data. This case needs a page pinning mechanism matching the driver and device API. Simply calling `mlock()` does not replace kernel DMA pinning and mapping flows. Buffers should be reused instead of repeatedly registered and unregistered, with total pinned capacity capped.

If an application only processes small data structures, suffers few TLB misses, and has no DMA or swap-latency constraints, neither technique may yield enough benefit to outweigh operational cost.

## 10. Decision workflow

Follow these steps when considering huge pages or memory pinning:

1. **Measure first:** determine whether the application is bottlenecked by TLB, page-table walks, swap, allocation latency, or device transfers.
2. **Pick the right mechanism:** try THP when you want kernel-managed automation; consider HugeTLB when an explicit pool is needed; use memory locking for residency requirements; use page pinning via appropriate APIs when physical pages must stay stationary.
3. **Limit scope:** apply only to hot data regions or buffers with concrete requirements.
4. **Check NUMA and permissions:** verify allowed allocation nodes, `RLIMIT_MEMLOCK` limits, required capabilities, and remaining resources.
5. **Measure after changes:** compare runtime, throughput, latency, TLB misses, page faults, locked RAM, and impact on other workloads.
6. **Have a rollback plan:** record prior settings and how to disable or release allocations if performance or stability drops.

No single page size or pinning level is optimal for all programs. The right choice depends on access patterns, working set size, latency sensitivity, NUMA topology, and device requirements.

## 11. Key takeaways

Huge pages change the mapping unit size to expand TLB reach and can reduce address translation overhead. Memory pinning changes how the operating system manages page lifecycles, keeping data in RAM or keeping physical pages stationary for devices. Both can improve suitable workloads, yet can also increase fragmentation, RAM waste, memory pressure, and operational complexity.

When optimizing virtual memory, start from measurements and concrete root causes. Choose the narrowest mechanism satisfying the requirement, bound its size and duration, and re-verify both the application and the whole system.

## Self-check questions

1. Why can huge pages reduce TLB misses and page-table walk costs?
2. How do THP and HugeTLB differ in allocation method and level of control?
3. Why can using huge pages increase memory waste or allocation latency?
4. How does `mlock()` differ from physical page pinning for DMA?
5. Why can pinning too much memory degrade performance across the whole system?
6. Which metrics should be tracked to verify whether huge pages or memory pinning truly help?
