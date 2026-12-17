# The Generational Hypothesis and Object Relocation Scenarios

Most objects in many Java applications have short lifetimes: they are created to handle a single request, compute an intermediate result, or pass data between steps, and soon become unreachable. A smaller subset of objects live longer, such as caches, configuration, sessions, or shared data. The **generational hypothesis** exploits this tendency by organizing the heap into regions with distinct roles and collecting areas containing newer objects more frequently.

When an object survives a young collection, the collector may copy it to a Survivor region and increment the object's age. If the object continues surviving, it can be promoted to the Old generation. Objects can also be moved between regions within the same generation when the collector evacuates or compacts the heap. Relocation is a JVM memory management detail; Java object identity and semantics remain unchanged.

This lesson belongs to the **GC Fundamentals** chapter of the RUNTIME_JVM_RUNTIME module. The module explores JVM internals from class loading, execution, memory model, and GC to threading and resource management; this lesson focuses on why generational GC exists, object lifecycles through Eden/Survivor/Old, promotion conditions, remembered sets, and how to read evidence when objects are relocated.

After this lesson, you will be able to:

- Explain the two observations behind the generational hypothesis and its limits.
- Describe Eden, Survivor, and Old generation in the classic generational model.
- Trace an object's path from allocation to survival, aging, and promotion.
- Distinguish object age, tenuring threshold, and promotion.
- Explain why objects can be promoted early or relocated within the same generation.
- Understand the role of GC roots, write barriers, card tables, and remembered sets.
- Distinguish object relocation from object recreation or identity changes.
- Identify survivor overflow, promotion pressure, evacuation failure, and humongous allocations in collector-appropriate ways.
- Read unified GC logs and JFR to evaluate allocation rate, survivor age, promotion, and live set.

## 1. What is the generational hypothesis?

The generational hypothesis is an empirical observation used to design garbage collectors. It is commonly expressed through two tendencies:

1. **Most objects die young:** shortly after creation, many objects are no longer referenced.
2. **Objects that have lived long tend to keep living:** objects that survive multiple collection cycles have a higher probability of surviving longer than newly created objects.

This is a statistical tendency across many workloads, not a law guaranteeing every program follows it. An application may allocate many long-lived objects, maintain an unbounded cache, or run workloads where most objects persist. In such cases, the benefits and behavior of generational collection may differ from expectations.

### 1.1. Why is this hypothesis useful?

If most objects die early, the collector does not need to scan the entire heap during every collection. It can focus on the young generation, where new objects are allocated. When collection occurs, it only needs to copy surviving objects to a destination region; the rest of the source region can be reused quickly.

Long-lived objects are gradually moved into the Old generation. That area is generally collected less frequently because the live object ratio is higher and processing it can be more expensive.

### 1.2. Benefits and trade-offs

- Young collections usually process a region smaller than the total heap.
- Copying live objects can be efficient when the survival ratio is low.
- Allocation in the young area can often use very fast bump-pointer/TLAB paths.
- Longer-lived objects must be tracked and may be copied multiple times before promotion.
- Promotion increases pressure on the Old generation.
- If a workload lacks a high infant-mortality rate, copying costs, remembered-set scanning, or old-generation collections can increase.

Generational GC optimizes for lifetime distribution; it does not eliminate the cost of managing objects.

## 2. The Eden, Survivor, and Old generation model

In the classic generational model, the heap is divided into:

- **Young generation:** where new objects are typically allocated.
- **Eden:** the region receiving most new allocations.
- **Survivor spaces:** regions holding objects that survive a young collection.
- **Old generation (tenured):** the region holding longer-lived or promoted objects.

Some collectors split the young generation into Eden and two Survivor spaces, commonly called From-space and To-space. Exact names and organization depend on the collector; not every JVM uses this exact physical layout.

```mermaid
flowchart TB
    A[Object allocation] --> E[Eden]
    E -->|Young GC: object survives| S1[Survivor From]
    S1 -->|Next Young GC| S2[Survivor To]
    S2 -->|Survives further and meets criteria| O[Old generation]
    E -->|No longer reachable| X[Memory reclaimed for reuse]
    S1 -->|No longer reachable| X
    S2 -->|No longer reachable| X
```

The diagram illustrates a common path. Objects can be promoted prematurely, large allocations can follow a different path, and region-based collectors can relocate objects under their own policies.

