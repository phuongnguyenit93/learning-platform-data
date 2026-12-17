# Distinguishing GC Pressure, Memory Leaks, and Undersized Heap

In module **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management**, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation lifecycles, reclamation, timeouts, and load limits; and monitor JVM/container metrics to diagnose bottlenecks or leaks. When the heap climbs, GC runs frequently, or the application hits `OutOfMemoryError`, you must distinguish three common causes: **GC pressure**, **memory leaks**, and **an undersized heap**. They can produce similar symptoms while requiring different fixes.

GC pressure describes collection overhead caused by heavy allocation, large object retention, or tight collector headroom. A memory leak occurs when the application retains references to unneeded objects, keeping them alive and uncollectable. An undersized heap occurs when maximum heap capacity cannot fit the legitimate working set and allocation demands of the expected workload. A system can exhibit more than one issue at once—for example, a leak pushes the live set upward until the heap becomes undersized.

## 1. Foundations: allocation, reachability, and garbage collection

### How are objects allocated and collected?

In the JVM, normal objects are allocated on the heap. When the application creates a new object, the JVM finds suitable space and updates allocator state. When an object is no longer reachable from GC roots under the collector's rules, its memory can be reclaimed during a GC cycle.

GC roots typically include references from active thread stacks, static fields, JNI references, and certain internal JVM structures. An object stays reachable as long as a reference path exists from a root to it, even if the application has no intention of using it again. GC cannot tell which objects are "no longer needed by business logic"; it relies strictly on reachability.

For example, a static `Map` holds millions of objects by key even though the application no longer needs old entries. Those entries remain reachable from the static field, so GC is not allowed to reclaim them. This is application-level reference retention causing a memory leak.

### Heap and collector types

Many HotSpot collectors use a generational model, where new objects are normally allocated in the young generation. Objects surviving collections may be promoted to the old generation. Specific memory regions, object movement, and collection policies depend on the collector and JVM version.

With G1, the heap is partitioned into regions and the collector selects region sets to collect; do not rigidly apply the Eden/Survivor/Old model in the exact same way across every collector. ZGC and Shenandoah use different concurrent relocation/compaction mechanisms than G1. Consequently, when reading metrics, know which collector is running and understand its event names in GC logs.

### Quantities to distinguish

| Quantity | Meaning | Used to answer |
|---|---|---|
| Heap used | Amount of heap currently in use at measurement time | How much heap is occupied right now? |
| Heap committed | Amount of heap the JVM has committed and can use | How much heap space has the JVM committed? |
| Heap max | Maximum heap limit the JVM is permitted to use | How large can the heap grow? |
| Live set / post-GC occupancy | Amount of live objects after a chosen collection cycle | How many objects are still retained? |
| Allocation rate | Speed of new object allocation | How fast is the app creating objects? |
| Promotion rate | Speed at which objects move to longer-lived regions per collector | How much data survives long enough to be retained? |
| GC pause | Duration the application is stopped or impacted by GC phases | How does GC impact latency? |

`Heap used` rises and falls across cycles. `Committed` can exceed used and does not necessarily drop immediately after GC. `Max` is a configured/runtime ceiling, not active heap usage. With concurrent or incremental collectors, "post-GC occupancy" must be interpreted relative to the specific cycle type; not every cycle collects the entire heap.

`Heap used` at an arbitrary moment can include unreachable objects not yet collected. Thus, a single `heap used` snapshot does not reveal the live set. `Committed` also does not mean all of it is resident in RAM; committing/uncommitting and resident levels depend on the JVM, collector, and OS.

## 2. What is GC pressure?

**GC pressure** is a condition where allocation and garbage collection incur significant costs in CPU, pause time, or throughput. GC pressure can occur even when the application has no memory leak.

Common causes:

- High allocation rate from creating temporary objects in loops, serialization, parsing, mapping, or collection processing.
- Large working set forcing the collector to scan, mark, or move many objects.
- Objects living longer than expected and getting promoted, increasing work in old/long-lived regions.
- Oversized batches, queues, or concurrency causing many objects to coexist.
- Large payloads creating multiple heap copies.
- Low heap headroom forcing frequent GC to free space for upcoming allocations.
- Collector or GC configuration ill-suited for the workload's latency/throughput targets.

GC pressure is not synonymous with a memory leak. An application can allocate hundreds of MB of temporary objects per second, yet after each young GC most disappear and the live set stays flat. In that case, GC pressure is high due to allocation churn without abnormal object retention.

