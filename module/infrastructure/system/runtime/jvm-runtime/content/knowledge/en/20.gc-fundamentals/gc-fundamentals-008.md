# Marking Consistency While the Application Mutates References

In a garbage collection (GC) with a concurrent marking phase, the JVM must determine which objects are alive while Java threads continue allocating objects, updating fields, and linking or unlinking edges in the object graph. If the collector scanned the heap once without coordinating with those mutations, it could miss objects still retained by the application or retain objects that are no longer needed.

GC solves this with a **reference-graph consistency protocol**. The collector starts from GC roots and marks reachable objects while the application (mutator) continues modifying the graph. **Write barriers** are inserted on reference-write paths to record mutations that could affect marking results. Depending on the collector, barriers may record the old reference before the write, the new reference after the write, or combine multiple barrier types.

Two foundational strategies commonly used to explain this problem are **Snapshot-At-The-Beginning (SATB)** and **incremental update**. They protect different invariants and carry different trade-offs. Understanding them helps you read GC logs, explain floating garbage, distinguish marking write barriers from remembered sets, and avoid confusion when comparing G1, CMS, Shenandoah, or ZGC.

## 1. Why does marking need consistency while the application keeps running?

The heap can be modeled as a directed graph:

- Each object is a vertex.
- Each reference field or array reference element is an edge.
- GC roots such as live stack locals, static references, JNI handles, and other runtime roots are starting points.
- An object is alive if it can be reached from a root according to the collector's reachability rules.

With stop-the-world marking, the collector pauses mutators while traversing the graph so edges do not change concurrently. With concurrent marking, collector and mutators overlap in time. An application thread can modify an edge immediately after the collector has already scanned the object holding that edge.

Example:

~~~java
final class Node {
    Node next;
}

Node root = new Node();
Node oldTarget = new Node();
Node newTarget = new Node();

root.next = oldTarget;

// While GC is marking:
root.next = newTarget;
~~~

The collector may scan `root` either before or after the assignment. Observed results differ depending on timing. Without a protocol, the collector could draw wrong conclusions about the reachability of `oldTarget` or `newTarget`.

The issue is not that Java reference assignment itself is unsafe. The issue is that the collector is constructing a logical picture of reachability while the object graph keeps changing.

### 1.1. Mutator and collector

In GC terminology:

- **Mutator** is the part of the application program that modifies the heap—typically Java application threads.
- **Collector** is the runtime component performing marking, sweeping, copying, moving, or reclaiming objects.
- **Write barrier** is logic executed around a reference write so the collector learns about mutations it must track.
- **Read/load barrier** is logic on the reference read path, used by some collectors for marking, forwarding, or relocation.

A barrier is not necessarily a Java method call. HotSpot typically emits barriers into compiled code or handles them in the runtime/interpreter; it may be a handful of machine instructions, an atomic operation, or a branch to a slow path.

## 2. The tri-color marking model

A common model for explaining concurrent marking is the **tri-color abstraction**. The collector partitions objects into three logical sets:

| Color | Meaning |
|---|---|
| White | Not yet marked; eligible for reclamation if still white when the cycle ends |
| Gray | Discovered as reachable, but outgoing edges have not yet been fully scanned |
| Black | Marked, and outgoing edges have already been scanned |

Initially, objects are generally considered white. The collector scans GC roots and places directly referenced objects onto a gray work queue. It then repeats: pop a gray object, scan its reference fields, transition white targets to gray, and mark the scanned object black.

~~~mermaid
flowchart TD
    A["GC roots"] --> B["Place root-referenced objects into gray"]
    B --> C["Pop a gray object"]
    C --> D["Scan reference fields"]
    D --> E{"Any white target?"}
    E -- "Yes" --> F["Move target to gray"]
    F --> D
    E -- "No" --> G["Mark current object black"]
    G --> H{"Any gray objects left?"}
    H -- "Yes" --> C
    H -- "No" --> I["Finish marking per protocol"]
~~~

In a stable graph, once the gray queue is empty and all work sources are drained, the collector has discovered the reachable object set according to the cycle's snapshot/semantics.

