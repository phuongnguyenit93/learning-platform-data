# Distinguishing GC Phases, Triggers, and Post-Collection Memory

Garbage Collection (GC) is not a single operation that always runs in the exact same sequence. A collection can consist of multiple phases such as identifying reachable objects, processing references, relocating live objects, updating references, reclaiming memory regions, and updating metadata. Some phases pause Java threads at a safepoint; some phases run concurrently with the application. Phase names, how phases are combined, and degree of concurrency depend on the collector and JDK version.

To diagnose GC properly, separate three questions:

1. **Which phase is running?** For example, marking, evacuation, compaction, sweeping, or reference processing.
2. **What triggered the collection?** For example, Eden full, allocation finding no suitable region, occupancy threshold, metadata pressure, explicit GC request, or periodic policy.
3. **How much memory remains after collection?** Distinguish heap used, live objects, committed, reserved, free space, and memory returned to the OS.

A log line such as `512M->180M(1024M)` shows that reported heap usage decreased after the collection within a given capacity. It does not mean the JVM now uses only 180 MB of RAM, nor does it prove all 180 MB is the exact live set across every collector/phase. Read it alongside the collection cause, pause type, phase details, heap region summary, and application metrics.

This lesson is part of the **Heap and GC Configuration** chapter in module RUNTIME_JVM_RUNTIME. The module explores JVM internals from class loading, execution, memory model, and GC to threading and resource management; this lesson focuses on understanding GC phases, triggers, and post-collection memory metrics to explain pauses, allocation pressure, and heap trends.

After this lesson, you will be able to:

- Distinguish marking, reference processing, evacuation/copying, compaction, sweeping, and cleanup.
- Recognize stop-the-world (STW) phases vs. concurrent phases.
- Explain common triggers such as Eden exhaustion, allocation failure, occupancy thresholds, metadata pressure, humongous allocation, and explicit GC.
- Distinguish triggers/causes from collection types and execution phases.
- Read common collection labels in Serial, Parallel, and G1 GC logs.
- Understand conceptually the concurrent phases of ZGC and Shenandoah.
- Interpret pre-/post-GC heap, live set, used, committed, reserved, and reclaimed memory.
- Explain why post-GC heap usage does not drop to 0 and why committed memory may not shrink.
- Combine GC logs, safepoint logs, JFR, and application metrics for investigation.
- Form testable hypotheses rather than jumping to conclusions from a single log line.

## 1. What Does GC Do with Objects?

GC identifies memory occupied by objects no longer needed under Java's reachability rules, then reclaims or reuses that memory. An object is considered reachable if there is a reference path from a GC root through references that the collector treats as keeping objects alive.

GC roots typically include:

- References in Java thread stacks and registers.
- Static references and class-related roots.
- JNI global references and certain native handles.
- Other VM-internal roots.

The collector does not have to keep an object just because it was created. If no valid reference path from roots remains, the object can be reclaimed during an appropriate collection. Conversely, an object stays alive if still reachable through caches, static fields, queues, listeners, `ThreadLocal`, sessions, or another object graph.

### 1.1. Three Distinct Operations

- **Identifying live objects:** finding reachable objects and determining which objects can be reclaimed.
- **Reclaiming memory:** marking free regions, sweeping, or reusing regions.
- **Moving objects:** copying live objects to new locations to reclaim source regions, reduce fragmentation, or compact the heap.

Not every collector moves objects in every collection. Mark-sweep can reclaim dead space without moving live objects; copying/evacuation collectors move live objects; compacting collectors move objects to coalesce free space.

## 2. Common GC Phases

Phase names and boundaries vary across collectors. The concepts below serve as a general model for reading logs, not a mandatory checklist appearing verbatim in every GC event.

| Phase | Purpose | Typical Activities |
|---|---|---|
| Root scanning | Find reachability starting points. | Scanning thread stacks, registers, static/JNI roots. |
| Marking | Mark live objects. | Traversing the object graph, recording reference edges. |
| Reference processing | Handle Soft/Weak/Final/Phantom references. | Detecting special references and enqueuing/clearing per semantics. |
| Evacuation/copying | Relocate live objects out of source regions. | Copying objects to Survivor/target regions and updating references. |
| Compaction | Coalesce live objects to create contiguous free space. | Moving objects and updating addresses/references. |
| Sweeping | Reclaim regions of dead objects. | Scanning marking metadata and placing free regions into free lists/structures. |
| Cleanup/rebuild metadata | Complete bookkeeping. | Updating region states, remembered sets, free lists, or counters. |

