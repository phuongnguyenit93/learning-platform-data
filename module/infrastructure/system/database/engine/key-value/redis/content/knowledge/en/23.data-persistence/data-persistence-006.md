# Fork, Copy-on-Write, and Memory Requirements During Persistence

Redis is an in-memory data store, yet many applications still need state recovery after a process or server restart. Redis supports **RDB snapshots**, **Append Only File (AOF)**, and combined configurations. To write a copy of data to disk while continuing to serve commands, Redis on Unix-like operating systems typically uses **`fork()`** together with the OS **copy-on-write (COW)** mechanism.

This mechanism offers a major advantage: after `fork()`, the child process initially **does not copy the entire dataset into a separate RAM region**. Parent and child share many physical memory pages until write operations force pages to be copied. However, that **does not mean snapshots are always cheap**, nor does it mean a Redis instance using 8 GiB of RAM only needs an 8 GiB machine to persist safely. When a workload writes data at high speed during a snapshot or AOF rewrite, extra memory from COW, page tables, allocators, buffers, and other processes can push the system against RAM or container limits.

This lesson belongs to the **Data Persistence** chapter of the Redis module, connecting to TTL, AOF/RDB, replication, clustering, Java clients, and performance monitoring. The focus is explaining **fork, COW, memory needs during saves, reading Redis metrics, and choosing safe configurations**; it is not a Redis installation guide or an exhaustive survey of all backup strategies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of the parent process, child process, page tables, and copy-on-write when Redis saves data.
- Sketch the timeline of `BGSAVE` and `BGREWRITEAOF` while the system continues receiving writes.
- Distinguish **fork latency** from **time spent writing the snapshot to disk**.
- Understand why only modified pages are copied, and how page size and Transparent Huge Pages affect this.
- Distinguish `used_memory`, `used_memory_rss`, PSS, child RSS, and actual COW footprint.
- Read `INFO memory`, `INFO persistence`, `INFO stats`, and fields like `latest_fork_usec`, `current_cow_size`, `rdb_last_cow_size`, and `aof_last_cow_size`.
- Build a **RAM headroom** model accounting for dataset size, write churn, save duration, allocator, replication buffers, and container limits.
- Analyze causes of `fork: Cannot allocate memory`, OOM killer events, slow snapshots, and elevated latency.
- Design a quantitative experiment to observe COW on a test Redis without endangering production.
- Propose appropriate backup, capacity, monitoring, and incident-handling policies.

## 2. The Big Picture: Persistence and Memory

Suppose Redis holds a large dataset in RAM. When `BGSAVE` runs:

1. The Redis process serving requests (parent) asks the OS to create a child process via `fork()`.
2. The child sees a consistent memory image close to the fork time.
3. The child sequentially reads that data image and writes a **temporary RDB file**.
4. The parent continues handling `SET`, `HSET`, `INCR`, `XADD`… from clients.
5. When the parent modifies a shared page, the OS creates a **private copy of that page** so the child can keep reading the old image.
6. The child finishes saving, Redis replaces the target RDB via its mechanism, and the child exits; pages held solely for the old image are freed once unreferenced.

```mermaid
flowchart TD
    A["Redis parent: dataset in RAM"] -->|"fork()"| B["Parent continues receiving commands"]
    A -->|"fork()"| C["Child reads snapshot image"]
    B -->|"SET / HSET / INCR"| D["Some pages get written"]
    D -->|"Copy-on-write"| E["Private page for new version"]
    C -->|"Writes data seen at fork"| F["Temporary RDB on disk"]
    F --> G["Completes and replaces target RDB"]
    C --> H["Child exits; frees retained pages"]
```

Key points to note:

- **COW pages reside in RAM** while parent and child need two distinct versions; the RDB file sits on **disk**. These are two separate resource pools.
- The child is not a second Redis serving normal clients; its sole job is generating the persistence artifact.
- The child's data image is anchored near fork time, while new parent commands keep mutating live RAM state.
- A successful fork **does not prove the save finished**: the child can still hit file write errors or run out of resources.
- Although the parent continues serving traffic after fork, **the fork operation itself can briefly stall the command loop**.

## 3. What Is Fork?

In Linux/POSIX, `fork()` creates a child process derived from the parent's state. The child inherits the virtual address space and many process attributes as of fork time, while receiving its own PID, execution thread, and corresponding page tables.

A common misconception is "forking a 20 GiB Redis immediately copies 20 GiB of data in RAM". On Linux with COW, that is **false**.

### 3.1. Virtual Memory vs. Physical Memory

The OS maps a process's **virtual addresses** to **physical memory pages**. Two processes can have identical-looking virtual address spaces pointing to the same physical pages in RAM.

Illustrative example (page size is typically 4 KiB on Linux x86-64, though not on every environment):

```text
Before fork:
  Redis parent:
    virtual 0x1000 -> physical page P1 ("value=100")
    virtual 0x2000 -> physical page P2 ("status=active")

Immediately after fork:
  Redis parent:
    virtual 0x1000 -> P1
    virtual 0x2000 -> P2
  RDB child:
    virtual 0x1000 -> P1
    virtual 0x2000 -> P2

  P1, P2 are shared; no P1-copy or P2-copy exists yet.
```

**Page tables** and process metadata still require dedicated resources. Thus `fork` is never free, even if the parent modifies zero bytes afterward.

### 3.2. When Does the Child Keep the Old Image?

If the parent changes `value=100` to `value=101` after fork:

```text
Before write:
  Parent  -> P1 ("value=100")
  Child   -> P1 ("value=100")

After parent write:
  Parent  -> P1' ("value=101")   # new version
  Child   -> P1  ("value=100")   # old image for writing RDB
```

The OS write-protects shared pages and creates a physical copy when one side writes; this is **copy-on-write**. The child keeps reading pre-change contents, so the snapshot is never "half-old, half-new" despite the parent continuing to serve clients.

### 3.3. Copying Occurs per Page, Not per Redis Key

If a command modifies only 16 bytes inside a shared 4 KiB page, COW typically must split **the entire page**. Conversely, a multi-megabyte key spans many pages; only the specific pages modified need copying.

There is no universal formula like "each `HSET` adds exactly the field's byte size to COW RAM". What matters is the **spatial distribution of modified memory pages**, how the allocator lays out objects, and how long the child lives.

## 4. Fork Latency Differs from Copy-on-Write Growth

Two issues often lumped together as "Redis slows down when saving" have distinct causes.

### 4.1. Latency Right at Fork Time

The OS must create a process, prepare metadata, and copy/configure page tables. With very large datasets, this work can briefly stall the parent from serving requests.

Estimated page table example:

\[
\text{Page count} = \frac{24\ \mathrm{GiB}}{4\ \mathrm{KiB}}
= 6{,}291{,}456\ \text{pages}
\]

If each mapping corresponds to an 8-byte entry in a simplified model:

\[
6{,}291{,}456\times8\ \mathrm{bytes}
=48\ \mathrm{MiB}
\]

