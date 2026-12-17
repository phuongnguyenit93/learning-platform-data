# Surveying Memory Regions, Allocation Levels, and Resident Memory of a Sample Process

When a process uses a large amount of memory, looking at a single number labeled "Memory" is rarely enough to understand what is happening. The process may have reserved a huge address range while touching only a small fraction; the runtime may have allocated many objects and freed them while the allocator retains pages for reuse; a large file may be mapped into the address space with only a tiny portion present in RAM. Therefore, **virtual address space, allocated memory, and resident memory are distinct quantities**.

This lab guides you through surveying the memory regions of a sample process, collecting allocation and resident memory metrics, comparing states before and after a workload, and explaining the observed changes. The goal is to know which questions to ask when seeing memory rise, fall, or stay flat after a program frees data.

This lesson belongs to the **Foundational Exercises** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to any specific programming language. The concepts apply to processes, threads, allocators, memory managers, modules, and operating systems. Exact metric names and measurement methods vary across Windows, Linux, macOS, and deployment environments.

## 1. Lab Objectives

After this lesson, learners can:

- Distinguish virtual address space, reserved memory, committed memory, allocated memory, and resident memory.
- Identify common regions within a process's address space.
- Read RSS, VSZ/VSS, Working Set, Private Bytes, PSS, and USS metrics where supported by the platform.
- Collect memory snapshots before, during, and after a workload.
- Compare runtime/allocator-level metrics with OS-reported metrics.
- Explain why freeing objects does not necessarily cause RSS to drop immediately.
- Distinguish signs of memory leaks, cache retention, allocator retention, and memory mappings.
- Document measurement conditions so others can reproduce them.

## 2. Survey Model

We will observe a sample process named **sample-worker**. This process starts up, loads its executable and libraries, spawns several workers, processes a dataset, retains part of the results in a cache, then frees temporary batches and returns to an idle state.

~~~mermaid
flowchart TD
    A["Start sample-worker"] --> B["Record initial snapshot"]
    B --> C["Load data and run workload"]
    C --> D["Record snapshot under high load"]
    D --> E["Release temporary batch"]
    E --> F["Wait for process to stabilize"]
    F --> G["Record post-cleanup snapshot"]
    G --> H["Compare and explain deltas"]
~~~

Values shown in this lesson are **illustrative data**, not measurements from the learner's machine. During practice, replace them with readings from a real process and clearly record the operating system, tool, timestamp, and units.

## 3. Distinguishing Memory Concepts Before Measuring

A process can be viewed from multiple layers:

1. **Virtual address space:** the virtual address range usable by the process.
2. **Reserved memory:** address regions set aside for future use.
3. **Committed memory:** regions for which the OS has recorded backing commitment under the platform's memory management model.
4. **Allocated memory:** memory reported as allocated to the program by the allocator or runtime.
5. **Live/retained memory:** the portion of allocations still held by the program or reachable under runtime management.
6. **Resident memory:** pages currently present in physical RAM for the process.

These concepts are related but not interchangeable. A large virtual region may have no resident pages; an allocator may retain previously allocated pages even after objects inside are freed; shared pages may be counted in the RSS of multiple processes.

### 3.1. Virtual Address Space

The virtual address space is the address space visible to the process. Each process typically has its own address space mapped via the OS virtual memory mechanism.

The address space may contain:

- Executable code.
- Static/global data.
- Shared libraries or shared modules.
- Heap and allocator-managed regions.
- Thread stacks.
- Memory-mapped files.
- Shared memory.
- JIT-generated code if the runtime includes one.
- Guard pages and reserved regions.
- Runtime metadata and other mappings.

The mere existence of an address range does not mean every byte in it occupies physical RAM.

### 3.2. Reserved Memory

Reserved memory is an address range set aside in advance. A runtime or allocator may reserve a large range to avoid repeatedly requesting new address ranges.

Reserving usually establishes only an address range; it does not necessarily make the entire region committed or resident. Exact semantics depend on the API and operating system.

### 3.3. Committed Memory

Committed memory describes memory for which the OS has accounted backing commitment under its model. On Windows, commit charge ties to backing commitment from RAM/pagefile; on Linux, overcommit policies alter the meaning of commit and allocation eligibility; other platforms have their own accounting.

Therefore, do not compare a counter labeled "committed" across two operating systems without checking semantics.

### 3.4. Allocated Memory

