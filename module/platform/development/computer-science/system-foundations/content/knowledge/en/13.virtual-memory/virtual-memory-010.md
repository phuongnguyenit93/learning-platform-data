# Page Replacement Policies, Working Sets, and Thrashing

Virtual memory lets each process work with a large, independent address space, while the operating system keeps only a portion of a process's pages in RAM at any given moment. When a process accesses a page not currently in RAM, the CPU raises a page fault for the operating system to handle. If RAM has a free page frame, the operating system can load the needed page into that frame. When no free frames remain, the operating system must choose an existing page in RAM to reclaim. The decision of which page to evict is called **page replacement**.

Page replacement policies directly affect page fault counts, storage I/O volume, and how long processes must wait. If the operating system allocates too few frames to active processes, pages that were just reclaimed can quickly be accessed again. The system then continually loads and evicts pages, spending most of its time paging instead of doing useful work. This phenomenon is called **thrashing**.

To understand and control this problem, three ideas must be connected: the replacement algorithm choosing victim pages, the working set describing actively used pages, and mechanisms adjusting frame allocations to prevent thrashing.

## 1. When is page replacement needed?

In demand paging systems, pages are loaded into RAM only when accessed or when the operating system proactively preloads them. On a reference to a page absent from RAM, the CPU raises a page fault. The page fault handler identifies the cause, checks address validity, locates the page contents on storage or creates a new page, and updates memory mappings so the faulting instruction can resume.

If no free page frames exist, the operating system must select an occupied frame as a victim frame. The general process is:

1. Identify the accessed page and verify the reference is valid.
2. Select a reclaimable page frame according to the replacement policy.
3. If the victim page has been modified, write back contents that must be preserved to appropriate storage.
4. Update page tables and related structures to remove the old mapping.
5. Load or create the requested page into the newly freed frame.
6. Update mappings, access permissions, and required state, then resume instruction execution.

A clean page that has not been modified since being loaded can be dropped from RAM without writing back contents. A modified dirty page must be saved before the frame is reused. Therefore, replacement cost depends on page state and page source, not only on the victim-selection algorithm.

Not every page fault requires reading from swap. A fault can be resolved by mapping a page already in the page cache, allocating a zero-filled page, handling copy-on-write, or loading data from a file. Page faults that wait on storage I/O carry higher costs. Thrashing happens when the system continually incurs costly page faults and swaps pages to the point that processes stop making effective progress.

## 2. Common page replacement policies

A page replacement algorithm is typically evaluated by the number of page faults it generates on a reference string and the overhead of tracking page usage. Algorithms cannot be evaluated separately from workloads: a policy suited to an access stream with strong locality may behave poorly on a sequential scan through a large dataset.

### 2.1. FIFO — First In, First Out

FIFO picks the page loaded into RAM earliest as the victim. An operating system can implement it with a queue: newly loaded pages enter the tail, and the head page is chosen when replacement is needed.

For instance, if pages are loaded in order A, B, C and the system needs a new frame, FIFO evicts A regardless of whether the process just accessed A. The algorithm is simple with minimal tracking overhead, yet load time does not reflect current usefulness. A page loaded long ago that is still accessed frequently can be evicted.

FIFO can also exhibit **Belady's anomaly**: on certain reference strings, increasing the number of page frames actually increases the number of page faults. This demonstrates that more frames do not guarantee FIFO always performs better.

### 2.2. OPT — Optimal Page Replacement

OPT replaces the page whose next access lies farthest in the future. If a page will never be accessed again, it can be chosen right away.

OPT produces the lowest possible page fault count for a known reference string and fixed frame count. However, the operating system cannot accurately know every future reference of a process, so OPT mainly serves as a theoretical benchmark to compare other algorithms. In simulations, we can look ahead in the reference string to compute OPT results.

### 2.3. LRU — Least Recently Used

LRU replaces the page that has gone unused for the longest time. The idea rests on temporal locality: a page used recently tends to be used again in the near future.

