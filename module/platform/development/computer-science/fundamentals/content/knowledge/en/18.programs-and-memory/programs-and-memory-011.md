# Measuring Memory Usage and Explaining Differences Between Metrics

A Python program creates a list of one million elements. Tool A reports **memory allocated for Python objects** as 35 MiB; Tool B reports the process **RSS** as 58 MiB; Tool C reports **VMS** of several hundred MiB. After deleting the list and invoking the garbage collector, the number of live objects drops sharply, yet RSS barely changes. Is one of the tools wrong? Not necessarily: they may be measuring **different quantities**, at **different moments**, under **different accounting rules**.

To analyze memory, you must first answer: **"Whose memory, by which definition, in what scope, and at what time?"** A single number like "the app is using 500 MB" is never enough to conclude that the app is leaking, running out of RAM, hitting a container limit, or using an overly memory-heavy algorithm.

This lesson belongs to the **Programs and Memory** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Within this module's scope, learners build computer science foundations from computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting them to how programs run on operating systems, networks, databases, and real workloads. Here we focus on **measurement, interpreting metrics, and making engineering decisions based on data**, rather than conflating distinct concepts under the single word "RAM".

Examples use Python 3.10+ and Linux in some sections; terminology and tools for Windows and macOS are covered separately. **Illustrative numbers are not measurements run on the learner's machine.** Real values depend on runtime version, machine architecture, OS configuration, and system load.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **virtual address spaces**, mapped regions, physical pages, heap, stack, I/O buffers, and caches.
2. Explain **VMS/VSZ**, **RSS**, **USS**, **PSS**, **shared/private**, and **current/peak** metrics without treating them as synonyms.
3. Understand why **two processes' RSS values should not simply be added** to determine total physical RAM consumed jointly.
4. Distinguish **bytes tracked by a Python profiler** from **process memory** reported by the operating system.
5. Read and compare common metrics on Linux (`/proc`, `ps`, `top`, `free`, `smaps_rollup`), Windows, and macOS in proper context.
6. Distinguish **used RAM**, **reclaimable RAM**, **swap**, **memory pressure**, and **cgroup/container limits**.
7. Write memory experiments with a **baseline**, defined sampling points, repeated runs, controlled inputs, and stated measurement limits.
8. Identify sources of discrepancy: **copy-on-write**, demand paging, allocator arena retention, fragmentation, caches, native allocations, and multi-process layouts.
9. Distinguish **live memory usage**, **peak usage**, **cumulative allocations**, **algorithmic space complexity**, and **memory leaks**.
10. Build a diagnostic workflow for "RSS growing", "container OOM", "host out of RAM", and "low `tracemalloc` yet large process".

## 2. Define the Measurement Before Looking at Numbers

For a measurement to be interpretable, record:

```text
Measurement = (
    target,       # measured entity: object/heap/process/container/host
    metric,       # quantity: RSS/PSS/USS/current/peak/...
    unit,         # bytes, KiB, MiB, ...
    timestamp,    # point in time or measurement window
    scope,        # PID, cgroup, worker group, entire host
    method,       # API/tool/kernel/runtime
    environment   # OS, runtime, load, configuration...
)
```

For example:

> "RSS of process PID 4312, read from `/proc/4312/status` on Linux at 09:00:00, in KiB."

This is far more accurate than saying "Python uses 200 MB", because it states the **observation level**, **definition**, and **timestamp**.

### 2.1. Measurement Layers Have Different Scopes

| Scope | Question | Possible tools/sources |
| --- | --- | --- |
| **Object** | What is the shallow size of a value/object? | `sys.getsizeof` (CPython) |
| **Python allocations** | How much memory tracked by Python tracing is currently live? | `tracemalloc` |
| **Native heap / allocator** | How much do native code, libraries, or the allocator hold? | Native profilers, heap profilers, allocator APIs |
| **Process** | How many pages are resident, private, mapped? | RSS, USS, PSS, VSZ; `/proc`; OS APIs |
| **Container / cgroup** | What resources are charged to the group limit? | `memory.current`, `memory.stat`, `memory.peak` |
| **Host** | How much RAM can the machine supply to new workloads? | `MemAvailable`, memory pressure, swap |

Never take a lower-layer number and assume it equals a higher-layer number. For example, **the sum of Python object sizes** excludes the interpreter itself, native libraries, mapped files, and page caches; **process RSS** does not report total host memory availability.

### 2.2. Which Question Needs Which Metric?

| Question to answer | Preferred metrics |
| --- | --- |
| Which process holds the most currently resident physical pages? | RSS; alongside PSS/USS to account for sharing |
| If this process stops, roughly how much unique memory might be freed? | USS is a useful hint, subject to kernel/cache/shared effects after exit |
| Multiple workers share libraries/mappings; how to attribute fairly? | PSS and shared-memory details |
| Why does a process map huge address regions while RAM stays low? | VMS/VSZ, RSS, and mapping types |
| Which Python data is staying alive or growing? | `tracemalloc` snapshot/diff combined with process metrics |
| Is a container exceeding its limit? | Cgroup `memory.current`, `memory.peak`, `memory.max`, and `memory.events` |
| How much space does an algorithm need as input size `n` grows? | Space complexity analysis + controlled experiments |
| Why is the system stalling even though "free memory" looks low? | Available memory, swap/page faults, reclaim/pressure, I/O |

## 3. Virtual Addresses Are Not Physical RAM Pages

Most modern processes operate in a **virtual address space**. The CPU and OS map virtual addresses to physical pages or other backing states through memory-management hardware and tables. An address range can be **reserved** or **mapped** without having all corresponding physical RAM pages backed yet.

```text
Virtual address space of a process
┌─────────────────────────────────────┐
│ Code, libraries, file mappings      │
│ Heap, stack, static data            │
│ Reserved untouched regions          │
└─────────────────────────────────────┘
                 |
         Page tables / mappings
                 v
┌──────────────┬──────────────┬─────────────────┐
│ RAM page A   │ RAM page B   │ Not resident /  │
│ (private)    │ (shared)     │ faults on touch │
└──────────────┴──────────────┴─────────────────┘
```

A mapping can point to cached file pages, swapped-out pages, or regions not backed by physical pages until accessed. Hence:

**Mapped virtual address size != bytes currently present in RAM.**

### 3.1. Do Not Equate Reserve, Commit, and Resident

- **Reserve/map:** sets aside a virtual address range or creates a mapping; may consume no physical RAM yet.
- **Commit/committed memory:** a virtual-memory resource commitment concept whose semantics depend on the OS. Windows reports **Commit Size/Private Bytes**; Linux has overcommit policies and host-wide `Committed_AS`; there is no simplistic 1-to-1 equivalence.
- **Resident:** pages currently present in RAM at the measurement instant.

A program can create large virtual mappings yet touch only a fraction of them. In that case, **high VMS with low RSS** can be completely normal.

### 3.2. Stack, Heap, and Other Regions

| Conceptual region | Typical use | Measurement note |
| --- | --- | --- |
| Stack | Call frames, locals per ABI/runtime | Has its own limits; does not mean all local objects live wholly on the stack |
| Heap | Dynamically lived objects managed by allocators | In Python, most objects live in runtime-managed allocations |
| Text/code | Executable/library machine instructions | File-backed pages can be shared |
| Data/BSS | Static/global data in native executables | Writes can create private dirty pages |
| Memory-mapped file | File mapped into address space | May not all be resident; may be shared |
| JIT/code cache | Dynamically generated runtime code | Can raise VMS/RSS outside Python objects |
| Native allocator | Allocations by C/C++/DB/ML libraries | Not necessarily tracked fully by `tracemalloc` |

This is a conceptual layout; physical layout and allocation algorithms differ across **CPython, the JVM, browsers, native languages, and operating systems**.

## 4. VMS/VSZ: Size of the Virtual Address Space

**Virtual Memory Size (VMS)** or **VSZ** typically reflects the total virtual address space attributed to a process by the tool or API in use. It may include:

- Program code and data segments.
- Shared libraries and file mappings.
- Stack, heap, and reserved regions.
- Mapped regions not currently resident.

Illustrative example:

```text
VMS = 2.0 GiB
RSS = 120 MiB
```

This does **not** mean the process consumes 2.0 GiB of physical RAM. A runtime may reserve a large virtual span for gradual use; mapping a 1 GiB file with `mmap` can boost VMS substantially even if the program reads only a few pages.

### 4.1. Where VMS Is Useful

- Spotting processes that **reserve or map excessively large virtual regions**.
- Diagnosing allocation failures caused by **address-space exhaustion**, especially in 32-bit environments.
- Comparing virtual mappings across runtimes or startup modes.
- Investigating sudden address-space growth from new mappings or allocators.

VMS is **not** the sole choice for answering "how much RAM is the process occupying?" and should not be used blindly to predict RAM-driven OOM across every platform.

## 5. RSS: Resident Memory Pages of a Process

**Resident Set Size (RSS)** is the size of pages belonging to the process's address space that are currently **resident in RAM** as accounted by the OS at a given moment.

RSS normally includes:

- Resident heap and stack pages.
- Shared code and library pages.
- Resident file-mapped pages.
- Shared-memory pages mapped and used by the process.

RSS normally **excludes** merely reserved regions lacking resident pages and pages swapped out of RAM. Nor does it add **all system page cache**, unless mapped into the process.

### 5.1. RSS Counts Shared Pages Multiple Times

Suppose three processes share 40 MiB of library pages, and each process has 60 MiB of private resident pages:

```text
Process A: 60 MiB private + 40 MiB shared -> RSS 100 MiB
Process B: 60 MiB private + 40 MiB shared -> RSS 100 MiB
Process C: 60 MiB private + 40 MiB shared -> RSS 100 MiB

Sum of RSS across the three processes = 300 MiB
Distinct RAM pages in this ideal model = 3×60 + 40 = 220 MiB
```

