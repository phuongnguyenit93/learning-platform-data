# Generational Partitioning, Object Lifecycles, and the Role of Concurrent Collection

> **Chapter:** Generational Shenandoah
>
> **Scope:** Java 25 / JDK 25, JEP 521 — Generational Shenandoah has become a **product feature**. This lesson explains the region-based young/old model, lifecycles and promotion, concurrent collection cycles, how to enable the mode, and how to measure effectiveness on real workloads.

## 1. Why Does Shenandoah Need a Generational Mode?

Shenandoah is a concurrent garbage collector aimed at short pause times. Most marking, relocation, and reference-updating work can take place while Java threads continue running. However, traditional Shenandoah treats the heap as a single generation: every cycle must examine the live object set across a wide heap scope.

In many applications, most created objects exist for only a short time:

- DTO objects, request wrappers, iterators, and temporary buffers typically live for only a single request or processing step.
- Cache objects, configuration, long-lived sessions, or shared data can exist much longer.
- A subset of objects that live long enough continue to be referenced across multiple collection cycles.

This is the **generational hypothesis**: most objects die young, while objects that have lived long tend to keep living. By separating objects by age, the collector can collect the young region more frequently without having to scan the entire old region every time.

Generational Shenandoah combines two ideas:

1. **Generational collection:** divides the heap into regions belonging to the young generation and the old generation, exploiting differences in object lifecycles.
2. **Concurrent collection:** continues marking, evacuation, and reference updating concurrently with the application to keep pauses short.

The goal is to increase sustainable throughput, handle allocation spikes better, and use memory more efficiently on suitable workloads. This is a design goal, not a guarantee that every application will run faster.

## 2. Status of Generational Shenandoah in JDK 25

**JEP 521 promotes Generational Shenandoah to a product feature in JDK 25.**

| Version | Status |
| --- | --- |
| JDK 24 | Generational Shenandoah was introduced as experimental under JEP 404. |
| JDK 25 | JEP 521 promotes generational mode to a product feature; no experimental VM options needed. |
| JDK 25 default | Shenandoah still runs single-generation `satb` mode until the application explicitly selects `generational` mode. |

This means:

- No need to add `-XX:+UnlockExperimentalVMOptions` in JDK 25.
- Must enable Shenandoah with `-XX:+UseShenandoahGC`.
- Must select `-XX:ShenandoahGCMode=generational` if you want to use generational mode.
- Do not infer that merely upgrading to JDK 25 automatically switches Shenandoah to generational mode.

**Check the JDK distribution:** Shenandoah is not present in every JDK distribution. Oracle JDK does not package Shenandoah; many OpenJDK builds such as Red Hat build of OpenJDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, or Linux distributions may provide it depending on the build. Verify the exact binary the application will run before configuring it.

## 3. Generational Heap: Young, Old, and Region Cohorts

Shenandoah manages the heap using regions. In generational mode, regions are classified by generation:

- **Young regions:** hold new objects and objects not yet old enough to move to the old generation.
- **Old regions:** hold objects or regions that have survived enough cycles to be considered long-lived.
- **Free regions:** empty regions kept available so allocation, evacuation, and promotion have room to operate.

The lifecycle flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["New object allocated"] --> B["Young regions"]
    B --> C{"Still referenced after young collection?"}
    C -->|No| D["Reclaim region containing dead objects"]
    C -->|Yes| E["Remain in young cohort or get promoted"]
    E --> F["Old regions"]
    F --> G["Old marking and mixed evacuation"]
    G --> H{"Object still reachable?"}
    H -->|No| I["Reclaim region / reclaim memory"]
    H -->|Yes| J["Keep object in old generation"]
~~~

**Region cohort** is a more accurate mental model than imagining Shenandoah has contiguous Eden/Survivor spaces like Serial or Parallel GC. Young and old are sets of regions with distinct roles; age and promotion policies are managed by the collector. Do not mechanically apply parameters like Eden size, `SurvivorRatio`, or `NewRatio` from other collectors to Shenandoah.

### 3.1. Objects That Die Young

A new object is allocated in the young generation. If no references point to it before or during a young collection cycle, the collector can reclaim the region holding that object. Because most temporary objects die early, young collection typically handles substantial garbage with a smaller scope of work than a full-heap collection.

