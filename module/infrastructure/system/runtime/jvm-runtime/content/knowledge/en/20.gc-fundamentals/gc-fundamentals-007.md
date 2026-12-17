# Read Barriers, Write Barriers, Card Tables, and Remembered Sets

A garbage collector does not only need to know which objects are reachable from stacks and static fields. It must also track references created or modified while the application is running. For example, an object in the old generation can point to a new object in the young generation; a heap region being collected can receive references from another region; or a concurrent collector may be marking objects while the application overwrites a reference field.

The JVM uses **GC barriers** to maintain the information the collector needs when the program reads or writes references. Write barriers typically execute around reference stores to record changes, dirty cards, or preserve marking snapshots. Read barriers (load barriers) can execute when the application reads references to check, fix, or redirect references in concurrent moving collectors. A **card table** is a structure marking heap regions that may contain references needing inspection; a **remembered set** stores information about incoming references into a collected space or region.

These mechanisms are GC implementation details and depend on the collector and JDK. They are not Java synchronization APIs and do not replace `volatile`, `synchronized`, CAS, or the happens-before rules of the Java Memory Model.

## 1. Why does GC need barriers?

### 1.1 Heap mutates while the application runs

Suppose an old, long-lived object is held in a cache. Later, the application assigns a newly allocated object into a field of that old object:

```java
final class Parent {
    Child child;
}

Parent cachedParent = longLivedParent;
cachedParent.child = new Child();
```

`cachedParent` may reside in the old generation, while `Child` was just allocated in the young generation. If GC collects the young generation by scanning only stacks and young objects, it could miss the reference from the old object to the young object. The collector would risk reclaiming `Child` even though the application can still reach it via `cachedParent.child`.

GC needs an efficient way to know which old-heap regions might hold references into the area being collected. Scanning the entire old generation on every young collection can be prohibitively expensive. Write barriers and remembered sets limit scanning work to changed or relevant regions.

### 1.2 Concurrent marking must also track mutations

With a concurrent collector, GC can mark objects while Java threads keep running. Between two observations by the collector, the application can overwrite a reference:

```java
parent.child = oldChild;
// Concurrent marking is underway.
parent.child = newChild;
```

If the collector only saw the final value, it could lose track of an object that needed to be considered reachable under the snapshot at the start of marking. A pre-write barrier can record the old reference before it is overwritten, depending on the marking algorithm.

### 1.3 Barriers bridge application code and the collector

The compiler/JVM can insert auxiliary operations into reference read/write paths. In Java source code, developers see only ordinary field assignments or reads; at the machine-code level, those operations may include checks, card marks, reference enqueues, or slow-path calls.

```mermaid
flowchart TD
    A[Java code reads/writes a reference] --> B{Which operation does the collector track?}
    B --> C[Write barrier]
    B --> D[Read / load barrier]
    C --> E[Track old/new reference or dirty card]
    D --> F[Check/remap/forward reference]
    E --> G[Remembered set or marking metadata]
    F --> H[Valid reference to continue]
```

Not every collector uses both read and write barriers for every operation. Some collectors rely primarily on write barriers; concurrent moving collectors can use load barriers on reference reads.

## 2. What is a write barrier?

### 2.1 Barrier around reference writes

A write barrier is auxiliary work the JVM performs when Java code writes a reference into a field, array element, or collector-managed heap slot. Depending on the algorithm, a barrier may:

- Record the old reference value before it is overwritten.
- Mark the card containing the modified source object.
- Record the new reference or place info into a processing queue.
- Update metadata needed so concurrent marking/relocation stays accurate.

A write barrier can consist of a pre-write barrier, a post-write barrier, or both. The names describe timing relative to the store operation; exact goals depend on the collector.

### 2.2 Pre-write barrier

A pre-write barrier runs before the old reference is overwritten. A major example is the SATB (Snapshot-At-The-Beginning) pre-barrier in G1 concurrent marking. When the application updates a reference field, the barrier can record the old value into a buffer if marking is active.

```text
old = object.field
SATB_pre_barrier(old)   // Record old reference if needed
object.field = newValue
```

The goal is to preserve a snapshot view of the heap at the start of marking. If `old` belonged to the live snapshot graph, the collector can still process it even though the application replaced the field with `newValue`.

