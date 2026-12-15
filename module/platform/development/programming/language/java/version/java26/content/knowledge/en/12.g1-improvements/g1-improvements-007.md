# Impact of Workload Type, Write Frequency, and Heap Capacity

G1 improvements in JDK 26 benefit applications most clearly when they frequently write object references into the heap. JEP 522 changes how G1 coordinates between application threads and card-table optimization threads: instead of contending over a single table, G1 uses two card tables to separate the application's write area from the area being processed in the background. Published benchmark results show throughput gains of about 5–15% on heavy reference-update workloads; light reference-update workloads can also gain up to about 5%. In return, G1 uses additional native memory of approximately 0.2% of heap capacity.

The degree of improvement depends on the actual workload type. An application creating many short-lived objects with few reference modifications may not receive major benefits from JEP 522. Applications frequently updating object graphs, caches, indexes, or relationships between entities are more likely to see clear gains. Meanwhile, heap capacity affects the number of cards to manage, the time G1 has to complete marking, collection frequency, and the native memory needed for the JVM.

This lesson helps classify workloads, understand the relationship between reference writes, allocation rate, and heap size, and design measurements to determine whether the change improves throughput and latency in the target environment.

## 1. Which Changes Does G1 Track in the Heap?

G1 divides the Java heap into regions. Each region can belong to the young generation or the old generation. When a collection selects a group of regions to reclaim, G1 must know whether objects outside that group hold references to objects inside. This information is stored via remembered sets.

G1 uses a card table to record heap areas that may contain references needing examination. A card represents a small memory area; the default card size is 512 bytes. When Java code writes a reference to a field or array element, a write barrier inserted by the JVM may mark the corresponding card dirty. G1 refinement threads process dirty cards to update remembered-set information.

Overview flow:

1. An application thread writes a reference into the heap.
2. The write barrier marks the card containing the written location.
3. G1 refinement threads read dirty cards and update remembered-set information.
4. When a collection occurs, G1 uses remembered sets to find references entering the collection set.
5. G1 scans roots, moves live objects, and reclaims regions.

The card table does not store every reference as a complete list. It marks areas likely to contain references needing processing, helping reduce memory and scanning cost.

## 2. What Does JEP 522 Change in JDK 26?

Before the JEP 522 improvement, application threads and background card-table optimization work had to coordinate on the same card table. When workloads update references densely, write and refinement activities can create synchronization contention. This overhead lies on the application threads' execution path, so it can reduce throughput and affect latency.

JDK 26 adds a second card table:

- Application threads always write to the currently active card table, without synchronizing with threads optimizing the other table.
- Refinement threads work on the other card table, initially an empty table.
- When G1 predicts scanning the active table may exceed the pause goal, the JVM swaps the roles of the two tables using an atomic operation.
- The table just used by application threads becomes the table for refinement to process; the other table becomes the new active table.

This model separates mutator write activity from background card-processing work. G1 still maintains remembered sets and collection workflows as before; the change primarily lies in card-table coordination and the write barrier.

JEP 522 is an internal improvement to G1 in JDK 26. There are no new Java APIs and no separate enable flags required. If the JVM is actually running G1 on JDK 26, the improvement applies automatically. If the application uses ZGC, Parallel GC, or Serial GC, JEP 522 does not affect that collector.

### 2.1. Published Improvement Levels

Benchmark results cited in JEP 522 documentation and the JDK 26 performance summary:

| Workload type | Reported result |
|---|---:|
| Heavy reference updates | Throughput increased ~5–15% |
| Light reference updates on x64 | Can increase up to ~5% |
| Write barrier on x64 in measured case | Instruction count reduced from ~50 to ~12 |
| Additional memory cost | ~0.2% of heap, equivalent to ~2 MB native per 1 GB heap |

These are results from specific benchmark workloads and platforms, not guarantees for every application. Improvement rates may be lower or negligible if the bottleneck lies in allocation, I/O, application locks, CPU computation, or memory bandwidth.

## 3. Distinguishing Reference Write Rate from Allocation Rate

These two metrics often rise together in some applications, but describe two different kinds of work.

- **Allocation rate** is the speed of creating new objects, usually measured in bytes/second or objects/second.
- **Reference write rate** is the frequency of writing or replacing references in object fields and arrays.
- **Promotion rate** is the speed at which objects move from the young generation to the old generation.
- **Live set** is the amount of live objects at a point in time or after a collection.

Example:

~~~java
final class Account {
    Object currentSession;
    Object cachedResult;
    long requestCount;
}

Account account = new Account();

