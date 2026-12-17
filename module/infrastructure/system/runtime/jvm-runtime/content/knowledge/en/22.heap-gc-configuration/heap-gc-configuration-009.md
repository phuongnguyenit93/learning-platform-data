# Evaluating Full GC by Collector and Specific Cause

Full GC is typically a GC event with a broad collection scope that causes noticeable application pauses, though its exact meaning depends on the garbage collector and JDK version. A Full GC in Serial or Parallel is usually a stop-the-world mark-compact phase across the entire heap. In G1, Full GC is an emergency fallback path when evacuation/concurrent phases cannot satisfy allocation demand or when an explicit GC request arrives. ZGC and Shenandoah are designed to perform most work concurrently, so you must distinguish concurrent cycles, brief pause phases, degenerated collections, and a Full GC fallback.

You cannot diagnose solely from a single line reading `Full GC`. Determine which collector is running, the cause logged, heap occupancy before and after the event, frequency, pause duration, concurrent cycle state, and CPU level. The same symptom can stem from an undersized heap, growing live set, allocation bursts, promotion/evacuation failures, humongous allocations, explicit GC, or a collector starved of CPU to keep up with the application.

This lesson explains how to read Full GCs per HotSpot collector, classify causes, correlate GC logs with safepoint/JFR data, and select evidence-based remedies.

## 1. What Is a Full GC?

In HotSpot operations, Full GC generally refers to a collection spanning the whole heap or a global fallback path that must inspect both young and old generations. Many collectors execute it by stopping application threads, identifying live objects, reclaiming dead objects, and potentially compacting memory.

However, the term Full GC does not carry identical semantics across all collectors. Logs may display different names such as `Full GC`, `Pause Full`, `Degenerated GC`, `Concurrent Mark Cycle`, `Young Collection`, or `Mixed Collection`. A GC cycle can consist of multiple phases, with only some being stop-the-world.

### 1.1. Full GC vs. Young GC and Mixed GC

| Event Type | Typical Scope | Meaning |
|---|---|---|
| Young GC / Young Collection | Young generation | Collects new objects; more frequent and usually shorter |
| Mixed GC (G1) | Young regions plus selected old regions | Collects young and part of old after concurrent marking |
| Concurrent marking/cycle | Most of the heap or relevant generation | Collector marks concurrently with application threads |
| Full GC | Usually full heap or global fallback | Can be a long STW mark-compact; semantics depend on collector |
| Degenerated GC (Shenandoah) | Unfinished concurrent work | Shifts remaining steps to STW to finish the cycle |
| Explicit GC | Requested by application or tool | `System.gc()`, `jcmd GC.run`, or equivalent API; handling depends on collector |

A G1 Mixed GC is not a Full GC. A ZGC concurrent cycle is not an STW Full GC just because it collects the entire heap. Nor is a Shenandoah degenerated cycle synonymous with a Full GC fallback.

### 1.2. Why Is Full GC Usually Notable?

An STW Full GC can:
- Stop all application threads for a prolonged duration.
- Cause request latency to spike sharply or breach deadlines.
- Free large heap space without fixing why objects were retained.
- Lower throughput as the application loses time waiting on GC.
- Trigger timeouts, retries, and cascading load downstream.

A Full GC is not necessarily a bug. In batch applications or intentional explicit GCs, it can be expected behavior. What needs evaluation is the cause, frequency, pause time, reclamation efficiency, and SLA impact.

## 2. How to Read GC Causes

GC logs typically record the cause or operation name triggering the collection. The cause describes the triggering condition, not necessarily the ultimate root cause.

Common causes in HotSpot can include:

| Cause/Log Label | Interpretation |
|---|---|
| Allocation Failure | JVM needed to allocate but suitable space lacked room in the current state |
| `System.gc()` | Application or library invoked explicit GC |
| G1 Evacuation Pause | G1 performed an evacuation pause; usually a young or mixed pause, not automatically a Full GC |
| Metadata GC Threshold | Metadata/class loading reached the threshold triggering GC/class unloading; does not automatically mean Full GC |
| Promotion Failure | Live young objects could not promote as planned by the collector; often tied to older collectors/versions or certain fallback paths |
| Evacuation Failure / To-space Exhausted | Collector lacked enough destination space to copy live objects during evacuation |
| Concurrent Mode Failure (CMS) | CMS failed to finish concurrent work before old generation needed space; led to STW fallback |
| Allocation Stall / Allocation Failure in concurrent collectors | Application had to wait because the collector did not free enough memory in time; log wording varies by collector |
| Heap Inspection / Diagnostic operation | Tools or diagnostic operations can request GC or a heap walk |

Cause names and display formats can change across JDKs/vendors. Use actual logs and version-specific documentation instead of hard-coding one list for every runtime.