**48 MiB** is solely an entry-layer estimate in this example, **not actual total page table RAM**, and cannot predict exact fork duration. Operating systems use multi-level page tables, sparse mappings, shared mappings, and extra structures.

Redis exposes metrics via:

```redis
INFO stats
```

Including:

```text
latest_fork_usec:...
total_forks:...
```

`latest_fork_usec` is the duration of the latest fork in **microseconds**. Convert to milliseconds by dividing by **1,000**, not 1,000,000.

### 4.2. COW Memory Growth While Child Runs

After fork finishes, the parent keeps processing commands at high speed. Writes modifying pages still referenced by the child expand private memory.

If the child needs dozens of seconds to write an RDB, an application mutating broad parts of the dataset in that window can trigger gigabytes of copied pages.

Thus:

- **Fork latency:** cost of initializing the child and page tables, appearing right at start.
- **COW growth:** extra memory from pages written throughout the child's lifetime.
- **I/O duration:** time the child spends creating the file on disk.

All three interact, yet are distinct metrics.

## 5. BGSAVE: Background RDB Snapshots

Command:

```redis
BGSAVE
```

`BGSAVE` asks Redis to start saving an RDB in the background. When accepted, Redis replies early so the parent keeps serving, **which does not mean the file has finished writing**.

### 5.1. Sequence

```mermaid
sequenceDiagram
    participant C as Redis client
    participant P as Redis parent
    participant K as Linux kernel
    participant B as RDB child
    participant D as Disk
    C->>P: BGSAVE
    P->>K: fork()
    K-->>P: Parent continues
    K-->>B: Child gets initial memory image
    P-->>C: Background saving started
    B->>D: Write temp RDB
    C->>P: HSET key field newValue
    P->>K: Write to shared page
    K-->>P: COW new page version
    B->>D: Continue writing old image
    B->>D: Finish and swap target file
    B-->>P: Child exits + status
```

In a normal RDB operation:

1. Redis checks whether a conflicting background save or child task is running.
2. Forks a child and starts writing the snapshot.
3. Child writes to a temporary file, finishes, and safely swaps the active RDB file.
4. Parent tracks child exit status, updating duration, save count, and outcome metrics.

Never assume **two independent BGSAVE jobs** can run concurrently on one Redis process. If an AOF rewrite is active, `BGSAVE` may be rejected; `BGSAVE SCHEDULE` can be used on supported versions to queue it for an appropriate time.

### 5.2. Checking After BGSAVE

```redis
INFO persistence
LASTSAVE
```

Signals:

```text
rdb_bgsave_in_progress:0|1
rdb_last_bgsave_status:ok|err
rdb_last_bgsave_time_sec:<seconds>
rdb_last_save_time:<unix-timestamp>
rdb_last_cow_size:<bytes>
```

**Never mark a backup successful solely from `BGSAVE` returning.** Wait for the background save to complete, verify `ok` status, monitor disk/permission errors, and for critical data test restoring the file elsewhere.

### 5.3. Synchronous SAVE Differs from BGSAVE

`SAVE` also creates an RDB, yet **runs synchronously**, blocking the Redis server from normal client requests during the save; it is not a carefree "skip fork" fix for production.

`BGSAVE` avoids blocking the server for the whole snapshot write, trading off RAM headroom for fork/COW and brief latency at fork time.

## 6. BGREWRITEAOF: AOF Rewrite Also Needs COW Memory

Redis AOF logs data-modifying operations to rebuild the dataset on startup. As logs accumulate redundant commands, Redis can **rewrite** them into a compact representation.

```redis
BGREWRITEAOF
```

The command begins a background AOF rewrite and typically uses a **forked child** via Unix mechanics just like RDB.

### 6.1. Why Does AOF Rewrite Not Equal fsync?

| Mechanism | Meaning | Fork/COW Impact |
| --- | --- | --- |
| **AOF append** | Writes new changes into AOF in normal flow | No fork per `SET` |
| **AOF fsync policy** | Governs when appended data syncs to storage | No fork per fsync |
| **`BGREWRITEAOF`** | Produces compact AOF, dropping obsolete log steps | **Can fork and cause COW** |
| **`BGSAVE`** | Creates RDB snapshot | **Can fork and cause COW** |

An `appendfsync everysec` setting does not mean Redis forks every second. Forking is a distinct event triggered by snapshots/rewrites or similar background jobs.

### 6.2. Redis 7.0+ Uses Multi-Part AOF

Starting with **Redis 7.0**, AOF supports a **multi-part** layout:

- **Base file:** baseline image of data at base creation (can be RDB or AOF format).
- **Incremental AOF:** records subsequent changes.
- **Manifest:** list of files belonging to the active AOF set and their order.

During rewrite, the child writes the new base from the dataset image; the parent keeps serving new commands and writes to incremental AOFs per Redis mechanics. Upon completion, Redis switches to the updated file set/manifest.

Do not assume "the new AOF has fewer bytes so no COW RAM is needed": writing the **base** still requires the child reading the dataset while the parent continues writing.

### 6.3. Distinguish RAM from Disk Space

During an AOF rewrite, account separately for:

- Parent RAM and COW.
- AOF/replication buffers.
- **Disk space for the current AOF, new base, and incremental AOFs**, which can coexist during transition.
- I/O bandwidth and fsync latency.

A machine with ample RAM but low disk can fail rewrite. A machine with free disk yet tight RAM can fail to fork or get OOM-killed. Monitor both.

## 7. Copy-on-Write Scales with Modified Pages, Not Total Commands

Compare workloads on the same Redis:

| Workload While Child Saves | COW Expectation | Explanation |
| --- | --- | --- |
| Mostly `GET`/`HGET` | Usually lower | Few data pages modified, though metadata/runtime memory still exists |
| Many `HSET`s into the same small object group | Depends on page locality/allocator | Only a subset of pages modified; COW need not scale 1:1 with commands |
| Many `SET`s mutating diverse keys across the dataset | Can be very high | Many distinct pages modified while child lives |
| Deleting many keys with allocator memory reuse | Can be high | Deletions/frees/reuse also mutate metadata/pages |
| Slow child save due to sluggish I/O | Often raises COW exposure | Parent gets more time to dirty unsplit pages |

### 7.1. Can One Page Be COWed Multiple Times?

For a single parent/child snapshot pair and an initially shared page, the first write typically creates a private page. Afterward, the parent can keep writing to its private page **without re-copying the original page repeatedly** for that child.

Thus, with one 4 KiB page and many updates to the same few bytes, COW cost is not necessarily `commands × 4 KiB`. However, data/allocators may relocate or allocate new pages; never treat this as a hard cap for every case.

### 7.2. Why Can Key Deletion Workloads Also Increase COW?

`DEL`, `UNLINK`, TTL expirations, and evictions mutate keyspace structures, dictionaries, allocator metadata, or reuse memory blocks. Even though operators think "we're only freeing RAM", the OS sees writes to shared pages and copies them so the child retains the old view.

This explains why **bulk deletes during BGSAVE do not immediately reduce RAM**. On the contrary, they can spike COW before memory returns after the child exits.

