# Measuring GC Pauses, GC Frequency, and Reclamation Pressure

## 1. Why Observe Garbage Collection?

Garbage collection (GC) reclaims heap memory that the application is no longer using. This process consumes CPU, memory bandwidth, and sometimes pauses application threads.

Applications can experience long pauses, frequent GC runs, rising old generation occupancy after each cycle, repeated full GCs, or high CPU consumption by concurrent collectors. Containers can also suffer CPU throttling, causing GC to finish more slowly and latency to climb.

Looking only at heap usage is not enough to understand these behaviors. You need to observe three groups of signals: individual GC pause durations and their p50/p95/p99 distributions; collection/pause frequencies by type; and reclamation pressure shown by allocation rate, live set, promotion, old-generation occupancy, and concurrent work.

Cross-reference these metrics with request latency, CPU, heap, native memory, and container state to determine whether GC is operating normally, working overtime, or falling behind the allocation rate.

## 2. Key GC Concepts

### 2.1. Collection, Pause, and Concurrent Cycle

A GC collection is a reclamation activity as defined by the collector. A single collection may consist of multiple phases; not every phase stops the entire application.

A Stop-the-World (STW) pause is the interval during which application threads are stopped at safepoints so the JVM can perform work requiring global consistency. Concurrent phases run alongside application threads—still consuming CPU and memory bandwidth, but not necessarily pausing the entire application.

Do not equate GC cycle count with STW pause count, total concurrent cycle duration with application stop time, or GC pauses with all safepoints.

### 2.2. Young, Old, and Full Collections

In generational collectors, young collections typically reclaim the region holding newly created objects. Long-lived objects may be promoted to the old generation. Old/mixed collections also process regions holding longer-lived objects.

A Full GC is generally a broader collection that can cause a major pause depending on the collector/JDK. Exact event names and meanings depend on the implementation; do not infer solely from MXBean names without reading GC logs/JFR.

### 2.3. Allocation, Reclamation, and Live Set

- **Allocation rate**: the speed at which the application creates objects or allocates memory, usually measured in bytes/second.
- **Reclamation**: the amount of memory GC reclaims or makes available for reuse.
- **Live set**: the portion of objects still alive and needing to be retained after an appropriate collection cycle.
- **Promotion rate**: the rate at which objects move from the young region to the old region in generational collectors.
- **Heap occupancy after GC**: the amount of heap still in use after a collection or reclamation phase.

A high allocation rate does not automatically mean a leak. An application can create many short-lived objects that GC reclaims efficiently. A live set trending upward over multiple cycles can indicate objects being held longer, unbounded caches, or a growing working set.

### 2.4. Throughput and Pause Time

A simple pause fraction metric:

\[
GC_{\text{pause ratio}} =
\frac{\text{Total STW pause in measurement interval}}
{\text{Wall-clock duration of measurement interval}}
\]

For example, 2 seconds of total STW pauses in a 60-second window gives a pause ratio of about 3.3%. This metric does not capture all CPU consumed by concurrent GC. With ZGC or Shenandoah, also monitor concurrent CPU and allocation stalls.

## 3. Data Sources for Measuring GC

| Source | Primary Data | Limitations |
|---|---|---|
| GarbageCollectorMXBean | Cumulative collection count/time per collector | No per-pause distribution; semantics vary by collector |
| MemoryPoolMXBean | Heap pool usage and collection usage if supported | Not all pools provide collection usage |
| GC unified logs | Pauses, pre/post heap, causes, and phases | Requires log configuration; format varies by JDK/collector |
| Java Flight Recorder | GC events, pause phases, heap summaries, allocations, and thread context | Event set/fields depend on JDK and recording settings |
| Metrics exporter | Histograms/counters for dashboards and alerts | Must know which events the exporter maps |
| Heap dump | Object graph and retained references | Provides no pause history or allocation rate |

Use MXBeans for cheap, continuous counters. Use GC logs/JFR when you need individual pauses, causes, and internal phases. Heap dumps fit scenarios where live set rises or long-lived retention is suspected; they do not replace GC event telemetry.