### 2.1. Eden

Eden is the area receiving most new object allocations in classic generational collectors. When Eden has room, allocation can simply advance an allocation pointer. When Eden runs out of space, the JVM can trigger a young collection to reclaim dead objects and free space for subsequent allocations.

### 2.2. Survivor spaces

Survivor spaces retain objects still alive after a young collection. In a copying model with two survivor spaces, one space acts as From-space (source) and the other acts as To-space (target). Surviving objects are copied from Eden and From-space to To-space. After collection, the two spaces swap roles for the next cycle.

Having two spaces gives the collector an empty target space to copy live objects without compacting in place. Survivor size and survival ratio affect how many objects can be retained in the young generation.

### 2.3. Old generation

The Old generation holds longer-lived objects or objects moved into the old area per collector policy. It is usually collected less frequently than the young generation. In region-based collectors like G1, the old generation is not necessarily a single contiguous address range; it can consist of multiple heap regions assigned the Old role.

## 3. Fast allocation in the young generation

Many HotSpot collectors allocate objects inside a thread-local allocation buffer (TLAB). A TLAB is a slice of Eden reserved for a single thread, allowing most allocations to avoid contending on a shared allocation pointer.

On the fast path, allocation can equate to:

1. Checking whether the object fits in the remaining TLAB space.
2. Reading the current allocation pointer address.
3. Advancing the pointer by the aligned object size.
4. Initializing headers/fields per JVM rules.

If an object does not fit in the TLAB, the JVM can allocate a new TLAB or use an out-of-TLAB allocation path. Out-of-TLAB allocation does not mean the object is definitely placed straight into the Old generation; placement depends on the collector, object size, and runtime policy.

### 3.1. Why does fast allocation matter?

Many applications create numerous intermediate objects. If the allocation path is cheap and young collections reclaim dead objects efficiently, overall overhead can stay low even at high allocation rates.

A high allocation rate by itself does not prove a memory leak. Distinguish:

- **Allocation rate:** how fast new objects are created.
- **Live set:** the amount of objects still reachable after collection completes.
- **Promotion rate:** how fast objects move into the Old generation.
- **Retained growth:** growth in long-lived data over time.

A program with a high allocation rate yet stable live set can behave normally. Conversely, continuously rising promotion and old-generation occupancy can indicate objects held too long or an unbounded cache.

## 4. How does an object move through young collections?

Suppose a thread creates an `OrderContext` object in Eden. That object remains held by an active local variable or another structure. When a young GC runs, the collector identifies objects reachable from GC roots and cross-region references.

If the object is alive, the collector can copy it to Survivor To-space. The object's age increments per collector policy. At the next young collection, if still alive, it may be copied to the other Survivor space, or promoted to the Old generation once criteria are met.

```mermaid
sequenceDiagram
    participant E as Eden
    participant F as Survivor From
    participant T as Survivor To
    participant O as Old generation
    E->>T: Young GC 1: object survives, copied
    Note over T: Age increases
    T->>F: Young GC 2: object survives, copied
    Note over F: Age keeps increasing
    F->>O: Reaches tenuring/promotion criteria
    Note over O: Object continues living in Old area
```

This is a conceptual example. Collectors may copy objects from multiple source areas, promote earlier, or move objects according to region policies. Not every object passes through both Survivor spaces.

### 4.1. Dead objects during a young collection

If an object is no longer reachable from any GC root and is not retained by another reachable object, the collector does not need to copy it to the target space. Its space is reclaimed when the source space is reused.

### 4.2. Surviving objects

Reachable objects are retained. In a copying collector, the object is copied to the target region and required references are updated to point to the new location. The old copy in the source region is no longer authoritative once relocation completes.

### 4.3. Long-lived objects

Objects surviving multiple young collections can bounce between Survivor spaces. When the collector decides an object is old enough or Survivor space is unsuitable, the object can be promoted to the Old generation.

## 5. Age, tenuring threshold, and promotion

**Age** is information tracked by the collector to estimate how many young collections or related cycles an object has survived. Age is typically stored in the object header or implementation metadata. It is not a Java field directly read by applications.

**Tenuring threshold** is the age limit used when deciding whether to move an object to the Old generation. Once an object reaches this threshold, the collector may promote it instead of copying it into Survivor again.