Pre-barriers do not mean every collector logs old references. Incremental-update marking and other collectors can use different strategies to ensure live objects are not missed.

### 2.3 Post-write barrier

A post-write barrier runs after the reference write. A common task is marking the card containing the source object so the collector knows that heap region changed:

```text
object.field = newValue
post_write_barrier(addressOf(object.field))
```

If the source object resides in the old generation and the new reference points to a young object, the card mark tells the collector that old-heap region may contain an old-to-young reference. When young GC runs, the collector can scan the relevant cards rather than scanning the entire old generation.

In G1, card marking also feeds remembered-set construction for regions. That is why post-write barriers and card tables are often discussed together.

### 2.4 Pseudocode illustrating a store with two barriers

```text
storeReference(source, slot, newValue):
    oldValue = load(slot)

    if SATB_marking_is_active:
        if oldValue != null:
            enqueue_old_reference(oldValue)  // pre-write barrier

    store(slot, newValue)

    if source_region_may_reference_other_relevant_region:
        mark_card(addressOf(slot))            // post-write barrier
```

This is pseudocode explaining the concept, not actual source code from G1 or any specific collector. The JVM can combine, omit, or optimize barriers when proven unnecessary. Some store paths use a short fast path and only call a slow path when metadata requires handling.

## 3. SATB and incremental update

### 3.1 Snapshot-At-The-Beginning (SATB)

SATB defines a logical snapshot of the object graph at the moment concurrent marking begins. The goal is to ensure objects reachable in the snapshot are not missed simply because the application mutates references during marking.

A pre-write barrier can record the old reference before the store overwrites it. The collector later processes logged references to continue marking under snapshot semantics.

Example:

```text
Before marking:      root -> A -> B
Application mutates: A.child = C
Current heap:        root -> A -> C
Snapshot to retain:  root -> A -> B
```

Without recording the old reference `B`, the collector might never see `B` even though it belonged to the initial snapshot. The SATB pre-barrier preserves that reachability path during marking.

SATB can retain some objects that have already become unreachable in the current heap until the marking cycle completes. That is a consequence of snapshot semantics, not necessarily a memory leak.

### 3.2 Incremental update

Incremental-update marking tracks newly created references while marking is running, or re-marks source/target objects according to collector rules. The goal is to ensure the collector does not miss an object that became reachable via a reference mutation.

Conceptual example:

```text
Collector has already scanned A.
Application writes A.child = B during marking.
Barrier records the change or marks A/B for additional scanning by the collector.
```

SATB and incremental update differ in how they preserve marking correctness:

| Aspect | SATB | Incremental update |
|---|---|---|
| Perspective | Snapshot of the object graph at start time. | Tracks mutations to update the set of objects needing marking. |
| Typical barrier | Pre-write barrier recording old reference. | Barrier recording new reference or source object needing rescan. |
| Observable effect | Objects detached from the current graph can still be retained until cycle end. | Objects newly linked during marking are brought into the scan. |
| Collector | G1 uses SATB for concurrent marking. | Strategy used in certain algorithms/collectors; details depend on implementation. |

Do not treat SATB as the sole or default write barrier for every JVM. Read the specific collector's documentation.

## 4. What is a card table?

### 4.1 Dividing the heap into logical cards

A card table is a metadata structure mapping heap addresses to small regions called **cards**. When a reference write modifies a heap region, the write barrier marks the corresponding card as dirty.

```mermaid
flowchart TD
    H[Heap address space] --> C[Divided into logical cards]
    C --> C1[Card 0]
    C --> C2[Card 1]
    C --> C3[Card 2]
    C --> C4[Card ...]
    C2 --> D[Card table entry marked dirty]
    D --> R[GC/refinement processes the card]
```

A card table does not store full object references directly. It marks a heap region that may hold references needing inspection. The collector scans that card's memory range to find actual references.

### 4.2 Why mark by card?

Updating exact per-object or per-field metadata on every reference write would incur heavy metadata overhead. A card table uses coarser granularity:

- One entry represents a heap address range.
- The write barrier computes the card index from the address of the written slot.
- The entry is marked dirty or updated to the corresponding state.
- GC/refinement scans the card to identify actual references.

In some HotSpot collectors, the card table is implemented as a byte/metadata array with one entry per card; exact card size and state encoding are implementation details, not Java contracts. Do not hard-code an assumption that a card always has one fixed size across all JVMs.

