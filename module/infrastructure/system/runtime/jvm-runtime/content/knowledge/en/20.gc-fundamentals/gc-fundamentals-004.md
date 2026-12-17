# Mark, Sweep, Copy, and Compact

The Garbage Collector (GC) reclaims memory belonging to objects that are no longer reachable from the program's roots. To accomplish this, the collector must identify which objects are still alive, then reclaim or reuse the memory of objects that are no longer used. Foundational algorithms are typically described using four operations: **mark**, **sweep**, **copy/evacuate**, and **compact**.

These techniques can be combined within a single collector:

- **Mark-sweep:** mark live objects, then sweep and reclaim regions of dead objects. Live objects generally stay in place.
- **Copying:** identify live objects, copy them to a destination region, and update references. The source region can be reused once complete.
- **Mark-compact:** mark live objects, compute new locations, move live objects to group them into a contiguous area, and update references.

No single algorithm is used by every JVM across the entire heap. Modern collectors may divide the heap into generations or regions and combine marking, evacuation, relocation, and compaction across different phases. Understanding the basic algorithms helps you read GC logs, explain fragmentation, estimate costs relative to live data volume, and understand why a collector chooses to move objects.

## 1. GC starts from reachability

GC does not simply count variables pointing to an object. With a tracing collector, the JVM follows the reference graph starting from **GC roots** to determine which objects remain reachable.

GC roots typically include:

- References in active thread stack frames while values remain live.
- Static references of live classes.
- JNI global references.
- Certain internal JVM references, threads, and runtime structures.

An object can be reached through fields of other objects, array elements, collections, or long object chains. If a valid strong-reference path exists from a GC root to an object, that object is considered reachable under normal tracing.

~~~mermaid
flowchart TD
    R1["GC root: local reference"] --> A["Object A"]
    R2["GC root: static field"] --> B["Object B"]
    A --> C["Object C"]
    C --> D["Object D"]
    B --> E["Object E"]
    X["Object X"] --> Y["Object Y"]
    Y --> X
~~~

In the diagram, A, C, D, B, and E are reachable from roots. X and Y reference each other, but have no path from a root, so that cycle can still be collected. This is an important difference between tracing GC and management based solely on reference counting.

### 1.1. Live objects and unreachable objects

~~~java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
~~~

The two `Node` instances reference each other, but after the root references are dropped, if no other path leads to the cycle, neither remains reachable. The collector can reclaim them even though each object still has an incoming reference from the other.

Conversely:

~~~java
static Node cached;

void create() {
    Node node = new Node();
    cached = node;
}
~~~

When the method returns, the local variable is no longer active, yet the static field still keeps the object reachable. The object cannot be reclaimed merely because the local variable went out of scope.

### 1.2. Special references

Java has strong, soft, weak, and phantom references with different semantics. You should not assume every edge in an object graph has the same retention strength as a strong reference. The collector and reference-processing API handle soft/weak/phantom references under distinct rules.

When analyzing a heap dump, check which reference types the tool uses to compute paths. A weak reference path shown in a graph does not mean the referent is kept alive like a strong reference.

## 2. The mark phase

In tracing algorithms, **marking** identifies reachable objects. Conceptually:

1. Start from the set of GC roots.
2. Mark each discovered object.
3. Traverse the reference fields and array elements of that object.
4. Continue until no new objects remain to traverse.
5. Marked objects are considered live for the marking snapshot/phase; unmarked objects can be candidates for reclamation.

~~~mermaid
flowchart TD
    A["GC root set"] --> B["Push root objects onto worklist"]
    B --> C["Pop an untraversed object"]
    C --> D["Mark the object"]
    D --> E["Traverse the object's references"]
    E --> F{"New reachable objects?"}
    F -- "Yes" --> B
    F -- "No" --> G["Finish when worklist is empty"]
    G --> H["Marked objects are live"]
~~~

Marking can be implemented using mark bits in the object header or separate bitmaps/metadata. The exact structure depends on the collector and JVM.

### 2.1. Example of marking an object graph

Suppose we have the graph:

~~~mermaid
flowchart TD
    R["Root"] --> A["A"]
    A --> B["B"]
    A --> C["C"]
    C --> D["D"]
    X["X"] --> Y["Y"]
    Y --> X
~~~

Tracing starts from `Root`:

1. Mark A.
2. From A, discover and mark B and C.
3. From C, discover and mark D.
4. No new references remain to traverse.