### 2.1. Cause Is Not Always the Root Cause

For example, a log reports `Allocation Failure`. That only states an allocation could not complete in the current region/phase. The deeper root cause may be:
- Max heap too small relative to the live set.
- Sharp spike in allocation rate.
- Long-lived objects filling the old generation.
- G1 lacking enough to-space for evacuation.
- Concurrent GC starved of CPU.
- Native memory or container pressure constraining heap sizing.

Similarly, `System.gc()` indicates an explicit request triggered the collection, yet you still need to locate the caller or library issuing it.

## 3. Full GC by Collector

Before interpreting logs, determine the actual collector. Do not rely on assumed configuration because launchers, containers, or frameworks may override flags.

Verify:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

In startup logs, inspect collector info or use JMX/diagnostic outputs accordingly. Common collector selection flags include:

~~~shell
-XX:+UseSerialGC
-XX:+UseParallelGC
-XX:+UseG1GC
-XX:+UseZGC
-XX:+UseShenandoahGC
~~~

Not every vendor/build ships every collector. Some collectors may be unavailable on specific platforms or distributions.

### 3.1. Serial GC

Serial GC uses a single GC thread and pauses application threads during collection phases. When a Full GC is needed, the collector normally performs mark-compact across the entire heap: identifying live objects, reclaiming dead objects, and compacting memory.

Possible causes:
- Old generation ran out of space.
- Allocation or promotion could not proceed.
- Heap too small for live set and allocation rate.
- Explicit GC from `System.gc()` or tools.
- Metadata/class unloading needed an appropriate GC cycle.

Operational signs:
- Full GC is usually a distinct STW pause.
- Pauses can be long when the live set is large or the heap needs heavy compaction.
- If Full GC reclaims very little memory, suspect a high live set, retention, or unsuitable heap sizing.

Serial GC is typically used for small heaps, simple applications, or low-CPU environments. It is not the default choice for multi-core server services needing high throughput.

### 3.2. Parallel GC

Parallel GC optimizes throughput and uses multiple GC workers during collection phases. Full GC is typically an STW mark-compact on the heap, with work parallelized.

Possible causes include:
- Old generation full or out of space.
- Allocation failure after allocatable regions could no longer satisfy demand.
- Promotion pressure from the young generation.
- Explicit GC.
- Heap lacking headroom relative to the live set.

When reading logs, distinguish:
- Young GC: collects the young generation.
- Full GC: broader scope, typically including the old generation.
- Cause: allocation failure vs. `System.gc()`.
- Worker counts and per-phase timing if reported by logs.

Parallel GC can deliver strong throughput, yet STW Full GCs can still be lengthy. Adding GC workers does not necessarily cut pauses if CPU quota is saturated or most time goes to processing live objects and compaction.

### 3.3. G1 GC

G1 divides the heap into regions, performing young/mixed evacuation pauses and concurrent marking. A G1 cycle normally includes young pauses, concurrent marking, remark/cleanup, and mixed collections.

**G1 Mixed GC is not a Full GC.** Mixed collections collect young regions along with a subset of old regions selected for reclamation efficiency. This is a normal part of G1's cycle after concurrent marking.

G1 Full GC is an STW fallback path when the collector cannot keep meeting heap demand via normal phases. On modern HotSpot, G1 Full GC uses parallel compaction; JEP 307 introduced Parallel Full GC for G1 in JDK 10.

Scenarios that commonly lead to Full GC:
- Evacuation failure or `to-space exhausted`.
- Allocation pressure too high while the collector has not yet freed enough regions.
- Concurrent marking starting too late or failing to complete in time.
- Old generation nearly full and mixed collections not reclaiming enough.
- Humongous allocation failing to find suitable contiguous regions.
- Explicit GC requested by the application, unless configured to run concurrently.

Some G1 logs show `To-space exhausted` or `Evacuation Failure`. This indicates the collector lacked enough destination regions to copy live objects. Afterward, the JVM may fall back to Full GC to compact the heap and restore allocation capability.

G1 Full GC typically has much longer pauses than young/mixed pauses. If it occurs regularly, investigate live set, allocation rate, humongous objects, heap headroom, concurrent marking timing, and CPU available to GC.

#### 3.3.1. Humongous Objects

In G1, objects roughly half a region or larger are treated as humongous objects and use one or more humongous regions. These objects can strain region layout and reduce contiguous allocation capacity.

Check:
- Frequency of large object allocations.
- Region size.
- Humongous regions in use and reclaimed.
- Old generation occupancy level.
- Whether logs show humongous allocations or region pressure.

Do not conclude every humongous allocation causes Full GC. Investigate only when logs and metrics link them to allocation failures or region pressure.

#### 3.3.2. Explicit GC with G1

By default, an explicit GC request can trigger an STW Full GC. Depending on JDK and configuration, you can use:

~~~shell
-XX:+ExplicitGCInvokesConcurrent
~~~

to instruct G1 to handle explicit GC concurrently. Verify semantics on the exact JDK and measure impact before enabling. This flag does not fix Full GCs caused by allocation failures, evacuation failures, or heap pressure.

You can use:

~~~shell
-XX:+DisableExplicitGC
~~~

to ignore certain explicit GC requests, but only after locating callers and confirming the application does not rely on that behavior. It does not prevent JVM-triggered GCs.

### 3.4. CMS — Historical Collector

Concurrent Mark Sweep (CMS) was deprecated in JDK 9 and removed in JDK 14. CMS is worth noting when analyzing legacy applications or historical logs.

CMS performed most old-generation marking/sweeping concurrently with the application, yet still had STW phases such as initial mark and remark. CMS did not compact the old generation during normal cycles, allowing fragmentation to accumulate.

Notable fallback causes:
- **Concurrent Mode Failure:** CMS did not finish concurrent collection before the old generation needed more space, triggering an STW fallback.
- **Promotion Failure:** objects from the young generation could not be promoted into the old generation.
- Old generation fragmentation or lack of contiguous free space.
- Explicit GC or other collection conditions.

Upon Concurrent Mode Failure, the JVM could have to run an STW Full GC to reclaim and compact the heap. This was a serious event because the concurrent collector failed to keep up with allocation/old-generation pressure.

Do not apply CMS tuning advice to G1, ZGC, or Shenandoah. If a system still runs CMS, prioritize planning a JDK upgrade and moving to a supported collector.

### 3.5. ZGC

ZGC is designed to perform most marking and relocation concurrently with the application. ZGC's STW phases are kept brief; a ZGC cycle should not be interpreted like a traditional STW mark-compact Full GC from Serial/Parallel.

In Generational ZGC, distinguish:
- Young collection.
- Old collection/old-generation cycle.
- Concurrent marking and relocation phases.
- Brief pause phases.
- Explicit GC cycle if requested by the application.

When reading logs, focus on generation type, cycle duration, pause duration, heap occupancy, allocation rate, and CPU headroom. A long concurrent cycle does not mean the application was paused throughout the cycle.

If ZGC cannot keep up with allocations or runs short on heap headroom, the application can still suffer allocation stalls or `OutOfMemoryError`. ZGC does not remove heap, native memory, or CPU limits. Do not look for a traditional STW Full GC in every ZGC log; use the phase names and semantics of the exact JDK.

ZGC's explicit GC behavior must also be verified by version. Do not assume G1's explicit-GC flag has the same effect on ZGC.

### 3.6. Shenandoah

Shenandoah performs most marking and evacuation/compaction concurrently. When a concurrent cycle fails to complete in time or allocation pressure is too high, the collector can transition to **degenerated GC**: part of the normally concurrent work is finished in STW.

If a degenerated collection is insufficient or the collector cannot proceed that way, a **Full GC fallback** with STW compacting work can occur.

Distinguish:
- Concurrent cycle: most work executes while the application runs.
- Degenerated GC: STW fallback to complete remaining work.
- Full GC: global fallback path, typically heavier and requiring investigation.

Causes to inspect:
- Allocation rate exceeding concurrent collection capacity.
- Low heap headroom.
- Insufficient CPU quota for concurrent GC.
- Large or growing live set.
- Evacuation/relocation failing to finish in time.

Phase names, messages, and fallback behavior depend on JDK/vendor/build. Read specific logs rather than treating every degenerated event as a Full GC.

### 3.7. Comparison Table

| Collector | Common Collections | What Does Full GC/Fallback Mean? | Causes to Inspect |
|---|---|---|---|
| Serial | Young GC, Full GC | Full-heap STW mark-compact | Old gen full, allocation/promotion failure, explicit GC |
| Parallel | Young GC, Full GC | STW parallel mark-compact | Old gen pressure, allocation failure, promotion pressure, explicit GC |
| G1 | Young, Mixed, concurrent mark | STW parallel Full GC fallback | Evacuation failure, `to-space exhausted`, allocation pressure, humongous regions, explicit GC |
| CMS (removed) | Young, concurrent CMS cycle | STW Full GC fallback | Concurrent Mode Failure, Promotion Failure, fragmentation |
| ZGC | Young/old collection, concurrent cycle | Do not interpret as traditional STW Full GC; read specific cycles/phases | Allocation stall, heap headroom, CPU, live set, explicit request |
| Shenandoah | Concurrent cycle, degenerated cycle | Degenerated STW or Full GC fallback | Concurrent cycle falling behind, allocation pressure, CPU/headroom |

## 4. Common Causes Leading to Full GC

### 4.1. Max Heap Too Small for the Live Set

