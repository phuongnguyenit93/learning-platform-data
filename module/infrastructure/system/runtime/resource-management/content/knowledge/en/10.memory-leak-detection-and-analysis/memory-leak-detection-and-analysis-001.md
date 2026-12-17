# Distinguishing Heap Leaks from Valid Load-Driven Memory Growth

## 1. Increasing Heap Does Not Always Mean a Memory Leak

When an application receives more requests, processes more messages, or loads more data, the heap typically grows. Objects serving in-flight requests, query results, caches, sessions, queues, and buffers all require memory. Therefore, an upward-trending heap chart during rising load is not enough to conclude that there is a memory leak.

What needs to be distinguished is **growth that scales reasonably with load and is bounded** versus **objects that continue to be retained longer than their expected lifecycle**. The second case is a sign of a heap leak or a retention management bug.

For example:

- A service receiving twice as many concurrent requests will need more active request contexts, DTOs, and buffers. When the load drops and requests complete, most temporary objects become unreachable and are reclaimed by GC.
- A cache designed to hold up to 50,000 entries may grow gradually during warm-up and then hit its limit. This is valid growth if the eviction policy works properly and entry sizes stay within budget.
- A `static Map` holding every request object, an unregistered listener, or an unbounded queue can keep objects alive indefinitely even after work is complete. This is unintended retention and can manifest as a memory leak.

A heap leak in Java usually does not mean objects are lost from GC. The objects remain reachable through a strong reference path, even though the application no longer needs them. GC is doing its job properly; the bug lies in the program holding references for too long or lacking appropriate bounds.

## 2. Understanding the Metrics to Observe

### 2.1. Heap Used, Committed, and Max

- **Heap used:** the amount of heap currently occupied by objects at the sampling point.
- **Heap committed:** the amount of heap the JVM has committed for object allocation.
- **Heap max:** the maximum heap limit the JVM can use, typically governed by `-Xmx`.

Heap used can rise during a load burst and drop after GC. Heap committed can stay high even after used drops, because the JVM may keep committed regions for reuse. Therefore, committed does not necessarily decrease immediately after GC.

Do not use heap used at a single point in time alone to conclude a leak. Observe the trend after comparable GC cycles and correlate it with load, allocation rate, in-flight request count, and JVM/container limits.

### 2.2. Allocation Rate and Live Set

**Allocation rate** is the rate at which objects are allocated, typically measured in MB/s or bytes/request. It indicates how fast the application creates data.

**Live set** is the set of objects that remain reachable and must be kept after GC processes unused objects. In practice, live set trends can be estimated using heap occupancy after comparable collection cycles, though exact measurements depend on the collector and sampling timing.

Two scenarios can produce similar heap charts over a short window:

1. Allocation rate increases because traffic increases, but the post-GC live set stabilizes when load is steady.
2. Objects are retained after each request, causing the live set to grow steadily even though traffic and workload remain unchanged.

To distinguish them, measure both allocation rate and the amount of live objects after GC. If the allocation rate is high while the live set is stable, the issue may be object churn and GC overhead rather than a leak. If the live set grows continuously under the same load conditions, investigate object retention.

### 2.3. Heap Leak, Memory Bloat, and Backlog

Related concepts that are not entirely the same:

| Phenomenon | Characteristics | Initial Identification |
|---|---|---|
| Heap leak | Objects are no longer needed yet remain reachable and are retained long-term | Post-GC live set grows over time under steady workload; find reference paths retaining objects |
| Memory bloat | Data is retained intentionally but is too large or bounding policies are inappropriate | Caches, sessions, or data structures exceed budget; check sizing and eviction |
| Growing backlog | Work arrives faster than it is processed, so queues retain more messages/tasks | Queue depth and pending task count grow with arrival rate; check processing capacity and backpressure |
| Load-driven working set growth | More concurrent requests or tasks require additional temporary objects | Heap grows with in-flight work then drops when load subsides and work completes |
| Business data growth | The application intentionally stores more long-lived data as user count or history grows | Capacity grows with record/account count and follows an explicit storage policy |

Backlog or memory bloat can still exhaust the heap and require remediation, even though they are not leaks in the sense of unintended object retention. Proper classification helps select the right fix: increasing capacity or adding backpressure for backlog, eviction and quotas for caches, retention policies for business data, and fixing references for leaks.

## 3. Valid Growth Patterns vs. Suspicious Patterns

### 3.1. Growing with Load Then Reaching Steady State

An application may grow its heap during warm-up as caches are populated, classes are loaded, and connection pools are created. Once caches reach their limits, connection counts stabilize, and traffic holds steady, post-GC heap typically fluctuates around a relatively stable level.

