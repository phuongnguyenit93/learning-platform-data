# Trade-Offs Among Throughput, Latency, and Heap Footprint

Garbage collection (GC) helps a runtime reclaim memory from objects no longer needed according to its management rules. Yet finding live objects, identifying reclaimable regions, and reusing memory all consume resources. GC may pause the application, run concurrently with the application, or combine multiple strategies. Each choice strikes a different balance among **throughput**, **latency**, and **heap footprint**.

No single GC configuration is optimal for every piece of software. An interactive service needing fast responses may prioritize short, predictable pauses; a batch job may accept longer pauses for higher throughput; a RAM-constrained device must tightly control heap footprint. Suitable configurations must come from the workload, operational goals, and measured metrics.

This lesson belongs to the **Garbage Collection** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to a single programming language. GC concepts in this lesson describe general principles; specifics depend on the collector, operating system, architecture, and how the runtime manages objects.

## 1. Three Goals to Balance

### 1.1. Throughput

**Application throughput** describes the volume of useful work completed per unit of time, such as requests/second, records/second, or batches finished per minute.

GC affects throughput in two ways:

- The collector can pause the application for a period; during that interval, the application does not complete normal work.
- The collector can run in parallel or concurrently with the application, yet still consumes CPU, memory bandwidth, and may cause cache contention.

Therefore, a collector with short pauses does not necessarily yield the highest throughput. If it consumes substantial background CPU, the application may complete less work in the same time span.

### 1.2. Latency

**Latency** is the time from when a piece of work is requested until it produces a result. For interactive services, pay attention not only to averages but also percentiles like p95, p99, and maximum latency.

A GC pause suspending the application can lengthen all pending requests. If a pause hits right during high load, it can produce a cluster of slow requests, inflating tail latency even when average pause time is modest.

### 1.3. Heap Footprint

The **heap** is the region a runtime uses to manage dynamic objects. Heap footprint can be observed through several quantities:

- Heap reserved: virtual address range set aside for the heap.
- Heap committed: memory backing/committed by the runtime or OS under platform definitions.
- Heap used: portion of the heap currently accounted as in use by the runtime.
- Live set: portion of objects remaining live after GC identifies and reclaims garbage.
- RSS/PSS: amount of resident pages charged to the process per tooling and OS.

These quantities are not synonymous. A large reserved heap does not mean all of it occupies physical RAM; a drop in heap used after GC does not guarantee RSS drops immediately either.

### 1.4. Quick-Reference Table

| Goal | What Do We Want to Achieve? | Trade-Offs GC Can Introduce |
| --- | --- | --- |
| Throughput | Complete more useful work per second | CPU spent on GC or pause times reduce application time |
| Latency | Fast response per request, especially p95/p99 | Long pauses, synchronization, or resource contention raise latency |
| Heap footprint | Keep memory within limits | Too small a heap causes frequent GC; too large a heap retains space and increases RAM pressure |

## 2. What Does GC Do and Why Does It Take Time?

A typical collector needs to identify which data remains live, then reclaim or reuse regions holding unneeded data. Depending on the algorithm, steps may include:

1. **Identifying roots:** locating references starting from stacks, registers, globals, handles, or runtime structures defined as roots.
2. **Tracing reachability:** identifying objects still accessible from roots.
3. **Classifying memory:** determining which objects/pages/regions remain live and which can be reclaimed.
4. **Reclaiming or reusing:** returning garbage regions to free lists, pools, regions, or other management structures.
5. **Depending on the collector, moving or compacting:** potentially relocating live objects to pack free space, update references, or reduce fragmentation.

These steps require reading data, traversing reference graphs, synchronizing with application mutations, or moving data. Costs scale with workload and algorithm, not solely with total heap size.

### 2.1. Live Set and Garbage

- **Live set:** objects still considered reachable or live under collector rules at collection time.
- **Garbage:** objects no longer reachable or eligible for reclamation under the management model.
- **Allocation rate:** speed of creating new objects, typically measured in bytes/second or objects/second.

An application can have a large heap yet a small live set if most objects are short-lived. Conversely, an application with a large live set must retain substantial long-lived data, leaving less heap reclaimable.

### 2.2. Allocation Rate Affects GC Frequency