Four objects—A, B, C, and D—are marked. X and Y are not marked because they are unreachable from `Root`. If no other root retains them, they are candidates for reclamation.

### 2.2. Tri-color marking

A common model used to explain marking is the **tri-color abstraction**:

- **White:** objects not yet marked or processed.
- **Gray:** objects discovered, whose outgoing references have not yet been fully scanned.
- **Black:** objects marked, whose outgoing references have been scanned.

Initially, objects are considered white. GC roots are placed into gray. The collector pops a gray object, scans its references, turns newly discovered targets gray, and turns the current object black. When no gray objects remain, marking completes according to the snapshot/invariant maintained by the collector.

~~~mermaid
flowchart LR
    W["White<br/>undiscovered"] --> G["Gray<br/>discovered, not fully scanned"]
    G --> B["Black<br/>references scanned"]
    B -. "does not revert to white within a standard mark cycle" .-> B
~~~

Tri-color is a mental model; a collector does not have to store three literal values for three colors. It helps explain issues that arise when marking runs concurrently with the application.

### 2.3. Concurrent marking and write barriers

If the application continues modifying the object graph while GC is marking, the graph can change mid-traversal. For instance, an application updates a black object to point to a white object that GC has not yet discovered. If the collector does not record the change, the white object could be misclassified as garbage.

Concurrent collectors use **barriers** to maintain marking invariants. Depending on the algorithm, a barrier may record the old reference before overwrite (SATB - snapshot-at-the-beginning), record the new reference or mark a region for rescanning (incremental update), or combine mechanisms.

~~~mermaid
sequenceDiagram
    participant GC as Concurrent GC
    participant App as Application thread
    participant Obj as Object graph
    GC->>Obj: Scanning references
    App->>Obj: Mutates a reference field
    App->>GC: Write barrier records the change
    GC->>GC: Maintains marking invariant
    GC->>Obj: Continues or rescans needed parts
~~~

Barriers add overhead to reference writes, but they allow GC to perform part of its work concurrently with the application. Exact barrier mechanics and invariants vary across collectors and JDK versions.

## 3. Sweep and reclamation

After identifying live objects, the **mark-sweep** algorithm scans the heap to locate regions belonging to unmarked objects. Those regions are returned to the free region pool or free-space management structures.

Conceptual steps:

1. Mark reachable objects.
2. Scan heap regions or allocation structures.
3. Retain marked objects.
4. Reclaim memory of unmarked objects.
5. Update free lists or metadata so allocations can reuse free regions.

~~~mermaid
flowchart TD
    A["Heap before GC"] --> B["Mark reachable objects"]
    B --> C["Sweep heap regions"]
    C --> D["Keep marked objects"]
    C --> E["Reclaim unmarked object regions"]
    E --> F["Free list / free blocks"]
    D --> G["Heap after mark-sweep"]
    F --> G
~~~

### 3.1. Mark-sweep does not move live objects

The advantage of mark-sweep is not having to relocate every live object and update all references pointing to them. Objects keep their addresses/positions in the heap during a normal sweep phase.

This is beneficial when:

- Moving objects is expensive or misaligned with collector goals.
- You want to reclaim scattered regions while leaving live objects in place.
- You need to avoid mass reference updates during that phase.

However, not moving objects has a major drawback: **fragmentation**.

### 3.2. Fragmentation

After many allocation and reclamation cycles, the heap may contain many small gaps interspersed among live objects:

~~~text
Before GC:
[A][dead][B][dead][dead][C][dead][D]

After mark-sweep:
[A][free][B][free][free][C][free][D]
~~~

Total free capacity may be large enough, yet there may be no single contiguous block large enough for a new object or array. This is **external fragmentation**.

For example, suppose the heap has 20 MiB free overall, divided into many 1 MiB blocks. An array requiring an 8 MiB contiguous block might fail to allocate from that space even though total free memory exceeds the request. The JVM may attempt GC/compaction, use another area, or eventually throw `OutOfMemoryError` depending on the situation.

### 3.3. Free lists and allocation

Mark-sweep typically needs structures to locate suitably sized free blocks, such as free lists or size-segregated bins. Allocation may involve searching for a block, splitting a large block, or coalescing adjacent blocks.

This differs from bump-pointer allocation in a contiguous cleared region:

~~~text
Bump pointer:
[object][object][object][free................]
                           ^
                           next allocation
~~~

