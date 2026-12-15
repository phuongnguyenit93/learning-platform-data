# Two Card Tables in Java 26's JEP 522 Improvement

> **Updated as of: 27-11-2026.** JEP 522 was integrated in JDK 26 and continues as a G1 improvement in JDK 27. This is an internal HotSpot change, not a Java API, Preview, or Incubator feature. This lesson focuses on the two card tables: the table for application threads (mutators) and the table for concurrent refinement/GC threads.

## 1. Objectives and Context

G1 (Garbage-First) divides the Java heap into regions and collects by collection set. When an object in one region holds a reference to an object in another region, G1 needs to know the memory areas containing that reference so it can find and process references when collecting a region without scanning the entire heap.

G1 uses a **card table** to track heap areas modified by reference write operations. A write barrier is inserted by the JVM into machine code at appropriate reference write points. The barrier marks the card containing the newly updated field as dirty. Concurrent refinement threads read dirty cards, locate cross-region references, and update remembered sets (RSets).

In workloads with heavy object reference modification operations, this reference write path executes very frequently. Before JEP 522, coordination between application threads and refinement threads made the post-write barrier complex, requiring fine-grained synchronization and placing card addresses into dirty-card queues. That overhead could reduce throughput and hinder certain JIT optimizations.

JEP 522 introduces a **second card table** so the two thread groups operate on two separate data areas. Application threads continue marking cards on the active table; refinement threads process the other table. When work needs to be handed over, G1 swaps the roles of the two tables at a coarser synchronization point, rather than coordinating on every reference write.

After this lesson, you will be able to:

- Explain the card table, dirty card, remembered set, and write barrier.
- Distinguish the two card tables by mutator and refinement roles.
- Describe the swap, refine, clear, and merge workflow when a GC pause occurs.
- Understand why JEP 522 reduces synchronization on the reference write path.
- Distinguish the post-write card-mark barrier from the SATB pre-write barrier.
- Evaluate performance improvements and native memory cost.
- Verify benefits on real applications when upgrading from JDK 25 to JDK 26/27.

## 2. Card Table and Remembered Set in G1

### 2.1. The Heap Is Divided into Regions and Cards

G1 divides the heap into multiple equal-sized regions. A region can contain many objects. The card table divides heap addresses into smaller areas called **cards** and stores the state of each card.

When a program updates a reference field, the JVM may mark the card containing that field address as dirty. A dirty card indicates that the memory area may contain references needing examination when GC builds or updates cross-region information.

The card table does not store the full list of object references. It is a coarse marking structure by memory region. When refinement processes a dirty card, G1 scans the corresponding heap area to find truly meaningful references.

### 2.2. Remembered Sets Store Cross-Region Reference Information

Example:

- Object A is in region R1.
- Object B is in region R2.
- Field `A.next` points to B.

When G1 needs to collect R2, it needs to know there is a reference from another region pointing into R2. R2's remembered set helps G1 find source areas that may contain those references without scanning the entire heap.

The card table and remembered set have different responsibilities:

| Structure | Role |
|---|---|
| Card table | Records cards in the heap that have been modified and need to be examined. |
| Dirty card | Card state indicating that refinement or scanning is needed. |
| Remembered set (RSet) | Records references from other regions pointing into a target region. |
| Concurrent refinement | Processes dirty cards and updates remembered sets before GC needs to use them. |

The card table is a change signal; the remembered set is a data structure serving cross-region reference lookup. Do not call these two structures the same thing.

### 2.3. Write Barriers Execute on Reference Writes

An assignment such as:

```java
order.customer = customer;
```

may require G1's post-write barrier if the written reference is a cross-region reference needing tracking. The barrier identifies the card containing the field, applies necessary filters, and marks the card dirty.

Not every write must perform full refinement work:

- Writing `null` does not create a new cross-region reference.
- References pointing to objects in the same region do not need cross-region RSet updates.
- Cards already in a non-clean state may not need to be re-marked.
- Some writes to newly allocated objects can have their barriers elided by the JIT when safety conditions are proven.

JEP 522 reduces coordination overhead when marking cards; it does not eliminate G1's requirement to track cross-region references.

## 3. Before JEP 522: A Shared Coordination Path

Before the improvement, G1 used dirty-card queues (DCQs) and dirty-card queue sets (DCQS) to transfer cards needing refinement from application threads to refinement threads.

Conceptually, a reference write had to perform the following steps:

1. Check cases that do not require marking a card, such as writing `null` or a same-region reference.
2. Check card state and synchronously coordinate with refinement threads to avoid losing updates.
3. Mark the card dirty.
4. Enqueue the card address into the thread-local dirty-card queue.
5. When the buffer is full, transfer the buffer into the queue set for refinement threads to process.

