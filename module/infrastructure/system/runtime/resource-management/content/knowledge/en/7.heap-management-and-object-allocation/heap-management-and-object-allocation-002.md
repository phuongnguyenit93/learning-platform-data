# Distinguishing allocation rate from live data

When observing the heap of a Java application, two questions are often confused: **how fast the application creates new objects** and **how much data is still retained in memory**. The first question is answered by the *allocation rate*. The second is described by the *live set* or the amount of live data remaining after reclamation, depending on the measurement method and collector.

These two quantities are related but not interchangeable. An API might create hundreds of MiB of objects per second while most objects live for only a few milliseconds; the live set remains stable. Conversely, a service might have a low allocation rate while a cache or queue retains objects long-term, causing the live set to grow steadily. Looking solely at heap usage at a single point in time makes it very hard to tell these two situations apart.

In runtime resource management, properly distinguishing allocation rate from live set helps explain GC behavior, forecast heap demand, detect abnormal retention, and choose the right remediation. It is also foundational for controlling concurrent requests, batching, caching, and object lifecycles.

## 1. Two metrics answer two different questions

### 1.1. Allocation rate: speed of creating new data

Allocation rate is the amount of new heap memory allocated per unit of time. It can be expressed in bytes/s, KiB/s, or MiB/s. Some tools also measure the number of objects created per second or the allocation distribution by class.

For example, if an application allocates a total of 600 MiB in 10 seconds, the average allocation rate over the measurement interval is:

\[
R_{alloc} = \frac{600\ \text{MiB}}{10\ \text{s}} = 60\ \text{MiB/s}
\]

This is the amount of new memory created during that time period. It does not indicate whether those 600 MiB remain on the heap or have already been reclaimed by GC.

Allocation includes the actual size of the object on the heap: object header, fields, references, padding/alignment, and any accompanying arrays or objects created alongside it. Therefore, business payload size does not necessarily equal the number of bytes the JVM allocates. For example, a DTO containing a few fields can pull in many string, collection, and array objects.

### 1.2. Live set: amount of objects still retained

The live set is the amount of data belonging to objects that remain reachable from GC roots at the time GC determines live objects. GC roots typically include references from active thread stacks, static fields, JNI handles, and certain internal JVM structures. Objects held via reference chains from these roots can continue to survive after GC.

In practice, operators often use heap occupancy after an appropriate collection cycle as an approximate indicator of live data. However, this number depends on the collector and cycle type: after a young GC, the old generation still contains previously live objects; after a concurrent cycle, the timing and way metrics are updated may differ. Therefore, when saying "live set", specify when and by which metric it was measured.

A reachable object is not necessarily still needed by business logic. For example, an unbounded cache can retain data that is never accessed again; an unregistered listener still keeps an object graph alive. GC cannot automatically reclaim reachable objects, even if the application no longer intends to use them.

### 1.3. Heap used at a point in time is not the live set

Heap used is the amount of heap the JVM currently counts as used at sampling time. It can include:

- Live objects currently being used by the application.
- Objects that are no longer reachable but have not yet been reclaimed by GC.
- Space allocated for temporary objects in currently running requests.

Therefore, heap used typically fluctuates with allocation and GC cycles. After a collection, usage may drop; between two GC runs, it may climb rapidly even though the amount of live data is nearly unchanged.

| Quantity | Common unit | Question answered |
|---|---|---|
| Allocation rate | MiB/s, bytes/request, objects/s | How fast is new data being created? |
| Live set | MiB or GiB | After collection, how much do retained objects occupy? |
| Heap used | MiB or GiB | At measurement time, how much heap does the JVM count as used? |
| Heap committed | MiB or GiB | How much heap space has the JVM committed with the OS? |
| Heap max | MiB or GiB | What is the configured/detected maximum heap limit? |

## 2. How is the allocation rate formed?

A workload typically creates objects across multiple stages: parsing requests, validating, converting DTOs, querying, aggregating results, serializing responses, and logging. Allocation rate depends on request volume, data size, and the number of objects created per unit of work.

It can be estimated from throughput:

\[
R_{alloc} \approx \lambda \times A_{request}
\]

Where:

- \(R_{alloc}\): allocation rate, in bytes/second.
- \(\lambda\): throughput, in requests/second.
- \(A_{request}\): average heap bytes allocated per request.

**Example:** an API handles 200 requests/second, each allocating an average of 250 KiB:

\[
200 \times 250\ \text{KiB/s} = 50{,}000\ \text{KiB/s}
\]

This equals roughly 48.8 MiB/s. If throughput doubles and bytes/request remain constant, the allocation rate also nearly doubles.

