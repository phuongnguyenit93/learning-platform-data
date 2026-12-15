# Concurrent Collection and the Goal of Reducing Pause Times

## Objectives

After this lesson, you will be able to:

- Explain why ZGC performs most collection work while application threads continue running.
- Recognize the three main synchronization pauses: `Pause Mark Start`, `Pause Mark End`, and `Pause Relocate Start`.
- Describe the concurrent mark, relocation preparation, and concurrent relocate phases.
- Understand the role of load barriers and store barriers in Generational ZGC.
- Read logs to distinguish application pause time from concurrent GC work time.
- Understand ZGC's latency goals and the limits of pause-time claims.
- Distinguish ZGC's mechanism from G1's collection cycle and pause-time goal.

## Status of ZGC in Current JDKs

ZGC is HotSpot's low-latency garbage collector. A key design point is that most of the expensive work—marking live objects, preparing regions to relocate, and relocating objects—is performed concurrently with application threads (*mutator threads*). The application can continue executing during most of the time GC processes the heap.

Starting in JDK 21, ZGC had a generational mode via JEP 439. JDK 23 made generational mode the default when ZGC is selected via JEP 474; JDK 24 removed non-generational mode via JEP 490. Therefore, on JDK 27, ZGC is strictly Generational ZGC. You should not and need not add the `-XX:+ZGenerational` flag to current configurations.

Java SE 27 documentation describes ZGC as a low-latency collector that performs expensive GC work concurrently and has pause times independent of heap size. The `java` command documentation describes a maximum pause goal on the order of a few milliseconds, at a certain throughput cost. These are design characteristics and performance goals; they are not guarantees of maximum pause time for every run or every environment.

## Why Does ZGC Need to Work Concurrently?

With a collector that stops the application to perform all of its work, the time the application cannot make progress can grow with the volume of data that must be marked or moved. That poses a risk to services with strict responsiveness requirements, especially with large heaps.

ZGC shifts most of this work to GC workers running in parallel with the application. To make that safe, ZGC coordinates with application threads using barrier mechanisms:

- **Load barrier** checks a reference when the application reads an object reference. If the reference needs updating after an object moves, the barrier can locate the new address and update the reference itself (*self-healing*).
- **Store barrier** assists in tracking reference changes required for generational collection, especially reference relationships between the old generation and the young generation.

Because of barriers, GC can continue marking and moving objects while the application still reads, writes, and allocates data. In return, barriers incur overhead when the application accesses references, and GC competes for CPU with business threads. Therefore, short pauses do not mean zero total GC cost.

## Synchronization Pauses and Concurrent Phases

A young collection cycle in Generational ZGC can be understood through three main synchronization pauses interleaved with concurrent phases. The phase names below can also be observed in HotSpot GC logs. This is a conceptual diagram; an old collection cycle may include additional phases, and some steps may repeat depending on marking state.

```mermaid
flowchart TD
    A[Pause Mark Start\nSynchronization point] --> B[Concurrent Mark\nMark live objects]
    B --> C[Pause Mark End\nComplete marking]
    C --> D[Concurrent Mark Free / Reset Relocation Set]
    D --> E[Concurrent Select Relocation Set\nSelect regions to relocate]
    E --> F[Pause Relocate Start\nTransition to relocation phase]
    F --> G[Concurrent Relocate\nMove objects while application runs]
    G --> H[Complete cycle / continue to next cycle]
    C -. If marking work remains .-> I[Concurrent Mark Continue]
    I --> C
```

### 1. `Pause Mark Start`

This is the synchronization point that starts the marking phase. The JVM pauses application threads at a safepoint to transition marking state to the new cycle and prepare data required for marking. Once the synchronization point finishes, application threads resume running while GC performs the main marking work.

For some collection types, the log may record `Pause Mark Start (Major)` when initial marking involves both the young and old generations. Do not assume every young and old cycle has the exact same sequence of pauses.

### 2. `Concurrent Mark`

GC workers traverse the object graph to determine which objects remain reachable. Meanwhile, the application can continue running and modifying references. Barriers help ZGC maintain marking correctness while mutators and GC work together.

If by the end point there is still incomplete marking work, ZGC may run `Concurrent Mark Continue` and then retry the end synchronization point. Therefore, not every cycle has exactly a single concurrent mark segment.

### 3. `Pause Mark End`

This is the synchronization point to confirm that marking has completed. The JVM coordinates with application threads to process any remaining marking work and confirm a consistent state.

If marking cannot finish yet, GC continues concurrent marking and tries again. This pause is a synchronization point, not a pause to scan and process the entire heap.

### 4. Concurrent Relocation Preparation Phases

After marking finishes, ZGC performs several preparation tasks while the application continues running:

- `Concurrent Mark Free` frees auxiliary data from the marking phase.
- `Concurrent Process Non-Strong` may appear in old collection cycles to process non-strong references such as soft, weak, and phantom references.
- `Concurrent Reset Relocation Set` resets relocation set data from the previous cycle.
- `Concurrent Select Relocation Set` selects suitable pages from which to relocate live objects and reclaim regions with high garbage density.
- `Concurrent Remap Roots` may appear during old collections to process roots that require remapping.