Implementing exact LRU requires tracking access timestamps or maintaining a recency ordering of pages. Updating metadata on every memory access can be expensive, especially when many cores access memory concurrently. Consequently, operating systems and hardware usually use LRU approximations rather than tracking every reference exactly.

LRU satisfies the stack property, so it does not suffer from Belady's anomaly. When frame count increases, the set of pages kept by LRU with more frames contains the set kept with fewer frames at the same point in the reference string.

### 2.4. Clock and Second Chance

Clock is a common approximation of LRU. Page frames are arranged conceptually in a circle with a hand pointing to a candidate frame. Each page has a reference bit (often denoted R):

- When a page is accessed, hardware or the operating system sets R = 1.
- When replacement is needed, the hand inspects the current page.
- If R = 0, the page is a replacement candidate.
- If R = 1, the algorithm sets R = 0, skips that page, and advances the hand to the next frame to give the page a second chance.

The hand continues scanning until it finds a page with R = 0. This avoids strictly sorting all pages by access time while still favoring retention of recently used pages.

A variant also considers the dirty bit (M). The algorithm can prefer pages that are neither recently referenced nor dirty, because reclaiming a clean page usually costs less than writing out a dirty page. Still, real policies must also weigh the likelihood of re-access and writeback costs.

### 2.5. Quick comparison

| Policy | How victim is chosen | Advantages | Limitations |
|---|---|---|---|
| FIFO | Earliest loaded page | Simple, minimal tracking overhead | May evict heavily used pages; Belady's anomaly |
| OPT | Page used farthest in the future | Theoretical baseline with minimum page faults | Future unknown in real systems |
| LRU | Page unused for longest time | Exploits temporal locality; no Belady's anomaly | Exact tracking can be costly |
| Clock / Second Chance | Circular scan preferring R = 0 | Practical efficiency, easy LRU approximation | Does not capture exact access order; depends on scan behavior |

No single policy is always best for every workload. Systems must consider page fault counts, page read/write I/O costs, memory for tracking metadata, fairness across processes, and stability under changing loads.

## 3. Frame allocation and replacement scope

The replacement algorithm decides which page is reclaimed when a frame is needed. Another question is how many frames each process gets to keep and where frames can be taken from. This is the **frame allocation** problem.

Two common replacement scopes exist:

- **Local replacement:** a process only selects victims from frames allocated to itself. This limits direct interference between processes, yet one process can starve for frames even while another holds many lightly used frames.
- **Global replacement:** a process can select victims from a broader pool of frames, including frames currently assigned to other processes. This adapts flexibly as load shifts, yet one process can shrink another process's frame count and make behavior harder to predict.

Operating systems can allocate frames under several principles:

- **Equal allocation:** divide frames roughly evenly among processes.
- **Proportional allocation:** processes with larger address spaces or demand can receive more frames.
- **Priority-based allocation:** critical processes or those with tighter response-time requirements can be prioritized.
- **Adaptive allocation:** adjust frame counts based on observed page fault rates or working sets.

Minimum frame counts are also constrained by the instruction set architecture and execution requirements of a process. Allocating too few frames prevents a process from holding its needed pages, causing continuous faults. Allocating too many starves other processes of RAM or ties up memory for rarely used pages.

## 4. Working sets and program locality

Programs generally do not access all pages across their entire address space uniformly. Over a time interval, they focus on a cluster of pages tied to the code and data currently being processed. When moving to another phase, the active page group can shift. This reflects **locality**.

Two forms of locality are commonly distinguished:

- **Temporal locality:** an address or page recently accessed is likely to be accessed again soon.
- **Spatial locality:** nearby addresses are likely to be accessed during the same phase, such as iterating over consecutive elements of an array.

The working set model describes the set of pages a process referenced within a recent window. Notation:

\[
W(t,\Delta)=\{p \mid p \text{ was referenced in } (t-\Delta,t]\}
\]