This is an average estimate. In reality, requests may vary in size, some requests create more objects, batches may allocate in bursts, and background tasks also create objects. Measure by endpoint or work type if more precision is needed.

### 2.1. Allocation count and allocation bytes

These two measurements complement each other:

- **Object count:** number of objects created in a time interval. Many small objects can increase allocation frequency and management overhead.
- **Allocated bytes:** total heap memory size allocated. A few large arrays can consume many bytes even when object count is low.

Example:

| Workload | Objects created | Total allocation | Notes |
|---|---:|---:|---|
| A | 2,000,000 small objects | 120 MiB | Many objects; per-allocation and tracing overhead need review |
| B | 4,000 large arrays | 300 MiB | Fewer objects, but large byte allocation |

Do not rank classes solely by object count or solely by bytes. Both perspectives can lead to different optimization approaches.

### 2.2. Allocation per thread

In HotSpot, many small objects can be allocated via a Thread-Local Allocation Buffer (TLAB). Each thread has its own allocation region, reducing synchronization needs on the common allocation path. When a TLAB runs out of space or an allocation does not fit, the JVM may allocate a new TLAB or take the slow path.

Consequently, per-thread allocation metrics help identify which workers create many objects. A group of threads handling large requests may account for most allocations even if the overall thread count is not high. Conversely, increasing thread count can raise total allocation because more requests are processed concurrently.

## 3. Live set depends on lifetime and references

### 3.1. Short-lived objects and long-lived objects

Many objects are created solely to serve a brief operation:

- Temporary buffers or objects when parsing JSON.
- Intermediate DTOs when mapping a data row.
- Iterators, lambda captures, or temporary collections inside a transformation.
- Strings or byte arrays created during serialization or data normalization.

If no strong references remain to these objects after the request completes, GC can reclaim them. They increase the allocation rate without necessarily increasing the live set correspondingly.

Long-lived objects are typically held by caches, sessions, configurations, singletons, queues, listeners, thread-locals, or shared data. As long as these references exist, GC must treat the objects as reachable.

### 3.2. Survival rate and promotion

With generational collectors, new objects are typically placed in the young region. Objects that die early can be reclaimed during young collections. Objects that survive multiple cycles may be moved to the region managing long-lived objects (promotion), depending on the collector.

Metrics of interest:

- **Survival rate:** fraction of objects or bytes surviving one or more young collection cycles.
- **Promotion rate:** rate at which objects are moved to the long-lived region.
- **Old-generation occupancy:** utilization of the long-lived region as reported by the collector.
- **Post-GC occupancy:** heap space still in use after a specified GC type.

A high survival rate is not necessarily a bug: caches or active session data may need to live long. However, if promotion rises suddenly after a change, check batches, queues, caches, and whether concurrent requests are holding objects longer than before.

### 3.3. Reachable does not mean still needed

GC relies solely on reachability and does not understand business semantics. Example:

```java
final class UserRegistry {
    private static final Map<String, UserSession> sessions = new HashMap<>();

    void add(String id, UserSession session) {
        sessions.put(id, session);
    }
}
```

If a session expires without being removed from `sessions`, the static map still holds a reference to the session. The session and the entire object graph it references remain reachable. GC cannot deduce on its own that the session has expired in business terms.

This is a form of retention that can lead to an application-level memory leak. TTLs, eviction, event-based cleanup, or entry limits matching business requirements are needed.

## 4. Four scenarios combining allocation rate and live set

Classifying both metrics together helps guide investigation:

| Allocation rate | Live set | Common interpretation | Investigation direction |
|---|---|---|---|
| High | Low and stable | Many temporary objects, objects die quickly | Allocation profile, GC frequency/CPU, object churn |
| Low | High or rising | Cache/queue/session retains objects long-term, retention or leak | Heap dump, dominator tree, reference paths, TTL/eviction |
| High | High or rising | Heavy load, large retained data, growing queue/batch or cache | Bytes/request, concurrency, live set, promotion, queue depth |
| Low | Low and stable | Workload creates few objects, small working set | Usually normal state; continue monitoring trends |

These scenarios are heuristics, not automatic conclusions. For instance, a high live set may be completely valid if the application must hold a large dataset; a low allocation rate does not rule out a native memory leak or growing direct buffers off-heap.

### 4.1. High allocation, low live set

Suppose each request creates 1 MiB of temporary objects and then finishes, while throughput is 100 requests/second. The allocation rate is approximately 100 MiB/s. If objects are no longer referenced after the request completes, the live set can stay around a small baseline.

Common signs:

- High allocated bytes/request or objects/s.
- Heap used rises rapidly between GCs and drops after GC.
- Heap after GC is relatively stable.
- GC runs frequently; CPU spent on GC may increase.