**Adding RSS values double-counts shared pages.** Here, claiming "three workers use 300 MiB of separate RAM" would be false. Still, 220 MiB holds only under the idealized assumptions of 100% sharing and no other memory components.

### 5.2. How Resident Pages Are Counted

Operating systems manage memory in **pages**. Allocating a 30-byte object does not automatically grow RSS by 30 bytes; the allocator may use free space inside an already-resident page. Conversely, touching a fresh page can grow RSS by roughly a full page even for a one-byte write.

Common page sizes on many platforms are **4 KiB**, though not everywhere; systems also support **huge pages** and other mechanisms. Do not hard-code `4096` into every calculation.

### 5.3. Current RSS vs. Peak RSS

- **Current RSS:** resident pages at the sampling instant.
- **Peak RSS / High-water mark:** the highest RSS recorded within the scope tracked by the OS or tool, typically since process start or a defined reset point.

If an algorithm climbs to 1.2 GiB and later frees back down to 150 MiB, a single reading at the end sees ~150 MiB. Only **Peak RSS** captures the crest if measured over the proper window.

## 6. USS: Private Resident Memory of a Process

**Unique Set Size (USS)** usually denotes the amount of **resident memory not shared** with any other process, making it a closer approximation of private pages that might be freed when the process terminates.

In the ideal example with 60 MiB private + 40 MiB shared:

```text
RSS ≈ 100 MiB
USS ≈ 60 MiB
```

USS is useful for:

- Comparing the **private cost** of a worker.
- Estimating resident pages belonging solely to one process.
- Tracking growth of **private** pages as copy-on-write pages are dirtied.

**Caution:** never equate "USS = exact total RAM returned to the OS if the process is killed". Kernel allocations, page cache, shared mappings, cgroup accounting, and reclamation policies all follow their own rules.

### 6.1. Private Does Not Mean Only `malloc`/Heap Objects

In `/proc/.../smaps`, `Private_Clean` and `Private_Dirty` classify mapped pages by sharing state. They do not imply that all private pages belong to Python objects or a single allocator.

Similarly, a native library can allocate private memory while `sys.getsizeof` knows nothing about how many bytes it holds.

## 7. PSS: Proportional Attribution of Shared Pages

**Proportional Set Size (PSS)** divides the cost of any resident page **mapped by multiple processes** by the number of processes sharing that page in kernel accounting.

If a page belongs to one process, the full page size adds to its PSS. If three processes map the page, roughly one-third is attributed to each process.

In the three-worker example:

```text
Each worker:
  private = 60 MiB
  shared = 40 MiB across 3 workers

PSS per worker ≈ 60 + 40/3 ≈ 73.33 MiB

Total PSS for 3 workers ≈ 220 MiB
```

Because shared pages are split proportionally, summing PSS across the considered processes approaches **the unique resident pages mapped by that group**, provided every sharing process is included under consistent accounting.

### 7.1. Why Is PSS Useful?

When a web server spawns **a master process and multiple workers**, each worker shows high RSS from mapping shared code and libraries. PSS prevents misinterpreting each worker's RSS as independent RAM usage.

### 7.2. Limitations of PSS

- Computing PSS inspects mapping and sharing counts; **it is costlier to read than RSS**, especially with many mappings.
- A process's PSS changes whenever the number of other processes sharing a page changes.
- PSS is a **cost attribution**, not the exact private bytes freed when a single process exits.
- Total PSS only makes sense when you know **which process group was summed** and the collection source.

Do not confuse PSS with **bytes allocated by a language runtime** or a **container's `memory.max` limit**.

## 8. Visual Comparison of VMS, RSS, USS, and PSS

Suppose a process maps 900 MiB virtually, has 150 MiB resident, of which 90 MiB is private and 60 MiB is shared equally with one other process. In an ideal model:

```text
VMS = 900 MiB   (virtual address space)
RSS = 150 MiB   (90 private + 60 shared)
USS =  90 MiB   (private resident)
PSS = 120 MiB   (90 private + 60/2 shared)
```

| Metric | Counts non-resident regions? | How are shared pages counted? | Typical use |
| --- | --- | --- | --- |
| **VMS/VSZ** | May include non-resident virtual mappings | By mapping size in process | Virtual space, reserve/mmap |
| **RSS** | No | Counts shared pages in full per process | Process resident working set |
| **USS** | No | Excludes shared pages | Private resident portion per metric |
| **PSS** | No | Divided by sharing process count | Proportional shared RAM attribution |

Not every OS or tool version offers **identical definitions or permissions** to read all four metrics. Record the specific API when comparing across systems.

### 8.1. Quick Inference Table

| Observation | Plausible explanation | What cannot yet be concluded |
| --- | --- | --- |
| Very large VMS, small RSS | Reserved/mmapped non-resident regions | Does not mean the process consumes huge RAM |
| Large RSS, small USS | Many shared pages | Does not mean one process imposes RSS-worth of unique pressure |
| USS rising steadily | Private resident pages growing | Not necessarily a leak: could be cache, allocator, or workload |
| PSS rises when workers drop | Shared pages split across fewer processes | Does not mean the host lost extra physical RAM equal to PSS rise |
| RSS stays flat after `del` | Allocator retains arenas or pages stay resident | Insufficient proof objects are still alive |
| RSS drops, peak stays high | Some resident memory freed | Peak is usually a high-water mark and does not reset downward |

## 9. Shared Memory, Copy-on-Write, and Multiple Processes

Two processes can map the same library or file, or use **shared memory**. A shared page normally exists as one physical copy across mappings, yet appears in each process's RSS.

### 9.1. Copy-on-Write (COW)

On many Unix-like systems, after `fork`, parent and child share physical pages **until one side writes to a page**:

```text
Initially after fork:
  Parent --\
            -> Physical page P (shared)
  Child ----/

When child modifies P:
  Parent ------> Original page P
  Child  ------> Private copy P'
```

COW affects metrics:

- Each process's **RSS** includes shared pages.
- **USS** starts much lower than RSS.
- As the child writes and dirties pages, **private/USS rises** due to private copies.

### 9.2. When Does COW Lose Its Benefit?

- Workers mutate many data structures created before `fork`.
- The runtime or GC writes metadata into pages (for instance, reference counts).
- The application mutates caches/dicts inherited across `fork`.

Therefore, claiming "N worker processes will cost nearly the same as one process" based only on post-fork RSS is unfounded; measure **after warm-up and real traffic**.

### 9.3. Not Every Process Creation Uses COW

Some runtimes or configurations use **spawn** or similar mechanisms instead of `fork`. Newly spawned processes may not inherit parent objects via shared pages. This strongly impacts **application preloading** and data-layout choices in multi-process servers.

## 10. Allocated Memory, Live Memory, and Allocator-Retained Memory

A runtime rarely requests exact bytes from the OS for every tiny object and returns them the instant an object disappears. It relies on **allocators**, **arenas/pools/slabs**, buffers, and reuse strategies.

```text
Application creates object
        |
        v
Allocator carves block in pool/arena
        |
        v
Pool/arena maps and touches RAM pages
        |
        v
OS observes pages as resident (RSS)
```

When the application deletes an object:

1. The object may become unreferenced.
2. The block may return to the **allocator's free list/pool**.
3. The allocator may retain the pool for subsequent objects.
4. The OS is **not guaranteed** to get pages back right away, so RSS may stay flat.

Thus:

**Live object bytes decreasing != RSS immediately decreasing.**

### 10.1. Fragmentation

A region can contain free blocks interleaved with live objects. Even when total free space is large, the allocator may be unable to return an entire page or arena to the OS.

Fragmentation can be:

- **Internal:** allocating blocks larger than requested or adding metadata/padding.
- **External:** scattered small free holes unable to merge for new requests under allocator rules.

Fragmentation is one possible cause of **RSS exceeding live object bytes**, though you need proper tooling rather than blaming every high RSS on fragmentation.

### 10.2. Memory Leaks vs. Intentional Caches

- **Actual leak** relative to program goals: memory stays retained while **no longer needed for functionality**, or cannot be freed due to ownership/reference bugs.
- **Intentional cache:** retains data for faster access under capacity and eviction policies.
- **Allocator retention:** keeps freed arenas ready for reuse.

All three can keep RSS elevated. Inspect **live object sets**, **cache policies**, and **trends across repeated workloads**.

## 11. An Application's Memory Scope Is Not Just One PID

A web application may consist of:

```text
web-app
├── master PID
├── worker PID 1
├── worker PID 2
├── worker PID 3
└── subprocess for background jobs
```

Reading only the master's RSS misses worker memory. Summing every RSS **double-counts shared pages**. Clarify:

- **Which processes belong to the app?**
- Does a container/cgroup group all processes?
- Do processes share memory or COW pages?
- Are file cache or kernel memory charged to the group limit?
- Are external dependencies like a DB server running in a **separate process, container, or host**?

### 11.1. Matching Scope to Question

| Goal | Appropriate measurement scope |
| --- | --- |
| Single algorithm in a Python process | Allocation profiler + process RSS/PSS |
| Marginal cost of one more web worker | Cgroup delta, PSS/USS, and load under active worker |
| Entire pod/container | Pod/container cgroup and configured limits |
| Multi-container service | Relevant container groups, avoiding double-counting and omissions |
| Host running low on RAM | Host metrics, pressure, swap, and heavy processes/cgroups |

You cannot read one worker's RSS and declare "20 workers use 20×RSS", nor diagnose host OOM from a single worker's heap chart.

## 12. Reading Process Memory on Linux

Linux exposes metrics through the `/proc` virtual filesystem. Fields vary by kernel, permissions, and config. The commands below are **reference examples**, not outputs observed in this lesson.

