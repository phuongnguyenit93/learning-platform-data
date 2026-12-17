# Tracking the Post-GC Live Set Across Multiple Load Cycles

A key indicator of a memory leak is that the amount of heap retained after garbage collection cycles grows steadily over time. When an application allocates objects during a load cycle, heap usage typically rises. After GC, many temporary objects are reclaimed and heap usage drops. What remains after collection roughly reflects the set of objects still retained at that moment. If this baseline grows after each equivalent load cycle and does not settle into a plateau, retention should be investigated.

You cannot conclude a leak from a single heap usage spike or a single GC that does not reduce heap much. Different collectors have different collection phases; young collections, mixed collections, concurrent cycles, and full GCs do not produce snapshots with the same semantics. Workloads, cache warming, class loading, thread creation, and business data can also legitimately increase the live set.

A reliable method is to measure after comparable collections, repeat the same workload, record the GC phase, and normalize by amount of work. Track trends across post-GC heap, object counts, allocations, cache/queue metrics, and native memory to distinguish leaks from legitimate growth or pressure outside the Java heap.

This lesson belongs to the **Memory Leak Analysis** chapter of module RUNTIME_JVM_RUNTIME. It focuses on designing post-GC live-set measurements across multiple load cycles, reading GC logs, using JMX/JFR/jcmd, and interpreting plateaus, slopes, and measurement limitations.

## 1. What Is the Post-GC Live Set?

### 1.1 Heap Usage Before and After Collection

During a load cycle, an application can allocate many objects:

~~~text
Heap used
   ^
   |            allocation burst
   |          /^^^^^^^^^^^^^^^^\
   |         /                  \
   |________/                    \____
   |                                 \___ post-GC level
   +----------------------------------------> time
~~~

Heap usage typically increases as allocation occurs. After collection, objects that are no longer reachable can be reclaimed and heap used drops. The heap still in use after an appropriate collection is referred to in this lesson as the **post-GC live-set level** or **post-GC baseline**.

This is an empirical indicator of the amount of retained objects, not a collector-independent number. Results depend on collection type, sampling timing, class unloading, reference processing, humongous objects, and implementation details.

### 1.2 Live Set, Retained Heap, and Committed Heap

Three concepts to distinguish:

| Concept | Meaning |
|---|---|
| Post-GC live-set level | Heap used observed after a specific collection or collection phase. |
| Retained heap | Memory that would become unreachable if an object/dominator were removed from the graph, per the heap analyzer's semantics. |
| Committed heap | Heap area the JVM has committed for use; not synonymous with the amount of live objects. |

The post-GC live-set level is a time-series metric of the entire heap. Retained heap is an object-graph analysis for finding objects that hold memory. Committed heap and RSS describe other aspects of memory allocation.

### 1.3 Not Every GC Produces the Same Measurement Point

A young GC primarily collects the young generation. An object in the old generation can continue occupying heap even though it is no longer held by the application, until the collector collects that region. With concurrent collectors, marking and reclamation can span multiple phases.

Therefore, do not take heap used after a young GC and compare it directly with heap used after a full GC to conclude a live-set trend. Record the collection type and only compare points with equivalent semantics.

## 2. Why Track Across Multiple Load Cycles?

### 2.1 One Snapshot Does Not Show a Trend

A single snapshot only shows state at one moment. It does not show:

- Whether the baseline heap is growing across cycles.
- Whether rising objects are temporary or held long-term.
- Whether growth is proportional to request volume.
- Whether a cache is warming up or has exceeded capacity.
- Whether objects are reclaimed after traffic stops.

Tracking multiple cycles lets you observe the baseline, growth rate, and whether a plateau is reached.

### 2.2 Three Common Trend Shapes

~~~text
Post-GC used
  ^
  |                    /---- Leak-like growth
  |                ___/
  |           ____/          /---- Plateau after warm-up
  |      ____/          ____/
  |_____/         _____/       \___ Temporary churn
  +------------------------------------> load cycles