### 4.3 Dirty cards can contain false positives

A dirty card only indicates that the region needs inspection. It does not prove there is definitely a reference into the generation/region being collected. A card can be marked dirty by a store whose reference was later cleared, or whose new reference does not target a region GC cares about.

The collector scans the card and inspects actual reference fields. Because a card is a coarse unit, some extra work may occur in exchange for lower per-field write metadata overhead.

### 4.4 Dirty card queues and refinement

In collectors such as G1, newly dirtied cards can be placed into a queue mechanism for deferred processing. Concurrent refinement threads can scan dirty cards and update target region remembered sets. Some cards are processed while the application runs; remaining pending cards can be processed during required GC phases.

```mermaid
flowchart LR
    A[Java reference store] --> B[Post-write barrier]
    B --> C[Mark card dirty]
    C --> D[Dirty card queue]
    D --> E[Concurrent refinement]
    E --> F[Scan references in card]
    F --> G[Update target region remembered set]
```

Asynchronous processing spreads out barrier/refinement overhead, yet if the application writes references too rapidly or refinement falls behind, queue/card backlogs can grow and force the collector to do extra work during GC phases.

## 5. What is a remembered set?

### 5.1 Storing information about incoming references

A remembered set (RSet) records external regions outside a heap space/region that may contain references pointing into it. When the collector only collects part of the heap, it needs to find incoming references from uncollected areas to determine whether objects inside the collection set remain reachable.

In generational GC, a key example is references from the old generation to the young generation. In region-based collectors like G1, a region's RSet records external sources that may point into it, not limited solely to old-to-young.

### 5.2 Old-to-young references

Suppose an old object `Parent` points to a young object `Child`:

```text
Old generation                  Young generation
┌───────────────────┐           ┌──────────────────┐
│ Parent            │ ────────> │ Child            │
│ field: child      │           │                  │
└───────────────────┘           └──────────────────┘
```

When young GC runs, the collector must treat `Child` as live if `Parent` remains reachable. Because it does not want to scan the entire old generation on every young GC, the collector uses the remembered set/card table to find old regions that may hold references to young objects.

### 5.3 G1 region-level RSets

G1 divides the heap into many regions. A collection may choose only a subset of regions, called the collection set. For each region being collected, G1 must know which references from outside regions might point into it.

The target region's RSet stores info about external cards/sources that may contain incoming references. During collection, G1 uses that information as part of root scanning to locate references entering the collection set.

```mermaid
flowchart TD
    subgraph R1[Region A - outside collection set]
        A[Object A]
    end
    subgraph R2[Region B - collection set]
        B[Object B]
    end
    subgraph R3[Region C - outside collection set]
        C[Object C]
    end
    A --> B
    C --> B
    RSET[Region B RSet] -. records source cards in A and C .-> R2
```

The diagram illustrates two external sources pointing into Region B. The RSet helps the collector locate relevant source regions without scanning every region in the heap.

### 5.4 RSets do not necessarily store each exact reference

An RSet is typically card-based or backed by metadata structures of appropriate granularity. It can record source cards likely to contain references into the target region; during collection, the collector scans those cards to locate actual references.

Therefore:

- Card table is the structure marking modified heap regions.
- Remembered set is information used to locate incoming references into a target area/region.
- Dirty card queue/refinement is the mechanism processing modified cards and updating remembered sets.

These three concepts are related, not synonymous.

## 6. How card tables and remembered sets cooperate in G1

### 6.1 A reference write

When Java code writes a reference to a field:

1. The store writes the new reference value.
2. The post-write barrier identifies the card containing the modified field.
3. The card is marked dirty if needed.
4. The card may be enqueued for refinement processing.
5. Refinement scans the card and identifies references pointing into other regions.
6. The target region's RSet is updated for future collections.

Some steps can be deferred, coalesced, or handled in another phase depending on GC state. This is G1's conceptual model, not a mandatory machine-instruction sequence for every store.

### 6.2 Why can remembered sets become large?

RSets must store info about incoming cross-region references. Workloads creating many cross-region references can bloat RSets and require extra metadata and CPU for updating, scanning, and refinement.

Examples:

- A large object graph spread across many regions.
- Many old objects continuously updating references to objects in other regions.
- Caches or registries with complex cross-referencing structures.
- Applications with many object arrays pointing across diverse regions.

A large RSet does not automatically prove a memory leak. It reflects the cost of tracking reference relationships across regions; examine GC logs and workload before drawing conclusions.

### 6.3 Barrier and refinement cost

Write barriers add work to reference write paths. If stores happen very frequently, barrier and card-marking overhead can impact throughput. Refinement threads also consume CPU scanning cards and updating RSets.

Collectors must balance metadata-write cost against heap-scanning cost per collection. Barriers usually keep a short fast path and defer heavier work to queues/refinement or GC pauses.

## 7. What is a read barrier (load barrier)?

### 7.1 Barrier on the reference read path

A read barrier or **load barrier** is an auxiliary operation performed when Java code loads an object reference from a field, array, or heap slot. Depending on the collector, the barrier can:

- Inspect metadata attached to the reference or object.
- Detect that the object has moved and follow a forwarding pointer.
- Remap the reference to the current address.
- Help the collector maintain consistency during concurrent evacuation/relocation.
- Take a rare slow path when the fast path detects a special state.

Not every collector inserts a load barrier on every reference read. It is a central strategy in certain concurrent moving collectors such as ZGC or Shenandoah; exact mechanics vary by collector version and mode.

### 7.2 Why do collectors need load barriers?

A concurrent moving collector can relocate objects while the application continues running. A thread might hold a reference to an old object location or read a reference from an un-remapped field. A load barrier lets the runtime handle that case when the reference is used.

```text
Java code: value = holder.field

Load barrier:
    inspect reference/metadata
    if object was forwarded or needs remap:
        resolve current address/identity
    return valid reference to Java code
```

This pseudocode illustrates the idea. Forwarding state encoding, pointer metadata, and slow paths depend on the collector.

### 7.3 ZGC and colored pointers/load barriers

ZGC uses pointer metadata (often described via colored pointers) and load barriers to support concurrent marking, relocation, and remapping phases. When Java code loads a reference, the barrier can check the pointer's state; if needed, the runtime handles remapping or forwarding to provide a valid reference.

Details of bit layouts, pointer coloring, barrier fast paths, and relocation phases vary across ZGC generations and JDK releases. Do not hard-code a fixed bit layout or assume all ZGC versions share the exact same pointer scheme.

### 7.4 Shenandoah and forwarding pointers

Shenandoah also uses load barriers and forwarding metadata to support concurrent evacuation/relocation. When an object is moved, forwarding info lets threads find the new object copy and continue using the right reference.

Exact barrier names and paths depend on the Shenandoah version. The core idea is that read barriers help handle references while objects may be moving concurrently.

### 7.5 What costs do read barriers carry?

Load barriers sit on reference load paths, which execute very frequently. Collectors must keep the fast path cheap, usually checking metadata quickly and entering a slow path only when state requires additional work.

Potential costs include:

- Additional check instructions when loading references.
- Branches or conditional operations on hot paths.
- Slow-path calls when remapping/forwarding is needed.
- Increased register pressure and code size.
- Interaction with CPU caches and pointer metadata.

In return, the collector can relocate objects concurrently and reduce whole-application pauses. This is a trade-off between tiny per-read overhead and concurrent GC capability.

## 8. Distinguishing read barriers, write barriers, and Java `volatile`

| Mechanism | Triggered By | Purpose | Is it a Java synchronization API? |
|---|---|---|---|
| Read/load barrier | Loading a reference from heap | Checks/remaps/forwards references for the collector. | No. |
| Write barrier | Writing a reference to heap | Records old/new references, marks cards, or assists marking. | No. |
| `volatile` read/write | Accessing a `volatile` field per Java code | Provides visibility and ordering per JMM. | Yes. |
| CAS/atomic RMW | Atomic updates per API | Ensures atomicity and memory effects per API. | Yes, via concurrency APIs. |

A field can be both a GC-tracked reference field and declared `volatile` by the application. In that case, the JVM must preserve both JMM semantics and GC barrier requirements. Both mechanisms serve two separate contracts.

Do not rely on GC write barriers to publish data to other threads. Conversely, do not assume declaring a field `volatile` removes card marking or SATB barriers needed by the collector.

## 9. How does the JVM optimize barriers?