### 3.2. Objects That Survive Multiple Cycles

Objects remaining reachable after multiple young collections can be promoted to the old generation. Promotion helps the collector reduce how often it must process long-lived objects in subsequent young cycles.

Promotion requires space in the old generation to receive live data. If allocation and promotion grow rapidly, the collector must balance young/old capacity and evacuation reserves; insufficient headroom can force the GC to work harder or encounter degenerated collection scenarios.

### 3.3. Not Every Object Is Classified by a Simple Age Counter

Generational Shenandoah manages age and promotion at the region/cohort level alongside internal collector policies. Do not assume every object has an exposed age, a fixed promotion threshold, or a Survivor space like G1. These details belong to the implementation and can change between JDKs.

## 4. Young, Old, and Mixed Collection Cycles

Generational Shenandoah can perform different types of collection work:

| Work Type | Scope | Objective |
| --- | --- | --- |
| **Young collection** | Primarily young regions | Reclaim objects that died young and process surviving objects in the young generation. |
| **Old marking / old collection work** | Old generation | Identify reachable objects and find old regions eligible for reclamation. |
| **Mixed collection** | Young regions plus a selected set of old regions | Reclaim young garbage and part of old garbage in the same evacuation pass. |

An old-generation marking effort can run concurrently with the application. After identifying old regions with high garbage, the collector selects certain regions as candidates for subsequent mixed evacuations. Young collections can continue occurring while old-generation work is underway; the collector coordinates tasks so it does not have to pause the application for the entire process.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant Young as Young GC
    participant Old as Old-generation work
    participant Mixed as Mixed evacuation
    App->>Young: Allocation causes young regions to need collection
    Young-->>App: Collect young, promote survivors
    App->>Old: Application continues running
    Old-->>App: Concurrent marking old regions
    Old->>Mixed: Select reclaimable old regions
    App->>Young: Young collection can still be triggered
    Mixed-->>App: Evacuate young and selected old regions
    Mixed-->>Old: Finish processing mixed candidates
    Old-->>App: Continue old-generation cycle
~~~

Young collections usually have less live data and can complete with less work. Mixed collections may take longer because they process additional old regions. Both still have brief stop-the-world phases to process roots or transition states; most marking/evacuation work continues running concurrently.

**Concurrent does not mean zero pauses.** Shenandoah reduces the amount of work required during a pause, but root scanning, final marking, phase start/end, or degenerated conditions can still produce pauses. Measure actual pauses and application tail latency.

## 5. Role of Write Barriers and Card Tables

A generational collector must handle a critical scenario: an object in the old generation can hold a reference to a new object in the young generation.

For example:

~~~java
final class SessionCache {
    private UserRequest latestRequest; // Long-lived SessionCache
}

final class UserRequest {
    byte[] temporaryPayload; // New object, may die early
}
~~~

If collecting only the young generation, the collector must still know which old objects point to young objects. If that reference is ignored, a live object could be mistakenly treated as garbage.

Generational Shenandoah uses card marking to track old regions that may contain references to young:

1. The application writes a reference into a field.
2. The write barrier marks the corresponding card in the old generation.
3. When collecting young, the collector scans the relevant cards to find old-to-young references.
4. Discovered references are treated as part of the root set for the young collection.

~~~mermaid
flowchart LR
    A["Old object"] -->|field reference| B["Young object"]
    A --> C["Old-generation card"]
    C --> D["Write barrier marks dirty"]
    D --> E["Young collection scans relevant cards"]
    E --> B
~~~

In generational mode, barriers serve multiple invariants simultaneously:

- Load-reference barriers support reading accurate references while objects are concurrently evacuated.
- SATB pre-write barriers support concurrent marking.
- Card post-write barriers track old-to-young references for young collections.

Card tables and write barriers add work to the application's execution path. This is part of the cost of generational collection; the benefit from frequent young collections must outweigh barrier overhead and bookkeeping work.

## 6. Enabling Generational Shenandoah on JDK 25

On a JDK build with Shenandoah support, launch the application as follows:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms4g \
  -Xmx4g \
  -Xlog:gc*=info:file=gc.log:time,uptime,level,tags \
  -jar application.jar
~~~

Meaning:

| Option | Effect |
| --- | --- |
| `-XX:+UseShenandoahGC` | Selects Shenandoah GC. |
| `-XX:ShenandoahGCMode=generational` | Enables generational mode. |
| `-Xms4g` | Illustrative initial heap size. |
| `-Xmx4g` | Illustrative maximum heap size. |
| `-Xlog:gc*=info:file=gc.log:time,uptime,level,tags` | Writes unified GC logs to a file for analysis. |

`4g` is only an illustrative value; size the heap based on live set, allocation rate, container limits, and headroom for concurrent evacuation. Do not assume every application needs initial heap equal to maximum heap.

### 6.1. Checking Collector Availability in the JDK

You can try starting a short-lived JVM:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc+init=info -version
~~~

If the build lacks Shenandoah, the JVM will report an unrecognized collector or option. If the collector initializes, the `gc+init` log confirms initialization details at startup; `-version` is only a quick check and does not replace verifying GC logs on a real workload. Check the JDK vendor, build, and platform before adding options to a service.

### 6.2. Do Not Carry Old Experimental Flags from JDK 24 to JDK 25

In JDK 24, generational mode was experimental and required:

~~~text
-XX:+UnlockExperimentalVMOptions
~~~

In JDK 25, JEP 521 made this mode a product feature. A JDK 25 configuration only needs the two Shenandoah flags in section 6; do not include the old unlock flag in current deployment documentation.

### 6.3. Heuristics in Generational Mode

Shenandoah uses the `adaptive` heuristic by default to adjust when GC starts and how much work to process. In JDK 25's generational mode, `adaptive` is the supported heuristic; do not apply `static` or `compact` from other modes and assume they take effect.

## 7. Reading GC Logs to Confirm Generational Activity

Use unified logging:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc*=info:file=gc.log:time,uptime,level,tags \
  -jar application.jar
~~~

In the log, look for information about:

- Shenandoah initialization and the active mode.
- Young collections and pause durations.
- Old-generation marking/concurrent work.
- Mixed collections and number of regions processed.
- Promotion, evacuation, heap occupancy, and available free capacity.
- Degenerated or Full GC if the collector cannot finish concurrent work as planned.

Some JDK builds/vendors may change phase name details or log formatting. Inspect actual logs from the exact JDK 25 build; do not rely on a specific log string in production scripts.

### Example of Reading a Cycle

~~~text
[info][gc] GC(12) Pause Young ...
[info][gc] GC(13) Concurrent Mark ...
[info][gc] GC(14) Pause Mixed ...
~~~

This is an illustrative event-name sketch, not a verbatim log excerpt guaranteed to appear identically on every build. What matters is recognizing that young work, old marking, and mixed evacuation can interleave while the application continues processing requests.

### Distinguishing Pauses from Concurrent Duration

Do not add concurrent mark/evacuation durations into total stop-the-world pause time. Concurrent work runs in parallel with the application; it consumes CPU and can compete for resources, but it does not mean the entire application is stopped during that interval.

When evaluating latency, analyze separately:

- Total pause time.
- Longest pause and pause percentiles.
- Concurrent work duration.
- CPU consumed by GC workers.
- Application throughput and request latency in the same time window.

## 8. When Is Generational Mode Beneficial?

Generational Shenandoah is worth trying when the workload has a clear object age distribution:

- Many requests create DTOs, collections, serializer buffers, and temporary objects.
- High allocation rate where most objects die after one or a few cycles.
- A relatively stable set of long-lived objects such as caches or metadata.
- The application needs short pauses and has enough CPU/headroom for concurrent GC.

In this case, young collections can reclaim large amounts of dead young objects without scanning the entire old generation every time. The old generation is marked and collected on its own cadence; mixed evacuation reclaims part of the old regions when beneficial.

### When Benefits May Be Low

- Most objects live long, forcing young collections to relocate many survivors.
- Low allocation rate, creating no pressure for frequent young collections.
- The application is CPU-constrained; concurrent GC competes for CPU with worker threads.
- The heap is too tight against the live set, lacking free regions for evacuation and promotion.
- Card marking/barrier overhead is high relative to the garbage reclaimed.

Do not select a collector based solely on the "generational" label. Measure on a representative workload and compare against the current collector.

## 9. Designing a Fair Benchmark

To evaluate JEP 521 in a service:

1. Choose a single JDK 25 vendor/build that includes Shenandoah.
2. Keep the application, data, heap configuration, and environment identical.
3. Run a baseline with Shenandoah single-generation mode.
4. Rerun with `-XX:ShenandoahGCMode=generational`.
5. Warm up the application and perform multiple runs of equal duration.
6. Record GC logs, CPU utilization, heap occupancy, allocation rate, throughput, and latency percentiles.
7. Compare medians and tail behavior, not just a single best run.

### Metrics Table to Collect

| Metric | What to Know |
| --- | --- |
| Throughput | Requests/transactions per second. |
| p50 / p95 / p99 / p99.9 latency | Typical latency and tail latency. |
| Pause time | Total pause, max pause, and pause distribution. |
| Concurrent GC CPU | CPU used by GC while the application runs. |
| Allocation rate | Bytes allocated per second. |
| Promotion rate | Amount of objects/regions moved to the old generation. |
| Live set / heap occupancy | Actual live data and headroom. |
| Degenerated / Full GC | Sign that the collector is falling behind or facing memory pressure. |
| Process RSS | Impact on footprint at the OS/container level. |

### Do Not Compare by Pause Time Alone

A collector may reduce pauses while using more concurrent CPU, reducing throughput or increasing tail latency due to resource contention. Conversely, small pauses do not guarantee the application will have no latency spikes due to network, locks, scheduling, and other causes.

## 10. Adjusting Heap and Headroom

Shenandoah performs evacuation concurrently while the application continues allocating. The collector needs enough free regions to:

- Move surviving objects out of regions being collected.
- Receive objects promoted from young to old.
- Maintain space for the application to continue allocating while GC runs.

If the heap is too small relative to live set and allocation pressure, GC may fail to keep up with the allocation rate. This risks evacuation failures, degenerated collections, or Full GCs; these events can significantly increase pauses.

Practical adjustment steps:

1. Measure the live set after GC cycles and the allocation rate at peak load.
2. Set `-Xmx` large enough to provide headroom for concurrent work.
3. Observe promotion rate and old-generation occupancy.
4. If mixed collections do not reclaim enough old regions, inspect live set, promotion, and fragmentation.
5. Rerun the exact same workload after each change; do not increase the heap and switch collectors at the same time if you want to know which change made the difference.

Do not copy a full set of G1 or ZGC tuning flags over to Shenandoah. Generational Shenandoah has its own region, promotion, evacuation reserve, and heuristic policies.

## 11. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Generational Shenandoah is still experimental in JDK 25 | JEP 521 promoted the mode to a product feature in JDK 25. |
| Must use `-XX:+UnlockExperimentalVMOptions` in JDK 25 | Not needed; this flag only belonged to old JDK 24 experimental guides. |
| JDK 25 enables generational mode automatically | No; single-generation `satb` mode remains the JDK 25 default. |
| Shenandoah is present in every JDK vendor | No; you must use a build that packages Shenandoah. Oracle JDK does not ship this collector. |
| Shenandoah's young/old is identical to G1's Eden/Survivor | Shenandoah uses region cohorts and its own promotion policies; do not mechanically apply G1 layout/flags. |
| Concurrent GC has no stop-the-world pauses | Short pauses still occur in phases needing synchronization/root processing, and long pauses can occur in degenerated scenarios. |
| Generational is always faster than single-generation | Results depend on allocation profile, live set, CPU, heap, and write-barrier costs. |
| `static`/`compact` heuristics can be enabled like in other modes | JDK 25 generational mode only supports the `adaptive` heuristic. |

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| JVM reports unrecognized `UseShenandoahGC` | JDK build does not package Shenandoah | Verify vendor/build or use a distribution that includes Shenandoah. |
| Generational mode is not enabled | Missing `-XX:ShenandoahGCMode=generational` or option not passed to actual JVM | Check command line, startup logs, and container/service configuration. |
| JVM rejects `UnlockExperimentalVMOptions` in old script | Script carries experimental config from JDK 24 or an unnecessary option | Remove unlock flag from JDK 25 config; keep only product feature flags. |
| Continuous young GCs | High young allocation pressure or small young capacity relative to load | Measure allocation rate, promotion, and heap headroom; benchmark with real workload. |
| Old occupancy rises continuously | Large live set, high promotion, or old reclamation falling behind | Check object retention, old marking/mixed work, and live set. |
| Abnormal pause increases | Root processing, evacuation failure, degenerated/Full GC, or resource-contending workload | Read phase logs, heap headroom, and CPU; identify exact cause before tuning. |
| Throughput drops despite low pauses | Concurrent GC and write barriers consume additional CPU | Measure GC worker CPU, allocation rate, and throughput; compare against baseline. |
| Mixed collections drag on | Selected old regions contain high live data or evacuation reserve is tight | Inspect live/garbage ratio, promotion, and headroom; do not just blindly increase GC workers. |
| No young/old seen in logs | Insufficient log level/tags or running single-generation mode | Confirm mode and use appropriate unified GC logging. |