### Common signs

- Frequent young/minor GCs and high allocation rate.
- CPU time spent on GC rises while CPU available for business logic falls.
- Pause times or total GC time increase; p95/p99 latency may degrade.
- Allocation stalls or longer allocation times when free heap regions run low.
- High promotion rate or rapid old-generation growth when workloads hold objects long-term.
- Throughput fails to scale proportionally as concurrency rises.

Correlate these signs with the active collector. For example, G1 has young, mixed, and concurrent marking cycles; ZGC/Shenandoah have different concurrent phases. A solitary "GC count" figure is insufficient to conclude the application is under GC pressure.

## 3. What is a memory leak?

A **memory leak** in Java occurs when objects are no longer needed for business logic yet remain reachable through persistent references. GC operates properly according to reachability, yet cannot reclaim those objects.

Leaks typically surface over time: live set after equivalent collection cycles climbs steadily over hours/days or across repeated processing iterations. As live set grows, heap headroom shrinks; eventually GC runs constantly and the application hits `OutOfMemoryError`.

### Common leak patterns

**Unbounded collections or caches**

```java
import java.util.HashMap;
import java.util.Map;

public final class RequestHistory {
    private static final Map<String, RequestInfo> HISTORY = new HashMap<>();

    public void record(String id, RequestInfo info) {
        HISTORY.put(id, info); // no size bound or eviction
    }
}
```

If keys are never evicted, the map keeps `RequestInfo` and its entire referenced object graph alive. Use caches with size bounds, TTL/expiry, or eviction policies matched to business requirements.

**Listeners/callbacks not deregistered**

An object registers a listener on an event bus or long-lived framework. If not unregistered when the component's lifecycle ends, the event bus can keep the listener and everything it references alive.

**ThreadLocal not cleared**

Thread pools reuse worker threads. `ThreadLocal` values can persist for the thread's lifetime if `remove()` is not called at the proper lifecycle boundary, keeping objects from past requests alive.

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

public void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

**Queues or executors accumulating tasks**

Producers generate tasks faster than consumers process them. Unbounded queues retain tasks, closures, and payloads; even though each task would finish eventually, the backlog can inflate the heap dramatically. Use bounded queues, concurrency limits, and backpressure.

**ClassLoader leaks**

Hot-deploy applications or plugin systems can hold references to classes, threads, `ThreadLocal`, static registries, or drivers belonging to an old classloader. The old classloader cannot be collected because a reference path remains from a long-lived root.

**Object accumulation in sessions/persistence contexts**

ORMs can retain loaded entities in a session. If a job processes hundreds of thousands of entities without bounding or clearing the persistence context, heap grows with the count of managed entities.

### Leaks do not have to be inside the Java heap

Native/direct memory resources, JNI allocations, memory-mapped regions, thread stacks, socket buffers, or native libraries can grow without showing up in a heap dump. Distinguish Java heap leaks from native/off-heap leaks and container-level memory pressure.

## 4. What is an undersized heap?

An undersized heap occurs when `-Xmx` or the effective heap limit cannot accommodate the legitimate live set, peak working set, and headroom needed for the collector to operate efficiently.

For example, a service needs to hold a 2.5 GiB valid cache, 1 GiB of concurrent processing working set, plus temporary objects and GC headroom. If heap max is only 3 GiB, the collector may have to run constantly even with zero leaks. Raising the heap can help if the container has budget and the cache/working set is legitimate.

### Common signs

- Heap after appropriate collection cycles is stable yet always near `Xmx`.
- Allocation rate is unremarkable, yet the gap between live set and heap max is tiny.
- GC runs frequently under normal load, or a minor burst immediately pushes heap to the ceiling.
- Raising `Xmx` within container limits lowers GC pressure and improves latency while the live set stays steady.
- No continuous upward trend in live set over time under the same workload.

An undersized heap is a conclusion that must be verified. If the live set keeps rising over time, merely raising `Xmx` only delays OOM without fixing the underlying leak.

## 5. Comparing the three conditions