Where:

- \(t\) is the current position in the memory reference stream.
- \(\Delta\) is the window width covering recent references.
- \(W(t,\Delta)\) is the set of pages used in that window.
- \(|W(t,\Delta)|\) is the working set size at time \(t\).

Working sets evolve across execution phases. As a program transitions from processing one data structure to another, some pages leave the working set and new ones enter. If the operating system keeps enough frames for the current working set, needed pages are much more likely to already reside in RAM.

Distinguish the working set from a process's entire address space. An application can have gigabytes of virtual address space yet actively touch a far smaller set of pages at any given moment. The working set also differs from the resident set in RAM: the working set is defined by reference behavior over a chosen window, whereas the resident set comprises pages currently present in physical memory.

### 4.1. Choosing the window width

If \(\Delta\) is too small, the working set may miss pages used over longer cycles. If \(\Delta\) is too large, the set may include pages from completed phases that are no longer needed. Choosing \(\Delta\) is thus a trade-off between reacting quickly to phase changes and keeping estimates stable.

In real systems, tracking every exact memory reference is expensive. Operating systems can use reference bits, timers, sampling, or approximate structures to estimate page activity. The working set is therefore a management and analytical model, not necessarily a list recomputed after every load or store instruction.

### 4.2. Working sets of multiple processes

Suppose the system has \(n\) active processes. Let \(W_i\) be the working set of process \(i\). Total estimated frame demand is:

\[
D=\sum_{i=1}^{n}|W_i|
\]

If total demand \(D\) is less than or equal to the frames available to processes, the system can keep all working sets in RAM. If \(D\) exceeds available frames \(m\), the system cannot hold all working sets of all processes simultaneously. Some active pages will be reclaimed and may soon have to be reloaded.

For example, a machine has 100 available frames. Three processes have working sets of 30, 25, and 20 pages, totaling 75. The system still has headroom for system memory and fluctuations. Adding a fourth process with a 40-page working set raises total demand to 115. The operating system must reduce the number of active processes, accept that some working sets cannot stay fully resident, or adjust resource allocation. Trying to run all of them with current frames increases the risk of thrashing.

## 5. Thrashing — when the system spends too much time paging

**Thrashing** is a state where the system spends most of its time handling page faults and swapping pages while processes accomplish very little useful work. A common cause is that the total working set of running processes exceeds available frames.

An adverse feedback loop can unfold as follows:

1. Too many processes are kept active simultaneously.
2. Each process receives fewer frames than its working set needs.
3. Reclaimed pages are accessed again shortly after, causing consecutive page faults.
4. Faulting threads block waiting for page-in I/O; storage devices saturate with paging requests.
5. CPU utilization drops because processes frequently block waiting on I/O.
6. If the operating system sees low CPU utilization and raises the degree of multiprogramming, even more processes compete for RAM, worsening thrashing.

~~~mermaid
flowchart TD
    A["Many processes active concurrently"] --> B["Each process lacks frames"]
    B --> C["Working sets do not stay in RAM"]
    C --> D["Page faults and paging I/O rise"]
    D --> E["Processes wait on I/O, CPU does little useful work"]
    E --> F["Multiprogramming level may increase further"]
    F --> A
~~~

The diagram illustrates a cycle that can escalate degradation. Raising multiprogramming is not always the right reaction to an idle CPU: if the root cause is insufficient RAM, adding processes intensifies memory pressure.

### 5.1. Example where working set exceeds frame count

Suppose a process loops over eight pages in order:

~~~text
P1, P2, P3, P4, P5, P6, P7, P8,
P1, P2, P3, P4, P5, P6, P7, P8, ...
~~~

If the process is given only three frames and uses LRU, by the time P4 is accessed, P1 has been evicted. When P5 is accessed, P2 is evicted; the pattern repeats. When the loop returns to P1, it is no longer in RAM. With an eight-page cycle and three frames, nearly every reference can trigger a page fault.