If most objects remain reachable after GC, the collector reclaims little memory. The heap fills back up rapidly and Full GCs can repeat.

Signs:
- Used heap after Full GC remains high.
- Gap between pre- and post-GC used is small.
- Full GCs occur increasingly frequently.
- Live set or retained heap grows over time.

Investigation path:
- Inspect heap dumps and the dominator tree.
- Identify caches, queues, sessions, static collections, or object graphs retaining data.
- Compare live set against `-Xmx` and container memory budget.

Increasing `-Xmx` can help if a legitimate live set exceeds current heap sizing. If there is a leak, increasing heap only delays the failure.

### 4.2. Sharp Spikes in Allocation Rate

The application can create objects faster than the collector reclaims them. This commonly happens when:
- Traffic surges abruptly.
- Requests generate many temporary objects.
- Serialization/deserialization creates large copies.
- Retries or buffering inflate object churn.
- Batch sizes grow.

Signs:
- More frequent young GCs.
- Heap occupancy climbs rapidly between cycles.
- Full GC appears during peak hours.
- Allocation rate in JFR rises simultaneously.

Remediation paths:
- Cut unnecessary allocations.
- Stream instead of buffering whole payloads.
- Tune batching/concurrency.
- Ensure CPU headroom for the collector.
- Increase heap only after recalculating the memory budget.

### 4.3. Long-Lived Objects and Promotion Pressure

Objects surviving across multiple young collections can move into the old generation. If caches, sessions, or queues grow, the old generation can fill up.

Signs:
- Old occupancy grows after each mixed/old collection.
- Survival rate or promotion increases.
- Full GC reclaims little old memory.
- Heap dumps show a large retained object graph.

Investigation path:
- Check cache eviction and TTLs.
- Check session lifecycles.
- Check queue backlogs.
- Analyze dominator tree and GC roots.

### 4.4. Evacuation Failure and Insufficient To-Space

Evacuation collectors need destination regions to copy live objects. Without enough free regions, the collector can fail evacuation.

In G1, signals may be `To-space exhausted` or `Evacuation Failure`. In other concurrent collectors, reporting and fallback mechanisms differ.

Causes:
- Heap occupancy too high.
- Large live set.
- Allocation bursts consuming free regions.
- Concurrent marking starting too late.
- GC lacking sufficient CPU to finish work.

Remediation:
- Add heap headroom if the container allows.
- Investigate live set and retention.
- Inspect when concurrent cycles begin.
- Check CPU throttling.
- Evaluate G1 reserve/region behavior from data rather than blindly tweaking flags.

### 4.5. Humongous Allocation in G1

Large objects can occupy multiple regions and pressure region allocation. Without suitable contiguous regions or with region-layout fragmentation, G1 can run into trouble.

Check:
- Largest objects and allocation frequency.
- Unusually sized buffers or payloads.
- Pre-/post-GC humongous regions.
- Allocation failures and Full GC causes.

You can shrink object sizes, use chunked/streaming I/O, or adjust region size after benchmarking. Do not split objects solely because they are large if doing so increases total allocations and copies.

### 4.6. Explicit GC

A library or application may call `System.gc()` or `Runtime.getRuntime().gc()`. Diagnostic tools can also issue `GC.run`.

Signs:
- Cause reports `System.gc()` or explicit request.
- Event occurs after a specific operation, such as export, cache cleanup, or a library call.
- Full GC occurs despite no clear allocation pressure on the heap.

Locate callers via:
- JFR if explicit GC events are recorded.
- Code search across application/libraries.
- Logs around the event timestamp.
- Profiling or stack traces in suitable recordings.

Do not disable explicit GC before knowing who calls it and why. Some environments or libraries may rely on that request, even though depending on explicit GC is generally poor design.

### 4.7. Metaspace and Class Unloading

Growing class metadata can trigger GC to attempt class unloading. Causes like `Metadata GC Threshold` do not automatically mean Full GC. They merely indicate metadata hit a processing threshold.

If Metaspace continues growing:
- Check class loading/unloading counts.
- Inspect class loader statistics.
- Look for class loader leaks.
- Distinguish Metaspace OOME from Java heap OOME.

Do not mistake every GC triggered by a metadata threshold for a Full GC.

### 4.8. CPU-Starved Collector

Concurrent collectors need CPU for marking, relocation, and refinement. If a container is CPU-throttled or application threads saturate CPU, the collector may fail to finish in time.

Signs:
- Prolonged concurrent cycle durations.
- Rising allocation pressure while GC is running.
- G1 evacuation failure or Shenandoah degenerated/fallback events.
- CPU throttling rising simultaneously.
- Pauses are not the whole story; concurrent work is slowed down.

Remediation:
- Inspect CPU quota/cpuset and throttling.
- Lower concurrency or allocation bursts.
- Guarantee CPU headroom for GC.
- Adjust worker counts only after measuring and confirming available CPU.

