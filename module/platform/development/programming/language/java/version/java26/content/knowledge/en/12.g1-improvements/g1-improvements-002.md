# Regions, Cross-Region References, and the Role of the Card Table

G1 divides the Java heap into equal-sized memory areas called **regions**. During garbage collection, G1 can select a subset of regions to reclaim rather than processing the entire heap. However, objects in one region can still hold references to objects in another region. If G1 moves a live object in a region being collected, it must find and update every external reference pointing to that object.

To avoid scanning the entire heap every time a group of regions is collected, G1 tracks **cross-region references** using write barriers, a card table, and remembered sets. JDK 26 adds JEP 522: G1 uses two card tables to reduce synchronization between application threads and refinement threads. This change makes the reference write path lighter while keeping the region model and how applications use G1 unchanged.

## 1. Regions Are G1's Unit of Heap Organization

Unlike dividing the heap into contiguous Eden, Survivor, and Old areas as in some other collectors, G1 divides the heap into many equal-sized regions. Each region at any given time is assigned a role such as Eden, Survivor, Old, or Humongous. A region is G1's unit of memory allocation and reclamation.

```mermaid
flowchart TB
    H[G1 Java Heap] --> R1[Region 1: Eden]
    H --> R2[Region 2: Survivor]
    H --> R3[Region 3: Old]
    H --> R4[Region 4: Old]
    H --> R5[Region 5: Humongous]
```

Regions do not need to be contiguous in memory addresses. The young generation is formed from a set of Eden and Survivor regions; the old generation consists of Old regions. Very large objects, sized at half a region or larger, are treated as humongous and allocated across a contiguous sequence of regions in the old generation.

The default region size is chosen automatically by the JVM based on the maximum heap size, aiming for around 2,048 regions; the maximum automatically chosen size is 32 MB. It can be set using `-XX:G1HeapRegionSize`, but should not be changed merely to reduce the number of regions. Larger regions can reduce the number of references crossing region boundaries and reduce remembered-set work, but can also increase the number of live objects that must be moved during a single collection and lengthen pauses. Region size also determines the humongous object threshold.

## 2. What Is a Cross-Region Reference?

A *cross-region reference* occurs when an object in a source region holds a reference to an object in a different target region. Example:

```java
final class Order {
    Customer customer;
}

final class Customer {
    String name;
}

Order order = new Order();
Customer customer = new Customer();
order.customer = customer;
```

Suppose `Order` resides in Region A while `Customer` resides in Region B. The assignment `order.customer = customer` creates a reference from A to B. If G1 only collects Region B, the `Order` object in A may still be alive and keep `Customer` alive. G1 must know the location of that reference to update it if `Customer` is moved to a new address.

```mermaid
flowchart LR
    subgraph A[Region A]
      O[Order]
    end
    subgraph B[Region B - may be collected]
      C[Customer]
    end
    O -->|customer reference| C
    A -.->|source card recorded| RS[Remembered Set of B]
```

References within the same region do not need to be recorded as cross-region references. What G1 needs to track are locations outside the region or group of regions under consideration that point inside that area.

## 3. Remembered Sets Record Locations of Incoming References

The **Remembered Set (RSet)** helps G1 find locations outside the collection set that contain references entering the collection set. Thanks to this, when G1 selects a region for evacuation, it does not have to scan every object in the entire heap to find references pointing into that region.

Put simply, the RSet answers the question: "Outside the area about to be collected, which memory areas might contain references pointing into this area?" The RSet stores source location information in an approximate form to save memory. When GC scans a recorded location, it still has to inspect the actual references in the card; a card may be recorded even if not every reference inside it points to the target region.

Conceptually, you can picture it as:

- The target region to be collected has a set of information about external source locations pointing into it.
- Source locations are represented by cards instead of storing each reference individually.
- During GC, G1 merges the remembered sets of regions in the collection set, deduplicates them, and then scans the necessary locations.

In current implementations, G1 manages remembered sets by groups of regions when beneficial for concurrent collection and reducing memory overhead. Therefore, the "every region always has an independent RSet" model is only a simplified explanation and does not fully describe the current management structure. G1 also maintains necessary remembered-set information for regions belonging to the young generation.

## 4. The Card Table Divides the Heap into Small Cards

A **card** is a small address segment of the heap. In G1, the default card size is 512 bytes. The card table is a structure that marks cards that may contain references needing processing. It helps G1 record memory areas that changed without recording each reference individually into a large structure.