When contiguous space is available, allocation can simply advance a pointer to the next position. When the heap is fragmented, block management becomes more complex. A collector may use mark-sweep in one area while using compaction or evacuation elsewhere to curb fragmentation.

## 4. Copying and evacuation

A copying algorithm splits space into a source region and a destination region. The collector identifies live objects in the source region, copies them to the destination region, and updates references to point to the new locations. Once finished, the source region can be reused.

The classic semi-space model divides a region into two halves:

- **From-space:** the region holding objects before collection.
- **To-space:** the region receiving live objects.

After copying finishes, the roles of the two spaces can be swapped for the next cycle.

~~~mermaid
flowchart LR
    subgraph F["From-space"]
      A["A live"]
      X["X dead"]
      B["B live"]
      Y["Y dead"]
    end
    F --> C["Copy live objects"]
    C --> D
    subgraph T["To-space"]
      D["A'"]
      E["B'"]
    end
    C --> R["Update references"]
    R --> S["Reuse from-space"]
~~~

### 4.1. Steps of a copying collector

1. Identify reachable objects in the collected region.
2. When encountering a live object, allocate a corresponding slot in the destination region.
3. Copy the object's contents to the new location.
4. Record forwarding information so the collector knows where the old object moved.
5. Update references from roots and other objects to point to the copies.
6. Once all required references are updated, reuse the source region.

### 4.2. Forwarding pointer

When an object is moved, the collector needs to know its new address. One technique is recording a forwarding pointer or forwarding address at the old location, or storing relocation mapping in separate metadata.

Example:

~~~text
Before:
reference R ---> Object A at address 0x1000

After copy:
Old Object A 0x1000 ---> forwarding address 0x8000
New Object A at 0x8000
reference R -----------> 0x8000
~~~

This is a conceptual diagram; specific collectors may store forwarding information differently. The goal is that every valid reference after relocation points to the new location.

### 4.3. Why can copying be fast?

If the proportion of live objects is low, the collector only needs to copy a small fraction of the source region. Allocation in to-space is usually simple via bump pointer because objects are laid out contiguously.

Copying cost depends heavily on:

- Total bytes of live objects to move.
- Number of references to scan and update.
- Cost of scanning roots and remembered sets if present.
- Survival ratio.
- Parallelizability and memory bandwidth.

Copying is not free: if most of the heap is alive, the amount of data to copy can be very large.

### 4.4. Space overhead

Classic semi-space requires a destination region large enough to hold live objects. If the heap is split into two equal halves, only one half holds objects prior to collection while the other serves as the target. This is the space trade-off of the classic model.

Practical collectors may use nurseries, survivor spaces, or region evacuation rather than dividing the entire heap into two fixed halves. Do not apply classic semi-space ratios to every modern collector.

## 5. Compaction

**Compaction** moves live objects to group them into a contiguous area, eliminating interspersed gaps. After moving, references to those objects must be updated to point to the new locations.

A mark-compact algorithm typically consists of:

1. Mark: identify live objects.
2. Compute addresses: calculate new destination addresses for live objects.
3. Adjust references: update roots and object references to the new positions.
4. Move: relocate objects to their destination locations.
5. Reclaim tail: the space following the compacted live objects becomes a contiguous free region.

~~~mermaid
flowchart TD
    A["Heap with live objects and gaps"] --> B["Mark live objects"]
    B --> C["Compute target addresses"]
    C --> D["Adjust references"]
    D --> E["Move objects"]
    E --> F["Coalesce free space into contiguous region"]
~~~

### 5.1. Mark-compact example

~~~text
Before:
[A][free][B][free][free][C][free][D]

After mark:
[A][free][B][free][free][C][free][D]
 (A, B, C, D are live)

After compact:
[A][B][C][D][free................]
~~~

After compaction, free space sits contiguously at the end of the compacted region. Allocation can use a bump pointer within that region, reducing external fragmentation problems.

### 5.2. Adjusting references is mandatory

If you only copy objects to new addresses without updating references, fields of other objects, array elements, static fields, or stack roots would still point to old locations. Therefore, relocation requires coordinating:

- Determining the new address of each live object.
- Updating root references.
- Scanning and updating reference fields inside live objects.
- Handling special references and runtime structures according to their semantics.

Updating references may require forwarding metadata or an old-to-new mapping table. Details depend on the collector.

### 5.3. How do compaction and copying differ?

Both techniques can move live objects and update references, but their memory layout goals differ:

- Copying moves live objects from a source region to a different destination region, typically reclaiming the entire source region afterward.
- Compaction packs live objects within the same region/heap range to create contiguous free space.

In some collectors, evacuation is a region-based form of copying that also helps compact selected regions. Terminology can vary by implementation; examine the exact source/destination regions and goals.

## 6. Comparing the four foundational operations

| Technique | Identifies live objects | Moves live objects? | Reclaims dead regions | Fragmentation |
|---|---|---|---|---|
| Mark | Yes | Not necessarily | Not yet, only classifies | Does not resolve on its own |
| Mark-sweep | Yes | Usually no | Yes, creates free blocks | Fragmentation may remain |
| Copying | Yes | Yes, to target region | Reuses source region | Reduces fragmentation in target region |
| Mark-compact | Yes | Yes, packs into contiguous area | Yes | Reduces external fragmentation |

Marking is a liveness determination step, not a complete reclamation strategy. Mark-sweep and mark-compact both use marking, but differ in how they reuse memory. Copying must also determine liveness before deciding which objects to move.

## 7. Time and memory trade-offs

No single algorithm is best for every workload. Costs depend on live set, allocation rate, object graph shape, and latency/throughput goals.

### 7.1. Mark-sweep

Advantages:

- Avoids moving live objects during the normal sweep phase.
- Can reclaim scattered dead regions.
- Avoids the cost of updating all references caused by relocation.

Disadvantages:

- Can produce external fragmentation.
- Free-block management is more complex than bump-pointer allocation.
- Marking still has to traverse the reachable object graph.

### 7.2. Copying

Advantages:

- Contiguous, simple allocation in the destination region.
- The source region can be reused completely.
- Efficient when most objects in the collected region are dead.

Disadvantages:

- Requires sufficient destination space.
- Must copy live objects and update references.
- When survival ratio is high, copy cost increases.
- Evacuation can fail if destination space is insufficient, requiring a fallback path.

### 7.3. Mark-compact

Advantages:

- Creates contiguous free space.
- Reduces external fragmentation.
- Enables sequential allocation after compaction.

Disadvantages:

- Computing new addresses and updating references is costly.
- Moving objects can increase memory bandwidth usage and pauses.
- Compaction over a large region can incur significant overhead.

### 7.4. Why does live set matter?

Suppose a 1 GiB region contains:

- 100 MiB of live objects and 924 MiB of dead objects: copying only needs to relocate roughly 100 MiB of live objects (excluding metadata/reference work).
- 900 MiB of live objects and 124 MiB of dead objects: copying must move a far larger volume of data.

These numbers are illustrative. The collector must also handle roots, reference graphs, remembered sets, and thread coordination. Still, the example shows how survival ratio directly affects evacuation/copying cost.

## 8. Generational GC and the object lifetime hypothesis

Many collectors leverage the **generational hypothesis**: most newly created objects have short lifetimes; a small fraction live longer and survive across multiple cycles.

The heap can be organized into:

- **Young generation:** the region receiving most newly allocated objects.
- **Old generation:** the region holding longer-lived or promoted objects.

In a classic generational design:

- Young collections often use copying/evacuation because many young objects die quickly.
- The old generation may use mark-sweep or mark-compact because the live object ratio is usually higher.

~~~mermaid
flowchart TD
    A["Newly allocated object"] --> B["Young generation"]
    B --> C{"Still reachable after collection?"}
    C -- "No" --> D["Reclaim"]
    C -- "Yes" --> E["Copy/promote per age and policy"]
    E --> F["Survivor / Old generation"]
    F --> G["Old collection when needed"]
~~~

This is the classic generational model. Modern collectors may use regions, age thresholds, and promotion mechanisms differently; do not assume every JVM has the exact same Eden/Survivor/Old layout.

### 8.1. Remembered sets and cross-region references

When collecting only the young generation, objects in the old generation may hold references to young objects. The collector does not want to scan the entire old generation on every young GC. Therefore, some collectors track references from outside the collection set into the collected area using a remembered set or card table.

A write barrier can mark modified heap regions when the application writes a reference. When a young collection runs, the collector scans roots and the recorded regions to locate young objects that remain reachable.

### 8.2. Promotion and survivors

Objects surviving one or more young collections can be moved to a survivor space or promoted to the old generation. Object age, survivor capacity, and collector policy influence this decision.

