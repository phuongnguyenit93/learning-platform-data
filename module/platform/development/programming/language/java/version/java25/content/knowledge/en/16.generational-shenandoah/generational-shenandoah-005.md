# Reading GC Logs to Evaluate Latency, Allocation Rate, and Heap Pressure

## 1. Goal: Read Logs to Understand What Pressure the Application Faces

**Generational Shenandoah** is the generational garbage collection mode of Shenandoah GC, finalized in **JDK 25 via JEP 521**. It leverages the hypothesis that most objects have short lifetimes: collecting Young more frequently and processing Old less frequently, while keeping most GC work concurrent with the application.

In the **JAVA_VERSION_JAVA25** module, this lesson guides reading logs to answer three operational questions:

1. **Latency:** How long is the application actually paused due to GC? Is there latency caused by pacing or concurrent work that pause logs do not show?
2. **Allocation rate:** How fast is the application creating objects? Is the collector keeping up with that rate?
3. **Heap pressure:** Do Young/Old still have enough free regions to absorb allocations and object relocation? Is the live set growing steadily or is the heap merely fluctuating with load?

A single log line is rarely enough to draw a conclusion. Read across time series, combining GC logs with application latency/throughput, allocation metrics, and the environment's CPU/memory limits.

**Java 25 scope to remember:**

- JEP 521 makes Generational Shenandoah a **final** feature in JDK 25; no preview options or experimental VM option unlocks are needed to enable this mode.
- Generational mode is **not yet the default** in JDK 25. You must specify the `ShenandoahGCMode` option as `generational`; the default mode remains single-generation SATB.
- Only certain JDK distributions include Shenandoah. Verify the exact runtime/vendor before using it; do not assume every JDK includes this collector.

## 2. Enabling Generational Shenandoah and Logging with Unified Logging

Example running a JAR application on HotSpot JDK 25:

```bash
java \
  -Xms4g \
  -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-Xlog:gc*=info,gc+ergo=debug,gc+stats=info:file=shenandoah-gc.log:time,uptime,level,tags:filecount=5,filesize=20M' \
  -jar app.jar
```

Option meanings:

| Option | Purpose |
|---|---|
| -XX:+UseShenandoahGC | Selects Shenandoah GC |
| -XX:ShenandoahGCMode=generational | Enables Young/Old generations in JDK 25 |
| -Xms4g -Xmx4g | Sets initial heap and maximum heap limit equal in the example to reduce variance from heap shrinking/expanding |
| -Xlog:gc*=info | Records GC events, phases, heap, and related info |
| -Xlog:gc+ergo=debug | Records heuristic decisions and cycle trigger reasons |
| -Xlog:gc+stats=info | Records cycle statistics, phase timings, evacuation, and allocation pacing |
| filecount=5,filesize=20M | Rotates logs, preventing unbounded file growth |

Setting `-Xms` equal to `-Xmx` is an experimental setup for easier comparison, not a mandatory rule for every production workload. If optimizing footprint or running in memory-constrained container environments, benchmark different heap configurations.

### Verifying Runtime Supports Shenandoah