~~~

- **Plateau:** the baseline rises initially and then stabilizes. This may be cache warming or data structures reaching steady state.
- **Linear growth:** the baseline continues rising with cycles or request volume. This may be unbounded retention or a leak.
- **Churn:** pre-GC heap rises sharply, but the post-GC level returns near baseline. The issue may lie in allocation rate/GC pressure rather than retained objects.

These are directional patterns. Equivalent workloads and GC phases are required before interpreting them.

### 2.3 Legitimate Growth Can Still Increase the Live Set

The live set can legitimately grow when:

- A cache warms up and gradually fills within its bounds.
- The application loads additional classes or plugins.
- A connection pool or thread pool expands to a steady level.
- The workload has higher data cardinality.
- A batch job holds results until completion.
- Sessions or business data are still within their valid lifetime.

To call something a leak, you must prove that objects are no longer needed by their lifecycle yet remain retained, or that a structure grows without the intended bound/eviction design.

## 3. Designing Comparable Measurements

### 3.1 Establishing a Baseline

Before running load:

1. Record the JDK vendor/version, collector, and heap flags.
2. Record heap max, committed heap, and container memory limits.
3. Start the application with a fixed configuration.
4. Complete the defined warm-up.
5. Wait for GC/traffic to stabilize.
6. Record the post-GC baseline along with timestamp, uptime, and collection type.

Do not take the baseline immediately after startup while classes, caches, connection pools, and JIT are still warming up, unless the primary goal is measuring startup retention.

### 3.2 Repeating the Same Load Cycle

A test cycle can include:

1. Sending a fixed number of requests at fixed concurrency.
2. Sustaining the workload for the chosen duration.
3. Stopping or reducing traffic according to the same rule.
4. Waiting for a comparable natural collection to occur.
5. Recording heap used after collection and GC type.
6. Recording request count, cache size, queue depth, and thread count.
7. Repeating the same cycle multiple times.

Do not compare a 10,000-request cycle against a 100,000-request cycle without normalizing by amount of work.

### 3.3 Controlling Variables

Keep steady or record:

- Request rate, total requests, and concurrency.
- Payload size, input data, and key distribution.
- Cache capacity, TTL, and eviction policy.
- Queue depth, consumer rate, and retry behavior.
- Thread/connection pool sizes.
- Feature flags and application configuration.
- JDK, GC, heap flags, and container limits.
- Warm-up, idle duration, and capture timing.

If a variable changes, account for its effect before comparing baselines.

### 3.4 Normalizing by Workload

When request counts differ across runs, you can compute the post-GC heap delta per request:

**Bytes per request = (later post-GC heap - baseline post-GC heap) / requests processed**

This is an approximate comparison metric, not the object size of a single request. If the workload has multiple request types, normalize by type or by an appropriate business unit.

### 3.5 Measuring When Load Stops

After the final load cycle, keep the application idle for a defined period and continue recording:

- Heap used after natural collections.
- Old-generation/tenured occupancy if exposed by the collector.
- Cache/queue/session counts.
- Thread and class loader counts.

If the baseline drops after idle/GC, the objects may have a finite lifecycle. If it does not drop, determine why they remain reachable. Do not repeatedly force full GCs just to make the chart look cleaner.

## 4. Reading Post-GC Levels by Collector

### 4.1 Generational Collectors

With generational collectors, young GC collects the young generation and can promote long-lived objects to the old generation. Heap used after a young GC therefore does not represent the entire heap live set.

To observe old/live occupancy trends:

- Record the collection type.
- Track old generation after mixed/old/full collections if provided by the collector.
- Compare after equivalent collection phases.
- Inspect promotion rate and allocation rate together.

### 4.2 G1

G1 collects by region. Young-only collections process young regions; mixed collections also collect a set of old regions. Heap used after young-only and mixed collections can differ substantially.

When reading G1:

- Distinguish young, mixed, and Full GC.
- Track pre/post-collection heap occupancy in GC logs.
- Watch old regions, humongous regions, and concurrent marking.
- Do not treat a single young pause as the sole reference point for the entire live set.

### 4.3 Concurrent Collectors

Some collectors perform marking or reclamation concurrently with the application. Heap used observed immediately after one phase may not reflect the settled state after the cycle completes.

Identify which event/phase marks collection cycle completion for your collector. Compare at the same point in the cycle and note the timing between phases.

### 4.4 Full GC

A Full GC is often a useful reference point to observe heap retained after a deep collection, but it can cause long pauses and alter application state. It is not a free periodic measurement tool.

Consider explicit full GCs only in test environments or investigative procedures whose impact has been evaluated. Do not repeatedly call `System.gc()` or `jcmd GC.run` in production to generate post-GC numbers.

## 5. Collecting Data with Unified GC Logging

### 5.1 Enabling GC Logs

On modern JDKs, use unified logging:

~~~bash
java -Xlog:gc*:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar service.jar
~~~

This example enables the GC event group, records timestamp/uptime/level/tags, and rotates files. Tag syntax and log levels can vary by JDK; check `java -Xlog:help` and test on the exact runtime.

If only general logging is needed:

~~~bash
java -Xlog:gc:file=/var/log/app/gc.log:time,uptime -jar service.jar
~~~

Do not enable overly verbose debug levels long-term without evaluating log volume and overhead.

### 5.2 Information to Extract

When reading logs, record for each collection:

- Timestamp and uptime.
- Collector/phase: young, mixed, concurrent, old, or full as reported by the collector.
- Heap used before and after collection.
- Heap committed/max if available.
- Young/old generation or region occupancy if available.
- Pause duration and concurrent phase duration.
- Promotion/evacuation/retained region indicators if reported by the collector.
- Metaspace/class unloading if investigating class growth.

Illustrative example output:

~~~text
[gc] GC(42) Pause Young ... 1200M->640M(2048M) 35.2ms
[gc] GC(57) Pause Mixed ... 1500M->710M(2048M) 48.1ms
[gc] GC(73) Pause Full ... 1600M->680M(2048M) 820.0ms
~~~

The lines above only illustrate how to read the format. Actual formats and phase names depend on the collector/JDK. Do not compare 640M after a young collection against 710M after a mixed collection as equivalent checkpoints if the collection semantics differ.

### 5.3 Reading Post-GC Trends

Create a summary table:

| Cycle | Collection phase | Heap before | Heap after | Requests | Cache entries |
|---:|---|---:|---:|---:|---:|
| 1 | Mixed | 1.4 GB | 620 MB | 50k | 120k |
| 2 | Mixed | 1.6 GB | 690 MB | 50k | 135k |
| 3 | Mixed | 1.8 GB | 760 MB | 50k | 150k |
| 4 | Mixed | 2.0 GB | 830 MB | 50k | 165k |

This example shows the post-GC level growing by about 70 MB per cycle alongside growing cache entries. This is a signal to investigate cache/retention, but does not prove a leak yet. The cache may be warming up or its capacity/TTL may be designed that way.

### 5.4 Do Not Treat Every GC Log Line as a Data Point

A GC log can contain multiple events for a single cycle, including pauses, concurrent phases, remark, cleanup, and auxiliary events. Define the appropriate collection completion point before recording a post-GC sample. Avoid counting the same cycle multiple times.

With concurrent collectors, you may need to track a completed cycle or reclaim phase rather than a single pause. Use the phase names and documentation for the exact collector to define the measurement point.

## 6. Observing Heap with jcmd

### 6.1 GC.heap_info

~~~bash
jcmd <pid> GC.heap_info
~~~

`GC.heap_info` provides heap information according to the JVM's capabilities, typically including heap capacity/used and collector-specific details. It is useful for a quick check of the current state, but a single run does not replace a series of post-GC observations.