### 12.1. `/proc/<pid>/status`

```bash
# Replace 12345 with the actual PID of the process to inspect.
grep -E '^(Name|Pid|VmSize|VmRSS|VmHWM|VmPeak|RssAnon|RssFile|RssShmem|VmSwap):' /proc/12345/status
```

Key fields:

| Field | General meaning |
| --- | --- |
| `VmSize` | Total virtual address space of the process |
| `VmRSS` | Current RSS as tracked by kernel accounting |
| `VmHWM` | High-water mark of RSS |
| `VmPeak` | Peak virtual address space size |
| `RssAnon` | Anonymous portion of RSS |
| `RssFile` | File-backed portion of RSS |
| `RssShmem` | Shared-memory portion of RSS |
| `VmSwap` | Swapped anonymous private memory per kernel stats |

`VmRSS` and its `RssAnon`/`RssFile`/`RssShmem` breakdown in `/proc/.../status` can be **slightly unsynchronized at a given instant** due to kernel accounting optimizations. For finer precision (with access rights), read `smaps`/`smaps_rollup`, at higher collection cost.

### 12.2. `ps` and `top`

```bash
ps -p 12345 -o pid,comm,rss,vsz,%mem
top -p 12345
```

In many Linux versions of `ps`, `rss` and `vsz` display in **KiB**, though verify units and definitions for your tool version. `%MEM` is normally RSS divided by host physical RAM; it is **not automatically normalized to a container's RAM limit**.

`top` often shows `VIRT`, `RES`, `SHR`. However, `SHR` in `top` does not strictly mean "only pages actively shared by another process right now" in all contexts; exact calculation depends on the tool and kernel. Never take `RES - SHR` and claim it always equals exact USS.

### 12.3. `/proc/<pid>/statm`

```bash
cat /proc/12345/statm
```

Several fields in `statm` count **pages** (not bytes); multiply by the system's actual page size. Never mix page counts with byte counts from other tools.

### 12.4. The `kB` Suffix in `/proc` Files

Many Linux `/proc` files print the suffix `kB`, yet by kernel convention in those memory stats it represents **1024-byte units**. To prevent ambiguity in reports, convert clearly to **KiB/MiB** and document source definitions rather than assuming every API means the same thing by "kB".

## 13. `smaps` and `smaps_rollup`: Reading PSS and Private/Shared Pages

`/proc/<pid>/smaps` provides per-mapping detail for a process. `/proc/<pid>/smaps_rollup` sums those metrics into one summary when only totals are needed.

```bash
# On Linux systems with support and sufficient permissions:
cat /proc/12345/smaps_rollup
```

Common fields:

- `Rss`: total RSS across mappings.
- `Pss`: total PSS, with shared pages divided proportionally.
- `Shared_Clean` and `Shared_Dirty`: shared pages split by dirty status.
- `Private_Clean` and `Private_Dirty`: private pages split by dirty status.
- `Swap` and possibly `SwapPss`: swapped-page metrics; **do not add directly to RSS to compute total RAM**.

### 13.1. What Approximates USS?

In tools parsing `smaps`, a common USS estimate uses:

```text
USS ≈ Private_Clean + Private_Dirty
```

This is a standard interpretation for a process's **resident private pages**, though it may not cover every definition of "unique/private" across all OSes or tools. When precision matters, state **the source fields and formula**.

### 13.2. Shared Pages and Dirty Status

- **Clean:** page contents match the backing store or can be reconstructed without writing changes out under the corresponding mechanism.
- **Dirty:** page was modified and may require writeback or swap backing before reclamation, depending on mapping type.

`Shared_Dirty` is **not** "all dirty data in host caches", and `Private_Clean` does **not** mean data outside the process. These classify **mapping pages**.

### 13.3. Why `smaps` Can Be Expensive

With many mapped regions, the kernel must walk page tables and mapping metadata to gather PSS/private/shared totals. Sampling too frequently adds overhead and perturbs the workload being measured.

Practical approach:

1. Use **cheaper RSS** for frequent sampling.
2. Use **`smaps_rollup`/PSS/USS** at key checkpoints during investigation.
3. Record collection latency and avoid tight polling during sensitive benchmarks.
4. Do not pretend multi-PID snapshots taken sequentially represent a single **atomic system-wide instant**.

## 14. Host RAM: `free`, Available Memory, Cache, and Swap

At the host level, `free -h` or `/proc/meminfo` exposes:

```bash
free -h
grep -E '^(MemTotal|MemFree|MemAvailable|Cached|Buffers|SwapTotal|SwapFree):' /proc/meminfo
```

**MemFree** is completely unused RAM per kernel accounting. **MemAvailable** on Linux estimates how much memory can be allocated to new workloads **without heavy swapping**, factoring in reclaimable cache/slab and kernel behavior. `MemAvailable` is usually far more informative than `MemFree` when asking "does this machine have enough RAM for new work?".

### 14.1. Why Low `MemFree` Can Still Mean a Healthy Machine

Operating systems use idle RAM for **page cache** to speed up file reads. That cache can be reclaimed when applications need memory. Hence a host showing:

```text
MemFree      = 400 MiB
MemAvailable = 6 GiB
```

does not automatically mean RAM is exhausted for launching new work. That example is illustrative; always check **pressure, swap, and allocation demands**.

### 14.2. Cache Can Be Both Useful and Charged

File-backed pages may stay resident for fast reads. They occupy physical RAM at that moment yet are typically **easier to reclaim than active anonymous memory**. Actual reclaimability depends on dirty state, mappings, cgroup limits, and workload.

Avoid these mistakes:

- Treating all `Cached` as "completely free RAM".
- Treating all `Cached` as "an application leak".
- Adding `Cached` to every process's RSS to compute total RAM used: that can **double-count file-backed pages**.

### 14.3. What Is Swap?

**Swap** moves eligible pages out of RAM to swap storage or related mechanisms; some systems also employ memory compression. Its purpose is expanding page management under pressure at the cost of higher access latency.

High `VmSwap` does not tell you resident bytes: **swap and RSS describe distinct page states**.

When evaluating swap, examine:

- Total swap used and its rate of change over time.
- Swap-in/swap-out rates or major page faults.
- Latency and disk/swap I/O.
- Whether a cgroup enforces its own swap limit.

**`Swap-used > 0` is not automatically an incident**; what matters is whether pressure/thrashing degrades latency.

## 15. Page Faults: Why Memory Access Can Trigger I/O

A **page fault** happens when the CPU accesses a virtual page whose current mapping does not yet satisfy the access, requiring kernel handling. It does **not necessarily mean a program bug**.

OS tools typically report two categories:

- **Minor/soft page fault:** resolved without reading pages from storage into RAM, e.g., mapping an existing page or provisioning a zero-filled page.
- **Major/hard page fault:** requires storage I/O to load data into memory (exact details vary across OSes and tools).

### 15.1. Reading an `mmap`ped File

```text
1. App mmaps a 1 GiB file.
2. VMS may jump by ~1 GiB.
3. No content read yet -> RSS may barely grow.
4. Touch pages -> faults occur and resident pages grow.
5. Later the kernel may reclaim clean pages if RAM is needed.
```

Behavior depends on **prefetching, read-ahead, huge pages, cache, policy, and mapping flags**; the steps merely illustrate why VMS diverges from RSS.

### 15.2. Page Faults Are Not Always Critical Errors

First-touch writes to newly allocated pages trigger **minor faults** as normal operation. More concerning signs include:

- Spiking major faults alongside rising response latency.
- Sustained swap I/O.
- High memory pressure.
- Tasks killed by OOM or failing allocations.

Correlate **fault rates and latency**, rather than looking at cumulative faults since process start and calling it abnormal.

## 16. Container/Cgroup Memory: A Different Scope From Process RSS

When apps run inside containers, the OS can use **cgroups** to account for and limit resources across **a group of processes**. Under Linux cgroup v2, common files in the corresponding cgroup directory include:

```text
memory.current
memory.peak
memory.max
memory.high
memory.stat
memory.events
memory.swap.current
```

**Actual file paths depend on mount points and cgroup hierarchy; never assume the root cgroup file represents your app's cgroup.**

### 16.1. Key v2 Metrics

| File / concept | General meaning |
| --- | --- |
| `memory.current` | Total memory charged to the cgroup and its descendants under kernel accounting |
| `memory.peak` | Peak memory recorded for the cgroup within kernel-defined scope |
| `memory.max` | Hard memory limit; may be `max` when unlimited |
| `memory.high` | Throttling/reclaim threshold; exceeding it triggers pressure/reclaim, not immediate OOM |
| `memory.stat` | Breakdown of memory categories such as anon/file/kernel/slab per kernel version |
| `memory.events` | Counters for pressure/threshold/OOM events with kernel-defined fields |
| `memory.swap.current` | Swap usage charged under cgroup v2 if supported/configured |

**Cgroup usage is not simply the sum of process RSS values.** It can charge **file cache, kernel memory, and other items** attributed to the cgroup by kernel rules.

### 16.2. Example Reading Cgroup v2 (Reference)