Allocated memory is the amount of memory the allocator or runtime reports as allocated to program requests. It may include:

- Objects or buffers currently in use.
- Allocations kept for reuse.
- Allocator metadata.
- Alignment and padding.
- Fragmentation or arena slack, depending on the counter.

One API may report requested bytes; another may report usable size or total arena size. Read the metric definition.

### 3.5. Resident Memory

Resident memory consists of a process's pages currently residing in RAM at measurement time. It is commonly represented as RSS on Unix-like systems or Working Set on Windows.

Resident memory can include both private and shared pages. When multiple processes map the same library, each process's RSS can include the shared pages; summing RSS across all processes can therefore double-count physical pages.

## 4. Common Metrics

| Metric | General meaning | Caveats |
| --- | --- | --- |
| VSZ/VSS | Size of virtual address space or virtual memory mappings | Does not equal RAM in use |
| RSS | Resident Set Size, currently resident pages of the process | May include shared pages |
| PSS | Proportional Set Size | Splits shared pages proportionally across processes |
| USS | Unique Set Size | Resident portion unique to the process per tool |
| Working Set | Process pages currently resident on Windows | May include shared and private pages |
| Private Working Set | Private portion of Working Set | Excludes shared pages per tool definition |
| Private Bytes | Committed private virtual memory on Windows | Does not equal resident memory or live objects |
| Allocated/live bytes | Counter from allocator/runtime | Depends on runtime definition |
| Peak RSS/Working Set | Highest resident level recorded | May be a high-water mark since process start |

Names and definitions vary across tools. Record original counter names instead of relabeling arbitrarily.

### 4.1. RSS

RSS is typically the total size of a process's currently resident pages. It can include:

- Anonymous/private pages.
- Resident file-backed pages.
- Shared memory pages.
- Shared library pages.

RSS is useful for tracking a single process's resident footprint, though summing RSS across processes double-counts shared pages.

### 4.2. PSS

PSS divides the cost of shared pages proportionally. If a 4 KiB page is mapped by two processes, each process may be charged about 2 KiB in PSS, depending on accounting and tools.

PSS is more useful than RSS when estimating the physical memory footprint a process is responsible for in an environment where multiple processes share libraries or mappings.

### 4.3. USS

USS is typically the sum of resident pages unique to the process. It is helpful for estimating how much memory would be freed if that process terminated, though exact definitions and tool calculations vary.

Do not treat USS as all memory owned by the process at the application level; it is simply one lens on page residency and sharing.

### 4.4. Working Set and Private Bytes on Windows

Working Set reflects pages currently in RAM for the process. Some pages may be shared with other processes.

Private Bytes generally reflects private committed memory. It can rise without a corresponding rise in Working Set—for example, committed pages that are not yet resident.

Private Working Set isolates the private resident portion. Distinguish these three counters when reading Task Manager, Process Explorer, or Performance Monitor.

## 5. Memory Regions in a Process Address Space

Common regions include:

| Region | Role | Typical behavior |
| --- | --- | --- |
| Code/text | Executable/module instructions | Often file-backed and shareable |
| Read-only data | Constants or immutable metadata | Shareable |
| Static/global data | Long-lived data | Usually persists for process lifetime |
| Heap/allocator arenas | Dynamic allocations | Can grow, retain, or return pages |
| Thread stacks | Call frames and local state | Reserve/commit/resident values differ |
| Memory-mapped files | Maps file content into address space | Pages become resident only when touched |
| Shared memory | Inter-process data exchange | Can be mapped across multiple processes |
| JIT/code cache | Runtime-generated code | Present only in certain runtimes |
| Guard/reserved regions | Protection or address reservation | Not necessarily resident |

~~~mermaid
flowchart TD
    A["Process virtual address space"] --> B["Executable / shared libraries"]
    A --> C["Static and global data"]
    A --> D["Heap / allocator arenas"]
    A --> E["Thread stacks"]
    A --> F["Memory-mapped files"]
    A --> G["Shared memory"]
    A --> H["Runtime / JIT / guard mappings"]
~~~

This diagram is a conceptual model. Actual layouts may interleave many mappings and vary by OS, architecture, ASLR, loader, and runtime.

## 6. Heap and Allocation Levels

The heap is a memory region commonly used for allocations with flexible lifetimes. A runtime or allocator may manage the heap in various ways:

- A single global heap.
- Multiple arenas or regions.
- Size-classed pools.
- Thread-local caches.
- Slab or page allocators.
- Segregated free lists.

There is no single heap structure or portable "heap size" metric across all programs.

### 6.1. Request Size vs. Allocator Size

A program may request 100 bytes, yet the allocator grants a larger block due to alignment, size classes, or metadata. Total allocated bytes can thus exceed total requested bytes.

Distinguish:

- Requested bytes.
- Usable/allocated block bytes.
- Arena committed bytes.
- Arena reserved bytes.
- Live allocation bytes.

Counters may differ even when all are loosely called "heap usage."

### 6.2. Allocation, Free, and Returning Memory to the OS

When a program frees a block, the allocator usually marks the block available for reuse. It does not necessarily return pages to the OS immediately.

An allocator may retain pages to:

- Reuse them for upcoming allocations.
- Reduce system call overhead.
- Maintain arena/thread caches.
- Avoid returning pages blocked by fragmentation.
- Keep pages containing other still-live blocks.

Consequently, allocated/live bytes can decrease while RSS or private committed memory stays nearly flat.

### 6.3. Fragmentation

Fragmentation occurs when free space is broken into pieces unsuitable for subsequent allocations or cannot be returned to the OS in page-sized units.

You may encounter:

- Internal fragmentation: blocks larger than requested.
- External fragmentation: scattered free regions unable to form a sufficiently large contiguous region.
- Heap/arena fragmentation: free memory sitting inside arenas that is hard to release.

Fragmentation can keep a process's footprint high even when total live bytes are modest.

## 7. Stacks and Threads

Each thread typically has its own stack or a runtime-managed stack equivalent. Stacks are used for:

- Call frames.
- Return addresses.
- Local state.
- Saved registers.
- Runtime bookkeeping.
- Exception/unwind metadata.

A stack may have a large reserved range while only part is committed or resident. Spawning many threads can significantly grow virtual address space even if each thread uses only a fraction of its stack.

When surveying, distinguish:

- Thread count.
- Stack reservation.
- Stack committed/guard regions.
- Stack resident pages.

Do not assume a stack is nearly exhausted merely from the size of its stack reservation.

## 8. Memory-Mapped Files and Shared Pages

A memory-mapped file maps file contents into the virtual address space. The process can access data through memory mappings instead of explicit buffer reads.

Mapping a 1 GiB file does not mean 1 GiB immediately becomes resident. Pages may be loaded only as accessed; some pages may be reclaimed under memory pressure.

File-backed pages can be shared across processes. RSS can count those pages in every sharing process; PSS apportions cost proportionally; USS normally excludes shared portions.

### 8.1. Copy-on-Write

Some mappings may initially be shared. When a process writes to a page under copy-on-write, the OS creates a private copy for that process.

Consequences:

- Shared memory can turn into private memory.
- USS or private working set can rise.
- RSS may change little because the page was already resident.
- Two processes sharing the same initial virtual mapping gain distinct physical ownership after writes.

### 8.2. Page Faults

When a process accesses a page lacking a resident mapping, the CPU/OS may raise a page fault to resolve it. Minor/soft faults generally require no storage read; major/hard faults generally require I/O to load the page, according to platform classification.

Page faults are not errors by default. They are a normal part of virtual memory. However, frequent major faults or continuous page-ins can elevate latency.

## 9. Lab Setup

Choose a sample process you have permission to inspect. You may use:

- A service or worker running in a development environment.
- A desktop application you launched yourself.
- A program processing test files.
- A sample process provided in a lab environment.

Do not attach debuggers, read memory, or modify processes belonging to others without authorization. Do not run heavy workloads on production just to perform this lab.

Record:

- OS and version.
- 32-bit/64-bit architecture if known.
- Process name.
- PID.
- Start time.
- Runtime/application version if known.
- Memory/container limits if applicable.
- Measurement tools used.

### 9.1. Sample Workload

Use a three-phase workload:

1. **Idle:** process just started and has not processed large batches.
2. **Load:** process reads or generates a dataset, processes it with workers, and retains part of the output.
3. **Release:** process drops temporary batches, closes unused resources, and returns to idle.

For repeatability, keep dataset, worker count, duration, and configuration identical across runs.

### 9.2. Avoid Sensitive Data

If the workload mimics real data, use anonymized test fixtures or synthetic data. Memory snapshots and dumps can contain file contents, tokens, credentials, or user data.