## 4. Measuring GC Pauses per Event

### 4.1. Why Are Histograms Needed?

A total GC time counter does not show how pauses are distributed. Two systems with 1 second of total pause in one minute can provide completely different experiences: system A has 100 pauses of ~10 ms each, while system B has one 1-second pause. System B can trigger request timeouts despite the same total pause time.

For each STW pause, record timestamp/uptime, duration, collector, pause type, cause, and pre/post heap occupancy if provided by the data source. From event durations, compute p50, p95, p99, p99.9, and max over an appropriate window. For tail-sensitive latencies, p99 or max can matter more than the average.

### 4.2. Calculating Pause Ratio

Within a measurement window, sum the durations of STW pauses belonging to the process:

\[
T_{\text{pause}} = \sum_{i=1}^{n} d_i
\]

Then:

\[
R_{\text{pause}} = \frac{T_{\text{pause}}}{T_{\text{window}}}
\]

If the window is 300 seconds and total pause is 4.5 seconds, the pause ratio is 1.5%. Do not add concurrent phase durations to the numerator. If logs emit sub-phase events nested inside a parent pause, avoid summing both parent and child or you will double-count.

### 4.3. Distinguishing GC Pauses from Safepoint Duration

STW GC pauses typically occur at safepoints, but not every safepoint is a GC. The JVM can stop threads for deoptimization, thread dumps, or other VM operations. If request latency spikes and GC pause logs do not explain it, inspect safepoint logs and JFR for non-GC safepoints.

### 4.4. Pause Targets Are Not Hard Guarantees

G1 may use `MaxGCPauseMillis` as a goal to tune its work, not a guaranteed hard deadline. When heap pressure, allocation rate, object graphs, or CPU quotas are unfavorable, actual pauses can exceed the target. Do not raise the pause target just to make GC run less frequently without checking heap occupancy and full-collection risk.

## 5. Measuring GC Frequency and Collection Time via MXBean

### 5.1. GarbageCollectorMXBean

The JVM provides `GarbageCollectorMXBean` via `ManagementFactory`. Each bean represents a collector or part of a collector as published by the implementation. Two common counters are `getCollectionCount()` and `getCollectionTime()`. Count is the cumulative number of collections since JVM start if supported; time is the cumulative collection time, typically reported in milliseconds and approximate.

Both can return negative values, commonly `-1`, if unsupported or unavailable. Never treat `-1` as zero.

Take two samples separated by an interval Δt:

\[
f_{\text{collection}} = \frac{\Delta count}{\Delta t}
\]

If count increases by 30 in 60 seconds, average collection frequency is 0.5 collections/second. Keep separate metrics per bean/collector instead of summing them mechanically.

### 5.2. Average Collection Time

You can approximate the incremental collection time per event:

\[
D_{\text{avg}} = \frac{\Delta collectionTime}{\Delta count}
\]

For example, if collection time increases by 900 ms across 30 collections, the average is ~30 ms/collection. This metric is not p95/p99 and does not replace event-level histograms. For collectors with concurrent phases or multiple beans, `getCollectionTime()` may not match total STW pause time. Use it as a trend counter; use GC logs/JFR to measure per-event pauses.

### 5.3. Code to Read MXBeans

    import java.lang.management.GarbageCollectorMXBean;
    import java.lang.management.ManagementFactory;
    import java.lang.management.MemoryPoolMXBean;
    import java.lang.management.MemoryUsage;

    for (GarbageCollectorMXBean gc :
            ManagementFactory.getGarbageCollectorMXBeans()) {

        long count = gc.getCollectionCount();
        long timeMs = gc.getCollectionTime();

        System.out.printf(
            "collector=%s count=%d collectionTimeMs=%d%n",
            gc.getName(), count, timeMs
        );
    }

    for (MemoryPoolMXBean pool :
            ManagementFactory.getMemoryPoolMXBeans()) {

        MemoryUsage usage = pool.getUsage();
        MemoryUsage afterCollection = pool.getCollectionUsage();

        System.out.printf(
            "pool=%s used=%d max=%d afterGcUsed=%s%n",
            pool.getName(),
            usage == null ? -1 : usage.getUsed(),
            usage == null ? -1 : usage.getMax(),
            afterCollection == null
                ? "unsupported"
                : Long.toString(afterCollection.getUsed())
        );
    }