This path created considerable work on the application's hot path. The barrier could need synchronization operations, queue checks, buffer writes, and runtime calls when buffers filled. When an application has many threads updating references, this cost accumulates across a vast number of writes.

| Issue before JEP 522 | Consequence |
|---|---|
| Mutator and refinement threads had to coordinate when updating the same card-tracking state. | Fine-grained synchronization needed to avoid losing information. |
| Each card had to be enqueued into a dirty-card queue. | Extra buffer writes, buffer checks, and full-buffer handling. |
| Post-write barrier had many branches and slow paths. | Increased instruction count and code footprint. |
| Barrier appeared in many reference-write code sequences. | Could hinder inlining, loop unrolling, and other JIT optimizations. |

It was not the card table structure itself that was inefficient. The bottleneck was how multiple thread groups coordinated on card-tracking data and the overhead of enqueuing cards on the reference write path.

## 4. The New Design: Two Card Tables, Two Roles

JEP 522 maintains two card tables with the same heap address mapping:

| Card table | Threads using it | Responsibility |
|---|---|---|
| Primary/active card table | Application threads (mutators) | Record dirty cards after qualifying reference writes. |
| Refinement table | Concurrent refinement threads and GC in certain stages | Scan dirty cards, update remembered sets, and clear processed cards. |

The two thread groups work on two different tables. When mutators mark cards on the active table, refinement threads do not concurrently modify that same table. When refinement threads scan the refinement table, mutators continue marking on the active table.

The old dirty-card queues are replaced by the refinement table. Because card addresses no longer need to be enqueued per write as before, the post-write barrier is streamlined.

### 4.1. Diagram of the Two Tables

```mermaid
flowchart LR
    A["Application threads"] --> B["Active card table"]
    C["Refinement workers"] --> D["Refinement table"]
    D --> E["Scan dirty cards"]
    E --> F["Update remembered sets"]
    F --> G["Clear processed cards"]
    B -. "Swap when threshold reached" .-> D
    D -. "Swap roles" .-> B
```

The diagram shows logical roles. After each swap, the active/refinement names attach to the tables according to their new roles; neither table is permanently fixed to application threads.

### 4.2. The Two Tables Do Not Represent Two Heap Generations

Do not confuse the two card tables with:

- One table dedicated to the Young Generation and one dedicated to the Old Generation.
- One table for Eden and one table for Survivor.
- One table for the source heap and one table for the target heap.
- Two independent remembered sets.

Both tables track cards of the same heap. The difference lies in **who is recording changes and who is processing changes that have been handed over**.

## 5. Swap and Refinement Workflow

### 5.1. Initial State

At the beginning, both the active card table and the refinement table are in a clean state. Application threads start writing references and marking cards to track on the active table.

Refinement threads do not concurrently process the same cards being written by mutators on this table.

### 5.2. G1 Decides to Swap

G1 monitors the amount of dirty cards, the rate at which mutators dirty cards, and the rate at which refinement processes cards. Heuristics decide when to switch tables to keep the volume of cards still needing to be scanned in a GC pause within the pause-time goal.

When a swap is needed:

1. G1 swaps the global card-table references.
2. G1 updates the card-table base pointer in thread-local storage of Java threads via a thread handshake.
3. GC/refinement threads are synchronized to use the new correct table.
4. The table containing dirty cards becomes the refinement table.
5. The previously clean table becomes the active card table.

This is a batched synchronization point. After updating, mutators can continue writing on the new table without fine-grained synchronization with refinement workers for each reference write.

### 5.3. Refinement Processes the Handed-Over Table

Refinement workers scan dirty cards in the refinement table:

1. Determine the heap area corresponding to the card.
2. Scan references in that area.
3. Locate cross-region references needing recording.
4. Update the remembered set of the corresponding target region.
5. Clear processed cards so the table is ready for the next swap.

Meanwhile, application threads continue marking cards on the new active table. Refinement can run concurrently with the application without fine-grained contention on the same card table.

### 5.4. Repeated Swapping

After the refinement table finishes processing and returns to a clean state, G1 can reuse it in the next swap. The two tables alternate:

```mermaid
sequenceDiagram
    participant App as Application threads
    participant Active as Active card table
    participant Ref as Refinement table
    participant GC as Refinement workers

    App->>Active: Mark dirty cards
    Note over Active: Dirty cards increase
    Note over Active,Ref: G1 decides to swap
    Active->>Ref: Swap roles via handshake
    Ref->>GC: Hand over dirty cards
    App->>Active: Continue marking on new clean table
    GC->>Ref: Scan cards and update RSets
    GC->>Ref: Clear processed cards
    Note over Ref: Ready for next swap
```