## 10. Taking Snapshots on Linux

On Linux, first identify the PID and read general process info:

~~~bash
ps -o pid,comm,vsz,rss,%mem -p PID
~~~

Where:

- `VSZ` typically represents virtual size.
- `RSS` represents resident set.
- `ps` units are typically KiB, depending on options and system.

Read fields from `/proc/PID/status`:

~~~bash
grep -E 'VmSize|VmRSS|VmData|VmStk|VmExe|VmLib|VmSwap|RssAnon|RssFile|RssShmem' /proc/PID/status
~~~

Useful fields may include:

- `VmSize`: virtual memory size.
- `VmRSS`: resident set.
- `VmData`: data/heap regions per kernel accounting.
- `VmStk`: stack.
- `VmExe`: executable mapping.
- `VmLib`: library mappings.
- `VmSwap`: swapped-out memory.
- `RssAnon`/`RssFile`/`RssShmem`: resident page breakdown.

### 10.1. Reading smaps_rollup

If system and permissions allow:

~~~bash
cat /proc/PID/smaps_rollup
~~~

Useful fields:

- `Rss`.
- `Pss`.
- `Pss_Anon`/`Pss_File`/`Pss_Shmem` if provided by the kernel.
- `Shared_Clean` and `Shared_Dirty`.
- `Private_Clean` and `Private_Dirty`.
- `Anonymous`.
- `Swap`.

`smaps_rollup` aggregates mapping information. Reading it can cost more than reading a simple counter and yields a point-in-time snapshot; avoid high-frequency polling during low-latency benchmarks.

### 10.2. Viewing Individual Mappings

~~~bash
pmap -x PID
~~~

A mapping view helps spot:

- Unusually large mappings.
- Anonymous regions.
- Shared libraries.
- File-backed mappings.
- Heap/stack.
- Regions with high RSS or dirty pages.

Region names and formatting depend on kernel and tool. Do not rely on a single mapping label alone to conclusively determine allocation ownership.

## 11. Taking Snapshots on Windows

Task Manager provides a quick look at process memory, though you must confirm whether the displayed column is Working Set or another metric.

With PowerShell, read process properties:

~~~powershell
Get-Process -Id PID |
    Select-Object Id, ProcessName, WorkingSet64,
                  PrivateMemorySize64, VirtualMemorySize64
~~~

These properties are typically reported in bytes:

- `WorkingSet64`: working set.
- `PrivateMemorySize64`: corresponding private memory counter.
- `VirtualMemorySize64`: virtual memory size.

.NET property names do not completely replace all Windows Performance Monitor counters.

### 11.1. Performance Monitor

You can track counters under the `Process` category:

- Working Set.
- Working Set - Private.
- Private Bytes.
- Virtual Bytes.
- Page Faults/sec.

Select the right process instance, especially when multiple processes share a name. PID distinguishes instances during observation; PIDs may be reused after process exit.

### 11.2. VMMap or Process Explorer

Tools like VMMap or Process Explorer can break down memory by mapping type, private/shared, committed/reserved, and working set depending on the tool.

Use them to inspect which regions occupy address space or resident pages. Classification and terminology may vary by tool version.

## 12. Taking Snapshots on macOS

Start with a process summary:

~~~bash
ps -o pid,comm,vsz,rss -p PID
~~~

Use Activity Monitor to inspect memory pressure and process memory details. For detailed mapping analysis, use system tools such as:

~~~bash
vmmap -summary PID
~~~

`vmmap` categorizes memory regions under macOS accounting rules. Do not equate its fields directly to Linux RSS/PSS or Windows Working Set without understanding their semantics.

## 13. Collection Cycle

Collect at least three snapshots following the same procedure:

| Milestone | State | What to record |
| --- | --- | --- |
| T0 | After startup, before workload | VSS/VSZ, RSS/Working Set, private/allocated counters, thread count |
| T1 | At peak workload | Above metrics, peak if available, changed mappings |
| T2 | After release and once idle | Above metrics, wait duration post-release, retained resources |

You can add T3 and T4 by repeating the workload multiple times. This helps distinguish a one-time warmup increase from continuous growth across cycles.

### 13.1. Recording Metadata with Snapshots

Each snapshot should include:

- Timestamp.
- PID and process start time if available.
- Workload phase.
- Dataset size/seed.
- Worker/thread count.
- Tool and counter names.
- Units.
- Container/VM memory limit.
- Significant background load.