The exact phase names that appear depend on the collection type and HotSpot version. The key point is that preparation to select relocation regions is done concurrently; do not treat these phases as a single long pause.

### 5. `Pause Relocate Start`

This is the synchronization point transitioning to the relocation phase. The JVM updates the necessary state so application threads and GC both recognize that objects in the relocation set can be moved. After the synchronization point finishes, the application continues running while GC moves objects.

### 6. `Concurrent Relocate`

GC workers move live objects in the relocation set to new locations. Application threads can still access objects. When the application reads an old reference, the load barrier determines whether the object has already been moved, finds the new location when needed, and updates the reference being used.

This mechanism allows relocation to happen concurrently instead of requiring the application to stop for the entire time objects are being copied. Concurrent relocate duration can be much longer than the pauses, yet that duration is not total application stop time.

## Young Collections and Old Collections Can Differ

Generational ZGC collects the young and old generations in interrelated cycles. Do not impose a fixed list of phases on every type of collection.

Young collections typically show three main pauses clearly: mark start, mark end, and relocate start. Accompanying concurrent phases include mark, mark free, reset/select relocation set, and relocate. In some cases, the log also contains `Concurrent Mark Continue` if marking needs to continue.

Old collections may display phases such as `Concurrent Process Non-Strong`, `Concurrent Remap Roots`, and additional synchronization steps. Starting old marking may coordinate with a major-style young collection. Therefore, when analyzing logs, read the generation tag and collection type together rather than treating every GC line as belonging to the same simple cycle.

The `Y` and `O` labels in GC logs, when displayed, help distinguish phases related to the young generation and old generation. They are diagnostic labels; they do not mean every GC run must execute a fixed sequence of young followed by old.

## Short Pauses Do Not Mean the Entire GC Cycle Is Short

To evaluate latency, separate three concepts:

| Concept | Meaning |
|---|---|
| **Pause time** | The duration for which application threads are stopped at a GC synchronization point. |
| **Concurrent phase time** | The time GC workers perform work while the application continues running. |
| **GC cycle duration** | The elapsed time from when a GC cycle begins until the related phases end; includes concurrent time. |

A cycle can take tens or hundreds of milliseconds for concurrent mark and concurrent relocate, while individual pauses make up only a small fraction. Do not add all concurrent time into pause time, because the application is allowed to make progress during that interval.

However, concurrent phases can still indirectly increase request latency because GC consumes CPU, memory bandwidth, and other resources. Barriers can also increase object access cost. Therefore, when targeting p99 latency, measure pauses, CPU contention, allocation stalls, and end-to-end response time together.

## Latency Goals Are Design Targets, Not Absolute SLAs

JDK 27 documentation describes ZGC as having pauses on the order of a few milliseconds and pause times independent of heap size. This phrasing reflects the design goal and typical behavior of the collector. It does not guarantee that every pause in every system is always below a fixed threshold.

Observed time also depends on:

- Time application threads take to reach a safepoint.
- Number and state of threads, JNI critical sections, or other activities that can delay safepoints.
- CPU available to GC workers and the application, especially in CPU-limited containers.
- OS load, scheduling, page faults, memory commit/uncommit, and I/O activity.
- Allocation rate, live set, heap headroom, and GC's ability to keep up with the application.
- Barrier overhead and the amount of reference access in the workload.

Pause time does not grow with heap size in the way collectors that must stop the application to process large volumes of data do. That does not mean full cycle duration, throughput, or request latency are independent of live set and system load.

Do not use figures like "sub-1 ms" or "a few milliseconds" as a production commitment without measuring on real hardware, JVM configuration, and real workloads. For services with SLOs, set thresholds based on actual p95/p99 data and check rare spikes.

## Reading GC Logs to Separate Pause and Concurrent Work

