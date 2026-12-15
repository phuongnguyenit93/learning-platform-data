# Write Barriers and Reference Update Overhead

*Status verified as of 27/11/2026.*

JDK 26 introduces **JEP 522 – G1 GC: Improve Throughput by Reducing Synchronization**. This change improves G1 throughput by reducing synchronization between application threads and background threads that optimize the card table. G1 adds a second card table: application threads write to the currently active table without synchronizing with optimization threads processing the other table. When needed, the JVM atomically swaps the two tables.

The key point to understand is the cost of updating **object references**. Whenever an application writes a reference to a field or array element, the JVM may have to execute a write barrier so G1 can track heap areas holding references to other regions. This tracking allows G1 to collect a subset of regions without scanning the entire heap. JEP 522 reduces synchronization overhead in that recording mechanism; it does not eliminate write barriers, does not change Java semantics, and does not require application code changes.

## 1. Why Does G1 Need to Track Reference Updates?

G1 divides the heap into multiple regions. When collecting a subset of regions, G1 needs to find references from outside the collected subset pointing to objects inside that subset. These references must be updated if objects are moved during evacuation.

If every GC scanned the entire heap to find all such references, the cost could be huge. G1 uses a **remembered set** to store approximate information about locations containing cross-region references. This information is organized around **cards** and the **card table**:

- The heap is divided into small areas called cards. The default card size in G1 is 512 bytes.
- The card table records cards that may contain references needing examination.
- The remembered set aggregates card information related to regions, helping G1 locate heap roots of the collection set.
- When an object reference is written to a field or array slot, a write barrier inserted by the JVM/JIT may mark the corresponding card.

For example, two objects may reside in two different regions:

```java
final class Node {
    Node next;
    Object payload;
}

Node source = ...;
Node target = ...;

// If source and target are in different regions,
// G1 needs to track the location containing this reference.
source.next = target;
```

G1 cannot determine merely by looking at Java code which region an object resides in at runtime. The write barrier performs the necessary recording work when a reference store occurs. As a result, when a region is selected for collection, G1 can rely on the remembered set instead of scanning all objects in all remaining regions.

**The card table is not a list of live objects.** It is a structure recording memory areas that may contain references needing scanning. Inside one card there may be multiple fields or array slots; when a card is marked, G1 scans the corresponding area to find actual references.

## 2. Where Does Write-Barrier Overhead Arise?

A write barrier is code inserted by the JVM/JIT around reference update operations. The application does not call a separate Java API to trigger it. Typical operations involved include:

```java
node.next = anotherNode;       // Writing reference to instance field
objects[index] = value;        // Writing reference to array slot
cache.put(key, newValue);      // May update references in internal structure
parent.child = child;          // Modifying object graph
```

Several important distinctions:

- Writing an object reference may require a write barrier.
- Writing primitives such as `int`, `long`, or `double` does not generate a card mark for object references merely because a primitive value changes.
- Object allocation does not mean every primitive field needs a card mark. Reference initializations may have JVM-specific optimization paths.
- Replacing an old reference with a new reference is still a reference update operation; during concurrent marking, G1 also has barrier requirements related to SATB.
- Not every reference store results in the same amount of work. The JIT, GC state, object location, and whether the card is already marked all affect the execution path.

In applications with heavy object-graph updates, such as mutable caches, linked structures, queues, lookup tables, ORMs, or systems processing many entities, the write barrier can sit on the hot path. The small cost of one write is multiplied by millions or billions of updates.

## 3. Before JEP 522: A Shared Card Table Required Synchronization

G1 optimizes the card table in the background to reduce the amount of work required during GC pauses. When the application writes references, the write barrier updates the card table; concurrently, G1 optimization threads may be scanning, clearing, or reorganizing information in the table.

If both application threads and optimization threads operate on a shared data structure, they must coordinate to avoid losing updates or observing inconsistent state. This synchronization mechanism makes the write barrier more complex and forces the application to pay coordination overhead right on the reference write path.

When the card table has many entries to process, background optimization becomes even more important to avoid scanning too many cards during pauses. However, if background optimization must frequently synchronize with mutator threads, it competes for CPU and can increase overhead on the application's execution path.

This is what JEP 522 targets: reducing synchronous interaction between mutator threads and card-table optimizer threads while preserving how G1 tracks remembered sets and collects regions.

## 4. JEP 522: Using Two Card Tables

