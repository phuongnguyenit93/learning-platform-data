# Collecting Class Histograms and Comparing Across Time Points

When a JVM heap grows, a class histogram helps answer the first question: **which object types occupy the largest instance count and heap size at the time of measurement?** A histogram summarizes instance counts and total shallow size by class. Collecting multiple snapshots under a consistent procedure lets you see which classes grow steadily, which only rise during peak load and then drop, and which fail to return to baseline after work completes.

A class histogram is a fast screening tool in memory leak investigations. It does not explain why objects remain alive, what holds references to them, or which objects have large retained sizes. Therefore, read histograms over time, correlate them with workload, and use a heap dump when you need to trace reference paths to GC roots.

This lesson covers capturing histograms with JDK tools, interpreting the instance/bytes columns, comparing snapshots, normalizing growth by request count, and deciding the next investigation steps. This topic belongs to runtime resource management: monitoring heap, identifying object retention, distinguishing allocation growth from leaks, and handling memory pressure in JVMs/containers.

## Learning Objectives

After this lesson, learners can:

- Explain what a class histogram measures and the limitations of shallow size.
- Capture histograms using `jcmd` or `jmap` against the right JVM process.
- Distinguish live-object-only snapshots from snapshots that include uncollected objects.
- Compare instance counts and total bytes across multiple points in time.
- Normalize growth by time, completed requests, or units of work.
- Recognize transient spikes, steady growth, intentional cache growth, and retention leak indicators.
- Combine histograms with GC metrics, JFR, heap dumps, dominator trees, and paths to GC roots.
- Establish a controlled collection procedure to minimize impact on production.

## 1. What Is a Class Histogram?

A class histogram is a summary table of heap objects grouped by class. For each class, tools typically display:

- Instance count.
- Total shallow size of the instances.
- Class name.

Illustrative example:

~~~text
 num     #instances         #bytes  class name
------------------------------------------------
   1:        120000       19200000  byte[]
   2:         85000        6800000  java.lang.String
   3:         42000        4032000  com.example.Order
   4:         30000        2400000  java.util.HashMap$Node
   5:         10000        1600000  com.example.RequestContext
------------------------------------------------
Total:       287000       44000000
~~~

The numbers above are only an example to explain how to read the table, not benchmark results or alert thresholds.

A class histogram helps answer:

- Which classes have the most instances?
- Which classes occupy the largest total shallow bytes?
- Which classes increase in instance count across snapshots?
- Is growth concentrated in arrays, collections, domain objects, proxies, or internal objects?
- After load drops or requests complete, do object counts return near baseline?

A histogram does not directly answer:

- Which objects keep other objects alive?
- How much retained size does a class occupy?
- Are the objects still needed from a business perspective?
- At which stack trace do allocations occur?
- Are objects created rapidly and reclaimed quickly, or retained long-term?

Thus, a histogram is a tool for observing object distribution and change trends, not standalone proof to conclude a memory leak.

## 2. Shallow Size and Retained Size

The **#bytes** column in a histogram is the total shallow size of instances belonging to that class. Shallow size is the size of the object itself, including headers, fields, and alignment padding per the JVM's object representation. It does not add the sizes of referenced objects.

For example, a `RequestContext` may occupy only a few hundred bytes of shallow size while holding references to a large byte array, a list of items, and many other objects. A histogram might rank `RequestContext` low in bytes while placing byte arrays at the top of the table.

**Retained size** is the amount of memory that can be reclaimed if that object and the portion of the object graph depending solely on it are freed. Retained size is usually analyzed using a heap dump and dominator tree and cannot be inferred directly from the `#bytes` column of a class histogram.

| Metric | Meaning | Used For |
|---|---|---|
| Instance count | Number of objects of the class | Finding classes growing in count |
| Shallow bytes | Total direct size of objects of the class | Finding classes/arrays directly occupying significant heap |
| Retained size | Size of the object graph reclaimable if a dominator is removed | Finding objects retaining large heap |
| Allocation rate | Bytes or objects created per unit of time | Finding where many objects are created |
| Live set | Objects surviving after an appropriate collection cycle | Tracking memory truly being retained |