If the application creates objects rapidly, free allocation space depletes faster. The collector must run more frequently or the runtime must expand the heap to continue allocating.

For instance, if an application allocates an average of 200 MB of objects per second and available space before the next GC is 1 GB, that space may be consumed within a few seconds absent other mechanisms. This is only an intuitive picture; collectors may collect by region, generation, or other thresholds.

## 3. What Trade-Offs Do Small vs. Large Heaps Create?

### 3.1. Small Heap

Potential advantages:

- Bounds how much memory the runtime is permitted to retain.
- Reduces the risk of a process claiming too much RAM on small hosts or containers.
- Can force early detection of excessive data retention.

Trade-offs:

- Allocation regions deplete faster; GC may occur frequently.
- High collection frequency raises total CPU time spent on GC.
- If the live set approaches heap capacity, the collector has little headroom to work with and may collect even more densely.
- Some collectors need free space to copy or relocate objects; an overly tight heap can degrade efficiency or cause allocation failures.

### 3.2. Large Heap

Potential advantages:

- More headroom before needing GC, reducing collection frequency in some workloads.
- Allows holding a larger working set and avoids premature collections.
- Some collectors operate more efficiently with sufficient reserve space.

Trade-offs:

- Reserved/committed heap can grow, putting pressure on RAM and container limits.
- More garbage data can accumulate before the next collection.
- Some algorithms may have to scan more regions or process larger data volumes in a single cycle.
- Large heaps can make startup times, footprint, and low-RAM behavior harder to predict.

**A larger heap does not automatically mean longer pauses, and a smaller heap does not automatically mean faster GC.** Pause duration depends on the collector, live set, volume of data to scan/move, reference structure, and pause targets. Heap size is only one factor.

### 3.3. Comparison

| Aspect | Small Heap | Large Heap |
| --- | --- | --- |
| GC frequency | Potentially higher | Potentially lower |
| Headroom for allocation | Less | More |
| Retainable memory | More tightly bounded | Can grow substantially |
| Pressure with large live set | Approaches limits easily | More space, yet still needs sufficient RAM |
| Operational risks | Frequent GC, allocation failures | Memory pressure, paging, or exceeding quotas |
| Optimal outcome | Depends on workload and collector | Depends on workload and collector |

## 4. Stop-the-World: Pauses and Directly Observable Costs

Some GC phases require pausing application threads so the collector can safely inspect or modify memory state. This stop interval is commonly called a **stop-the-world (STW) pause**.

During a pause:

- Application threads do not proceed with normal work.
- The collector performs work requiring a stable state.
- Once finished, the application resumes.

STW does not necessarily mean an entire GC cycle consists of one single pause. Many collectors split work into phases: some pause briefly, while others run concurrently with the application.

### 4.1. Pauses Impact Tail Latency

Suppose an API typically responds in 20 ms. If a 100 ms pause occurs mid-request, that request can become dramatically slower than normal. Many concurrent requests can be affected at once.

Therefore, when evaluating a collector for interactive services, examine:

- Average pause.
- Maximum pause.
- p95/p99 pauses.
- Total pause time within a measurement window.
- Pause frequency.
- Correlation between pauses and request p95/p99 latency.

Looking only at average pauses can hide rare yet very long pauses.

## 5. Concurrent and Incremental GC: Lowering Pauses with Other Costs

### 5.1. Concurrent Collection

With **concurrent GC**, part of collection work runs concurrently with application threads. This can reduce STW time, yet both collector and application consume CPU and access memory.

The collector may require:

- Write barriers or read barriers to track mutating references.
- Mechanisms to record objects/regions modified while the collector scans.
- Synchronization at start/end boundaries of concurrent phases.
- Extra reserve memory so allocations can continue while GC runs.

Trade-offs:

- Pauses can be shorter.
- Total CPU spent on GC can rise.
- Application throughput can drop if CPU is contended.
- The collector may need extra memory or reserve space.

### 5.2. Incremental Collection

With **incremental GC**, collection work is split into small portions interleaved with application activity. The goal is avoiding a single overly long pause.

For example, instead of scanning a massive region in one shot, the collector processes a small portion and lets the application continue. This can improve responsiveness, yet requires tracking progress state and handling reference mutations between work slices.