In this example, the working set over an eight-page window has size eight, yet the process only has three frames. The problem is not how victims are picked among three pages: no replacement algorithm can keep all eight pages resident in three frames simultaneously. The operating system must allocate more frames, reduce contention by suspending another process, or change how data accesses are structured.

This example also shows that adding frames can improve efficiency dramatically when it lets the active page set fit. However, if aggregate demand across all processes still exceeds RAM, merely shifting frames from one process to another may move the problem rather than eliminate it.

### 5.2. Warning signs

Do not conclude thrashing from a single page fault or a single low CPU reading. Check multiple metrics together over time:

- High page fault rates, especially faults waiting on storage reads.
- Sustained elevated paging or swap read/write traffic.
- Increasing storage I/O latency and device queue depth.
- Falling or erratic CPU utilization even with runnable work queued.
- Dropping throughput: fewer jobs completed per unit time.
- Processes frequently blocked waiting on memory instead of progressing in computation.

Operating systems classify page faults and report memory statistics differently. Therefore, when diagnosing, read your platform's exact metric definitions, distinguish faults resolved in RAM from faults needing storage I/O, and inspect trends rather than relying on a single number.

## 6. Controlling thrashing via working sets and Page Fault Frequency

The operating system must balance the number of active processes against physical frame availability. Two common approaches in memory management theory are the working set model and Page Fault Frequency (PFF) control.

### 6.1. Working set policy

Under a working set policy, the operating system tries to give each process enough frames to hold its recent working set. If aggregate demand:

\[
D=\sum_i |W_i|
\]

exceeds available frames \(m\), the operating system can suspend or swap out a process to free frames for the remaining processes. When load drops, the suspended process can be brought back.

This approach aims to keep running processes' working sets in RAM, reducing the chance that a newly reclaimed page must immediately be reloaded. The challenge is estimating working sets accurately and updating fast enough when programs change phases.

### 6.2. Page Fault Frequency (PFF) control

PFF uses the rate or interval between page faults to adjust a process's frame allocation. The operating system sets an upper threshold and a lower threshold:

- If the page fault rate exceeds the upper threshold, the process may lack frames; the operating system tries to allocate more frames.
- If the rate stays below the lower threshold long enough, the process may hold more frames than needed; the operating system can reclaim some frames.
- If no frames are available when the rate is too high, the operating system can lower multiprogramming by suspending a process.

The gap between upper and lower thresholds avoids oscillating frame counts when fault rates fluctuate near one value. Policies must also account for priorities, memory limits, and fairness across processes.

### 6.3. Comparing the two approaches

| Criterion | Working set | Page Fault Frequency |
|---|---|---|
| Primary signal | Set of pages referenced in recent window | Frequency or interval between page faults |
| Decision | Estimate frames needed to retain working set | Increase or decrease frames against fault thresholds |
| Strengths | Ties directly to locality and active page demand | Adjusts based on directly observed fault signals |
| Difficulties | Window and working set estimation have overhead | Thresholds must be tuned; fault rates can rise for other reasons |

The two approaches can complement each other. Working sets estimate phase-based memory needs, while PFF provides feedback on whether the current allocation is generating too many page faults.

## 7. Ways to reduce and prevent thrashing

Once thrashing due to frame shortage is identified, memory pressure and multiprogramming must be adjusted. Common measures include:

1. **Reduce concurrent active processes.** Suspend, defer, or swap out some processes so remaining ones have enough frames for their working sets.
2. **Add physical memory when long-term demand exceeds capacity.** A useful hardware solution when workloads genuinely need large simultaneous working sets.
3. **Tune frame allocation.** Use working set or PFF policies to distribute frames by observed need while preventing one process from monopolizing memory.
4. **Choose appropriate replacement scope.** Local replacement limits one process from stealing another's frames; global replacement utilizes idle frames more flexibly. Evaluate impact under load.
5. **Improve program locality.** Tile data into memory-sized blocks, process regions sequentially, reuse nearby data, and avoid sweeping widely across disparate regions.
6. **Reduce unnecessary memory footprint.** Free unused objects, bound caches, avoid large duplicate copies, and tune thread or concurrent task counts when they enlarge the working set.
7. **Monitor both performance and I/O.** Check page faults, swap, storage latency, throughput, and CPU usage to pinpoint root causes before changing parameters.