`getCollectionUsage()` can return `null` if the pool does not support it or has no data yet. Not every pool has a clearly corresponding collection point. `getUsage()` is a current snapshot, not necessarily the post-GC level.

### 5.4. Safe Delta Calculation

When exporting counters to a metrics system:

1. Store the previous sample keyed by process/JVM identity and collector name.
2. Read the new sample and validate the value.
3. If the JVM restarts or the counter decreases, start a new baseline.
4. Divide the delta by actual elapsed time; do not assume the scheduler fires on an exact second boundary.
5. Keep each collector separate to avoid double-counting or losing meaning.

Cumulative counters reset when a process restarts. If the metrics system stitches two JVM incarnations into the same series without handling resets, rates can turn negative or wrong.

## 6. Reading GC Logs by JDK Version

### 6.1. Unified Logging on JDK 9+

Since JDK 9, HotSpot uses unified logging. A starter configuration for recording GC and safepoints:

    -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M

This configuration enables GC and safepoint tags, logs timestamp/uptime, and rotates files at the configured size. Verify syntax and tags against your exact JDK vendor/build; some environments use custom log paths or collector-specific tags.

When more heap detail is needed, you can add selectors like `gc+heap=debug` after measuring overhead and log volume. Do not enable overly verbose trace logging long-term in production without testing its impact.

### 6.2. Fields to Extract

Depending on collector and JDK, GC logs can provide collection/pause type, trigger cause, pause duration, pre/post heap, region/space occupancy, concurrent phase start/end, promotion, evacuation or allocation failures, and safepoint time. Parsers must recognize the format per JDK/collector; do not write a regex based on one sample log and assume it works across all versions.

### 6.3. JDK 8

HotSpot JDK 8 typically uses legacy logging flags, such as:

    -Xloggc:gc.log
    -XX:+PrintGCDetails
    -XX:+PrintGCDateStamps
    -XX:+PrintGCTimeStamps
    -XX:+UseGCLogFileRotation
    -XX:NumberOfGCLogFiles=5
    -XX:GCLogFileSize=20M

Specific flags and rotation support depend on vendor/build. Check with `java -XX:+PrintFlagsFinal -version` and test on the actual runtime. Do not pass JDK 9+ unified logging `-Xlog` to JDK 8.

### 6.4. Log Rotation and Disk Protection

GC logs can grow rapidly when collections happen continuously or log levels are too detailed. Use file rotation, size limits, appropriate volumes, and centralized log collection before files rotate out. Monitor disk usage, log write errors, and write permissions for the JVM user. Filling up disk with logs can trigger cascading operational failures.

## 7. Using JFR to Observe GC Pauses and Phases

### 7.1. Useful Events

Java Flight Recorder can emit events such as `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.GCPhaseConcurrent`, `jdk.GCHeapSummary`, `jdk.GCReferenceStatistics`, and `jdk.ObjectCountAfterGC` when supported by the JDK/recording settings. Event names, fields, and detail levels can change across JDKs; check the event metadata of an actual recording.

### 7.2. Bounded-Duration Recordings

You can start a recording using `jcmd` on a running JVM:

    jcmd <pid> JFR.start name=gc-observe settings=profile duration=5m filename=gc-observe.jfr

Once the recording completes, inspect the required events:

    jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary gc-observe.jfr

Exact commands and options depend on the bundled JDK. For production, prefer time-bounded recordings or continuous recordings whose overhead and storage footprint have been evaluated. Do not create unbounded high-frequency recordings.

### 7.3. When to Use JFR Instead of GC Logs?