### 2.1. The black-to-white invariant

A key formulation of tri-color marking is preventing an edge from a black object to a white object where the collector has no remaining path to discover that target.

Why? A black object has already been scanned. If a mutator adds an edge from black to white after the black object was scanned, the collector may not rescan the black object and may never learn about the newly referenced white target. That target risks being reclaimed even though the application can still reach it.

There are two classic ways to preserve correctness:

1. **Incremental update:** when a mutator creates a new edge from black to white, record the target or mark the edge-holding object for rescanning.
2. **SATB:** protect the initial snapshot by recording old references before removal, ensuring objects reachable at snapshot time are not missed.

These two approaches are not simply two names for the same barrier. They define different marking snapshots or invariants.

## 3. Failure scenario without a write barrier

Suppose the initial graph is:

~~~text
Root
  |
  v
A (gray)
  |
  v
B (white)
~~~

The collector pops A from the gray queue and scans it. B is discovered and moved to gray. Then the collector finishes scanning A and turns A black.

Another dangerous sequence of mutations can happen:

1. A has been scanned and turned black.
2. A does not yet point to C.
3. The mutator assigns `A.next = C`.
4. C is still white.
5. If the collector does not record the assignment and does not rescan A, C can remain white when marking finishes.

~~~mermaid
flowchart LR
    R["Root"] --> A["A: black"]
    A -. "untracked new edge" .-> C["C: white"]
~~~

C remains reachable by the application via `Root → A → C`, yet the collector does not know about the new edge. This is an example of violating the black-to-white invariant.

An incremental-update write barrier can detect this write and either enqueue C for marking or mark A for rescanning.

### 3.1. Another race: deleting an edge before the collector scans it

Initially:

~~~text
Root -> A -> B
~~~

If the mutator removes edge `A → B` before the collector scans A, the collector may never see B. This can be acceptable if semantics aim to reclaim objects no longer reachable after the change. However, if the collector is constructing a snapshot as of the start of marking, B was reachable in the snapshot and must be considered live for the current cycle.

SATB resolves this case by recording the old reference B before it is overwritten. The collector proceeds to mark B even though the edge in the current heap was removed.

## 4. Snapshot-At-The-Beginning (SATB)

SATB defines the set of objects to keep alive according to a logical snapshot of the graph at the start of marking. When a mutator updates a reference field, the barrier records the **old reference value** prior to overwrite. The collector then processes these old references as marking work sources.

Example:

~~~java
Node old = owner.next;

// SATB pre-write barrier records old if needed.
owner.next = replacement;
~~~

If `old` was reachable in the initial snapshot, the collector must continue treating it as live during the current cycle even if the application dropped the edge to it. Therefore, the pre-write barrier can push `old` into an SATB buffer.

### 4.1. SATB protects a snapshot, not necessarily the heap at cycle end

SATB does not try to keep marking perfectly aligned with the current graph after every single write. It preserves a logical snapshot from the start of the cycle. Consequently, an object reachable at the snapshot that later becomes unreachable can still be retained until the next GC cycle.

This phenomenon is called **floating garbage**: objects no longer needed according to the latest heap state, yet retained for the current cycle because they belonged to the protected snapshot.

Floating garbage is an intentional trade-off. It avoids having to undo or recompute all marking whenever a mutator deletes an edge. The object can be reclaimed in the following cycle if it remains unreachable.

### 4.2. SATB timeline example

~~~text
t0: Snapshot begins
    Root -> A -> B
    B reachable at snapshot

t1: Collector scans A or prepares to scan A

t2: Mutator writes A.next = C
    Pre-write barrier records old reference B

t3: Current heap
    Root -> A -> C
    B no longer referenced by application via A

t4: Collector processes SATB buffer
    B is still marked live for this cycle

t5: Next cycle
    If B remains unreachable, it can be reclaimed
~~~

SATB lets the application mutate references while the collector preserves the snapshot's live set.

### 4.3. Pre-write barrier

The SATB barrier is commonly called a pre-write barrier or pre-barrier because it observes the old value before the field is overwritten. Conceptual pseudocode:

~~~text
oldValue = load(field)

if concurrentMarkingIsActive:
    if oldValue != null:
        enqueueSATB(oldValue)

store(field, newValue)
~~~

This pseudocode explains semantics, not the exact HotSpot instruction sequence. Implementations may use thread-local buffers, low-branch fast paths, filtering of already-marked objects, or slow paths when buffers fill.

Barriers do not necessarily enqueue every old reference. Collectors can optimize to record only values that might be needed given marking state and policy.

### 4.4. SATB does not keep every object ever referenced

Barriers record old references per protocol during a marking cycle; they do not retain every reference that ever existed across the application's lifetime. Once the cycle ends, buffers are drained and snapshot semantics do not hold objects forever.

SATB buffers are typically thread-local temporary buffers or equivalent mechanisms. The collector merges or drains those entries during concurrent marking.

## 5. Incremental update

Incremental update focuses on preserving the invariant that the collector does not miss new edges from scanned regions to unmarked objects. When a mutator creates or changes a reference, the barrier can record the **new value** or the object holding the modified field.

One form of pseudocode:

~~~text
store(field, newValue)

if concurrentMarkingIsActive:
    if ownerIsBlack && newValueIsWhite:
        enqueue(newValue)
~~~

The barrier may directly enqueue the new target into the marking queue. Another variant marks the modified object/card so the collector rescans it later. Details depend on the collector.

### 5.1. Incremental update in tri-color terms

Initially:

~~~text
Root -> A (black)
A.next = null
C = white
~~~

Mutator executes:

~~~java
A.next = C;
~~~

The post-write barrier detects a new edge from black A to white C and records C. The collector pushes C onto the gray queue and subsequently scans C's outgoing edges.

~~~mermaid
flowchart TD
    A["A is already black"] --> B["Mutator writes A.next = C"]
    B --> C["Post-write barrier inspects new edge"]
    C --> D{"Is C still white?"}
    D -- "Yes" --> E["Push C onto gray queue"]
    D -- "No" --> F["No need to enqueue C"]
    E --> G["Collector scans C"]
    G --> H["C turns black"]
~~~

Once the new target enters marking, the collector avoids missing an object reachable across the new edge.

### 5.2. How do SATB and incremental update differ?

| Criterion | SATB | Incremental update |
|---|---|---|
| Primary semantics | Preserves logical snapshot at start of cycle | Tracks mutations to preserve graph invariants during marking |
| Value typically recorded | Old reference before overwrite | New reference after write, or object/card holding new edge |
| Typical barrier name | Pre-write barrier | Post-write barrier |
| When application deletes an edge | May retain old object until next cycle | Does not necessarily retain object solely because old edge existed |
| Floating garbage | Can retain per snapshot | Protocol-dependent; lacks the same snapshot retention semantics |
| Collector examples | G1 uses SATB for concurrent marking | Classic incremental-update algorithms; CMS used mechanisms based on modified objects |

This is a conceptual distinction. Real collectors can use multiple barriers for different purposes, and an algorithm does not strictly use only one kind of write barrier.

## 6. G1: SATB marking and remembered-set barriers

G1 is a generational, region-based collector with concurrent marking phases. During a concurrent marking cycle, G1 uses SATB to protect the logical snapshot of the object graph.

When the application writes a reference field, G1 may require two different kinds of work:

1. **SATB pre-barrier:** records the old reference so live objects in the snapshot are not missed.
2. **Card-table/post-write barrier:** records modified heap areas, specifically to maintain cross-region reference info for remembered sets.

These two barriers serve different goals. Do not label both as the SATB barrier.

### 6.1. G1's SATB pre-barrier

While concurrent marking is active, if a field about to be overwritten holds a non-null old reference that needs tracking, the pre-barrier appends it to an SATB buffer. Thread-local buffers reduce contention; when full, entries can be handed off to structures processed by GC workers.

Pseudocode:

~~~text
old = field

if SATB marking active and old != null:
    record old in thread-local SATB buffer

field = newValue
~~~

