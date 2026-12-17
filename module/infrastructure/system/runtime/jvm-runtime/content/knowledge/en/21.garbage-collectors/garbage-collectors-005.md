# G1 Marking Cycle, Young Collection, and Mixed Collection

## Lesson Objectives

After this lesson, you will be able to:

- Explain region-based heaps and how G1 classifies Eden, Survivor, Old, and Humongous regions.
- Describe a young collection and why it is a stop-the-world (STW) evacuation phase.
- Explain the role of concurrent marking in identifying old regions with high garbage to reclaim.
- Explain the main phases of a marking cycle: concurrent start, concurrent root region scan, concurrent mark, remark, and cleanup.
- Distinguish young collection from mixed collection and understand how G1 selects old regions into the collection set.
- Explain remembered sets, card tables, write barriers, and SATB in G1 operations.
- Read GC logs to identify young pauses, concurrent marking cycles, remark, cleanup, and mixed pauses.
- Analyze the relationships among pause-time target, allocation rate, live set, evacuation reserve, and old-generation reclamation capacity.

## 1. G1 Organizes the Heap by Regions

G1 (Garbage-First) is a garbage collector aimed at balancing throughput and pause times. Instead of dividing the heap into one fixed-size young space and one fixed-size old space, G1 divides the Java heap into many equal-sized **regions**. The region is the primary management unit G1 uses to decide where to allocate, mark, and reclaim.

At any given point in time, regions are classified by role:

- **Eden:** where most new objects are allocated.
- **Survivor:** holds objects that survived one or more young collections.
- **Old:** holds objects that have lived long enough or were promoted from the young generation.
- **Humongous:** used for very large objects, typically at least half a region in size; the object occupies a contiguous sequence of regions.
- **Free:** region not currently in use and available for allocation or other runtime purposes.

Eden, Survivor, and Old areas are logical classifications over regions; they are not fixed contiguous address ranges like the traditional generational heap mental model.

```mermaid
flowchart TB
    H[G1 Java heap] --> R1[Region 1: Eden]
    H --> R2[Region 2: Eden]
    H --> R3[Region 3: Survivor]
    H --> R4[Region 4: Old]
    H --> R5[Region 5: Old]
    H --> R6[Region 6..n: Free / Humongous]
    R1 -->|Young collection| S[Evacuation]
    R2 -->|Young collection| S
    R3 -->|Young collection| S
    S -->|Still surviving| R3
    S -->|Promote| R4
    S -->|Reclaim old regions| F[Free regions]
```

This diagram illustrates how regions can change roles across collections; it does not depict a fixed layout or imply that every object goes through the exact same age count.

### 1.1. Why Do Regions Make G1 Flexible?

G1 can choose a subset of regions to collect instead of collecting the entire old generation in every collection. It estimates live data volume and processing cost per region to prioritize regions that can yield substantial memory reclamation at an appropriate cost.

The name "Garbage-First" refers to the strategy of prioritizing old regions with high garbage ratios when selecting mixed collections. G1 must still satisfy young-generation reclamation needs and ensure enough free regions for allocation and evacuation.

### 1.2. Region Size and Humongous Objects

G1 chooses the region size during heap initialization, typically a power of two within the range supported by the JVM. Configuration and region details can be viewed in GC logs. Do not assume regions always have the same fixed size across applications or JDKs.

Objects roughly half a region or larger are typically treated as humongous. G1 allocates them in a contiguous run of humongous regions. Such objects can cause fragmentation pressure and affect the ability to find suitable free space; inspect humongous allocation logs if anomalies appear.

## 2. G1 Young Collection

### 2.1. When Does a Young Collection Occur?

New objects are normally allocated into Eden regions. When Eden regions are filled to the point where reclamation is needed, G1 performs a **young collection** to process the Eden and Survivor regions in the collection set.

G1 young collection is an STW evacuation phase:

1. The JVM brings application threads to a safepoint.
2. G1 identifies roots and references relevant to the collection set.
3. GC workers locate live objects in the selected Eden/Survivor regions.
4. Live objects are copied to suitable Survivor or Old regions.
5. Successfully evacuated source regions are reclaimed and become free regions.
6. The JVM resumes application threads.

G1 can use multiple GC workers in parallel during the pause. Thus, a young collection is STW, yet evacuation itself is usually performed in parallel.

### 2.2. Where Are Surviving Objects Moved?

Objects surviving a young collection can be:

- Copied to a Survivor region if they remain within their young-generation lifetime phase.
- Promoted to an Old region when age criteria are met or when G1 policy/capacity requires it.
- Handled by special rules if they are humongous objects.

Object age and tenuring thresholds are dynamically adjusted by the runtime based on heap state and collector policy. Do not assume every object surviving a fixed number of young GCs is always promoted at a fixed age.

### 2.3. Collection Set

The **collection set (CSet)** is the set of regions selected for collection in a pause. For a young collection, the CSet primarily contains Eden and Survivor regions needing evacuation. G1 gathers incoming references pointing into these regions to identify live objects that must be copied.

Old regions are not selected into a normal young-only collection. They can be included in the CSet during mixed collections once marking provides information on live data volume in the old generation.

### 2.4. Why Does Young Collection Need a Remembered Set?

An object in an old region can point to an object in a young region. If G1 only scanned direct roots and objects inside the CSet, it could miss references originating from old regions.

G1 maintains a **remembered set (RSet)** per region to record references from other regions pointing into that region. During a young collection, remembered sets help locate old-to-young references without scanning the entire old generation at every pause.

Remembered sets are built and updated using card tables, write barriers, and refinement activities. They are auxiliary metadata for finding incoming references; they are not a complete list of live objects and do not replace marking.

## 3. Concurrent Marking: Identifying Reclaimable Old Regions

Young collections reclaim dead objects in young regions. To select old regions for mixed collections, G1 must estimate which objects remain live in the old generation. This work is performed through a concurrent marking cycle.

### 3.1. When Does G1 Trigger a Marking Cycle?

G1 starts a marking cycle when old-generation occupancy and predictive policy indicate marking is needed to prepare for old-region reclamation. The trigger threshold is governed by adaptive IHOP (Initiating Heap Occupancy Percent) in modern JDKs.

`-XX:InitiatingHeapOccupancyPercent` can influence the initial threshold/trigger condition in applicable configurations, but when adaptive IHOP is active, G1 adjusts the threshold based on runtime data. Do not treat a single fixed number as the exact point where marking always begins.

### 3.2. Initial Mark / Concurrent Start

In G1, initial mark is normally combined with a young collection. GC logs may show `Pause Young (Concurrent Start)` or a similar label depending on the version.

This is still an STW pause. G1 establishes the initial state required for concurrent marking and starts the marking cycle. Piggybacking initial mark onto a young pause avoids taking a separate pause solely for this step.

### 3.3. Concurrent Root Region Scan

After initial mark, G1 scans root regions—typically associated with Survivor regions—to find objects referenced from those regions into the old generation. This is a concurrent phase: application threads continue running while GC workers process them.

G1 must complete the root region scan before certain subsequent marking phases finish or proceed. If this phase is delayed, the marking cycle can stretch out.

### 3.4. Concurrent Marking

G1 traverses the object graph to identify objects reachable under the logical snapshot at marking start. Meanwhile, the application can continue modifying references and allocating new objects.

G1 uses an SATB (Snapshot-at-the-Beginning) barrier to record overwritten references during marking. This ensures the collector does not miss objects that the initial snapshot must consider reachable.

Because SATB may preserve some objects that became unreachable after the snapshot, certain garbage objects might only be reclaimed in a later cycle. This phenomenon is often called floating garbage. It is a trade-off to keep concurrent marking correct while mutators continue modifying the object graph.