```bash
# Valid only if /sys/fs/cgroup in this environment points to the target cgroup.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Values in `memory.current` are normally in **bytes**, unlike many fields in `/proc/PID/status` printed in KiB. Normalize units before building comparison tables.

### 16.3. Container OOM vs. Host OOM

A container can be OOM-killed for **exceeding `memory.max`** even while the host still has abundant free RAM. Conversely, the host may face pressure or OOM from combined groups or non-container work while a specific container sits below its own limit.

When a pod is OOM-killed, check:

1. Configured memory limit of the workload.
2. Which cgroup was actually charged and whether multiple processes run inside it.
3. Peak `memory.peak` in that window.
4. `memory.events` counters, especially OOM/OOM-kill fields.
5. Breakdown in `memory.stat` (anon, file, kernel, etc.).
6. Short spikes around workload events and restart state.

**A single process's heap chart cannot explain every container OOM.**

## 17. Docker/Kubernetes Memory Charts and "Working Set"

Container dashboards often display labels like "memory usage", "working set", "RSS", "cache", or "utilization". They do not always read the same underlying metric.

### 17.1. "Working Set" Is Often a Derived Metric

In several container tooling stacks, **working set** is estimated by subtracting a portion of **inactive file cache** from cgroup usage. This approximates memory **less easily reclaimed** as defined by the tooling—it is **not equivalent to USS, RSS, or "unfreeable application memory"**.

Example:

```text
Illustrative numbers:
  cgroup usage          = 800 MiB
  inactive_file cache   = 250 MiB
  computed working set  = 550 MiB

Do not deduce:
  process RSS = 550 MiB
  USS = 550 MiB
  all 250 MiB can definitely be reclaimed instantaneously.
```

**Note:** exact metric formulas depend on cAdvisor/runtime/exporter versions and configuration. Always look up the definition behind the **actual dashboard metric name**.

### 17.2. Why Dashboards Can Differ From `ps`

| Observation | Likely reason |
| --- | --- |
| Container usage exceeds main process RSS | Extra workers, file cache, kernel memory, subprocesses |
| Working set is below usage | Subtracting inactive file cache |
| Sum of worker RSS exceeds cgroup usage | Shared pages double-counted in RSS |
| Container peak exceeds 5-minute RSS samples | Brief spike fell between RSS polls |
| Memory limit looked sufficient yet OOM happened | Spikes, uncounted memory types, extra processes, or misread limit |

Do not assume an exporter is buggy solely because two graphs differ. **Verify definitions, scopes, units, and sampling intervals first.**

## 18. Windows: Working Set, Private Bytes, and Commit

Windows uses memory-management terms that resemble Linux terms conceptually yet are not strictly identical:

- **Working Set:** physical pages currently in the process's working set under Windows rules; may include shared pages.
- **Private Working Set:** non-shared resident pages per Windows measurement.
- **Private Bytes:** private committed memory allocated by the process under Windows accounting; **not equal to private resident pages**.
- **Commit Size:** committed virtual memory of the process per Windows APIs/tools; reflects virtual-memory commitment, **not necessarily resident bytes**.
- **Peak Working Set:** peak working set over the measured span.

### 18.1. Table to Avoid False Equivalences

| Linux (rough analog) | Windows (rough analog) | Why not strictly equal |
| --- | --- | --- |
| RSS | Working Set | Different calculation, trimming behavior, and APIs |
| USS / private resident | Private Working Set | Private/shared rules differ by OS |
| Private virtual committed | Private Bytes / Commit Size | Linux overcommit and Windows commit accounting differ |
| Peak RSS | Peak Working Set | OS resident-management cycles differ |

Windows Task Manager lets users pick different memory columns. Always record the **column name**, **unit**, **Windows version**, and **tool**, rather than saying "Task Manager says 1 GB".

### 18.2. Working Set Is Not Permanent Minimum RAM

The OS can **trim working sets**, removing pages from a process's resident set even with zero change in live runtime objects. Conversely, working set grows back when the process touches those pages again.

Thus resident metrics **reflect recent activity**, not purely the count of referenced variables.

## 19. macOS: Footprint, Real Memory, Compressed Memory, and Pressure

macOS also tracks **physical, virtual, and private/shared** memory alongside **memory compression**. Activity Monitor exposes concepts such as **Memory Used**, **Cached Files**, **Swap Used**, **Memory Pressure**, and per-process memory.

### 19.1. Footprint Is Not Necessarily Linux RSS

macOS APIs/tools report **physical footprint** per macOS accounting policy, adjusting and including categories differently from standard RSS. Never treat a "Memory" column on macOS as Linux RSS without checking the tool's definition.

### 19.2. Memory Pressure Is a Critical Signal

A machine can use most RAM for file caches and stay fast. Conversely, **sustained memory pressure** with compression/swap activity and rising latency signals trouble even when "free" does not look tiny.

When comparing benchmarks across Windows, Linux, and macOS:

1. Pick the closest metric for the goal.
2. State **definition differences**.
3. Do not mix values in one table as if they were the exact same quantity.
4. Compare **workload, timing, CPU architecture, page size, runtime, and host RAM**.

## 20. Units: Byte, KB, KiB, MB, MiB, GB, GiB

Unit mismatches cause major errors when reading metrics:

| Symbol | Byte count by convention |
| --- | --- |
| 1 B | 1 byte |
| 1 kB | 1,000 bytes |
| 1 KiB | 1,024 bytes |
| 1 MB | 1,000,000 bytes |
| 1 MiB | 1,048,576 bytes |
| 1 GB | 1,000,000,000 bytes |
| 1 GiB | 1,073,741,824 bytes |

**GB differs from GiB.** For instance, a 1,000,000,000-byte limit is about **953.7 MiB**, not 1,024 MiB.

### 20.1. Python Helper for Unit Conversion

```python
def bytes_to_mib(num_bytes: int) -> float:
    if num_bytes < 0:
        raise ValueError("Byte count must be non-negative")
    return num_bytes / (1024 ** 2)


assert bytes_to_mib(1024 * 1024) == 1.0
assert bytes_to_mib(0) == 0.0
assert round(bytes_to_mib(1_000_000_000), 1) == 953.7
```

When reporting metrics from tools:

- Keep **raw values and source units** whenever possible.
- Convert to **bytes** before adding or subtracting.
- Display MiB/GiB or MB/GB with exact symbols.
- Do not compare "MiB from `/proc`" against "MB from another API" while ignoring conversion factors.

### 20.2. Precision and Rounding

A chart displaying `0.1 GiB` can hide tens of MiB of difference. When investigating short spikes or small tasks, store figures **without rounding prematurely**, and note sampling resolution.

## 21. Current, Peak, Delta, and Cumulative Allocations

Four distinct metric types answer different questions:

1. **Current:** how much is held right now?
2. **Peak:** what maximum was reached over an interval or lifetime?
3. **Delta:** what changed between two checkpoints?
4. **Cumulative allocations:** total allocated over time, including already freed regions?

Example:

```text
Time               t0      t1      t2      t3
RSS (MiB)         100     400     160     150
Live heap (MiB)    50     350      60      55

Final RSS        = 150 MiB
Delta RSS t3-t0  =  50 MiB
Peak RSS         = 400 MiB
Final live heap  =  55 MiB
```

You cannot look at **final RSS delta** and claim "the algorithm only needed 50 MiB extra" when at `t1` it **spiked by +300 MiB**. Conversely, cumulative allocations over the whole run can vastly exceed peak if memory is repeatedly allocated and freed.

### 21.1. Coarse Sampling Misses Peaks

Suppose a program allocates a 2 GiB buffer for 80 ms and then frees it. If a dashboard polls **every 15 seconds**, it can easily **miss the spike completely**.

To observe peaks:

- Use high-water marks or peak-recording tools at the appropriate layer.
- Sample faster during controlled tests.
- Track peak allocations directly inside the runtime by object type if needed.
- Distinguish "**observed** peak" from "**true** execution peak".

### 21.2. Peak of What?

**Peak RSS**, **peak heap bytes**, and **cgroup `memory.peak`** can occur at different instants because they measure **different scopes and quantities**. Never substitute one peak for another simply because both contain the word "peak".

## 22. `sys.getsizeof`: Shallow Size of a Python Object

Python's `sys.getsizeof(object)` reports a byte count associated with **the queried object itself** as implemented by the interpreter. In **CPython**, this typically includes the object header, metadata, and memory directly managed via `__sizeof__`, plus GC header overhead where applicable.

```python
import sys

numbers = [10, 20, 30]
shallow_list = sys.getsizeof(numbers)
shallow_first_int = sys.getsizeof(numbers[0])

assert shallow_list > 0
assert shallow_first_int > 0
print("shallow list:", shallow_list, "bytes")
print("first int:", shallow_first_int, "bytes")
```

### 22.1. The Trap of `getsizeof(list)`

A Python `list` stores **references** to elements. Calling `sys.getsizeof(numbers)` does not add up the `int` objects those references point to.

```text
List:
┌───────────┬───────────┬───────────┐
│ ref 0     │ ref 1     │ ref 2     │  <-- list and pointer array
└─────┬─────┴─────┬─────┴─────┬─────┘
      v           v           v
     int 10      int 20      int 30 <-- referenced objects
```

Shallow sizes miss **child objects**. Naively summing recursively risks **double-counting shared objects**.

### 22.2. Shared References Cause Double-Counting Traps

```python
import sys

shared = bytearray(1024)
a = [shared, shared]

assert a[0] is a[1]
assert sys.getsizeof(a) > 0
```

If a "recursive size sum" counts `shared` twice because it sits in two slots, the total does not represent **two distinct physical copies**—both slots point to one object. Object graphs can also contain **cycles** (`a` pointing to `a`), requiring visited-object tracking.

### 22.3. Do Not Treat Shallow Size as RAM Growth From Creating Objects

A newly created object can sit inside an **already-resident pool**, leaving RSS unchanged by `getsizeof`. Conversely, the allocator might grab extra pages or metadata, moving RSS differently from object size. These are **two distinct measurement layers**.

## 23. `tracemalloc`: Measuring Python-Tracked Allocations

`tracemalloc` is Python's standard-library tool for tracking **memory blocks recorded by Python's allocation tracer**, linking them back to the source line that allocated them. It helps determine:

- Which Python code accounts for many live allocations.
- Current and peak traced bytes.
- Differences between before/after task snapshots.

**Limitation:** `tracemalloc` does not measure RSS, VMS, all native library `malloc`s, or GPU VRAM. Native allocations outside Python's tracing hooks fall outside its view.

### 23.1. Measuring Current and Peak Traced Memory

```python
import tracemalloc