### 7.3. COW Depends on Duration, Not Just Throughput

Conceptually:

\[
\text{COW pages}\approx
\#\{\text{pages written at least once while the child is alive}\}
\]

This is a **conceptual model**, not an exact formula guaranteed by Redis. A 5-second snapshot typically accumulates less write churn than a 5-minute snapshot at the same QPS; yet repeated writes hitting the same pages can keep COW relatively lower than a sparse scatter-write workload.

## 8. RSS, PSS, and the "Redis Uses Double RAM" Pitfall

Frequently misunderstood memory terms:

| Metric | Practical Definition | Is It Newly Allocated Physical RAM on Fork? |
| --- | --- | --- |
| **Virtual size / VIRT** | Virtual address space seen by the process | No |
| **RSS** (*Resident Set Size*) | Resident page bytes mapped in a process | **Cannot directly sum** two processes' RSS due to shared pages |
| **PSS** (*Proportional Set Size*) | Splits shared memory proportionally across sharing processes | Closer approximation for per-process cost attribution |
| **USS/private pages** | Private pages not shared with other processes | Better for inspecting newly added private footprint |
| **`used_memory`** | Bytes allocated via Redis allocator | Excludes various RAM/OS overheads |
| **`used_memory_rss`** | OS RSS of the Redis process | Need not equal `used_memory` |
| **`current_cow_size`** | Redis-reported COW while child runs | Reflects only the COW component, not total host RAM |

### 8.1. Why Summing Parent RSS + Child RSS Can Mislead

Suppose pre-fork Redis parent has 8 GiB RSS. Right after fork:

```text
Parent RSS:  ~8 GiB
Child RSS:   ~8 GiB
Sum RSS:     ~16 GiB

Yet many pages point to the exact same shared physical RAM.
Actual new RAM allocated for data copies right after fork may still be tiny.
```

That `16 GiB` sum **does not prove the OS consumed an extra 8 GiB of RAM**. Using OS tools, inspect shared/private/PSS or cgroup memory charges to understand true physical pressure.

Conversely, **do not conclude only 8 GiB RAM is needed**: as the parent later writes many pages, portions become private and memory pressure grows sharply.

### 8.2. COW Is Not Fragmentation

The Redis allocator may hold onto previously allocated pages. After deleting many keys, `used_memory` drops while `used_memory_rss` may stay high because memory hasn't returned to the OS. That is **allocator behavior/fragmentation**, distinct from COW memory created when parent and child hold old/new page versions.

When reading `mem_fragmentation_ratio`, remember it reflects various overheads, not a standalone COW gauge.

## 9. Transparent Huge Pages Can Make COW Expensive

Linux has **Transparent Huge Pages (THP)**, which can use large pages (often 2 MiB in many configs) instead of standard 4 KiB pages to reduce page table management overhead.

For Redis, THP can cause issues on fork:

1. Parent/child start sharing huge pages.
2. Post-fork writes touch scattered regions mapped by THPs.
3. Managing/copying/splitting huge pages incurs **heavy latency and RAM overhead** on some kernels/workloads.

Redis documentation advises **disabling THP for Redis workloads** to avoid post-fork spikes.

### 9.1. Checking Status on Linux

Example in an authorized host shell:

```bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
```

Paths, options, and persistent configuration methods vary across Linux distributions/kernels and containers. Never modify production systems from a lesson example alone; follow host policies and approved configuration management.

### 9.2. When Not to Blame THP

Not every slow fork stems from THP. Fork latency also depends on:

- Mapped memory size / page tables.
- CPU, hypervisor/virtualization, and NUMA.
- Host load, contention, and kernel behavior.
- Memory shortages, swap, and allocator state.

Measure `latest_fork_usec`, OS metrics, and workload together instead of assuming THP is the sole culprit.

## 10. Linux vm.overcommit_memory and Fork Allocation Failures

When Redis calls `fork()`, the kernel checks system **memory commitment** rules. In Linux:

```bash
sysctl vm.overcommit_memory
```

may return:

```text
vm.overcommit_memory = 0
```

General modes:

| Value | Meaning | Potential Impact on Redis |
| --- | --- | --- |
| `0` | Kernel uses heuristic overcommit | Can reject fork when estimating insufficient committed memory |
| `1` | Allows always-overcommit policy | Reduces risk of fork rejection from reservation heuristics |
| `2` | Strict overcommit per commit limit | Can reject fork if exceeding commit limits |

Redis commonly recommends Linux `vm.overcommit_memory=1` for workloads requiring fork persistence. **However, this does not create physical RAM.**

### 10.1. Why Does Overcommit Matter for COW?

Right after fork, many pages remain shared. Theoretically, though, the parent could mutate every page before the child finishes; the kernel might have to allocate huge extra RAM.

Under conservative commit-checking modes, the OS can refuse fork even while **some physical RAM remains free**, accounting for worst-case future allocations. Common error:

```text
Can't save in background: fork: Cannot allocate memory
```

`vm.overcommit_memory=1` prevents fork rejection **purely from commit reservation rules** in many cases, yet if too many pages actually trigger COW during save, the machine can still run out of RAM and invoke the OOM killer.

### 10.2. Configuration Must Follow Operational Processes

Example Linux host admin command (do not run in this lesson):

```bash
sudo sysctl -w vm.overcommit_memory=1
```

This runtime setting is lost on reboot unless persisted per your distribution or host config management. In containers/Kubernetes, sysctl may be a **node-level** setting disallowed inside regular containers.

**Do not alter sysctl in production without authorization and change plans.** Coordinate with ops, measure actual memory, verify limits, and test failovers. If the system genuinely lacks RAM, changing overcommit will not cure resource exhaustion.

### 10.3. Distinguish Fork Failure from Child Save Failure

- **Fork failure:** child never created; snapshot/rewrite never started.
- **Child save failure:** fork succeeded, yet child hit disk, permission, filesystem, I/O, or resource errors mid-write.
- **OOM kill:** kernel/container terminated parent or child due to actual memory pressure.

They require different remedies. One `rdb_last_bgsave_status:err` does not confirm RAM exhaustion; inspect Redis logs, metrics, and host events.

## 11. maxmemory Is Not a Cap on Total Redis RSS

Redis allows configuring:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

`maxmemory` bounds memory counted by Redis for data limits/eviction. It is **not a hard ceiling on total physical memory** consumed by the process, child, memory-mapped pages, and associated buffers.

Additional costs to factor in:

- **COW** of pages modified while the child saves.
- Page tables, kernel metadata, and child private memory.
- Redis allocator/fragmentation and retained post-peak memory.
- Client output buffers, replication backlog/buffers, and AOF buffers.
- Stack, code, libraries, kernel/cgroup memory.
- Other processes/containers sharing the host.

### 11.1. Why Not Set maxmemory Equal to RAM?

Suppose a host/cgroup grants Redis at most 10 GiB RAM. Setting:

```redis
CONFIG SET maxmemory 10gb
```