### 3.5. Remark

After concurrent marking, G1 must finish remaining work, drain SATB buffers, and reach a consistent marking result. The **Remark** phase is STW.

During this pause, G1 processes references recorded during concurrent marking, completes marking, and updates needed metadata. Remark duration depends on the number of references/buffers to process, the object graph, and runtime state.

### 3.6. Cleanup

After remark, G1 performs cleanup to finalize marking-cycle bookkeeping, identify reclaimable regions, and prepare data for mixed collections. Cleanup may include a short STW step plus other work; exact representation depends on the JDK.

Cleanup does not mean G1 immediately reclaims the entire old generation. It prepares information so G1 can choose old regions in subsequent mixed collections.

## 4. Main Phases of the Marking Cycle

```mermaid
flowchart TD
    A[Old occupancy / IHOP trigger] --> B[Initial Mark: STW, usually piggybacked on Young Pause]
    B --> C[Concurrent Root Region Scan]
    C --> D[Concurrent Mark]
    D --> E[Remark: STW]
    E --> F[Cleanup: bookkeeping and queuing regions]
    F --> G{Suitable old regions remaining?}
    G -->|Yes| H[Mixed Collections]
    H --> G
    G -->|No| I[Continue Young Collections]
```

This is a conceptual flow. G1 can interleave young pauses, concurrent refinement, and other runtime activities; exact cycles vary by workload, JDK, and configuration.

| Phase | Typical Mode | Purpose |
|---|---|---|
| Initial mark / Concurrent Start | STW, typically attached to a young pause | Establishes initial snapshot/marking state |
| Concurrent root region scan | Concurrent | Scans roots from relevant regions, especially Survivor regions |
| Concurrent mark | Concurrent | Traverses object graph and marks objects reachable under SATB |
| Remark | STW | Completes marking and processes remaining barrier data |
| Cleanup | May include a short STW step and bookkeeping | Finalizes region info, prepares mixed collection selection |
| Mixed collection | STW, evacuation usually parallel | Collects young regions and a chosen set of old regions |

## 5. G1 Mixed Collection

### 5.1. What Is a Mixed Collection?

After a marking cycle finishes and G1 has information about old regions, the collector can perform **mixed collections**. Each mixed pause typically collects:

- Eden regions needing collection.
- Current Survivor regions needing processing.
- A subset of old regions selected because they yield sufficient reclaimable memory within the pause budget.

A mixed collection is still an STW evacuation pause. G1 can use multiple GC workers to copy live objects out of selected regions. It does not mean the entire old generation is collected in one pass.

### 5.2. How Does G1 Select Old Regions?

G1 estimates the amount of live data and garbage in each old region. Regions with a high garbage ratio typically offer high memory reclamation at lower live-object copying cost.

Selection is also influenced by:

- Pause-time target.
- Predicted processing time for the region and its remembered set.
- Number of regions that can fit into the CSet.
- Heap headroom and free-region needs for allocation/evacuation.
- Mixed collection policy and configured thresholds.

Therefore, "Garbage-First" is not simply sorting by fewest live objects and collecting everything. G1 balances reclamation payoff against processing cost within the target pause budget.

### 5.3. Mixed Collection Runs Across Multiple Pauses

G1 usually collects old regions over a sequence of mixed pauses, each taking a portion into the CSet. After each pause, successfully evacuated regions become free regions; live objects are copied elsewhere.

Once no suitable old regions remain or reclamation payoff no longer meets policy thresholds, G1 can end the mixed collection sequence and resume regular young collections until the next marking cycle.

### 5.4. Why Not Collect the Entire Old Generation Immediately?

Putting too many old regions into a single CSet can cause the pause to exceed the target due to live-object copy volume, large remembered sets, or increased reference processing. Spreading work across multiple mixed pauses helps G1 keep pauses bounded, even though total old-generation reclamation spans several cycles.

## 6. Collection Set, Remembered Set, and Card Table