def demo_traced_memory() -> None:
    tracemalloc.start()
    try:
        before_current, _ = tracemalloc.get_traced_memory()

        # Bytearrays are kept alive within this scope.
        blocks = [bytearray(1024) for _ in range(5_000)]
        during_current, during_peak = tracemalloc.get_traced_memory()

        assert len(blocks) == 5_000
        assert during_peak >= during_current
        print("Baseline traced:", before_current)
        print("Current traced:", during_current)
        print("Peak traced:", during_peak)

        del blocks
        after_current, after_peak = tracemalloc.get_traced_memory()
        print("After delete current:", after_current)
        print("High water traced:", after_peak)
    finally:
        tracemalloc.stop()


if __name__ == "__main__":
    demo_traced_memory()
```

Do not assert a fixed byte number for this snippet: object overhead, measurement/interpreter allocations, and CPython versions differ. Never assume `after_current` equals `before_current` exactly, because tracing structures, output formatting, and runtime state also allocate.

### 23.2. `reset_peak` to Measure One Phase

On Python versions supporting `tracemalloc.reset_peak()`, you can reset the **traced peak** marker before a phase without discarding active allocation tracking.

```python
import tracemalloc

tracemalloc.start()
try:
    tracemalloc.reset_peak()
    temporary = [bytearray(512) for _ in range(1_000)]
    current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    assert peak_bytes >= current_bytes
    print(current_bytes, peak_bytes)
    del temporary
finally:
    tracemalloc.stop()
```

**Resetting traced peak does not reset kernel peak RSS.** To obtain clean peak RSS per experiment, spawn a **fresh process** per run.

### 23.3. Snapshots to Locate Allocation Sites

```python
import tracemalloc

tracemalloc.start(10)
try:
    before = tracemalloc.take_snapshot()

    kept = [str(i).zfill(20) for i in range(20_000)]

    after = tracemalloc.take_snapshot()
    changes = after.compare_to(before, "lineno")

    for stat in changes[:10]:
        print(stat)

    assert len(kept) == 20_000
finally:
    tracemalloc.stop()
```

`compare_to` reports **deltas in traced blocks by allocation site**, not "RSS byte growth", and does not prove an allocation is a leak.

### 23.4. Start Tracing Early Enough

Enabling `tracemalloc` **after** large objects have already been allocated leaves prior allocations untracked. For whole-lifetime profiling, start tracing **early**, accepting measurement overhead and picking an appropriate frame depth.

## 24. Measuring Python Process Memory With `psutil`

`psutil` is a third-party library for querying system and process info across platforms. It is **not part of Python's standard library**; install it in your environment before running these examples.

```python
# Requires psutil installed in your Python environment.
import os
import psutil

process = psutil.Process(os.getpid())
info = process.memory_info()

print("rss bytes:", info.rss)
print("vms bytes:", info.vms)

try:
    full = process.memory_full_info()
    print("uss bytes:", getattr(full, "uss", None))
    print("pss bytes:", getattr(full, "pss", None))
except (psutil.AccessDenied, NotImplementedError):
    print("Insufficient permissions or unsupported on this platform.")
```

### 24.1. Why `memory_full_info` Can Be Costlier

On Linux, several full-info fields require scanning mapping and sharing stats (such as `smaps`). That can be slower and demand permissions that plain RSS does not.

When monitoring thousands of processes continuously, balance:

- RSS sampling frequency.
- Detailed PSS/USS sampling frequency.
- Collection overhead and permissions.
- Timestamp consistency across samples.

### 24.2. Example RSS Delta With a Baseline

```python
import os
import psutil

process = psutil.Process(os.getpid())
before_rss = process.memory_info().rss

payload = [bytearray(1_024) for _ in range(10_000)]

after_rss = process.memory_info().rss
delta_mib = (after_rss - before_rss) / (1024 ** 2)

print("Before RSS:", before_rss)
print("After RSS:", after_rss)
print("Delta MiB:", delta_mib)
assert len(payload) == 10_000
```

**Never assume delta equals `10,000 * 1,024` bytes.** Allocators, metadata, existing resident headroom, and sampling govern observed values. Measuring after `del payload` likewise **does not guarantee RSS snaps back to baseline**.

### 24.3. Compare the Same Process and Definition

Subtracting RSS of PID A before from PID B after does not represent a delta for one process. If a PID is recycled after exit, monitors should also check **process creation time** to avoid tracking the wrong process.

## 25. `resource.getrusage` and Peak RSS on Unix-Like Systems

Python's standard library includes the `resource` module on Unix-like systems. Its `ru_maxrss` field generally reports the **resident-set high-water mark** for the selected scope.

```python
# Unix-like systems supporting the resource module only.
import resource

usage = resource.getrusage(resource.RUSAGE_SELF)
print("ru_maxrss (OS-dependent unit):", usage.ru_maxrss)
```

**Critical unit warning:** on many Linux systems `ru_maxrss` is reported in **KiB**; on macOS, the underlying API traditionally reports **bytes**. Never write `ru_maxrss / 1024` and claim MiB without verifying your platform.

### 25.1. Peaks Cannot Be Lowered by `gc.collect`

If a process hit 1 GiB RSS earlier, freeing memory afterward will not lower `ru_maxrss`. High-water marks record **historical maxima**, answering **how high it got**, not **how much it holds now**.

### 25.2. Use Separate Processes for Per-Algorithm Peaks

If you measure algorithm A and then B inside **the same process**, B's reported peak can still reflect A if A peaked higher. To get clean peaks:

- Run each experiment in a fresh process, or
- Use tooling able to **reset the peak marker** for the specific metric.

On Linux, reference command:

```bash
/usr/bin/time -v python3 benchmark.py
```

`/usr/bin/time` on many Linux systems reports **Maximum resident set size** in KiB alongside page fault stats. Distinguish `/usr/bin/time` from the shell's built-in `time` keyword, and verify tool version and scope.

## 26. Why `del` and `gc.collect` Do Not Guarantee Lower RSS

In CPython:

1. `del name` **unbinds a name**, not necessarily destroying the object if other references remain.
2. When reference counts hit zero, many objects are freed immediately; objects in reference cycles may await the cycle garbage collector.
3. Freed object memory returns to the **allocator**, which may hold arenas/pools.
4. While pools or virtual regions remain retained by the allocator or unreturned to the OS, RSS can stay unchanged.

### 26.1. Example With Remaining References

```python
values = [bytearray(1024) for _ in range(2_000)]
alias = values

del values

assert len(alias) == 2_000
```

Objects stay alive through `alias`. When callbacks, caches, global dicts, or closures hold similar references, objects survive longer than expected.

### 26.2. Example With No Name Left, Yet Allocator May Retain Pages

```python
import gc

temporary = [bytearray(2048) for _ in range(1_000)]
del temporary
gc.collect()

# Do NOT write:
# assert process_rss() == baseline_rss
#
# RSS depends on allocator/OS behavior, with no such guarantee.
```

`gc.collect()` can reclaim unreachable reference cycles per runtime rules, yet it is **not a command forcing the kernel to return all RSS**. Nor should calling `gc.collect()` repeatedly be treated as a cure-all for leaks.

### 26.3. Object Leaks vs. Native Leaks

If `tracemalloc` grows alongside RSS over repeated cycles, investigate **retained Python objects** first. If RSS climbs while `tracemalloc` stays flat, inspect:

- Native allocations in C/C++ extensions.
- Buffers in image/data-processing libraries.
- Memory-mapped regions and allocator metadata.
- Thread stacks and thread counts.
- Caches, fragmentation, and OS reclaim behavior.

There is **insufficient evidence** to declare "definitely a C++ leak" solely because those two curves diverge.

## 27. Native Libraries and Memory Outside Python Objects

A Python program may invoke C/C++ compute libraries, network buffers, compression codecs, video engines, or embedded databases. A small Python wrapper object can simply **hold a handle to a huge buffer** allocated natively.

### 27.1. Thought Experiment With Numeric Arrays

Suppose an array holds `n = 1,000,000` contiguous 64-bit floats:

```text
Raw data payload =
  n × 8 bytes
  = 8,000,000 bytes
  ≈ 7.63 MiB