## 5. Reading GC Logs to Identify Full GC

On JDK 9 and later, use unified logging:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

If more detail is needed, debug level can be used over a controlled investigation window:

~~~shell
java -Xlog:gc*=debug,safepoint=debug:file=gc-debug.log:time,uptime,level,tags -jar service.jar
~~~

Valid tags and levels depend on the JDK. Check:

~~~shell
java -Xlog:help
~~~

Do not leave debug/trace enabled long term without evaluating log volume and overhead.

### 5.1. Illustrative Log Example

~~~text
[info][gc] GC(42) Pause Full (Allocation Failure) 7.8G->3.1G(8.0G) 2.450s
~~~

This is an abbreviated example to illustrate reading, not fixed output across every collector/JDK.

Interpretation:
- `GC(42)`: event identifier in the log.
- `Pause Full`: event logged as a Full GC pause.
- `Allocation Failure`: direct reported cause.
- `7.8G`: pre-collection heap occupancy in the example format.
- `3.1G`: post-collection occupancy.
- `8.0G`: heap capacity/maximum shown in the example.
- `2.450s`: pause duration per log line.

Heap dropping from 7.8G to 3.1G shows the collector reclaimed substantial memory. Still, ask why the heap reached 7.8G: allocation burst, large live set, heap sizing, or the collector failing to keep up?

### 5.2. Full GC Reclaiming Very Little Memory

Example:

~~~text
[info][gc] GC(43) Pause Full (Allocation Failure) 7.9G->7.6G(8.0G) 3.100s
~~~

If real logs show a similar trend repeatedly, the collector is finding few dead objects. Hypotheses:
- Live set is close to heap capacity.
- Object graphs are retained by caches/sessions/queues/static references.
- A memory leak exists.
- Max heap is insufficient for a legitimate working set.
- Object promotion or allocation patterns changed.

The next step is a heap dump and retained-object analysis, not simply raising GC frequency.

### 5.3. Full GC from Explicit Request

Example:

~~~text
[info][gc] GC(44) Pause Full (System.gc()) 4.2G->1.8G(8.0G) 1.900s
~~~

The cause indicates explicit GC. Locate the caller and determine whether it is needed. If from a library, inspect library configuration or version. If from a tool, check whether diagnostic actions are running at appropriate times.

### 5.4. G1 Evacuation Failure

Illustrative example:

~~~text
[info][gc] GC(45) To-space exhausted
[info][gc] GC(45) Pause Full (G1 Compaction Pause) 7.9G->4.0G(8.0G) 2.700s
~~~

The `To-space exhausted` line shows G1 lacked enough destination space for planned evacuation. Full GC heap compaction can free space again, yet if the cause is an overly large live set or allocations exceeding reclamation speed, the issue will recur.

### 5.5. Do Not Look Only at Full GC Duration

Cross-check:
- Pause time.
- Time to reach safepoint.
- Concurrent phase duration.
- Pre-/post-GC heap occupancy.
- Event frequency.
- CPU and throttling.
- Request latency and timeouts.

A 2-second Full GC can directly cause request pauses. Yet a concurrent cycle dragging on for tens of seconds can create allocation pressure even with short pauses. Both must be evaluated against the workload.

## 6. Distinguishing GC Pause from Safepoint Delay

GC pause and time waiting to reach a safepoint are related, not identical quantities.

When the JVM needs a stop-the-world pause:
1. The JVM requests Java threads to reach a safepoint.
2. Some threads may take time to reach the safepoint.
3. Once threads are stopped, the VM performs GC work.
4. The JVM resumes application threads.

Safepoint logs can show synchronization time before the VM operation starts and the time the operation runs. If user-observed total time exceeds the GC work portion, examine safepoint synchronization and resume time too.

Enable logging:

~~~shell
-Xlog:safepoint=info
~~~

If a Full GC pause is long, separate:
- Time the VM requested threads to stop.
- Time threads actually took to reach the safepoint.
- Time for the GC operation.
- Resume time.

Threads executing native code or code with sparse safepoint polling can affect time to safepoint. Do not blame every delay on the GC algorithm.

## 7. Combining JFR and Metrics

JFR helps align GC events with CPU, allocation, thread, and latency timelines.

Start a recording:

~~~shell
jcmd <pid> JFR.start name=full-gc-analysis settings=profile duration=180s filename=full-gc-analysis.jfr
~~~

Inspect summary and metadata:

~~~shell
jfr summary full-gc-analysis.jfr
jfr metadata full-gc-analysis.jfr
~~~

Print available GC events in the recording:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent full-gc-analysis.jfr
~~~

Event names and defaults depend on JDK/settings. Check metadata before filtering.