### 6.1. The Collection Set Determines Which Regions Are Evacuated

In a pause, G1 builds a CSet consisting of regions to process. Young pauses pick young regions; mixed pauses add selected old regions. Live objects inside the CSet must be copied to destination areas.

Copying requires knowing every reference from outside the CSet pointing into objects inside the CSet. This is where remembered sets play a crucial role.

### 6.2. Card Table

G1 uses a card table to divide the heap into small cards and track areas where references were modified. When the application writes a reference, a write barrier can mark the corresponding card as dirty. GC refinement threads process dirty cards and update remembered sets.

Conceptual workflow:

1. Mutator writes a reference field.
2. Write barrier marks the relevant card.
3. Refinement processes the card and identifies cross-region references.
4. Target region's remembered set is updated.
5. When the target region enters the CSet, G1 uses its RSet to locate incoming references to examine.

An RSet is not an exact per-object list of every reference at all instants; it is a tracking structure for cross-region references with appropriate processing and filtering mechanisms.

### 6.3. Large Remembered Sets Can Make Pauses Expensive

If a region has many incoming references or many cards needing processing, remembered set scanning cost during an evacuation pause can rise. This can lengthen a pause even when only a modest number of regions are collected.

Detailed GC logs can reveal time spent in remembered set scanning, root scanning, object copying, and other phases. Read phase breakdowns instead of looking only at the total pause line.

## 7. SATB and Correctness of Concurrent Marking

### 7.1. Snapshot-at-the-Beginning

SATB treats the set of objects reachable at the start of marking as the logical snapshot that must be preserved for that cycle. While the application runs, a field may be overwritten from an old reference to a new reference.

If GC only inspected current references after the field changed, it might miss an object belonging to the initial snapshot. The SATB pre-write barrier records the old reference when needed so GC still processes that object.

### 7.2. Floating Garbage

Because the logical snapshot can preserve objects that became unreachable after marking started, GC may treat some objects as live for the current cycle even though they are now garbage. They are reclaimed in a later cycle if no longer reachable.

This is not a memory leak. It is a consequence of the concurrent marking algorithm and avoids stopping the application throughout object graph traversal.

### 7.3. SATB and Remembered Sets Solve Different Problems

- SATB supports the correctness of concurrent marking while references change.
- Remembered sets record cross-region references so G1 can collect a subset of regions without scanning the whole heap.
- Card tables and refinement support updating remembered sets when mutators write references.

These mechanisms can appear together in a cycle, yet their purposes are not interchangeable.

## 8. What Happens If Evacuation Runs Out of Space?

Evacuation requires free regions to copy live objects out of the CSet. G1 must maintain sufficient free regions and reserve for this need.

If more live objects need copying than predicted or suitable destination regions run out, an evacuation failure can occur. G1 may have to handle the situation by leaving some objects/regions incompletely evacuated and performing recovery actions; in severe cases, a Full GC can occur.

Causes to examine:

- Rapidly growing live set.
- Heap nearly full, with insufficient free regions or evacuation reserve.
- High allocation rate while concurrent marking/mixed cycles fail to keep up.
- Humongous allocations pressuring the search for contiguous region runs.
- Mixed collections selecting too much work relative to predictions or shifting heap state.

Do not jump immediately to enlarging the heap or tweaking every mixed threshold. First read logs to determine the failure type, before/after occupancy, live set, humongous allocations, and allocation rate.

## 9. Reading G1 GC Logs

### 9.1. Enabling Logs

On JDK 9 and later, enable GC and phase logs:

```bash
java -Xlog:gc*,gc+phases=debug,gc+heap=info:file=g1.log:time,uptime,level,tags -jar application.jar
```

`debug` level for phases can produce verbose logs. Weigh log volume and I/O overhead in production environments.

### 9.2. Identifying Young Collection

A G1 log line may look like:

```text
[info][gc] GC(10) Pause Young (Normal) (G1 Evacuation Pause) 512M->190M(2048M) 9.5ms
```

High-level meaning:

- `Pause Young`: a young collection pause.
- `G1 Evacuation Pause`: G1 is evacuating selected regions.
- `512M->190M`: occupancy before and after the event in that version's log format.
- `2048M`: heap capacity at the time of logging.
- `9.5ms`: pause duration.

This is an illustrative log. Exact format varies by JDK and logging configuration.

### 9.3. Identifying Concurrent Start and Marking Cycles

Initial mark is typically combined with a young pause. Logs may display:

```text
[info][gc] GC(20) Pause Young (Concurrent Start) (G1 Evacuation Pause) 700M->250M(2048M) 12.0ms
[info][gc] GC(21) Concurrent Mark Cycle
```

The `Concurrent Start` line indicates this young pause also initiated a marking cycle. It is still an STW pause. The next line marks the start of the concurrent marking cycle; subsequent concurrent phases do not mean the application stops throughout the cycle.

### 9.4. Identifying Marking Phases

Some log lines may look like:

```text
[info][gc] GC(21) Concurrent Scan Root Regions 4.2ms
[info][gc] GC(21) Concurrent Mark 82.1ms
[info][gc] GC(21) Pause Remark 300M->300M(2048M) 2.8ms
[info][gc] GC(21) Pause Cleanup 300M->300M(2048M) 1.1ms
[info][gc] GC(21) Concurrent Mark Cycle 103.7ms
```

Phase names and timings only illustrate how to identify them. `Concurrent Scan Root Regions` and `Concurrent Mark` are concurrent work; `Pause Remark` and certain cleanup steps are STW pauses. The total `Concurrent Mark Cycle` is not total STW time.

### 9.5. Identifying Mixed Collection

A mixed pause may be logged as:

```text
[info][gc] GC(30) Pause Young (Mixed) (G1 Evacuation Pause) 900M->520M(2048M) 18.4ms
```

`Pause Young (Mixed)` denotes an evacuation pause containing young regions plus selected old regions in the CSet. It does not mean the entire old generation was collected.

### 9.6. Inspecting Phase Breakdowns

When a mixed pause is long, enable phase logging to see whether time goes into:

- Scanning remembered sets.
- Scanning roots and object references.
- Copying/evacuating objects.
- Code root processing, if present.
- Termination and work balancing across GC workers.
- Cleanup steps or metadata updates.

Exact phase names vary by JDK. The goal is to find the step dominating pause time rather than simply increasing the pause target.

## 10. Tracking G1 Cycles with JFR and JDK Tools

### 10.1. Java Flight Recorder

JFR can record GC pauses, GC phases, heap summaries, allocations, CPU, and thread events. Start a recording:

```bash
jcmd <pid> JFR.start name=g1-cycle settings=profile duration=120s filename=g1-cycle.jfr
```

Open the file in Java Mission Control and correlate:

- Timestamps of young pauses and mixed pauses.
- Concurrent marking cycle durations.
- Allocation rate and top allocating classes.
- CPU load of application and GC threads.
- Pause duration and correlation with latency.

Event names, fields, and detail depend on JDK/settings. JFR adds timeline and CPU context; GC logs are often easier for reading G1 phase sequences in detail.

### 10.2. `jcmd` and Heap Information

