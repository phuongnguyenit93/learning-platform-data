# Concurrent Processing Phases and Application Impact

Generational ZGC divides the heap into two generations: **young generation** for newly created objects and **old generation** for longer-lived objects. The collector can collect the young generation frequently, while the old generation is handled at a less frequent cadence. This organization takes advantage of the fact that most objects in many applications have short lifetimes.

ZGC performs most object marking and relocation work concurrently with the application. The application continues running during many GC phases, though it must share CPU and memory bandwidth with the collector; certain synchronization points still introduce short stop-the-world pauses. Therefore, "concurrent" does not mean GC has zero impact on the application.

## 1. Collection Cycle at a High Level

A collection cycle can be understood through the following main tasks:

1. **Mark start:** The JVM briefly synchronizes with application threads and records the root state needed to begin marking.
2. **Concurrent marking:** GC traverses the reachable object graph to identify live objects while application threads continue running.
3. **Mark end and reference processing:** The JVM finalizes mark information, processes special reference types, and determines reclaimable memory regions.
4. **Relocation set selection:** The collector selects regions containing live objects to relocate in order to reclaim memory effectively.
5. **Relocation start:** The JVM performs a brief synchronization to prepare for moving objects.
6. **Concurrent relocation:** GC moves surviving objects to new locations while the application can still run.
7. **Old region reclamation:** Once references are handled appropriately, old memory regions are returned to the allocation pool.

This is a conceptual model to understand the workflow. Phase names, phase counts, and how they are grouped in GC logs may vary by JDK version, collection type (young or old), and heap state.

## 2. Marking: Identifying Live Objects

Marking determines which objects remain reachable from GC roots, such as thread stacks, static fields, and JVM-managed root references. Objects that are no longer reachable can be reclaimed when their containing regions are processed.

In Generational ZGC, marking is performed separately according to generational needs. Young collections focus on objects in the young generation; old collections handle the old generation. Separating generations helps the collector avoid scanning the entire heap for every short cycle.

Most marking happens concurrently. Application threads can still create objects and mutate references while GC traverses the heap. ZGC uses barriers and reference metadata to maintain correctness during this process; the collector does not simply scan a static heap assuming the application makes no changes.

Short pause points at the start or end of the marking phase allow the JVM to synchronize necessary state. Actual pause duration depends on root count, thread count, heap structure, and workload; you should not assume all pauses have the same length.

## 3. Reference Processing

Java has special reference types such as `SoftReference`, `WeakReference`, and `PhantomReference`. Processing them must follow Java semantics and can add work for the collector.

Generational ZGC handles these references as part of a GC cycle. Some work can run concurrently, though steps requiring synchronization with marking state can still contribute to pauses. Applications that create excessive special references or use them as an unbounded cache management mechanism can increase GC overhead.

Do not use `System.gc()` to precisely control when references are processed. It is only a hint to the JVM and does not replace clear object lifecycle design.

## 4. Relocation Set: Selecting Regions to Move

After knowing which objects are alive, ZGC selects suitable memory regions to relocate. Regions with a high ratio of dead objects can often yield substantial free space by moving the remaining live objects elsewhere.

The relocation set is the group of regions selected for a relocation cycle. Selection balances the amount of reclaimable memory, the number of objects to move, CPU cost, and application allocation pressure.

Not every live object needs to be moved in every cycle. The collector can leave some regions untouched if moving cost is unfavorable or the region is not part of the selected set.

## 5. Concurrent Relocation: Moving Objects While the Application Keeps Running

During the relocation phase, ZGC moves surviving objects from selected regions to new regions. The application can still access objects while relocation is underway; load barriers detect and handle references that need updating when an application thread reads a reference.

The process can be pictured as follows:

```text
Application thread reads reference
             |
             v
       Load barrier
             |
      Check reference state
             |
       +-----+-----+
       |           |
  Reference     Reference
  still valid   needs remap/fix
       |           |
       v           v
     Use object at current location
```