Metrics to align:
- Heap used/committed/max.
- Old generation occupancy or old regions.
- Allocation rate.
- Post-collection live set.
- GC pauses and concurrent cycle durations.
- CPU usage, throttling, and GC worker activity.
- Request p95/p99/p999.
- Timeouts, retries, and error rates.
- Metaspace and direct-buffer usage if process memory rises.

JFR does not automatically reveal the root cause of every Full GC. Use it to build a timeline, then pick heap dumps, class-loader stats, or native-memory diagnostics per your hypothesis.

## 8. When Is a Heap Dump Needed?

A heap dump is useful when Full GC reclaims little memory or the post-GC live set grows across multiple cycles. Analyze:
- Dominator tree.
- Retained heap.
- Paths to GC Roots.
- Caches, queues, sessions, and static collections.
- `ThreadLocal` and executor tasks.
- Object graphs retaining data longer than expected.

Creating a heap dump can cause pauses, consume large disk space, and capture sensitive data. Execute under control, protect the file, and avoid unnecessary repeated dumps in production.

If a class loader leak is suspected, inspect class loader statistics and Metaspace/NMT because heap dumps do not contain all native class metadata.

## 9. Diagnosing by Collector

### 9.1. Serial or Parallel: Repeated Full GCs

Workflow:
1. Verify collector and JDK.
2. Read the cause: `Allocation Failure` vs. `System.gc()`.
3. Compare pre-/post-GC occupancy.
4. If post-GC occupancy is high, take a heap dump and locate retained objects.
5. If post-GC occupancy is low yet Full GC returns quickly, measure allocation rate and promotion pressure.
6. Check heap sizing, CPU, and workload.
7. Benchmark one change at a time.

### 9.2. G1: To-Space Exhausted or Evacuation Failure

Workflow:
1. Verify the event preceding Full GC was a young/mixed evacuation pause.
2. Look for `To-space exhausted`/`Evacuation Failure` in logs.
3. Inspect heap occupancy and old regions.
4. Verify whether concurrent marking started early enough.
5. Measure humongous allocations and region pressure.
6. Check CPU throttling and GC worker utilization.
7. Evaluate heap headroom, live set, and allocation rate.
8. Only then experiment with G1 reserve/marking thresholds or heap size.

Do not use `G1ReservePercent` as a blanket fix. Higher reserve can lower evacuation failure risk, yet shrinks heap usable by the application. All tuning must rest on logs and benchmarks.

### 9.3. Legacy CMS: Concurrent Mode Failure

Workflow:
1. Confirm the runtime is genuinely still using CMS.
2. Look for `Concurrent Mode Failure` or `Promotion Failure`.
3. Inspect old generation occupancy, fragmentation, and promotion rate.
4. Check how much headroom remained in old generation when the CMS cycle began.
5. Inspect allocation rate and CPU.
6. Plan an upgrade away from CMS since the collector was removed from JDK 14 onward.

### 9.4. ZGC: Prolonged Concurrent Cycles or Allocation Stalls

Workflow:
1. Identify young/old cycles and generations.
2. Read pause phases separately from concurrent phases.
3. Measure allocation rate and live set.
4. Check CPU headroom/throttling.
5. Verify whether the heap has enough room for relocation and allocation.
6. Correlate JFR with latency and error rates.
7. Do not label every cycle an STW Full GC.

### 9.5. Shenandoah: Degenerated or Full GC Fallback

Workflow:
1. Distinguish concurrent cycles, degenerated GCs, and Full GCs.
2. Read the cause and phase where the collector fell back to STW.
3. Measure allocation rate, heap headroom, and CPU.
4. Inspect live set, evacuation progress, and pacing.
5. If fallbacks repeat, review heap sizing, workload, and JDK/vendor build.
6. Benchmark changes before rolling out broadly.

## 10. Cause and Remediation Matrix

| Evidence | Priority Hypothesis | Investigation/Remediation Action |
|---|---|---|
| Full GC from `System.gc()` | Explicit GC from app/library/tool | Locate caller; consider explicit-GC config after understanding semantics |
| Full GC from `Allocation Failure`, low post-GC heap | Allocation burst or insufficient heap headroom | Measure allocation rate, batch size, concurrency, and heap |
| Full GC from `Allocation Failure`, high post-GC heap | Large live set or leak | Heap dump, dominator tree, GC roots |
| G1 `To-space exhausted` | Insufficient evacuation destination | Check live set, reserve, marking timing, CPU, and heap headroom |
| G1 humongous pressure | Large objects/region fragmentation | Measure object sizes, humongous regions, and payload strategy |
| CMS `Concurrent Mode Failure` | Concurrent cycle fell behind | Check old-gen headroom, allocation, CPU; plan migration |
| Repeated Shenandoah degenerated cycles | Concurrent work failed to finish | Check CPU, allocation rate, headroom, and live set |
| Metaspace grows with class count | Dynamic class loading or loader leak | `ClassLoadingMXBean`, classloader stats, NMT, and heap dump |
| CPU throttling rises during concurrent cycle | GC starved of CPU | Adjust quota/concurrency after measuring |
| Low heap used yet container OOM | Native/off-heap pressure | NMT, direct/mapped pools, RSS, and cgroup metrics |