The collector processes these entries to complete snapshot marking. This is why an object already dropped by the application can still be counted as live during the current cycle.

### 6.2. Post-write barrier and card table

G1 divides the heap into regions. Each region's remembered set helps the collector track references from other regions pointing into it. When a field is written, the post-write barrier may mark the card containing the field as dirty. Refinement threads process dirty cards to update remembered-set metadata.

Example:

~~~text
Region A holds object Owner
Owner.target -> object in Region B

Mutator updates Owner.target
    |
    v
Post-write barrier marks Region A's card
    |
    v
Concurrent refinement processes the card
    |
    v
Region B's remembered set is updated
~~~

The goal is supporting selective region collection while still finding incoming references from outside the region. This is the remembered-set/cross-region reference problem, distinct from SATB snapshot marking.

### 6.3. A single write can serve both purposes

A single reference assignment in G1 can trigger a pre-barrier for SATB and a post-barrier for card marking. Fast paths can skip work when unnecessary, such as when marking is inactive or the reference does not create a cross-region edge needing tracking.

Therefore, when reading about G1 write barriers, ask whether the barrier serves:
- Snapshot marking?
- Remembered sets?
- Both?

Separating these goals avoids confusing old-value logging with card-table tracking.

## 7. Generational GC and remembered sets are a separate problem

A generational collector usually collects the young generation without scanning the entire old generation each time. However, objects in the old generation can point to young objects. If the collector scanned only young roots and ignored the old generation, young objects retained by old objects could be mistakenly reclaimed.

Remembered sets or card tables record regions that may hold old-to-young references. When young GC runs, the collector scans the recorded regions to locate incoming references into the young generation.

Example:

~~~text
Old object O  ----->  Young object Y

Young GC:
  - Does not scan the entire old generation.
  - Uses remembered set/card table to find regions containing O that need scanning.
  - Discovers Y is still reachable.
~~~

This is a write barrier maintaining inter-region metadata. It is distinct from SATB or incremental-update marking barriers, even though an implementation may use the same write site to update multiple structures.

### 7.1. Comparing three barrier goals

| Goal | Question the collector must answer | Data typically recorded |
|---|---|---|
| SATB marking | Which objects were reachable in the initial snapshot? | Old reference being overwritten |
| Incremental update marking | Which new edges could link black to white? | New reference or modified object |
| Remembered set/card marking | Which areas hold references entering the collected space? | Card/region where reference was written |

Within a concrete collector, barriers may be combined, optimized, or implemented via different code paths. Read documentation for the exact collector rather than inferring semantics from the term "write barrier" alone.

## 8. Marking termination and buffer draining

Concurrent marking usually cannot stop simply because a collector worker queue looks temporarily empty. Mutators may still hold unprocessed SATB buffers or continue mutating references.

The collector needs a protocol ensuring all relevant work sources have been drained. Depending on the collector, the protocol may include:

- Draining marking work queues.
- Processing mutators' SATB buffers.
- Synchronizing workers and checking for newly generated work.
- Performing a short remark/final-marking phase, typically at a safepoint in G1.
- Finalizing live-set identification and updating marking state.

### 8.1. Remark in G1

G1 concurrent marking typically includes a remark phase to complete marking once concurrent work nears finish. In this phase, the JVM processes remaining mutator-generated info, including SATB buffers and any pending marking tasks required by the protocol.

Remark is typically a stop-the-world phase. Remark duration depends on remaining work, number of references to process, buffer count, live graph size, and runtime configuration.

Do not assume a slow remark is caused solely by SATB barriers. Other contributors can include a large live object graph, reference processing, class unloading, or other end-of-cycle work.

### 8.2. Floating garbage is an SATB trade-off

Due to snapshot semantics, an object reachable at the start of marking can remain marked live even if the application removes the edge afterward. This is floating garbage.

Example:

~~~text
Snapshot:
Root -> A -> B

During marking:
A.next = null

SATB:
B remains in the live set for the current cycle

Next cycle:
If no root points to B, B can be reclaimed
~~~