The remediation direction is to find object churn: reduce unnecessary copying, avoid repeated parsing/serialization, limit batch sizes, use streaming, or choose suitable data structures. Avoid trying to reduce allocation via pooling when objects are small and the allocation fast path is already cheap; pooling can increase the live set.

### 4.2. Low allocation, high live set

Suppose a service allocates only an additional 5 MiB/s, yet a cache holds 3 GiB of data. GC may have to keep a large working set alive across many cycles. If the cache continues growing without eviction, the live set will climb even though the current allocation rate is not high.

Investigation direction:

- Inspect heap dumps and the dominator tree to find objects retaining the most memory.
- Trace from GC roots to maps, queues, static fields, ThreadLocals, or listeners holding objects.
- Check cache size, TTL, eviction policy, and active session count.
- Determine which objects are still needed by business logic and which have expired yet remain reachable.

### 4.3. Both allocation and live set are high

This situation often arises when an application processes large amounts of data concurrently and retains much of that data in the heap. For example, an API loads full query results into a list, builds DTOs for every record, and holds the lists in a queue for downstream processing. Allocation grows from creating new objects; live set grows because lists and tasks have not been released.

Remediation usually involves limiting in-flight requests, bounding queues, paginating, processing in smaller batches, or streaming. Consider both throughput and object retention duration: reducing per-request allocation while increasing object retention duration may fail to shrink the live set.

## 5. Relationship with concurrency and object retention time

An active request typically holds part of an object graph: request body, DTOs, query results, buffers, context, and response data. As concurrent requests increase, the number of live object graphs can grow correspondingly.

An approximate model can be used:

\[
M_{live} \approx M_{shared} + N_{inflight} \times M_{request} + M_{queued}
\]

Where:

- \(M_{shared}\): shared data such as caches and configuration.
- \(N_{inflight}\): number of requests currently being processed.
- \(M_{request}\): average live data associated with one in-flight request.
- \(M_{queued}\): data held by waiting tasks/messages.

This is an estimation model, not an exact formula for every object graph. Some objects are shared between requests; some requests hold less or more data than average.

**Example:** a service has 80 active requests, each retaining an average of 3 MiB of objects, a shared cache of 500 MiB, and a queue holding 120 MiB:

\[
M_{live} \approx 500 + 80 \times 3 + 120 = 860\ \text{MiB}
\]

If concurrency doubles from 80 to 160 while other factors remain unchanged, the memory tied to requests can nearly double. Thus, increasing worker or queue limits can increase the live set even when allocated bytes/request do not change.

### 5.1. Little's Law and requests holding data

Little's Law:

\[
L = \lambda \times W
\]

Where \(L\) is the average number of requests in the system, \(\lambda\) is throughput, and \(W\) is the average time a request spends in the system.

If a service handles 100 requests/second and average request time is 0.3 seconds, average in-flight requests are roughly 30. If a slow dependency pushes request duration up to 1.2 seconds while throughput stays at 100 requests/second, in-flight requests can climb to around 120. Requests waiting longer may continue holding bodies, contexts, buffers, and query results, increasing the live set.

Therefore, timeouts, backpressure, and concurrency limits do not just protect threads or connection pools; they also bound the volume of simultaneously live objects.

## 6. Measuring allocation rate

Allocation rate cannot be inferred from heap used alone. Use allocation observation tools or estimate from workload changes.

### 6.1. Java Flight Recorder

JFR can record allocation events to locate classes and call paths creating objects. Depending on the JDK and recording configuration, events may include allocation samples or details on objects allocated inside/outside TLABs.

Example starting a JFR recording on HotSpot:

```bash
jcmd <pid> JFR.start name=allocation-check settings=profile duration=60s filename=allocation-check.jfr
```

Open the file with Java Mission Control or JFR-compatible tools to inspect allocations by class and stack trace. The `profile` configuration may sample rather than record every allocation; therefore, numbers may be estimates. Check event types, sampling weights, and JDK version before treating results as exact total allocations.

### 6.2. Allocation profiler

Profilers can rank classes by object count or allocated bytes and display call paths. When reading results, check:

- Allocated bytes by class.
- Objects created by class.
- Call paths generating allocations.
- Threads or workload groups generating allocations.
- Whether the tool measures exact counts or uses sampling/estimation.

A class with high allocated bytes is not necessarily the class that needs fixing. It might be a required output object. Inspect callers and ask whether object count, size, or creation frequency can be reduced without changing business results.

### 6.3. Estimating from throughput