### 9.1 Barrier fast paths and slow paths

A barrier is usually designed with a short fast path for the common case and a slow path for special states. For example, card marking may only compute a card index and write one byte/entry; when a queue fills or further work is needed, the runtime takes a slow path.

The JIT can inline parts of barrier stubs, eliminate unneeded barriers when proven safe, or coalesce metadata updates. Implementation depends on collector, compiler tier, CPU architecture, and JDK.

### 9.2 Array stores and field stores

Barriers apply to reference writes that the collector must track. For reference arrays, writing an element can also create or modify a cross-generation or cross-region edge. Primitive stores like `int` do not create object reference edges and normally do not need the same reference barriers.

Some stores may undergo type, null, or array-store checks before a barrier runs. Do not infer exact machine-code instruction ordering from simple pseudocode; the JVM must preserve both exception semantics and GC correctness.

### 9.3 Null references

Writing `null` can also remove an edge in the object graph. Under SATB, the old value may need to be logged before being overwritten with `null`; under card marking, the source area may be marked so remembered sets update or clear stale entries when refinement scans.

Not every `null` store requires the exact same work as storing a new reference. Collectors can optimize based on the value and GC state.

## 10. Common scenarios

| Symptom | Related Mechanism | Investigation Direction |
|---|---|---|
| Young GC must scan extensive old data | Old-to-young references or large remembered sets. | Inspect card/refinement behavior and object graph layout. |
| High G1 refinement CPU | Many dirty cards or card queue backlog. | Correlate GC logs, reference-write workload, and thread CPU. |
| Costly RSet metadata/processing | Heavy cross-region references. | Inspect region topology, live graph, and collector logs. |
| Concurrent marking retains objects longer than expected | SATB logs old references per snapshot. | Check marking timestamps and GC cycles; do not conclude a leak from one cycle. |
| ZGC/Shenandoah shows load-barrier activity | References need remapping/forwarding during concurrent relocation. | Check JFR/GC logs for the specific JDK and collector running. |
| Throughput drops when mutating many reference fields | Write barrier/card marking traffic increased. | Profile hot stores and evaluate data structures. |
| Pauses increase due to GC root scans | Large stack roots or metadata/scan workload. | Correlate safepoint/GC logs and thread states. |

## 11. Observing with GC logs and JFR

### 11.1 Enabling GC logging

On JDK 9 and later, Unified Logging can be enabled:

```bash
java \
  -Xlog:gc*,gc+remset=debug,gc+refine=debug:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

Specific tags vary by collector and build. Use `java -Xlog:help` on the exact runtime to verify supported tags. Do not assume all JDK builds emit the exact same fields or granularity.

For G1, remembered-set and refinement logs can reveal processed card counts, refinement activity, and associated costs. Exact tag names and formatting vary across versions.

### 11.2 What to look for

- Frequency of young/mixed/full collections.
- Pause times and time spent in remembered-set-related phases.
- Region/card counts or RSet metadata if logged.
- Refinement activity and signs of backlog.
- Humongous regions and old region occupancy if the workload allocates large objects.
- For concurrent collectors, marking/relocation/remap phases and load-barrier-related events if recorded by the runtime.

### 11.3 JFR

Java Flight Recorder can correlate GC events with CPU samples, allocations, thread states, and pauses. Start a recording:

```bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=60s filename=gc-analysis.jfr
```

Inspect event metadata to see which events your recording/JDK provides:

```bash
jfr summary gc-analysis.jfr
jfr metadata gc-analysis.jfr
```

Not every collector emits separate detailed events for every read/write barrier. Without direct events, use GC logs, CPU profiles, and workload analysis to infer barrier/refinement cost.

### 11.4 Heap dumps do not directly show the card table

Heap dumps are useful for inspecting object graphs, dominators, and reference chains. They are generally not a direct tool for inspecting a collector's internal card table or remembered sets. Use GC logs, diagnostic commands, JFR, and JVM-specific diagnostics to analyze GC metadata.

## 12. Analyzing an old-to-young reference example

Suppose a service maintains a long-lived cache:

```java
final class CacheEntry {
    Object payload;
}

final class Cache {
    private final CacheEntry[] entries = new CacheEntry[10_000];