| Observation | Allocation-driven GC pressure | Memory leak / abnormal retention | Undersized heap |
|---|---|---|---|
| Allocation rate | Usually high | Can be normal or high | Can be normal or high for the workload |
| Live set after equivalent GC cycles | Usually stable | Climbs steadily over time | Stable yet near the limit |
| Heap used before GC | Swings widely with allocations | Rising baseline trend | Frequently hits threshold rapidly |
| GC frequency | Can be high | Rises as live set expands | High due to low headroom |
| GC CPU | Can rise from heavy temporary objects | Rises when scanning a large live set | Rises from lack of breathing room |
| Heap dump | Many temporary objects or allocation hotspots | Abnormal dominator/retention paths | Live objects may be legitimate and workload-appropriate |
| Remediation | Cut allocation churn / working set | Locate and sever unnecessary reference paths | Raise heap thoughtfully or shrink working set |

These columns are not mutually exclusive. A leak can inflate the live set, creating heap pressure. A small heap can make a normal allocation rate cause frequent GC. Pinpoint root causes using live-set trends, allocation profiles, heap dumps, and container budgets.

## 6. Reading heap over time: what happens after GC?

A sawtooth `heap used` chart normally reflects allocations filling the heap followed by GC reclaiming part of it and dropping `heap used`. The sawtooth shape by itself is not a sign of a leak.

Watch the **baseline after equivalent collection cycles**:

- If the baseline is flat while teeth are tightly packed and tall, lean toward allocation pressure or large batches/working sets.
- If the baseline climbs steadily across cycles under the same workload type, suspect object retention or a leak.
- If the baseline is flat yet hugging heap max, suspect insufficient heap headroom.
- If heap used is low while RSS/container memory is high, investigate direct/native memory, thread stacks, mmap, or kernel memory.

Do not compare arbitrary "post-GC" points casually. G1 mixed collections do not collect all old regions; concurrent collectors may still have cycles in flight; metric scrapes may not align with GC completion. Match against GC events/causes, collector type, timestamps, and corresponding occupancies.

A trustworthy trend requires identical conditions or workload normalization: request rate, batch size, cache entry counts, replica counts, retained data, and runtime duration. If business work or cache volume legitimately expands, a rising live set is not automatically a leak.

## 7. Metrics and logs to monitor

### JVM/GC metrics

| Metric | Diagnostic meaning |
|---|---|
| Heap used/committed/max | Active usage, committed capacity, and heap ceiling |
| Post-GC heap occupancy | Live-set trend and object retention level |
| Allocation rate | Speed of new object creation, helpful for spotting allocation churn |
| Promotion rate / old-gen occupancy | Long-lived objects, pressure in old or collector-equivalent regions |
| GC count and GC cause | Frequency and triggers of collection cycles |
| Pause duration p50/p95/p99 and total pause | Impact on latency and application stop time |
| Concurrent GC cycle duration | Cost and duration of collector phases running alongside the app |
| Allocation failure / evacuation failure / to-space exhausted | Signs the collector cannot keep up or lacks free regions, collector-dependent |
| Class histogram / retained size | Classes and object graphs holding memory |

### Off-heap metrics

- Direct buffer pool: count, total capacity, and memory used.
- Metaspace and compressed class space.
- Thread count and estimated thread stack footprint.
- Native memory by JVM category if Native Memory Tracking is enabled.
- Process RSS/working set and container memory usage/limit.
- Container OOM events, restart counts, and kernel OOM kills if present.

### Enabling GC logs on modern JDKs

With HotSpot JDK 9 and later, unified logging can be enabled with:

```bash
java \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar service.jar
```

Tag names and detail levels may differ across versions/collectors. GC logs reveal event types, causes, pause durations, heap before/after, and concurrent phases. Do not merely count `Pause` lines; distinguish young, mixed, full, concurrent cycles, and collector-specific events.

On older JDKs, logging flags may be `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`, and `-Xloggc:<file>`. Exact syntax depends on the JDK version.

## 8. Using JFR to separate allocation pressure from retention

Java Flight Recorder (JFR) can record allocation samples, object allocations by class/thread, GC events, pauses, threads, lock contention, and JVM activity. It works well for pinpointing where objects are created and correlating allocations with GC.

Launch the application with recording enabled:

```bash
java -XX:StartFlightRecording=filename=memory.jfr,settings=profile,dumponexit=true -jar service.jar
```

Or start a recording on a running process if JDK and attach permissions allow:

```bash
jcmd <PID> JFR.start name=memory settings=profile duration=120s filename=memory.jfr
```

JFR helps answer:

- Which classes are allocated most heavily?
- Which threads or call paths generate the most objects?
- When does allocation rate spike?
- How do GC pauses and concurrent cycles correlate with load?
- Is lock contention or thread behavior prolonging work and retaining objects longer?

JFR allocation sampling typically does not capture every single allocation like per-allocation instrumentation; understand sampling and recording settings before inferring exact byte totals. Use JFR to narrow the scope, then pair with heap histograms/dumps when analyzing live objects.

## 9. Heap histograms and heap dumps: finding retained objects

### Histograms

A heap histogram reports instance counts and total shallow size per class. It identifies classes accounting for high object counts/bytes, though shallow size excludes the referenced object graph.

```bash
jcmd <PID> GC.class_histogram
```

Histograms can incur significant cost depending on heap size and JVM. Run at an appropriate time and weigh impact before executing in production.

### Heap dumps

A heap dump captures objects and reference relationships at snapshot time. Use MAT or an equivalent tool to examine:

- Dominator tree and retained heap.
- Paths to GC roots.
- Objects holding large collections, caches, listeners, or classloaders.
- Instances of the same class accumulating over time.
- A small object retaining a vast graph via reference fields.

Generate a heap dump with:

```bash
jcmd <PID> GC.heap_dump /path/to/heap.hprof
```

Depending on the JVM, this command may request GC and cause a pause; dump files can be huge and contain sensitive heap data. Secure access permissions, disk capacity, storage procedures, and data policies before capturing. Avoid repeatedly triggering dumps when a system is already starved of resources.

### Reading dominators and retained heap

Shallow size is the direct size of one object. Retained heap is the amount of memory reclaimable if that object/dominator and objects exclusively held by it become unreachable. A `HashMap` has a tiny shallow size yet a huge retained heap because it holds millions of entries and object graphs.

In MAT, inspect the dominator tree and follow paths to GC roots to determine what retains the object. If the root is a static map, ThreadLocal, listener registry, or queue, audit lifecycles and eviction/cleanup policies. Do not delete objects inside a dump or infer a leak merely from high instance counts; verify whether those objects are still required by business logic.

## 10. Identifying an undersized heap via capacity planning

The heap must cover the legitimate live set, concurrent request/batch working sets, temporary objects between GC cycles, and collector headroom.

A rough sizing model:

\[
Xmx_{target} \geq L_{peak} + W_{transient} + H_{GC}
\]

Where:

- `L_peak` is the legitimate peak live set under target workload.
- `W_transient` is the added working set from concurrent requests, batches, queues, and concurrency.
- `H_GC` is the reserve space needed for allocations, evacuation/relocation, and load swings per collector.

Components can overlap; this is a mental model, not an exact additive formula for all collectors. Measure occupancy and peaks under representative load, then validate with burst/soak tests and explicit headroom.

### Sizing example

Suppose a service has a steady live set around 2.2 GiB after equivalent GC cycles. During peak hours, concurrent requests and batches add about 0.8 GiB of live objects; the collector needs additional working space to run efficiently. A 3 GiB heap max may lack headroom. If the container memory limit is 6 GiB and off-heap components measure around 1.5 GiB, you can test raising `Xmx` cautiously while preserving reserves for native memory and fluctuations.

Never set `Xmx` equal to the full container memory limit. Total process memory also includes metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, GC metadata, memory-mapped files, and native library footprints. Containers can be OOM-killed even while heap remains below `Xmx`.

## 11. Container and JVM memory budgets

A Java container needs an overall budget:

\[
M_{container} \approx M_{heap} + M_{metaspace} + M_{code} + M_{stacks} + M_{direct/native} + M_{other} + H
\]

Where `H` is headroom for variance, kernel-accounted memory, and unmodeled components. The formula is a capacity-planning framework; regions can commit/become resident over time and accounting depends on kernel/runtime.

| Component | Consumption source | How to observe |
|---|---|---|
| Java heap | Objects, collections, payloads, caches, queues | JVM heap metrics, GC logs, heap dumps |
| Metaspace/class space | Class metadata and classloaders | JMX/JVM metrics, `jcmd VM.classloader_stats` depending on JDK |
| Code cache | JIT-compiled code | JVM code cache metrics |
| Thread stacks | Platform thread and native thread stacks | Thread count, `-Xss` config, process/container memory |
| Direct/native memory | DirectByteBuffer, JNI, native libraries | BufferPoolMXBean, NMT, native profilers |
| GC/runtime structures | Card tables, remembered sets, mark bitmaps, collector metadata | GC logs, partial NMT, JVM metrics |
| Mapped files/kernel | mmap, socket buffers, and kernel regions charged to cgroup | RSS/PSS, cgroup memory metrics, OS tools |