JDK 26 adds a second card table. The two tables allow separating the application's write path from background optimization work:

1. **Active table:** application threads record reference updates in this table. The write barrier does not have to synchronize with threads optimizing the other table.
2. **Inactive table:** initially emptied and reserved for background optimization threads processing card information from the previous phase.
3. **Swap:** when G1 predicts scanning the active table may exceed the pause-time target, the JVM atomically swaps the two tables.
4. **Continued parallel processing:** after the swap, the application writes to the new active table; background threads can optimize the other table without contending over the same table with the application.

Overview diagram:

```mermaid
flowchart TD
    A["Application threads"] --> B["Write barrier"]
    B --> C["Active card table"]
    D["G1 background optimizer"] --> E["Inactive card table"]
    F{"Predicted scan cost exceeds pause target?"}
    C --> F
    F -- "Yes" --> G["Atomic table swap"]
    G --> H["New active table receives application writes"]
    G --> I["Previous active table becomes optimizer input"]
    H --> C
    I --> E
    E --> D
    F -- "No" --> C
```

Swapping does not alter program semantics. G1 still records cards that need to be examined to build remembered sets; the difference lies in data organization and synchronization between internal threads.

The two-table mechanism simplifies the write barrier on the application path. According to figures published for JEP 522, on x64 the relevant write barrier drops from about 50 instructions to about 12 instructions. This number describes the x64 implementation, not a fixed instruction count across every CPU architecture.

## 5. Which Workloads Benefit Most?

JEP 522 focuses on workloads that frequently modify reference fields. Examples:

| Workload type | Relevance to write barrier | Likelihood of benefit |
|---|---|---|
| Continuous updates to object graphs or linked structures | Many reference stores | Potentially noticeable |
| Mutable caches, maps, or queues with heavy object replacement | Many reference updates inside structures | Potentially noticeable |
| Systems processing many entities/objects and changing links between them | High reference update frequency | Potentially noticeable |
| Arithmetic computation mainly on primitive arrays | Few reference stores in hot loops | Usually less |
| Work mostly waiting on I/O | Low CPU spent on reference updates | Possibly negligible |
| Allocation-heavy workloads with few changes to existing references | Barrier updates may not be the main bottleneck | Needs real measurement |

This does not mean every application using many objects automatically speeds up. Distinguish **creating new objects** from **updating references to existing objects**. Workloads allocating many objects but rarely modifying reference fields may not receive the same improvement as workloads continuously changing links in an object graph.

An application may have many reference stores yet still be limited by application locks, I/O, memory bandwidth, or algorithms. JEP 522 only reduces one source of G1 overhead; it does not eliminate other bottlenecks.

## 6. Performance Results and Memory Cost

Published results for JEP 522 show:

- Workloads with heavy reference updates can increase throughput by about **5–15%** in reported tests.
- Even workloads with light reference updates saw cases improving up to about **5%**.
- Pause times tend to decrease slightly.
- The additional card table consumes about **2 MB of native memory per 1 GB of heap**, equivalent to about 0.2% of heap capacity.

These numbers are measurement results on specific workloads and test environments, not performance guarantees for every application. You cannot assume your application will definitely gain 15% just because it uses G1.

The additional card table cost is JVM native memory, not Java heap for objects. When sizing containers, you still must account for native memory outside `-Xmx`: metaspace, code cache, thread stacks, direct buffers, GC structures, and other native components.

## 7. Does JEP 522 Change GC Behavior or Java APIs?

JEP 522 is an implementation change to G1 in JDK 26:

- Adds no Java APIs for applications.
- Requires no source code changes.
- Not a preview feature.
- Not an incubator module.
- Does not require `--enable-preview` or `--add-modules`.
- Does not change G1's overall algorithm or the application programming model.
- Does not turn G1 into a pauseless collector; G1 still has stop-the-world pauses.
- Does not remove all write barriers or all synchronization inside the JVM.

JEP 522 applies only when the JVM actually uses G1. If an application uses Parallel GC, ZGC, or Shenandoah, this G1-specific change is not the reason for performance improvements. Do not conflate JEP 522 with other JDK 26 GC improvements such as JEP 516 (AOT Object Caching with Any GC); they solve different problems.

## 8. Checking the Collector and Runtime Configuration

You can explicitly select G1 when you want to measure or compare:

```bash
java -XX:+UseG1GC -Xms4g -Xmx4g -jar application.jar
```