On JDK 27, you can enable GC and phase logging to observe phase names along with durations:

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc,gc+phases=debug,safepoint -jar application.jar
```

Where:

- `-XX:+UseZGC` selects ZGC; on JDK 27, this is Generational ZGC.
- `-Xmx6g` sets an illustrative maximum heap limit. Enough space is needed for the live set and allocations occurring while GC runs.
- `-Xlog:gc` logs GC events and causes.
- `-Xlog:gc+phases=debug` logs detailed durations of phases, including pause and concurrent phases.
- `-Xlog:safepoint` logs safepoint information, helping inspect synchronization time and related stop times.

Example phase name patterns that may appear in logs:

```text
[info][gc,phases] GC(n) Y: Pause Mark Start       ... ms
[info][gc,phases] GC(n) Y: Concurrent Mark         ... ms
[info][gc,phases] GC(n) Y: Pause Mark End           ... ms
[info][gc,phases] GC(n) Y: Concurrent Mark Free     ... ms
[info][gc,phases] GC(n) Y: Concurrent Select Relocation Set ... ms
[info][gc,phases] GC(n) Y: Pause Relocate Start     ... ms
[info][gc,phases] GC(n) Y: Concurrent Relocate      ... ms
```

This is a pattern of phase names for recognition, not an actual log record with fixed durations. Old collections may have additional phases and the `O` label.

When analyzing:

1. Identify the collection type and generation from the GC summary line.
2. Sum the durations of `Pause ...` lines to understand the stop time recorded in the GC phase log.
3. Read `Concurrent ...` lines separately; do not add them into total pause time.
4. Cross-reference with safepoint logs to inspect actual JVM synchronization and stop times.
5. Compare against application p95/p99 latency, CPU, allocation rate, and allocation stalls.

A phase duration in the GC log does not necessarily equal the total duration observed by users. For example, threads may take time to reach a safepoint; safepoint logs help separate waiting for synchronization from executing the operation at the safepoint.

## Distinguishing ZGC from G1

ZGC and G1 both perform concurrent work, but their cycle structures and pause management differ:

| Criterion | Generational ZGC | G1 |
|---|---|---|
| Primary work | Marking and relocation mostly run concurrently; pauses are short synchronization points. | Region evacuation and reclamation occur during stop-the-world pauses; concurrent marking handles part of old generation work. |
| Object movement | Uses concurrent relocation; load barriers help the application access moved objects. | Evacuation copies objects in the collection set during pauses. |
| Pause control | Focused on reducing pauses; JDK 27 describes pauses on the order of a few milliseconds and largely independent of heap size. | Has a pause-time goal provided via `-XX:MaxGCPauseMillis` as a hint to G1's heuristics. |
| Concurrent work | Marking, relocation preparation, reference processing, and relocation depending on collection type. | Primarily concurrent marking and refinement activities related to remembered sets. |

Do not apply `-XX:MaxGCPauseMillis`, `-XX:G1NewSizePercent`, region sizing, or G1 remembered-set options to control ZGC. Those mechanisms belong to G1, not ZGC's pause control.

## Evaluating Performance and Tuning Appropriately

ZGC is designed to be self-adaptive and requires minimal manual configuration. With JDK 27, the most important tuning knob is `-Xmx`: the heap must be large enough to hold the live set and provide headroom to serve allocations while GC performs concurrent work.

A simple starting configuration:

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc -jar application.jar
```

The `-Xms` and `-Xmx` values are examples only. When more consistent latency is needed, JDK 27 documentation mentions considering setting `-Xms` equal to `-Xmx` and `-XX:+AlwaysPreTouch` to shift memory commit/page-in work to startup time. Consider memory footprint before applying this.

Evaluate using these metrics:

- p95/p99 and maximum request latency.
- Duration and frequency of ZGC pauses.
- Concurrent mark/relocate durations and CPU used by GC.
- Allocation rate, live set, committed heap, and allocation stalls.
- Throughput under normal load and peak load.

If pauses are already short but p99 remains high, investigate CPU contention, barrier overhead, I/O, lock contention, and safepoint delays before concluding GC pauses are the cause. If GC cannot keep up with allocations, review heap headroom, live set, and allocation rate.

## Common Mistakes

- **Treating concurrent phases as application stop time:** concurrent phases run in parallel with the application; only pause/safepoint phases stop application threads.
- **Adding concurrent duration into pause time:** these two durations describe two different execution states.
- **Treating a few milliseconds as a hard guarantee:** this is a design goal/characteristic, not an absolute SLA.
- **Thinking larger heaps lengthen pauses proportionally:** ZGC pauses are designed to have low dependence on heap size, though heap and live set still affect cycles, CPU, and memory.
- **Thinking concurrent work is free:** GC still consumes CPU and memory bandwidth, and barriers carry overhead.
- **Assuming every collection has the same list of phases:** young and old collections can have additional or different phases; check generation tags and collection types in logs.
- **Confusing ZGC with G1:** do not use G1 pause targets, region evacuation, or remembered-set tuning to explain or configure ZGC.
- **Using old generational flags:** since JDK 24, ZGC only has generational mode; do not use `-XX:+ZGenerational` or `-XX:-ZGenerational`.
- **Looking only at pause time:** inspect end-to-end latency, safepoints, concurrent CPU, allocation stalls, and throughput.

## Conclusion

Generational ZGC reduces application stop time by performing marking, relocation preparation, and object relocation mostly in concurrent phases. Three common synchronization points are `Pause Mark Start`, `Pause Mark End`, and `Pause Relocate Start`; some collections add phases or repeat marking steps. The pause goal of a few milliseconds and low dependence on heap size are design characteristics, not absolute guarantees for every environment. When evaluating, separate pause time from concurrent time, read both GC phase logs and safepoint logs, and measure end-to-end latency alongside CPU/throughput. G1's pause-time goal and region evacuation concepts do not apply directly to ZGC.

## References

- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — latency goals, concurrent work, pauses independent of heap size, and heap headroom requirements.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — description of `-XX:+UseZGC`, pause levels of a few milliseconds, and throughput trade-offs.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — generational design and barriers supporting concurrent operation.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — default change in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removal of non-generational mode starting in JDK 24.
- [Oracle Java SE 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — reference documentation to distinguish G1's pause and evacuation mechanisms from ZGC.