Run:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc -version
```

In the startup log, check that the JVM confirms Shenandoah is in use. If it reports an invalid option or unavailable collector, inspect the JDK vendor/build and platform. Do not add old experimental options just to make a command run on a JDK that does not support the final mode.

## 3. Identifying the Parts of a Log Line

HotSpot Unified Logging follows a general structure:

```text
[uptime][level][tags] message content
```

Illustrative example:

```text
[12.345s][info][gc,start] GC(42) Pause Init Mark
[12.346s][info][gc,phases] GC(42) Pause Init Mark 0.8ms
[12.347s][info][gc] GC(42) Concurrent marking ...
```

| Component | Meaning |
|---|---|
| 12.345s | Time since JVM startup |
| info | Log level |
| gc,start, gc,phases, gc,heap | Tag group indicating information category |
| GC(42) | ID of the GC cycle/event |
| Pause ... | Stop-the-world phase pausing the application |
| Concurrent ... | Phase where the collector runs concurrently with application threads |

Phase names and formatting details can change across JDK builds. When reading logs, prioritize phase meaning and actual durations rather than relying on regex against a fixed string.

**First rule:** distinguish **Pause** duration from **Concurrent** duration. Total cycle duration can span tens or hundreds of milliseconds, while application threads are only stopped during their respective pauses. Concurrent phases still consume CPU and memory bandwidth and can affect throughput/latency.

## 4. How Generational Shenandoah Organizes Young and Old Cycles

Generational mode divides the heap into **Young generation** and **Old generation**:

- New objects are allocated primarily into Young.
- Objects surviving cycles can be promoted to Old.
- Young collections focus on reclaiming new objects, running more frequently.
- Old collections process long-lived objects and can run alongside Young cycles.
- Whole-heap operations or Full GCs occur when needed.

```mermaid
flowchart TD
    A["New object allocated"] --> B["Young generation"]
    B --> C{"Object still alive after GC?"}
    C -->|"No"| D["Reclaim memory"]
    C -->|"Yes"| E["Survive / aging"]
    E --> F["Promote to Old"]
    F --> G["Old generation"]
    G --> H["Old collection when needed"]
    H --> I["Reclaim long-lived dead objects"]
```

When reading logs:

- Many Young cycles are normal behavior if the application creates many short-lived objects.
- Fewer Old collections than Young collections is expected, but verify whether Old usage stays under control.
- A Young cycle can preempt old marking to handle Young demand. A message like `Preempting old generation mark to allow Young GC` by itself does not mean a GC failure.
- If Old usage grows continuously, old marking is frequently interrupted, and allocation failures/degenerated/full GCs eventually appear, investigate whether the collector is failing to keep up with live-set growth or allocation pressure.

Do not apply G1 log interpretation verbatim to Shenandoah. Shenandoah has its own phases, generations, and heuristics.

## 5. Reading Pause Times to Evaluate GC-Induced Latency

Common pauses in a Shenandoah cycle include:

- Pause Init Mark
- Pause Final Mark
- Pause Init Update Refs
- Pause Final Update Refs
- Degenerated or Full GC pauses when the collector must fall back to a stop-the-world path.

These are the points where application threads can be stopped. To evaluate latency:

1. Sum total pause duration within the observation window.
2. Check pause count and duration distribution, especially p95/p99/max.
3. Find abnormal pauses coinciding with request latency spikes.
4. Identify which phase and which generation produced the pause.
5. Compare against the same workload across other runs.

Illustrative example:

```text
Pause Init Mark        0.8 ms
Pause Final Mark       1.4 ms
Pause Init Update Refs 0.1 ms
Pause Final Update Refs 0.5 ms