If PID changes due to a process restart, do not merge snapshots from the new process into the old process's series.

## 14. Illustrative Data Table for sample-worker

Suppose we observe:

| Metric | T0: Idle | T1: Load | T2: After release |
| --- | ---: | ---: | ---: |
| Virtual size (MiB) | 900 | 1,024 | 1,024 |
| RSS (MiB) | 120 | 220 | 188 |
| PSS (MiB) | 92 | 154 | 132 |
| USS (MiB) | 46 | 88 | 72 |
| Private committed (MiB) | 110 | 180 | 178 |
| Runtime live allocation (MiB) | 28 | 96 | 34 |
| Thread count | 6 | 10 | 10 |

This is synthetic illustrative data for practicing interpretation. Private committed is available on certain platforms/tools with specific semantics; live allocation is an illustrative runtime/allocator counter.

### 14.1. Initial Observations

From T0 to T1:

- Virtual size increases by 124 MiB.
- RSS increases by 100 MiB.
- PSS increases by 62 MiB.
- USS increases by 42 MiB.
- Private committed increases by 70 MiB.
- Live allocation increases by 68 MiB.
- Thread count increases from 6 to 10.

Metrics rise concurrently with the workload. This aligns with the process spawning workers, allocating data, and touching new pages. However, we cannot yet conclude the entire RSS increase is heap; we must check mapping breakdowns and runtime counters.

From T1 to T2:

- Live allocation drops by 62 MiB.
- RSS drops by only 32 MiB.
- PSS drops by 22 MiB.
- USS drops by 16 MiB.
- Private committed barely decreases.
- Virtual size stays unchanged.
- Thread count stays unchanged.

This can occur when temporary objects are freed yet the allocator retains arenas for reuse, pages have not been returned to the OS, or caches remain populated. This is not sufficient evidence to conclude a memory leak.

## 15. Mapping Analysis of Snapshot T1

An illustrative mapping table:

| Mapping group | Virtual size (MiB) | Resident (MiB) | Notes |
| --- | ---: | ---: | --- |
| Executable and shared libraries | 192 | 78 | May include shared pages |
| Heap/allocator arenas | 256 | 72 | Contains live allocations and free blocks |
| Thread stacks | 32 | 5 | Much reserved space not yet resident |
| File-backed mappings | 448 | 8 | Only a fraction of pages touched |
| Runtime/JIT/other mappings | 64 | 57 | Depends on runtime and configuration |
| Guard/other reserved regions | 32 | 0 | Primarily address reservations |
| **Total** | **1,024** | **220** | RSS reflects resident portions of mappings |

These categories illustrate boundaries; real tools may classify or group mappings differently. Total virtual size is 1,024 MiB, yet only 220 MiB is resident in this snapshot.

### 15.1. Notable Points

- Large file-backed mapping with small resident portion: most of the file has not been touched, or pages were reclaimed.
- Stack reserve exceeds stack resident: does not mean threads used up their stacks.
- Heap virtual exceeds live allocation: the allocator may hold regions for future allocations.
- Shared library pages may count toward the process's RSS while being shared with other processes.
- Guard/reserved regions consume address space without necessarily having physical backing.

## 16. Computing Deltas and Ratios

A simple calculation:

~~~text
RSS growth = RSS_T1 - RSS_T0
           = 220 MiB - 120 MiB
           = 100 MiB

Live allocation growth = 96 MiB - 28 MiB
                       = 68 MiB

RSS after release delta = RSS_T2 - RSS_T0
                        = 188 MiB - 120 MiB
                        = 68 MiB
~~~

RSS remains 68 MiB above baseline after release. This may reflect allocator retention, caching, touched mappings, or some state still held.

Do not infer that a 100 MiB RSS increase means exactly 100 MiB of new objects. RSS is also affected by code pages, shared libraries, stacks, file mappings, page residency, and runtime metadata.

## 17. Reading Common Patterns