### 5.1. The threshold can change

Do not assume the tenuring threshold is always a fixed number. Some collectors, including HotSpot G1, can adapt the threshold based on survivor volume and the target of keeping Survivor occupancy within bounds. `-XX:MaxTenuringThreshold` sets the ceiling in collectors/versions that support it; the effective threshold can be lower.

Flag meanings and support vary by collector and JDK. Verify flags on the running runtime rather than applying one interpretation across all collectors.

### 5.2. Promotion is not caused by age alone

Objects can be promoted before reaching maximum age if Survivor space lacks room or collector policy needs to free space. Some collectors have pretenuring mechanisms or separate allocation paths for large objects; these are implementation policies, not universal Java rules.

### 5.3. Promotion pressure

Promotion pressure increases when many objects survive and move into the Old generation over a short window. This can occur when:

- Requests hold objects longer than expected.
- Caches or sessions grow rapidly.
- Survivor spaces are too small relative to the survival rate.
- The workload allocates many large objects or long-lived objects.
- Adaptive policy lowers the tenuring threshold.
- The collector lacks enough destination space to keep surviving objects in the young generation.

A high promotion rate can fill the Old generation quickly and trigger concurrent/mixed/full collections more frequently depending on the collector.

## 6. Scenarios where objects are relocated

Objects can move for several different reasons. Distinguish generational promotion from relocation between physical regions.

| Scenario | Source Region | Possible Target Region | Reason |
|---|---|---|---|
| Young object survives first collection | Eden | Survivor | Object remains reachable after young GC. |
| Object survives additional collections | Survivor From | Survivor To | Object remains alive but is not yet promoted. |
| Object reaches age or survivor lacks space | Survivor/young | Old | Tenuring/promotion policy. |
| Large object | Collector-dependent allocation path | Possibly Old/large-object region | Avoid copying oversized objects repeatedly or per collector policy. |
| Old object in a compacting collector | Old | Another location in Old | Reduce fragmentation or compact memory. |
| Object in an evacuated region | Source region | Another target region | Collector reclaims source region or balances heap. |

Not every collector implements Eden/Survivor/Old the exact same way. The table illustrates common scenarios in generational or region-based collectors.

### 6.1. Eden to Survivor

This is the typical case after young GC. Reachable objects in Eden are copied to Survivor To-space. Once collection completes, Eden can be reused for new allocations.

### 6.2. Survivor to Survivor

Objects surviving the next collection can be copied to the other Survivor space. Age increments and the collector re-evaluates keeping the object in the young generation.

### 6.3. Survivor to Old: promotion

When an object reaches the tenuring threshold or Survivor space lacks capacity, the collector can move the object to the Old generation. Thereafter, the object can be collected in old/mixed/full collections depending on the collector.

### 6.4. Old to Old: compaction or evacuation

Relocation does not happen only when changing generations. A collector can move live objects within the Old generation to another position or region to reclaim the source space, reduce fragmentation, or complete evacuation.

For instance, G1 divides the heap into regions. During a mixed collection, G1 collects young regions and a selected set of old regions according to policy. Live objects in source regions are evacuated to destination regions, allowing source regions to be reclaimed. An object already in the Old generation can stay in the Old generation after relocation.

### 6.5. Large objects and humongous allocations

A large object may not fit the normal path of copying through Survivor spaces like small objects. In G1, objects roughly half a region size or larger are handled as **humongous objects**, using one or more contiguous humongous regions under G1 rules. Exact thresholds and details depend on region size and JDK.

Humongous objects do not always pass through Eden/Survivor like small objects. They can strain region availability and trigger earlier collections if the heap lacks suitable contiguous regions. Do not generalize G1's humongous rules to every collector.

## 7. Moving objects does not change Java object identity

A moving collector can change an object's physical address. Nevertheless, a Java program must continue observing the semantics of the exact same object:

- `==` between two references to the same object yields the same result as before.
- `System.identityHashCode()` preserves consistency per Java's contract.
- Monitor/synchronization state stays properly attached to the object.
- References from stacks, registers, heap fields, and runtime structures must be updated or handled via the collector's relocation mechanism.

Therefore, Java applications must not assume objects have stable physical addresses. A Java reference is not a raw pointer an application can save and reuse after GC moves the object.