Do not use instance count as a proxy for size. A class with millions of small objects can have lower total bytes than a class with fewer instances that each hold large arrays. Nor should you use shallow bytes to conclude an object is the root cause: a small collection can retain a very large object graph.

## 3. Collecting Class Histograms with jcmd

`jcmd` is a JDK tool that sends diagnostic commands to a running JVM. To capture a histogram, first identify the exact JVM PID and use an account/permissions matching the target process.

List JVM processes visible to the tool:

~~~bash
jcmd -l
~~~

Check the command syntax supported by the exact running JDK:

~~~bash
jcmd <PID> help GC.class_histogram
~~~

Capture a histogram:

~~~bash
jcmd <PID> GC.class_histogram
~~~

In HotSpot, this command typically reports live objects; determining live objects may require a GC and can have a noticeable impact on the application. Syntax, options, and behavior can vary by JDK version. Always check the help output for the exact runtime before putting it into an operational procedure.

Some versions support the `-all` option to also include objects not yet determined to be live:

~~~bash
jcmd <PID> GC.class_histogram -all
~~~

A histogram including uncollected objects can be useful when inspecting total objects present at sampling time, but it is easily skewed by temporary objects that have become unreachable yet have not been collected by GC. Do not compare a live-only snapshot directly against an `-all` snapshot as if they were the same kind of data.

### Impact of Capturing a Histogram

Class histogram collection can be an expensive operation, especially with a large heap and high object count. Live-only snapshots may trigger or require a GC cycle depending on implementation. Impacts can include:

- Stop-the-world pauses or prolonged diagnostic processing time.
- Increased CPU usage while traversing the heap or performing GC.
- Elevated latency and delayed requests.
- Throughput degradation during collection.
- Slow or timed-out diagnostic commands when the process is overloaded.

Do not run live-only histograms continuously at high frequency in production. Choose an appropriate timing, frequency, and collection method; start in a staging environment or on a canary instance if the impact is unknown.

## 4. Collecting with jmap

`jmap` can also print a class histogram on some JDKs:

~~~bash
jmap -histo <PID>
~~~

Live mode is typically invoked as follows:

~~~bash
jmap -histo:live <PID>
~~~

`-histo:live` counts only live objects and may require a full GC before building the histogram. Options, support, and impact vary across JDKs. `jcmd` is generally the preferred diagnostic interface in modern HotSpot environments; do not assume every JDK build or runtime vendor provides the same `jmap` options.

Use the same tool, the same options, and the same live/all mode for every snapshot in a comparison. If you switch tools or options mid-way, document the difference clearly and do not treat the numbers as strictly equivalent.

## 5. Saving Snapshots with Metadata

A histogram is only meaningful when you know where and under what conditions it was taken. Each snapshot should carry minimum metadata:

- Capture timestamp and timezone.
- Host, container/pod, and PID or instance identifier.
- JDK vendor/version and relevant JVM configuration.
- Heap used, committed, max, and GC state near measurement time.
- Process uptime.
- Request rate, completed request count, and workload type.
- Load duration, user/worker count, and concurrency.
- Whether the histogram is live-only or `-all`.
- How long the diagnostic command took and whether it caused a pause/GC.

Example saving output on Linux:

~~~bash
date -Is > histo-t0.meta
jcmd <PID> VM.version >> histo-t0.meta
jcmd <PID> GC.heap_info >> histo-t0.meta
jcmd <PID> GC.class_histogram > histo-t0.txt
~~~

Commands must be run against the target JVM's PID. `GC.heap_info` and `GC.class_histogram` can also have their own overhead; do not assume they are completely free.

File names should reflect the instance and timestamp to avoid overwriting older snapshots. Do not store heap dumps or histograms containing sensitive data in public locations. Access permissions and retention must follow the system's security policy.