### 6.2 VM.info and VM.flags

~~~bash
jcmd <pid> VM.info
jcmd <pid> VM.flags -all
~~~

Record the collector, heap sizing, flags, and runtime details. Two measurements should only be compared directly if the JDK, collector, and relevant configuration are equivalent.

### 6.3 Verifying Timing and Impact

`jcmd` sends a diagnostic command to a running JVM. Some commands are lightweight read-only queries; others such as histogram, heap dump, or explicit GC can have significant impact. Read the command's help and do not run commands that trigger a full GC as a periodic sampling method.

## 7. Using JMX to Track Post-GC Heap

### 7.1 MemoryMXBean

`MemoryMXBean` provides a heap usage snapshot:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();

long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
~~~

The `used`/`committed`/`max` values are snapshots at the time of the call. If a sampler runs randomly between two GC events, `used` may be a pre-collection or mid-phase value, not necessarily the post-GC level.

### 7.2 MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;

ManagementFactory.getMemoryPoolMXBeans().forEach(pool -> {
    var usage = pool.getUsage();
    var afterGc = pool.getCollectionUsage();
    System.out.printf(
            "%s used=%s collectionUsage=%s%n",
            pool.getName(), usage, afterGc);
});
~~~

`getCollectionUsage` can return `null` if the pool or JVM does not support it. Pool names and meanings depend on the collector; do not hardcode Eden/Old names if the application must run across multiple collectors.

### 7.3 Receiving GC Notifications

Some HotSpot GC MXBeans emit notifications containing GC information and memory usage before/after collection. You can use `com.sun.management.GarbageCollectionNotificationInfo` to collect right at the GC event instead of random polling.

Condensed example:

~~~java
import com.sun.management.GarbageCollectionNotificationInfo;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

for (GarbageCollectorMXBean gcBean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    if (gcBean instanceof NotificationEmitter) {
        NotificationEmitter emitter = (NotificationEmitter) gcBean;
        NotificationListener listener = (notification, handback) -> {
            if (!GarbageCollectionNotificationInfo.GARBAGE_COLLECTION_NOTIFICATION
                    .equals(notification.getType())) {
                return;
            }
            var info = GarbageCollectionNotificationInfo.from(
                    (CompositeData) notification.getUserData());
            var gcInfo = info.getGcInfo();
            var after = gcInfo.getMemoryUsageAfterGc();
            // Push only necessary data into a queue; avoid heavy work inside the listener.
            after.forEach((pool, usage) ->
                    metricsQueue.offer(new GcPoolSample(
                            info.getGcName(), pool, usage.getUsed())));
        };
        emitter.addNotificationListener(listener, null, null);
    }
}
~~~

This example uses a HotSpot/JDK extension API, which is not guaranteed to be supported by every JVM provider. `GcPoolSample` and `metricsQueue` are application-defined types/queues. The listener should do minimal work—do not serialize whole objects or write synchronous logs inside the callback.

Memory usage after GC from notifications lets you record per collection event and memory pool. Map pools to young/old groups according to the active collector; do not assume identical pool names across G1, Parallel, ZGC, and other collectors.

### 7.4 Metrics to Store

For each GC notification, you can store:

- GC name and action/cause.
- Start time, duration, and GC ID if provided by the API.
- Pool usage before/after.
- Notification receipt timestamp.
- Request count and application metrics near that time.

Keep time-series metrics with bounded cardinality. Do not create labels keyed by object, session, or request ID for each sample.

## 8. Using JFR to Correlate Collections and Workload

### 8.1 GC Events

JFR includes events related to garbage collection and heap summaries, such as `jdk.GarbageCollection` and `jdk.GCHeapSummary` on supported runtimes. Exact events, fields, and emission timing depend on the JDK.

Use JFR to correlate:

- GC start/end and duration.
- Pre/post-collection heap summary.
- Allocation pressure.
- Thread/CPU behavior.
- Application custom events or workload markers.