leaves zero headroom for overhead and COW. When Redis approaches the limit and an RDB save begins, the machine can hit OOM even before Redis breaches its `maxmemory` accounting.

For critical systems, calculate a **memory budget under peak workload** and set `maxmemory` below physical RAM limits by a measured safety margin. There is no universal fixed ratio like "80% always works" for every dataset and write churn profile.

### 11.2. Eviction Does Not Solve Everything

When `maxmemory-policy` permits eviction, Redis can drop keys to reclaim logical space. However:

- Deleting keys while a child still references memory can generate COW.
- Eviction may violate business rules if data must not be dropped.
- Buffers and child memory are not necessarily counted identically to dataset keys for eviction.
- A write can briefly consume memory before accounting and eviction bring the dataset down.

If Redis serves as a persistent store, enabling eviction to "save RAM" needs an explicit data policy. `noeviction` rejects writes at the cap—another failure mode applications must handle.

### 11.3. Fragmentation and Past Peaks

Redis may show `used_memory=5 GiB` while `used_memory_rss=7 GiB` because the allocator hasn't returned memory to the kernel after a peak. Budgeting purely from `used_memory` yields overly optimistic numbers.

For budgets, start from **observed peak RSS**, combined with COW metrics and host/cgroup limits—never logical dataset size alone.

## 12. Calculating a RAM Budget for a Save

A pragmatic operational model:

\[
\begin{aligned}
\text{Approx. RAM required} \approx\;&
\text{Parent baseline resident RAM}\\
&+ \text{Added COW while child runs}\\
&+ \text{page tables / extra child-private overhead}\\
&+ \text{buffers and incremental memory growth}\\
&+ \text{OS, other processes, and safety margin}.
\end{aligned}
\]

This is a **cost-grouping guide**, not a kernel-guaranteed equation. Parent baseline resident RAM and COW must follow consistent accounting; never sum both processes' RSS and **add COW on top again**, which double-counts pages.

### 12.1. Sample Estimation on a 12 GiB Host

Suppose Redis is observed during peak hours:

| Line Item | Planning Assumption |
| --- | ---: |
| Redis parent baseline resident RAM | 6.0 GiB |
| Expected peak COW during BGSAVE under write churn | 1.8 GiB |
| Added child/page-table/temporary overhead | 0.4 GiB |
| Buffer growth and runtime allocations | 0.5 GiB |
| OS and other processes | 0.8 GiB |
| Target safety margin | 1.0 GiB |
| **Total planned budget** | **10.5 GiB** |

If the host truly has **12 GiB usable RAM**, this leaves around **1.5 GiB** beyond budget. However:

- All numbers are **illustrative assumptions**, not Redis benchmarks.
- If actual peak COW hits 3.5 GiB instead of 1.8 GiB, remaining slack shrinks by 1.7 GiB and the plan turns unsafe.
- If Redis runs inside a container capped at **8 GiB**, a 12 GiB host won't save the container from cgroup OOM.
- If page size, THP, allocator, disk latency, or workload changes, re-measure.

Never apply this exact table to production without real environment measurements.

### 12.2. When Writes Touch Nearly the Whole Dataset

Suppose a Redis parent holds ~8 GiB resident memory mostly as dataset, and the child runs long enough for the parent to mutate most initial pages. COW can approach **a large fraction of the dataset**, sharply raising RAM demand.

Redis documentation notes that write-heavy systems during RDB save/AOF rewrite can require **nearly double normal memory**. Treat that as a *planning warning*, **not a mathematical 2× ceiling**: page tables, other processes, buffers, fragmentation, data growth, and overhead can push totals higher.

### 12.3. Peak COW and Memory Limits

With containers/Kubernetes, consider:

```text
Host usable RAM
    └─ Node / OS / multiple workloads
        └─ Pod memory limit
            └─ Redis parent + child + cgroup memory charge
```

The cgroup memory limit often matters more than total host free RAM. Monitor `memory.current`, `memory.max`, or tools matching your **cgroup version and environment**, aligned temporally with Redis `INFO persistence`.

Page cache/file I/O when writing RDB/AOF can also count toward cgroup memory accounting; never inspect only Redis heap and assume the cgroup has ample room.

## 13. Reading INFO memory Without Misdiagnosing

Read commands:

```redis
INFO memory
MEMORY STATS
```

Useful fields:

| Redis Field | Meaning | Interpretation Notes |
| --- | --- | --- |
| `used_memory` | Bytes allocated by Redis allocator | Differs from OS resident memory |
| `used_memory_human` | Human-readable display | Reference only; calculate with bytes |
| `used_memory_rss` | OS RSS of parent process | Not total parent+child RAM accounting |
| `used_memory_peak` | Highest `used_memory` ever recorded | Helpful when RSS stays high post-peak |
| `used_memory_overhead` | Redis structural overhead | Not total OS overhead |
| `mem_fragmentation_ratio` | Ratio of RSS to `used_memory` | Includes overhead, not COW |
| `allocator_frag_ratio` | Allocator fragmentation from active/allocated | Better for analyzing allocator efficiency |
| `allocator_rss_ratio` | Allocator resident/active ratio | Shows allocator pages not yet returned to OS |
| `mem_not_counted_for_evict` | Memory excluded from eviction | Often includes AOF/replication buffers |
| `mem_clients_normal` | Regular client memory | Grows when clients read slowly |
| `mem_aof_buffer` | Memory tied to AOF buffers | Scales with workload and AOF activity |
| `maxmemory` | Configured limit | Not an OS RSS ceiling |

### 13.1. Comparing Three Points in Time (Illustrative)

**Illustrative** figures, not live output:

| Moment | `used_memory` | `used_memory_rss` | `current_cow_size` |
| --- | ---: | ---: | ---: |
| Before BGSAVE | 4.8 GiB | 5.5 GiB | 0 |
| Child saving & parent writing heavily | 5.0 GiB | 5.8 GiB | 1.2 GiB |
| After child exits | 5.0 GiB | 5.8 GiB | 0 |

Mid-save, `current_cow_size=1.2 GiB` is the COW observed by Redis; parent RSS **does not necessarily increase by exactly 1.2 GiB**, since some old-version pages stay held by the child and shared resident pages are accounted per-process by the OS.

**Never add `used_memory_rss` and `current_cow_size` and treat the sum as an exact measure of total host RAM.** It serves as a rough warning gauge, but must be reconciled against cgroup/OS metrics and memory breakdowns to avoid double-counting.

### 13.2. When RSS Is High While used_memory Is Low

A common post-peak observation:

```text
used_memory      = 3.0 GiB
used_memory_rss  = 5.0 GiB
```

Causes can include the allocator retaining logically freed regions, fragmentation, or OS overhead. Never conclude "Redis has 2 GiB of COW" if **no save/rewrite child is running**.

Inspect `allocator_frag_bytes`, `allocator_rss_bytes`, `used_memory_peak`, and host status before deciding to restart or change allocator policies.

## 14. INFO persistence: Measuring COW per Save Run

Command:

```redis
INFO persistence
```