When load increases, the working set may grow with the number of concurrent requests. If load returns to its previous level and work finishes, temporary objects are gradually reclaimed. This is predictable behavior if usage remains within budget.

### 3.2. Continuous Growth Despite Constant Load

A suspicious sign is post-GC heap occupancy across comparable GC cycles steadily increasing while:

- Request rate and request mix remain roughly constant.
- In-flight requests, queue depth, and session counts do not increase proportionally.
- Caches have reached their limit or have no valid reason to continue growing.
- Extended runtime causes retained objects to keep accumulating.

For example, after warm-up, post-GC heap used is 600 MiB, 720 MiB, 850 MiB, and 1,000 MiB across measurement windows with the same load. If there are no changes in dataset, cache policy, or in-flight requests, inspect which objects are growing and what is holding them.

The numbers above only illustrate the pattern. Do not draw conclusions from a few isolated data points; use a sufficiently long window, steady load, and verify comparable GC cycles.

### 3.3. Load Drops but Heap Does Not Drop Immediately

After load drops, heap used does not necessarily return to its initial level immediately. GC does not run on a fixed schedule to immediately collect every unreachable object. The JVM may also keep committed heap for reuse. Some valid caches may continue holding data for subsequent requests.

What to observe is the trend after GC cycles and behavior across multiple load increase/decrease cycles. If the live set returns to a stable plateau, it may be a valid working set or cache. If each load cycle leaves behind more objects and each subsequent plateau climbs continuously, investigate retention.

## 4. Valid Sources of Memory Growth to Rule Out

### 4.1. Active Requests and Tasks

Each request may create a request context, parsed payload, response buffer, DTOs, and intermediate data. When concurrency increases, the number of concurrently existing objects also increases. Background tasks may continue after the request returns a response and hold their own data.

Correlate heap with:

- In-flight request count and running task count.
- Average payload size and size distribution.
- Queue depth, pending tasks, and wait time.
- Request/task processing duration and concurrent operations count.

If object counts grow proportionally with concurrency and drop when work completes, it is likely a working set. If tasks have finished yet objects are still held by a registry, callback, or shared collection, it is a retention issue that needs investigation.

### 4.2. Caches and Intentionally Retained Data

Caches may grow during warm-up and then stabilize. You need to know clearly:

- Does the cache have a limit on entry count, weight, or capacity?
- Do entries have a TTL or eviction policy?
- Do keys/values have variable sizes?
- Does the cache retain a larger object graph than expected?
- Does the cache expose hit, miss, eviction, and estimated size metrics?

Limiting by entry count does not necessarily bound capacity if individual entries vary widely in size. For large data, use maximum weight/size based on capacity estimates and include headroom for object overhead.

An unbounded cache can be memory bloat or a retention management bug. Even when data is kept for performance, the application still needs quotas and an eviction policy so it does not consume the entire heap.

### 4.3. Sessions, Listeners, and Registries

Valid sessions can outlive individual requests. Listeners, callbacks, and registries can also hold objects for the duration of a registration. Distinguish expected lifetime from actual lifetime:

- Do sessions have an idle timeout and a maximum session count limit?
- Are listeners removed when a component stops or a subscriber unsubscribes?
- Does the registry delete entries when a client disconnects or a task finishes?
- Is `ThreadLocal.remove()` called when worker threads are reused?

A forgotten listener unregistration or a `ThreadLocal` retaining a request context on a thread pool can keep an entire large object graph alive after the request ends.

### 4.4. Queues and Pending Data

Queues grow when the arrival rate exceeds the processing rate. If load spikes only briefly, the queue may grow and then drain once the system clears the backlog. If the arrival rate exceeds processing capacity for an extended period, the queue keeps growing and the heap can be exhausted.

Unbounded queues are a risk even without a heap leak. Bound the element count or total payload size, apply backpressure, and enforce a rejection or deferral policy. Measure both queue depth and pending bytes; the same element count can occupy vastly different amounts of memory.

## 5. Establishing a Baseline for Diagnosis

Before taking a heap dump, establish a comparable baseline. Without a baseline, it is hard to tell whether heap growth is caused by workload, warm-up, caches, or a leak.

Procedure:

1. Record the JDK, JVM flags, `-Xms`, `-Xmx`, collector, and container memory limits.
2. Record request rate, request mix, concurrency, payload size, queue depth, and cache size.
3. Start the application and let it warm up until class loading, JIT, connection pools, and caches reach an appropriate state.
4. Run a steady workload for a defined duration.
5. Collect heap used/committed, allocation rate, GC count/pause, and a live-set proxy after comparable GC cycles.
6. Repeat at different load levels while recording when load ramps up and down.
7. Compare plateaus after warm-up and after load subsides.