Floating garbage is not a memory leak. It is an object temporarily retained by the snapshot-preserving algorithm. A leak is a situation where objects are no longer needed by business logic yet remain held by active reference paths across multiple cycles.

## 9. Read barriers and concurrent relocation

Some concurrent collectors not only mark concurrently, but also move objects while the application continues running. When an object is moved from an old location to a new location, a reference read by a mutator may need to be redirected to the new copy.

A **load/read barrier** can inspect a reference on load and handle forwarding or relocation state. This serves a different goal than write barriers used for marking consistency.

Conceptual example:

~~~text
Mutator loads reference R
    |
    v
Load barrier checks state of R
    |
    +-- R still valid --> use object
    |
    +-- R already moved --> follow forwarding metadata to new object
~~~

Shenandoah and ZGC use forms of barriers to support concurrent operations; details differ substantially between the two collectors and across versions. Do not equate one collector's load barrier with G1's SATB pre-barrier.

### 9.1. Separating marking barriers from relocation barriers

| Barrier | Purpose |
|---|---|
| SATB pre-write barrier | Preserves snapshot marking using old references |
| Incremental-update post-write barrier | Records new edges that could cause missed objects |
| Card-table post-write barrier | Updates regions that may need scanning for remembered sets |
| Load/read barrier | Processes references on read, supporting relocation or marking depending on collector |

A single collector can combine multiple barrier types. When reading documentation or profiler output, identify which phase and goal the referenced barrier belongs to.

## 10. How do write barriers affect performance?

Write barriers sit on reference-write paths, so they can affect application throughput. However, actual cost depends on workload and collector.

Factors:

- Number of reference writes per second.
- Fraction of writes into objects in regions under marking.
- Fraction of non-null old references requiring SATB logging.
- Dirty card rate and refinement cost.
- Buffer overflows and slow paths.
- Number of GC workers and CPU contention with mutators.
- Object graph layout and locality.

### 10.1. Thread-local buffers reduce contention

Instead of every write touching a locked global structure, the runtime can record entries into a thread-local buffer. When the buffer fills, a slow path hands it off to the collector.

This reduces synchronization on the fast path, though it does not eliminate cost. If the application mutates references heavily, buffers fill frequently and generate extra work for GC workers.

### 10.2. Barriers can be optimized by state

When concurrent marking is inactive, an SATB pre-barrier may only take a quick branch skipping old-reference recording. If the old reference is null, there is no old object to enqueue. If a card is already dirty, the post-barrier can avoid redundant writes in some cases.

Exact optimizations depend on compiler, collector, and HotSpot version. Do not use simple pseudocode to deduce exact machine instruction counts or barrier costs.

### 10.3. Do not avoid reference writes at all costs

A design reducing reference writes can reduce barrier traffic, yet you should not obscure code or alter semantics solely to avoid unmeasured GC overhead. Profile first to confirm whether barriers/refinement are actually a bottleneck.

## 11. Observing concurrent marking in GC logs

Enable unified GC logging on HotSpot JDK 9 and later:

~~~shell
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

With G1, logs can show phases such as concurrent marking, remark, and cleanup. Exact phase names and details vary by JDK. Illustrative example:

~~~text
[info][gc] GC(42) Concurrent Mark Cycle
[info][gc] GC(42) Pause Remark
[info][gc] GC(42) Pause Cleanup
[info][gc] GC(42) Concurrent Mark Cycle 180.000ms
~~~

This is only a simplified illustration. Real logs can print worker counts, phase durations, heap occupancy, and SATB/refinement details depending on log level.

### 11.1. Questions when reading logs

- When did the concurrent mark cycle start and end?
- How long did the remark pause take?
- Did cleanup cause a noticeable pause?
- Did young GCs occur in the middle of concurrent marking?
- Are there signs of the concurrent cycle restarting or falling back to another mode?
- How did allocation rate and heap occupancy change during the cycle?
- Did GC worker CPU contend with application threads?

GC logs usually do not print individual SATB entries or individual barrier invocations. To analyze barrier costs, combine JFR, profilers, or runtime-specific diagnostics.

### 11.2. More detailed logging