Useful commands:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> Thread.print -l
```

- `GC.heap_info` shows heap information at the time of query.
- `VM.flags` records runtime options related to G1.
- `Thread.print -l` shows thread states/stacks when unusual pauses or contention occur.

These are snapshots and do not replace continuous GC logs. Check exact syntax for your running JDK with `jcmd <pid> help`.

## 11. Key Metrics When Evaluating G1

| Metric | Question to Answer |
|---|---|
| Young pause frequency | How fast is the application allocating and how often is Eden reclaimed? |
| Young pause duration | How long do evacuation, roots, and remembered sets take? |
| Concurrent marking duration | How long does G1 take to identify reclaimable old regions? |
| Remark/Cleanup pauses | Do finishing marking and bookkeeping create noticeable pauses? |
| Mixed pause duration | Do selecting old regions and evacuating them stay within the pause target? |
| Old occupancy after mixed | Are mixed collections reclaiming enough old space? |
| Free regions / evacuation reserve | Is there enough space to copy live objects and serve allocations? |
| Allocation rate | Is the application allocating faster than GC can reclaim? |
| Humongous allocation | Are large objects causing continuous region pressure or Full GCs? |
| GC worker CPU | How much CPU is GC consuming and is it quota-limited? |

Do not optimize around a single isolated metric. For example, shorter pauses accompanied by steadily rising old occupancy can signal that G1 is not reclaiming enough old space; a long concurrent cycle with spare CPU may be acceptable if latency meets targets.

## 12. Common G1 Parameters and How to Interpret Them

G1 has many ergonomic policies that self-adjust to the workload. Change parameters only after reading logs and forming a clear hypothesis.

| Option | High-Level Role | Notes |
|---|---|---|
| `-XX:MaxGCPauseMillis` | Soft pause-time goal for G1 | Not a hard upper bound; collector can exceed the goal |
| `-XX:InitiatingHeapOccupancyPercent` | Initial occupancy threshold for starting marking | Adaptive IHOP can adjust the threshold at runtime |
| `-XX:G1HeapRegionSize` | Sets region size | Usually left to JVM auto-selection unless measured data justifies change |
| `-XX:G1MixedGCLiveThresholdPercent` | Live-percentage cap for a region to qualify for mixed collection | Affects the set of eligible old regions |
| `-XX:G1HeapWastePercent` | Waste/reclaimable threshold governing mixed collection continuation | Can affect when the mixed phase stops |
| `-XX:G1MixedGCCountTarget` | Target count of mixed collections in a post-marking sequence | A policy target, not an exact guarantee |
| `-XX:G1OldCSetRegionThresholdPercent` | Limit on old-region proportion in the collection set | Affects old-work volume per mixed pause |

Names, defaults, mutability, and interpretation of some flags vary across JDKs. Inspect `java -XX:+PrintFlagsFinal -version` or `jcmd <pid> VM.flags` on the exact runtime. Do not copy a set of flags from another system without re-measuring.

## 13. Common Problems in G1

### 13.1. Young Pauses Too Frequent

Causes may include a high allocation rate, small Eden relative to workload, or many surviving objects. Inspect allocation profile, bytes/operation, young pause frequency, and survivor/promotion behavior. Increasing the heap can reduce frequency in some cases, but does not solve allocation churn.

### 13.2. Concurrent Marking Not Keeping Up

If the old generation grows rapidly while marking cycles drag on, G1 may run out of time to prepare mixed collections. Check CPU quota, concurrent worker activity, allocation rate, live set, and IHOP behavior. A CPU-bound workload can starve concurrent GC of CPU even on a machine with many nominal cores.

### 13.3. Long Mixed Pauses

Mixed pauses can lengthen due to many old regions in the CSet, heavy live data copying, large remembered sets, or worker imbalance. Read phase breakdowns to determine whether RS scan, object copy, or another step dominates time.

### 13.4. Old Occupancy Not Dropping Enough

If mixed collections run yet old occupancy remains high, possible causes include:

- Old regions have high live-data percentages so few qualify for collection.
- Each mixed pause selects only a few old regions due to the pause target.
- Object graphs have many references making evacuation costly.
- New allocations/promotions offset the reclaimed memory.
- Concurrent marking or the mixed sequence has not completed yet.

Distinguish a genuinely large live set from unselected garbage. A heap dump helps analyze live objects; GC logs show reclamation progress across pauses.

### 13.5. Humongous Allocations and Evacuation Pressure

Large objects can require contiguous sequences of regions. If humongous allocations occur frequently, G1 can struggle to find suitable space, occupancy can spike, or unusual collections can trigger. Use GC logs with humongous allocation details and JFR allocation profiles to locate classes/call paths allocating large objects.

## 14. Workflow for Reading a Real Marking Cycle

When investigating G1, follow this sequence:

1. **Confirm runtime:** record JDK version, collector, heap size, region size, and effective flags.
2. **Locate young pauses:** count frequency, duration, and pre/post occupancy.
3. **Locate concurrent start:** identify which young pause initiated the marking cycle.
4. **Track marking phases:** root region scan, concurrent mark, remark, and cleanup.
5. **Assess marking outcome:** check which old regions were evaluated and qualified for mixed collection.
6. **Track mixed pauses:** record selected old region count, pause duration, and occupancy after each pause.
7. **Correlate remembered sets:** check scan/refinement times if mixed pauses are long.
8. **Check headroom:** inspect free regions, humongous allocations, evacuation failures, and allocation rate.
9. **Correlate CPU/latency:** use JFR, OS/container metrics, and request latency to understand trade-offs.
10. **Change one factor in a controlled way:** re-measure on the same workload before keeping changes.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| G1 splits the heap into two fixed young and old strips | G1 divides the heap into regions; each region is assigned a role dynamically |
| G1 young collection is concurrent | Young evacuation pauses are STW; GC workers can run in parallel |
| Concurrent marking pauses the application for the entire cycle | Concurrent phases run while the application continues; initial mark/remark and other steps remain STW |
| Mixed collection collects the entire old generation | Each mixed pause selects a subset of old regions along with young regions |
| Remark and cleanup are the same as concurrent mark | Remark is STW; cleanup finishes bookkeeping and can include a short pause |
| Remembered set is a list of live objects | RSet tracks cross-region references to find incoming references into a region |
| SATB and remembered sets are the same mechanism | SATB supports concurrent marking; RSets support region-based collection |
| Floating garbage is a memory leak | Objects retained by the marking snapshot can be reclaimed in the following cycle |
| `MaxGCPauseMillis` guarantees pauses never exceed the threshold | It is a soft goal; G1 can exceed it |
| Concurrent marking cycle duration equals STW time | The cycle includes concurrent phases and pauses; sum STW time separately |

## 16. Self-Check Questions

1. Why does G1 use regions instead of two fixed young/old ranges?
2. Which regions does a G1 young collection select, and why is it STW?
3. Where can surviving objects be moved after a young collection?
4. Why does G1 need remembered sets when collecting a subset of regions?
5. How is initial mark combined with a young pause?
6. State the order and purpose of root region scan, concurrent mark, remark, and cleanup.
7. Which invariant does SATB protect by recording overwritten references?
8. What is floating garbage, and why is it not automatically a memory leak?
9. How does mixed collection differ from young collection in collection set composition?
10. What factors influence how G1 chooses old regions for mixed collection?
11. Why can a mixed pause be long even when collecting only a few old regions?
12. When GC logs show a long concurrent marking cycle, what additional metrics should be cross-checked?

## Key Takeaways

G1 divides the heap into regions and collects by collection set. Young collection is an STW evacuation pause processing Eden/Survivor regions and copying live objects to Survivor or Old regions. Concurrent marking identifies reachable objects under an SATB snapshot; the cycle includes initial mark (often piggybacked on a young pause), concurrent root region scan, concurrent mark, STW remark, and cleanup. Marking results guide G1 in selecting reclaimable old regions for mixed collections. Mixed pauses remain STW evacuation pauses combining young regions with a subset of old regions chosen based on live data, remembered sets, pause target, and heap headroom; they do not collect the entire old generation in one pass. When analyzing, separate young/mixed pauses from concurrent cycle duration, and inspect phase breakdowns, remembered sets, allocation rate, live set, and free-region reserve before adjusting G1 flags.