Key fields:

| Field | Meaning |
| --- | --- |
| `rdb_bgsave_in_progress` | RDB snapshot currently running |
| `rdb_last_bgsave_status` | Latest RDB save outcome |
| `rdb_last_bgsave_time_sec` | Duration in seconds of prior RDB save |
| `rdb_current_bgsave_time_sec` | Elapsed time of running RDB save |
| `rdb_last_cow_size` | COW memory of latest RDB save |
| `aof_rewrite_in_progress` | AOF rewrite currently running |
| `aof_last_bgrewrite_status` | Latest AOF rewrite outcome |
| `aof_last_rewrite_time_sec` | Duration in seconds of latest rewrite |
| `aof_current_rewrite_time_sec` | Elapsed time of running rewrite |
| `aof_last_cow_size` | COW memory of latest AOF rewrite |
| `current_cow_size` | COW memory while child is active |
| `current_cow_peak` | Peak COW observed during current child |
| `current_cow_size_age` | Seconds since `current_cow_size` sample updated |
| `current_fork_perc` | Progress percentage of current child task |
| `rdb_changes_since_last_save` | Changes since latest RDB save |
| `aof_last_write_status` | Status of latest AOF write |

Some fields may appear or vary by Redis version and task state; never assume every Redis build returns a fixed list.

### 14.1. Measure latest_fork_usec Too

`latest_fork_usec` and `total_forks` live in `INFO stats`:

```redis
INFO stats
```

Correlate:

- High `latest_fork_usec` → fork causes noticeable latency.
- High `rdb_last_bgsave_time_sec` → snapshot task runs long.
- High `rdb_last_cow_size` → many pages COWed or workload/allocator raises overhead during snapshots.
- High `aof_last_cow_size` → same issue for AOF rewrites.

A save can **fork fast yet incur high COW**, or **fork slowly yet incur low COW**, depending on data and workload.

### 14.2. current_cow_size_age Matters

When reading `current_cow_size`, inspect `current_cow_size_age` to know whether the value is **freshly updated** or stale. If Redis sampling or your scraper interval lags, short peaks between scrapes can be missed.

For long-term monitoring, retain `rdb_last_cow_size`, `aof_last_cow_size`, and fork counts; checking metrics only during quiet periods underestimates peak pressure.

### 14.3. Replication/Modules Can Also Fork

`fork()` is not exclusive to RDB/AOF. Redis can spawn children for certain **replication full synchronizations**, or module tasks requiring fork. `INFO persistence` may also expose `module_fork_in_progress` and `module_fork_last_cow_size` (where supported).

When `latest_fork_usec` rises without manual `BGSAVE`, check replication and module tasks rather than jumping to conclusions about unauthorized saves.

## 15. Observing at OS and Container Levels

Redis metrics show Redis activity, yet OOM investigations require inspecting the OS.

### 15.1. Safe Observation Commands

On a Linux host or container with permissions:

```bash
free -h
vmstat 1
ps -eo pid,ppid,rss,vsz,stat,comm | grep redis
cat /proc/meminfo
```

To inspect a specific process's memory mappings (substitute an authorized `<redis-pid>`):

```bash
cat /proc/<redis-pid>/smaps_rollup
```

Fields **Rss, Pss, Private_Clean, Private_Dirty, Shared_Clean, Shared_Dirty** reveal shared vs. private pages. Note that scanning `smaps`/`smaps_rollup` on huge processes consumes CPU; use sparingly rather than scraping at high frequency without benchmarking.

### 15.2. Inspecting Cgroup v2

If the host runs cgroup v2:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Actual paths vary by container namespace/mount, cgroup version, and orchestrator. `memory.events` shows limit hits or OOM events; correlate with `kubectl describe pod`, node metrics, Docker events, and logs.

### 15.3. OS Memory and Redis RSS Do Not Reconcile by Simple Subtraction

The host also uses RAM for:

- Kernel slab/page tables.
- Page cache during RDB/AOF writes.
- Other containers/processes.
- File mappings, network buffers, filesystems.
- Redis parent, child, and shared pages.

Never treat `MemFree` or subtracted `used_memory_rss` as RAM "available for COW". Linux reclaims page cache dynamically via `MemAvailable`/memory pressure mechanisms; in containers, cgroup limits and memory accounting are often the true bottleneck.

## 16. Why Do Prolonged RDB/AOF Rewrites Spike RAM Easily?

The child needs time to:

1. Traverse dataset state as of fork.
2. Serialize data into RDB or AOF base format.
3. Write to filesystem, potentially facing I/O throttling.
4. Finalize the file and coordinate with parent.

Throughout that span, the parent can mutate many keys. If storage is slow, the child stays alive longer, **widening the COW window**.

### 16.1. Approximate Comparison

Two systems with identical datasets:

| Assumption | System A | System B |
| --- | ---: | ---: |
| RDB save duration | 8 seconds | 90 seconds |
| Redis writes/s | 15,000 | 15,000 |
| Total writes while child runs | 120,000 | 1,350,000 |
| Likelihood of touching many distinct pages | Lower | Usually higher |

You cannot deduce exact COW directly from command counts, yet an over **11×** longer duration greatly expands opportunities to dirty distinct pages.

Potential remedies:

- Increase storage throughput and reduce I/O contention.
- Shrink dataset size or shard across appropriately sized instances.
- Shift save/rewrite schedules away from peak workloads if SLAs permit.
- Reduce unnecessary write churn or reorganize data layouts.
- Provision ample RAM headroom if saves must still occur under peak load.

**Never trade away data protection by blindly disabling persistence.** When altering RDB/AOF frequency, recalculate data loss exposure and recovery times.

### 16.2. Disk I/O May Be the Root Cause, RAM the Symptom

If the child stalls due to slow I/O, measure simultaneously:

- `rdb_current_bgsave_time_sec` / `aof_current_rewrite_time_sec`.
- Disk device IOPS, throughput, and latency.
- Container/VM I/O limits.
- Free space in the save directory.
- Fork duration and frequency.
- Write QPS and mutating command mix.

## 17. Diagnosing Failed BGSAVE or Blocked Writes

A common scenario:

```text
Redis log:
  Can't save in background: fork: Cannot allocate memory

Client:
  MISCONF Redis is configured to save RDB snapshots,
  but it's currently unable to persist to disk...
```

The first error indicates **inability to spawn a child process**. `MISCONF` can appear when Redis is configured to halt writes after RDB save failures (`stop-writes-on-bgsave-error`, depending on state and config).

### 17.1. Incident Triage Workflow

**Step 1 — Identify which task failed.**

```redis
INFO persistence
INFO memory
INFO stats
```