Promoting too quickly or running short on old generation space can increase pressure on old collections. If a workload retains many objects longer than expected, the generational hypothesis may fit less well and GC cost characteristics shift.

## 9. Region-based collection and evacuation

Some modern collectors divide the heap into many regions instead of managing a single contiguous young/old area. The collector can pick a subset of regions to collect, identify live objects inside them, and evacuate surviving objects to other regions.

G1 is an example of a region-based collector:

- The heap is divided into regions.
- Regions can act as Eden, Survivor, or Old depending on current state.
- A collection set comprises the selected regions.
- Live objects in those regions are evacuated to target regions.
- Source regions are reused once evacuation completes.

Evacuation helps reclaim regions and limit fragmentation. If insufficient target regions are available to relocate live objects, an evacuation failure can occur and the collector must fall back.

Do not describe all G1 activity as "copying the whole heap." G1 collects selected regions according to policy and uses concurrent marking, mixed collections, or full compaction depending on the situation.

## 10. Concurrent marking and concurrent relocation

Modern collectors can perform part of marking or relocation concurrently with application threads to shorten pauses. However, because the application keeps running and mutating the object graph, the collector needs barriers and synchronization protocols.

### 10.1. Concurrent marking

Concurrent marking scans the object graph while the application continues executing. Write barriers preserve invariants so newly linked objects are not missed and objects determined live are not wrongly reclaimed.

A concurrent marking cycle may include brief pauses to initialize or finish work, interspersed with concurrent phases. Exact phase names and ordering depend on the collector.

### 10.2. Concurrent relocation

Some collectors can relocate objects while the application is running, which requires mechanisms to ensure references are always interpreted accurately:

- Load barriers can check or fix references when the application reads them.
- Forwarding metadata indicates where an object has been moved.
- A relocation set identifies objects/regions to move.
- The collector finishes updating or fixing references via its specific protocol.

ZGC is an example of a collector using relocation and barriers to support moving objects with very short pauses. Exact mechanics vary across ZGC generations and JDK releases; do not generalize that all concurrent collectors use the exact same barrier.

Concurrent does not mean completely pause-free. Collectors may still require safepoints or short pauses for certain phases.

## 11. Allocation after sweep or compact

After mark-sweep, free space may be scattered. Allocation must search for suitable blocks and may need to split or coalesce free blocks.

After copying or compaction, destination/free space can be contiguous. Bump-pointer allocation becomes straightforward:

~~~text
Heap after compact:
[A][B][C][D][free.....................]
               ^
               allocation pointer

Allocate object E:
[A][B][C][D][E][free...................]
                  ^
                  allocation pointer
~~~

HotSpot can use Thread-Local Allocation Buffers (TLABs) to reduce contention when many threads allocate objects. Each thread receives a small buffer and allocates sequentially inside it. TLAB is an allocation optimization; it does not replace GC mark/sweep/copy/compact algorithms.

## 12. Example: computing live set and relocation volume

Suppose a heap region contains 6 objects:

| Object | Shallow size | Reachable from GC roots? |
|---|---:|---|
| A | 16 KiB | Yes |
| B | 32 KiB | Yes |
| C | 64 KiB | No |
| D | 16 KiB | Yes |
| E | 128 KiB | No |
| F | 32 KiB | Yes |

Total used space:

~~~text
16 + 32 + 64 + 16 + 128 + 32 = 288 KiB
~~~

Live set:

~~~text
16 + 32 + 16 + 32 = 96 KiB
~~~

Reclaimable garbage:

~~~text
64 + 128 = 192 KiB
~~~

With mark-sweep, the collector keeps A, B, D, and F at their current locations and reclaims C and E. Free space may reside in separate gaps.

With copying, the collector needs to copy about 96 KiB of live objects to the target region and update references. The source region can then be reused.

With mark-compact, the collector computes new addresses for A, B, D, and F, moves them together, and leaves a contiguous free region equivalent to the remainder (ignoring alignment/metadata).

This is a simplified calculation based on shallow size. Real JVMs also involve object headers, alignment, array layouts, metadata, and region management overhead.

## 13. Reading GC logs to identify algorithms

GC logs help understand what the collector did, though not every log line explicitly spells out mark/copy/compact mechanics. You need to know the collector and JDK in use.

HotSpot provides unified logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Check GC configuration:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Questions to ask when reading logs:

1. Is the collection young, mixed, or full?
2. Does the collector perform evacuation/copying?
3. Are there concurrent marking phases?
4. How much do heap used values change before and after collection?
5. Are there evacuation failures or allocation failures?
6. What are the pause times and concurrent cycle durations?
7. Does live data after collection grow over multiple cycles?

Phase names and formats differ by collector and JDK. Do not search for one fixed log string and infer the algorithm without checking tags and collector details.

### 13.1. Mark-sweep and fragmentation in logs

If the heap has substantial free space yet allocations still fail, check:

- Is there external fragmentation?
- Is there a request for a large contiguous block?
- Can the collector compact or fall back to full GC?
- Is max heap large enough?
- Is native memory or metaspace exhausted rather than the Java heap?

Total free bytes do not always guarantee a large object can be allocated.

### 13.2. Evacuation failure

In copying/evacuation, the collector needs target space to place live objects. If space is insufficient or suitable regions cannot be allocated, evacuation may partially fail. The collector may have to take a slower fallback path, leave objects in place, or perform a heavier collection/compaction depending on the implementation.

When encountering evacuation failure messages, inspect live set, heap occupancy, region availability, allocation rate, and heap configuration. Do not merely enlarge the heap without finding out why destination space ran short.

## 14. Inspecting the heap and object graph

### 14.1. Heap info and histogram

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap info provides an overview of heap state. Class histogram shows instance counts and shallow heap by class. A histogram does not directly show which object retains another.

### 14.2. Heap dump and dominator tree

Create a heap dump on HotSpot:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

In Eclipse MAT or an equivalent tool:

- Check the Histogram to find classes with many instances.
- Check the Dominator Tree to find objects retaining most of the heap.
- Check Path to GC Roots to see why objects stay reachable.
- Compare retained heap across snapshots to spot retention trends.

A heap dump describes the object graph at the moment of capture. It is not a complete snapshot of all native allocations or total process memory usage.

### 14.3. JFR and allocations

JFR can record allocation samples, GC events, heap summaries, and thread activity depending on recording settings. Use JFR to find where objects are created; use heap dumps to find live objects and what retains them. These two tools answer different questions.

## 15. Mark-sweep, copying, and compaction in modern collectors

The foundational algorithms are building blocks, not necessarily isolated single-pass cycles in every collector.

| Collector/Design Style | Common High-Level Techniques |
|---|---|
| Serial/Parallel GC | Young generation copying/evacuation; old generation may use mark-compact |
| G1 | Region-based evacuation; concurrent marking and mixed collections; full GC can compact |
| ZGC | Concurrent marking/relocation with barriers; relocation design varies by JDK |
| Shenandoah | Concurrent marking and evacuation/compaction with barriers |

This table describes architectural tendencies, not every phase or detail. Exact phases and details vary by JDK version, collector mode, and configuration. Do not assume every collection event of a collector uses the same algorithm.

### 15.1. Stop-the-world and concurrent

Marking, copying, or compaction can execute during stop-the-world phases, concurrently, or as a hybrid:

- **Stop-the-world:** application threads pause during phases requiring a consistent state; simpler to manage certain steps, but introduces pauses.
- **Concurrent:** GC runs alongside the application; reduces some pauses, but requires barriers, synchronization, and extra CPU/memory bandwidth.
- **Hybrid:** some phases run concurrently, interspersed with short pauses to start, finish, or synchronize state.

Concurrent collectors do not eliminate GC cost; they shift part of the cost from pauses to CPU overhead, barriers, and memory bandwidth.

## 16. Fragmentation, compaction, and allocation failure

Fragmentation can occur when live objects occupy regions scattered among reclaimed space. Compaction reduces external fragmentation by packing live objects together.

However, compaction has costs:

- Computing new addresses for live objects.
- Moving object data.
- Updating references.
- Maintaining correctness while moving.
- Potentially causing significant pauses if the phase is non-concurrent.

Compaction is not always the optimal choice. If the live set is very large, the volume of data to move is also large. If the heap is not severely fragmented, sweeping or targeted evacuation may be more suitable.

Allocation failure can happen for several reasons:

- The heap is nearly full due to a large live set.
- No suitable block/region exists due to fragmentation.
- Evacuation destination space is insufficient.
- An object/array requires a large contiguous region.
- Heap limits or container memory limits are too low.
- Native memory or metaspace is exhausted, even though Java heap space remains.

Distinguish the failure type and memory area before changing configuration.

## 17. Thought experiment: same live set, different reclamation methods