## 13. Practical Exercises

### Exercise A — Verify the Mode

Choose a JDK 25 build with Shenandoah, launch a test application with `-XX:+UseShenandoahGC` and `-XX:ShenandoahGCMode=generational`.

**Pass criteria:** confirm the exact JDK vendor/build and GC logs show Shenandoah selected in generational mode.

### Exercise B — Create a Short-Lived Object Workload

Create an endpoint or program that generates many DTOs, collections, and temporary buffers; retain a small cache containing long-lived objects.

**Pass criteria:** describe the difference between objects dying young and objects surviving across multiple cycles.

### Exercise C — Compare the Two Modes

Run the same workload once with `satb` mode and once with `generational` mode, keeping heap, CPU quota, and input data constant.

**Pass criteria:** report throughput, p99 latency, pause distribution, concurrent CPU, allocation, and promotion; explain the observed trade-offs.

### Exercise D — Read Young/Old/Mixed Activity

Collect GC logs and locate young collection, old marking, and mixed evacuation phases.

**Pass criteria:** distinguish pause time from concurrent duration and state which part of the heap the collector processed.

### Exercise E — Investigate Old Generation Pressure

Increase the proportion of long-lived objects or retain references in a cache, then observe old occupancy and promotion.

**Pass criteria:** determine whether old growth comes from the true live set, unintended retention, or allocation/promotion pressure.

## 14. Pre-Deployment Checklist

- [ ] JDK 25 vendor/build supports Shenandoah.
- [ ] Generational mode is explicitly enabled with `-XX:ShenandoahGCMode=generational`.
- [ ] No remaining `-XX:+UnlockExperimentalVMOptions` flag from JDK 24 guides.
- [ ] Understood that JDK 25's default mode remains single-generation `satb`.
- [ ] Active heuristic is `adaptive`.
- [ ] GC logging is enabled at a level sufficient to observe young/old/mixed work.
- [ ] Heap has headroom for concurrent evacuation and promotion.
- [ ] Benchmarks use identical workload, heap, CPU quota, and runtime build.
- [ ] Measured throughput, latency percentiles, pauses, concurrent CPU, allocation, and promotion.
- [ ] Checked for degenerated/Full GCs and evacuation failures.
- [ ] Checked RSS/container memory and operational limits.
- [ ] Rollback plan exists to revert to the previous collector/mode if production results miss targets.

## 15. References

1. [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promotes generational mode to a product feature in JDK 25.
2. [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): experimental implementation history in JDK 24.
3. [OpenJDK — Shenandoah GC Wiki](https://wiki.openjdk.org/display/shenandoah/Main): collector characteristics, modes, performance, diagnostics, and vendor availability.
4. [Red Hat build of OpenJDK 25 — New Features](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): generational mode in JDK 25 and enabling flags.
5. [Eclipse Temurin 25 — Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_eclipse_temurin_25/openjdk25-features): Generational Shenandoah details in the Temurin 25 distribution.
6. [OpenJDK JDK 25 — java command options](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/man/java.md): `-XX:+UseShenandoahGC`, `-XX:ShenandoahGCMode`, and `-XX:ShenandoahGCHeuristics`.
7. [Oracle Java 25 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): generational hypothesis and general object lifecycles in HotSpot.

**Remember:** Generational Shenandoah in JDK 25 is a product feature, yet remains an explicitly enabled mode on a JDK build with Shenandoah support. Young collections exploit the fact that objects typically die young; old marking and mixed evacuation handle long-lived data regionally, while most GC work occurs concurrently with the application. Choose this mode only after measuring on real workloads and monitoring pauses, concurrent CPU, promotion, and heap headroom.