```

That is only the idealized **data payload**. Array descriptors, metadata, alignment, scratch buffers, strides, copies, and allocator overhead can make actual footprint larger.

### 27.2. `nbytes` Is Not Always "Private RAM"

Some array libraries expose attributes like `nbytes` indicating logical data size. A **view** can share underlying storage with the original array; summing `nbytes` across views **double-counts**. A file-mapped array can have huge logical `nbytes` mostly non-resident. A GPU library can store buffers in **VRAM outside host process RAM**.

### 27.3. Memory Regions Across Different Runtimes

| Runtime / ecosystem | Regions to consider |
| --- | --- |
| CPython | Object allocations, allocator pools, native extensions, stacks, mmap |
| JVM | Java heap, metaspace, code cache, thread stacks, direct/native memory |
| Node.js / V8 | V8 heap, external/ArrayBuffer memory, native addons, process RSS |
| Web browsers | Multiple processes, renderer, graphics/GPU, network/process caches |
| ML with accelerators | Host RAM, pinned host memory, device VRAM, framework workspaces/caches |

Runtime dashboards showing only "heap used" **never capture the entire process**. When profiling ML workloads or JVM services, know which region actually holds your allocations.

## 28. Memory and Algorithmic Space Complexity

**Space complexity** analyzes how required memory grows as **input size `n` grows**, under a specified computational model. It differs from a single RSS reading on one machine.

### 28.1. Total Space vs. Auxiliary Space

Summing an already-allocated sequence:

```python
def sum_values(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
```

Treating addition and the accumulator as constant-space operations:

- **Input space:** `Θ(n)` for references/input data already held externally.
- **Auxiliary algorithmic space:** `O(1)` for `total` and loop iterator under the unit-cost model.
- **Time:** `O(n)` additions.

This does **not** mean the whole Python interpreter's RSS is `O(1)` in `n`, because the input still lives somewhere and the runtime has overhead. If arbitrary-precision integers grow with `n`, bit-length of `total` also matters in finer-grained models.

### 28.2. Streaming vs. Materializing Intermediate Lists

```python
n = 100_000

eager = [i * i for i in range(n)]
eager_total = sum(eager)

lazy_total = sum(i * i for i in range(n))
assert eager_total == lazy_total
```

Between the two:

- The list comprehension materializes an **`n`-element list**, requiring `Θ(n)` space for the intermediate list.
- Passing a generator expression to `sum` yields elements one by one, typically avoiding the `Θ(n)` intermediate list; auxiliary space matches `O(1)` apart from runtime state and the running sum.

**Yet generators do not magically guarantee `O(1)` space everywhere**: if a caller calls `list(generator)`, or if the generator internally holds a full data tree or cache, space still scales with `n`.

### 28.3. Peak Memory Can Come From Temporaries

```python
def transform(values: list[int]) -> list[int]:
    left = [x * 2 for x in values]
    right = [x + 1 for x in left]
    return right
```

While constructing `right`, `left` is still alive; both lists occupy space concurrently. Once the function returns, `left` is no longer needed (barring other references), yet **peak** memory exceeded post-return usage.

Fusing into a single pass helps:

```python
def transform_once(values: list[int]) -> list[int]:
    return [2 * x + 1 for x in values]
```

Both functions return the same integer results assuming no machine-word overflow; the second avoids building `left`. In Python, arbitrary-precision integers avoid fixed-width overflow, though very large integers grow in bit length.

### 28.4. Forecasting Growth

If a structure takes roughly `c·n + b` bytes for sufficiently large `n` (with `b` as runtime baseline overhead), measuring a few `n` values helps **estimate the slope**. Never use just two data points to claim a proof of complexity:

- Allocators grow in steps and retain pools.
- Page sizes make RSS jump in steps.
- Caches and GC timing shift across runs.
- Different inputs vary in sub-object sizes.

**Proof of `O(n)` comes from algorithm structure; measurements verify assumptions and estimate real-world constants.**

## 29. Designing Reproducible Memory Benchmarks

Memory benchmarks easily mislead if you run code once and screenshot Task Manager. A minimal protocol:

1. **Define the question:** peak RSS? current PSS? traced allocations? container `memory.max`?
2. **Select the target:** specific PID, process group, cgroup, or object graph.
3. **Record environment:** OS/kernel, Python/VM/runtime version, CPU architecture, RAM, cgroup config.
4. **Control inputs:** type, size, distribution, random seed if applicable.
5. **Apply consistent warm-up:** module imports, JIT, caches; document whether warm-up falls inside the peak window.
6. **Take a baseline:** measure prior to the operation using the same method.
7. **Measure during execution:** sample or capture peak across the relevant interval.
8. **Measure afterward:** check retained memory post-task/GC/idle at defined checkpoints.
9. **Repeat runs:** fresh process when independent peaks are needed; multiple trials to observe variance.
10. **Report carefully:** specify metric, unit, scope, current vs. peak, and noise sources.

### 29.1. Recommended Results Table

| Run | Input | Baseline RSS | Peak RSS | Post RSS | Post traced current | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Run A | n=10,000 | 45 MiB | 65 MiB | 52 MiB | 3 MiB | Separate process |
| Run B | n=100,000 | 45 MiB | 145 MiB | 61 MiB | 8 MiB | Separate process |

**All numbers above merely illustrate report formatting, not executed benchmarks.** Traced current and RSS observe different scopes; "Post RSS" alone does not equal live heap.

### 29.2. Noise Sources to Document

- Garbage collection and object reclamation timing.
- Background threads and processes.
- Caches, file mappings, and OS page cache.
- Varying Python, native-library, and allocator versions.
- Overly coarse polling intervals.
- Logging, snapshot capture, and profiler overhead itself allocating memory.
- Permissions limiting PSS/USS or inaccessible pages.
- Container limits, memory pressure, or swap.

### 29.3. Sample Proper Conclusion Statement

> "Under Python 3.x on Linux X, with input `n=100,000` and a fresh process per run, tool Y recorded peak RSS of 145 MiB against a 45 MiB baseline. This is **whole-process peak RSS**, not solely the list's size. Figures do not isolate shared pages/PSS and may differ on other environments."

This states **bounds of inference** cleanly, rather than claiming "the algorithm uses exactly 100 MiB" without backing evidence.

## 30. Trend Analysis: Leaks, Caches, and Working Sets

A helpful time-series pattern runs **identical repeated work cycles**, inspecting post-cycle plateaus:

```text
Cycle:       0   1   2   3   4   5
Post RSS:  100 140 145 146 146 147 MiB

Pattern A: climbs during warm-up, then nears a plateau.

Cycle:       0   1   2   3   4   5
Post RSS:  100 140 180 220 260 300 MiB

Pattern B: grows steadily across identical cycles.
```

Pattern A can fit **cache/allocator warm-up**; Pattern B warrants checking for retained data or accumulating workload state. **An RSS chart alone never proves a leak:** an unbounded cache or legitimately growing dataset can yield similar curves.

### 30.1. Cross-Metric Symptom Correlation

| Concurrent observation | Investigation direction |
| --- | --- |
| Traced allocations rise; USS rises | Python objects/structures holding references |
| Traced allocations flat; USS/RSS rise | Native memory, allocators, mmap/stacks, fragmentation |
| VMS rises; RSS flat | Reserved/mmapped non-resident regions |
| Worker RSS rises after mutating preloaded data | COW broken, private pages growing |
| Cgroup usage rises while process RSS stays flat | Page cache, kernel memory, or other processes |
| Peak spikes then current drops back | Transient spike / temporary allocations |
| Available drops, major faults/swap I/O rise | Host memory pressure, likely impacting latency |

### 30.2. Why Calling `gc.collect()` Is Not a "Fix"

If a large list stays anchored in a global cache, running GC will not break the reference. If an allocator holds onto arenas, GC may free objects while RSS stays elevated. If a native library leaks, Python's GC cannot reach that memory.

Real fixes typically involve:

- Clarifying **who owns the data** and when it becomes obsolete.
- Enforcing **cache bounds**, eviction policies, and batch limits.
- Eliminating redundant copies and streaming where viable.
- Explicitly managing native resource and mapping lifetimes.
- Tuning worker counts and memory limits based on evidence.

## 31. Incident Diagnosis: Picking Metrics by Symptom

### 31.1. "App Got OOM-Killed Yet Heap Profiler Only Showed 100 MiB"

Check step by step:

1. **Process OOM or container OOM?** Was there an OS/cgroup OOM kill or a `MemoryError`?
2. **Which heap metric?** Python traced, JVM heap, V8 heap, or a native profiler?
3. **What was process RSS/USS/PSS** right around the failure?
4. Are there **multiple workers, thread stacks, direct buffers, mmaps, or native allocations**?
5. Does cgroup `memory.current` hold significant **file cache or kernel memory**?
6. Did a short spike slip between dashboard samples?

Never bump memory limits blindly without locating the source. If an unbounded queue or leak caused it, raising limits merely **delays the crash**.

### 31.2. "Deleted the List Yet RSS Didn't Drop"

Ask:

- Do **aliases, global caches, or closures** still hold references?
- Did traced blocks or live object counts actually fall?
- Is the allocator keeping arenas/pools for reuse?
- Is fragmentation pinning pages?
- When the process stays idle or runs new work, how do RSS and USS behave?

Flat RSS alone **never proves the list is still alive**.

### 31.3. "Machine Reports Tiny Free Memory, Yet Service Runs Smoothly"

Check:

- `MemAvailable` or equivalent availability metrics.
- Page cache and kernel reclaim behavior.
- Swap-in/out rates, major faults, memory pressure.
- Response times and allocation errors.

RAM spent on cache can be a **performance benefit**, not an error.

### 31.4. "VMS Is 8 GiB, RSS Is 300 MiB—Is That a Leak?"

Insufficient evidence. Inspect:

- Why were those virtual regions reserved or mapped?
- Are resident pages climbing over time?
- Do new mappings keep appearing?
- Are address-space or commit limits causing allocation failures?

High VMS alone **never implies holding 8 GiB of physical RAM**.

### 31.5. "Sum of Three Workers' RSS Exceeds Container `memory.current`"

Examine **shared/COW pages** and cgroup accounting rules. Summing RSS **double-counts shared mappings**, whereas cgroups account for memory once per its rules. Where available, compare **summed PSS** and `memory.stat` components to understand the gap—without expecting exact equality.

## 32. Memory Pressure and OOM: Look Beyond Raw Byte Counts

**Memory pressure** describes how much applications or the system must **stall or expend extra work to obtain memory**: page reclamation, compression, swapping, or contention. It degrades latency well before any hard limit trips.

### 32.1. PSI on Linux

On Linux kernels supporting **Pressure Stall Information (PSI)**, memory pressure appears in files such as:

```bash
cat /proc/pressure/memory
```

Conceptual output has two lines:

```text
some avg10=... avg60=... avg300=... total=...
full avg10=... avg60=... avg300=... total=...
```

- `some`: percentage of time **at least one** task in scope stalled due to memory pressure.
- `full`: percentage of time **all** active non-idle tasks in scope stalled simultaneously per PSI rules.
- `avg10/avg60/avg300`: moving averages over those time windows.
- `total`: cumulative stall time in the API's reported unit.

These are **not byte counts**, nor "percentage of RAM used". When latency jumps unexpectedly, correlating PSI with memory and swap confirms whether **memory contention is genuinely stalling tasks**.

### 32.2. OOM Kills vs. Allocation Failures

Two distinct events:

1. **Allocation failure / `MemoryError`:** runtime or OS informs the process an allocation cannot be satisfied under current policy/state. Code can still catch or log the error if able to run.
2. **OOM kill:** the kernel or cgroup mechanism terminates a chosen process upon exhausting limits. The app may get **zero chance to run `finally` or write normal error logs**.

`MemoryError` does not always precede an OOM kill. Nor does an OOM kill prove a **memory leak**: a **legitimate memory peak exceeding the limit** causes the exact same kill.

### 32.3. Memory Budgets Need Headroom

A `memory.max = 512 MiB` limit never means "Python lists can allocate 512 MiB". The budget must accommodate:

```text
Memory budget
├── Runtime / interpreter
├── Live data heap
├── Allocator overhead and fragmentation
├── Native libraries and I/O buffers
├── Stacks and sibling processes/workers in cgroup
├── Charged file cache and kernel memory
└── Transient spikes during transformations
```

Size memory limits around **realistic workload cgroup peak**, variance, worker count, and reliability targets—never set limits equal to average heap usage.

## 33. Lab A: Measuring the Same Workload Across Layers

Goal: observe **the same Python workload** through different measurement lenses without forcing numbers to match.

### 33.1. Scenario

Run three stages:

1. **Baseline:** sample process before allocating the large payload.
2. **Allocated:** allocate a buffer collection and keep it alive.
3. **Released:** drop references and sample again.

Log **traced current**, **traced peak**, and **current RSS** (if `psutil` is available). Use a fresh process per run to avoid inherited peaks and allocator state.

### 33.2. Sample Python Script

```python
import gc
import os
import tracemalloc

try:
    import psutil
except ImportError:
    psutil = None


def mib(num_bytes: int) -> float:
    return num_bytes / (1024 ** 2)


def sample(label: str) -> None:
    current, peak = tracemalloc.get_traced_memory()
    if psutil is None:
        rss_text = "N/A (requires psutil)"
    else:
        rss = psutil.Process(os.getpid()).memory_info().rss
        rss_text = f"{mib(rss):.2f} MiB"

    print(
        f"{label:>12}: traced_current={mib(current):.2f} MiB; "
        f"traced_peak={mib(peak):.2f} MiB; "
        f"RSS={rss_text}"
    )


def main() -> None:
    tracemalloc.start()
    try:
        sample("baseline")
        blocks = [bytearray(4 * 1024) for _ in range(2_000)]
        assert len(blocks) == 2_000
        sample("allocated")
        del blocks
        gc.collect()
        sample("released")
    finally:
        tracemalloc.stop()


if __name__ == "__main__":
    main()
```

### 33.3. Interpreting the Output

- `traced_current` tracks blocks currently observed by `tracemalloc`.
- `traced_peak` can stay elevated after `blocks` is deleted.
- RSS exceeds traced current because it includes the whole process's resident pages.
- Post-`del` RSS can stay above baseline due to allocator pools or OS resident state.

**Never assert that RSS increases or drops by an exact byte constant.** Proper experiments repeat runs in **isolated processes** and inspect trends.

### 33.4. Why Measurement Perturbs Results

Profiling, string formatting, instantiating `psutil.Process`, capturing snapshots, or printing all perform work and allocate memory. Reduce noise by:

- Sampling only at necessary checkpoints.
- Reusing identical measurement code across comparisons.
- Repeating trials to assess variance.
- Deferring heavy reporting outside the timed/measured section when supported.

## 34. Lab B: Measuring Algorithmic Auxiliary Space

**Prompt:** Compare two ways to sum squares of integers from `0` to `n-1`:

```python
def eager_sum_squares(n: int) -> int:
    squares = [x * x for x in range(n)]
    return sum(squares)


def streaming_sum_squares(n: int) -> int:
    return sum(x * x for x in range(n))


assert eager_sum_squares(100) == streaming_sum_squares(100)
```

### 34.1. Pre-Measurement Predictions

| Criterion | Eager list | Generator expression |
| --- | --- | --- |
| Dominant iterations | `n` | `n` |
| Intermediate list | `n` elements | None |
| Auxiliary space (unit-cost model) | `O(n)` | `O(1)` |
| Reusability | List keeps intermediate values while referenced | Single-pass generator, no list retained |
| CPython peak RSS | Likely higher for large `n` | Typically avoids the intermediate list |

### 34.2. Caveats When Analyzing

- Both compute a sum and allocate integer objects; large integers scale in bit size with `n`.
- `range(n)` itself does not materialize an `n`-element integer list in Python 3.
- Size of `n` and allocator headroom determine whether RSS deltas clearly separate.
- If `squares` stays referenced afterward, eager live heap remains high; if only the integer returns, the intermediate list vanishes before post-call sampling.
- Post-call sampling only sees **current**; use **peak** measurement during execution.

### 34.3. Extension: Batch/Stream Processing

Suppose a file contains 10 million records. Reading all lines into a list consumes heavy memory. An alternative:

```python
def count_valid_lines(lines) -> int:
    count = 0
    for line in lines:
        if line.strip():
            count += 1
    return count
```

The function stores only a counter, not the whole file. Yet if the caller already passed a **list of 10 million strings**, input memory already exists. True streaming requires passing an **iterator/file stream** yielding line by line.

## 35. Lab C: Identical Total RSS, Different Private Memory Costs

Suppose two groups of processes both sum to 300 MiB total RSS:

**Group A:**

```text
3 processes, each with:
  60 MiB private
  40 MiB shared across all three

RSS per process = 100 MiB
Total RSS = 300 MiB
Ideal total PSS ≈ 220 MiB
```

**Group B:**

```text
3 processes, each with:
  100 MiB private
  no shared pages between them

RSS per process = 100 MiB
Total RSS = 300 MiB
Ideal total PSS = 300 MiB
```

Despite **identical total RSS**, the count of **unique resident pages across the group** differs. That explains why scaling web workers requires more than multiplying single-worker RSS to gauge **marginal memory cost**.

### 35.1. Estimating Marginal Cost of One Worker

If a new worker's libraries/mappings are **already in RAM** and remain shared, host cost rises roughly by new private memory plus kernel/auxiliary overhead—not necessarily full RSS. Yet if the worker **dirties many COW pages** or builds large private caches, cost jumps sharply.

Therefore, measure **deltas at the right application scope** while scaling workers under representative load, combining USS/PSS/cgroup rather than blindly multiplying RSS.

## 36. Exercises and Worked Answers

### Exercise 1 — Metric Definitions

**Prompt:** A process shows VMS = 2 GiB and RSS = 120 MiB. Can we conclude it uses 2 GiB of RAM?

**Answer:** **No.** VMS covers reserved/mapped virtual address space, which may not be resident. RSS of 120 MiB reflects currently resident pages of the process more closely, yet still includes shared pages.

### Exercise 2 — Private and Shared

**Prompt:** A process has 80 MiB private resident and 40 MiB resident shared with one other process. Compute RSS, USS, and PSS in an ideal model.

**Answer:** RSS = 120 MiB, USS = 80 MiB, PSS = 80 + 40/2 = 100 MiB.

### Exercise 3 — Three Workers

**Prompt:** Three workers share exactly 60 MiB of resident libraries; each has 40 MiB private. Compute total RSS and total PSS.

**Answer:** Each worker's RSS = 100 MiB, so total RSS = 300 MiB. Each worker's PSS = 40 + 60/3 = 60 MiB, so total PSS = 180 MiB. Unique resident pages in this model = 3×40 + 60 = 180 MiB.

### Exercise 4 — Do Not Mechanically Add RSS

**Prompt:** Two workers each have 500 MiB RSS. Can we say the application needs 1,000 MiB of distinct RAM?

**Answer:** **No.** The workers may share library pages, file mappings, or COW pages. Check **PSS, USS, cgroup usage**, and process scope before claiming private cost.

### Exercise 5 — PSS Shifts Even When Host RAM Does Not Change

**Prompt:** A 12 KiB page is mapped by three processes. If one process exits and the page remains resident, how does PSS on that page change for the two survivors?

**Answer:** Initially each got 4 KiB; afterward each survivor gets 6 KiB. Combined PSS on the page across the two survivors remains 12 KiB. **Rising per-process PSS does not automatically mean more physical RAM is consumed.**

### Exercise 6 — Peak vs. Current

**Prompt:** Successive RSS samples are 100, 650, 180, and 170 MiB. What are final RSS, observed peak, and end-to-start delta?

**Answer:** Final RSS = 170 MiB; observed peak = 650 MiB; delta = +70 MiB. Never say the task only needed +70 MiB extra when the spike reached +550 MiB.

### Exercise 7 — Overly Coarse Polling

**Prompt:** A dashboard polls every 30 seconds while a program allocates a large buffer for 100 ms and frees it. What can happen?

**Answer:** No poll lands inside the 100 ms window, so the spike **vanishes from the graph**. Use peak/high-water marks or probe at finer intervals/layers.

### Exercise 8 — Size of a List

**Prompt:** `sys.getsizeof(values)` reports 8 KiB. Does that mean all objects referenced by the list sum to just 8 KiB?

**Answer:** **No.** `getsizeof` generally returns **shallow** size, not recursive child sizes. Elements can also share objects, so recursive summing must avoid double-counting.

### Exercise 9 — `del`

**Prompt:** `a = [bytearray(1024)]; b = a; del a`. Are the buffers still alive?

**Answer:** **Yes**, because `b` still references the list holding the buffers. `del a` only removes one name binding. Never expect RSS to drop solely from `del a`.

### Exercise 10 — Flat RSS After GC

**Prompt:** A program frees almost all objects; `tracemalloc` drops yet RSS stays flat. What could explain this?

**Answer:** Allocator pools/arenas kept for reuse, fragmentation, still-resident pages, or unchanged regions of the process. Not proof of a leak. Inspect live objects, USS/PSS, and runtime state.

### Exercise 11 — Traced Allocations vs. Native Memory

**Prompt:** RSS climbs steadily while `tracemalloc.get_traced_memory()` stays nearly flat. Can we be certain there is a C++ leak?

**Answer:** **No.** Native allocations are one candidate, alongside allocator caches, mmaps, thread stacks, fragmentation, file mappings, and more. Break down process memory and use proper native profilers.

### Exercise 12 — Units

**Prompt:** How many bytes are in 1 GiB? Roughly how many MiB equal a 1,000,000,000-byte limit?

**Answer:** 1 GiB = 1,073,741,824 bytes. 1,000,000,000 bytes ≈ 953.7 MiB. Never confuse GiB with GB.

### Exercise 13 — Page Cache

**Prompt:** Linux shows MemFree = 300 MiB, MemAvailable = 5 GiB. Is that enough basis to say the machine is out of RAM?

**Answer:** Not yet. `MemAvailable` estimates RAM available for new workloads without heavy swap, factoring in reclaimable cache. Also check pressure, swap, and allocation demands.

### Exercise 14 — Minor vs. Major Faults

**Prompt:** A region is `mmap`ped and touched for the first time. Can page faults occur even in bug-free code?

**Answer:** **Yes.** Page faults are normal mechanisms for provisioning/mapping pages on demand. Minor faults avoid disk reads; major faults involve storage I/O per tool definitions.

### Exercise 15 — Cgroup Memory

**Prompt:** A container holds one process with 300 MiB RSS, yet `memory.current` reads 460 MiB. Which metric is "wrong"?

**Answer:** Neither is necessarily wrong. Cgroups can charge other processes, file cache, and kernel memory, while RSS covers only that specific process. Inspect `memory.stat`, worker lists, and cgroup scope.

### Exercise 16 — Container OOM While Host Has Free RAM

**Prompt:** The host still has 8 GiB `MemAvailable`, yet a container with a 512 MiB limit gets OOM-killed. Is that contradictory?

**Answer:** No. Containers enforce **their own limits**; exceeding `memory.max` triggers cgroup OOM even when the host still has ample memory.

### Exercise 17 — Dashboard Working Set

**Prompt:** A dashboard computes working set as cgroup usage minus `inactive_file`. Can that be treated as a process's USS?

**Answer:** **No.** That is an approximation derived from cgroup accounting, distinct from a single process's **private resident** memory.

### Exercise 18 — Windows Private Bytes

**Prompt:** A Windows process shows higher Private Bytes than Private Working Set. Is that contradictory?

**Answer:** No. **Private Bytes** reflects private committed virtual memory per Windows rules; **Private Working Set** measures private resident pages, so the two need not match.

### Exercise 19 — Algorithmic Auxiliary Space

**Prompt:** A function receives a prebuilt list of `n` integers, iterates to sum them, and stores only `total`. Is auxiliary space `O(n)` or `O(1)`?

**Answer:** Under a unit-cost arithmetic model, **auxiliary space is `O(1)`**. The input list has its own `Θ(n)` footprint; if arbitrary-precision integer bit-length grows massively, state a bit-complexity model.

### Exercise 20 — Generators vs. Lists

**Prompt:** Why does `sum(x*x for x in range(n))` usually use less auxiliary memory than `sum([x*x for x in range(n)])`?

**Answer:** A generator yields one item on demand, avoiding an `n`-element intermediate list; list comprehension holds all `n` items until `sum` completes. Both still allocate temporary ints and accumulate a sum growing with `n`.

### Exercise 21 — Multiple Processes

**Prompt:** A web server master forks three workers, all showing high RSS at startup. Under write traffic, each worker's USS grows. Explain why.

**Answer:** Initially processes may share pages via **copy-on-write**. As workers mutate data/mappings, private pages are created, raising USS. Audit fork timing, preloading, and allocator behavior.

### Exercise 22 — Peak of a Second Algorithm

**Prompt:** In one process, algorithm A hits 700 MiB peak RSS, then algorithm B peaks at only 400 MiB. Will `ru_maxrss` after B report 400 MiB?

**Answer:** **No.** High-water marks usually track the process lifetime maximum, remaining 700 MiB. Run each in an isolated process or use resettable metric tools.

### Exercise 23 — Cumulative Allocations

**Prompt:** A loop runs 1,000 times, allocating 1 MiB and freeing it before the next iteration. Roughly what are cumulative allocations and peak live data?

**Answer:** Cumulative requested allocations **~1,000 MiB** across iterations, while peak live payload may stay **~1 MiB** if prior iterations are dropped. Excludes runtime and allocator overhead.

### Exercise 24 — Does OOM Always Mean a Leak?

**Prompt:** A legitimate batch job needs 2 GiB cgroup peak yet has a 1 GiB limit, getting OOM-killed consistently. Should we immediately call it a leak?

**Answer:** **No.** It can be a **valid peak exceeding the budget**. Consider streaming/smaller batches, fewer workers, or appropriately raising memory limits; leaks are a separate issue.

### Exercise 25 — Choosing Metrics

**Prompt:** A team wants the incremental RAM cost of adding one more library-sharing worker process. What should they measure?

**Answer:** Measure **cgroup/host delta** under representative load alongside worker **USS/PSS** and RSS; note sharing/COW conditions, warm-up, and process count. Do not simply multiply RSS by worker count.

### Exercise 26 — Diagnosing Rising Python Memory

**Prompt:** Across identical load cycles, RSS climbs by 20 MiB per cycle while `tracemalloc` stays flat. Give at least four lines of investigation.

**Answer:** Native allocations, allocator fragmentation/pools, memory-mapped files, thread stacks, resident file-backed pages, sibling processes in the same cgroup (if looking at container charts), or caches untracked by the tracer. Verify **matching scope** before concluding.

## 37. Memory Measurement and Reporting Checklist

Before reporting "how much RAM the application uses", check:

1. **What is measured?** Object, Python allocations, process, or whole container?
2. **Which metric?** VMS, RSS, USS, PSS, heap current, heap peak, or cgroup usage?
3. **Which unit?** Bytes, KiB, MiB, kB, MB, or GiB?
4. **One PID or many?** Are there workers, subprocesses, and external services?
5. **Shared pages:** Were shared mappings double-counted by summing RSS?
6. **Current vs. peak:** Could brief spikes have slipped between polls?
7. **Baseline:** Was a baseline captured consistently?
8. **Warm-up:** Did runtime/allocator/cache state shift across runs?
9. **Tracemalloc:** Was tracing started prior to the observed phase?
10. **Native memory:** Are native extensions or mmaps outside object profilers?
11. **GC:** Did GC free objects while pages stayed in allocator arenas?
12. **Cgroups:** Are caches, kernel memory, and sibling processes charged?
13. **Container limits:** Were container limits distinguished from host available RAM?
14. **Memory pressure:** Are swap and page faults causing real latency?
15. **OS/tools:** Do column names mean the same thing across platforms?
16. **Representative load:** Does test traffic reflect production workloads?
17. **Metadata:** Are input sizes and runtime versions recorded?
18. **Evidence:** Does the conclusion separate hypotheses from measured proof?
19. **Remediation:** Does the fix address root cause rather than merely raising limits?
20. **Re-verification:** Do post-fix checks use identical conditions and metrics?

### Quick Reference Table

| Term | Key takeaway |
| --- | --- |
| **VMS/VSZ** | Virtual address space attributed to a process |
| **RSS** | Resident pages belonging to a process; includes shared pages |
| **USS** | Private, unshared resident portion per measurement |
| **PSS** | Shared page cost divided proportionally across sharers |
| **Peak RSS** | Maximum recorded resident set, not current usage |
| **`sys.getsizeof`** | Shallow size of an object per runtime implementation |
| **`tracemalloc`** | Allocations tracked by Python tracing hooks, not full RSS |
| **`memory.current`** | Memory charged to a cgroup and its descendants per kernel accounting |
| **`MemAvailable`** | Kernel estimate of RAM available to new workloads |
| **Swap** | Non-resident eligible pages managed via swap backing |
| **Page fault** | Access requiring OS handling to resolve page/mapping state |
| **COW** | Shared pages until written, creating private copies on write |
| **Allocator cache** | Free arenas retained by the runtime for reuse |
| **Fragmentation** | Unusable or unreclaimable gaps due to layout |
| **Memory pressure** | Stalls or reclaim/paging effort driven by memory scarcity |
| **Auxiliary space** | Algorithm working space beyond input under its model |

## 38. Conclusion

**There is no single "memory usage" number** that answers every question. VMS describes **virtual space**, RSS describes **resident process pages**, USS highlights **private resident memory**, and PSS **splits shared memory proportionally**. All differ from bytes reported by `sys.getsizeof`, blocks tracked by `tracemalloc`, a runtime's internal heap footprint, or `memory.current` charged to an entire container.

When measuring, specify **scope, unit, timing, current vs. peak, sharing relationships, and tool overhead**. RSS may stay flat after freeing objects because allocators hold pools; huge VMS may stem from unbacked mappings; summing worker RSS double-counts shared libraries; and container OOMs can occur despite low heap profiler readings because of **native memory, caches, kernel memory, or extra processes**.

Algorithmically, **space complexity** explains how memory scales with input size, while **process/cgroup measurements** verify real environmental bounds. Combining both perspectives with pressure, swap, allocation errors, and load trends lets you separate **leaks, caches, fragmentation, spikes, page sharing, and resource limits**, guiding sound engineering optimizations across operating systems, networks, and databases.