Total pause in cycle: 2.8 ms
```

These values are examples only, not Shenandoah guarantees.

**Do not use pause time as a proxy for overall request latency.** Requests can be delayed by pacing, CPU contention, network, locks, scheduler, or concurrent GC work even when pauses are very short.

### Pause Time Is Not Service p99

| Metric | Question Answered |
|---|---|
| GC pause p99 | 99% of GC pauses are shorter than or equal to what duration |
| Request latency p99 | 99% of requests complete within how long |
| GC concurrent cycle duration | How long the collector needs to finish background work |
| End-to-end latency | How long the user actually waits |

Align charts on the same time axis or correlate using uptime/timestamps. Do not compare pause p99 with request p99 as if they were the same metric.

## 6. Is a Long Concurrent Phase Always a Problem?

Shenandoah performs most marking, evacuation, and reference updates concurrently with the application. Therefore, a cycle can span a relatively long duration while pauses remain low.

Phases to observe:

| Phase | Work | Signs to Watch |
|---|---|---|
| Concurrent marking | Finds live objects | Lengthens when live set is large or object graph is complex |
| Concurrent evacuation | Moves live objects out of the collection set | Consumes CPU/bandwidth; can compete with application |
| Concurrent update references | Updates references pointing to new object locations | Depends on number of objects/references to process |
| Concurrent cleanup | Reclaims emptied regions | Minimal pauses, but monitor reclamation progress |

A long concurrent phase does not automatically indicate an error. Also check:

- Does the phase finish before free space runs out?
- Are GC cycles running back-to-back with virtually no idle gap?
- Is allocation pacing increasing?
- Do Degenerated/Full GCs appear?
- Does application throughput drop as concurrent work increases?

If the collector completes background work on time and application latency still meets SLOs, a long concurrent cycle can be acceptable.

## 7. Reading Heap Occupancy: Used, Committed, and Maximum

When reading heap logs, distinguish:

- **Used:** capacity currently occupied by objects/regions.
- **Committed:** heap capacity the JVM has committed and can use.
- **Maximum (Xmx):** maximum heap limit.
- **Free:** remaining capacity available for allocation within the current heap/regions.

Do not equate committed with used or Xmx. The heap may have many committed regions that are currently empty; conversely, high used does not necessarily mean a memory leak.

### Example Reading Before/After

```text
Heap before GC: 3.2 GB
Heap after GC:  2.1 GB
Committed:      4.0 GB
Maximum:        4.0 GB
```

Interpretation: at the recorded point, roughly 1.1 GB of usage was freed or became reusable capacity as reported by the collector. The remaining 2.1 GB may consist of live data and usage/waste accounted for in the heap by the collector. This is not yet proof of a leak.

**Note for Shenandoah:** heap usage can grow during concurrent marking/evacuation because the application continues allocating. Comparing before/after across different points must account for both ongoing GC work and allocations happening within that same interval.

## 8. Evaluating Young and Old Pressure Separately

Generational mode lets you examine the two parts of the heap by object lifecycle:

### Young Generation

Monitor:

- Young collection frequency.
- Young usage before/after collection.
- Surviving object count and promotion.
- Interval between Young cycles.
- Free space status and pacing as workload grows.

If Young collections happen frequently yet most objects are reclaimed, the application likely has a high allocation rate with short object lifetimes. This is not automatically bad; check pacing and throughput.

### Old Generation

Monitor:

- Old usage after old marking/collections.
- Old live data trend across multiple cycles.
- Number of old cycles preempted/cancelled.
- Promotion from Young to Old.
- Allocation failures or Full GCs tied to insufficient space for promotion/evacuation.

An Old generation growing steadily over many cycles can result from caches, sessions, queues, or business data held longer. Compare after completed old cycles rather than reading a single snapshot mid-concurrent marking.

## 9. Allocation Rate: Measure Gross Allocation, Do Not Infer from Heap Delta

**Allocation rate** is the volume of object bytes an application allocates per unit of time, typically expressed in MB/s or GB/s.

Formula:

\[
\text{Allocation rate} =
\frac{\text{Bytes allocated in measurement window}}
{\text{Duration of measurement window}}
\]

Hypothetical example: the application allocates 1.5 GB in 30 seconds:

\[
1.5 \text{ GB} / 30 \text{ s} = 51.2 \text{ MB/s}
\]

(Using the conversion 1 GB = 1024 MB.)

### Why Cannot Heap Delta Serve as Exact Allocation Rate?

Suppose heap usage increases from 1.8 GB to 2.2 GB over 10 seconds. The net difference is 0.4 GB, yet during those 10 seconds:

- The application might allocate 2 GB of objects.
- GC might concurrently reclaim 1.6 GB of objects.
- Net heap usage rises by only 0.4 GB.

Therefore:

\[
\text{Gross allocation} \ne \text{Heap usage}_{t2} - \text{Heap usage}_{t1}
\]

GC logs show how frequently the collector must work and whether pacing appears. To measure gross allocation rate more accurately, add runtime allocation counters/metrics or appropriate instrumentation; JFR allocation sampling is useful for finding top-allocating classes, but it is sampled data rather than an absolute byte counter.

### Using GC Logs Indirectly

- Young cycles occur more densely as traffic rises: allocation pressure may be increasing.
- Young usage climbs rapidly between two collections: Young may be filling quickly.
- Pacing delays appear/increase: mutator allocation is approaching or exceeding collector capacity.
- Old usage grows across many cycles: inspect promotion and live-set growth.
- Degenerated/full GCs increase: heap slack may be insufficient to absorb allocations while concurrent GC runs.

Do not deduce allocation rate solely from GC cycle count; heuristics and free space also influence trigger timing.

## 10. Pacing: Latency That Can Hide from Pause Logs

Shenandoah features **allocation pacing** to throttle allocating threads when GC needs extra time to complete work. If the collector sees the application consuming free space faster than collection progress, the pacer can slow down allocation threads.

Key points:

- Pacing affects individual allocating threads.
- Time spent paced does not necessarily appear as a stop-the-world pause.
- Pacing can raise request latency and end-to-end latency even while GC pauses remain very low.
- `gc+stats` can provide pacing statistics, including maximum pacing delay and an actual delay histogram depending on the JDK build.

Illustrative statistics example:

```text
ALLOCATION PACING:
Max pacing delay is set to 10 ms.