The key point is that the application does not have to wait for refinement to finish processing the entire old table before writing references. It continues on the new active table.

## 6. Post-Write Barrier After JEP 522

After the improvement, the post-write barrier can be understood conceptually as follows:

```text
store reference x.field = y

if y == null:
    skip card mark

if region(x.field) == region(y):
    skip card mark

card = active_card_table[address(x.field)]

if card is not CLEAN:
    skip card mark

card = DIRTY
```

This is pseudocode explaining the concept, not exact assembly source code. Specific filters and code generation also depend on the JIT, CPU architecture, and store type.

Key differences:

- No longer necessary to enqueue the card address into a dirty-card queue for each write needing marking.
- Mutators mark on their own active card table.
- Refinement workers process a different table.
- No fine-grained synchronization needed between the two thread groups on each mutator write.
- Work handoff is batched into periodic swap operations.

Filters remain necessary to limit the number of dirty cards. G1 does not blindly mark cards for every reference assignment.

### 6.1. JEP 522 Changes the Post-Write Barrier, Not All Barriers

G1 has different barrier mechanisms for different purposes:

| Barrier | Purpose | Does JEP 522 remove it? |
|---|---|---|
| SATB pre-write barrier | During concurrent marking, records the old reference value before overwrite to ensure snapshot-at-the-beginning. | No. |
| Post-write card-mark barrier | Records cards that may contain new cross-region references and need refinement. | Simplified. |
| Other runtime barriers/checks | Ensures corresponding GC and object access rules. | Not a removal target of JEP 522. |

Therefore, JEP 522 should not be interpreted as "G1 no longer has write barriers" or "every reference write is free." The improvement targets synchronization and queueing costs of the post-write card-mark path.

## 7. Why Do Two Tables Reduce Synchronization?

Before JEP 522, mutator and refinement threads had to coordinate while jointly participating in card tracking. This required fine-grained checks and synchronization to ensure refinement did not clear or miss a card just marked by a mutator.

After JEP 522, the two groups work on separate tables:

- Mutators only update the active card table.
- Refinement workers only process the refinement table.
- A card table is not written to by both thread groups simultaneously on the normal path.
- Data handoff happens at swap time with a handshake.
- No need to queue card addresses for individual mutator writes.

Thus, synchronization is moved from the hot path of every write to less frequent swap operations. This is the primary architectural change generating throughput gains.

This does not mean all of G1 becomes lock-free or needs no safepoints. G1 still has synchronization points for GC pauses, thread lifecycles, heap management, and other runtime activities. JEP 522 reduces a specific form of synchronization between mutators and concurrent refinement.

## 8. When a GC Pause Occurs Before Refinement Finishes

Concurrent refinement can be interrupted mid-way by a GC pause. If the refinement table still has unprocessed dirty cards, G1 must ensure those cards are still examined before GC scans the relevant cards.

In this situation, G1 merges the remaining part of the refinement table back into the active card table and clears the corresponding state before scanning dirty cards. The GC pause therefore does not overlook reference updates that refinement had not finished processing.

In some situations, refinement workers also specially mark cards that hold references into the current collection set. If a mutator overwrites that state during a race, it remains safe because G1 will scan the entire corresponding card during the GC pause. This special marking helps refinement avoid repeating work already known to be unnecessary.

Points to remember:

- Swaps must never lose dirty cards.
- Unfinished refinement must be merged or continued according to G1's protocol.
- Remembered sets must be updated or cards must remain preserved for GC scanning.
- GC correctness is maintained; JEP 522 changes coordination and state storage, not the garbage collection contract for applications.

## 9. Performance Benefits and Memory Cost

### 9.1. Published Throughput Results

According to the JDK 26 performance summary from Oracle's Java team, observed results include:

| Metric | Published result |
|---|---:|
| Throughput on heavy reference-update workloads | Increase of about 5–15% |
| Light reference-update workloads | Cases with gains up to about 5% |
| Write-barrier instructions on x64 | Reduced from ~50 to ~12 instructions |
| Pause time | No increase; may decrease slightly |
| Native memory for additional card table | ~0.2% of Java heap capacity, or ~2 MB/1 GB heap |

These figures come from measured benchmarks/workloads, not performance guarantees for every application. Improvement depends on reference write rate, CPU, JIT, heap size, G1 settings, load level, and allocation behavior.

### 9.2. Why Do Reference-Write-Heavy Workloads Benefit?