### 5.3. No Free Lunch

Concurrent and incremental GC typically shift part of the cost from large pauses to:

- Multiple smaller pauses.
- CPU running the collector concurrently.
- Barriers on application read/write paths.
- Metadata and buffers tracking mutations.
- Extra work if objects are modified while the collector scans.

Therefore, measure latency, throughput, and heap footprint together; never judge solely by pause duration.

## 6. Parallel GC: Multiple Workers Collecting Together

**Parallel GC** uses multiple collector threads to perform certain GC tasks simultaneously. It can shorten the duration of a collection phase when multiple CPUs are available and the workload fits.

However, parallel is not synonymous with concurrent:

- **Parallel:** multiple GC workers run alongside one another; the application may still be paused during that phase.
- **Concurrent:** GC runs concurrently with the application.

A collector can be both parallel and have concurrent phases. Increasing GC worker count can shorten phase duration, yet increases CPU used by the collector and may increase memory/cache contention.

## 7. Generational GC: Leveraging Object Lifetimes

Many collectors rely on the hypothesis that most newly created objects soon become garbage. **Generational GC** partitions the heap into generations or age groups:

- A region for newly allocated objects (young generation or nursery).
- A region for longer-lived objects (old/tenured generation).

The collector usually collects the young region more frequently; objects surviving multiple cycles can be promoted to the old region.

Potential advantages:

- Rapidly collects short-lived object groups without scanning the whole heap.
- Exploits the fact that most objects die early.
- Reduces work for workloads generating many temporary objects.

Trade-offs:

- Must track references from the old region to the young region via remembered sets/card tables or equivalents.
- Promoting too many objects can make the old generation grow rapidly.
- If a workload retains many objects long-term, the benefit of the "die-young" hypothesis diminishes.
- Major/full collections can still take considerable time.

Generational GC is a work-organization strategy, not a guarantee that every application shares the same infant-mortality ratio.

## 8. Compaction, Sweeping, and Fragmentation

After identifying garbage, a collector can reclaim space in several ways:

- **Sweep:** marks unused regions/objects free; can leave scattered gaps.
- **Compaction:** moves live objects to consolidate free space, generally requiring reference updates.
- **Copying collection:** copies live objects to a destination region, then reuses the source region.
- **Region evacuation:** moves live objects out of selected regions so entire regions can be reclaimed.

Compaction can reduce external fragmentation and create larger free blocks, yet must move data and update references. Sweeping avoids movement costs yet leaves fragmented free space depending on the allocator.

A collector may apply different strategies per region or cycle. GC cost is not merely "counting garbage objects"; maintaining memory layout also affects throughput, latency, and footprint.

## 9. Metrics to Monitor

Do not tune GC based on a single metric. A useful observation set includes:

| Metric | What Does It Answer? | Used to Understand |
| --- | --- | --- |
| Allocation rate | How fast does the application create objects? | Allocation pressure and GC frequency |
| Live set after GC | How much live data remains after collection? | True memory demand of the workload |
| Heap used before/after GC | How much did each cycle reclaim? | Collection effectiveness and headroom |
| GC frequency | How often does GC occur? | Collection cadence and workload impact |
| Pause duration | How long is the application stopped? | Tail latency and responsiveness |
| Total pause time | Cumulative time application was stopped in a window | Aggregate STW impact |
| GC CPU time | How much CPU does the collector use? | Throughput trade-off, especially with concurrent/parallel GC |
| Promotion rate | How many objects move to long-lived space? | Pressure on the old generation |
| Reclaimed bytes | How much capacity is reclaimed per cycle? | Reclamation efficiency relative to allocation |
| Heap committed/reserved | How much space is the runtime holding or committing? | Heap footprint and memory bounds |
| RSS/PSS | How many resident pages are charged to the process? | Real RAM pressure per OS |
| Allocation failure / OOM | Were any allocation requests unfulfilled? | Insufficient headroom or exceeded limits |

Tools may name or compute metrics differently. Read runtime/OS definitions before comparing.

## 10. Computing GC Throughput Over a Measurement Window

For collectors with clear STW pauses, one can estimate the fraction of time the application is not paused:

```text
Application availability ≈
    (Elapsed time - Total STW pause time) / Elapsed time
```