## 11. Approaches Likely to Backfire

### 11.1. Only Increasing `-Xmx`

Growing the heap can help if a legitimate working set exceeds current configuration and the container has enough memory. However, it does not fix:
- Object retention leaks.
- Overly high allocation rates.
- Continuous explicit GCs.
- Native memory exhaustion.
- CPU starvation.
- Workload-driven evacuation/fragmentation.

Increasing `-Xmx` can also push the process over the container limit when combined with metaspace, thread stacks, direct buffers, and native libraries.

### 11.2. Disabling Explicit GC Without Finding the Caller

`DisableExplicitGC` can ignore `System.gc()` calls, yet does not stop GCs caused by allocation pressure. If a library invokes explicit GC to free resources under its own assumptions, disabling it can expose a different problem. Find the caller first.

### 11.3. Unconditionally Raising GC Worker Counts

More workers can improve GC throughput when CPU has headroom. Yet if a container is already throttled, adding workers can intensify CPU contention between application and GC, worsening tail latency.

### 11.4. Switching Collectors Without Holding Workload Constant

Comparing G1 and ZGC across runs with different heaps, CPU quotas, traffic, and downstreams yields unreliable conclusions. Hold conditions identical and measure throughput, latency, allocations, pauses, and CPU.

## 12. Practical Investigation Examples

### 12.1. G1 Full GC After Peak Hours

Situation:
- Young GC frequency rose as traffic climbed.
- Mixed collections reclaimed few old regions.
- Logs recorded `To-space exhausted`.
- Afterward, an STW Full GC appeared.
- Post-GC heap dropped substantially, yet traffic remained high.

Hypotheses:
- Allocation burst and old live set left G1 short on evacuation headroom.
- Concurrent marking or mixed collections failed to reclaim fast enough.
- CPU quota may have slowed concurrent work.

Checks:
1. Compare allocation rate and CPU throttling.
2. Inspect humongous region occupancy.
3. Check when concurrent mark started.
4. Compare post-Full-GC live set against baseline.
5. Test lowering concurrency/batches or raising heap within the container budget.
6. Re-measure under the same load.

### 12.2. Parallel Full GC Every Few Minutes

Situation:
- Cause was `Allocation Failure`.
- Full GC pauses were long.
- Heap dropped from near max to significantly lower.
- Repeated every few minutes.

Hypotheses:
- High allocation rate, or unsuitable old-generation capacity/heap sizing.
- Workload may create many temporary objects without necessarily leaking.

Checks:
1. JFR allocation profile.
2. Young GC frequency and promotion.
3. Heap occupancy after each Full GC.
4. Throughput and CPU.
5. Reduce object churn or adjust heap/collector after benchmarking.

### 12.3. Full GC Reclaiming Almost Nothing

Situation:
- Heap near max.
- Multi-second Full GC pauses.
- Post-GC occupancy dropped only slightly.
- Live object count or retained heap kept rising.

Hypotheses:
- Live set near heap max.
- Caches/sessions/queues retaining data.
- Memory leak or legitimate workload needing a larger heap.

Checks:
1. Heap dump.
2. Dominator tree and Path to GC Roots.
3. Cache eviction, session expiration, and queue backlogs.
4. Compare dumps across two timestamps.
5. Fix retention before enlarging the heap.

### 12.4. Full GC Occurring When Heap Is Still Low

Situation:
- Heap occupancy not high.
- Cause was `System.gc()`.
- Full GC caused a large pause.

Hypotheses:
- Explicit GC from a library, framework, tool, or business code.

Checks:
1. JFR and logs around the timestamp.
2. Search `System.gc()`/`Runtime.gc()` in code/dependencies.
3. Check monitoring tools or heap inspections.
4. Determine whether explicit resource lifecycles can replace it.
5. Adjust explicit-GC policy only after verifying.

## 13. End-to-End Full GC Evaluation Workflow