### 2.1. Root Scanning

The collector needs to know which references can keep objects alive. Some root scanning requires coordination at a safepoint; some collectors use concurrent stack processing or other techniques to reduce stop times. Details depend on the collector and JDK.

Long root scanning can happen when there are many thread stacks, many roots, or many VM structures to traverse. High thread counts can affect root processing cost, though they are not the sole cause.

### 2.2. Marking

Marking traverses the object graph from roots to mark reachable objects. In tracing collectors, the collector normally follows references from live objects to others and records liveness in bitmaps/metadata.

Marking can:

- Run inside an STW pause, as part of some young/full collections.
- Run concurrently while the application continues executing.
- Have brief STW phases to start or finalize concurrent marking.

Concurrent marking must handle the application continuing to mutate the object graph while GC runs. Write barriers, remembered sets, snapshot-at-the-beginning, or similar mechanisms help the collector preserve correctness. Not all collectors use the exact same algorithm.

### 2.3. Reference Processing

Java has special reference types such as `SoftReference`, `WeakReference`, `FinalReference`, and `PhantomReference`. The collector may need to process them after or during liveness determination.

Reference processing can lengthen collection time if the application creates many reference objects, has many referents to check, or has finalization/cleanup work. Processing references does not mean every referenced object is immediately reclaimed; semantics depend on reference type and reachability state.

### 2.4. Evacuation and Copying

Evacuation copies surviving objects out of collected regions into destination regions. For example, a young collector may copy live objects from Eden and Survivor From into Survivor To or promote them into Old.

Evacuation cost depends on:

- Count and total size of live objects to copy.
- Number of references to scan/update.
- Memory bandwidth and locality.
- Number of GC workers and parallelism.
- Availability of sufficient destination regions.

If the live object ratio is high, the collector has to copy more data and the efficiency of young collection drops. If destination space is insufficient, some collectors can hit evacuation failure or fall back to slower paths.

### 2.5. Compaction

Compaction moves live objects to consolidate free space, reduce fragmentation, and enable larger object allocations. Compaction can be expensive because data must be moved and references updated.

Full GC in some collectors can be mark-compact. Other collectors use evacuation/region relocation or concurrent relocation. Do not assume "Full GC is always a single compact phase"; read collector-specific phases.

### 2.6. Sweeping

Sweeping scans marking metadata to identify regions of dead objects and returns them to free-memory management structures. Mark-sweep keeps live objects in place, though it can accumulate fragmentation without compaction.

### 2.7. Cleanup and Metadata Updates

After processing objects, the collector may update free lists, region states, remembered sets, mark bitmaps, occupancy counters, and internal structures. Some cleanup runs in STW; some runs concurrently or lazily.

## 3. Stop-the-World and Concurrent Phases

**Stop-the-world (STW)** is an interval during which Java application threads pause at a safepoint so the VM can perform an operation requiring a consistent state. Some GC phases run in STW; concurrent collectors try to move as much work as possible outside pauses while still needing brief pauses.

**Concurrent phases** run alongside application threads. They reduce the work required inside a pause, yet still consume CPU and memory bandwidth and can affect throughput/latency.

| Property | STW Phase | Concurrent Phase |
|---|---|---|
| Application threads | Paused at safepoint during the phase/pause. | Can continue executing. |
| CPU usage | GC workers use CPU while the application is stopped. | GC and application contend for CPU. |
| Latency | Directly introduces pauses for requests running on stopped threads. | Can affect latency indirectly via CPU contention and memory bandwidth. |
| Object graph sync | Easier to obtain a consistent snapshot during a pause. | Needs barriers/handshakes/metadata to track concurrent mutations. |
| Log | May show Pause/At Safepoint labels. | May show Concurrent or phase start/end labels. |

### 3.1. Pause Time Does Not Equal Total GC Duration

A concurrent cycle can span seconds while containing only a few brief STW pauses. Total cycle duration and total pause time are two different metrics.

Conversely, a single pause can consist of multiple sub-phases. To understand a long pause, inspect phase breakdowns and safepoint synchronization. Do not measure from cycle start line to cycle end line and call all of it an application pause.

### 3.2. Safepoint Synchronization and GC Work

A long pause can consist of:

- Time waiting for Java threads to reach a safepoint.
- Time the VM operation/GC spends executing work.
- Related cleanup or bookkeeping phases.

If safepoint synchronization is long while GC work is short, find the thread slow to reach the safepoint. If synchronization is short while GC phases are long, focus on marking/evacuation/reference processing/compaction or memory pressure.