// Primitive write: not a reference store.
account.requestCount++;

// Reference write: write barrier may mark a card.
account.currentSession = new Object();
~~~

Incrementing `requestCount` only updates a primitive value. Assigning `currentSession` modifies a reference in the heap and goes through G1's write-barrier mechanism.

One workload may create millions of objects while only writing references at initialization; another workload may create few new objects while continuously replacing references in long-lived objects. These two workloads place different pressures on G1.

| Activity type | Primary pressure | Is JEP 522 directly relevant? |
|---|---|---|
| Creating many short-lived objects | Eden allocation and young GC | Not the primary target |
| Creating many long-lived objects, high promotion | Old generation occupancy and concurrent marking | May benefit if concurrently writing many references |
| Continuously replacing references in object graphs | Write barriers and card refinement | Yes, this is the matching group |
| Writing many primitives into numeric arrays | CPU and memory bandwidth | Less relevant |
| Reading references heavily but rarely writing | Memory access and cache locality | Not the primary target |
| Writing references across many different heap regions | Dirty-card and remembered-set updates | Likely to benefit |

Do not use raw reference assignment counts as the sole predictor. G1 marks cards, not a separate record per assignment. Multiple writes to the same card before it is processed can be coalesced into a single dirty area. Write distribution across the heap, number of dirtied cards, inter-region relationships, and refinement speed all affect actual overhead.

## 4. Which Workload Types Can Benefit More?

### 4.1. Caches and Indexes Frequently Replacing References

A cache may continuously replace values associated with keys:

~~~java
final class CacheSlot {
    Object value;
}

CacheSlot[] slots = new CacheSlot[100_000];

// Inside request-processing threads:
slots[index].value = result;
~~~

If slots are long-lived and updated continuously by multiple threads, reference writes can put pressure on the card table. JEP 522 reduces synchronization between the application's write path and background refinement.

Actual results still depend on slot distribution, object lifetimes, thread count, and the number of dirtied cards. A cache with a global lock or application-layer contention may be bottlenecked by locks before card-table overhead becomes the bottleneck.

### 4.2. Object Graphs and Entity Relationships Changing Frequently

Applications managing object graphs, sessions, entity relationships, or tree structures may frequently update references:

~~~java
node.left = replacementLeft;
node.right = replacementRight;
parent.child = newChild;
entity.owner = newOwner;
~~~

If parent objects are long-lived and continuously point to new objects or objects in other regions, write barriers and remembered-set refinement can become a substantial fraction of CPU time. This is the type of workload worth including in benchmarks when upgrading to JDK 26.

Not all graph modifications create equal cost. If objects are created and linked entirely inside the young generation and die early, pressure can differ from writing references from long-lived objects in the old generation to objects in other regions.

### 4.3. Allocation-Heavy Workloads with Little Mutation

A parser or data transformation pipeline may create many temporary objects, yet modify few references after creation. The main bottleneck may be allocation speed, young collection count, and object survival volume after each collection.

JEP 522 does not reduce the bytes an application asks to allocate and does not make objects die sooner. For this workload type, measure allocation rate, object survival, promotion, and young collection pauses before expecting large improvements from JEP 522.

### 4.4. Arithmetic Workloads on Primitive Arrays

A computation on `int[]`, `long[]`, `float[]`, or `double[]` mainly reads and writes primitive values. G1 does not need to track primitive values as heap references. Therefore, card-table write-barrier improvements are not the primary reason to expect arithmetic loop throughput to increase.

If this workload is slow, check JIT compilation, vectorization, memory bandwidth, cache locality, and potential use of the Vector API; do not attribute every JDK 26 performance change to JEP 522.

## 5. How Important Are Write Frequency and Write Distribution?

Two applications with the same number of reference writes per second can still generate different card-refinement costs.

| Write pattern | Characteristics | What to observe |
|---|---|---|
| Many repeated writes to a few objects/cards | Multiple writes may coalesce at card level | Pending cards and refinement time |
| Writes scattered across many cards | Many heap areas need processing | Scan Heap Roots and remembered-set cost |
| Multiple threads writing concurrently | May increase write-barrier path and cache-coherence contention | Application CPU, throughput, and latency |
| Writing references from long-lived objects to new objects | May create cross-generation/cross-region links | Promotion, dirty cards, and refinement backlog |
| Writing references inside short-lived objects that die early | Impact may be lower if objects do not survive collection | Young GC and object survival |
| Heavy reads, rare writes | Few new dirty cards created | Cache misses and memory bandwidth |