| Observation | Possible interpretation | Next check |
| --- | --- | --- |
| Live allocation rises, RSS rises | Workload holds more objects/pages | Inspect allocation profile and ownership |
| Live allocation drops, RSS stays mostly flat | Allocator retains pages/arenas or cache | Repeat cycles, inspect allocator stats and mappings |
| VSS rises, RSS rises little | Reservations/mappings grew without residency | Inspect mapping types and committed counters |
| RSS rises, live allocation steady | File mappings, shared pages, stacks, or runtime overhead | Inspect mapping breakdown and page types |
| USS rises rapidly | Private resident pages growing | Look for private allocations, copy-on-write, or heap growth |
| PSS much lower than RSS | Many shared pages | Identify shared libraries/mappings |
| Swap rises and latency rises | Memory pressure or paging | Check host/container pressure and page faults |
| RSS creeps up every cycle | Retention, unbounded cache growth, or leak | Compare live bytes, heap profiles, and mappings across cycles |

These are investigative hypotheses, not automatic conclusions. A single metric rarely establishes root cause.

## 18. Distinguishing Memory Leak from Allocator Retention

A **memory leak** occurs when a program retains memory that is no longer needed or cannot be reclaimed due to improper references/ownership. In GC runtimes, objects may stay reachable through caches, global references, callbacks, or tasks; in manual allocators, blocks may go unfreed.

**Allocator retention** occurs when the application has freed allocations, yet the allocator retains pages/arenas for reuse instead of immediately returning them to the OS.

Key indicators:

### 18.1. Suspecting a Leak

- Live allocations grow across identical cycles.
- Retained object/handle/resource counts climb steadily.
- Heap profiles show the same allocation sites accumulating.
- After workload completion and state reset, retained bytes fail to return to the prior plateau.
- Growth continues with no business reason.

### 18.2. Suspecting Allocator Retention / Caching

- Live allocations drop after cleanup.
- RSS drops partially and stabilizes at a plateau.
- Subsequent cycles reuse memory without proportional RSS growth.
- Allocator stats show rising free blocks or cached arenas.
- No unbounded upward trend over time.

### 18.3. Do Not Conclude from a Single Cycle

Run multiple identical cycles and observe:

- Baseline before each cycle.
- Peak during workload.
- Live bytes after release.
- RSS/PSS/USS after the same idle delay.
- Cache size and worker count.

A stable plateau differs from unbounded growth. However, unbounded cache retention can also cause memory pressure if policies lack eviction bounds.

## 19. Page Residency, Page Faults, and Swap

Resident memory can change even when virtual mappings remain unchanged.

- Accessed pages can become resident.
- Rarely used pages can be reclaimed.
- Anonymous pages can be swapped out.
- File-backed pages can be re-read from storage.
- Copy-on-write can create new private pages.

### 19.1. Minor and Major Page Faults

Minor faults are generally resolved without reading from storage—for example, a page already in memory needing mapping updates. Major faults typically require I/O to load the page.

Tools may report page faults or page faults/sec. Check platform definitions; not every page fault indicates a problem.

### 19.2. Swap

If pages move to swap, RSS may drop while virtual/committed memory remains. When the process accesses them again, page-ins can increase latency.

Do not view an RSS drop caused by swapping as resolved memory usage. Check swap, page faults, latency, and host-wide memory pressure.

## 20. Containers and Memory Limits

Inside a container, a process may face a memory limit lower than the host's physical RAM. Seeing a large address space does not mean the container can keep all of it resident.

Monitor:

- Container memory limit.
- Current usage per cgroup/runtime.
- Memory pressure.
- OOM events or OOM kills.
- Page cache accounting.
- Swap limits/policies if applicable.
- Other processes inside the same container.

Process-level metrics and container-level metrics can diverge due to accounting of page cache, shared memory, and kernel memory. Do not add or compare them without understanding their scopes.

## 21. Factors That Skew Measurements

- Taking snapshots at inconsistent points in the workload.
- PID reuse following a process restart.
- Mixing up bytes, KiB, and MiB units.
- Comparing RSS and Private Bytes as if they measure the same thing.
- Double-counting shared pages when summing RSS across processes.
- Overhead introduced by running a profiler or heap dump.
- Changing dataset, seed, or concurrency between runs.
- Varying host background load.
- Differing cache warmness states.
- Concluding a leak from a single snapshot.
- Comparing lifetime peak counters against current counters.
- Failing to distinguish process memory from container/host memory.

### 21.1. Observer Effect in Memory Inspection

Some tools may:

- Pause or suspend the process.
- Scan numerous mappings.
- Create snapshots or dumps.
- Write large files to disk.
- Allocate memory inside agents or diagnostic runtimes.

Therefore, when measuring workload behavior accurately, use lightweight counters first; run heap dumps or heavy memory profilers in separate diagnostic runs when needed.