Check the runtime's event metadata and use `jfr summary`/`print` or JDK Mission Control to confirm which events are actually present in the recording.

### 8.2 Marking Workload Cycles

If the application can emit custom JFR events, record markers for:

- Cycle start.
- Cycle end.
- Total requests/batch items.
- Workload type.
- Aggregated cache size or queue depth.

Markers help link post-GC samples to the right load cycle. Do not record payloads, tokens, or personal data in custom events.

### 8.3 JFR Does Not Replace GC Logs

JFR provides an event timeline and deep correlation. GC logs remain useful for collector phase details, heap regions, and pause formats per logging configuration. Combining both sources gives visibility into both the baseline and how the collector reclaims memory.

## 9. Distinguishing Heap Growth from Native and Metaspace Growth

### 9.1 Heap Is Not All Process Memory

Process RSS can grow even when the post-GC Java heap is stable. Other regions include:

- Metaspace and class metadata.
- Code cache.
- Thread stacks.
- Direct buffers.
- JNI/native allocations.
- GC structures and JVM internal memory.
- Memory-mapped files and native libraries.

Do not call every case of rising RSS a Java heap leak.

### 9.2 Monitoring Metaspace and Class Loading

If post-GC heap is stable but process memory grows:

- Record Metaspace used/committed.
- Track loaded/unloaded class counts.
- Inspect class loader lifecycle.
- Read GC logs with metaspace details if needed.

A class loader leak can retain class metadata outside the Java heap; a heap dump can still help find object/class loader references, though it does not measure all of Metaspace.

### 9.3 Direct Buffers and Native Memory

Monitor `BufferPoolMXBean` for direct/mapped buffers:

~~~java
ManagementFactory.getPlatformMXBeans(
        java.lang.management.BufferPoolMXBean.class)
    .forEach(pool -> System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(), pool.getCount(),
            pool.getTotalCapacity(), pool.getMemoryUsed()));
~~~

Buffer pool metrics are helpful, though they are not total native memory. You can use Native Memory Tracking if the JVM is started with the appropriate flags, while cross-checking OS/cgroup metrics.

### 9.4 Thread Count and Stack Memory

If thread count grows across cycles, thread stacks and native thread structures can increase RSS. Monitor `ThreadMXBean` count, OS thread count, executor metrics, and thread lifecycle.

## 10. Interpreting Trends Across Multiple Cycles

### 10.1 Plateau After Warm-Up

If post-GC heap rises in the first few cycles and then stabilizes, the application may be filling caches, loading classes, or expanding pools to capacity. Verify with cache entries, class count, and pool size.

### 10.2 Near-Linear Growth

If the post-GC level increases after each equivalent load cycle, compute the slope:

**Growth per cycle = (final post-GC level - initial post-GC level) / number of cycle intervals**

Example:

| Cycle | Post-GC heap |
|---:|---:|
| 0 | 600 MB |
| 1 | 660 MB |
| 2 | 720 MB |
| 3 | 780 MB |
| 4 | 840 MB |

The baseline grows by about 60 MB per cycle. This signals increasing retention, but you must compare request volume, cache cardinality, collection type, and workload before calling it a leak.

### 10.3 Growth Proportional to Request Count

If every 100,000 requests increases post-GC heap by 50 MB, that works out to a delta of roughly 500 bytes/request. Repeat at multiple request volumes:

| Total requests | Post-GC heap delta | Delta/request |
|---:|---:|---:|
| 50,000 | 25 MB | 500 B |
| 100,000 | 50 MB | 500 B |
| 200,000 | 100 MB | 500 B |

This pattern suggests retained data grows with requests. However, key-based caches or valid sessions can also grow with the number of unique requests. Check eviction, TTL, and business logic.

### 10.4 Baseline Drops When Idle

If the baseline heap drops after the workload stops and collections finish, objects may have a finite lifetime. If it only drops partially, the remainder may be caches, singletons, sessions, or unintentionally retained objects.