GC logs fit continuous GC event monitoring, finding pauses, and checking heap/causes. JFR adds correlation with threads, allocations, CPU, locks, and other runtime events. When pauses coincide with allocation spikes or thread contention, JFR helps uncover what happened around that moment. Enable only the event set needed to answer your question and verify overhead/storage before broad rollout.

## 8. Assessing Reclamation Pressure from Allocation and Live Set

### 8.1. Allocation Rate

Allocation rate indicates how fast the application creates objects. It can be estimated using allocation events from JFR or an appropriate profiler/metrics tool:

\[
A_{\text{rate}} = \frac{\Delta \text{allocated bytes}}{\Delta t}
\]

For example, allocating 3 GiB in 60 seconds corresponds to ~51.2 MiB/s. This is the allocation rate, not live heap size. Rising allocation rates can stem from higher request rates, temporary objects, serialization, boxing, logging, buffer copies, or cache churn. Normalize per request/operation to see allocation cost per unit of work.

Some JFR configurations sample allocations or limit collected data via event settings. In those cases, allocation rate is a recording-based estimate, not exact byte accounting. Document the measurement method and compare using identical configurations when analyzing trends.

### 8.2. Pre-GC and Post-GC Heap Occupancy

Heap used right before GC normally climbs with allocation. Post-GC values reflect surviving objects and heap structure at measurement time. If the after-GC live set stays flat while before-GC occupancy fluctuates, the collector is likely reclaiming short-lived objects effectively.

If after-GC occupancy trends upward across multiple comparable cycles, check caches without eviction/TTL, collections or static fields retaining objects, unremoved listeners/callbacks/`ThreadLocal`s, queues retaining payloads, long-lived session/connection contexts, or genuine growth in the business working set. A single post-GC increase is insufficient to conclude a leak; compare under equivalent workload and concurrency.

After-GC pool usage is an approximation of live set, not an exact count of every live byte. Fragmentation, unreclaimed regions, collector pool management, and sampling timing can make it differ from retained size in a heap dump. Use multi-cycle trends and heap analysis when confirmation is needed.

### 8.3. Promotion Rate and Old Generation

In generational collectors, a high promotion rate can cause the old generation to grow quickly. Causes include truly long-lived objects, queues holding requests too long, cache churn, or workload-driven object aging.

Track old-generation occupancy after collections and mixed/full collection counts. If old gen grows but drops back to baseline after collections, it may simply be working-set fluctuation. If the baseline climbs steadily across cycles at constant load, investigate retained references and caches/queues.

### 8.4. Signs of Reclamation Pressure

- Young GCs occur more frequently without a matching rise in request throughput.
- Old gen grows rapidly or mixed/full GCs appear regularly.
- Allocation rate approaches the collector's reclamation capacity.
- Concurrent cycles run almost continuously.
- The collector reports allocation stalls, evacuation failures, or insufficient free regions.
- After-GC heap rises across multiple cycles.
- GC CPU rises while application CPU lacks headroom.
- Pauses or request latencies climb alongside.

There is no universal allocation rate threshold for all JVMs. Reclamation capacity depends on collector, heap size, object lifetimes, CPU, memory bandwidth, and container configuration.

## 9. Interpreting Signals by Collector

### 9.1. G1

G1 divides the heap into regions and performs young/mixed collections. Signals to watch:

- Young pause frequency and duration.
- Mixed pause frequency and duration.
- Concurrent marking cycle duration.
- Old-region occupancy after mixed collections.
- Humongous allocations/region usage.
- Evacuation failures or `to-space exhausted`.
- Appearance of Full GCs and their causes.

G1 can adjust how many regions it collects to aim for the pause target, but cannot guarantee every pause stays under `MaxGCPauseMillis`. If mixed collections fail to reclaim enough regions or concurrent marking cannot keep pace with allocation, heap pressure can escalate.

### 9.2. ZGC

ZGC performs most collection work concurrently with the application and targets short pauses. Thus, looking only at pause counts or total pause time can miss concurrent GC costs. Monitor pause duration/tail, concurrent cycle duration, CPU time spent on GC, allocation stalls if reported by events/logs, heap headroom, and live set.