For example, over a 60-second window:

- Total STW time is 3 seconds.
- Remaining time where the application is not in STW is 57 seconds.
- Availability by simple division is 57/60 = 95%.

If expressing "GC pause overhead" as a time ratio:

```text
STW pause ratio = 3 / 60 = 5%
```

This is **not actual application throughput**. The application might not use all CPU during the remaining 57 seconds, or may suffer CPU contention from a concurrent collector, I/O, and other processes. To measure true throughput, count completed work over the same time window.

With concurrent GC, pause ratio may be low while the collector still uses CPU while the application runs. Thus monitor simultaneously:

- Application work completed per second.
- CPU time of application and collector.
- Total pauses and pause distribution.
- Allocation rate and live set.
- Request/batch latency.

## 11. Why Is Live Set More Important Than Viewing Heap Capacity Alone?

Heap capacity shows how much space the runtime may use or has reserved as measured. However, the **live set** reveals how much data the application genuinely needs to keep after GC reclaims garbage.

Example:

- Application A has a 4 GB heap yet a 500 MB post-GC live set.
- Application B has a 4 GB heap yet a 3.5 GB post-GC live set.

Both applications have identical heap capacity, yet the collector's breathing room differs dramatically. A has plenty of free space for allocations; B operates near its limit and may need a larger heap, lower data retention, or workload changes.

If the live set grows continuously over time without rising load, investigate object retention, unbounded caches, or logical memory leaks. Increasing heap size may delay symptoms yet will not fix the root cause of retaining data.

## 12. Balancing the Three Goals by Workload Type

| Workload Type | Common Priorities | Considerations |
| --- | --- | --- |
| Interactive APIs, UIs, responsive services | Stable p95/p99 latency | Short pauses, incremental/concurrent if suitable; cap allocation bursts and preserve headroom |
| Batch or offline data processing | Total throughput and completion time | Can tolerate longer pauses if total work/sec is higher; measure GC CPU and total batch duration |
| Containers or RAM-constrained hosts | Heap footprint and avoiding OOM | Size heap to memory budget, monitor RSS and native memory, avoid sizing heap too close to limit |
| Applications with large live sets | Data capacity and headroom | Measure live set, cut unneeded retention, choose collector suited to capacity |
| Systems needing strict deadlines | Predictable latency | Consider pause-bounded collectors or region/task designs avoiding uncontrolled allocation |
| High short-lived object churn | Allocation throughput and young GC | Generational/region strategies may fit; inspect promotion and allocation rates |

These are considerations, not a rigid formula for choosing a collector. Test on the exact runtime version, hardware, container limits, and realistic load distributions.

## 13. Example: Order-Processing API Service

Suppose an API service receives orders, creates many temporary objects for validation, pricing, and response assembly. Some data stays longer in a cache.

### 13.1. Initial Observations

Under test load:

- Allocation rate rises sharply as request volume climbs.
- Most request objects die right after returning responses.
- Post-GC live set is relatively stable, though the cache accounts for a sizable share.
- Some GC events create pauses that spike p99 latency.

This suggests pressure comes from allocation rate and how the collector handles short-lived regions, while the live set does not necessarily grow at the same rate.

### 13.2. Adjusting Heap Size

If the heap is too small, the collector may run frequently and increase total pause time. Increasing heap size can lower GC frequency, yet verify:

- Does committed heap exceed the container's memory budget?
- Do RSS and native memory still have headroom?
- Does per-cycle pause duration change?
- Does p99 latency actually improve?
- During sudden traffic spikes, does the system suffer paging or OOM?

### 13.3. Changing GC Strategy

If pauses are the primary driver of tail latency, try an appropriate incremental or concurrent collector. Then measure:

- Pause p95/p99 and total pause.
- Collector CPU time.
- Request/second throughput.
- Allocation rate and live set.
- Committed heap and RSS.

If pauses drop yet collector CPU rises enough to cut requests/second, the new setup may not fit. If throughput holds steady and p99 improves within RAM limits, it may be a better choice for this service.

### 13.4. Reducing Object Creation

Besides switching collectors, unnecessary allocations can be reduced:

- Avoid unnecessary payload copies.
- Reuse buffers when lifetimes and ownership are clear.
- Bound caches and configure eviction policies.
- Reduce repeated temporary objects on hot paths.
- Process in batches or streaming when appropriate.