### 7.1. Forwarding and updating references

In some moving collectors, when an object is copied, the runtime records the mapping between old and new addresses (such as forwarding information). The collector uses this information to update references in roots and object fields. Modern collectors may use load barriers, colored pointers, or other mechanisms; not all use the same forwarding-pointer implementation.

### 7.2. GC roots

GC roots are starting points for identifying reachable objects. They typically include:

- References in Java thread stacks and registers.
- Static references/class-related roots.
- JNI global references and runtime handles.
- Other VM-internal roots.

The collector must ensure references from roots point to relocated objects once collection finishes.

### 7.3. Native code and raw addresses

JNI code must follow JNI rules regarding object references and local/global handles. Do not retain raw addresses of Java objects across a collection unless a specific API permits it and the region is pinned under the proper contract. Some JNI APIs can pin arrays or supply pointers temporarily; release them properly and do not assume every collector pins identically.

## 8. Remembered sets, card tables, and old-to-young references

Young GC aims to collect the young generation without scanning the entire Old generation each time. However, objects in the Old generation can hold references to young objects in Eden or Survivor.

Example:

```java
final class Session {
    RequestContext current;
}

// Session lives long in the Old generation.
// Each new request allocates RequestContext in the young generation.
session.current = new RequestContext();
```

If the collector started only from thread stacks and roots without inspecting references from Old to Young, it could miss `RequestContext`, which remains reachable via `session.current`.

### 8.1. Write barriers

The runtime inserts write barriers around certain reference writes to record memory regions that may contain references needing inspection in subsequent collections. When an old object is assigned a reference to a young object, the barrier can mark the corresponding card dirty or update similar metadata.

### 8.2. Card tables

A card table divides the heap into small regions called cards. When a reference write could create an old-to-young edge, the card containing the write location can be marked dirty. The young collector only needs to scan relevant dirty cards rather than the entire Old generation.

### 8.3. Remembered sets

A remembered set stores information about references entering a space/region from other spaces/regions. G1 uses region-level remembered sets to know which regions may point into a region being collected. Structures and update mechanics differ across collectors.

Write barriers and remembered sets are key parts enabling generational/region-based collection to stay accurate without whole-heap scans on every young collection.

## 9. Young collection, old collection, mixed collection, and full GC

GC names and phases depend on the collector; read logs for the exact JDK. Conceptually:

| Collection Type | Typical Scope | Meaning |
|---|---|---|
| Young/minor collection | Young generation or young regions | Reclaims short-lived dead objects and copies survivors. |
| Old collection | Old generation/old regions | Collects long-lived objects; algorithm depends on collector. |
| Mixed collection | Young plus a set of old regions | Reclaims young and a selected subset of old regions, commonly seen in G1. |
| Full GC | Broad or whole-heap scope depending on collector | Can include mark/compact or full-heap processing; typically high cost. |

Not every collector uses the same terminology. For example, G1 has young-only and mixed collections; ZGC/Shenandoah have their own concurrent relocation mechanics. Avoid inferring collection scope from a name alone without checking logs and collector documentation.

## 10. When Survivor space runs out of room

Survivor space has finite capacity. If more objects survive than expected, the collector may promote objects early to make room, adjust thresholds, or use collector-specific fallback handling.

Observable symptoms may include:

- High Survivor occupancy after young GC.
- Decreasing tenuring threshold.
- Rising promoted bytes.
- Rapidly increasing Old generation occupancy.
- Rising young GC pause time or evacuation cost.

In G1, if destination space is insufficient to evacuate live objects, an evacuation failure/to-space exhaustion can occur. Some objects/regions may then require slower handling or lead to a full GC depending on condition and version.

Do not simply increase Survivor size or tenuring threshold without knowing the lifetime distribution. Changes may keep more objects in the young generation, yet also increase copy work and impact pauses.

## 11. Limits of the generational hypothesis

Some workloads do not match the "most objects die young" expectation:

- Caches retaining objects long-term or without bounds.
- Large object graphs retained by static references.
- Session/request contexts held longer than expected.
- Batch processing creating objects that live until the end of the batch.
- Large buffers or arrays with long lifetimes.
- Streaming workloads maintaining a large steady object set.

In these cases, many objects get promoted, the Old generation grows, and the collector must work harder in the old area. That is not necessarily a GC bug; it may reflect workload characteristics or application memory retention.