ZGC has evolved significantly across JDK releases; generational vs. non-generational implementations also depend on version. Consult logs and documentation for the exact runtime in use.

### 9.3. Shenandoah

Shenandoah also performs most collection work concurrently. Beyond pauses, watch concurrent cycles, CPU time spent on GC, allocation pressure, and evacuation/relocation status. Short pauses do not mean low GC cost: if concurrent GC consumes heavy CPU, application throughput can drop even while STW pauses stay within target.

### 9.4. Other Collectors and Event Names

Serial, Parallel, CMS on older JDKs, and other collectors have distinct pause/cycle models. CMS has been removed from newer JDKs, so do not reuse legacy configuration examples without checking your runtime.

Do not build dashboards tied solely to collector names. Build metrics around general concepts like pause duration, collection events, concurrent phases, allocation rate, and post-GC occupancy, while keeping collector/event-type labels for analysis.

## 10. Designing GC Metrics for Dashboards

### 10.1. Event Metrics and Counters

A useful metric set can include:

| Conceptual Metric | Type | Meaning |
|---|---|---|
| `jvm_gc_pause_seconds` | Histogram | Duration of each STW pause |
| `jvm_gc_pause_events_total` | Counter | Pause count by collector/type |
| `jvm_gc_collection_events_total` | Counter | Collection/cycle count by bean |
| `jvm_gc_collection_time_seconds_total` | Counter | Cumulative collection time from MXBean |
| `jvm_gc_allocation_bytes_total` | Counter | Cumulative allocated bytes if supported by source |
| `jvm_gc_live_bytes_after_collection` | Gauge | Post-collection heap usage when available |
| `jvm_memory_used_bytes` | Gauge | Current heap pool usage |
| `jvm_gc_concurrent_phase_seconds` | Histogram/Counter | Concurrent phase time if captured |
| `jvm_gc_overhead_ratio` | Gauge | STW pause ratio over a window |
| `jvm_gc_promotion_bytes_total` | Counter | Promoted bytes if supported by collector/exporter |

Exact metric names depend on the exporter. Exporters may follow Micrometer or Prometheus conventions. Document sources and semantics before using them in alerts.

### 10.2. Labels and Cardinality

Useful labels include `gc` (collector/bean), `action` or `phase` (young, mixed, full, concurrent if mapping is stable), normalized `cause`, `pool`, and `instance`/JVM identity per monitoring standards.

Do not use request IDs, unbounded object class names, or payload values as labels. `cause` should be normalized into a small value set; raw log strings can create uncontrolled cardinality.

### 10.3. Which Panels Should a Dashboard Have?

1. Pause duration p50/p95/p99/max.
2. Total pause time and pause ratio per window.
3. Pauses/collections per minute by collector.
4. Heap used and post-GC occupancy per pool.
5. Allocation rate and promotion rate if available.
6. Old-gen/live-set trend.
7. Concurrent GC duration/CPU and allocation stalls.
8. Full GCs, evacuation failures, or anomalous events.
9. Request latency/error rate on the same timeline.
10. CPU throttling, CPU usage, and container memory headroom.

Do not create just a single GC count panel. A rising count can be normal if pauses are short and heap is reclaimed well.

## 11. Building Meaningful Alerts

### 11.1. Alerting by Pause SLO

Set pause thresholds relative to your service's latency budget. If an endpoint has a 200 ms latency SLO, a 500 ms pause can push many requests into SLO violations; a batch system can tolerate longer pauses.

Alerts can be based on p99 pauses exceeding thresholds over multiple windows, a single pause crossing a severe incident threshold, sustained high pause ratio, total pause time consuming a large fraction of the latency budget, or pauses rising concurrently with request p99/timeouts. Do not apply one fixed p99 threshold to every application.

### 11.2. Alerting by Frequency and Trend