Post-GC heap does not have to return to the exact initial baseline. Legitimate caches and runtime warm-up can establish a higher new baseline.

### 10.5 Watch Promotion and Old-Generation Occupancy

Young objects surviving multiple collections can be promoted. A temporary increase in old occupancy can be a result of promotion, not necessarily a leak. Observe after mixed/old collections or completed concurrent cycles and track the promotion rate.

## 11. Distinguishing Retention Leaks, Cache Growth, and Allocation Churn

| Symptom | Retention/leak | Legitimate cache growth | Allocation churn |
|---|---|---|---|
| Post-GC heap | Grows persistently, no plateau | Grows then reaches bound/plateau | Nearly stable |
| Cache size | May be unbounded | Grows during warm-up, has capacity/TTL | Does not necessarily grow |
| Allocation rate | May be high or normal | May be high during warm-up | Usually high |
| Pre-GC heap | Grows | Grows | Spikes sharply |
| Post-GC heap | Grows across cycles | Stabilizes after warm-up | Returns near baseline |
| After idle | Still holds unneeded objects | Holds cached portion per policy | Temporary objects reclaimed |

Patterns can overlap. For example, an unbounded cache is both cache growth and a retention defect. Cross-reference business requirements and the object graph.

## 12. Moving from Trends to Identifying the Object Owner

When the post-GC live set grows steadily across cycles:

1. Use GC logs/JFR to confirm the baseline and collection phases.
2. Use application metrics to find caches, queues, sessions, retries, or thread pools growing at the same time.
3. Capture a class histogram to find classes/arrays with growing counts or shallow bytes.
4. Capture a heap dump when the object graph is needed.
5. Use the dominator tree and path to GC roots to locate the owner/reference path.
6. Audit code lifecycle: cleanup, eviction, unregister, close, and remove.
7. Fix the root cause and repeat the same workload to verify the live set reaches a plateau.

Histograms and heap dumps answer different questions. Histograms help pick classes; heap dumps reveal the instance/reference graph. Post-GC trends help decide when to dig deeper.

## 13. Complete Practical Workflow

1. **Define the hypothesis:** heap leak, unbounded cache, backlog, or native memory?
2. **Fix the environment:** JDK, collector, heap flags, container limits, and build.
3. **Define the workload:** request mix, concurrency, payload, duration, and cycle count.
4. **Warm up:** wait for JIT, class loading, caches, and connection pools to stabilize per target.
5. **Enable telemetry:** unified GC logs, JMX notifications, or JFR GC events.
6. **Record baseline:** post-GC heap/pool usage, cache size, queue depth, and thread/class counts.
7. **Run cycle 1:** record request count, allocation/GC events, and post-GC level.
8. **Repeat cycles:** keep the workload and collection phase comparable.
9. **Measure idle recovery:** observe after traffic stops.
10. **Normalize:** compute delta/cycle and delta/request.
11. **Evaluate plateau/slope:** distinguish warm-up, bounded caches, churn, and retention.
12. **Escalate investigation:** histogram, heap dump, dominator, and GC-root path when needed.
13. **Identify owner:** locate the cache/queue/ThreadLocal/listener/static field/class loader or native reference.
14. **Fix and verify:** repeat the same workload, comparing the post-GC live set and application metrics.

## 14. Worked Example: Cache Growing Each Cycle

An API service runs four cycles of 50,000 requests each with identical concurrency and payload distribution. GC logs show that all measurement points are mixed collections after each load cycle completes:

| Cycle | Post-GC heap | Cache entries | Queue depth |
|---:|---:|---:|---:|
| 0 | 620 MB | 120,000 | 0 |
| 1 | 680 MB | 135,000 | 0 |
| 2 | 740 MB | 150,000 | 0 |
| 3 | 800 MB | 165,000 | 0 |
| 4 | 860 MB | 180,000 | 0 |