### 11.1. High allocation rate does not mean a leak

If the allocation rate is high yet the post-GC live set stays flat and promotion rate is low, the workload may simply allocate many short-lived objects. If old occupancy climbs across collection cycles and never drops back to a stable baseline, investigate retained objects, caches, queues, and long-lived references.

### 11.2. Long-lived objects are not always a problem

Caches or configuration data may legitimately need to live long. The question is whether size and lifecycle are controlled, whether capacity/TTL limits exist, and whether they fit within the heap budget.

## 12. Example: allocating short-lived objects while retaining a subset

The following program allocates many short-lived byte arrays and retains a small fraction to simulate objects with longer lifetimes. The goal is to generate a workload with mixed lifetime distributions to observe GC logs.

```java
import java.util.ArrayList;
import java.util.List;

public class GenerationalWorkload {
    private static final List<byte[]> RETAINED = new ArrayList<>();
    private static volatile byte[] transientSink;

    public static void main(String[] args) throws InterruptedException {
        for (int batch = 0; batch < 200; batch++) {
            for (int i = 0; i < 1_000; i++) {
                byte[] payload = new byte[8 * 1024];
                payload[0] = (byte) i;

                if (i % 100 == 0) {
                    RETAINED.add(payload);
                } else {
                    transientSink = payload;
                }
            }

            Thread.sleep(50);
            System.out.println("batch=" + batch
                    + ", retained=" + RETAINED.size());
        }
    }
}
```

In each batch, most payloads are overwritten in `transientSink` and can become unreachable; a small portion is kept in `RETAINED`. The static list keeps retained payloads reachable until the program exits.

The program can allocate several GB in total over its run, while the live set depends on the retained portion and runtime overhead. Lower the batch count or payload size if your test machine has a small heap. Do not treat output from a single run as fixed numbers across all JDKs/collectors.

### 12.1. Compile and run with G1

```bash
javac GenerationalWorkload.java
java -XX:+UseG1GC -Xms256m -Xmx256m \
  -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags \
  GenerationalWorkload
```

G1 is a region-based generational collector. Logs can show young/mixed collections, heap region usage, age distribution, and other metrics depending on the JDK. Tags and levels can differ across builds; verify with:

```bash
java -Xlog:help
```

### 12.2. What to observe?

- Young collection count and pause durations.
- Eden/Survivor/Old region occupancy before and after collection.
- Age table and tenuring threshold if logged.
- Promotion/old-region growth.
- Post-collection heap occupancy and live-set trend.
- Whether mixed collections or full GCs occur.

Do not assume every retained payload will be promoted after exactly N collections. The tenuring threshold can adapt; workload, survivor capacity, and collector policy determine actual outcomes.

## 13. Reading GC logs to track age and promotion

HotSpot unified logging allows selecting specific tags. A useful starting point is:

```bash
-Xlog:gc*,gc+age=trace
```

You can write to a file:

```bash
-Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags
```

Before interpreting logs, verify the actual collector, JDK version, heap size, and flags:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
```

### 13.1. Age table

Some HotSpot collectors log an age table for surviving objects during young collections. The age table reports byte counts broken down by age, helping evaluate how long objects remain in the young generation.

If many bytes cluster at low ages and then vanish, the workload likely has many short-lived objects. If large byte volumes reach higher ages and the threshold drops, survivor pressure or adaptive tenuring policy may be at work.

Not every collector or JDK logs the exact same format. Read the tags and documentation for your exact version.

### 13.2. Promotion and Old generation

Track post-collection old occupancy, promoted bytes if logged, and frequency of old/mixed/full collections. Sustained high promotion rates can fill the Old generation faster than the collector reclaims dead objects.

### 13.3. Illustrative log (not fixed output)

```text
[gc] Pause Young (Normal) ...
[gc,age] Desired survivor size ... new threshold ...
[gc,heap] Eden regions: ... -> ...
[gc,heap] Survivor regions: ... -> ...
[gc,heap] Old regions: ... -> ...
```

These lines merely illustrate the categories of information to look for, not guaranteed verbatim output across every JDK. In real logs, examine timestamps, causes, before/after heap, age tables, and pause durations together.

## 14. Observing with Java Flight Recorder

JFR can record events for GC, heap summaries, allocations, and GC phases. Event names, fields, and default configurations vary by JDK/profile.

Start a recording:

```bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=120s filename=gc-study.jfr
```

Inspect summary and metadata:

```bash
jfr summary gc-study.jfr
jfr metadata gc-study.jfr
```

Depending on the runtime, useful events may include:

- `jdk.GarbageCollection`: collection start/end and type/cause per metadata.
- `jdk.GCHeapSummary`: heap usage at GC-related points.
- `jdk.GCPhasePause`: pause phases if recorded by the profile.
- `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`: allocation samples/events if enabled.
- `jdk.GCConfiguration`: GC configuration when supported by the recording.

Check metadata before printing events:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.GCPhasePause gc-study.jfr
```