High GC frequency is concerning only when paired with allocation, pause, CPU, or reclamation pressure. Alert when young GC rate rises sharply over baseline at constant throughput, Full GCs occur repeatedly, concurrent cycles run nearly nonstop, collection time rises while request throughput does not, or after-GC old-gen climbs over multiple windows.

A short burst can be normal behavior after a batch. Use sufficiently long windows and baseline/SLO-derived thresholds to avoid alert noise.

### 11.3. Alerting by Memory Pressure

- After-GC heap approaches the limit without dropping.
- Old generation keeps rising across multiple collections.
- Allocation stalls or evacuation failures occur.
- Continuous Full GCs reclaim very little memory.
- High GC overhead coincides with falling application throughput.
- Container memory headroom shrinks even though heap does not rise proportionally.

If heap is stable while container memory climbs, investigate direct/native memory and cgroups; do not blame GC for all memory pressure.

### 11.4. Alert Severity Tiers

- **Warning**: p99 pause or GC rate increases relative to baseline, but SLO is still met.
- **Critical**: pause/GC overhead causes SLO misses, repeated Full GCs, or heap has no headroom left.
- **Emergency**: allocation failures, repeated evacuation failures, OOM risk, or container about to hit memory limit.

Each alert must specify the metric, window, instance/collector, threshold, and initial runbook. Alerts should never simply say "GC high".

## 12. Workflow for Investigating Slow or Overly Frequent GC

1. **Assess user impact**: correlate pause events with request latency p95/p99, timeout/error rates, queue age, throughput, thread scheduling, and CPU throttling.
2. **Identify event types**: classify young, mixed/old, full, concurrent cycles, non-GC safepoints, or allocation stalls/failures from GC logs/JFR.
3. **Check pre/post-GC heap**: if heap drops substantially after young GCs and old gen is stable, the workload may be generating short-lived objects. If post-collection old gen trends upward, take heap dumps at comparison points and inspect the dominator tree and paths to GC roots.
4. **Inspect allocation and promotion**: use JFR/profilers to find allocation hot spots by class, stack trace, or operation; check payload copies, serialization, object churn, boxing, temporary collections, and cache churn.
5. **Check CPU and container**: correlate CPU usage/throttling, quota/cpuset, GC thread count/CPU, host pressure, and scheduling delays.
6. **Change one variable at a time and verify**: once backed by evidence, adjust heap size, collector options, allocation paths, cache policies, or worker concurrency; rerun the same workload and compare pause distribution, frequency, live set, throughput, CPU, and container memory.

Never use `System.gc()` as periodic remediation or as proof that a leak is fixed. It can induce pauses and does not fix reachable retained objects.

## 13. Diagnostic Example: Pause Spike Under Load

A Java API experiences request p99 jumping from 180 ms to 700 ms at peak. The dashboard only shows heap usage around 75%, so the operations team initially suspects the database.

GC logs reveal increasing young pause frequency and rising p99 pauses. Heap after young GC still drops back to baseline, and old-gen occupancy is flat. JFR shows allocation rate surging in a JSON transformation endpoint; each request allocates multiple byte array copies and intermediate objects.

Checking CPU shows GC threads and application threads contending inside the container. The team optimizes the serialization path to cut copies, limits concurrency on the heavy endpoint, and keeps buffer reuse within safe ownership boundaries.

After the change, allocated bytes per request drop, young GC rate falls at the same throughput, p99 pauses decrease, request p99 returns near SLO, and post-GC old-gen remains steady. The root cause was allocation churn under peak load, driving more frequent GC runs and CPU contention with requests.

## 14. Diagnostic Example: Old Generation Growing Across Cycles

A batch worker shows steadily rising heap used. Young GCs run regularly, yet old generation after mixed collections fails to return to baseline. Full GCs appear repeatedly and reclaim little memory.

The team takes heap dumps at two points after running identical batch sizes. Comparing dominator trees reveals a result cache held by a static map with no entry limit. Some entries retain large payloads.

The team adds cache bounds, TTL/eviction, lowers concurrent batch count, and adds a byte budget for pending results. Rerunning the same workload stabilizes post-GC old gen and eliminates repeated Full GCs.