Do not assume every reference assignment triggers an immediate refinement pass. The write barrier marks a card; refinement usually runs asynchronously. If the application writes faster than background processing can keep up, pending cards can grow and G1 may have to handle extra work during pauses.

JEP 522 reduces synchronization on the write path, but does not eliminate the work needed to maintain remembered sets. If the heap has many cross-region references, G1 still needs to scan and merge that information during collections.

## 6. How Does Heap Capacity Affect Performance?

Heap capacity affects both memory available to the application and G1's management structures.

### 6.1. Card Table Cost Scales with Heap

JEP 522 adds a card table, with a reported cost of approximately 0.2% of heap capacity in native memory.

| Heap capacity | Estimated additional native memory |
|---:|---:|
| 1 GB | 2 MB |
| 4 GB | 8 MB |
| 8 GB | 16 MB |
| 16 GB | 32 MB |
| 32 GB | 64 MB |
| 64 GB | 128 MB |

These are estimates based on the published ratio, not exact measurements for every JVM. This memory resides outside the Java heap. When deploying in containers, it must be budgeted alongside metaspace, code cache, thread stacks, direct buffers, and other native areas within the process memory limit.

Do not treat `-Xmx` as the total RAM required for a container. If a container only has RAM equal to `-Xmx`, native memory can push the process over the limit.

### 6.2. Too-Small Heap Creates Collection Pressure

When the heap is small relative to live set and allocation rate:

- Eden fills quickly and young collections occur frequently.
- The old generation can grow rapidly due to promoted objects.
- Concurrent marking has less time to finish before the old generation runs out of free space.
- Evacuation failures or Full GCs can occur if G1 lacks sufficient target regions.

Increasing the heap can provide more headroom and time for concurrent marking. However, increasing the heap does not fix applications creating too many long-lived objects, retaining unnecessary references, or continuously allocating humongous objects.

### 6.3. A Larger Heap Is Not Automatically Faster

A larger heap can reduce collection frequency, but also increases footprint and may retain more live data. G1 must manage regions, remembered sets, and long-lived objects. If the object graph has many cross-region references, remembered-set scanning cost can still be substantial.

G1 automatically sizes the heap within min/max limits based on application behavior and GC goals. Therefore, start with ergonomic defaults and only set `-Xmx` or `-Xms` when specific memory requirements or measurements dictate.

### 6.4. Region Size and Large Objects

G1 divides the heap into regions whose size is automatically chosen based on maximum heap; the default target is typically around 2,048 regions. The region size chosen by the JVM may vary with `-Xmx`.

Objects sized at half a region or larger are considered humongous objects. They are allocated in the old generation across a contiguous sequence of regions; remainder space in the last region may go unused until the object is reclaimed.

If logs show many humongous regions or fragmentation, consider reducing object sizes, changing how buffers are stored, or testing `-XX:G1HeapRegionSize`. Larger regions can reduce the number of objects classified as humongous and reduce cross-region references, but can also cause each region to hold more live objects and increase evacuation time. Change only after obtaining evidence from logs.

## 7. Reading Logs to Distinguish Reference Writes, Allocation, and Heap Issues

Start with Unified GC Logging:

~~~sh
java \
  -Xlog:gc*=debug:file=gc.log:time,uptime,level,tags \
  -Xms4g -Xmx4g \
  -jar application.jar
~~~

This example fixes the heap at 4 GB for a controlled comparison. It is not always necessary to set `-Xms` equal to `-Xmx` for every production workload; a fixed configuration reduces variance from heap resizing but increases committed heap.

Some useful logs:

~~~sh
-Xlog:gc+heap=info
-Xlog:gc+phases=debug
-Xlog:gc+cpu=info
-Xlog:gc+ergo+cset=debug
~~~

| Log | Question to answer |
|---|---|
| `gc+heap=info` | How many regions are the heap and generations using? How many humongous regions exist? |
| `gc+phases=debug` | Which phase consumes time during pauses? Are Scan Heap Roots, Merge Heap Roots, or Object Copy prominent? |
| `gc+cpu=info` | Is pause time spent in VM CPU, system CPU, or wall-clock time due to OS scheduling? |
| `gc+ergo+cset=debug` | How does G1 predict the collection set and evacuation time? |
| `gc*=debug` | What happens before, during, and between collections? |

Under `Scan Heap Roots`, pay attention to `Pending Cards` versus `Scanned Cards`. High `Pending Cards` can indicate significant remaining refinement work needing to be handled during pauses. Combine this metric with concurrent refinement time, application throughput, and CPU utilization to determine whether remembered-set pressure exists.