Applications with many operations such as:

- Updating object reference fields.
- Changing links in caches or object graphs.
- Updating in-memory data structures.
- Handling many concurrent requests with continuously changing object state.
- Updating collections or data graphs in hot loops.

can execute the post-write barrier very frequently. When the barrier has fewer instructions and needs no queueing/synchronization on each write, the CPU has more time for business logic.

### 9.3. Native Memory Cost

The second card table requires additional native memory. The published reference figure is about 0.2% of the Java heap, equivalent to about 2 MB of native memory per 1 GB of heap.

However, JEP 522 simultaneously removes dirty-card queues and several previous supporting data structures. Consequently, the actual native memory delta may be lower than the raw cost of an additional card table; in some workloads, savings from removing old structures can partially offset the new cost.

Do not count the second card table as a Java object array inside the heap. It is an internal HotSpot structure managed in native memory.

## 10. JDK 26 and JDK 27: The Improvement Still Applies

JEP 522 was introduced in JDK 26 and remains G1's implementation in JDK 27. JDK 27 adds JEP 523, which changes default garbage collector selection.

| Version | Default G1 behavior | Significance |
|---|---|---|
| JDK 25 | G1 is default on server-class machines; constrained environments may select Serial GC by ergonomics. | Does not have JEP 522's two-card-table architecture. |
| JDK 26 | JEP 522 improves G1; G1 remains default in server-class environments. | Applications using G1 receive post-write barrier improvements without code changes. |
| JDK 27 | JEP 522 is retained; JEP 523 makes G1 the default GC in all environments. | G1 is chosen even in environments that previously might have used Serial GC. |

JEP 523 changes default collector selection, not a different version of the two-card-table design. G1 may still not be optimal for every workload; Serial GC can still be chosen explicitly if benchmarks prove it more suitable.

No preview flag or incubator module needs to be enabled to use JEP 522 improvements. It is a built-in HotSpot G1 change from JDK 26 onward. If an application runs G1, the improvement applies automatically when using a JDK build with this implementation.

## 11. Checking the Collector and Running Configuration

You can check the runtime version:

```text
java -version
```

You can view set GC flags:

```text
java -XX:+PrintCommandLineFlags -version
```

If you want to select G1 explicitly in an environment that might pick another collector:

```text
java -XX:+UseG1GC -jar application.jar
```

On JDK 27, G1 is already the default collector in all environments if no other collector is selected. If you want to test an alternative in resource-constrained environments, you can benchmark Serial GC:

```text
java -XX:+UseSerialGC -jar application.jar
```

Do not switch collectors based on a single microbenchmark. Measure under realistic load with throughput, tail latency, memory footprint, startup, and pause time targets.

## 12. Measuring JEP 522's Impact in Applications

To determine whether an application benefits, compare JDK 25 with JDK 26/27 in the same environment.

### 12.1. Keep Testing Conditions Consistent

- Use the same machine, CPU, OS, and container limits.
- Keep heap size, GC selection, GC tuning, and workload identical.
- Use the same input data, request count, concurrency, and warm-up duration.
- Run multiple iterations, alternating the order of JDK versions.
- Do not run benchmarks competing for CPU or memory on the same machine.
- Verify exact JDK vendor/build because distributions may contain custom patches.

### 12.2. Select Representative Workloads

There should be at least two workload groups:

| Workload | Characteristics | Goal |
|---|---|---|
| Reference-write-heavy | Many object fields/references updated on the hot path. | Test the primary benefit of JEP 522. |
| Reference-write-light | Little reference mutation, mainly computation or primitive processing. | Test baseline effects and overall overhead. |

A simple example of a workload mutating an object graph:

```java
final class Node {
    Node next;
    Object value;
}

static void updateReferences(Node[] nodes, int rounds) {
    for (int round = 0; round < rounds; round++) {
        for (int i = 0; i < nodes.length - 1; i++) {
            nodes[i].next = nodes[i + 1];
        }
    }
}
```

This is just a snippet illustrating reference write operations, not a complete benchmark. A reliable benchmark must prevent the JIT from eliminating work, use representative data, and measure with JMH or an application workload.

### 12.3. Metrics to Collect

| Metric | Meaning |
|---|---|
| Throughput (ops/s or requests/s) | Amount of work completed per second. |
| CPU utilization | Determine whether barriers/refinement consume less CPU. |
| p50/p95/p99 latency | Evaluate both typical latency and tail latency. |
| GC pause duration | Determine whether pauses change. |
| Concurrent GC CPU time | Track cost of concurrent refinement/GC. |
| Heap occupancy and allocation rate | Separate GC effects from workload changes. |
| Native memory | Track cost of G1 supporting structures. |