Post-GC heap increases by 60 MB and cache entries increase by 15,000 per cycle. Queue depth remains steady at 0. This suggests the cache is the growth source to inspect.

Next steps:

1. Confirm whether the cache intentionally stores unique keys per request.
2. Check capacity, TTL, eviction count, and key cardinality.
3. Inspect the histogram to identify growing cache entry/value classes.
4. Capture a heap dump and check the dominator/path to roots if needed to confirm the owner.
5. If the cache must be bounded, configure an appropriate weight/capacity or TTL.
6. Rerun four cycles with the same workload.

If the cache reaches capacity and post-GC heap stabilizes, it may be legitimate warm-up. If the cache continues growing without bound despite repeated workloads, fix the eviction/lifecycle. Illustrative figures do not represent any specific cache implementation.

## 15. Mistakes When Measuring the Live Set

| Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| Comparing post-young GC with post-full GC | The two collections have different reclamation scopes. | Record the phase and compare equivalent checkpoints. |
| Capturing only one snapshot | Cannot infer a trend. | Repeat multiple load cycles and an idle phase. |
| Comparing different workloads | Request mix/cardinality can legitimately change the live set. | Fix or normalize the workload. |
| Using committed heap as the live set | Committed is the capacity the JVM allocated for the heap, not live objects. | Use heap used after an appropriate collection. |
| Calling `System.gc()` repeatedly | Alters the workload and can cause large pauses. | Prefer natural GC/logs/notifications; explicit GC only in controlled experiments. |
| Drawing conclusions from RSS | RSS includes heap plus many native regions. | Track heap, Metaspace, buffers, threads, and OS metrics separately. |
| Immediately treating cache growth as a leak | A cache may be warming up or growing within valid capacity. | Cross-check TTL, capacity, eviction, and business requirements. |
| Tracking only average heap used | Averages hide the post-GC floor and peaks. | Store individual GC events and post-collection levels. |

## 16. Operational Checklist

- Record JDK vendor/version, collector, heap flags, and container limits.
- Define warm-up and workload cycles clearly.
- Keep request volume, concurrency, payload, and key cardinality steady.
- Record collection type/phase for every sample.
- Compare post-GC levels after phases with equivalent semantics.
- Track heap used, committed, old/pool usage, and pause time together.
- Correlate request count, cache size, queue depth, and thread count with each cycle.
- Repeat multiple cycles and include an idle period to observe recovery.
- Compute delta/cycle or delta/request when workloads differ.
- Use GC logs, JMX notifications, or JFR to collect at collection time.
- Do not repeatedly force full GCs in production just to generate samples.
- Distinguish Java heap from Metaspace, direct buffers, thread stacks, and native memory.
- Move to histograms/heap dumps when you need to find classes and reference owners.
- Verify the root cause with the same workload after fixing the lifecycle.

## 17. Key Takeaways

- The post-GC live-set level is heap used after a specific collection/collection phase, used as an empirical indicator of retained objects.
- Young, mixed, old, concurrent, and full collections do not create checkpoints with the same semantics.
- A single snapshot does not prove a leak; multiple equivalent load cycles and post-idle observations are needed.
- A plateau after warm-up can be a valid cache/pool; a persistently rising baseline signals retention to investigate.
- Normalizing by request or business unit helps compare workloads of different scales.
- Unified GC logs, JMX GC notifications, and JFR help tie heap usage to the exact collection event.
- `MemoryMXBean` polling is a call-time snapshot; GC notifications capture post-collection memory usage where supported by the JVM.
- `jcmd GC.heap_info` gives instantaneous state and does not replace time-series observations.
- Committed heap and RSS are not synonymous with the post-GC live set.
- RSS can grow due to Metaspace, direct buffers, thread stacks, or native allocations even when the Java heap is stable.
- Do not repeatedly trigger explicit full GCs in production just to generate metrics.
- When trends show retention, use histograms, heap dumps, dominators, and GC-root paths to identify the owner; fix the lifecycle and repeat the same workload to verify.