Measure at least three states: steady low load, steady target load, and controlled high load. If the heap grows proportionally with concurrency and returns to the prior plateau, that supports the working-set hypothesis. If the plateau rises across windows under identical load, analyze a heap dump.

## 6. Using GC Logs and Metrics to Identify Trends

GC logs show collection types, pause durations, pre-/post-collection heap, and details about collection cycles. On modern JDKs, unified logging can be enabled with an option similar to:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Format and tags depend on the JDK/collector; verify against the actual runtime and configure log rotation to prevent logs from filling the disk.

Metrics to track along the same timeline:

| Group | Metrics | Meaning |
|---|---|---|
| Heap | Used, committed, max; post-GC occupancy | See whether heap grows due to temporary objects or a growing live set |
| Allocation | Bytes/s, bytes/request | Detect object churn or workload shifts |
| GC | Collection count, pause, concurrent cycle | Know whether GC is keeping up with allocation |
| Load | Request rate, in-flight, payload size | Relate memory to actual load |
| Queue | Depth, pending bytes, wait time | Detect backlogs retaining objects |
| Cache/session | Entry count, weight, eviction, active session | Determine whether growth is bounded |
| Container | RSS/working set, cgroup memory, OOM event | Detect native memory or off-heap footprint |

If post-GC heap occupancy increases while allocation rate is steady, object retention is likely growing notably. If allocation rate spikes sharply while the live set is stable, the primary issue may be allocation churn. If the heap is stable while RSS grows, investigate direct/native memory, thread stacks, metaspace, and memory mappings rather than concluding a heap leak.

## 7. Analyzing a Heap Dump

### 7.1. When Should You Capture a Heap Dump?

A heap dump is useful when metrics show abnormal live-set growth or when you need to identify which objects occupy most of the heap. An effective approach is to capture two dumps at two points under the same workload and compare histograms/retained heap.

Before capturing:

- Identify the PID and the exact instance experiencing the issue.
- Check available disk space and the output location.
- Assess pause impact and dump size; a heap dump can produce a very large file and affect latency.
- Protect the dump file because it can contain tokens, personal data, payloads, sessions, and sensitive information.
- Prefer a staging environment or a canary instance if the issue can be reproduced.

With HotSpot, you can use:

```bash
jcmd 24680 GC.heap_dump /var/tmp/heap-before.hprof
```

Replace the PID and path for your actual environment. The default heap dump command may require a full GC before writing the dump; the `-all` option can change whether unreachable objects are included. Exact behavior and options must be verified for your JDK version. This operation can cause a significant pause and should not be run repeatedly at will in production.

### 7.2. Class Histogram

A class histogram shows instance counts and total size by class. For example:

```bash
jcmd 24680 GC.class_histogram
```

This can also be a high-impact operation and, depending on options/JDK, may require a full GC. Check the help output for your exact JVM and consider the pause impact before running in production. A histogram helps spot rapidly growing object types such as `byte[]`, `char[]`, `String`, `HashMap$Node`, DTOs, or cache entries. However, a histogram does not show what is holding the objects. A class with a high instance count may be valid workload data.

Compare histograms at two points under the same load. Find classes with the largest instance/byte deltas, then use a heap dump and dominator tree to trace back to the owners.

### 7.3. Dominator Tree and Retained Heap

In Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Open the heap dump and inspect the class histogram.
2. Open the dominator tree to find objects keeping large portions of the heap beneath them.
3. Inspect the retained heap of large objects/containers.
4. Open the path to GC roots to find the strong references retaining the objects.
5. Compare the object graph against ownership design and business lifecycle.

**Shallow heap** is the size of the object itself, excluding the objects it references. **Retained heap** is the amount of memory that can be reclaimed if that object and the subgraph retained solely through it become unreachable. A `HashMap` has a small shallow heap but a very large retained heap if it holds hundreds of thousands of entries and payloads.

A dominator does not prove a leak by itself. It only shows which object dominates retention of a heap region. You must verify whether that object is still valid according to business logic, cache policy, and lifecycle.

### 7.4. Path to GC Roots

Path to GC roots shows why an object remains reachable. Common reference paths:

- A static field holding a cache or registry.
- A live thread holding a `ThreadLocal` or context on its stack.
- A shared queue or collection holding stale tasks/messages.
- A listener, callback, or future holding a subscriber and its object graph.
- A session or map retaining data after a user's session has ended.
- A ClassLoader retaining classes and static state after a module/redeployment has finished.