Actual pacing delays histogram:
From -       To          Count
1 ms         2 ms           87
2 ms         4 ms          142
4 ms         8 ms          297
8 ms        16 ms         1733
```

These values are illustrative examples of how to read a histogram, not results from a specific application.

If the histogram has many samples in larger buckets, check:

- Did the allocation rate spike suddenly?
- Is concurrent GC running back-to-back?
- Does the heap have enough free space to absorb allocations while the collector works?
- Is the live set large enough to prolong marking/evacuation?
- Does request latency rise during the exact window pacing occurs?

**Do not increase `ShenandoahPacingMaxDelay` solely to reduce Degenerated GC counts.** Increasing the delay can make allocation threads wait longer, shifting latency from STW pauses onto the mutator path. Measure end-to-end latency before changing it.

## 11. Degenerated GC and Full GC Are Signs of Severe Pressure

Shenandoah has degradation levels when the collector cannot keep pace with application allocation:

1. **Pacing:** throttles allocating threads to buy time for GC.
2. **Degenerated GC:** if an allocation failure occurs, the collector may have to finish remaining work in a stop-the-world pause.
3. **Full GC:** when prior steps fail to free enough memory, the JVM may have to run a Full GC to collect/compact the entire heap.

In Generational Shenandoah, Young/Old degenerated cycles can escalate to Full GC; Full GC can also be triggered directly by explicit GC requests or allocation failure conditions.

Evaluation table:

| Observation | Possible Meaning | Investigation Action |
|---|---|---|
| No Degenerated/Full GC | Collector handles the workload in the observed window | Continue monitoring SLOs and pacing |
| Isolated Degenerated GC during an allocation spike | Collector was briefly outpaced | Correlate spike, heap slack, and allocation rate |
| Repeated Degenerated GCs | Concurrent cycles routinely fail to finish in time | Inspect live set, allocation pressure, CPU contention |
| Full GC due to allocation failure | Severe heap pressure or collector unable to free memory quickly enough | Inspect old/young usage, promotion, heap sizing, and object retention |
| Repeated Full GCs | May be running out of heap or holding excessive live data | Check memory leaks/retention, workload, and heap config |

Do not treat a single Degenerated GC as proof of a memory leak. Combine frequency, cause, post-GC heap usage, and trends across multiple windows.

## 12. Reading Heuristic Logs to Understand Why GC Started

`gc+ergo` reveals heuristic decisions: why a Young/Old cycle was requested, why an old cycle was preempted, or why the collector chose a different path.

Some messages you may encounter:

- `Start GC cycle (Young)` or equivalent message: starts a Young cycle.
- Old cycle start message: collector switches to processing old-generation marking/collection.
- `Preempting old generation mark to allow Young GC`: prioritizes Young collection; not an error on its own.
- `Preparation for old generation cycle was cancelled`: Old preparation stopped to handle another request.
- Allocation failure/degenerated/full messages: collector escalated to a more urgent level.

Read messages by GC ID, timestamp/uptime, and phases within the same cycle. Do not rely on a single `Preempting` line to conclude the Old generation is broken; check whether Old usage keeps climbing and whether the collector returns to finish old work.

## 13. Correlating GC Logs with Application Latency and Throughput

GC logs do not know which request is slow. To conclude that GC affects users, combine:

- Request latency p50/p95/p99.
- Throughput / requests per second.
- Error rate and timeouts.
- Container CPU utilization and CPU throttling.
- GC pause timeline, concurrent phases, pacing histogram.
- Heap used/committed and Young/Old usage.

### Correlation Procedure

1. Use the same time reference (wall-clock timestamp or uptime) for GC logs and application metrics.
2. Locate windows where request p99 rises.
3. Check whether GC pauses coincide with that timestamp.
4. If pauses are low, check pacing and concurrent GC CPU.
5. If there are no GC signs, check CPU quota, scheduler, network, database, locks, and application queues.
6. Repeat with the same workload to verify reproducibility.

Example: p99 rises from 80 ms to 500 ms while the largest GC pause is only 2 ms. If `gc+stats` simultaneously records large pacing delays, allocation threads may be getting throttled. If there is no pacing, look elsewhere; do not blame GC merely because logs show many concurrent cycles.

## 14. Allocation Rate and Heap Pressure: A Diagnostic Matrix

| Allocation Rate | Live Set / Old Usage | Pacing / GC Signals | Interpretation |
|---|---|---|---|
| High | Low, stable | Little pacing, no degenerated | Many short-lived objects; collector likely handling well |
| High | Gradually increasing | Pacing increasing | High allocation and rising live data; look for allocation hot spots and retention |
| High | High, stable | Back-to-back concurrent cycles | Collector works continuously to maintain free space |
| Moderate | High, rising across old cycles | Old collections struggle to reclaim | Possible growing object retention/cache/session |
| Spiking | Not yet notably rising | Pacing spike, one degenerated cycle | Allocation burst temporarily exceeded free-space slack |
| High | Very high | Repeated Degenerated/Full GCs | Collector falling behind; inspect heap sizing, live set, and allocation pressure |

This is an investigative guidance matrix, not a rule identifying a single cause. A system can simultaneously experience allocation spikes, low CPU quota, and a large live set.

## 15. Practice: Reading a Log Window and Drawing Well-Founded Conclusions

### Context

An order-processing API application runs on JDK 25 with a 4 GB max heap and Generational Shenandoah enabled. During peak hours, request p99 rises from 90 ms to 420 ms.

### Step 1 — Collect Sufficiently Detailed Logs

```bash
java \
  -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-Xlog:gc*=info,gc+ergo=debug,gc+stats=info:file=shenandoah-gc.log:time,uptime,level,tags:filecount=5,filesize=20M' \
  -jar orders-api.jar