Inspect `rdb_last_bgsave_status`, `aof_last_bgrewrite_status`, `aof_last_write_status`, `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `latest_fork_usec`.

**Step 2 — Inspect Redis logs, kernel logs, and container events.**

- `fork: Cannot allocate memory` points to memory/commit limits.
- `Permission denied` opening temp files points to directory permissions.
- `No space left on device` points to a full filesystem.
- `OOMKilled` indicates host/cgroup exhausted memory in practice.
- I/O errors relate to disk, filesystem, or quotas.

**Step 3 — Check resources.**

- Cgroup and host RAM limit/usage/pressure.
- `vm.overcommit_memory` and THP.
- Free disk, inodes, write permissions, I/O latency.
- Write rate and COW from prior saves.
- RSS/fragmentation and active background children.

**Step 4 — Remediate by root cause.**

| Cause | Remediation Direction to Consider |
| --- | --- |
| Fork rejected by overcommit heuristic | Review `vm.overcommit_memory`, system permissions, and headroom |
| Genuine RAM exhaustion/cgroup OOM | Raise RAM/limits, shrink dataset, curb churn, shorten save duration |
| THP causing post-fork spikes | Review/adjust THP policy per ops guidance |
| Disk full | Inspect save path, free/expand storage per procedure |
| Permission denied | Fix directory ownership and permissions per least privilege |
| Slow AOF rewrite | Inspect I/O, rewrite frequency, AOF/dataset size |
| RDB save failed | Inspect logs and run controlled `BGSAVE` after root-cause fix |

### 17.2. Do Not Put Out Fires by Turning Off Persistence Errors

Redis has `stop-writes-on-bgsave-error`. Setting it to `no` lets applications keep writing while RDB saves fail, **but removes a critical safety alert**: the system continues processing data without new persisted saves.

Never automatically prescribe:

```redis
CONFIG SET stop-writes-on-bgsave-error no
```

as a blanket fix for every `MISCONF` error. In real operations, only the durability owners approve that trade-off after verifying RDB/AOF/backups and acceptable data loss.

### 17.3. Fork Succeeds, Then Child Gets OOM-Killed

This case **differs** from fork failure:

1. Redis forks cleanly; child begins writing file.
2. Parent mutates many pages, raising COW.
3. Memory charge hits cgroup limit; kernel kills a process.
4. BGSAVE/rewrite fails to finish or main Redis stops.

If you check only for fork errors afterward, you may miss the root cause of the OOM. Retain metrics from **right before child or parent termination**, alongside cgroup OOM events.

## 18. RDB Save and AOF Rewrite Can Contend for Scheduling

Redis avoids running conflicting persistence child jobs simultaneously on one server. For example, while AOF rewrite runs:

```redis
BGSAVE
```

may return an error because Redis rejects a concurrent RDB background save at that moment.

Where appropriate for your Redis version, consider:

```redis
BGSAVE SCHEDULE
```

to queue saving for the next available slot rather than running alongside an active rewrite. `SCHEDULE` **does not guarantee saving completed when the reply returns**.

### 18.1. Why Schedule Saves by Time Window?

A write-heavy peak system might show:

```text
08:00 - peak writes 80k/s
08:05 - BGSAVE starts
08:06 - COW surges
08:07 - Child writing RDB, storage throttled
08:08 - Cgroup OOM
```

If business rules allow:

- Shift scheduled snapshots/rewrites to off-peak windows.
- Improve file write speed and provision sufficient disk throughput.
- Offload backups to a suitable replica when architecture allows, verifying consistency and replication lag.
- Provision extra RAM headroom for emergency peak-hour saves.

**Avoid cutting backup frequency without evaluating RPO (Recovery Point Objective).** If RDB is the sole recovery path, sparser snapshots widen the potential data loss window.

### 18.2. Does Running Snapshots on a Replica Eliminate Cost?

A replica can handle snapshot/backup tasks to shield the primary. However:

- The replica **still requires fork/COW** locally to save.
- Replication traffic keeps mutating replica data, also generating COW.
- Replica lag changes which data appears in the snapshot.
- Failover and disk/backup policies must still be tested.

Offloading snapshots to a replica **relocates the cost**, rather than erasing COW overhead.

## 19. Verification Experiment: Read-Heavy vs. Write-Heavy

Experiment goal: demonstrate that **COW tracks pages modified while the child saves**, not merely dataset size. Run strictly on an **isolated test Redis**; never inject synthetic load onto production.

### 19.1. Setup

Requirements:

- Redis with RDB snapshots enabled and `BGSAVE` permission.
- Test host/container with ample RAM and disk, monitored via RAM/cgroup metrics to prevent OOM.
- Test dataset large relative to page size yet much smaller than RAM limits.
- Optional load generator (Java test app or rate-limited `redis-benchmark`); **need not be run inside this lesson**.

Check baseline:

```redis
INFO memory
INFO persistence
INFO stats
CONFIG GET save
CONFIG GET appendonly
```

Record `used_memory`, `used_memory_rss`, `latest_fork_usec`, and latest save outcome. Ensure no other backup/rewrite runs concurrently during tests.

### 19.2. Run A — Mostly Reads

1. Populate a test dataset with tens or hundreds of thousands of keys sized safely within resources.
2. Wait for load to settle.
3. Run heavy `GET`/`HGET` across keys.
4. Invoke `BGSAVE` from an admin connection.
5. While child runs, monitor `INFO persistence` and OS memory.
6. Upon completion, record `rdb_last_cow_size` and `rdb_last_bgsave_time_sec`.

**Hypothesis:** with few dataset writes, COW stays relatively low compared to a large dataset. Still, Redis has metadata and internal activity, so COW need not equal **0**.

### 19.3. Run B — Scattered Writes

1. Reinitialize a comparable test dataset safely sized.
2. Have clients randomly update many distinct keys.
3. Start `BGSAVE` while writes are running.
4. Record `current_cow_size`, `current_cow_peak`, `rdb_last_cow_size`, and memory limits.
5. Stop load before nearing safety ceilings; never intentionally cause OOM just to "make the experiment clearer".

**Hypothesis:** if write churn touches many distinct shared pages, peak COW can far exceed Run A.

### 19.4. Run C — Concentrated Writes on Few Keys

1. Prepare a similarly sized dataset.
2. Repeatedly update only a handful of keys with suitable commands.
3. Run `BGSAVE` and measure COW.

**Hypothesis:** write command counts may be high while split page counts stay lower if edits stay confined to already-split pages. Measure to confirm; never assume updating one key always touches strictly one page.

### 19.5. Result Collection Sheet

| Metric | Read-Heavy | Scattered Writes | Concentrated Writes |
| --- | --- | --- | --- |
| Dataset/`used_memory` before BGSAVE | … | … | … |
| Parent RSS before BGSAVE | … | … | … |
| Writes/s during child run | … | … | … |
| `latest_fork_usec` | … | … | … |
| `rdb_last_bgsave_time_sec` | … | … | … |
| `rdb_last_cow_size` | … | … | … |
| Peak `memory.current`/cgroup | … | … | … |
| Client P99 latency | … | … | … |

**Note:** this is an **experiment worksheet**; ellipses mark where learners record measured values, not pre-measured data. Never fabricate benchmark numbers.

### 19.6. Do Not Divide COW Simply by Write Count

For example, `rdb_last_cow_size / total_commands` does not yield a stable "COW bytes per command". COW results from **distinct modified pages**, page locality, allocator behavior, THP, child lifetime, and kernel dynamics.

For useful production forecasting, run representative workloads and record peak COW across multiple saves, especially with multi-tenant/multi-service writes.

## 20. Java: Application-Side Persistence Observability

Java systems usually only need to query Redis metrics for dashboards, **never spawning children or calling BGSAVE per request**.

Simple **Jedis** example reading `INFO` from a local/test Redis:

```java
import redis.clients.jedis.Jedis;