Adding RAM helps when aggregate working sets genuinely exceed available memory. However, if the cause is memory leaks, poor locality, misconfigured memory limits, or workloads producing unneeded data, software fixes and resource usage adjustments are also required.

## 8. Cost of page faults and performance trade-offs

Normal memory accesses are orders of magnitude faster than page faults requiring storage I/O. Approximate effective access time can be modeled as:

\[
EAT \approx (1-p)\,T_m+p\,(T_f+T_r)
\]

Where:

- \(p\) is the probability a memory reference triggers a page fault.
- \(T_m\) is memory access time when the page is resident.
- \(T_f\) is page fault handling time, including required work and I/O if any.
- \(T_r\) is the cost of resuming or restarting the operation after fault handling, if not already included in \(T_f\).

Suppose RAM access takes about 100 ns, a storage-backed page fault takes about 8 ms, and the fault probability is \(10^{-5}\). The expected overhead from page faults is roughly:

\[
10^{-5}\times 8\,ms=80\,ns
\]

Effective access time jumps from 100 ns to about 180 ns. If the fault probability rises by one more order of magnitude, fault overhead dominates RAM access time. This explains why even a small page fault rate can severely impact performance when each fault requires slow I/O.

This is a simplified model: fault latency depends on whether pages sit in the page cache or must be read from storage, whether dirty pages must be written out, I/O queue depth, and system parallelism. Still, the model shows that replacement policies aim not merely to reduce fault counts, but to lower total cost and prevent processes from interfering with one another.

## 9. Workflow for analyzing a memory situation

When investigating a system showing signs of excessive paging, proceed in order:

1. **Identify the workload and active phase.** What data is the process handling? Is access sequential, looping over a small set, or jumping across many regions?
2. **Measure memory pressure.** Check available RAM, resident sets, memory allocated to processes, and swap/page-in/page-out activity.
3. **Measure page faults.** Separate fast RAM-resolved faults from faults reading storage; check rates per process and over time.
4. **Estimate the working set.** Identify frequently accessed pages and compare total demand against available frames.
5. **Check replacement and allocation policies.** Inspect whether local or global replacement is used, whether frame allocation adjusts, and whether one process is starving others.
6. **Test controlled mitigations.** Reduce concurrency, adjust memory limits, or improve locality; then compare page faults, I/O, and throughput.
7. **Verify under representative load.** A change reducing faults in a short test may not help the real workload; inspect both latency and completed throughput.

For example, if a server shows low CPU utilization while storage handles continuous paging I/O, inspect active process counts and their working sets before raising concurrency. If a single process faults continuously while system-wide RAM is plentiful, check memory limits, local replacement policies, and that process's access pattern. Two cases can show identical high page fault counts yet require completely different fixes.

## Conclusion

Page replacement policies decide which pages are reclaimed when free frames are needed. FIFO, OPT, LRU, and Clock reflect different trade-offs among fault counts, tracking metadata, and implementation overhead. Their effectiveness depends on workload locality and how the operating system allocates frames to processes.

The working set describes the pages used over a recent reference window. When aggregate working sets exceed available frames, processes continually lose needed pages and fall into thrashing. Operating systems can control this by adjusting frame allocations via working sets or page fault frequencies, lowering multiprogramming levels, and ensuring running processes have enough memory for their current phase.

When analyzing virtual memory performance, consider replacement algorithms, frame allocation, working sets, page faults, and storage I/O together. Only by connecting these factors can we accurately diagnose why a system is thrashing and select the right mitigation.