Unified GC logging can be enabled in test environments:

```text
-Xlog:gc*,gc+remset=debug
```

Logs help observe GC phases, remembered-set work, and pauses. High log levels can produce large output and affect measurements; enable only necessary detail, then re-run benchmarks without logging to gather final performance figures.

### 12.4. Interpreting Results

- If throughput clearly increases on reference-heavy workloads while staying roughly unchanged on reference-light workloads, that matches JEP 522's goal.
- If p99 improves while throughput is similar, benefits may come from reduced contention or reduced concurrent GC work.
- If throughput does not change, the bottleneck may lie in databases, application locks, allocation, I/O, or another part of the JVM.
- If native memory increases, compare total memory footprint and check savings from removed legacy structures.
- If G1 pauses increase sharply, check heap sizing, pause-time target, allocation rate, and refinement logs; do not immediately blame the second card table.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Two card tables correspond to Young and Old Generations. | Both track the same heap; they differ in mutator and refinement roles. |
| JEP 522 removes all write barriers. | Only simplifies the post-write card-mark barrier; the SATB pre-write barrier is still needed during concurrent marking. |
| G1 has no more synchronization. | Fine-grained synchronization per mutator write is reduced; swaps, GC pauses, and other runtime activities still need coordination. |
| Every reference write updates the remembered set immediately. | Mutators mark cards; refinement workers scan cards and update RSets afterward. |
| The refinement table can be discarded when a GC pause occurs. | Unprocessed dirty cards must be merged/retained for safe GC scanning. |
| Throughput always increases by 5–15%. | That is a benchmark result on tested workloads, especially reference-heavy ones; other applications may differ. |
| A JVM flag must be added to enable JEP 522. | There is no separate enable flag; the improvement is built into G1 in JDK 26+. |
| JEP 523 and JEP 522 are the same change. | JEP 522 optimizes card tracking; JEP 523 makes G1 the default collector in all environments in JDK 27. |

## 14. Practice Exercises

1. Draw a heap diagram with three regions and two objects holding a cross-region reference. Identify which card needs to be dirtied when the reference field changes.
2. Describe the roles of the active card table and refinement table during a reference assignment.
3. Explain why dirty-card queues are no longer needed in JEP 522's design.
4. Describe the steps of a global table swap and updating thread-local card table pointers.
5. Explain how refinement workers update remembered sets and clear cards.
6. Consider the case where a GC pause occurs while the refinement table still has dirty cards; describe how merging avoids losing information.
7. Distinguish the SATB pre-write barrier from the post-write card-mark barrier.
8. Design two workloads: one heavy on reference writes and one light on reference writes.
9. Measure throughput, p95/p99, GC pauses, and native memory on JDK 25, 26, and 27.
10. Explain why JDK 27 uses G1 by default in environments that previously might have used Serial GC and how to benchmark collector selection.
11. Evaluate actual results against the 5–15% reference figure and explain if an application shows no noticeable improvement.

Recording table:

| Test | JDK | GC | Throughput | p95/p99 | Pause time | Native memory |
|---|---|---|---:|---:|---:|---:|
| Baseline | 25 | G1 | | | | |
| After JEP 522 | 26 | G1 | | | | |
| Current | 27 | G1 | | | | |
| Control | 27 | Serial | | | | |

## 15. Pre-Upgrade Evaluation Checklist

- [ ] Confirm the application is actually using G1.
- [ ] Confirm JDK 26 or newer includes the JEP 522 implementation.
- [ ] Understand that card table, remembered set, and concurrent refinement are distinct structures/processes.
- [ ] Understand that the two tables switch roles after each swap.
- [ ] Do not confuse post-write barrier improvements with removing the SATB pre-write barrier.
- [ ] Do not add unnecessary flags to enable JEP 522.
- [ ] Measure workloads with reference mutation rates similar to production.
- [ ] Compare throughput, tail latency, GC pauses, CPU, and native memory.
- [ ] Use identical heap, CPU quota, and data when comparing JDKs.
- [ ] Check JDK 27's default G1 in all environments and benchmark Serial if warranted.
- [ ] Do not treat published throughput gains as guarantees for every application.

## Official References

- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [JDK 26 Release Notes — G1 throughput improvement](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Inside Java: Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [OpenJDK PR #23739 — Implement JEP 522](https://github.com/openjdk/jdk/pull/23739)
- [OpenJDK G1BarrierSet source](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/g1/g1BarrierSet.hpp)
- [JDK 27 Release Notes — G1 default in all environments](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523)