public final class RedisPersistenceProbe {

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String memory = jedis.info("memory");
            String persistence = jedis.info("persistence");
            String stats = jedis.info("stats");

            System.out.println("INFO memory:");
            System.out.println(memory);

            System.out.println("INFO persistence:");
            System.out.println(persistence);

            System.out.println("INFO stats:");
            System.out.println(stats);
        }
    }
}
```

This snippet simply prints output for illustration. In production:

- Connect using proper TLS/auth/ACL configuration.
- Do not dump full `INFO` output to logs continuously; parse the exact fields needed.
- Monitor `latest_fork_usec` alongside `current_cow_peak` and save status.
- Distinguish bytes, GiB/MiB, and microseconds when displaying metrics.
- Never run `BGSAVE` automatically on JVM startup or per API call.

### 20.1. Safe INFO Parsing

`INFO` replies consist of `key:value` lines, comments, and potentially new fields per Redis version:

```text
# Persistence
rdb_bgsave_in_progress:1
current_cow_size:12345678
...
```

A parser should:

1. Skip blank lines and `#` comments.
2. Split on the first `:` into key and value.
3. Never assume every field is always present.
4. Handle string values like `ok`/`err` separately from numeric ones.
5. Raise a dedicated warning when critical metrics are missing rather than silently converting to `0`.

### 20.2. Alerts Smarter Than Hard Static Thresholds

Example monitoring policy (illustrative, not Redis defaults):

```text
Warning:
  current_cow_peak exceeds 50% of measured and provisioned headroom

Critical:
  memory.current + predicted_remaining_COW
  approaches memory.max while rdb_bgsave_in_progress=1

Incident:
  rdb_last_bgsave_status=err
  or OOM kill while child was running
```

`predicted_remaining_COW` is an **organization-specific model estimate** built from churn history and remaining duration, not a Redis-provided field. Never trigger immediate service shutdowns from unbenchmarked formulas.

## 21. Design Scenario: 8 GiB Redis Inside a 10 GiB Container

A service uses Redis as a product data cache:

```text
Container memory limit:     10 GiB
Typical Redis parent RSS:    7 GiB
Peak hour write rate:       50k commands/s
RDB BGSAVE duration:        60-120 seconds
Observed RDB COW peak:       2.5 GiB
Naive remaining margin:     10 - 7 - 2.5 = 0.5 GiB
```

That `0.5 GiB` **excludes** child/page-table overhead, AOF/replication buffers, fresh memory growth, page cache, kernel charges, and safety margins. Hence this system risks OOM when RDB save runs during peak writes, even if `maxmemory` sits below 10 GiB.

### 21.1. Improvement Options

| Solution | Benefit | Trade-Off |
| --- | --- | --- |
| Raise cgroup memory limit if host has RAM | Direct headroom increase | Higher resource cost |
| Lower `maxmemory` and peak dataset | Lowers baseline RSS | May reduce cache hit rate or hit `noeviction` |
| Optimize I/O to shorten child duration | Shrinks COW window | Storage cost; still needs margin |
| Reschedule saves/rewrites | Avoids peak writes | Must assess RPO/durability |
| Optimize write churn | Fewer dirty pages | May require redesigning cache/updates |
| Back up from an eligible replica | Offloads cost from primary | Replica still consumes RAM, may have lag |
| Improve COW and cgroup observability | Early risk detection | Does not itself add RAM |

### 21.2. Insufficient Approaches

- **Setting only `vm.overcommit_memory=1`:** stops heuristic fork rejections, adds no physical RAM.
- **Only raising `maxmemory`:** can worsen OOM risk.
- **Looking only at `used_memory`:** ignores RSS, COW, and child overhead.
- **Switching `BGSAVE` to `SAVE`:** stalls Redis client traffic during snapshot writes.
- **Simply disabling RDB/AOF:** sacrifices required data recoverability.
- **Only adding CPU:** if disk I/O or cgroup memory is the bottleneck, CPU alone won't solve it.

## 22. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "Fork immediately copies 100% of dataset." | Parent/child initially share pages via COW |
| "Since it doesn't copy everything, no free RAM is needed." | Writes while child runs can create extensive private pages |
| "BGSAVE runs in background so it has zero latency." | `fork()` can cause a pause; disk and COW still consume resources |
| "COW grows by field bytes written." | COW operates per **modified page**, shaped by allocator and layout |
| "Parent RSS + child RSS equals actual RAM used." | Both RSS values double-count shared pages; inspect PSS/private/cgroup |
| "`used_memory` equals RSS." | Redis allocator memory differs from OS resident memory |
| "`maxmemory` guarantees no OOM." | COW, buffers, child, and OS overhead can exceed budget |
| "AOF everysec forks every second." | Fsync/appending differs from `BGREWRITEAOF` |
| "RDB fails only from low RAM." | Can stem from fork, disk, filesystem, permissions, I/O |
| "`vm.overcommit_memory=1` doubles available RAM." | Only changes commit heuristic, adds no RAM |
| "THP always makes Redis faster." | THP can trigger post-fork latency/RAM spikes with COW |
| "Deleting keys during save frees memory immediately." | Deletions can also increase COW; allocator may retain RSS |
| "BGSAVE returning OK means backup is ready." | Wait for child completion status and test restore |
| "Disabling persistence is a harmless performance fix." | Removes recoverability and widens RPO |
| "Moving snapshots to a replica removes cost." | Replicas also fork/COW and can lag |

## 23. Practice Exercises and Review Questions

### Exercise 1 — Child Role

**Question:** After `BGSAVE`, why can the parent keep receiving `SET` while the child writes a consistent snapshot?

**Answer:** The child retains a memory image as of fork time. When the parent modifies shared pages, OS COW keeps old contents visible to the child.

### Exercise 2 — Memory Immediately After Fork

Redis parent has 6 GiB RSS. Right after fork, child also shows ~6 GiB RSS. Can you conclude Redis immediately consumed an extra 6 GiB of physical RAM?

**Answer:** No. Both processes' RSS double-count shared pages; inspect private pages/PSS/cgroup.

### Exercise 3 — Page-Level COW

A command edits 8 bytes inside a 4 KiB page shared by parent and child. Is the COW cost 8 bytes or a full page?

**Answer:** Typically a full 4 KiB **page** split, not 8 bytes, to preserve both versions.

### Exercise 4 — Fork Duration

`latest_fork_usec:35000` equals how many milliseconds?

**Answer:** `35 ms` because 35,000 microseconds / 1,000 = 35 ms.