If an allocation profiler is unavailable, run a fixed workload and estimate bytes/request using benchmarking tools or appropriate JVM allocation metrics. Then multiply by throughput to estimate allocation rate. Record warm-up duration, concurrency, request sizes, and background tasks.

## 7. Measuring live set and finding retained objects

### 7.1. Post-GC heap metrics

Track heap used/committed, individual memory pool utilization, and occupancy after GC cycles. The post-GC baseline helps assess retained object volume. Distinguish young collections, mixed collections, old/full collections, and collector-provided metrics; do not compare different milestone types as if they meant the same thing.

A useful trend is comparing post-GC occupancy across multiple cycles under equivalent workloads:

- Stable baseline: live set is likely stable.
- Rising baseline: object retention, growing caches/queues, or the workload is holding more data.
- Baseline drops after load ends: request-bound objects are released when workload stops.
- Baseline does not drop even after load ends: look for references still holding objects or valid shared data.

### 7.2. Heap dump and dominator tree

A heap dump is a snapshot of objects on the heap at a point in time. Tools such as Eclipse MAT can analyze:

- **Shallow size:** size of the object itself, excluding objects it references.
- **Retained size:** amount of memory that would be freed if the object or group of objects were removed from the reference graph according to dominator analysis.
- **Dominator tree:** identifies which objects retain a large portion of the object graph.
- **Path to GC roots:** traces backward through references keeping objects reachable.

Heap dumps are useful for finding retained objects and causes of retention. They do not measure allocation rate over time; measuring creation speed requires a profiler or interval data.

### 7.3. Class histogram

A class histogram shows instance counts and total shallow size per class at sampling time. It helps identify classes with high counts or large total size, but it does not show who holds them or why they are alive. When you need to know retention paths, switch to a heap dump and dominator/path-to-GC-roots analysis.

### 7.4. Do not use a single `System.gc()` as sole proof

Calling `System.gc()` does not guarantee every collector performs a full collection the same way; the call may be ignored or altered by JVM flags. It can also cause pauses and disturb the state under investigation. Live set evaluation should rely on appropriate GC events/metrics, repeated observations, and heap dumps when needed.

## 8. Interpreting trends over time

A single snapshot is rarely enough to draw conclusions. View allocation rate, heap used, and post-GC occupancy on the same timeline.

```text
Heap usage
  ^
  |       /\        /\        /\
  |      /  \      /  \      /  \
  |_____/    \____/    \____/    \___
  |     ^         ^         ^
  |   GC event  GC event  GC event
  +------------------------------------> Time
```

The heap used curve rises and then drops after GC. If the post-GC troughs remain nearly flat, live object volume may be stable despite a high allocation rate. If the troughs climb steadily across equivalent cycles, retained data is growing or the collector is not reclaiming the same scope at each measurement point.

During investigation, record:

- Throughput and concurrency in each measurement window.
- Allocation bytes/s and bytes/request.
- Heap used before/after each GC type.
- Old-generation occupancy or equivalent collector metric.
- Queue depth, cache size, and active session/request count.
- Deployment times, configuration changes, or data size changes.

If throughput doubles, both allocation rate and live set may increase together due to higher load rather than a leak. Compare at the same throughput or normalize per request before concluding.

## 9. Choosing remediation based on data patterns

### 9.1. High allocation but stable live set

Prioritize reducing object churn if profiling shows significant cost:

- Avoid creating unnecessary duplicate strings or byte arrays.
- Do not parse or serialize the same data repeatedly.
- Use primitives where appropriate to avoid boxing.
- Choose suitable collections and initialize appropriate capacities to reduce resizing.
- Process via streaming or bounded batches instead of materializing all data.
- Reduce intermediate objects in mapping pipelines.

Re-measure CPU/request, allocated bytes/request, GC CPU, pauses, and throughput. Do not sacrifice readability or maintainability just to shave off a tiny amount of allocation that does not affect performance.

### 9.2. Low allocation but rising live set

Prioritize finding reference retention sources:

- Caches without maximum size or eviction.
- Maps/session registries not deleting expired entries.
- Queues holding messages/tasks longer than expected.
- Listeners, callbacks, or observers not unregistered.
- ThreadLocals holding objects after a worker finishes a request.
- Static collections or singletons holding object graphs beyond business lifecycles.
- Buffers or query results held in long-lived contexts.

Use heap dumps, dominator trees, and paths to GC roots to identify the owner. Then design TTLs, eviction, queue limits, cleanup, or move data to an appropriate store.

### 9.3. Both allocation and live set are high

Control both creation speed and the amount of retained data:

- Reduce the size of materialized data.
- Limit concurrency and queue depth.
- Split into small batches and release references after each batch.
- Use pagination/streaming when holding all results is unnecessary.
- Set cache limits and lifetimes.
- Apply backpressure when producers outpace consumers.

### 9.4. When a high live set is legitimate

Some applications need to hold large datasets for fast queries. If the live set is stable and has a clear purpose, it may be a valid working set rather than a leak. In that case:

- Include cache/dataset capacity in the memory budget.
- Check headroom for native memory and load fluctuations.
- Ensure the container memory limit accommodates the entire process.
- Set eviction thresholds or data caps if the system needs burst protection.
- Track access times and hit rates to confirm the memory cost delivers value.

## 10. Example investigation of a Java service

Suppose a service processes 150 requests/second. Each request reads a set of records, builds DTOs, and puts the result onto a queue for another worker to process. After observing under steady load, the operations team collects hypothetical metrics:

| Metric | Initial value |
|---|---:|
| Throughput | 150 requests/s |
| Allocation bytes/request | 320 KiB |
| Allocation rate | About 46.9 MiB/s |
| Heap used between GCs | Oscillating 1.0–2.2 GiB |
| Post-GC heap occupancy | Rising from 650 MiB to 1.1 GiB over 30 minutes |
| Queue depth | Growing steadily during peak hours |

The approximate allocation rate is calculated as:

\[
150 \times 320\ \text{KiB/s} = 48{,}000\ \text{KiB/s}
\]

This equals roughly 46.9 MiB/s. Heap used oscillates with GC, but the post-GC troughs also rise. Queue depth rises during the same period, suggesting objects are being retained in waiting tasks.

The operations team takes a heap dump and finds a queue holding many message objects; each message references a list of DTOs and a byte array payload. The dominator tree shows that the queue and related nodes hold most of the retained heap. This is evidence of queue retention, not just object churn.

The team addresses this by bounding queue capacity, applying backpressure to producers, and reducing batch sizes. After the change, re-measure at the same throughput: allocated bytes/request may decrease only slightly, while queue depth and post-GC occupancy can stabilize better. When the queue is full, the application needs a clear policy such as bounded waiting, rejection, or durable persistence; business data must not be silently dropped.

This example shows that allocation rate and live set must be read alongside queue depth. Looking only at allocation rate might lead to optimizing DTOs even though the cause of heap growth is data retained in the queue.

## 11. Common misconceptions

- **"Rising heap used means rising live set."** Unreclaimed garbage objects are also included in heap used.
- **"High allocation rate means a memory leak."** Object churn can be high while the live set remains stable.
- **"Low allocation rate means OOM is impossible."** Caches, queues, or long-lived object graphs can still consume nearly the entire heap.
- **"Heap after a young GC is the entire live set."** Old generation and other regions may not have been collected in that cycle.
- **"Reachable objects are definitely still needed."** GC only checks references, not business state.
- **"A heap dump shows the allocation rate."** A heap dump is a snapshot; time-series profiling is needed to measure object creation speed.
- **"A class histogram shows who is holding objects."** Histograms show counts/shallow size; dominator trees and paths to GC roots are needed to find the owner.
- **"Increasing heap fixes a growing live set."** Increasing heap may delay OOM but does not eliminate retention or leaks.
- **"Pooling always reduces memory."** Pools keep objects alive longer and can increase the live set.
- **"Only the heap causes memory pressure."** Direct buffers and native memory live off-heap and require separate monitoring.

## 12. Checklist for observing allocation and live set

- [ ] Measured allocation bytes/s and bytes/request under a representative workload.
- [ ] Inspected both object counts and allocated bytes per class.
- [ ] Tracked heap used, committed, max, and post-GC occupancy.
- [ ] Recorded the GC type when comparing post-GC occupancy.
- [ ] Correlated throughput, concurrency, and queue depth with heap trends.
- [ ] Distinguished temporary objects from long-lived objects.
- [ ] Used allocation profiling/JFR to find hot allocation call paths.
- [ ] Used heap dumps/dominator trees/paths to GC roots when investigating retention.
- [ ] Verified caches, sessions, ThreadLocals, listeners, and queues have clear bounds/lifecycles.
- [ ] Separated heap from direct/off-heap and native memory.
- [ ] Verified changes under the same workload and compared allocation rate, live set, GC, CPU, and latency.

Allocation rate shows how fast the application creates new data; live set shows how much object data remains retained after the collector identifies live objects. Heap used is an instantaneous figure that can include unreclaimed garbage. When reading these three metrics together with throughput, concurrency, queues, and GC events, operations teams can distinguish object churn from retention, choose between optimizing allocations or bounding data lifecycles, and budget heap based on actual behavior.