Suppose a heap contains live objects A, C, E and dead objects B, D, F:

~~~text
Heap:
[A][B][C][D][E][F]

Live:
 A     C     E
~~~

After mark-sweep:

~~~text
[A][free][C][free][E][free]
~~~

After copying:

~~~text
From-space: [A][B][C][D][E][F]
To-space:   [A'][C'][E'][free...]
~~~

After mark-compact:

~~~text
[A][C][E][free................]
~~~

All three can reclaim B, D, and F. However:

- Mark-sweep preserves live object positions and leaves scattered free gaps.
- Copying moves live objects to a target region and reuses the source region.
- Mark-compact moves live objects to consolidate free space into a contiguous area.

That is a difference in post-collection heap layout, not a difference in defining which objects remain reachable.

## 18. Factors affecting algorithm efficiency

| Factor | Impact |
|---|---|
| Large live set | Increases marking work; copying/compaction must process many live objects |
| High allocation rate | Increases collection frequency or allocation-region pressure |
| Reference-dense object graph | Increases cost of scanning and updating references |
| High young-gen survival ratio | Increases volume of objects to copy/promote |
| Large objects | May require contiguous areas or special allocation paths |
| Heap fragmentation | Makes finding suitable blocks/regions harder; may trigger compaction |
| High thread count | Increases root scanning and coordination; may increase parallelism |
| Concurrent workload | Requires barriers and maintaining marking/relocation invariants |
| Memory bandwidth | Affects speed of copying, scanning, and compacting |

GC tuning requires looking jointly at allocation rate, live set, pauses, CPU, throughput, and memory limits. Looking at GC frequency alone is insufficient to select a collector.

## 19. Practical workflow for analyzing a GC cycle

1. Record the JDK, collector, and JVM flags.
2. Enable GC unified logging with timestamps and uptime.
3. Run a representative workload long enough to observe multiple GC cycles.
4. Identify the collection types and logged phases.
5. Compare heap used before/after, live data, and pause durations.
6. If fragmentation is suspected, inspect free regions/blocks and evacuation results.
7. If retention is suspected, take a heap dump and examine dominators and GC roots.
8. If allocation churn is suspected, use JFR allocation events.
9. Make one targeted configuration or workload change.
10. Re-measure the same workload and compare latency, throughput, CPU, memory, and GC metrics.

Example startup command:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Logs may contain sensitive information about paths, classes, or workloads; follow data policies when sharing diagnostic files.

## 20. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| GC collects objects that no longer have a direct variable pointing to them | Tracing GC evaluates all reachable paths from roots, even across many objects |
| Two objects in a circular reference will never be collected | Cycles unreachable from roots can still be collected |
| Marking already frees memory | Marking identifies live objects; sweep/copy/compact actually reuses memory |
| Mark-sweep always produces contiguous free space | Live objects typically remain in place, so external fragmentation may persist |
| Copying does not need to update references | Objects move, so references pointing to old locations must be updated |
| Compaction only deletes dead objects | Compaction also moves live objects and updates references |
| Copying is always faster than mark-sweep | Copy cost grows with live set and survival ratio |
| Large total free heap means allocating a large object will always succeed | Fragmentation can prevent finding a suitable contiguous block |
| Every collector uses a two-half semi-space | Modern collectors may use generations, regions, and evacuation sets |
| Concurrent GC has no pauses | Concurrent collectors can still have short pauses or synchronization phases |
| Heap dumps show total process memory | Heap dumps primarily describe the Java heap; native memory requires other tools |
| High allocation rate means a memory leak | Many objects may be allocated and die quickly; leaks involve unwanted retention |

## Takeaways

Tracing GC starts from GC roots and follows object references to identify reachable objects. Marking flags live objects; mark-sweep scans and reclaims dead regions, but can leave fragmentation behind. Copying moves live objects to a target region, updates references, and reuses the source region; it is efficient when the survival ratio is low, but requires destination space and pays the cost of moving live objects. Mark-compact computes new addresses, updates references, and packs live objects into a contiguous area, reducing fragmentation at the cost of time and memory bandwidth.

Real collectors combine these techniques across generations, regions, and concurrent/stop-the-world phases. When reading GC logs, identify the collector, collection type, live set, amount of relocated data, evacuation results, and pauses. Use JFR to inspect allocations, heap dumps with dominator trees to find retained objects, and track native memory separately when the Java heap does not explain process memory usage.