Barriers are part of application execution overhead. They enable GC and application threads to coordinate safely, though reading/writing references can incur extra work compared to having no concurrent GC.

When relocation finishes and old references are no longer needed, the old regions can be reclaimed and returned to the allocation pool. Detailed reference updating is an internal ZGC mechanism; applications do not manually fix references or hold raw object addresses.

## 6. How Generational ZGC Handles Young and Old Generations

The young generation receives most newly created objects. Many objects die early, so young collections can run frequently and process a relatively small portion of the heap.

Objects surviving multiple young collection cycles can be promoted to the old generation. Old collections occur less frequently and process long-lived objects. When references from old objects to young objects need tracking, the collector maintains information via appropriate write barriers/metadata so young collections do not miss reachable objects.

| Activity | Young generation | Old generation |
|---|---|---|
| Goal | Collect newly created objects, mostly short-lived | Collect longer-lived objects |
| Collection cadence | More frequent | Less frequent |
| Scope of work | Focused on young objects and cross-generation reference info | Focused on old objects |
| Typical effect | Helps quickly reclaim newly allocated regions | Controls growth of the long-lived object set |

Generational separation does not guarantee every young collection is cheap or every old collection is rare. If the application retains many newly created objects, has heavy cross-generation references, or the old generation grows rapidly, the collector still has substantial work to process.

## 7. Barriers and the Cost Paid by the Application

Concurrent GC needs to coordinate with application threads. Generational ZGC uses barriers to maintain reference information and handle objects during marking/relocation.

- **Load barriers:** executed when the application reads a reference; they help detect references needing handling, such as references to relocated objects.
- **Store barriers:** executed when the application writes a reference; they help the collector track required changes, including cross-generation reference info.
- **Metadata and remembered information:** help the collector know which regions or objects need inspection when collecting a single generation.

Barriers are typically optimized for small per-operation cost, yet aggregate cost can be noticeable in workloads with high reference read/write density. Applications also share CPU, caches, and memory bandwidth with GC threads.

Thus, Generational ZGC can reduce pauses without guaranteeing higher throughput for every workload. Evaluate both latency and total resource consumption.

## 8. Stop-the-World Pauses That Still Exist

Generational ZGC is a concurrent collector, yet it still has phases requiring short application-thread stops for synchronization. Pauses are typically related to starting/finishing marking or preparing relocation.

Key characteristics:

- Most of marking and relocation time can run concurrently with the application.
- Pauses do not disappear completely; thread count, root set, heap state, and synchronization work affect pause duration.
- Concurrent work can reduce stop times while still consuming CPU as the application runs.
- If the system lacks CPU or GC cannot keep up with allocation rate, the application can hit allocation stalls even with short pauses.

Do not evaluate ZGC by a single "max pause" figure. Also examine allocation stalls, throughput, CPU, heap occupancy, and end-to-end request latency.

## 9. Allocation Stalls and Memory Pressure

Applications allocate objects continuously. If the allocation rate exceeds the rate at which memory regions are reclaimed and replenished, the JVM may have to wait for GC to free sufficient space before continuing allocation. This wait time is called an allocation stall.

An allocation stall is not the same as a stop-the-world pause. It can occur while the collector is running concurrently yet has not supplied enough memory regions for current allocation demand.

Common causes:

- Heap is too small relative to live set and allocation rate.
- Creating temporary objects at a very high rate.
- GC threads are starved of CPU because the application or other processes consume most CPU.
- Old generation grows rapidly because objects remain referenced longer than expected.
- Workload has large allocation peaks without sufficient heap or headroom configuration.

When allocation stalls occur, review heap sizing, allocation rate, live set, CPU headroom, and object lifetimes. Increasing GC thread count or lowering pause targets alone will not necessarily fix the root cause.

## 10. Impact on Latency and Throughput