## 6. Multi-Snapshot Capture Procedure

A useful comparison requires at least two snapshots; three or more usually help distinguish trends better.

Reference procedure:

1. **Baseline:** start the application, complete warm-up, and bring the system to steady background load. Capture histogram T0.
2. **After workload:** run a defined workload with a known number of requests or tasks. Capture T1.
3. **After load drops:** stop the workload or wait for in-flight requests to complete; wait for an appropriate natural GC cycle, then capture T2.
4. **Repeat:** run the same workload again and capture T3 to check whether the pattern repeats.
5. **Correlate:** compare instance counts and bytes per class, post-GC heap usage, GC activity, and completed requests.

~~~mermaid
flowchart TD
    A[Startup and warm-up] --> B[Snapshot T0: baseline]
    B --> C[Run controlled workload]
    C --> D[Snapshot T1: after load]
    D --> E[Stop load and wait for requests to finish]
    E --> F[Wait for appropriate natural GC]
    F --> G[Snapshot T2: post-load]
    G --> H[Repeat the same workload]
    H --> I[Snapshot T3: verify repeatability]
    I --> J[Compare counts, bytes, and trends]
~~~

If snapshot T2 is captured immediately after T1 without allowing time for requests to finish or an appropriate GC, temporary objects may still remain in the heap. That does not prove a leak by itself.

Also note that forcing a full GC between every snapshot alters system behavior and can affect latency. If the goal is tracking the live set, use a consistent mode and record whether each sample required GC. If the goal is observing object allocation/retention under natural operation, combine GC logs, JFR, and less intrusive snapshots.

## 7. Comparing Histograms by Class

A class histogram typically has columns:

- `#instances`: instance count.
- `#bytes`: total shallow bytes.
- `class name`: class name.

When comparing T0 and T1, compute:

**Delta instances = instances(T1) − instances(T0)**

**Delta bytes = bytes(T1) − bytes(T0)**

If delta is positive, the class has more instances or shallow bytes at T1. If delta is negative, counts or direct size decreased. A delta of 0 does not mean no objects were created; object creation and reclamation may have balanced out.

Illustrative example:

| Class | T0 instances | T1 instances | Delta | T0 bytes | T1 bytes | Delta bytes |
|---|---:|---:|---:|---:|---:|---:|
| byte[] | 20,000 | 35,000 | +15,000 | 8 MiB | 18 MiB | +10 MiB |
| Order | 5,000 | 10,000 | +5,000 | 0.8 MiB | 1.6 MiB | +0.8 MiB |
| RequestContext | 1,000 | 9,000 | +8,000 | 0.2 MiB | 1.8 MiB | +1.6 MiB |
| HashMap$Node | 12,000 | 25,000 | +13,000 | 0.4 MiB | 0.9 MiB | +0.5 MiB |

The table uses hypothetical data. It shows `RequestContext` and `byte[]` increasing together, suggesting inspection of the request context object graph. However, you cannot yet conclude `RequestContext` is the owner retaining 10 MiB of `byte[]`; a heap dump is needed to inspect reference relationships.

### Negative Deltas Are Meaningful Too

If instance counts drop after load ends, that can indicate temporary objects were reclaimed. If a class rises at T1 but drops back near T0 at T2, that is a transient growth pattern common in allocation-heavy workloads.

If a class keeps rising at T2 and T3 across repeated similar workloads, investigate whether long-lived references, unbounded caches, or undrained backlogs exist.

## 8. Normalizing Growth by Workload

Two snapshots are only directly comparable when conditions are sufficiently similar. If T1 was taken after 10,000 requests and T2 after 100,000 requests, absolute deltas do not reflect object retention efficiency.

You can normalize:

**Byte growth per 1,000 requests = (bytes after − bytes before) / completed requests × 1,000**

Similarly, normalize instance count:

**Instance growth per 1,000 requests = (instances after − instances before) / completed requests × 1,000**

For example, if a class grows by 4 MiB after 20,000 requests:

**4 MiB / 20,000 × 1,000 = 0.2 MiB per 1,000 requests**

If the next run grows by 8 MiB after 40,000 requests, the rate remains 0.2 MiB/1,000 requests. This indicates growth proportional to request count; check whether it is an intentional cache, per-user/session state, or a per-request leak.

If growth after each workload burst does not drop while the system is idle and the baseline keeps shifting upward, retention risk is higher.

For background workloads, you can normalize by time:

**Byte growth rate = delta bytes / duration**

However, request count is usually more useful when workload varies with traffic. Choose a normalization unit that reflects actual work performed.

## 9. Distinguishing Transient Growth, Caching, and Memory Leaks

Not every growing class is a leak. Examine the trend across multiple time points and post-load behavior.

| Observed Pattern | Possible Interpretation | Verification Step |
|---|---|---|
| T0 low, T1 high, T2 returns near T0 | Temporary objects created during workload then reclaimed | Check allocation rate and GC |
| T0 low, T1 high, T2 stays high but stable | Cache, pool, or live set reached a new level | Check bounds and eviction policy |
| T0 < T1 < T2 < T3 despite comparable workload | Objects may be accumulating/retained progressively | Find path to GC roots and retained size |
| Instances grow while bytes grow little | Many small objects or nodes/entries | Inspect collections and object counts |
| Bytes grow sharply while instances grow little | Large objects or large arrays | Find array holders and retained graph |
| Heap histogram stable while process RSS grows | Native/direct/mapped memory or allocator | Use BufferPoolMXBean, NMT, and OS metrics |
| Proxy/generated classes grow after redeploy | Classloader or registry may be retained | Check classloader stats and heap dump |

A cache can legitimately grow up to its maximum size and then stabilize. A pool may keep idle buffers for reuse, preventing the live set from dropping back to the initial level. What matters is whether object retention matches the design and is bounded.

### Questions to Check Before Concluding a Leak

- Has the workload finished completely?
- Have requests, background tasks, and callbacks completed?
- Were snapshots taken under the same GC mode?
- Are caches/pools designed to retain those objects?
- Is there an eviction policy, TTL, or maximum size?
- Are request counts and run durations comparable across snapshots?
- Were there deployments, warm-up phases, or configuration changes between snapshots?
- Does the growing class actually retain significant heap, or does it merely have a small shallow size?

## 10. Reading Classes That Commonly Appear at the Top of Histograms

### Arrays: byte[], char[], Object Arrays

Arrays often occupy many bytes because they hold payload data directly. `byte[]` may represent response bodies, buffers, compressed data, files, serialization buffers, or network payloads. Object arrays may be backing arrays for collections.

If `byte[]` grows, find the objects holding the arrays using a heap dump. A histogram does not show which request, cache, or pool owns the arrays.

### Strings and Data Structures

Many `String`, map node, list node, or entry instances can indicate growing caches, registries, collections, or business data. `String` may share backing storage depending on JDK implementation; do not estimate exact memory by multiplying count by a fixed size.

### Domain Objects and Request Contexts

Classes like `Order`, `Session`, `RequestContext`, and `UserProfile` can increase during higher load. If they persist after requests finish, check static fields, listeners, callbacks, `ThreadLocal`, queues, and caches.

### Framework Internal Classes

Proxies, lambdas, reflection metadata, and internal objects can increase due to warm-up, dynamic class generation, or classloader churn. Distinguish bounded startup growth from continuous growth after each redeploy.

### Classes with the Same Name from Multiple Classloaders

Histograms may display entries by class name and are not always sufficient to distinguish same-named definitions from different classloaders. When a classloader leak is suspected, use a heap dump, classloader statistics, and paths to GC roots to determine which loader remains alive.

## 11. Complementary Tools When a Histogram Shows Growing Classes

A histogram shows which classes are growing; other tools help determine why.

### Heap Dump and Dominator Tree

Capture a heap dump once the trend has been reproduced:

~~~bash
jcmd <PID> GC.heap_dump /path/to/heap-after-load.hprof
~~~

Heap dumps can cause pauses, consume I/O, and require large disk space. Follow operational procedures, check disk space, and protect the file since heap dumps can contain sensitive data.

In Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Open the histogram to locate growing classes.
2. Inspect instance counts and retained heap.
3. Use the dominator tree to find objects retaining most of the graph.
4. Pick a representative instance and inspect Path to GC Roots.
5. Identify static fields, threads, ThreadLocals, listeners, executors, caches, or queues holding the object.
6. Cross-check against the owner and business lifecycle.

### JFR and Allocation Profiling

JFR helps identify where objects are created, which threads allocate them, and how the allocation rate fluctuates. If a histogram grows without a clear creation source, use allocation profiling to locate hot stack traces.

Distinguish between:

- Histogram: objects present at a snapshot.
- Allocation profile: objects created over an interval.
- Heap dump: reachable objects and reference paths.
- GC logs/metrics: when and how much reclamation occurs.

Combining these sources helps distinguish allocation churn from a retention leak.

### Repeated Class Histograms Over Time

Histogram capture can be automated on a sparse schedule or triggered during investigation. However, live-only commands can cause GC and pauses; do not run them every few seconds just to draw a chart. For routine monitoring, prefer low-overhead metrics such as heap usage, GC, allocation rate, and object counts from appropriate instrumentation; capture histograms only when there are signs requiring investigation.

## 12. Comparing with Tools or Spreadsheets

A histogram file can be parsed with scripts or spreadsheets. Regardless of tooling, normalize class names and join the two snapshots by class.

Steps:

1. Read the class name, instances, and bytes columns for T0.
2. Read the same three columns for T1.
3. Join by class name; a class appearing in only one snapshot has value 0 in the other.
4. Compute delta instances and delta bytes.
5. Sort by delta bytes descending to find classes contributing most to shallow byte growth.
6. Sort separately by delta instances to find classes growing rapidly in count.
7. Compute growth rates and growth per 1,000 requests if workloads differ.
8. Repeat with T2/T3 to determine whether the trend persists.

Pseudo-code example:

~~~text
for each class_name in union(T0.classes, T1.classes):
    old_count = T0[class_name].instances or 0
    new_count = T1[class_name].instances or 0
    old_bytes = T0[class_name].bytes or 0
    new_bytes = T1[class_name].bytes or 0

    delta_count = new_count - old_count
    delta_bytes = new_bytes - old_bytes

    report(class_name, delta_count, delta_bytes)
~~~

If a class name appears multiple times due to formatting or classloaders, do not merge arbitrarily when investigating classloaders. Keep metadata and switch to a heap dump when class definitions must be distinguished.

Do not look only at the top 10 classes by total bytes. A class with smaller delta bytes that rises steadily every cycle can be an early signal. Review top absolute size, top delta bytes, top delta count, and multi-snapshot trends together.

## 13. Three-Snapshot Investigation Example

Suppose a service handles uploads and creates a `RequestContext` per request. Histograms are collected after warm-up, after 50,000 requests, and after load drops:

| Class | T0 count | T1 count | T2 count | Observation |
|---|---:|---:|---:|---|
| RequestContext | 500 | 50,500 | 50,400 | Hardly drops after load |
| byte[] | 8,000 | 58,000 | 57,800 | Many arrays still remain |
| Order | 2,000 | 4,000 | 2,100 | Near baseline after load drops |
| HashMap$Node | 5,000 | 40,000 | 39,900 | Possibly linked to a registry/cache |

This pattern warrants investigation because `RequestContext`, `byte[]`, and `HashMap` nodes do not drop significantly at T2, while `Order` returns near baseline. Still, this is not yet sufficient proof to conclude a leak: the service could be keeping request contexts in a valid cache or queue.

Next steps:

1. Take a heap dump at T2.
2. Select `RequestContext` and inspect the dominator/path to GC roots.
3. If the reference path leads from a static map or listener registry, determine what adds entries and what should remove them.
4. Check the map's entry count and bounds.
5. After fixing, re-run the same workload and capture T0/T1/T2.
6. Confirm `RequestContext` and `byte[]` return toward baseline or reach a bounded plateau.

This example also shows that class histograms narrow down suspect classes, while a heap dump establishes reference ownership.

## 14. Factors That Skew Comparisons

**Different JDK or JVM configuration.** Object headers, compressed oops, alignment, and implementation details can change shallow sizes. Do not compare bytes across two differently configured runtimes as if they were strictly identical.

**Different live/all modes.** Live-only and all-object snapshots cover different sets of objects. Document the option and use it consistently.

**Different workload phases.** Warm-up, cache population, traffic bursts, background compaction, and batch jobs produce different object counts.

**Different GC timing.** A pre-GC snapshot can include many uncollected unreachable objects; a post-GC snapshot reflects a different live set.

**Different request counts or throughput.** Absolute deltas cannot be compared when the amount of work differs without normalization.

**Different instances or replicas.** A pod with different traffic, caches, or configuration may yield a different histogram. Do not compare an old instance's PID with a new instance without documenting the deployment.

**Object size is not retained size.** A class with low shallow bytes can retain a large graph; a class with high bytes may simply be valid payload data.

**Unseparated classloaders.** The same class name may be loaded by different loaders; histograms do not always provide enough context to conclude.

## 15. Safe Operational Procedure

Before capturing a histogram in production:

- Confirm the PID and the exact instance.
- Check the JDK version and command options.
- Review heap size, current load, latency, and GC state.
- Choose a low-traffic window or a canary instance.
- Verify permissions, disk space, and output storage location.
- Notify operators if the command is likely to cause a noticeable pause.
- Record timestamps and metadata for every snapshot.
- Do not repeat live-only commands at high frequency.
- Stop collection if latency, CPU, or GC impact exceeds operational thresholds.
- Protect histograms/heap dumps under internal data policies.

When investigating an active incident leak, prioritize gathering enough evidence to diagnose without worsening the outage. Large heap dumps can fill disks; histograms can cause pauses; JFR can introduce overhead depending on configuration. Choose tools based on impact and the information needed.

## 16. Histogram Collection and Comparison Checklist

- [ ] Confirmed the exact PID, container, and JVM instance.
- [ ] Recorded JDK vendor/version and relevant configuration.
- [ ] Checked `GC.class_histogram` help on the exact runtime.
- [ ] Documented whether histograms are live-only or `-all`.
- [ ] Recorded timestamp, heap metrics, GC state, and workload metadata.
- [ ] Captured baseline snapshot after appropriate warm-up.
- [ ] Subsequent snapshots use the same collection method and comparable conditions.
- [ ] Compared both instance count and shallow bytes.
- [ ] Computed deltas and normalized by request count or time.
- [ ] Checked post-load trends and across multiple repetitions.
- [ ] Avoided concluding a leak from a single snapshot or a single growing class.
- [ ] Distinguished shallow size from retained size.
- [ ] Used heap dump/dominator/path to GC roots when owner identification is needed.
- [ ] Combined JFR/allocation profiling to find where objects are created.
- [ ] Assessed pause, CPU, I/O, and storage capacity impact.
- [ ] Stored histograms and heap dumps with appropriate access controls.

## Conclusion

A class histogram is a quick way to inspect object distribution by class at a point in time. The two key columns are instance count and total shallow bytes. Comparing multiple snapshots using the same collection mode, comparable workloads, and recorded metadata helps distinguish transient growth, stable cache levels, or classes continuing to climb after load ends.

Histograms do not show reference paths retaining objects and do not provide retained size. When trends indicate a class may be retained, use a heap dump, dominator tree, and path to GC roots to locate the owner; combine JFR to determine where objects are allocated. Controlled collection and request normalization make memory leak investigations evidence-based, reduce false conclusions, and limit production impact.