When a program writes a reference to an object field, the JVM executes an auxiliary piece of code called a **write barrier**. With G1's post-write barrier, if the write may create a cross-region reference, the card containing the field location is marked dirty. G1's refinement threads process dirty cards, locate actual references, and update the corresponding remembered sets.

For example, when running:

```java
order.customer = customer;
```

The JVM does not require developers to call a GC API. The JIT/runtime automatically inserts the appropriate write barrier. If the `customer` field resides in a card that might contain a reference going to another region, that card is marked for G1 to process later.

### The Card Table and Remembered Set Are Not the Same Thing

| Component | Role | Data represented |
|---|---|---|
| Card table | Records which cards have been written and need refinement | Dirty/clean state of cards across the heap |
| Remembered set | Helps find external source locations pointing into a target region/region group | Source cards that may contain references entering the target area |
| Write barrier | Records reference changes while the application runs | Auxiliary code executed by the JVM around reference writes |
| Refinement thread | Processes dirty cards outside main pause phases | Scans cards, finds references, and updates remembered sets |

The card table is the change-tracking entry point; the remembered set is information built from those changes to serve collection. You should not call the card table a "table containing all cross-region references": it only marks cards that may need inspection.

## 5. Why Does G1 Need Write Barriers and Refinement?

G1 wants to collect a group of regions while objects in other regions remain alive. Without tracking reference changes, a new assignment could create a path to an object in a region about to be collected without GC knowing about it. Recording must be fast enough not to slow down every field write in the application.

Overview of the processing flow:

1. An application thread writes a reference to an object field.
2. The write barrier marks the corresponding card if the write needs to be tracked.
3. Dirty cards are processed by refinement threads concurrently with the application.
4. Refinement reads the actual references in the card and updates the remembered set of the appropriate target area.
5. When GC selects the collection set, G1 creates a unified set of heap roots from the remembered sets to find references entering the collection set.
6. During the evacuation phase, G1 updates source references so they point to the new locations of moved objects.

In GC phases, related work can be observed via the `Merge Heap Roots` and `Scan Heap Roots` phases. `Merge Heap Roots` builds the unified remembered set for the collection set; `Scan Heap Roots` scans source locations to find objects that need to be moved. If these two phases take significant time, the number of cards or cross-region relationships may be part of the cause.

## 6. JDK 26 and JEP 522: Two Card Tables Reduce Synchronization

Before JEP 522's change, application threads and refinement threads interacted with the card table in a way that required synchronous coordination. When an application writes many references, write barriers and card-table optimization work can contend. This cost is especially noticeable in workloads that continuously update object structures such as in-memory caches, message queues, graphs, or request-processing systems with many linked objects.

JDK 26 adds a second card table to separate application work from refinement work:

- **Active card table:** application threads mark cards dirty in the active table.
- **Refinement table:** refinement threads process dirty cards in the other table, update remembered sets, and then clear processed cards.
- **Atomic swap:** when the number of dirty cards in the active table reaches a threshold or G1 predicts scanning that table may exceed the pause target, G1 swaps the roles of the two tables. The application continues writing to the new empty table; refinement processes the table just handed over.

```mermaid
flowchart TB
    subgraph Before[During a phase]
      A[Application threads] -->|mark dirty| T1[Active card table]
      T2[Refinement threads] -->|scan and clear| T3[Refinement table]
    end
    T1 --> S{Dirty card threshold / pause prediction}
    S -->|atomic swap| N[Swap roles of the two tables]
    N --> T3
    N --> T1
```

After the swap, refinement threads process the old table while application threads continue marking in the new table. The two thread groups work on different tables, so they do not need fine-grained synchronization for each card write as before. When a GC pause needs to scan cards, G1 merges any pending cards into the set of cards to be scanned so no references are missed.

An important point to understand accurately: JEP 522 **does not eliminate remembered sets, write barriers, or card scanning**. It changes how mutators and refinement coordinate using two card tables to simplify the reference write path. G1 must still ensure all necessary cross-region references are found before moving objects.

## 7. Performance Impact of JEP 522

JEP 522 is an internal improvement to G1 in JDK 26. It does not add Java APIs, does not require `--enable-preview`, is not an incubator, and does not need to be enabled by a separate JVM flag. When an application runs G1 on JDK 26, the change is already applied.