## 22. Step-by-Step Lab Procedure

Perform this on a test process you are authorized to access.

### Step 1: Select Process and Record Baseline

- Launch `sample-worker` or a test application.
- Record PID and process start time.
- Record OS, version, memory limit, and runtime version if known.
- Wait for the process to reach a steady idle state.
- Collect VSZ/VSS, RSS/Working Set, private counters, and thread count.

### Step 2: Run Controlled Workload

- Use a fixed dataset.
- Record data size.
- Keep worker count/concurrency constant.
- Record run duration.
- Avoid unrelated heavy tasks on the host if measuring isolated behavior.
- Capture a snapshot at peak workload load.

### Step 3: Release Temporary Batch

- Finish the operation.
- Close resources according to contract.
- Drop references or free allocations per application mechanisms.
- Allow time for runtime/allocator and background maintenance to run.
- Do not force GC or trim working sets unless conducting a separate, explicitly documented experiment.

### Step 4: Collect Post-Cleanup Snapshots

- Capture readings right after release to observe immediate reaction.
- Capture again after a fixed idle interval.
- Record live allocation if exposed by the runtime.
- Compare RSS, PSS/USS, or Working Set against baseline.
- Inspect thread count and new mappings.

### Step 5: Repeat

Run at least several cycles under identical conditions. Check whether the baseline climbs across cycles or returns to a steady plateau. If memory rises, identify which mapping group or allocation site grows before drawing conclusions.

## 23. Result Recording Sheet

Use the following table for each run:

| Property | Value |
| --- | --- |
| OS / version | |
| Process / PID / start time | |
| Runtime / application version | |
| Dataset size / seed | |
| Worker/thread count | |
| Memory limit | |
| Tool / version | |
| Counter / unit | |
| T0 idle | |
| T1 peak/workload | |
| T2 after release | |
| T3 after idle delay | |
| Background load | |
| Notes / anomalies | |

For every counter, note whether it is a current value, peak value, or delta. Never enter a number under a generic "Memory" column without knowing what quantity it represents.

## 24. Post-Measurement Analysis Questions

After collecting numbers, answer in sequence:

1. Did virtual size increase? Which new mappings appeared?
2. By how much did RSS or Working Set increase?
3. Did PSS/USS show changes in shared vs. private pages?
4. How did runtime allocated/live bytes change?
5. After release, did live bytes decrease?
6. Did RSS drop proportionally?
7. Did thread count and stack mappings change?
8. Were any new file-backed mappings or shared memory regions added?
9. Was there swap activity, page faults, or memory pressure?
10. After multiple cycles, did memory settle at a plateau or keep climbing?
11. Could measurement tools have altered the process state?
12. Is there enough evidence for a leak, or only indicators warranting further investigation?

Do not force every answer into a single definitive conclusion. Explicitly separate verified facts from hypotheses requiring heap profiles or mapping details.

## 25. Troubleshooting Confusing Numbers

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Very large VSZ yet small RSS | Reserved regions or untouched mappings | Check mapping types and committed counters |
| RSS does not drop after free | Allocator retains arenas, cache, or resident pages | Check live bytes and repeat cycles |
| Private Bytes rises yet Working Set stays flat | Private committed pages not yet resident or trimmed | Inspect page residency and memory pressure |
| RSS much larger than PSS | Many shared pages | Check shared clean/dirty and sharing processes |
| USS rises yet live bytes stay flat | Copy-on-write, private mappings, or runtime overhead | Inspect mappings/private dirty pages |
| Heap counter rises yet RSS stays flat | Allocations fit in already-resident pages or counter semantics differ | Check allocator stats and units |
| RSS rises when reading large files | File-backed pages became resident | Check mappings and page cache |
| RSS drops yet latency rises | Page reclaim/swap causing page-ins | Monitor page faults, swap, and I/O |
| Rising thread count pulls VSS up | Stack reservations or runtime thread metadata | Inspect thread stacks and worker lifecycles |
| Memory climbs every cycle | Leak, unbounded cache, or resource retention | Compare live bytes, object ownership, and cache size |
| Results differ each run | Varying background load, cache state, or sampling timing | Standardize workload and snapshot timing |
| Tools report different numbers | Different semantics, scope, or measurement time | Record exact counter names, units, and sources |

## 26. Common Misconceptions