## 4. Common Collection Types

Collection names are not completely uniform across collectors. Below is a general guide:

| Type | Typical Scope | Goal |
|---|---|---|
| Young collection | Eden/Survivor or young regions | Reclaim short-lived dead objects and retain/promote live ones. |
| Old collection | Old generation/old regions | Reclaim long-lived dead objects or selected old regions. |
| Mixed collection | Young plus a set of old regions | Collect young and a subset of old regions per policy. |
| Full GC | Broad/whole heap depending on collector | Handle deeper heap pressure; may mark, sweep, compact, or relocate. |
| Concurrent cycle | Concurrent collector phases | Identify live set and/or relocate memory with less STW. |

### 4.1. Young Collection

In generational collectors, young collection typically occurs when Eden or young allocation regions run out of room for upcoming allocations. The collector identifies live objects, reclaims dead regions, and copies live objects to Survivor/Old.

Young collections normally have shorter pauses than full collections, though they are not guaranteed to always be fast. High survivor rates, large object graphs, or expensive root scanning can still make young pauses long.

### 4.2. Mixed Collection in G1

G1 divides the heap into regions. After a concurrent marking cycle, G1 can run mixed collections: collecting young regions alongside a subset of old regions chosen by policy. A mixed collection does not mean collecting the entire Old generation.

G1 can execute multiple mixed pauses to reclaim old regions whose yield aligns with the pause target. Region selection depends on live data, remembered sets, collection sets, and heuristics.

### 4.3. Full GC

Full GC is usually an event requiring careful investigation because it can cause large pauses and process a broad heap scope. However, not every Full GC shares the same trigger or algorithm. Some may be explicitly requested; some stem from allocation/evacuation pressure; some from collector fallbacks or metadata pressure.

Do not conclude "memory leak" solely because a Full GC occurred. Check the cause, pre-/post-heap, old occupancy, allocation rate, and live set across multiple cycles.

## 5. GC Triggers and Causes (Trigger/Cause)

A trigger is the condition causing the collector to start a collection or cycle. A cause is the label/explanation the JVM logs for that event. Triggers and collection types are related, not synonymous: the same young pause type can appear from different allocation pressures, and a trigger can launch a concurrent cycle before a pause occurs.

### 5.1. Eden/Young Generation Full

The standard allocation path places new objects in Eden/young regions. When suitable space runs out, the JVM can trigger a young collection to reclaim dead objects and make room for subsequent allocations.

This is a normal trigger in generational GC. High young GC frequency can reflect a high allocation rate, a small young generation, or a workload creating many short-lived objects; by itself, it does not prove a GC problem.

### 5.2. Allocation Failure or No Suitable Region Found

An allocation failure can happen when the JVM cannot find a suitable region for a new object or cannot complete allocation on the fast path. The collector may try collecting, evacuating, expanding committed heap if headroom remains, or falling back to another path.

Allocation failure does not necessarily mean the Java heap has hit `-Xmx`; fragmentation, contiguous-region requirements, or collector-specific constraints can also matter.

### 5.3. Heap Occupancy Threshold and Concurrent Cycle Triggers

Some collectors start concurrent marking when heap/old occupancy or projected allocations hit a threshold. The goal is to start collecting early enough to reclaim memory before allocation pressure becomes severe.

G1 uses Initiating Heap Occupancy Percent (IHOP) as part of its heuristic for deciding when to begin a marking cycle. Adaptive IHOP can tune the threshold based on observed behavior. Other collectors use their own triggers/heuristics.

A cycle initiation threshold does not mean the heap is already full. It is a predictive/control signal giving GC time to perform concurrent work.

### 5.4. Humongous Allocation and Lack of Suitable Regions

In G1, objects roughly half a region or larger are treated as humongous objects and occupy one or more humongous regions per G1 rules. Allocation may require suitable contiguous regions; if not enough appropriate regions exist, G1 may trigger a collection early.

Humongous allocation pressure must be evaluated by region size, object size, and JDK. Do not apply this term to every collector.

### 5.5. Metadata/Metaspace Pressure

Class loading consumes metaspace. When metaspace hits an allocation threshold/pressure, the JVM can trigger GC to attempt unloading unreachable class loaders/classes and reclaiming metadata.

A log cause may contain `Metadata GC Threshold` or a similar name depending on the JDK. If collections cannot reclaim enough metadata, the application can hit metaspace exhaustion/`OutOfMemoryError`.

Check class loading/unloading, class loader lifecycles, metaspace usage, and references keeping class loaders alive.

