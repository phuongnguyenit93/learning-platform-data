# Stop-the-World, Incremental, and Concurrent Collection

Garbage collection (GC) is an automatic memory management approach: the runtime identifies objects no longer needed according to its access model and reclaims reusable memory. Yet GCs do not differ only in how they find live objects. **When and how the collector runs relative to the program using memory** also strongly affects latency, throughput, and resource consumption.

Three common organizational approaches are:

- **Stop-the-world (STW):** pauses relevant application threads for a period so the collector can perform one or more collection phases.
- **Incremental:** splits collection work into small slices, interleaved with intervals where the program continues running.
- **Concurrent:** runs the collector concurrently with application threads, rather than requiring the application to pause throughout the entire collection phase.

These three terms describe how work is scheduled over time. They are not three independent marking algorithms, nor are they mutually exclusive. A single collector may use multiple short STW phases, execute some work incrementally, and run other phases concurrently.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtimes Independent of Programming Language**. Runtime here refers to the runtime of programs and software in general, not belonging to one specific language. GC is just one way to manage memory lifetimes; not every runtime has GC, and a runtime with GC can still use manual allocators or other resource management mechanisms.

## 1. Why Does How GC Runs Matter?

The collector needs time and CPU resources to find live objects, reclaim unreferenced objects, and sometimes move objects to reduce fragmentation. Meanwhile, the application program may still need to allocate objects, process requests, render UI, or perform computations.

If the collector pauses the application too long, users may experience UI stutters, requests may suffer high latency, or real-time tasks may miss deadlines. If the collector runs alongside the application, both sides may contend for CPU, memory bandwidth, and CPU caches. If work is split into small slices, total GC cost can rise due to repeated coordination.

Thus, GC design typically balances these goals:

- **Pause time:** duration the application is paused due to GC.
- **Throughput:** remaining fraction of time and resources devoted to application work.
- **CPU overhead:** total CPU consumed by the collector, including during concurrent execution.
- **Memory footprint:** amount of heap, metadata, and auxiliary memory required.
- **Allocation latency:** allocation time that can lengthen when GC must reclaim or provision additional regions.
- **Predictability:** ability to bound and predict latency under a specific workload.

No single mode is always best. Low-latency applications may prioritize short pauses; batch jobs may prioritize throughput; CPU/RAM-constrained devices may need a different policy.

## 2. How Does GC Work Alongside a Running Program?

In GC literature, the application program is often called the **mutator** because it mutates the object graph: creating objects, updating fields, changing references, and making objects reachable or unreachable.

The collector must identify which objects remain live. With tracing GC, the general approach starts from **GC roots** such as thread stacks/registers, global variables, runtime-registered handles, and other special roots, then follows references to other objects.