1. **Verify the runtime:** JDK vendor/version/build, collector, flags, max heap, and container limits.
2. **Identify the event:** Full GC, young/mixed pause, concurrent cycle, degenerated GC, or explicit GC.
3. **Read the cause:** `Allocation Failure`, `System.gc()`, evacuation failure, or another cause.
4. **Measure the pause:** duration, safepoint synchronization, and VM operation time.
5. **Compare heap:** pre-/post-occupancy, live set, and rate of regrowth.
6. **Review history:** Full GC frequency and correlation with traffic/deploys/batches.
7. **Correlate JFR:** allocations, GC phases, CPU, threads, I/O, and monitor contention.
8. **Check CPU:** quota, throttling, and GC worker activity.
9. **Pick the next tool:** heap dump for retention; classloader stats for Metaspace; NMT/RSS for native memory.
10. **Hypothesize per collector:** G1 evacuation, CMS concurrent failure, Shenandoah degenerated, ZGC allocation pressure, or Serial/Parallel old-gen pressure.
11. **Change one factor:** heap, workload, concurrency, resource lifecycle, or collector flag.
12. **Re-benchmark:** same workload and conditions; measure throughput, p95/p99/p999, CPU, heap, and GC.
13. **Verify long-term:** confirm Full GC frequency and post-GC live set stay stable across peak hours.
14. **Preserve evidence:** GC logs, JFR, heap dumps/NMT when needed, and runtime configuration.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Every collector defines Full GC identically | Event names and semantics depend on collector/JDK |
| G1 Mixed GC is a Full GC | Mixed GC collects young and part of old regions; Full GC is a global fallback |
| ZGC concurrent cycle is an STW Full GC | ZGC performs most work concurrently; read phases and pauses separately |
| Shenandoah degenerated GC is always a Full GC | Degenerated GC is one STW fallback form; Full GC is a separate fallback path |
| Cause `Allocation Failure` proves the heap is too small | It is the direct trigger; analyze live set, allocation, CPU, and headroom |
| `System.gc()` is the only cause | Full GC can stem from allocation/evacuation/old-gen pressure |
| `Metadata GC Threshold` always causes Full GC | It triggers metadata/class unloading processing, not automatically a Full GC |
| Full GC always resolves memory leaks | GC does not reclaim reachable objects |
| Sharp post-GC heap drop means no problem exists | Allocation bursts can still cause Full GCs to repeat |
| High post-GC heap guarantees a leak | It may be a legitimate working set or undersized heap max; inspect heap dumps and business logic |
| Pause duration equals total request latency | Safepoints, scheduling, I/O, and downstreams also impact latency |
| Increasing `-Xmx` always fixes Full GCs | It does not fix retention, native pressure, CPU starvation, or explicit GCs |
| Adding GC workers is always better | More workers can increase CPU contention |
| `DisableExplicitGC` prevents all Full GCs | It affects only explicit requests, not JVM-triggered GCs |
| CMS tuning applies to G1/ZGC | CMS was removed; each collector has distinct mechanisms and flags |

## 15. Key Takeaways

- Full GC is usually a broad collection or global fallback, though semantics depend on collector and JDK.
- Serial/Parallel typically run STW mark-compact Full GCs; Parallel uses multiple GC workers.
- G1 Mixed GC is normal post-concurrent-marking operation; G1 Full GC is an STW parallel compaction fallback.
- G1 `To-space exhausted`/`Evacuation Failure` suggests insufficient destination space to copy live objects.
- CMS was removed in JDK 14; `Concurrent Mode Failure` and `Promotion Failure` are historical CMS fallback markers.
- ZGC runs most work concurrently; analyze generations, cycles, and pauses rather than hunting for a traditional STW Full GC.
- Shenandoah distinguishes concurrent cycles, degenerated GCs, and Full GC fallbacks.
- Causes such as `Allocation Failure` or `System.gc()` are direct triggers, not yet root causes.
- Read pre-/post-occupancy to distinguish a high live set from allocation bursts.
- Use GC unified logging and safepoint logging to separate GC work from time to safepoint.
- Correlate JFR with CPU, allocations, threads, and latency; use heap dumps when object retention must be located.
- Do not raise `-Xmx`, disable explicit GC, or add workers before identifying the cause and memory/CPU budgets.
- Evaluate on the same workload, measuring pauses, throughput, tail latency, live set, CPU, and Full GC frequency.

When seeing a Full GC, identify the collector first, then read the cause and reclamation efficiency. A Full GC from an explicit request requires locating the caller; a G1 Full GC after `To-space exhausted` requires inspecting evacuation headroom; a CMS `Concurrent Mode Failure` requires examining old-generation pressure; while ZGC and Shenandoah must be analyzed through their concurrent/degenerated phases. Only by linking the event to heap, CPU, and workload can the right fix be selected.

## References

- Java Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- HotSpot Unified Logging: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- JEP 307 — Parallel Full GC for G1: https://openjdk.org/jeps/307
- JEP 291 — Deprecate the Concurrent Mark Sweep (CMS) Garbage Collector: https://openjdk.org/jeps/291
- JEP 363 — Remove the Concurrent Mark Sweep (CMS) Garbage Collector: https://openjdk.org/jeps/363
- JFR API documentation: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