JFR allocation events are typically sampled or dependent on recording settings; not every allocation is recorded. Use them to find allocation hot spots, not by summing event counts directly as absolute total allocations unless event semantics explicitly permit it.

## 15. Interpreting signs and forming hypotheses

| Observation | Hypothesis to Verify |
|---|---|
| Frequent young GC with short pauses, stable old occupancy | High allocation rate where objects die young; may be normal workload behavior. |
| High survivor occupancy and dropping tenuring threshold | Many surviving objects or pressure on survivor capacity. |
| Promoted bytes climbing across multiple cycles | Objects live longer or are promoted early; check retention and lifetimes. |
| Old occupancy rises after each cycle and does not stabilize | Possible retained growth, growing caches/queues, or long-lived workload objects. |
| Increasing mixed/full collections | Old generation may be under pressure; inspect live set, fragmentation, and collector policy. |
| Evacuation failure/to-space exhaustion | Insufficient destination space for live objects; check heap headroom, fragmentation, and allocation pressure. |
| Rising humongous regions in G1 | Many large objects or large arrays; check allocation sizes and lifetimes. |
| High allocation rate yet stable post-GC live set | Likely just temporary allocations; do not conclude a memory leak. |

No single sign is conclusive. Correlate GC logs, JFR, heap histograms/dumps when needed, and application metrics across the same time window.

## 16. Workflow for investigating promotion pressure

When Old generation grows rapidly or mixed/full GCs happen frequently:

1. **Record baseline:** JDK, collector, heap size, flags, request rate, and workload.
2. **Collect GC logs:** use `gc*` and `gc+age` tags if supported by the runtime.
3. **Measure allocation rate:** determine how much new data the application allocates per second.
4. **Measure live set:** compare post-collection heap occupancy, not just pre-GC heap usage.
5. **Inspect age distribution:** how many young collections objects survive and how the threshold changes.
6. **Track promotion:** bytes/regions moving to the Old generation each cycle.
7. **Find retention paths:** caches, static collections, queues, listeners, `ThreadLocal`, sessions, or request backlogs.
8. **Check large objects:** arrays, buffers, and G1 humongous allocations.
9. **Correlate JFR/heap analysis:** identify top allocating classes and largest retained objects.
10. **Change one factor:** bound caches/queues, shorten lifetimes, adjust allocation patterns, or tune GC configuration in a controlled test.
11. **Re-measure:** compare promotion rate, old occupancy, GC pauses, throughput, and p95/p99 latency.

Do not start by enlarging the heap or tweaking tenuring thresholds before understanding object lifetimes. A larger heap may delay symptoms without solving retention.

## 17. Collectors do not move objects the exact same way

The generational hypothesis is a design idea, not a mandatory layout in the JVM specification. Collectors use different algorithms:

- **Serial GC:** uses stop-the-world phases; young collection can use copying and old collection can compact.
- **Parallel GC:** optimizes throughput with multiple workers; classic generational layout with young/old generations.
- **G1:** divides the heap into regions, using young-only and mixed collections; evacuation moves live objects out of collected regions.
- **ZGC/Shenandoah:** use distinct concurrent relocation and barrier techniques; generational modes/capabilities depend on JDK and configuration.

Therefore, Eden/Survivor/Old is a helpful mental model, but you should not impose one collector's specifics onto another. In region-based collectors, "relocating" may mean moving from one region to another without changing generation.