~~~mermaid
flowchart TD
    R["GC roots<br/>stack, registers, globals, handles"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    X["Object X"]
    Y["Object Y"]
    R --> A
    A --> B
    B --> C
    X --> Y
    Y --> X
    style X fill:#fdd,stroke:#b44
    style Y fill:#fdd,stroke:#b44
~~~

In the diagram, A, B, and C are reachable from roots and are retained. X and Y form a cycle yet are unreachable from roots; a tracing collector can reclaim them. This is why tracing GC handles cycles that naive reference counting may miss.

A collector needs to observe the reference graph at a consistent point in time or have mechanisms to track mutations occurring while it scans. This requirement drives the differences among STW, incremental, and concurrent collection.

## 3. What Is Stop-the-World (STW)?

**Stop-the-world** is an organization in which the runtime pauses application threads that can mutate the heap during a GC phase. Once mutators have stopped at safe points, the collector can observe memory state without handling concurrent mutations from the program.

An illustrative STW cycle:

~~~mermaid
sequenceDiagram
    participant A as Application threads
    participant R as Runtime
    participant G as Garbage collector

    A->>R: Continue executing and allocating
    R->>A: Request pause at safepoint
    A-->>R: Threads stopped
    R->>G: Start STW GC phase
    G->>G: Identify live objects / reclaim
    G-->>R: GC phase complete
    R-->>A: Allow resumption
    A->>A: Resume processing work
~~~

During the pause, affected application threads stop running normal logic. The collector can scan roots, mark objects, sweep memory regions, or perform compaction depending on the algorithm.

**STW does not mean the entire process or operating system stops.** GC threads, system threads, or runtime-excluded components can continue operating by design. What gets paused are primarily the mutators that must coordinate so the collector sees a consistent state.

### 3.1. Why Does STW Make Consistency Easier to Guarantee?

When mutators are paused, the object graph is no longer altered by those threads. The collector can:

- Scan stacks and registers of paused threads.
- Locate GC roots and start marking.
- Follow references without needing write barriers for new mutations during that phase.
- Reclaim dead objects.
- Move objects or update references if the algorithm requires it and the runtime supports it.

In return, the duration the application cannot run during pauses can become significant when heaps are large, object counts are high, or large amounts of data must move.

### 3.2. STW Is Not Necessarily a Single Pause

A collector may have multiple short STW phases within one cycle, for instance:

1. Short pause to capture roots or initiate marking.
2. Let mutators run while the collector processes the rest.
3. Short pause to finish marking and handle remaining mutations.
4. Pause to compact or update references if required by the algorithm.

Therefore, when reading GC logs, examine each pause phase and total pause time, rather than looking solely for a single "GC started" line.

## 4. Advantages and Limitations of STW

**Advantages:**

- Execution model is easier to reason about because mutators do not alter the object graph during pauses.
- Can perform marking, sweeping, or compaction with fewer concurrent coordination mechanisms.
- Total CPU overhead can be lower than concurrent collectors in some workloads.
- Well suited for batch jobs or applications tolerant of pauses.

**Limitations:**

- Pauses can grow with the volume of data to scan or move.
- A long pause causes latency spikes and can trigger request timeouts.
- Threads needing to stop at safepoints may take time to reach safe points.
- Tasks with strict deadlines can miss them even when average throughput remains good.
- Large heaps or large live sets can make STW phases take significant time.

STW does not equate to an inefficient algorithm. An STW collector can achieve high throughput and fit many applications. The question is whether the longest pause and pause distribution satisfy system requirements.

## 5. Safepoints and Waiting for Threads to Stop

A runtime typically needs a mechanism to bring threads to a state where GC can observe them safely. Such a point is commonly called a **safepoint** or an equivalent mechanism.

When the runtime requests a pause, a thread may:

- Reach a safepoint in its execution flow.
- Be waiting on I/O or in a blocked state identifiable by the runtime.
- Be executing native code and require a separate coordination rule.
- Be delayed because a code section cannot safely stop immediately.

The time from requesting a pause until all required threads have stopped is often called **time to safepoint** or rendezvous time depending on tooling. It differs from the time the collector actually spends doing GC work.

~~~text
GC request
   |
   +-- Thread A: reaches safepoint after 0.2 ms
   +-- Thread B: reaches safepoint after 0.8 ms
   +-- Thread C: in native call, reaches safepoint after 6.0 ms
   |
All required threads stopped
   |
GC pause work: 12.0 ms
   |
Resume application threads
~~~

These numbers are illustrative. If the total pause is 18 ms while the collector only worked for 12 ms, the remainder may stem from waiting for threads to stop, runtime synchronization, or resumption. Optimizing the GC algorithm will not solve everything if a thread routinely delays reaching safepoints.

## 6. Parallel GC Is Not Synonymous with Concurrent GC

These two terms are very easy to confuse:

- **Parallel collection:** multiple worker/GC threads perform collector work together.
- **Concurrent collection:** the collector runs while mutators also continue running.

A collector can be parallel yet still STW: all mutators pause, and multiple GC workers divide marking or sweeping among themselves. This is a way to speed up a GC phase, yet it does not eliminate pauses.

~~~mermaid
flowchart TB
    A["GC work"]
    A --> B["Parallel STW"]
    A --> C["Concurrent GC"]
    B --> B1["Mutators paused"]
    B1 --> B2["Multiple GC workers run simultaneously"]
    C --> C1["Mutators keep running"]
    C1 --> C2["GC workers run concurrently"]
~~~

| Organization | Do Mutators Run During GC Phase? | Can Multiple GC Workers Run Together? |
| --- | --- | --- |
| Sequential STW | No | Not necessarily |
| Parallel STW | No | Yes |
| Concurrent | Yes | May or may not |
| Concurrent parallel | Yes | Yes |

Parallel refers to using multiple execution units for collector work; concurrent describes temporal overlap between collector and mutators. They are two distinct axes.

## 7. Incremental GC: Splitting Work into Slices

**Incremental garbage collection** splits collection work into small steps or slices (increments). The runtime executes one slice of work, lets the application continue, and then returns to process the next slice.

The goal is usually to bound how long the collector holds control or pauses mutators at once, rather than running one long contiguous block of work.

~~~mermaid
flowchart LR
    subgraph Timeline["Illustrative timeline"]
        direction LR
        A["GC slice 1"] --> B["Application"]
        B --> C["GC slice 2"]
        C --> D["Application"]
        D --> E["GC slice 3"]
        E --> F["Application"]
        F --> G["GC slice 4"]
    end
~~~

Each slice can be a short STW step, a piece of cooperative work, or work interleaved by a scheduler. Incremental describes **splitting work over time**, not necessarily asserting that the collector runs simultaneously alongside mutators at the exact same instant.

### 7.1. Why Split Work?

If a GC cycle needs 60 ms of work, running continuously can create one long pause. Splitting it into six ~10 ms slices interleaved with application intervals can reduce individual pause durations.

However, total collector time may still be around or exceed 60 ms. Furthermore, the runtime must manage state between slices and ensure mutators do not invalidate marking results.

### 7.2. Incremental Does Not Guarantee Fixed Pauses

A slice can exceed its expected budget because:

- An object has very many fields or reference edges.
- A large region cannot be split arbitrarily.
- The runtime must process barrier buffers or metadata.
- Threads need to reach safepoints.
- Compaction or copying operations are not easily broken into tiny slices.
- The system is under heavy CPU or memory bandwidth load.

Therefore, "incremental" does not automatically mean real-time or hard pause bounds. Measure actual pauses and understand which work remains indivisible.

## 8. Incremental Marking and the Tri-Color Abstraction

A common way to explain incremental marking is the **tri-color abstraction**. The collector conceptually groups objects into three sets:

- **White:** not yet determined live; if still white when marking ends, can be treated as a reclamation candidate.
- **Gray:** discovered to be live, yet outgoing references from the object have not all been scanned.
- **Black:** scanned; outgoing references have been processed per algorithm invariants.

Initially, roots are scanned and objects are placed into gray. The collector pops a gray object, scans its references, moves the object to black, and moves newly discovered white objects into gray. When no gray objects remain, the marking phase can finish if invariants hold.

~~~mermaid
flowchart TD
    R["Roots"]
    G["Gray: discovered, not fully scanned"]
    B["Black: scanned"]
    W["White: not yet discovered"]
    R --> G
    G -->|"Scan outgoing references"| B
    G -->|"Discover new objects"| G
    B -.->|"Could point to"| W
~~~

The last edge highlights a situation to guard against: if mutators alter references while the collector works, a black object could end up pointing to a white object the collector has not yet discovered. Without protection, the collector might falsely conclude the white object is dead.

### 8.1. Key Invariants

Some algorithms aim to uphold invariants such as:

- Preventing an edge from black to white from appearing without notifying the collector.
- Or ensuring objects referenced at cycle start remain retained if mutators change the graph in a specific way.

Specific invariants depend on the marking algorithm. Barriers and reference mutation handling are designed to uphold the invariant while the collector slices work or runs concurrently.

## 9. Write Barriers: Tracking Mutator Changes

When a mutator writes a reference into an object field, the runtime can insert an auxiliary operation called a **write barrier**. The barrier records or handles that change so the collector does not miss live objects.

Conceptual example:

~~~text
store_reference(owner, field, new_target):
    old_target = owner.field

    collector_barrier_before_or_after_write(
        owner,
        old_target,
        new_target
    )

    owner.field = new_target
~~~

This is general pseudocode; barrier placement and recorded data depend on the algorithm.

Several strategies:

- **Snapshot-at-the-beginning (SATB):** records overwritten references or objects to preserve per the initial snapshot, so the collector does not miss objects live at cycle start.
- **Incremental update:** tracks newly created or modified references so the collector processes edges that could violate the invariant.
- **Remembered set/card table:** records regions or objects with reference relationships needing rescanning, often used in generational or region-based collectors.

Barriers enable the collector to work while the heap continues mutating, yet add overhead on reference write paths. Runtimes may optimize barriers using buffered writes, card marking, or fast paths.

## 10. Concurrent GC: Collector Running Alongside Mutators

**Concurrent garbage collection** allows part of the collector's work to proceed concurrently with application threads. Mutators continue allocating and modifying the object graph while the collector marks, sweeps, or processes memory regions.

~~~mermaid
flowchart TB
    subgraph Time["Timeline"]
        direction LR
        A["Application work"] --> B["Concurrent GC work"]
        B --> C["Application + GC"]
        C --> D["Concurrent GC"]
        D --> E["Application work"]
    end
    N["May still have short STW phases<br/>to start, finish, or synchronize"]
~~~

Concurrent does not mean **never pauses**. Many concurrent collectors still require short pauses to:

- Synchronize and capture GC roots.
- Begin or finish a marking phase.
- Process remaining reference mutations.
- Move objects or update pointers in phases requiring consistency.
- Perform runtime operations that cannot run concurrently safely.

The goal is usually reducing long pause durations, not eliminating every pause.

## 11. Concurrent Marking and the Mutating Object Graph Problem

When the collector runs alongside mutators, the object graph can change while the collector scans.

Example:

1. Collector marks object A black.
2. Mutator writes a reference from A to object X.
3. X remains white because the collector has not seen it.
4. If the collector finishes marking without recording the change, X might be reclaimed even though A is live and points to X.

This is why concurrent collectors need write barriers, read barriers, remembered sets, or an equivalent mechanism.

~~~mermaid
sequenceDiagram
    participant M as Mutator
    participant G as Concurrent collector
    participant H as Heap

    G->>H: Scan object A and mark black
    M->>H: Write reference A -> X
    M->>G: Write barrier records mutation
    G->>H: Process barrier buffer / rescan
    G->>H: Mark X live if invariant requires
    Note over M,G: Both continue working concurrently
~~~

If a barrier misses mutations, the collector may wrongly reclaim live objects. If a barrier over-records, the collector does extra work, increasing overhead and potentially prolonging the cycle.

## 12. Costs of Concurrent GC

Concurrent GC reduces application pause time, yet is not free. The collector and mutators compete for hardware resources:

- **CPU:** the collector uses cores or time slices the application also needs.
- **Memory bandwidth:** marking and scanning the object graph generate heavy memory reads.
- **CPU cache:** the collector can perturb mutator cache locality.
- **Write barriers:** every reference update may incur extra work.
- **Metadata:** card tables, mark bitmaps, queues, and buffers require memory.
- **Allocation headroom:** the collector needs enough free space for the application to continue allocating before GC finishes.
- **Coordination:** start/end phases may still need synchronization or pauses.

Consequently, a concurrent collector can have lower pauses yet lower overall throughput in some workloads. If CPU is already saturated, a concurrently running collector can slow requests down even without pausing the application.

## 13. How Are Incremental and Concurrent Different?

The two concepts are related yet not synonymous:

| Criterion | Incremental | Concurrent |
| --- | --- | --- |
| Primary focus | Splits collector work into multiple slices. | Collector overlaps in time with mutators. |
| Can mutators run between slices? | Potentially. | Yes, during concurrent phases. |
| Does collector run simultaneously with mutators? | Not required. | Yes, by definition. |
| Must handle mutating object graph? | Yes if mutators are allowed to run between marking slices. | Yes during concurrent phases. |
| Pauses | Potentially many short pauses. | Potentially short pauses plus concurrent cost. |
| Overhead | Scheduling/state management and potentially repeated coordination. | Barriers, metadata, CPU/memory contention, and coordination. |

An incremental collector can execute each slice while mutators are paused, letting mutators run between slices. A concurrent collector can also break work into smaller segments and coordinate multiple phases. Therefore, an implementation can be both incremental and concurrent.

## 14. Parallel, Incremental, Concurrent, and Generational Are Different Axes

Do not treat these terms as a list of mutually exclusive modes.

- **Parallel:** number of collector workers executing work together.
- **Concurrent:** collector and mutators overlapping in execution time.
- **Incremental:** collector work split into slices.
- **Generational:** heap partitioned by object age or generation to exploit the fact that many objects die early.
- **Region-based:** heap divided into regions for per-region collection or evacuation.
- **Compacting:** moving live objects to consolidate free space, reducing fragmentation.

A collector can be generational, parallel during an STW phase, concurrent during marking, and incremental in some operations. These properties describe different design dimensions.

### 14.1. Work Organization Matrix

| Model | Mutators | Collector Workers | Characteristics |
| --- | --- | --- | --- |
| Sequential STW | Paused | One worker | Simple; pauses depend on work volume. |
| Parallel STW | Paused | Multiple workers | Can shorten collector phase via multiple CPU cores. |
| Incremental STW | Run between slices, pause during each slice | One or more | Bounds work per slice, though multiple pauses can occur. |
| Concurrent | Continue running | One or more | Reduces long pauses; needs coordination with mutators. |
| Hybrid | Per phase | Per phase | Combines short pauses, small slices, and concurrent phases. |

## 15. Common GC Phases in a Hybrid Collector

A modern collector may divide a cycle into phases such as:

1. **Initial pause / initial mark:** short pause to capture roots or start marking.
2. **Concurrent marking:** collector scans the object graph while mutators run.
3. **Remark / final mark:** short pause to handle remaining mutations and finalize marking.
4. **Cleanup / sweep:** reclaims dead regions; can occur concurrently or STW depending on design.
5. **Evacuation / compaction:** moves live objects out of selected regions; may need pauses or specialized read/write barriers.
6. **Finalization / reference processing:** processes weak references, finalizers, or cleanup queues per runtime policy.

Not every collector has all of these phases or uses these names. Some phases may be merged, repeated, or run per region.

~~~mermaid
flowchart LR
    A["Initial pause"] --> B["Concurrent marking"]
    B --> C["Remark / final mark"]
    C --> D["Cleanup / sweep"]
    D --> E["Evacuation / compaction if needed"]
    E --> F["Cycle complete"]
    style A fill:#fdd,stroke:#b44
    style C fill:#fdd,stroke:#b44
~~~

Shaded boxes in the diagram simply highlight two illustrative pause phases; actual STW phase counts and placements depend on the collector. Some collectors need pauses during evacuation or reference updates, while others have mechanisms to reduce or avoid those long pauses.

## 16. Timeline Example: Same Workload, Three Organizations

Suppose an application has a comparable volume of objects to scan and needs to keep serving requests. The following timeline illustrates only how work is arranged, not a benchmark.

~~~text
STW:
Application:  RUN RUN RUN | PAUSE: GC work (long) | RUN RUN RUN

Incremental:
Application:  RUN | pause slice 1 | RUN | pause slice 2 | RUN | pause slice 3 | RUN

Concurrent:
Application:  RUN RUN RUN RUN RUN RUN RUN RUN
GC worker:        MARK MARK MARK MARK CLEAN
Short pauses:  |start|                         |remark|
~~~

How to read this:

- STW packs substantial work into one continuous pause interval.
- Incremental breaks work into slices, usually to reduce single-pause duration.
- Concurrent runs the collector overlapped in time with the application, yet can still pause at synchronization points.

If the application workload runs continuously and CPU is already busy, concurrent GC can lengthen request processing time due to CPU contention. If the application has natural idle intervals, incremental or concurrent work can utilize those intervals better.

## 17. Impact on Latency, Throughput, and Memory

| Metric | STW | Incremental | Concurrent |
| --- | --- | --- | --- |
| Single pause | Can be long if the phase is large. | Can be shorter, yet with multiple slices. | Typically aims to cut long pauses; still has stop phases. |
| Total collector CPU | Can be lower in some designs. | Extra slicing/coordination overhead. | Can be higher due to barriers and running alongside mutators. |
| Application throughput | Time lost during pauses. | Time lost in slices and coordination. | Can drop as the collector contends for resources. |
| Memory headroom | Needs enough room for allocation and collection phases. | May need to keep state/metadata between slices. | May need extra headroom since mutators keep allocating while GC runs. |
| Complexity | Relatively easy to guarantee consistency during pauses. | Must maintain state across slices. | Needs barriers and coordination with mutations. |
| Predictability | Pauses depend on workload volume. | Can budget slices, yet not hard-guaranteed. | Pauses may be lower, yet total CPU load is less predictable. |

Do not compare based solely on average pause. An interactive application may suffer from p99 or longest pause. A batch service may care about total throughput and CPU-hours. A deadline-driven system must examine worst-case latency and jitter.

## 18. Metrics to Monitor

When evaluating a collector, observe these groups together:

### 18.1. Pauses and GC Timing

- Pause count and pause duration.
- p50, p95, p99, and maximum pause.
- Time to safepoint / rendezvous if available.
- Total GC time per cycle.
- Phase timings: initial mark, remark, sweep, evacuation.

### 18.2. Throughput and CPU

- Application throughput before/during/after GC.
- GC worker CPU time.
- Mutator CPU time.
- Process-wide and host-wide CPU utilization.
- Memory bandwidth or contention if tooling supports it.

### 18.3. Heap and Allocation

- Heap used, committed, reserved, and free.
- Post-GC live set.
- Allocation rate.
- Reclaimed bytes per cycle.
- Promotion/tenuring if generational GC is used.
- Fragmentation and regions needing compaction.
- Concurrent allocation headroom.

### 18.4. Coordination and Barriers

- Safepoint count and wait duration.
- Barrier count or buffer flushes if exposed by the runtime.
- Remembered set/card table size.
- Concurrent mark backlog.
- Mutator utilization or time the application actually gets to run.

Some metrics exist only in specific runtimes or profilers. You do not need all of them; choose metrics that explain the phenomenon under investigation.

## 19. Reading an Example GC Log

Suppose an illustrative log records:

~~~text
GC cycle 42
  initial-pause:       3.2 ms
  concurrent-mark:    28.0 ms
  remark-pause:        5.1 ms
  cleanup:             7.0 ms
  total-wall-time:    43.3 ms
  gc-cpu-time:        31.5 ms
  heap-before:       900 MiB
  heap-after:        540 MiB
  allocation-during: 120 MiB
  reclaimed:         360 MiB
~~~

Interpretation:

- Total wall-clock duration of the cycle is around 43.3 ms.
- Two listed pauses total around 8.3 ms.
- Concurrent mark/cleanup account for the remaining time and can overlap with the application.
- GC CPU time does not necessarily equal wall time because the collector can use multiple workers or run concurrently.
- `heap-after` drops relative to `heap-before`, though one still needs to understand heap used/committed and allocator policy.
- Allocation during GC shows mutators continued allocating during part of the cycle.

This is hypothetical data. Do not assume every collector uses these exact phases or log calculations.

### 19.1. Why Does Total Wall Time Differ from Total Pause?

In concurrent GC, the collector can work while the application runs. Total wall time measures how long the cycle spans; pause time measures the portion where mutators were stopped for GC. GC CPU time measures processing resources consumed by the collector. These three numbers answer three different questions.

## 20. When Should Each Organization Be Preferred?

### 20.1. STW May Fit When

- The workload is batch-oriented or background processing, insensitive to pauses.
- Throughput and simple implementation are prioritized.
- Heap/live set is small enough that pauses stay within budget.
- GC can be scheduled during low-load windows.
- The runtime's STW collector has been measured and meets SLOs.

### 20.2. Incremental May Fit When

- A single long pause must be avoided.
- Collector work can be divided into small slices.
- The application can yield time between slices.
- Budget exists for maintaining metadata and coordination.
- Latency matters, yet hard real-time guarantees are not required.

### 20.3. Concurrent May Fit When

- The application must stay responsive while the heap is scanned.
- Sufficient CPU and memory bandwidth exist for the collector to run concurrently.
- Write/read barriers and metadata overhead are acceptable.
- Large heap/live set makes STW pauses too long.
- Pause latency matters more than absolute throughput.

Do not choose a mode solely by labels like "low-latency" or "concurrent." Benchmark on representative workloads, under peak load and data distributions resembling production.

## 21. Easily Misdiagnosed Scenarios

### 21.1. Short Pauses Yet Requests Remain Slow

Concurrent GC can lower pauses while consuming CPU and memory bandwidth. If CPU saturates, request latency still climbs. Check GC CPU time, application CPU, run queues, and throughput.

### 21.2. Long Pauses Due to Waiting for Safepoints

The collector might need only a few milliseconds while threads take a long time to reach safepoints. Check safepoint logs, native calls, thread states, and code delaying safepoint polling.

### 21.3. Incremental Yet Total GC Time Rises

Many small slices can create coordination overhead, repeat work, or prolong cycles. Check total GC CPU/wall time, slice count, per-slice duration, and allocation rate.

### 21.4. Concurrent Cycle Fails to Finish in Time

If mutators allocate faster than the collector reclaims, the heap can exhaust before the cycle ends. The runtime may trigger allocation stalls, fall back to an STW phase, or report out-of-memory errors. Check allocation rate, live set, marking progress, and headroom.

### 21.5. Pauses Lengthen After Live Set Grows

The collector has more live objects to retain and potentially more references to scan. Increasing heap capacity does not necessarily shorten live-set scan time; examine object counts, graph density, and allocation profiles.

## 22. Tuning: Do Not Tune Just a Single Pause Target Number

Some runtimes allow configuring pause targets, concurrency levels, heap sizes, or worker counts. These parameters typically create trade-offs:

- Lowering the pause target can force the collector to run more often, raising CPU or reducing throughput.
- Larger heaps can reduce GC frequency yet increase footprint and data volume to scan.
- More GC workers can accelerate marking yet contend with the application for CPU.
- Fewer workers can protect CPU for requests yet lengthen cycles.
- Increasing headroom helps concurrent collectors finish yet demands more RAM.
- Capping allocations or queues can ease GC pressure yet surface backpressure earlier.

A responsible tuning process:

1. Define SLOs: latency, throughput, memory limits, and deadlines.
2. Gather baselines under representative workloads.
3. Analyze pauses by phase and distribution, not just averages.
4. Correlate GC CPU, allocation rate, live set, and memory headroom.
5. Change one controlled group of parameters.
6. Repeat the exact same workload and compare both performance and stability.
7. Test under peak load, warm-up, deployment, and memory pressure.

There are no universal GC flags. Settings appropriate on a developer workstation may be unsuitable inside a container with different CPU quotas and memory limits.

## 23. GC and Systems with Strict Deadlines

Incremental or concurrent GC can reduce pauses, yet does not automatically deliver **hard real-time guarantees**. Meeting hard deadlines requires bounding indivisible phases, barrier costs, safepoint latencies, allocation latencies, and OS interactions.

Some systems may choose:

- Bounded heap and object lifetimes.
- Pool/region-based allocation.
- Avoiding allocation in critical sections.
- Region-based or time-budgeted GC.
- Preallocating resources before entering deadline phases.
- Using ownership/explicit memory management on critical paths.
- Monitoring worst-case latency and jitter under adverse conditions.

A collector with a 1 ms average pause can still have a 30 ms outlier. Deadline-bound systems must evaluate worst cases and provable bounds, not averages.

## 24. Not All Memory Management Is GC

Reference counting, explicit allocate/free, arenas/regions, pool allocators, and tracing GC have distinct characteristics. A runtime may combine them.

- **Reference counting:** updates counters when strong references are created/dropped; cycles need weak references or a cycle collector.
- **Explicit management:** the program or subsystem decides when to free.
- **Arena/region:** reclaims in groups when a region or phase finishes.
- **Pool allocator:** reuses blocks by size/type.
- **Tracing GC:** identifies reachable objects from roots and reclaims the rest.
- **Hybrid:** combines multiple approaches by object or resource kind.

STW, incremental, and concurrent are commonly discussed in tracing-collector contexts, yet slicing or overlapping work can also appear in other memory and resource managers. Do not assume every runtime uses tracing GC just because it has a heap.

## 25. Collector Evaluation Checklist

- [ ] Identified which runtime owns GC and which heap/object types are managed.
- [ ] Distinguished pause time, total GC wall time, and GC CPU time.
- [ ] Identified whether each phase of the collector is STW, parallel, incremental, concurrent, or hybrid.
- [ ] Measured p95/p99/max pauses and time to safepoint.
- [ ] Tracked allocation rate, live set, heap committed/reserved, and reclaimed bytes.
- [ ] For concurrent GC, observed barriers, concurrent CPU, and memory headroom if exposed.
- [ ] Checked fallbacks, allocation stalls, or full collections when the collector falls behind.
- [ ] Benchmarked with data distributions, load, and concurrency close to production.
- [ ] Evaluated configuration under CPU quotas, memory limits, and peak load.
- [ ] Avoided inferring memory leaks solely from RSS or committed heap.
- [ ] Put suitable plans in place for strict-deadline paths.

## 26. Misconceptions to Avoid

**"STW means the entire computer stops."** No. The runtime pauses mutators needed for the GC phase; the OS and other components keep running.

**"Parallel GC is concurrent GC."** No. Parallel describes multiple collector workers; concurrent describes the collector running while mutators run.

**"Incremental always runs concurrently with the application."** No. Incremental can split into multiple STW slices, running the application between slices.

**"Concurrent GC has zero pauses."** No. Many concurrent collectors still require initial pauses, remarks, or relocation/synchronization phases.

**"Low pauses mean high throughput."** No. Concurrent collectors can consume CPU and memory bandwidth, slowing down the application.

**"Long GC runs mean a leak."** No. It can stem from a large live set, high allocation rate, heap pressure, barrier overhead, or misconfiguration.

**"Increasing heap always makes GC faster."** No. It can reduce frequency while increasing footprint and the volume of objects to scan.

**"Incremental GC guarantees real-time behavior."** No. Worst-case bounds for every phase and coordination costs are required; slicing alone does not create hard deadline guarantees.

## 27. Key Takeaways

**STW** pauses mutators during a GC phase so the collector operates on a stable state. This can be simple and throughput-efficient, yet pauses can be long.

**Incremental** splits collector work into slices to avoid one large pause block. It can reduce individual pauses, yet still needs cross-slice coordination and does not guarantee pause bounds on its own.

**Concurrent** runs the collector concurrently with mutators. This can reduce long pauses, yet requires barriers or graph mutation tracking mechanisms, consumes extra CPU/bandwidth, and may still require short STW phases.

Remember three more distinctions:

1. **Parallel differs from concurrent:** multiple GC workers can run together inside an STW phase.
2. **Incremental differs from concurrent:** slicing work does not require the collector to run simultaneously with mutators.
3. **Modes can combine:** a collector can use short STWs, incremental work, and concurrent marking in the same cycle.

When evaluating GC, examine pause distributions, throughput, GC CPU, allocation rates, live sets, and memory headroom under realistic workloads. Collection organization is only part of the runtime; the ultimate goal is managing memory in alignment with program and system requirements.