### 5.6. Explicit GC Requests

Applications or tools can request GC via `System.gc()`, `Runtime.gc()`, or diagnostic operations. The JVM handles requests per collector policy; `-XX:+DisableExplicitGC` can ignore some explicit requests on HotSpot.

Do not use `System.gc()` as routine memory management. Explicit GC can cause unwanted pauses or cycles, though the effect depends on collector and configuration.

### 5.7. Periodic GC

Some collectors have a periodic GC policy, such as G1 having a periodic collection mechanism when the application is idle under suitable, configured conditions. The goal can be returning memory or performing housekeeping while idle.

Periodic GC is not necessarily triggered by allocation failure. Distinguish this cause in logs from GCs triggered by allocation pressure.

### 5.8. Ergonomics and Collector Policies

The JVM can automatically adjust young/old sizing, worker counts, concurrent cycle thresholds, and other parameters based on pause targets, throughput goals, heap headroom, and observed workload. These decisions are collectively called ergonomics.

A GC event appearing does not necessarily mean the application called anything directly; it can be the outcome of runtime policies/heuristics.

## 6. Reading Cause and Collection Type Separately

A log label can combine pause type and cause. Illustrative examples:

~~~text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Concurrent Start) (G1 Humongous Allocation)
Pause Full (System.gc())
Pause Full (Metadata GC Threshold)
~~~

These are illustrative label patterns; wording and format vary by JDK. Read both the record and the collection context.

| Illustrative Label/Cause | What to Understand |
|---|---|
| Allocation Failure | Allocation could not proceed along the current path; collector needs to reclaim/expand/fall back. |
| G1 Evacuation Pause | A G1 pause performing evacuation; does not by itself state the original cycle cause. |
| G1 Humongous Allocation | Humongous allocation was a factor causing G1 to need collection/space recovery. |
| System.gc() | An explicit GC request occurred; identify the caller or tool issuing it. |
| Metadata GC Threshold | Metaspace/class metadata pressure led to a GC attempt. |
| G1 Periodic Collection | Periodic policy triggered collection, typically tied to idle/periodic behavior. |

The cause label is important evidence, not the full explanation. Examine pre-collection heap state, phase timings, and post-collection results.

## 7. Different Collectors Have Different Phase Models

### 7.1. Serial GC

Serial GC uses a single main GC worker and typically performs collections STW. Young collections typically use copying; old/full collections can use mark-compact.

Logs may record simple pauses and pre-/post-heap values. Detailed phase breakdown depends on log tags/level and JDK.

### 7.2. Parallel GC

Parallel GC uses multiple workers to improve throughput in GC phases. Many collections remain STW; worker counts and phase costs depend on CPU availability, heap size, and workload.

A long pause can result from marking/compaction, large object graphs, promotion pressure, or CPU throttling. Raising worker counts does not necessarily help if CPU quota is already capped or memory bandwidth is the bottleneck.

### 7.3. G1

G1 is a region-based generational collector. Common events:

- Young-only evacuation pauses.
- Concurrent marking cycles with brief STW phases and concurrent phases.
- Mixed collections collecting young plus a set of old regions.
- Full GC/fallback under certain pressure conditions.

G1 can emit logs for Concurrent Mark, Pause Remark, Pause Cleanup, Evacuation, Humongous Allocation, and region counts. Group records sharing the same cycle/GC ID.

### 7.4. ZGC and Shenandoah

ZGC and Shenandoah aim for short pauses by moving most marking/relocation work into concurrent phases and using barriers/metadata to manage object references while the application keeps running.

They still have brief synchronization phases and can suffer allocation stalls or memory pressure if allocation rate outpaces reclamation/relocation capacity. Do not interpret their phase labels using the Eden/Survivor/Old model of G1 or Parallel.

Generational ZGC and other capabilities depend on JDK version. Confirm actual collector flags, runtime version, and log tags.

## 8. Post-GC Memory: Understanding the Metrics

A common mistake is treating post-GC heap usage as total JVM memory or as an exact live-set figure.

| Concept | Meaning |
|---|---|
| Heap used | Amount of heap reported as used by the metric/record at measurement time. |
| Live set | Objects remaining alive/reachable after collection per phase/collector semantics. |
| Reclaimed memory | Memory reclaimed or returned to reusable regions. |
| Heap committed | Portion of heap committed for JVM use. |
| Heap reserved | Virtual address space reserved for the heap. |
| Free/available heap | Free room inside committed heap or allocatable regions per specific metric. |
| RSS | Process pages currently resident in RAM per the OS. |