`-Xmx` bounds only the Java heap. `-XX:MaxDirectMemorySize` can cap JVM-managed direct buffer memory under its mechanism, yet does not cover all native allocations. `-Xss` sets stack size per platform thread; increasing thread count grows memory footprint even if heap stays flat.

### Inspecting container memory

With cgroup v2, you can inspect:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

`memory.current` is memory currently billed to the cgroup, `memory.max` is the limit (or `max` if no hard limit is set), and `memory.events` can show events such as `oom` or `oom_kill`. Paths may vary by cgroup namespace/mount. Ensure you inspect the exact container/Pod cgroup.

`memory.current` can include anonymous memory, file cache, and other memory types per kernel accounting. For detailed breakdown, check `memory.stat`; do not assume the entire gap between RSS and heap is a native leak without separating memory categories.

## 12. Distinguishing Java heap OOM from container OOM

Not every "out of memory" failure is a heap leak.

| Symptom | Scope | Investigation direction |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | Java heap cannot satisfy allocation | Heap occupancy, live set, heap dump, GC logs, `Xmx` |
| `GC overhead limit exceeded` | JVM spends excessive time in GC while reclaiming too little under JVM rules | Live set, leak/retention, heap sizing, allocation pressure |
| `OutOfMemoryError: Metaspace` | Metaspace/class metadata | Classloaders, dynamic class generation, metaspace usage |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer memory against JVM limit | DirectBufferPool, buffer lifecycle, `MaxDirectMemorySize` |
| Native allocation failure | Native memory/JVM/OS cannot allocate | NMT, RSS, thread count, JNI/native libraries, OS limits |
| Container OOM-killed/restarted without clear Java OOME | Cgroup memory limit or host pressure | `memory.events`, kernel/container events, RSS, total memory budget |

If the kernel OOM killer terminates the process, the JVM may never get a chance to log a stack trace or write a heap dump. Inspect container status, exit codes, restart reasons, and platform kernel logs/monitoring.

## 13. Native Memory Tracking and direct buffers

Native Memory Tracking (NMT) tracks certain HotSpot-managed native memory groups. It must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Then inspect via:

```bash
jcmd <PID> VM.native_memory summary
```

NMT carries overhead and does not cover all memory used by every native library or the kernel. It supports trend analysis rather than exact total RSS. Choose `summary` or `detail` according to needs and acceptable cost.