**"VSZ is how much RAM the process is using."** No. VSZ/VSS describes virtual address space or mappings; many regions are not resident.

**"RSS is all the memory privately owned by the process."** No. RSS can include shared pages counted across multiple processes.

**"PSS and USS can be added together to get RSS."** Do not do this. They are different accounting methods; understand their definitions and scopes.

**"Private Bytes equals heap live bytes."** No. Private Bytes is a platform committed counter; live bytes is an allocator/runtime counter.

**"Freeing allocations should make RSS drop immediately."** No. Allocators may hold pages for reuse or be unable to release them due to fragmentation.

**"Mapping a 1 GiB file consumes 1 GiB of RAM."** No. Mapping expands address space; only accessed, resident pages contribute to resident accounting.

**"Rising RSS always means a memory leak."** No. It can come from caches, file mappings, shared pages, warmup, JIT, thread stacks, or legitimate workloads.

**"Decreasing RSS means memory pressure is over."** No. Pages may have been swapped or reclaimed; inspect host/container pressure and latency.

**"One snapshot suffices to diagnose a leak."** No. Track multiple cycles, live allocations, and post-cleanup trends.

**"Every runtime measures the heap the same way."** No. Allocators and runtimes have distinct semantics; normalize definitions before comparing counters.

**"Memory profilers do not affect the process."** No. Snapshots, instrumentation, and dumps can consume resources or alter timing.

**"The OS reclaims handles on process exit, so application cleanup is unnecessary."** No. The OS cannot commit transactions, requeue jobs, release business leases properly, or guarantee data durability on the application's behalf.

## 27. Self-Check Questions

**Scenario 1.** A process has VSZ 2 GiB yet RSS 180 MiB. Can we conclude the process is using 2 GiB of RAM?

No. VSZ is virtual size; many regions may merely be reserved or mapped without being resident. Inspect RSS/Working Set and mapping details.

**Scenario 2.** After freeing a batch, runtime live allocations drop from 900 MiB to 200 MiB, while RSS only drops from 1.1 GiB to 950 MiB. What could explain the gap?

The allocator may be keeping arenas/pages for reuse, caches may still hold data, or other mappings remain resident. Inspect allocator stats and mapping breakdowns across multiple cycles.

**Scenario 3.** Two processes share a shared library. Can summing their RSS double-count total memory?

Yes. RSS typically counts shared pages in each process. PSS allocates shared page costs proportionally to estimate contribution.

**Scenario 4.** A 500 MiB file is memory-mapped, yet the process only reads a few small regions. Could RSS rise by the full 500 MiB?

Not necessarily. The mapping may occupy 500 MiB of address space, but only accessed and still-resident pages appear in RSS.

**Scenario 5.** Private Bytes increases while Working Set stays nearly constant. Can this happen?

Yes. Private committed memory can increase while newly committed pages are not yet resident or are not retained in the working set. Inspect page residency and counter semantics.

**Scenario 6.** RSS grows after each cycle, yet live allocations return to the same level after release. What should be suspected?

It could be allocator retention, caching, fragmentation, or retained mappings. Check whether the trend reaches a plateau and whether the allocator reuses memory in later cycles.

**Scenario 7.** RSS drops, yet the process starts responding slower and swap increases. What might be happening?

Some pages may have been swapped out or reclaimed. Lower RSS does not equal less pressure; page faults and I/O on re-access can raise latency.

**Scenario 8.** A memory dump is captured to hunt for a leak. What precautions apply?

Dumps can contain sensitive memory contents and incur high overhead. Ensure proper access controls, protect the file, manage retention, and remember a dump is a snapshot rather than proof of cause on its own.

## Summary

Surveying memory requires separating address space, reservation, commitment, allocation, and residency. VSZ/VSS shows virtual extent; RSS/Working Set reflects resident pages; PSS/USS helps analyze sharing; private committed and runtime allocation counters describe different accounting layers. No single metric can represent all of a process's memory.

Take snapshots while idle, under active workload, and after cleanup; hold inputs and measurement conditions steady; examine mapping breakdowns and repeat across multiple cycles. If live allocations drop while RSS stays partially elevated, allocator retention or caching may explain it; if live bytes and resource counts keep climbing across cycles, investigate ownership and allocation sites. **The objective of this lab is to read each quantity accurately and use changes across snapshots to form testable hypotheses, rather than concluding a memory leak from a single isolated number.**
