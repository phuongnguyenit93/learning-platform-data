# Reducing Synchronization to Improve Throughput

JDK 26 introduces **JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization**. This change reduces coordination between application threads (*mutator threads*) and G1 refinement/optimizer threads when tracking heap areas whose references were just updated. The new mechanism uses two card tables to separate application work from background processing work, thereby reducing write-barrier overhead and improving throughput.

JEP 522 is an implementation change to G1 in JDK 26, not a new API, preview, or incubator feature. Applications using G1 receive this improvement when running on JDK 26 or later without modifying source code or enabling a separate flag. JDK 27 continues to retain this improvement. This article focuses on the mechanism and how to verify its effectiveness in real workloads.

## 1. Context: Why Does G1 Need a Card Table?

G1 divides the Java heap into multiple regions. When collecting a subset of regions, G1 needs to know about objects outside the collected subset that hold references pointing to objects inside that subset. This set of reference locations is tracked through the **remembered set**.

If the entire heap had to be scanned to find every cross-region reference during each collection, the cost would be huge. Therefore, G1 tracks small areas of the heap called **cards**. The card table is metadata marking which cards may contain newly updated references. When an application writes an object reference into a field, a write barrier inserted by the JVM into executable code performs the necessary card tracking.

For example, the following ordinary Java operation may trigger G1's write barrier:

```java
order.setCustomer(customer);
```

If `customer` is an object referenced from a field of `order`, G1 needs to track the heap area containing that field so it can update the remembered set when necessary. The application does not call the card table directly; this is internal JVM work.

Refinement threads process dirty cards in the background. They scan relevant references and update remembered sets so G1 can efficiently find heap roots in subsequent collection pauses.

## 2. The Problem Before JEP 522

Before JDK 26, mutator threads and refinement threads could work on the same card table in use. To avoid overwriting or missing information when both thread groups operate concurrently, G1 needed fine-grained coordination between card updates and refinement processing.

This made the write barrier more complex. The write barrier runs on the application's object-reference write path; therefore, even a small cost per write can accumulate significantly in workloads with heavy reference updates.

The cost is not solely in CPU instruction count. Coordination between mutators and refinement can also increase contention, affect JIT optimization opportunities, and consume CPU time that the application could otherwise use to process requests.

## 3. JEP 522: Separating Work with Two Card Tables

JDK 26 adds a second card table. The two tables take alternating roles:

- **Active card table:** mutator threads mark dirty cards when the application updates object references.
- **Refinement table:** refinement threads process cards separated from the active table and update remembered sets.

G1 can swap the roles of the two tables using an atomic operation when the number of dirty cards in the active table approaches a level where scanning them during a pause risks exceeding the pause-time target.

```text
Before JEP 522

  Mutator threads  ──┐
                     ├── coordinate together on the card table
  Refinement threads ┘

After JEP 522

  Mutator threads ───────> Active card table
                                │
                         atomic table swap
                                │
  Refinement threads <── Refinement table
                         (process separated table)
```

After switching tables, mutator threads continue marking cards on the new active table, which is initially empty. Refinement threads process the old table without contending on individual writes with the application. When necessary, G1 swaps the roles of the two tables again to hand over a batch of dirty cards to refinement.

Handing over work in batches via table swapping eliminates most fine-grained synchronization on the write-barrier path. G1's overall design, remembered sets, and how applications use the GC remain unchanged.

## 4. Impact on Write Barriers and Performance

According to technical information from the Java development team, this change reduces the write barrier on x64 from about **50 instructions to about 12 instructions** in the described case. Fewer instructions and less coordination between mutators and refinement reduce overhead on object-reference update operations.

Published measurements show:

| Workload characteristic | Reported result |
| --- | --- |
| Frequent object-reference updates | Throughput increased by ~5–15% in tested workloads |
| Fewer reference updates on x64 | Some measurements still recorded gains up to ~5% due to simpler write barriers |
| GC pauses | The new design also recorded slight pause time reductions in published measurements |
| Native memory | Additional card table needs ~2 MB native memory per 1 GB Java heap, or ~0.2% of heap capacity |

These are measurement results on specific workloads and configurations, not a guarantee that every application will become 5–15% faster. The degree of benefit depends on reference update frequency, heap size, thread count, CPU, GC configuration, and other application bottlenecks.

The additional card table cost is native memory, not Java heap. When budgeting memory for containers or servers, account for JVM native memory rather than looking solely at `-Xmx`.

## 5. Which Workloads Can Benefit Significantly?

JEP 522 targets overhead incurred when applications frequently write object references. Several workloads with heavy operations of this type include:

- Caches or registries that frequently replace references to entries, nodes, or value objects.
- Systems processing entity graphs, object relationships, or linked data structures.
- In-memory indexes, graph traversal structures, or queues with continuous object link updates.
- Services handling many concurrent requests where each request creates or modifies many inter-object relationships.

Simple example of a workload with many reference updates:

```java
final class Node {
    Node next;
    Object value;
}

static void relink(Node[] nodes, Node[] targets) {
    for (int i = 0; i < nodes.length; i++) {
        nodes[i].next = targets[i];
    }
}
```

Each assignment `nodes[i].next` updates a reference field. In real programs, these writes typically occur amid business logic and may happen across multiple application threads.

Workloads that mainly perform arithmetic on primitives, wait on I/O, or rarely modify references may receive smaller benefits. If an application is already bottlenecked by databases, network, its own application locks, or memory bandwidth, optimizing write barriers may not noticeably change overall throughput.

## 6. No Separate Flag Needed to Enable JEP 522