    void replace(int index, Object payload) {
        entries[index].payload = payload;
    }
}
```

`Cache` and `CacheEntry` may live long; new payloads are allocated in the young generation. Each time `replace()` writes a new reference into an old object, the collector may need a write barrier to record the source region.

When young GC runs:

1. GC scans direct roots from threads, statics, and runtime.
2. GC consults remembered-set/card information relevant to the collected young space.
3. Source cards are scanned to find remaining old-to-young references.
4. Referenced payloads are retained; unreachable payloads can be reclaimed.

If the application updates millions of entries per second, card marking/refinement can generate extra CPU traffic. The fix is not removing barriers—barriers are part of correctness. Measure data structures, update rates, and GC cost before altering design.

## 13. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Write barriers exist only for generational GC. | They can also support concurrent marking, relocation, and other collector invariants. |
| A read barrier is a Java `volatile` read. | Read barriers are internal GC operations on reference loads; `volatile` is a JMM memory access mode. |
| The card table stores every reference. | The card table marks heap regions needing scans; actual references are found when scanning cards. |
| Remembered set and card table are the exact same structure. | Card tables mark dirty regions; remembered sets record sources that may point into a target region. |
| A dirty card guarantees an old-to-young pointer is present. | A dirty card only signals a region needs inspection; it can be a false positive. |
| SATB pre-barriers record the new reference. | SATB pre-barriers typically record the old reference before it is overwritten. |
| G1 RSets store only old-to-young edges. | G1 region RSets can record incoming references from other regions, not solely old-to-young. |
| GC barriers establish happens-before for the application. | Barriers serve GC invariants; applications must still use JMM synchronization. |
| Every collector uses identical read and write barriers. | Barrier strategy depends on collector, algorithm, and JDK. |
| Large RSets automatically mean a memory leak. | They can reflect many cross-region edges or heavy reference mutation; further evidence is needed. |

## 14. Workflow for investigating barrier and remembered-set cost

1. Identify the actual collector and JDK running.
2. Collect GC logs with tags supported by the collector; do not apply G1-specific tags to other collectors if unsupported.
3. Determine whether the issue lies in pauses, concurrent CPU, refinement backlog, RSet processing, or load-barrier hot paths.
4. Use JFR/CPU profiles to identify threads and methods incurring related costs.
5. For old-to-young pressure, inspect long-lived caches/registries frequently receiving new objects.
6. For cross-region pressure, examine the object graph and how references span regions.
7. For concurrent moving collectors, check relocation/remap phases and load-barrier activity per JDK documentation.
8. Use heap dumps to understand object graphs and retention, without treating them as direct dumps of card tables/RSets.
9. Modify workload or data layout when evidence supports it; do not disable required barriers or alter memory modes trying to dodge GC barriers.
10. Re-measure throughput, pauses, GC CPU, refinement, and tail latency under a representative workload.

## 15. Key takeaways

- GC barriers are auxiliary operations executed by the JVM/compiler around certain reference reads/writes to preserve collector invariants.
- Write barriers can include pre-write and post-write work; pre-barriers may log old references, while post-barriers may mark cards.
- SATB maintains a logical snapshot by recording old references before overwrite; incremental update tracks new references or objects needing rescanning.
- Card tables divide the heap into logical cards and flag modified regions; a dirty card does not guarantee a retained reference is present.
- Dirty card queues/refinement process modified cards and can update remembered sets.
- Remembered sets record external sources that may point into a collected space/region, avoiding full-heap scans.
- Generational GC uses remembered info to find old-to-young references; G1 uses region-level RSets to find incoming references from outside the collection set.
- Read/load barriers run on reference loads and can check/remap/forward references in concurrent moving collectors like ZGC or Shenandoah.
- Card tables, remembered sets, and barriers are related concepts, not synonyms; implementation details depend on collector/JDK.
- GC barriers are not Java synchronization actions, do not create happens-before, and do not replace `volatile`/locks/CAS.
- Use GC logs and JFR/CPU profiles to observe refinement/collector activity; heap dumps are suited to understanding object graphs and retention.

When analyzing a GC pause or high GC overhead, identify which reference mutations the collector needs to track. Write barriers can record old references or mark cards; refinement turns cards into remembered-set information; read barriers can help concurrent collectors resolve relocated references. Separating these three layers explains why GC does not always have to scan the entire heap and why different collectors carry different reference read/write costs.