Published benchmark results show that workloads with heavy reference updates can increase throughput by about 5–15%; workloads with fewer reference updates can still achieve smaller gains, up to about 5% in the cited measurements. The write barrier on x64 is also significantly simplified in some cases. These are results from specific benchmark workloads and environments, not a guarantee that every application will improve by that exact percentage.

The trade-off is an additional card table in native memory. JDK 26 introductory documentation cites an overhead of approximately 0.2% of the heap, around 2 MB of native memory per 1 GB of heap. Remember to include native memory when evaluating container footprint, rather than looking only at `-Xmx`.

Applications generally see clearer benefits if:

- Multiple threads concurrently write or replace object references.
- They use heavily linked data structures such as caches, object graphs, queues, or in-memory lookup tables.
- G1 previously spent significant CPU on write barriers/refinement.

Workloads that mainly perform primitive arithmetic, read data, or rarely modify references may not see major differences. JEP 522 also does not guarantee shorter GC pauses across the board; its primary goal is reducing synchronization overhead and improving throughput, while potentially providing slight latency improvements in suitable workloads.

## 8. Observing G1 and Evaluating on Real Applications

Do not change region sizes or GC flags before collecting measurements. Start with unified logging:

```bash
java -Xlog:gc*=debug:file=gc.log:time,uptime,level,tags \
     -jar application.jar
```

To focus on phases within pauses:

```bash
java -Xlog:gc+phases=debug,gc+heap=info \
     -jar application.jar
```

In the logs, examine the `Merge Heap Roots` and `Scan Heap Roots` phases, region counts before/after collection, and heap info. `-Xlog:gc+cpu=info` helps compare CPU time with real elapsed pause time. Detailed logs can generate large amounts of data; enable `debug` level only during appropriate measurement windows.

When evaluating JEP 522, compare the same application on JDK 25 and JDK 26 with:

1. Identical hardware, CPU/memory limits, `-Xms`/`-Xmx`, and collector settings.
2. Identical dataset, request count, warmup time, and measurement duration.
3. Throughput, latency percentiles, process CPU, GC CPU, pause distribution, and native memory.
4. At least one heavy reference-write workload and one production-representative workload.

Do not use a microbenchmark writing to an object array to conclude that the entire application improved. Benchmarks must reflect allocation rate, object lifetimes, reference-write rate, and concurrency of the real workload.

## 9. Tuning Regions and Remembered Sets When Evidence Exists

If logs show `Merge Heap Roots` or `Scan Heap Roots` taking a large portion of pauses, the Oracle G1 tuning guide lists several options to evaluate:

- Larger regions via `-XX:G1HeapRegionSize` can reduce cross-region relationships and remembered-set entries, but may increase the amount of live objects that must be evacuated within a region.
- Smaller cards via `-XX:GCCardSizeInBytes` make recorded locations finer-grained and may reduce reference-finding work, at the cost of extra memory for card metadata.
- Workloads that create many large objects can increase initial card-processing costs; only consider related options after identifying the exact GC phase causing the issue.

These options have trade-offs and are not default recommendations for every application. G1 already automatically sizes the young generation and many other parameters according to the pause-time goal; forcing a fixed young generation size can disable G1's pause control. Start from default settings, change only one parameter at a time, and re-measure.

## 10. Misconceptions to Avoid

- **A region is not a fixed generation.** Regions can be assigned roles of Eden, Survivor, Old, or Humongous over the heap's lifecycle.
- **An RSet does not directly contain all object references.** It records locations/cards that may contain references entering the target area; GC scans cards to find actual references.
- **The card table is not the remembered set.** The card table marks dirty cards; the remembered set uses those locations to determine heap roots for regions to be collected.
- **Not every field write needs the same kind of handling.** G1 cares about reference writes that may create cross-region relationships; primitive writes do not create references.
- **JEP 522 does not change how Java is written.** There are no annotations, APIs, or preview flags for applications to enable this feature.
- **Throughput gains are not fixed.** Benefits depend on reference update rate, concurrency, CPU, and heap characteristics.
- **Increasing region size is not a cure-all.** Fewer cross-region references may reduce the RSet, but larger regions increase evacuation data volume.

## References

- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [Inside Java: Performance Improvements in JDK 26 – JEP 522](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [Java SE 26: Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html)
- [Java SE 26: Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [OpenJDK: G1 New Write Barriers](https://tschatzl.github.io/2025/02/21/new-write-barriers.html)