### 8.1. Used

Heap used normally reflects the heap space considered in use by the metric when recorded. Pre-GC used can be high because it includes dead objects not yet reclaimed. Post-GC used can drop because regions holding dead objects were reclaimed.

Not every `used` record is sampled at the same phase boundary. With concurrent collectors, mid-cycle metrics may reflect pre-/post-phase state rather than the final live set.

### 8.2. Live Set

Live set is the volume of live objects that must remain after collection under the corresponding definition/phase. In practice, live set can be estimated from post-GC occupancy, heap dumps/histograms, or collector-specific metrics.

Not every GC log prints a field named live set. Heap used after a young GC can include uncollected Old generation objects, newly promoted objects, and other regions. Therefore, it is not the entire application live set after full-heap tracing.

### 8.3. Reclaimed Memory

If a pause reports heap usage dropping from 700 MB to 260 MB, the 440 MB difference is the reduction reported in the record. That is not necessarily total bytes of all dead objects across the entire JVM; scope depends on collection and how the metric is recorded.

Reclaimed regions can be reused for new allocations without being immediately returned to the OS.

### 8.4. Committed and Reserved

GC typically reuses memory inside the committed heap. Thus, heap used can drop significantly while committed stays unchanged. The JVM keeps committed memory as headroom for upcoming allocations.

Reserved is the virtual address space set aside up front. Reserved does not mean resident RAM.

### 8.5. RSS and Container Memory

RSS/cgroup memory depends on page residency, native allocations, direct buffers, thread stacks, metaspace, code cache, mapped files, and other components. GC reclaiming Java heap does not guarantee RSS drops immediately.

Some collectors can uncommit heap pages or return memory to the OS per policy; timing and extent depend on collector, flags, idle behavior, and JDK. Do not infer memory was returned to the OS just because heap used fell.

## 9. Why Does Considerable Memory Remain After GC?

Post-collection heap usage does not drop to 0 because:

- Reachable objects must still be retained.
- The Old generation may not have been collected during a young collection.
- Young collections can promote live objects into Old.
- Mixed collections collect only selected old regions.
- Concurrent marking or relocation has not finished yet.
- Humongous objects/regions may still be alive.
- Reference processing or finalization/cleanup may defer reclaiming certain objects.
- Committed heap is retained as reusable space even after used drops.

Example: a young GC reclaims 300 MB of dead objects in Eden while promoting 40 MB of live objects into Old. Heap used drops by about 260 MB in the record; Old occupancy grows by 40 MB. This is normal behavior when objects survive and promote.

## 10. Reading Pre-/Post-GC Heap Lines

An illustrative line:

~~~text
[12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 18.0ms
~~~

How to read it:

| Component | Meaning |
|---|---|
| 12.345s | Uptime per decorator. |
| info | Log level. |
| gc | Tag. |
| GC(42) | Collection event identifier. |
| Pause Young | Pause/collection type. |
| Normal | Subtype/cause context per runtime format. |
| G1 Evacuation Pause | Pause performing evacuation per G1. |
| 512M | Heap usage reported before collection. |
| 180M | Heap usage reported after collection. |
| (1024M) | Heap capacity reported in the record. |
| 18.0ms | Pause duration. |

This is synthetic output for explanation; formats and fields can vary. The 332 MB difference is the heap-usage reduction recorded in the event, not bytes returned to the OS and not necessarily the full-heap live set.

### 10.1. Grouping Lines with the Same GC ID

A collection can emit multiple records sharing `GC(42)`: pause summary, heap regions, phase breakdown, reference processing, and worker timings. Grouping lines by ID helps understand a collection completely.

### 10.2. Do Not Mix Measurement Checkpoints

When comparing before/after, verify:

- Was it measured before or after promotion?
- Was it measured after a young, mixed, or full collection?
- Has the concurrent cycle completed?
- Does heap usage include unreclaimed regions?
- Is capacity the committed heap or another metric capacity per the record?

Do not compare a young GC line with post-full-GC live set as if they shared the same scope.

## 11. Phase Breakdown: Finding Where Time Is Spent

To see details, enable unified logging tags on HotSpot JDK 9+:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Confirm tags/levels on the running JDK:

~~~bash
java -Xlog:help
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

### 11.1. Example Reading Phase Costs

Suppose an illustrative log shows:

| Phase | Duration |
|---|---:|
| Root scanning | 2 ms |
| Object copy/evacuation | 11 ms |
| Reference processing | 1 ms |
| Remembered-set update/scan | 3 ms |
| Other/cleanup | 1 ms |
| Approximate total pause | 18 ms |

In this example, evacuation is the largest portion. Follow-up hypotheses could be high survivor rate, large object graphs, limited memory bandwidth, or a large collection set. Check live bytes, region counts, and GC worker utilization before altering configuration.

If root scanning dominates, check root count, thread count, class/static references, and stack activity. If reference processing is high, inspect reference object counts and cleanup behavior.

### 11.2. Phase Times Do Not Always Sum Linearly

Workers can run in parallel. Logs may report wall-clock phase duration, worker time, or total CPU time; metrics with different semantics cannot be added directly. Read field names and JDK documentation before summing.

## 12. Distinguishing GC Pauses from Concurrent Cycles

An illustrative G1 marking cycle can include:

~~~mermaid
flowchart TD
    A[Occupancy/heuristic trigger] --> B[Pause Young: Concurrent Start]
    B --> C[Concurrent Mark]
    C --> D[Pause Remark]
    D --> E[Concurrent Cleanup]
    E --> F[Pause Cleanup / bookkeeping]
    F --> G[Mixed evacuation pauses]
    G --> H[Cycle complete]
~~~

The diagram is a conceptual model; exact phase details and mixed pause counts depend on G1 version/configuration.

Key points to remember:

- Concurrent Mark runs while application threads can keep running.
- Initial Mark/Remark/Cleanup can include STW pauses.
- Mixed pauses perform evacuation for young and selected old regions.
- A long cycle does not mean the application is paused for the entire cycle.

## 13. Which Trigger Fits Which Symptom?

| Signal in Logs/Metrics | Potentially Related Trigger/Cause | Evidence to Inspect |
|---|---|---|
| Rapidly repeating Young GCs | Eden/young allocation regions full | Allocation rate, Eden size, young GC interval. |
| G1 concurrent cycle starts as old occupancy rises | IHOP/occupancy heuristic | Old region occupancy, IHOP logs, allocation rate. |
| Humongous Allocation | Large object needs suitable regions | Object size, region size, humongous region counts. |
| Metadata GC Threshold | Metaspace pressure | Metaspace usage, class load/unload, class loaders. |
| System.gc() | Explicit request from app/tool | Callers, JFR/monitoring tools, DisableExplicitGC. |
| Periodic collection | Collector periodic policy | JDK/collector flags, idle period, periodic GC logs. |
| Full GC after evacuation failure | Insufficient destination space or heap pressure | Evacuation failure, free regions, fragmentation, live data. |
| Full GC due to allocation failure | Cannot allocate after reclaim/expand attempts | Heap headroom, allocation size, post-GC occupancy. |

One trigger can launch a multi-phase sequence. For example, an occupancy threshold initiates concurrent marking; then remark/cleanup; then mixed pauses reclaim regions. Do not refer to all of those events as the same trigger or the same pause.

## 14. Easily Misread Situations

### 14.1. Heap Used Drops While RSS Does Not

GC can reclaim objects and leave the committed heap ready for reuse. OS pages remain resident; other native allocations can also keep RSS up. Check committed/reserved, NMT, direct buffers, and cgroup metrics.

### 14.2. Heap Used Remains High After Young GC

Young GC only collects the young generation. Live or uncollected Old objects still occupy the heap. Some live young objects may promote, raising Old occupancy.

### 14.3. Full GC Reclaims Very Little Memory

Most of the heap may be live objects, or references from caches/statics/queues/`ThreadLocal` may be keeping objects alive. The collector could also be dealing with fragmentation or region reclamation limits. A heap histogram/dump and retained paths are needed to confirm.

### 14.4. Concurrent Cycle Stretches While Pauses Are Short

The collector is doing substantial concurrent work. That may keep pause latency low while still consuming CPU and memory bandwidth. Inspect concurrent cycle duration, CPU saturation, and allocation stalls.

### 14.5. Long Pauses Despite a Small Heap

Pause duration does not depend solely on heap size. Root scanning, object graph shape, reference processing, synchronization, CPU throttling, memory bandwidth, and collector phases all have an impact.

## 15. Workflow for Investigating a GC Event

1. **Verify the runtime:** JDK vendor/version, collector, heap flags, and container CPU/memory limits.
2. **Identify the incident window:** use wall-clock time and uptime to align logs.
3. **Locate the collection ID:** gather all records sharing the GC ID.
4. **Read the cause:** allocation failure, occupancy, humongous, metadata, explicit, or periodic.
5. **Read the collection type:** young, mixed, full, or concurrent cycle.
6. **Separate STW from concurrent:** determine the actual application pause.
7. **Read phase breakdown:** root scan, mark, reference processing, evacuation, compaction, cleanup.
8. **Read before/after heap:** distinguish used, committed, reserved, and region occupancy.
9. **Compare across cycles:** see whether live set/old occupancy is rising or stable.
10. **Correlate application metrics:** throughput, p95/p99 latency, request rate, and error rate.
11. **Correlate OS metrics:** CPU throttling, RSS, cgroup memory, and I/O.
12. **Form hypotheses:** e.g., high allocation rate, high survivor rate, class metadata pressure, or object retention.
13. **Gather more evidence:** JFR, heap histogram/dump, NMT, or thread dump based on the hypothesis.
14. **Change one factor and re-measure:** compare on the same workload and observation window.

## 16. Collecting with Unified GC Logging

On HotSpot JDK 9+, a baseline can use:

~~~bash
java -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

When phase detail is needed:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,gc+ergo=debug:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Tags can vary by build; check:

~~~bash
java -Xlog:help
~~~

JDK 8 uses legacy GC logging flags such as `-Xloggc`, `-XX:+PrintGCDetails`, and related options; `-Xlog` unified logging is JDK 9+ syntax.

### 16.1. Runtime Diagnostics

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

Available commands depend on JDK and attach permissions. Use `jcmd <pid> help` to verify. `GC.heap_info` gives a runtime heap snapshot; thread dumps help investigate thread/safepoint issues but do not replace GC phase logs.

## 17. Combining JFR and Metrics

JFR can provide events for GC, heap summaries, GC phases, allocations, CPU samples, thread activity, and safepoints depending on JDK/profile. Inspect metadata before filtering:

~~~bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=120s filename=gc-analysis.jfr
jfr summary gc-analysis.jfr
jfr metadata gc-analysis.jfr
~~~

Some events that can be helpful if supported by the runtime:

- `jdk.GarbageCollection`: collection event/cause per metadata.
- `jdk.GCHeapSummary`: heap summary at GC-related checkpoints.
- `jdk.GCPhasePause`: pause phase info.
- `jdk.GCPhaseConcurrent`: concurrent phase info.
- `jdk.SafepointBegin`/`jdk.SafepointStateSynchronization`: safepoint events depending on version.

Do not assume every event is enabled or shares exact names across all JDKs. JFR events can be sampled/thresholded; do not treat a recording as complete evidence of every allocation or every phase.

Correlating sources:

| Source | Question |
|---|---|
| GC log | Which collection, which cause, which phase, and what pre-/post-heap? |
| Safepoint log | How long did waiting for threads and the VM operation take? |
| JFR | Which allocation, CPU, thread, and GC events coincided? |
| Application metrics | Were request latency/throughput affected? |
| OS/container metrics | Did CPU throttling or memory pressure occur? |
| Heap dump/histogram | Which objects/classes retain heap after collection? |

## 18. Incident Analysis Example

Suppose a service shows these observations:

- Young GC occurs more frequently as request rate climbs.
- G1 concurrent marking cycles start as Old occupancy approaches the threshold.
- Mixed pauses show the evacuation phase growing from 8 ms to 25 ms.
- Heap used after mixed collection drops from 1.4 GB to 1.0 GB.
- Committed heap remains at 2 GB and RSS is nearly unchanged.

A controlled interpretation:

1. Higher request rate can increase allocation rate, filling young regions faster.
2. Rising Old occupancy can trigger concurrent marking via the IHOP heuristic.
3. Longer evacuation phase suggests more live bytes or more reference/region work; verify with region counts and phase detail.
4. Heap used dropped 400 MB in the event, while committed remained 2 GB because the JVM retains heap capacity for reuse.
5. Stable RSS does not contradict heap reclamation because committed pages may remain resident and the process also holds native memory.
6. Compare post-GC old/live occupancy across multiple cycles; if it rises steadily, investigate object retention. If stable, it may be a normal workload peak.

There is not enough data to conclude a memory leak or that the heap needs enlarging. Next steps are pairing allocation profiling/JFR, heap histogram or dump, request mix, and downstream metrics.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| GC is a single phase. | A collection/cycle can consist of multiple phases with varying STW/concurrent execution. |
| Concurrent cycle means zero pauses. | Concurrent collectors may still require brief STW pauses. |
| GC cycle duration equals application pause time. | Concurrent phases can run while the application keeps working. |
| Every young GC is fast. | Live object ratio, roots, reference processing, and CPU/memory bandwidth can make pauses long. |
| Full GC is always caused by heap hitting Xmx. | Explicit requests, metadata pressure, fallbacks, and collector-specific conditions can also trigger it. |
| Cause label and collection type are the same thing. | Cause explains the trigger; type/phase describes the work being performed. |
| `512M->180M` means 332 MB of RAM was returned to the OS. | It is the reported reduction in heap usage; committed/RSS may not decrease. |
| Heap used after young GC is the full live set. | Old generation and uncollected regions may still hold live/dead objects. |
| Heap committed must drop after GC. | The JVM can keep committed memory as headroom. |
| Long pauses always mean the heap is too small. | They can stem from root scanning, evacuation, reference processing, safepoint sync, or CPU throttling. |
| No Full GCs means the heap is healthy. | Concurrent cycles and allocation stalls can still cause problems. |
| Adding GC workers always reduces pauses. | CPU quotas, memory bandwidth, and contention can limit gains. |

## 20. Checklist for Reading Phases, Triggers, and Post-GC Memory

1. Which JDK version/vendor and collector are running?
2. Is the event a young, mixed, full, or concurrent cycle?
3. Which trigger does the cause label indicate?
4. Was there an explicit GC or periodic policy?
5. Which phases are STW and which are concurrent?
6. Did safepoint synchronization take a significant share of time?
7. Was root scanning, marking, reference processing, evacuation, or compaction the costly part?
8. To which phase boundary do pre-/post-heap values belong?
9. Is the `used` difference reclamation within that collection's scope?
10. Did heap committed/reserved change?
11. Is Old occupancy/live set growing across multiple cycles?
12. Is there promotion pressure, humongous allocation, or metadata pressure?
13. Are RSS/cgroup memory moving differently from heap metrics?
14. Do JFR and application metrics confirm an impact on request latency?
15. Has the hypothesis been verified with heap/JFR/OS evidence?

## 21. Self-Check

**Scenario 1:** The GC log records `Pause Young (Normal)`. What likely triggered the collection?

**Hint:** Usually young allocation regions/Eden lacked space for the next allocation; verify the exact cause and collector logs.

**Scenario 2:** A G1 concurrent marking cycle lasts 3 seconds, yet total STW pauses are only 40 ms. Was the application stopped for 3 seconds?

**Hint:** No. Concurrent phases run while application threads can continue; only the pauses count toward STW pause time.

**Scenario 3:** A pause reports `700M->250M(2G)`. Can you conclude 450 MB was returned to the OS?

**Hint:** No. Heap used decreased in the record; committed heap may still be 2 GB and RSS may be unchanged.

**Scenario 4:** After a young GC, Old occupancy rises. Is it necessarily a leak?

**Hint:** No. Surviving objects can be promoted from young to Old. Monitor across multiple cycles and check the live set.

**Scenario 5:** GC pause is long while the GC phase is short and safepoint synchronization is long. What should you investigate?

**Hint:** Threads slow to reach a safepoint, native/CPU-bound code, or thread state; use safepoint logs, thread dumps, and JFR.

**Scenario 6:** The log records `Metadata GC Threshold`. Which metrics should you inspect?

**Hint:** Metaspace, classes loaded/unloaded, class loader lifecycles, and references keeping class loaders alive.

**Scenario 7:** G1 reports `humongous allocation`. What should you check?

**Hint:** Object/array sizes, region size, humongous region occupancy, and allocation patterns.

**Scenario 8:** Heap used after full GC stays stable across many cycles while RSS increases. Where could the cause lie?

**Hint:** Native libraries/JNI, direct buffers, thread stacks, metaspace, code cache, mappings, or OS/container accounting; cross-check NMT and OS tools.

## Conclusion

To read GC accurately, distinguish execution phases, triggers, and post-collection memory state. Marking identifies live objects; reference processing handles special references; evacuation/copying moves objects; compaction coalesces free space; sweeping reclaims dead regions; cleanup updates metadata. A collection can combine STW and concurrent phases, so cycle duration does not equal application pause time. Triggers can come from Eden/young exhaustion, allocation failure, occupancy heuristics, humongous allocation, metadata pressure, explicit requests, or periodic policies. After GC, heap used can drop while committed and RSS stay unchanged; live objects, promotions, and uncollected regions still occupy the heap. Read all records sharing a GC ID, causes, phase timings, heap/region summaries, and safepoint timings, then cross-check JFR, application metrics, and OS memory before concluding a leak or changing configuration.