When you find a reference path, determine which component created the reference, when it should have been removed, and who is responsible for cleanup. Fixing ownership/lifecycle is usually more sustainable than merely increasing the heap.

## 8. Comparing Two Heap Dumps Properly

To distinguish valid growth from a leak, the two dumps should be taken under comparable conditions:

- Same build, JVM configuration, and collector.
- Same request rate, request mix, and concurrency.
- Caches warmed up in both captures.
- Same queue, session, and dataset state where possible.
- Same relative timing after an appropriate GC cycle type.

Compare histograms to see which classes grew in instances/bytes. Then compare the dominator tree and retained heap to see whether the objects holding the data changed.

Hypothetical example:

| Class | Dump A | Dump B | Initial Interpretation |
|---|---:|---:|---|
| `RequestContext` | 8,000 | 8,200 | Likely corresponds to comparable concurrency |
| `byte[]` | 120,000 | 122,000 | Slight increase; check size and owners |
| `CacheEntry` | 40,000 | 40,100 | Near plateau, consistent with a bounded cache |
| `ListenerRegistration` | 2,000 | 18,000 | Sharp increase; check unregistration and GC roots |

If `ListenerRegistration` grows after each load cycle while active subscribers remain constant, it is a leak candidate. Open the path to GC roots to see which registry holds the registrations. If listener counts grow strictly with valid subscribers and drop when subscribers close, that growth may be valid.

Do not compare instance counts alone. Payload sizes can change; a few large objects can occupy more heap than thousands of small ones. Examine shallow/retained heap, backing array sizes, and reference relationships as well.

## 9. Common Causes of Heap Leaks

### 9.1. Unbounded Static Collections

A static collection can live as long as the ClassLoader and retain every object added to it. Without eviction or entry removal, data grows over time:

```java
final class RequestRegistry {
    private static final Map<String, RequestContext> ALL_REQUESTS =
            new ConcurrentHashMap<>();

    static void register(String id, RequestContext context) {
        ALL_REQUESTS.put(id, context);
    }
}
```

The example above lacks an unregister step when a request completes. If `RequestContext` holds payloads, user data, or buffers, the entire object graph can outlive the request.

The fix is to clearly define the registry's purpose, remove entries according to lifecycle, enforce bounds, and store only the minimum necessary data. Do not store the full request object if only a status or ID is needed.

### 9.2. Unremoved Listeners and Callbacks

An event source holds a listener; the listener holds a service or object graph; the object graph stays alive even though the screen, session, or component has ended. Provide explicit register/unregister APIs and call unsubscribe in `close()` or the corresponding lifecycle hook.

For asynchronous callbacks, check completed futures, cancellations, and registered callbacks that are no longer needed.

### 9.3. ThreadLocal on Worker Threads

Thread pools reuse threads for long periods. If code puts a request context into a `ThreadLocal` without calling `remove()` in a `finally` block, the worker thread can retain the old request's context after finishing processing.

```java
try {
    CURRENT_CONTEXT.set(context);
    handleRequest();
} finally {
    CURRENT_CONTEXT.remove();
}
```

`remove()` should be called on every exit path, including exceptions and cancellation. Be especially careful when using libraries that create internal ThreadLocals or pass context across executors.

### 9.4. Retained Queues and Tasks

Tasks can capture payloads, closures, and request contexts. If an executor has an unbounded queue or tasks stall on a dependency, the heap grows with the backlog. Set queue capacity, timeouts, cancellation, and a rejection policy; measure both task count and total pending bytes.

### 9.5. ClassLoader and Redeployment

In applications with hot redeploy, static references, threads, ThreadLocals, JDBC drivers, or listeners can retain the old ClassLoader. When the ClassLoader is not reclaimed, all of its class metadata and associated objects can remain reachable. Shut down executors, unregister listeners/drivers, and clear thread context class loaders if required by the owning component.

## 10. Investigation Workflow from Symptom to Root Cause

1. **Confirm the symptom:** heap used, post-GC occupancy, RSS, OOM events, and when growth started.
2. **Correlate with load:** request rate, concurrency, payloads, queues, caches, sessions, and deployments.
3. **Stabilize the workload:** run a fixed load level long enough to observe a plateau.
4. **Collect baseline:** GC logs, allocation rate, class histograms, and time-series metrics.
5. **Capture heap dumps:** take two dumps at comparable points if retention analysis is needed.
6. **Find growing classes:** compare histograms and retained heap to identify prominent object groups.
7. **Trace retention paths:** use the dominator tree and path to GC roots to find the owner.
8. **Verify business logic:** ask whether the objects are still needed, what their expected lifetime is, and where the bounds are.
9. **Fix the root cause:** unregister, remove, evict, bound queues, shorten retention, or fix lifecycle handling.
10. **Verify:** re-run the same workload, observe the post-GC live set, and confirm unbounded growth is gone.