No single log line directly measures the total number of reference writes in an application. GC logs help identify the work G1 must process; to attribute causes to write frequency, controlled workload benchmarks or a CPU profiler are needed.

## 8. Designing Measurements by Workload Type

To evaluate JEP 522, do not merely compare a single startup before and after upgrading. Keep other factors stable and vary one workload axis at a time.

### 8.1. Create Contrast Workload Groups

| Test group | Behavior | Purpose |
|---|---|---|
| A — Allocation-heavy | Creates many temporary objects, few reference updates to long-lived objects | Measure impact primarily from allocation and young GC |
| B — Reference-write-heavy | Continuously updates reference fields/arrays of long-lived objects | Test the workload group targeted by JEP 522 |
| C — Primitive-write-heavy | Writes many integers or floating-point numbers into arrays | Serve as a control group with little connection to card-table reference writes |
| D — Mixed | Both allocates objects and frequently replaces references | Observe benefits when multiple pressure sources coexist |
| E — Large live set | Retains many long-lived objects and cross-region relationships | Observe remembered sets, marking, and heap headroom |

When building workload B, keep objects holding references alive long enough to be promoted; if objects are merely created and immediately discarded, the benchmark may primarily reflect allocation. When building workload C, use primitive arrays to separate data-write cost from reference write barriers.

### 8.2. Comparing JDKs Under Identical Conditions

1. Run the same application and the same input on the previous JDK and JDK 26.
2. Keep the same CPU, allocated cores, container limits, OS, and application version.
3. Keep the same `-Xms`, `-Xmx`, collector, and other GC options.
4. Warm up until JIT and workload stabilize.
5. Run long enough to observe multiple young, mixed, and concurrent marking cycles.
6. Repeat multiple times and compare median and p95/p99 instead of picking only the fastest run.
7. Record throughput, request latency, GC CPU, pause distribution, allocation rate, promotion rate, heap occupancy, and native memory.
8. Only change heap size after obtaining a baseline with identical heap capacity.

JEP 522 is expected mainly to improve throughput on reference-write workloads. Pauses may decrease slightly, but do not use p99 pause alone to draw conclusions. If throughput increases while pauses remain largely unchanged, that result still aligns with the improvement's goal.

### 8.3. Using Profilers and Real Application Load

JMH is suited for measuring an isolated code snippet such as a reference-update loop, but microbenchmarks do not replace load tests of real services. For applications with multiple threads, caches, ORMs, or graph mutations, run integration/load tests to preserve object lifetime distributions and region relationships.

Combine:
- JMH for kernels or small isolatable operations.
- Unified GC logs for collection activity and remembered sets.
- JFR or a CPU profiler to see time spent in write barriers/refinement and other code paths.
- Load tests to check throughput and latency at production-like concurrency.

Do not use a benchmark that continuously allocates new objects and conclude whether JEP 522 benefits a reference-heavy application. The workload must accurately reproduce where and how references are updated.

## 9. Tuning Once a Bottleneck Is Identified

G1 is designed to work well with defaults. Only change parameters after logs point to a specific problem.

### 9.1. When Throughput Is the Primary Goal

`-XX:MaxGCPauseMillis` is a soft goal. Relaxing the pause target can allow G1 to enlarge the young generation and reduce collection frequency, thereby improving throughput. In return, pauses may be longer.

Do not fix the young generation with `-Xmn` or `-XX:NewRatio` if you still want G1 to auto-adjust toward the pause target. Oracle recommends avoiding these settings in typical G1 configurations.

### 9.2. When Concurrent Refinement Consumes Significant CPU

`-XX:G1RSetUpdatingPauseTimePercent` controls the amount of remembered-set refinement processed during pauses versus concurrently. Raising the value can reduce refinement running concurrently with application threads, at the cost of shifting more work into pauses. Lowering the value can increase concurrent refinement.

Only test changes when `gc+phases=debug` logs show substantial pending cards and `Scan Heap Roots`, while a profiler shows refinement competing for CPU with the application. Re-measure both throughput and pauses after every change.

Do not disable concurrent refinement just to increase throughput if the application has low-latency requirements; shifting all work into pauses can lengthen pauses considerably.

### 9.3. When Full GC Occurs Due to Insufficient Headroom

Check:
- Old generation occupancy and promotion rate.
- Concurrent marking duration relative to allocation rate.
- Evacuation failures with reason `Allocation`.
- Humongous regions and fragmentation.
- `-Xmx` compared to the actual RAM limit of the container/host.