```

### Step 2 — Build a Timeline

For each cycle, record timestamp/uptime and GC ID, Young/Old/Global cycle, pauses and durations, concurrent phase durations, heap usage before/after, pacing histogram, and Degenerated/Full GCs with their causes.

### Step 3 — Cross-Check Application Metrics

Create a table over the same 30- or 60-second windows:

| Window | Request p99 | Max GC Pause | Pacing | Young/Old Usage | Degenerated/Full |
|---|---:|---:|---|---|---|
| Normal | 90 ms | 1.2 ms | Near 0 | Stable | 0 / 0 |
| Peak | 420 ms | 1.8 ms | 8–16 ms bucket rises | Old increases | 1 / 0 |

Numbers are illustrative hypothetical data.

### Step 4 — Write an Appropriately Scoped Conclusion

From the hypothetical table:

- GC pauses do not directly explain the 330 ms increase in request p99.
- Pacing rises concurrently, so check how long allocating threads are throttled.
- Old usage increases, requiring inspection of promotion and live data after old cycles.
- One Degenerated GC shows the collector experienced significant allocation pressure at least once.
- Evidence is not yet sufficient to conclude a memory leak; monitor Old usage trends across multiple cycles and inspect object retention.

### Step 5 — Test Controlled Changes

Test each change individually:

1. Reduce allocation hot spots in the serialization/DTO layer if profiling confirms them.
2. Check whether caches/sessions/queues retain objects longer than expected.
3. Evaluate heap slack and CPU quota so concurrent GC has enough resources to complete.
4. Rerun the exact same workload and compare p99, pacing, old usage, and Degenerated/Full GC counts.
5. Adjust JVM options only when logs clearly indicate heuristic/heap pressure that needs addressing.

Do not increase heap, change heuristics, and raise pacing delay simultaneously, or you will be unable to tell which change produced the outcome.

## 16. Misconceptions When Reading Shenandoah Logs

| Misconception | Correct Understanding |
|---|---|
| Low pauses mean GC does not affect latency | Pacing and concurrent CPU contention can still raise latency |
| Long concurrent phases mean the application is paused | Concurrent phases run alongside application threads, yet still consume resources |
| Heap usage rising during concurrent marking means GC is not collecting | The application continues allocating during marking; read the full cycle |
| Frequent Young GCs are abnormal | Can be normal for workloads with many short-lived objects |
| A preempted Old cycle is always a bug | Young GC can take priority; verify whether Old resumes and reclaims afterward |
| High heap used means a memory leak | Check post-GC live-set trends and object retention |
| Heap delta equals allocation rate | That is net change while allocation and reclamation occur simultaneously |
| No Full GC means heap pressure is low | Pacing/degenerated or continuous concurrent cycles can still reflect pressure |
| Generational mode is Java 25's default | In JDK 25, it must be explicitly enabled via `ShenandoahGCMode=generational` |
| Every JDK vendor includes Shenandoah | Collector availability depends on the distribution/build |

## 17. Operational Checklist

- [ ] Confirm the JDK 25 runtime/vendor includes Shenandoah.
- [ ] Enable `UseShenandoahGC` and `ShenandoahGCMode=generational` when generational mode is desired.
- [ ] Understand JEP 521 is final in JDK 25; no preview or experimental VM options needed.
- [ ] Do not assume generational mode is JDK 25's default.
- [ ] Use Unified Logging (`-Xlog`) to record GC, heuristics, and stats.
- [ ] Separate Pause phases from Concurrent phases.
- [ ] Track Young/Old usage, promotion, and live data trends.
- [ ] Do not infer gross allocation rate from heap usage delta.
- [ ] Use allocation counters/metrics or JFR to measure gross allocation and locate allocation hot spots.
- [ ] Read `gc+stats` to inspect phase timings, allocation pacing, and histograms.
- [ ] Monitor Degenerated GC, Full GC, and allocation failures.
- [ ] Correlate the GC timeline with request p95/p99, throughput, and CPU throttling.
- [ ] Do not increase pacing delay merely to make pause/degenerate counts look lower.
- [ ] Measure the same workload before/after changing heap or JVM options.
- [ ] Do not use legacy GC logging flags; prefer Unified Logging.
- [ ] Retain logs per operational policy and recheck formatting when upgrading JDK/vendor builds.

### Official References

1. [JEP 521 — Generational Shenandoah (JDK 25)](https://openjdk.org/jeps/521)
2. [OpenJDK Shenandoah — Performance Guidelines and Diagnostics](https://wiki.openjdk.org/display/shenandoah/Main)
3. [Oracle Java SE 25 — Garbage Collector Implementation and Performance Measurement](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html)
4. [Oracle Java SE 25 — The java Command and Unified Logging (-Xlog)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
5. [Red Hat — New Features for OpenJDK 25: Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk25-features)
6. [Inside.java — What's New in JDK 25: JEP 521](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/)
7. [OpenJDK Shenandoah JDK 25 source — Generational control thread and per-cycle statistics](https://builds.shipilev.net/patch-corretto-25/src/hotspot/share/gc/shenandoah/shenandoahGenerationalControlThread.cpp.html)
8. [OpenJDK Shenandoah JDK 25 source — Generational heap and allocation accounting](https://builds.shipilev.net/patch-corretto-25/src/hotspot/share/gc/shenandoah/shenandoahHeap.cpp.html)