JEP 522 is part of G1's implementation in JDK 26. When running G1 on JDK 26 or newer, the two-card-table mechanism is used automatically. There is no Java API to call, and no `--enable-preview`, `--add-modules`, or separate flag to turn on JEP 522.

G1 can be selected explicitly with:

```bash
java -XX:+UseG1GC -jar application.jar
```

JDK 26 uses G1 as the default collector in server-class environments via ergonomics selection; resource-constrained environments may select Serial GC. If you want to be certain the application is using G1 when testing JDK 26, specify `-XX:+UseG1GC`.

From JDK 27, **JEP 523** makes G1 HotSpot's default collector in all environments, including environments that previously might have selected Serial GC. JEP 523 is a default collector selection change; it is distinct from JEP 522, which optimizes how G1 synchronizes the card table. When comparing performance across JDK 25, 26, and 27, specify the same collector to avoid confusing the impacts of these two changes.

## 7. Verifying the JVM Is Using G1

Enable unified GC logging to confirm the selected collector and gather GC data:

```bash
java -XX:+UseG1GC \
     -Xlog:gc*=info:file=gc.log:time,uptime,level,tags \
     -jar application.jar
```

In the startup log section, check the line announcing the collector, such as `Using G1`. The `gc.log` file helps examine collection pauses, GC durations, and G1 activity while the application runs.

You can quickly check on a specific JDK:

```bash
java -XX:+UseG1GC -Xlog:gc*=info -version
```

Do not look for a separate log line stating that JEP 522 is enabled. JEP 522 is an internal G1 change used automatically in JDKs implementing it; confirming G1 is running on JDK 26+ is the practical condition to verify.

## 8. Measuring Effectiveness on Real Applications

To evaluate benefits, compare the same workload on JDK 25 and JDK 26/27. JDK 25 is the baseline before JEP 522; JDK 26 is the first version integrating the change. JDK 27 continues to include this improvement.

Keep conditions as identical as possible:

1. Same CPU, OS, container limits, and allocated CPU count.
2. Same application, input data, request count, and concurrency.
3. Same heap size (`-Xms`, `-Xmx`) and same collector (`-XX:+UseG1GC`).
4. Same pause-time goal settings and other JVM options.
5. Warmup before measurement; run multiple times and use the same measurement duration.
6. Run a production-representative workload, especially code paths with many object reference updates.

Collect at least the following metrics:

| Metric | Question to answer |
| --- | --- |
| Application throughput (request/s, operation/s) | Does the application complete more work? |
| Latency p50, p95, p99 | Do median response times and tail latency change? |
| GC CPU time / process CPU time | How much CPU is GC consuming relative to the entire process? |
| GC pause duration and pause frequency | Do pauses decrease, increase, or remain stable? |
| Heap occupancy and allocation rate | Are heap usage and allocation rate comparable across runs? |
| Process RSS / native memory | Does memory cost outside the Java heap change? |

JDK 26 provides `MemoryMXBean.getTotalGcCpuTime()` to obtain total CPU time spent on GC activities in nanoseconds. It can be used alongside process CPU time from `com.sun.management.OperatingSystemMXBean` to monitor GC's share of CPU. When comparing, use the same metric collection method across all JDKs.

Do not compare only a single run or look only at one GC pause duration. JEP 522 mainly reduces coordination overhead on the reference write path; only workloads with corresponding behavior will clearly exhibit benefits. If results are unchanged, investigate application bottlenecks before concluding the improvement does not work.

## 9. What JEP 522 Does Not Do

- Does not change Java APIs and does not require application code changes.
- Does not remove write barriers; G1 must still track references to maintain accurate remembered sets.
- Does not turn G1 into a pauseless collector or real-time GC.
- Does not guarantee throughput always rises 5–15% on every workload.
- Does not automatically alter heap size, pause-time targets, or application concurrency.
- Does not make issues such as excessive allocation, memory leaks, lock contention in business code, or slow I/O disappear.
- Is not a tuning option that can be independently toggled on/off in an application; it is a G1 implementation change.

G1 still aims to balance throughput and pause times. If application requirements change, evaluate the collector based on latency, throughput, heap footprint, and overall workload characteristics rather than solely on a single reference-write benchmark.

## 10. Takeaways

- JEP 522 is integrated in JDK 26 and reduces synchronization between mutator threads and G1 refinement threads.
- G1 uses two card tables: the application marks the active table, refinement processes the other table; the two tables swap roles via an atomic swap.
- A simpler write barrier reduces overhead when applications update object references.
- Published measurements report 5–15% throughput gains in reference-heavy workloads; this is not a guaranteed gain for every application.
- The additional card table requires about 2 MB of native memory per 1 GB of Java heap.
- No APIs, preview flags, or separate flags are needed; selecting G1 on JDK 26+ suffices to use the new implementation.
- JDK 27 also has JEP 523 making G1 the default collector in all environments; this is a separate change from JEP 522.
- Evaluate using production-like workloads, keep configurations consistent, and measure throughput, tail latency, GC CPU, pauses, and native memory.

## References

- [JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522) — goals and design of the card table change.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — confirms JEP 522 as a performance improvement in JDK 26.
- [Java 26 for DevOps, Inside.java](https://inside.java/2026/03/02/jdk-26-rn-ops/) — explains two card tables, write barriers, and published benchmark results.
- [Performance Improvements in JDK 26, Inside.java](https://inside.java/2026/06/09/jdk-26-performance-improvements/) — details active/refinement table mechanism and memory cost.
- [Garbage-First (G1) Garbage Collector, Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html) — remembered sets, G1 internals, pause-time goal, and enabling G1.
- [The `java` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `-XX:+UseG1GC` and unified GC logging.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — JEP 523 makes G1 the default collector in all environments.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — default GC selection change from JDK 27.