You can increase the heap if the system has sufficient RAM, give marking more time, or reduce allocation of long-lived objects. If the workload changes rapidly, adaptive IHOP may need time to re-learn; only tune IHOP after understanding logs and application behavior.

### 9.4. When Remembered-Set Scanning Takes Significant Time

If `Merge Heap Roots` or `Scan Heap Roots` accounts for a large share of pauses, examine cross-region references and pending card counts. Larger regions can reduce cross-region references, but can also increase live objects needing evacuation per region. This is a trade-off to benchmark, not a rule to always increase region size.

## 10. Scenario-Based Result Interpretation Examples

| Observation | Interpretation | Next step |
|---|---|---|
| Throughput increases on workload B, nearly unchanged on A and C | Matches the benefit of lower reference-write-barrier overhead | Keep configuration and verify with a production-like load test |
| High allocation rate, frequent young GCs, B shows no clear gain | Bottleneck may be allocation/young collection rather than card-table synchronization | Reduce temporary objects, check survival/promotion and heap |
| High Pending Cards, rising Scan Heap Roots | Refinement is falling behind or remembered-set work is heavy | Check reference-write patterns, cross-region reference count, and concurrency |
| High heap occupancy, concurrent marking finishes late | Insufficient headroom relative to live set and allocation during marking | Check promotion, humongous objects, heap max, and IHOP timing |
| Many humongous regions | Large objects may cause fragmentation or occupy many regions | Reduce large objects, use suitable buffers/chunks; only test region size with data |
| CPU increases while pauses drop slightly | Concurrent GC/refinement may be competing for resources | Compare application and GC CPU, not pause time alone |
| Native memory rises roughly proportionally to heap | May include JEP 522's second card table | Compare native memory at the same heap and check other native sources |

## 11. Misconceptions to Avoid

- JEP 522 does not make every write faster; it targets G1 card-table synchronization when updating references.
- Allocation rate and reference-write rate are two distinct metrics.
- Primitive writes to `int[]` or `float[]` do not trigger the same kind of reference barrier as object reference assignments.
- Number of reference assignments does not equal number of cards needing refinement; multiple writes can fall within the same card.
- JEP 522 does not eliminate remembered sets, write barriers, or card scanning work.
- A larger heap does not automatically make an application faster; live set, allocation rate, native memory, and container limits must be accounted for.
- G1 is not a real-time collector; `MaxGCPauseMillis` is a soft goal, not a guarantee for individual pauses.
- JEP 522 requires no separate enable flag and has no effect if the application does not run G1.
- Increasing `G1RSetUpdatingPauseTimePercent` can reduce concurrent work but increase work inside pauses; measure both sides.
- Do not change multiple GC flags at once, as you will not know which factor produced the result.

## 12. Workload and Heap Evaluation Checklist

- [ ] Confirm the JVM actually uses G1 on JDK 26.
- [ ] Classify the workload: allocation-heavy, reference-write-heavy, primitive-write-heavy, mixed, or large live set.
- [ ] Measure allocation rate, promotion rate, and live set separately.
- [ ] Identify which long-lived objects frequently modify references.
- [ ] Check whether reference writes concentrate on few cards or scatter across many heap areas.
- [ ] Calculate the native-memory budget, including the additional card table cost of approximately 0.2% of heap.
- [ ] Collect `-Xlog:gc*=debug` and phase logs when needed.
- [ ] Check Pending Cards, Scan Heap Roots, Merge Heap Roots, and humongous regions.
- [ ] Compare the older JDK and JDK 26 with identical hardware, heap, collector, input, and concurrency.
- [ ] Measure throughput, p50/p95/p99 latency, GC CPU, pauses, and native memory.
- [ ] Tune region size, pause goal, or refinement only after obtaining evidence.
- [ ] Re-verify with a production-like load test before applying new settings.

## References

- [JEP 522 — G1 GC Improves Throughput by Reducing Synchronization](https://openjdk.org/jeps/522): two-card-table design and goal of reducing synchronization between mutators and refinement.
- [Performance Improvements in JDK 26 — Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/): throughput benchmark results, write-barrier instruction counts, and native memory cost.
- [Java SE 26 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): regions, cards, remembered sets, heap sizing, and ergonomic defaults.
- [Java SE 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): diagnosing Full GC, humongous objects, throughput, pauses, and remembered-set refinement.
- [Java SE 26 — Ergonomics](https://docs.oracle.com/en/java/javase/26/gctuning/ergonomics.html): how the JVM selects the collector, heap, and adjusts to application behavior.