| Component | Potential positive impact | Cost or limitation |
|---|---|---|
| Concurrent marking | Reduces work done during pauses | Uses CPU and memory bandwidth while the application runs |
| Young collection | Reclaims early-dying objects frequently | High-allocation workloads still require continuous allocation and barrier handling |
| Concurrent relocation | Reduces stop times from moving objects | Load barriers and object movement consume resources |
| Short pauses | Supports latency-sensitive workloads | Pauses still exist and are not a hard guarantee for every situation |
| Old generation collection | Controls the long-lived object set | Large live sets can increase marking/relocation work |

ZGC is often suitable when low GC latency is a priority, especially with large heaps or pause-sensitive applications. If maximum throughput is prioritized and the application can tolerate longer pauses, benchmark against other collectors on the real workload instead of assuming ZGC is always better.

## 11. Tracking Phases with Unified GC Logging

Java 21 uses unified logging to record GC information. Logging can be enabled at startup:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx4g -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

The `gc` and `safepoint` tags help observe GC cycles, phases, and pause times. Depending on needs, log verbosity can be raised when investigating in a test environment; avoid leaving overly verbose logging enabled in production without evaluating I/O cost and log volume.

When reading logs, look for:

- Which collection type is running: young or old.
- Duration of concurrent phases and pauses.
- Pre/post-collection heap occupancy and reclaimed memory volume.
- Signs of allocation stalls or GC continuously failing to keep up with allocation.
- CPU and application latency changes over the same time window.

Do not directly compare phase names or numbers across different JDKs without cross-checking the log format and implementation of each version.

## 12. Measuring with Java Flight Recorder and Real Workloads

Java Flight Recorder (JFR) can supplement data on GC, allocation, and application behavior. A recording can be started when launching the application:

```bash
java -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true -XX:+UseZGC -XX:+ZGenerational -jar app.jar
```

Analyze the recording alongside GC logs to answer questions:

- Are allocation rate and live set stable?
- At what cadence do young collections run and how much do they reclaim?
- Is the old generation growing continuously?
- Is there enough CPU headroom for concurrent GC?
- Does p95/p99 latency shift while GC runs?
- Are there significant allocation stalls or allocation wait times?

Benchmarks should use data and concurrency close to production. A small microbenchmark does not represent workloads with large heaps, many threads, warm caches, and many long-lived objects.

## 13. Configuration by JDK Version

Generational ZGC was introduced in JDK 21 via JEP 439. On JDK 21, generational mode must be explicitly enabled:

```bash
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
```

Newer JDKs changed the default: JDK 23 made Generational ZGC the default mode for ZGC (JEP 474), and JDK 24 removed the non-generational mode (JEP 490). Thus, when running newer JDKs, do not copy old configurations to disable generational mode or rely on removed non-generational mode options.

Always check documentation for the exact deployed JDK. `--release 21` during compilation only sets the target language/API level; it does not determine the runtime collector or JVM defaults.

## 14. Operational Principles

1. Identify whether the primary goal is latency, throughput, or CPU cost before choosing a collector.
2. Measure allocation rate, live set, and heap headroom with a representative workload.
3. Enable GC logging in a controlled manner and distinguish pauses from concurrent phases.
4. Monitor allocation stalls; short pauses do not guarantee the application will not wait to allocate.
5. Keep CPU headroom for GC threads so concurrent work keeps pace with allocation speed.
6. Evaluate both young and old collections, especially when the old generation grows continuously.
7. Re-benchmark after changing heap size, concurrency, JDK, or GC settings.
8. Use Generational ZGC configuration matching the runtime; avoid non-generational options removed in newer JDKs.

## 15. Compiling and Running with Java 21

Generational ZGC is a feature introduced in Java 21. The example below enables generational ZGC on JDK 21:

```bash
javac --release 21 -d out src/ZgcWorkload.java
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx4g -Xlog:gc*,safepoint -cp out ZgcWorkload
```

`--enable-preview` is not required. When running on JDK 23 or later, verify defaults and options against the corresponding runtime documentation; do not assume JDK 21 configuration must remain unchanged.

## 16. References

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [Oracle — Z Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector.html)
- [Oracle — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html)
- [Java SE 21 — Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework)