A growing live set can reflect a larger business working set rather than a leak. Definitive proof comes from object retention and reference paths, not just a heap graph over time.

## 15. Common GC Interpretation Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Looking only at heap used | Does not show pauses, allocations, or live set | Combine GC events and after-GC occupancy |
| Treating collection count as pause count | A cycle has multiple phases or distinct semantics | Read MXBeans per bean and inspect event logs |
| Treating collection time as total STW pause | Semantics depend on collector | Use GC logs/JFR to calculate pauses |
| Using average pause instead of p99 | Hides long pauses | Collect per-event histograms |
| Summing both parent and child GC phases | Can double-count durations | Sum only pause events at the same level |
| Treating all safepoints as GC | Non-GC safepoints exist | Cross-reference safepoint and GC logs |
| Treating concurrent GC as a pause | Concurrent phases do not stop the whole app | Monitor CPU and duration separately |
| Alerting solely on high GC count | Many short collections can be normal | Combine pauses, throughput, and pressure |
| Concluding a leak from one post-GC jump | Workload/live set may have shifted | Compare multiple cycles under equivalent load |
| Treating pause target as a hard guarantee | Collector cannot guarantee every pause | Treat as a target and measure outcomes |
| Raising Xmx immediately on Full GC | May merely delay OOM | Check live set, allocations, and retention |
| Calling `System.gc()` as a fix | Does not break retained references and can cause pauses | Find what retains objects |
| Ignoring CPU throttling | GC may lack CPU to finish | Correlate cgroup CPU and GC CPU |
| Using one GC log parser for all JDKs | Formats and tags change | Version parsers per JDK/collector |

## 16. GC Observability Implementation Checklist

- [ ] Record running JDK vendor, version, build, and collector.
- [ ] Collect `GarbageCollectorMXBean` count/time per bean.
- [ ] Handle `-1` values, counter resets, and JVM restarts.
- [ ] Collect per-event STW pause duration histograms from GC logs or JFR.
- [ ] Compute pause ratio without double-counting sub-phases.
- [ ] Distinguish collection cycles, STW pauses, and concurrent phases.
- [ ] Track young/mixed/full or equivalent collector-specific events.
- [ ] Collect heap usage and after-GC collection usage where supported by pools.
- [ ] Monitor allocation rate, promotion, and live-set trends where available.
- [ ] Correlate GC with request latency, throughput, CPU, and queues.
- [ ] Track concurrent GC CPU and allocation stalls for ZGC/Shenandoah.
- [ ] Correlate CPU throttling and container memory headroom.
- [ ] Configure log rotation and size caps for GC logs.
- [ ] Use time-bounded JFR or continuous recordings evaluated for overhead.
- [ ] Set alerts on SLOs, tail pauses, and pressure trends.
- [ ] Do not apply one GC count threshold to all workloads.
- [ ] Use heap dumps to confirm object retention when live set grows.
- [ ] Test under representative load and compare before/after tuning.

## 17. Conclusion

Measuring GC pauses, GC frequency, and reclamation pressure requires three distinct perspectives. GC logs/JFR provide individual pause durations and phases; MXBeans provide cumulative collection counters; heap, allocation, and after-GC occupancy show whether the collector is keeping pace with the workload.

When observing:

1. Collect pause histograms and pause ratios from event-level data.
2. Use MXBean count/time as trend counters, keeping collectors separate.
3. Separate STW pauses from concurrent GC and non-GC safepoints.
4. Track allocation rate, promotion, old-gen/live-set, and allocation stall signals.
5. Correlate GC with request latency, CPU throttling, and container memory.
6. Alert on SLOs and trends, not collection counts alone.
7. Use JFR/heap dumps to locate allocation hot spots and object retention before changing configuration.

GC works effectively when pauses stay within the latency budget, the collector reclaims fast enough for the allocation rate, and the live set remains stable relative to workload. Properly scoped metrics distinguish allocation churn, memory retention, CPU starvation, and heap pressure before they cause service failures.