If the heap dump does not explain rising RSS, pivot to investigating direct/native memory, metaspace, thread stacks, memory mappings, and native libraries. A heap dump only describes the Java heap; it does not include all native allocations.

## 11. Fixing Without Masking the Problem

Common remediation measures:

- Clear references when requests/tasks/sessions finish.
- Unregister listeners and callbacks during lifecycle shutdown.
- Call `ThreadLocal.remove()` in `finally` on worker threads.
- Bound caches by entry count or weight, with TTL and an eviction policy.
- Bound queues by element count and total payload size.
- Set timeouts and cancellation for long-waiting tasks.
- Avoid storing entire request/response objects in registries when only small metadata is needed.
- Use weak references only when semantics genuinely fit; do not use weak references as a substitute for explicit ownership or eviction.
- Limit session counts and data retention duration per business requirements.

Increasing `-Xmx` can buy time to investigate or relieve temporary pressure, but it does not fix an unbounded reference retention path. If the cause is a backlog, increasing the heap without bounding load may simply allow the queue to accumulate longer.

## 12. Verifying After the Fix

After making changes, re-run the same workload and compare:

- Post-GC heap occupancy before and after.
- Instance count and retained heap of the suspected classes.
- Allocation rate and GC frequency.
- Cache entries/weight, queue depth, and pending bytes.
- Listener/session/task counts after the workload completes.
- RSS/cgroup memory if native memory is affected.

A sound fix typically shows related objects being reclaimed or hitting expected bounds; the post-GC live set stabilizes under the same load; caches/queues stay within budget; and latency and error rates continue to meet requirements.

Also test exception, timeout, cancellation, client disconnect, and shutdown scenarios to ensure every exit path cleans up references. A leak that only occurs when a task fails or a client disconnects may not surface in a normal happy-path load test.

## 13. Common Mistakes

- **Concluding a leak from heap growth during rising traffic:** working set growth is normal. Normalize by load and observe post-GC trends.
- **Treating non-shrinking heap committed as a leak:** the JVM may keep committed regions for reuse. Look at heap used and the live set.
- **Looking only at allocation rate:** high allocation may be object churn. Look at the post-GC live set as well.
- **Looking only at the histogram:** histograms do not show what holds objects. Use the dominator tree and path to GC roots.
- **Calling every backlog a leak:** a backlog can occur when processing capacity is lower than arrival rate. Measure arrival rate, service rate, and queue bytes.
- **Increasing heap to cure retention:** this only delays OOM. Find the reference path and bound the data.
- **Capturing heap dumps repeatedly in production:** dumps can pause the JVM and contain sensitive data. Assess impact, size, and access controls.
- **Using WeakReference instead of a cache policy:** reclamation behavior is nondeterministic and capacity cannot be controlled. Use a bounded cache explicitly.
- **Ignoring native memory:** a stable heap does not mean stable RSS. Use BufferPoolMXBean, Native Memory Tracking, and OS metrics when appropriate.

## 14. Checklist for Distinguishing Leaks from Valid Growth

- Does heap growth track request rate, concurrency, or payload size?
- After warm-up and comparable GC cycles, does the live set reach a plateau?
- When load drops, are temporary objects reclaimed over subsequent GC cycles?
- Do caches, sessions, listeners, and registries have clear bounds or lifecycles?
- Are queues growing because arrival rate exceeds service rate?
- Is allocation rate increasing while the live set is stable, or are both increasing?
- Which classes grow in instances and retained heap across two comparable dumps?
- Which component does the dominator tree/path to GC roots show holding the objects?
- Are the objects still valid by business rules, or have they outlived their expected lifetime?
- After fixing, do the live set and suspected object counts stabilize under the same workload?
- Is rising RSS coming from direct/native memory rather than the heap?

## 15. Conclusion

Heap growth with load can be normal behavior as requests, tasks, caches, or working sets expand. The suspicious indicator of a heap leak is objects remaining retained beyond their required lifecycle, causing the post-GC live set to climb steadily under comparable workload conditions without reaching a reasonable plateau.

Combine load metrics, allocation rate, GC logs, post-GC heap occupancy, and two heap dumps taken under comparable conditions. Histograms help find growing classes, the dominator tree reveals objects retaining large portions of the heap, and paths to GC roots expose reference chains. Once the owner and lifecycle are identified, fixing unregistration/removal/eviction or bounding queues addresses the root cause. Increasing heap should only be a controlled temporary measure, not a substitute for fixing retention.