You can increase the log level for GC groups in investigation environments:

~~~shell
java -Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags -jar service.jar
~~~

Use `java -Xlog:help` to check valid tags and levels for your JDK. Debug/trace logging can produce large logs and overhead; do not leave it enabled indefinitely in production without evaluating impact.

## 12. Using JFR and profilers to observe impact

JFR helps align GC phases, CPU load, allocations, and thread activity on one timeline.

Start a recording:

~~~shell
jcmd <pid> JFR.start name=gc-marking settings=profile duration=120s filename=gc-marking.jfr
~~~

Inspect summary and metadata:

~~~shell
jfr summary gc-marking.jfr
jfr metadata gc-marking.jfr
~~~

GC events may include `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.GCPhaseConcurrent`, or allocation and CPU events. Event names and granularity vary by JDK/settings; check metadata before filtering.

Example:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent gc-marking.jfr
~~~

JFR does not necessarily record individual write barriers. It can reveal long GC phases, CPU contention, allocation rates, or CPU-heavy threads. Identifying specific barrier traffic may require sampling profilers, hardware counters, or appropriate diagnostic builds/tools.

### 12.1. When to suspect barrier overhead?

Signs worth checking:

- Workload performs very high reference write rates.
- CPU rises during concurrent marking even without a proportional live-set increase.
- GC workers and mutators both consume significant CPU.
- Remark or refinement work rises with object-graph mutation frequency.
- Changing data structures to reduce pointer mutations improves throughput in repeatable benchmarks.

These signs alone do not prove barriers are the culprit. Costs could come from object allocation, cache misses, card refinement, reference processing, or other application logic.

## 13. Practical example: a cache continuously replacing references

Suppose an application has a cache updating values by key:

~~~java
final class Entry {
    volatile Object value;
}

void refresh(Entry entry, Object replacement) {
    entry.value = replacement;
}
~~~

If the cache refreshes millions of times per second during concurrent marking, each write may go through write barriers. Under SATB, the old reference may be logged if needed to protect the snapshot. For remembered sets, the card containing the field may be marked dirty if the write creates an inter-region edge.

An investigation approach:

1. Measure refresh frequency and reference write counts.
2. Collect GC logs to pinpoint concurrent mark and remark windows.
3. Use JFR to correlate GC phases, CPU, and allocations.
4. Check whether the cache replaces whole objects unnecessarily instead of updating primitive fields.
5. If semantics permit, reduce churn by avoiding repeated object allocations or batching updates.
6. Re-benchmark throughput, latency, allocation, and GC on the same workload.

Do not replace `volatile` with a plain field to dodge barriers. `volatile` solves Java Memory Model visibility/ordering; GC write barriers are a separate runtime mechanism. Removing `volatile` can introduce data races without properly eliminating GC costs.

### 13.1. Reference mutation and object lifetime are two different things

A cache may mutate references constantly while keeping its live set flat if old objects quickly become unreachable. Conversely, a cache may rarely mutate references yet retain a massive object graph long-term.

Therefore, measure all of:

- Reference mutation rate.
- Allocation rate.
- Live set and retained heap.
- GC marking/refinement work.
- CPU and request latency.

Do not use write-barrier volume as a direct proxy for memory leaks.

## 14. Distinguishing marking inconsistency from memory leaks

An object retained through one SATB cycle due to snapshot semantics is not automatically a leak. Memory leaks generally occur when the application holds references to objects longer than their intended business lifecycle.

| Phenomenon | Characteristics |
|---|---|
| Floating garbage from SATB | Object detached after snapshot yet kept for the current cycle; reclaimable in the next cycle |
| Truly reachable object | Has a reference path from a GC root in the current heap |
| Memory leak | Object is no longer needed yet stays reachable via caches, listeners, `ThreadLocal`, static fields, or object graphs |
| Marking bug | Collector misses reachable objects or reclaims wrongly; a serious correctness bug, not normal behavior |

If heap occupancy grows across multiple cycles, use heap dumps, dominator trees, and GC logs to identify retained objects. Do not blame every object surviving one concurrent marking cycle on floating garbage.