## 18. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Every object starts in Eden. | This is the common path in many generational collectors; large objects and collector-specific paths can differ. |
| Every object surviving one young GC enters Survivor. | The collector can promote early or use a separate path for large objects. |
| An object must pass through exactly N Survivor cycles before promotion. | Thresholds can adapt; survivor capacity and policies can trigger early promotion. |
| The tenuring threshold is always fixed. | Some collectors tune the threshold based on survivor occupancy and workload. |
| Promotion recreates the object. | Promotion moves the live object to another managed area; Java identity is preserved. |
| Objects move only when changing generations. | Compaction/evacuation can move objects within the same generation or across regions. |
| Young GC does not care about the Old generation. | Old-to-young references must be found via remembered sets/card tables or equivalent mechanisms. |
| `-Xmx` specifies total JVM memory. | It bounds the heap; native memory, stacks, direct buffers, and kernel resources sit outside the heap. |
| High allocation rate means a memory leak. | Check post-GC live set and retained growth. |
| All GC logs share the same format. | Unified logging tags, fields, and event details vary by JDK and collector. |
| G1's humongous threshold applies to every collector. | It is a G1-specific policy based on region size. |
| Java object addresses are always stable. | Moving GC can change addresses; the JVM updates references and preserves Java semantics. |

## 19. Checklist for reading logs and evaluating object lifetimes

When evaluating generational behavior, check:

1. What are the collector and JDK version?
2. Does the heap use a classic generational layout or a region-based layout?
3. How do allocation rate and TLAB refills/out-of-TLAB allocations behave?
4. What are young collection frequency and pause durations?
5. Is post-collection Survivor occupancy stable?
6. How do age distribution and tenuring threshold evolve?
7. Are promotion rate and Old occupancy rising continuously?
8. Are there evacuation failures, to-space exhaustion, or humongous allocation pressure?
9. Is the post-GC live set flat or trending upward?
10. Which caches, static fields, queues, listeners, `ThreadLocal`s, or sessions retain objects?
11. Are there long-lived large objects or large arrays?
12. Does JFR/heap evidence support the allocation/retention hypothesis?
13. After changes, do throughput, pauses, promotion, and tail latency improve?

## 20. Self-check

**Scenario 1:** An object is allocated in Eden and has no remaining references when young GC occurs. What does the collector need to do with that object?

**Hint:** No need to copy the object to a target space; the source space can be reused after collection.

**Scenario 2:** An object survives two young collections. Will it definitely be promoted on the third?

**Hint:** No. The decision depends on age, tenuring threshold, survivor capacity, and collector policy.

**Scenario 3:** Survivor occupancy is high and the threshold drops. What might happen?

**Hint:** More objects may be promoted earlier to relieve Survivor space pressure.

**Scenario 4:** An object in the Old generation is evacuated by G1 to another region while remaining long-lived. Is this promotion?

**Hint:** Not necessarily. It may simply be relocation between Old regions; promotion refers to moving from young to old.

**Scenario 5:** An old object holds a reference to a young object. Why does young GC need a remembered set/card table?

**Hint:** Without scanning old-to-young edges, the collector could miss young objects still reachable through the Old generation.

**Scenario 6:** Allocation rate is high, yet post-GC live set does not grow. Can you conclude there is a leak?

**Hint:** No. Many objects may simply be short-lived and efficiently reclaimed.

**Scenario 7:** A large array creates many G1 humongous regions. What should you inspect?

**Hint:** Array size, allocation frequency, lifetime, region size, and potential fragmentation or lack of contiguous regions.

**Scenario 8:** An object changes address after GC. Why does `==` between two references to that object remain true?

**Hint:** The JVM updates references/relocation metadata and preserves object identity per Java semantics; applications do not observe raw addresses.

## Conclusion

The generational hypothesis leverages the tendency for many objects to die young while a smaller subset lives longer. In the classic model, new objects are typically allocated in Eden; objects still reachable after young GC are copied to Survivor, incremented in age, and promoted to the Old generation upon reaching a threshold or when Survivor lacks space. Objects can also be moved between regions within the same generation during evacuation or compaction; large objects may follow special paths such as G1 humongous regions. Moving GC changes physical locations while preserving identity and updating references, using write barriers and remembered sets to detect old-to-young edges. To understand promotion pressure, combine allocation rate, age distribution, survivor occupancy, promotion metrics, post-GC live set, GC logs, and JFR rather than guessing from a single heap usage number.