### Exercise 5 — AOF

Does `appendfsync everysec` make Redis fork every second to write AOF?

**Answer:** No. Fsync/appending differs from background AOF rewrite; `BGREWRITEAOF` is what forks a child.

### Exercise 6 — Peak COW

Two environments have identical 5 GiB datasets, yet environment B runs far more scattered writes during save. Why can B's COW be higher?

**Answer:** B is likelier to modify more distinct shared pages while the child lives, forcing more copies.

### Exercise 7 — Slow Disk

BGSAVE duration rises from 15 to 120 seconds and COW increases despite constant write QPS. Reasonable hypothesis?

**Answer:** Slow storage keeps the child alive longer, giving the parent more time to dirty pages. Measure disk latency and write churn.

### Exercise 8 — Overcommit

`fork: Cannot allocate memory` happens while host still has some free RAM and `vm.overcommit_memory=0`. Should you inspect the overcommit setting?

**Answer:** Yes. However, if physical RAM still runs short for COW afterward, Redis can get OOM-killed; proper sizing is still essential.

### Exercise 9 — Container Limit

Host has 64 GiB RAM, yet Redis container is capped at 8 GiB. Why can Redis OOM even with 30 GiB free on the host?

**Answer:** Cgroups account for and enforce container resource limits; parent/child memory plus buffers can hit the 8 GiB cap.

### Exercise 10 — Choosing Metrics

You need the latest fork latency and latest RDB COW size. Which fields should you check?

**Answer:** `latest_fork_usec` in `INFO stats` and `rdb_last_cow_size` in `INFO persistence`.

### Exercise 11 — RSS vs. Used Memory

`used_memory=3 GiB`, `used_memory_rss=5 GiB`, with no save child running. Can you conclude COW is 2 GiB?

**Answer:** No. Likely allocator fragmentation, retained post-peak memory, or OS overhead; check allocator metrics and fork state.

### Exercise 12 — Is BGSAVE Done?

`BGSAVE` was accepted, yet `rdb_bgsave_in_progress=1`. Can you mark "snapshot completed"?

**Answer:** Not yet. Wait until the job finishes and verify `rdb_last_bgsave_status=ok`, save timestamp, and backup integrity.

### Exercise 13 — RDB Failure

Redis reports an RDB write error due to disk full. Is the right fix raising `vm.overcommit_memory` or checking the filesystem?

**Answer:** Check filesystem/storage, quotas, permissions, and free space first; overcommit does not fix a full disk.

### Exercise 14 — SAVE vs. BGSAVE

What is the trade-off when replacing `BGSAVE` with `SAVE`?

**Answer:** `SAVE` avoids background fork overhead, yet blocks all clients throughout the save; never swap in production just to dodge COW RAM without evaluating SLAs.

### Exercise 15 — Headroom Calculation

Assume parent RSS 7 GiB, expected peak COW 2 GiB, added overhead/buffers 0.5 GiB, OS and safety margin 1 GiB. Roughly how much planned RAM is needed minimum?

**Answer:** Around `10.5 GiB` using the additive budget model. Inside a 10 GiB container, this lacks sufficient headroom.

### Exercise 16 — Avoiding Double-Counting

Why shouldn't you sum `parent RSS + child RSS + current_cow_size` as "actual RAM used by Redis"?

**Answer:** Parent/child RSS both count shared pages, and COW is already reflected in private pages counted by RSS. Summing all three can heavily double-count.

## 24. Operational Checklist When Persistence Is Enabled

- [ ] Defined RDB/AOF policies and **RPO/RTO** meeting business needs.
- [ ] Understood `BGSAVE` and `BGREWRITEAOF` can spawn child processes via fork/COW on Unix.
- [ ] Separated fork latency cost from child duration and COW memory.
- [ ] Accounted for parent RSS and peaks, not just `used_memory`/`maxmemory`.
- [ ] Measured `rdb_last_cow_size` and `aof_last_cow_size` during peak hours and slow-disk conditions.
- [ ] Provisioned RAM headroom for COW, page tables, buffers, cgroup accounting, and co-located processes.
- [ ] Checked `vm.overcommit_memory`, THP, and host configuration permissions.
- [ ] Understood overcommit does not add real RAM and does not prevent OOM.
- [ ] Configured `maxmemory` below physical/cgroup limits per measured budget.
- [ ] Accounted for Redis allocator/fragmentation, `used_memory_rss`, and memory peaks.
- [ ] Ensured disk throughput and free space cover RDB/AOF temporary files.
- [ ] Monitored `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, save/rewrite outcomes, and durations.
- [ ] Collected `latest_fork_usec`, client latency, and cgroup OOM metrics.
- [ ] Never used `parent RSS + child RSS` directly as a physical memory total.
- [ ] Verified behavior when multiple background tasks conflict or must queue.
- [ ] Prepared runbooks for fork failures, disk full, `MISCONF`, OOM kills, and replication lag.
- [ ] Never blindly disabled `stop-writes-on-bgsave-error` or persistence just to silence alerts.
- [ ] Tested saves under representative read-heavy/write-heavy loads rather than idle benchmarks.
- [ ] Restricted `BGSAVE`/`BGREWRITEAOF` and config changes via ACLs/admin workflows.
- [ ] Tested **restoring** RDB/AOF in an isolated environment instead of trusting `ok` status alone.
- [ ] Evaluated per-node headroom and backup strategies for Redis Cluster and replicas.
- [ ] Documented acceptable data loss bounds, including when backups/replication fail.

**Key takeaway:** Redis uses `fork()` to spawn a child for saving RDB or rewriting AOF while the parent keeps serving requests. **Copy-on-write** avoids copying the entire dataset at fork time, yet **does not eliminate spare RAM requirements**: pages modified by the parent while the child reads the snapshot must be retained as separate versions. In operations, jointly monitor **RSS, peak COW, fork latency, save duration, disk I/O, and cgroup limits**. `maxmemory`, overcommit, and background execution cannot replace capacity planning, reliability monitoring, and restore drills.

## References

- [Redis — Persistence: RDB snapshots, AOF rewrite, copy-on-write, and multi-part AOF](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — BGSAVE: background saving and SCHEDULE option](https://redis.io/docs/latest/commands/bgsave/)
- [Redis — BGREWRITEAOF: background log rewrite](https://redis.io/docs/latest/commands/bgrewriteaof/)
- [Redis — INFO: memory, persistence, stats, and COW fields](https://redis.io/docs/latest/commands/info/)
- [Redis — MEMORY STATS: allocator, fragmentation, and overhead](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis — Diagnosing latency: fork and Transparent Huge Pages](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis — Memory optimization: RSS, allocator, and maxmemory](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
- [Redis — Administration: RAM headroom during BGSAVE/AOF rewrite](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/)
- [Redis — FAQ: fork Cannot allocate memory and overcommit](https://redis.io/docs/latest/develop/get-started/faq/)
- [Redis — MISCONF: diagnosing RDB/AOF errors](https://redis.io/docs/latest/develop/reference/errors/common/misconf/)