If you only want to check which collector the JVM selects, enable GC initialization logging:

```bash
java -Xlog:gc -version
```

To observe G1 pauses and phases in an application:

```bash
java -XX:+UseG1GC \
     -Xlog:gc*,gc+phases=debug:file=gc.log:time,uptime,level,tags \
     -jar application.jar
```

GC logs help view pause frequency, duration of each phase, heap before/after collection, and signs of GC pressure. However, GC logs do not directly show how many times the write barrier ran or total instructions consumed by write barriers. To determine whether write-barrier overhead is a bottleneck, combine CPU profiling, workload benchmarking, and JDK comparisons.

Do not conclude G1 is slow merely because you see many GC pauses. Distinguish pause time, concurrent GC time, application thread CPU, and the amount of work the application completes in the same period.

## 9. Benchmarking Process Before and After JDK 26

To verify JEP 522's benefit in a real system, keep workload and environment consistent:

1. **Choose a representative workload:** prioritize execution paths with heavy reference field modifications or collection/object-graph updates.
2. **Keep heap configuration:** use identical `-Xms`, `-Xmx`, container CPU/memory limits, and G1 settings.
3. **Compare JDKs:** run the same binary or application version on the previous JDK and JDK 26.
4. **Warm up:** eliminate differences from JIT compilation, cold caches, and startup.
5. **Measure throughput:** requests, transactions, or batch items completed per unit time.
6. **Measure latency:** track p50, p95, p99, and GC pause times; higher throughput does not guarantee every latency percentile improves.
7. **Monitor CPU:** measure CPU of application threads and GC threads; check whether another bottleneck masks the benefit.
8. **Check memory:** track heap and native memory, especially when running memory-constrained containers.
9. **Repeat:** run multiple iterations using stable data and load, and report variance as well.
10. **Decide:** only change production configuration when benchmarks on a production-like environment confirm benefits.

Minimal benchmark cycle example:

```text
JDK 25 + G1
  Warmup -> Run workload -> Capture throughput/latency/GC/CPU

JDK 26 + G1
  Warmup -> Run same workload -> Capture same metrics

Compare
  Throughput
  p50 / p95 / p99 latency
  GC pause duration and frequency
  Application CPU vs GC CPU
  Heap and native memory
```

If the workload does not modify many reference fields, results may show almost no difference. That is not proof that JEP 522 is not working; the workload may not be limited by the cost that this JEP optimizes.

## 10. Do G1 Flags Need Adjustment After Upgrading?

Normally, no separate flag needs to be added to enable JEP 522. The change is built into JDK 26's G1 implementation. Before changing existing G1 parameters, re-measure with the same configuration to isolate the effect of the JDK version from the effect of tuning.

Several guidelines:

- Do not manually set internal or experimental flags to try to control the two card tables; JEP 522 does not require applications to manage them.
- Do not increase heap size merely because write barriers became cheaper; heap sizing should still be based on allocation rate, live set, pause targets, and container limits.
- Do not lower the pause target expecting throughput to automatically rise; G1 must balance pause duration with GC work and application work.
- Do not switch collectors solely based on a generic benchmark. G1, Parallel GC, and ZGC have different goals and trade-offs.
- If old G1 flags were already used, re-check them against JDK 26 tuning documentation; do not carry internal/diagnostic flags from prior JDKs into production without verification.

## 11. Key Takeaways

- G1 uses remembered sets and a card table to find references from outside the collection set into regions being collected.
- Write barriers are code inserted by the JVM/JIT when the application updates references; they are not APIs called directly by developers.
- Barrier overhead can be significant in workloads that frequently update reference fields.
- JEP 522 adds a second card table to reduce synchronization between application threads and background card-table optimizer threads.
- G1 can atomically swap the two tables when it predicts scanning the active table may exceed the pause target.
- Write barriers are simplified; JEP 522 does not remove all barriers or all pauses.
- The 5–15% throughput increase is an experimental result on reference-heavy workloads, not a guarantee for every application.
- JEP 522 is a stable runtime feature in JDK 26, requiring no preview flags or incubator modules.
- Measure throughput, latency, GC, CPU, and native memory on real workloads before making production changes.

## References

1. [JEP 522 – G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
2. [Oracle – Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
3. [Oracle – G1 Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html)
4. [Oracle – G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
5. [Inside.java – Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
6. [Oracle – JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