Lowering allocation rate can make GC run less often without increasing heap size. However, over-reusing objects can complicate state management or extend object retention; measure before and after changes.

## 14. Controlled GC Tuning Process

A practical process:

1. **Define targets:** set thresholds for throughput, p95/p99 latency, and memory budget.
2. **Pick representative workloads:** include normal load, bursts, peak hours, and idle periods.
3. **Measure baseline:** allocation rate, live set, heap used/committed, pauses, GC CPU, RSS/PSS, and application throughput.
4. **Identify bottlenecks:** long pauses, overly frequent GC, growing live set, insufficient heap headroom, or collector CPU contention.
5. **Change one parameter group:** heap limit, collection thresholds, worker count, collector mode, or allocation structure.
6. **Re-run the same workload:** compare identical duration, data, and resource limits.
7. **Check trade-offs:** did improving latency hurt throughput or inflate memory footprint?
8. **Verify long-term stability:** observe after warm-up, once the live set stabilizes, and under fluctuating load.
9. **Keep evidence-backed configuration:** record runtime version, collector, heap limits, environment, and results.

Do not change many parameters at once and guess the cause. Also avoid tuning solely with a short microbenchmark if problems occur under sustained load or inside containers.

## 15. Common Reasoning Fallacies

| Claim | Why Is It Insufficiently Supported? | What to Check |
| --- | --- | --- |
| Bigger heap is always faster | Can lower GC frequency yet raise footprint and memory pressure | Throughput, pauses, RSS, committed memory, and OOM |
| Smaller heap always saves RAM | Can trigger dense GC and raise CPU/latency | GC frequency, live set, and allocation rate |
| Short pauses mean better GC | Collector may run concurrently and burn significant CPU | GC CPU, application throughput, and latency |
| Frequent GC means memory leak | Can be high allocation rate even with a stable live set | Post-GC live set, object retention, and allocation profile |
| High RSS means heap is full | RSS can include native memory, shared pages, and allocator retention | Heap used/committed, PSS, native memory |
| GC must return RAM to OS when done | Collector/allocator may retain regions for reuse | Heap reserved/committed, RSS, and release policies |
| Looking at average pause is enough | Rare tail pauses can dominate p99 latency | Max, p95/p99 pauses, and request latency correlation |
| Concurrent GC does not affect the application | Collector still uses CPU, cache, and memory bandwidth | CPU saturation, throughput, and barrier overhead |

## 16. Self-Check

**Question 1.** A collector has very short pauses yet uses significant concurrent CPU. Can we conclude application throughput is higher?

**Answer:** No. Must measure completed application work and collector CPU time. Short pauses only indicate low direct stop duration.

**Question 2.** Heap increases from 2 GB to 4 GB and GC count drops. Is the new configuration definitely better?

**Answer:** No. Must check RSS, memory budget, per-cycle pause, throughput, p99 latency, and behavior under rising load.

**Question 3.** Allocation rate is high yet post-GC live set is stable. Does that prove a memory leak?

**Answer:** No. The application may simply create many short-lived objects that GC reclaims. Inspect live set and object retention over time.

**Question 4.** Why must an API service look at p99 latency rather than average latency alone?

**Answer:** Rare yet long pauses can hit a cluster of requests and drive tail latency up sharply even while the average remains low.

**Question 5.** What advantage does generational GC offer when most objects are short-lived?

**Answer:** The collector can collect the young object region frequently without scanning the entire heap every time, exploiting the hypothesis that many objects die young.

**Question 6.** After GC, heap used drops yet RSS does not decrease. Is this necessarily a bug?

**Answer:** No. The runtime may keep the heap/arena and resident pages for reuse. Distinguish heap used, committed, reserved, and RSS.

**Key Takeaway:** **Throughput** measures completed useful work; **latency** measures wait time per task; **heap footprint** reflects space used or retained by the runtime to manage objects. Small heaps can cause frequent GC, large heaps can inflate footprint; concurrent/incremental collectors can cut pauses yet consume extra CPU and metadata. Measure allocation rate, live set, pause distributions, GC CPU, throughput, and RSS together before tuning GC in software runtimes in general.