## 15. Workflow for analyzing marking consistency

When you need to explain concurrent marking or suspect GC missed/over-retained objects, follow these steps:

1. **Identify collector and JDK:** G1, Shenandoah, ZGC, or another collector; record vendor/version and flags.
2. **Identify marking phase:** concurrent mark, remark/final mark, or cleanup.
3. **Identify barrier semantics:** SATB, incremental update, remembered set, or load barrier.
4. **Sketch a small reference graph:** identify roots, already-scanned objects, unscanned objects, and modified edges.
5. **Determine write timing:** was the field written before or after its owning object was scanned?
6. **Track old and new references:** SATB cares about the old value; incremental update cares about the new edge.
7. **Check buffer/queue completion:** has the collector drained all recorded work?
8. **Read GC logs:** durations of concurrent mark, remark, cleanup, and related phases.
9. **Overlay JFR/profiler data:** CPU, allocations, GC workers, and latency on the same timeline.
10. **Measure workload mutation:** reference-write frequency, dirty cards, and object churn.
11. **Separate floating garbage from leaks:** observe across multiple cycles and check reachability in heap dumps.
12. **Tune only with evidence:** change workload, collector, or settings, then re-measure under identical conditions.

If suspecting a collector correctness bug, build a minimal reproducer and report it through the proper vendor/JDK channels. Do not rely on a single heap dump or log line to conclude GC wrongly reclaimed an object.

## 16. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Concurrent marking sees an immutable heap | Mutators keep modifying references; barriers maintain marking semantics |
| SATB records the new reference | SATB typically records the old reference before the field is overwritten |
| Incremental update records the old reference | It focuses on new edges or modified objects to prevent black-to-white violations |
| SATB and remembered sets are the same thing | SATB protects snapshot marking; remembered sets find incoming references into collected areas |
| Every write barrier is a Java method call | Barriers are typically emitted by runtime/JIT and use fast paths |
| Floating garbage is a memory leak | Floating garbage can be reclaimed in subsequent cycles |
| G1 has only one write barrier | G1 uses barriers for both SATB and card/remembered-set tracking |
| Load barriers are the same as SATB pre-barriers | Load barriers handle references on read, typically serving goals such as relocation |
| No SATB events in GC logs means no barriers exist | Logs usually do not record individual barrier invocations |
| Heavy reference writes definitely cause long GC pauses | Measure barrier/refinement CPU, marking work, and latency |
| Removing `volatile` cleanly reduces GC barriers | `volatile` and GC write barriers serve two different contracts |
| An object surviving one cycle is a leak | It may be snapshot retention; verify across multiple cycles and reachability |

## 17. Key takeaways

- Concurrent marking runs while mutators keep modifying the object graph; collectors need protocols so reachable objects are not missed.
- Tri-color marking uses white, gray, and black; the black-to-white invariant explains the risk of missing newly created edges.
- SATB preserves a logical snapshot by recording old references before fields are overwritten.
- SATB can retain floating garbage until the next cycle; this is a trade-off, not automatically a leak.
- Incremental update records new edges or modified objects so the collector continues discovering unmarked targets.
- G1 uses an SATB pre-barrier for concurrent marking and a post-write/card barrier for remembered-set tracking.
- Remembered sets solve inter-region/old-to-young incoming references; they are distinct from marking snapshots.
- Read/load barriers are a separate mechanism that can support relocation or reference handling on loads.
- Remark/final marking drains remaining work buffers and queues per the collector's protocol.
- GC logs and JFR reveal phases, durations, CPU, and allocations; they usually do not log individual barrier operations.
- Accurate analysis requires identifying the collector, JDK, barrier semantics, and reference-mutation timeline.
- Measure mutation rates, allocations, live set, GC phases, and latency before optimizing data structures.

When the application mutates references while GC is marking, ask whether the collector protects an initial snapshot or tracks new edges. SATB and incremental update solve different problems; remembered sets and load barriers serve separate goals as well. Properly separating these mechanisms helps you read GC logs and explain surviving objects without confusing floating garbage with memory leaks.