Direct buffers can be monitored via `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d used=%d capacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

Track direct memory alongside heap and RSS. If heap is stable while direct buffer used or container memory climbs steadily, audit buffer lifecycles, reference counts, and native allocations.

## 14. Ordered diagnostic workflow

When GC runs frequently or memory climbs, follow a step-by-step order to avoid tweaking configs before knowing the cause:

1. **Determine incident scope:** Java heap, process RSS, direct/native memory, or container memory; check OOME, OOM kills, and restart events.
2. **Record configuration:** JDK, collector, `Xms`, `Xmx`, direct memory limit, thread count, container memory limit, and CPU limit.
3. **Correlate load:** request rate, concurrency, batch size, queue depth, payload size, cache size, and deploy timestamps.
4. **Read GC logs:** event types/causes, pauses, allocation/occupancy before and after, concurrent cycles, promotion, and signs of evacuation/allocation failure.
5. **Observe live set:** compare occupancy after equivalent cycles across multiple time windows under comparable workloads.
6. **Measure allocations:** use JFR to locate high-allocating classes/threads/call paths; distinguish allocation churn from object retention.
7. **Capture histograms/dumps when needed:** identify dominators, retained heap, and paths to GC roots; verify whether objects are still needed.
8. **Check native/container metrics:** inspect NMT, direct buffers, thread counts, RSS, and cgroup memory usage/events.
9. **Test one hypothesis:** cut allocations, bound caches/queues/concurrency, fix lifecycles, raise heap within budget, or adjust collector settings under control.
10. **Benchmark and soak-test:** compare throughput, p95/p99, GC CPU/pauses, live set, allocation rate, and container headroom before and after.

Do not force `System.gc()` to "check for leaks" in production. That command does not guarantee all unneeded objects are collected immediately and can trigger large pauses. Use GC logs, heap dumps, and profilers to verify reachability.

## 15. Choosing actions by confirmed root cause

| Confirmed root cause | Appropriate action | What to verify |
|---|---|---|
| High allocation churn | Cut intermediate objects, avoid payload copies, optimize parsing/serialization, use primitives or suitable structures where beneficial | Allocation rate, GC CPU/pauses, CPU time/request |
| Oversized batches/working set | Shrink page/batch sizes, stream, bound queues, bound concurrency | Peak heap, live set, throughput, processing time |
| Cache/collection leak | Bound size, TTL, eviction, cleanup, or drop references at lifecycle ends | Retained heap and post-load entry/object trends |
| Listener/ThreadLocal leak | Deregister/remove in cleanup/`finally`, shut down threads and executors cleanly | Paths to GC roots, thread count, live set |
| ORM holding entities | Flush/clear in appropriate batches, use projections or cursors | Persistence context size, post-GC heap, DB transactions |
| Heap max too small for valid live set | Raise `Xmx` within memory budget or shrink working set/cache/concurrency | GC frequency, latency, RSS, container headroom |
| Direct/native memory growing | Control buffer lifecycles, pool capacities, JNI/native allocations, thread stacks | NMT, BufferPoolMXBean, RSS, cgroup memory |
| Ill-suited collector | Evaluate collector/flags via SLO-driven benchmarks | Pause distribution, throughput, CPU, memory overhead |

Object pooling is not a default cure for GC pressure. Pools can keep objects alive longer, inflate live set, and create contention. Use only when allocation/benchmarks prove net gain and lifecycle/capacity are strictly bounded.

## 16. Three analysis scenario examples

### Scenario A: high allocation without a leak

An API creates many `String` instances, maps, and DTOs while parsing JSON. Heap used climbs quickly from 1 GiB to 3 GiB, then drops back near 1.2 GiB after young GC. The post-GC baseline stays flat throughout the load; JFR shows allocations concentrated in the parser and mapper. This points to allocation churn/GC pressure. Optimizing the parser, avoiding copies, and processing in chunks can lower allocations.

### Scenario B: live set climbs hour by hour

A service has a 4 GiB heap max. After equivalent GC cycles, occupancy climbs from 1.5 GiB to 2.1 GiB and then 3.2 GiB despite comparable request rates and cache workloads. Heap dumps show a static map storing objects keyed by request ID without eviction; the dominator tree confirms the map holds most retained heap. This is a memory leak/abnormal retention. Raising `Xmx` may delay failure but will not eliminate the reference path.

### Scenario C: stable live set hugging Xmx

A service holds valid caches and session data with a post-GC live set around 3.4 GiB. Heap max is only 3.6 GiB; as traffic rises, temporary objects quickly hit the heap ceiling and GC runs continuously. Live set does not climb over time, and heap dumps show no abnormal retention. This points to an undersized heap or oversized working set/concurrency. Test lowering concurrency/caches or raising `Xmx` within container budget, then re-benchmark.

## 17. Key takeaways

- GC pressure is high allocation/collection overhead; it can occur with a flat live set and zero leaks.
- A memory leak is unneeded objects remaining reachable; live set after equivalent collection cycles typically rises over time.
- An undersized heap lacks capacity for a valid live set, peak working set, and GC headroom; live set may be stable yet pressed against `Xmx`.
- Heap used, committed, max, live set, and allocation rate are distinct quantities; never conclude from a single heap chart.
- GC logs and JFR clarify GC types, pauses, allocations, and call paths; heap histograms/dumps reveal retained objects and paths to GC roots.
- Heap dumps and diagnostic commands can cause pauses, consume CPU/disk, and expose sensitive data; manage safely.
- `-Xmx` is not the container memory limit. Metaspace, code cache, thread stacks, direct/native memory, and kernel-accounted memory also draw from the budget.
- Distinguish Java heap OOME, direct/native OOM, and container OOM kills before picking a fix.
- Fix leaks by removing retention paths; lower GC pressure by cutting allocations/working sets; raise heap only when the container has headroom and the live set is legitimate.

Properly distinguishing GC pressure, memory leaks, and undersized heaps enables evidence-based remediation. Monitoring live set and allocations alongside GC logs, heap dumps, and container memory reveals whether the application creates objects too fast, holds objects too long, or simply needs more headroom for a valid workload.