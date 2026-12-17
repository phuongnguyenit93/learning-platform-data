# Distinguishing Normal Memory Growth, Intentional Retention, and Leaks

## 1. Memory Growth Does Not Automatically Mean a Memory Leak

A Java process typically uses more memory after startup. The application loads classes, the JIT compiles hot methods, connection pools are created, caches are initialized, threads are opened, buffers are allocated, and request data is ingested. These activities increase heap or native memory usage even when the program is operating properly.

When investigating, three phenomena must be distinguished:

1. **Normal growth:** memory grows during startup, warm-up, or load increases, then stabilizes or fluctuates within an appropriate range.
2. **Intentional retention:** the application intentionally holds caches, sessions, connections, queues, or metadata because they are still needed. Data may persist for a long time, but it has bounds, expiration policies, or a clear release path.
3. **Memory leak:** objects or memory regions continue to be held or allocated after the application no longer needs them, due to missing cleanup, unintended references, or lifecycle management bugs. Usage tends to grow over time or with the number of operations and does not return to the expected level.

In Java, an object can still be reclaimed by GC when it is no longer reachable. Therefore, a memory leak is usually not GC "forgetting" to collect unreachable objects; the common cause is a reference path still keeping the object alive even after the business workflow has ended. Native memory leaks can occur outside the heap when JNI/FFM code or native libraries fail to free allocations.

A single measurement of high heap or high RSS is not enough to conclude a leak. You must observe the trend across multiple load/GC cycles, identify which memory region is growing, and locate the corresponding retaining path or allocation source.

## 2. Three Types of Memory Behavior

### 2.1. Normal Growth During Warm-Up

After the application starts, memory can grow because:

- Classes and metadata are loaded.
- The JIT compiler generates machine code and fills the Code Cache.
- Frameworks initialize singletons, serializers, reflection metadata, and registries.
- Connection pools open connections to databases or external services.
- Caches load frequently used data.
- Thread pools create workers under load.
- The JVM expands committed heap to satisfy allocations.

When the workload and configuration stabilize, these groups typically reach a relatively steady level. Initial growth is not automatically a leak.

### 2.2. Intentional Retention

An application may intentionally hold data for a long time:

- Caches with entry/weight bounds and an eviction policy.
- Sessions still valid under their TTL.
- Connection pools holding the configured minimum/maximum number of connections.
- Queues holding pending tasks with backpressure and bounds.
- Class metadata of class loaders still in use by the application.
- Buffer pools reusing memory regions to reduce allocations.

Legitimate retention can result in a higher baseline heap. What matters is that the count/capacity is bounded, follows lifecycle rules, and responds properly when load drops or data expires.

### 2.3. Leaks or Unbounded Growth

Examples:

- A static map holding expired sessions without removing them.
- Listeners registered on an event bus without being unregistered.
- A `ThreadLocal` on long-lived worker threads retaining request objects after tasks finish.
- An unbounded queue accumulating tasks faster than consumers can drain them.
- A cache with no bounds and no eviction.
- JNI global references that are never deleted.
- Native allocations or direct buffer backing memory that are never freed.
- Old class loaders remaining reachable after redeploy.

In these cases, the amount of retained data can grow with the number of requests, reloads, or uptime.

## 3. Looking at Trends Over Time Instead of a Single Number

To classify the behavior, collect a time series of metrics along the same timeline. A single snapshot cannot tell whether memory is growing, shrinking, or has stabilized.

Metrics to track:

| Metric | What It Shows |
|---|---|
| Heap used | How much heap objects are occupying at the time of measurement |
| Heap committed | Heap the JVM has committed for use |
| Heap max | Maximum heap limit |
| Post-GC live set/used | Heap remaining after an appropriate GC cycle; a signal of live objects |
| Allocation rate | Rate of object allocation over time |
| Old-generation occupancy | Trend of long-lived or promoted objects |
| Metaspace/class count | Metadata and number of loaded classes/class loaders |
| Thread count | Number of platform threads and thread states |
| Direct/mapped buffer usage | Off-heap buffer memory managed by the JDK |
| Native memory/RSS/PSS | Native memory and process footprint from the OS perspective |
| Container memory | Usage and limits according to cgroup/container |

One way to visualize this:

```mermaid
xychart-beta
    x-axis ["Start", "Warm-up", "Steady 1", "Steady 2", "Steady 3", "Later"]
    y-axis "Post-GC Heap" 0 --> 100
    line [15, 55, 48, 50, 49, 51]
    line [15, 55, 62, 70, 79, 91]
```

The first line illustrates an application growing during warm-up and then fluctuating around a baseline. The second line illustrates a live set continuing to grow across cycles. This is a qualitative illustration, not actual measured data.

### 3.1. A Sawtooth Heap-Used Pattern Is Normal

In many workloads, heap used rises as objects are allocated and drops after GC. The graph can have a sawtooth shape. What you need to observe is the post-GC trough and the trend of that trough across multiple cycles.

- Stable post-GC trough: likely a steady workload, even if the allocation rate is high.
- Trough rises slightly then stabilizes: likely warm-up or a cache reaching expected usage.
- Trough rises steadily across many cycles under the same load: investigate retention or a leak.
- Heap committed rises while post-GC used stays stable: the JVM may have expanded the heap and kept the committed memory; insufficient evidence of a leak.

For concurrent collectors or collectors with different heap policies, timing and post-GC measurements must be interpreted according to the collector. Do not compare snapshots from different phases or different workloads.

### 3.2. Measuring Post-GC Does Not Mean Calling `System.gc()` in Production

To understand the live set, you can analyze GC logs, JFR, or observe the heap after natural GC cycles. Do not repeatedly call `System.gc()` to force the application into producing a neat chart: explicit GC may be disabled, can cause pauses, and alters system behavior.

In controlled experimental environments, explicit GC is sometimes used as a measurement aid, but conditions must be documented clearly and the result must not be treated as default production behavior.

## 4. Distinguishing Allocation Pressure from Retained Memory

Two concepts that are often confused:

- **Allocation pressure:** the application creates objects at a high rate. Objects may die quickly and be collected frequently.
- **Retention:** objects remain reachable and occupy memory after the business operation should have ended.

For example, a request creating many temporary strings and DTOs can produce a high allocation rate, yet most objects die young. This causes GC activity but is not necessarily a leak.

Conversely, a static map adding only one small entry per request may have a modest allocation rate, yet retained heap grows steadily because every entry is kept.

| Symptom | Allocation pressure | Retention/leak |
|---|---|---|
| Allocation rate | Usually high | Can be low or high |
| Short-lived objects | Many | Not the primary characteristic |
| Post-GC heap | Can be stable | Can grow steadily |
| Retained size | Does not necessarily grow | Grows in the retained object graph |
| GC frequency | Can increase | Can increase as the live set grows |
| Investigation direction | JFR allocation, hot path, object churn | Heap dump, GC roots, dominator tree, lifecycle |

Do not optimize allocations solely because many objects are being created if latency, throughput, and GC cost are within targets. Conversely, retained heap growing over time needs to be explained by the data lifecycle.

## 5. Causes of Normal or Intentional Memory Growth

### 5.1. Cache Warming

Caches typically grow as traffic accesses new keys. A valid cache needs bounds and management policies:

- Maximum size or maximum weight.
- TTL / expire-after-access or expire-after-write where appropriate.
- An eviction policy.
- Metrics for hit/miss, entry count, and estimated weight.
- A mechanism to remove data when a tenant/session is revoked.

Example of an unbounded cache:

```java
static final Map<String, byte[]> CACHE = new ConcurrentHashMap<>();

void remember(String key, byte[] value) {
    CACHE.put(key, value);
}
```

This map retains every key ever seen. If keys come from requests and their cardinality is unbounded, it can cause uncontrolled retention. Use a bounded cache or add explicit lifecycle/eviction.

Illustrative example of a bounded cache using a cache library:

```java
Cache<String, UserProfile> cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterAccess(Duration.ofMinutes(20))
        .build();
```

Bounds should match object sizes and business requirements. `maximumSize` limits the number of entries; if entry sizes vary significantly, consider maximum weight with an appropriate weigher.

### 5.2. Connection Pools and Thread Pools

Pools typically retain resources for reuse. After warm-up, the number of connections or workers can grow up to the configured limit and then stabilize.

Monitor:

- Active/idle/pending connection counts.
- Max pool size and min idle.
- Current thread count, peak thread count, and queue length.
- Task duration, rejections, and timeouts.
- Whether the pool shrinks or holds its peak according to its implementation.

A pool holding 40 connections throughout the application lifecycle can be valid behavior if that matches the configuration and expected workload. A pool creating additional threads or connections without bound on each reconnect is a sign that requires investigation.

### 5.3. Class Loading, JIT, and Metaspace

In the early stages, class loading and JIT compilation can increase metadata, Code Cache, and runtime structures. If the application continuously generates dynamic classes or class loaders are not released after redeploy, the growth may no longer be normal warm-up.

Monitor class loading/unloading, Metaspace, class loader count, and JFR class load events. Metaspace growth alone does not prove a leak; check whether class loaders remain retained after a module/plugin finishes.

### 5.4. Heap Committed and RSS Remaining High After GC

GC reclaiming objects does not mean the JVM immediately returns all committed heap pages to the operating system. The JVM may retain committed memory to reuse for subsequent allocations. Therefore:

- Heap used drops after GC.
- Heap committed may remain high.
- RSS may remain high because pages are still resident.

This is not automatically a leak. Inspect used/live set, committed, RSS, and the collector's policy together.

## 6. Common Memory Leak Patterns in Java

### 6.1. Static Collections Holding Objects Longer Than Business Lifecycle

```java
class SessionRegistry {
    static final Map<String, Session> SESSIONS = new ConcurrentHashMap<>();

    void register(String id, Session session) {
        SESSIONS.put(id, session);
    }

    // Without unregister/expiry, sessions can be retained indefinitely.
}
```

The retaining path can be:

```text
GC root
  -> class/class loader
     -> static SESSIONS
        -> Session
           -> UserContext
              -> request payload / object graph
```

The fix is to define the session lifecycle, remove entries on logout/expiry, and have a cleanup mechanism for stale data. If session caching is needed, apply appropriate bounds and eviction.

### 6.2. ThreadLocal on Long-Lived Threads

Thread pools reuse worker threads. A `ThreadLocal` value can outlive a request if the code does not clear it:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

`ThreadLocalMap` uses weak references for keys, but values are not automatically weak. When a key is collected, a stale entry can continue holding the value until the map is expunged. Always remove the value in `finally` if its lifecycle is tied to a task/request.

Virtual threads typically terminate with the task, but you still should not store very large objects in `ThreadLocal` without considering memory and inheritance. `ThreadLocal` values still persist for the lifetime of the virtual thread.

### 6.3. Listeners, Callbacks, and Observers Not Detached

An event bus or singleton registry can retain listeners. A listener may reference a controller, UI component, application context, or old class loader.

Every registration needs a corresponding unregistration path. When a component closes, cancel subscriptions, timers, callbacks, and scheduled tasks.

### 6.4. Unbounded Queues or Backlogs

If producers generate tasks faster than consumers process them, queues accumulate objects and payloads. This may be a lack of backpressure rather than a GC bug.

Mitigations:

- Use bounded queues.
- Configure rejection/backpressure policies.
- Limit payload sizes.
- Track queue depth, enqueue/dequeue rates, and task age.
- Handle timeouts/cancellations to drop tasks that are no longer valid.

### 6.5. Caches Without Eviction

A cache storing every key or every result keyed by user input can grow with cardinality. Set a TTL or maximum size/weight and monitor entry count. If data must be kept long-term for business reasons, store it in an appropriate storage system rather than holding everything indefinitely in heap.

### 6.6. Class Loader Leaks After Redeploy

An old class loader may fail to unload if references remain from:

- The thread context class loader of a long-lived thread.
- A static registry or global cache.
- A `ThreadLocal` on a shared thread.
- JNI global references.
- Unstopped timers, executors, listeners, or callbacks.
- Framework/plugin registries holding classes or reflection metadata.

Consequences can include Metaspace growth and old classes persisting across multiple redeploys. Check class loader counts, class unloading, and the GC root path to the old class loader.

## 7. Off-Heap Leaks and Process Memory

A stable heap does not rule out a memory leak. Several off-heap regions can grow:

| Region | Possible Cause |
|---|---|
| Direct ByteBuffer | Buffers held too long, excessive buffer creation, slow cleanup, or missing bounds |
| JNI/FFM/native allocation | Native allocations not freed or unclear ownership |
| Native library allocator | Growing private caches/arenas, fragmentation, or library leaks |
| Thread stacks | Unbounded platform thread creation or threads never terminating |
| Metaspace | Continuous class/class loader loading, old loaders remaining reachable |
| Code Cache | JIT compiled code and runtime code cache growing with activity; check limits/state |
| Memory-mapped files | Mappings/buffers held too long or mapping scopes not closed |

Cross-check NMT, `BufferPoolMXBean`, thread count, class loader stats, and OS metrics. NMT does not cover every third-party native allocation; rising RSS while NMT stays flat still requires inspecting mappings and native allocators.

## 8. Distinguishing Heap Leaks from Native Memory Leaks

| Observation | Heap retention/leak | Native/off-heap leak |
|---|---|---|
| Post-GC heap used | Usually grows if an object graph is retained | May stay stable |
| Heap dump | Can locate objects and root paths | Does not fully describe native allocations |
| RSS/process memory | Can grow | Usually grows with native allocation/residency |
| NMT | May show some JVM native categories growing | May miss allocations from libraries outside NMT |
| BufferPoolMXBean | May show growing direct/mapped buffer metrics | Useful for JDK-managed direct/mapped buffers |
| Additional tools | MAT, JFR, GC logs | NMT, OS mappings, native allocator profiler, library-specific metrics |

If a heap dump does not show growing retained heap while RSS continues to rise, stop searching only for Java objects. Pivot to native allocations, direct/mapped buffers, thread stacks, Metaspace, and OS memory mappings.

## 9. Measuring Allocation and Retention with JFR

JFR helps distinguish object churn from retained objects:

- Allocation events/samples show call stacks and object types generating allocation pressure.
- GC events help observe collection cycles, pauses, and heap behavior.
- Class loading events help detect abnormal class loading.
- Thread/monitor/park events help find long-lived tasks or threads.
- Custom events can correlate memory activity with request types or workflows.

Example of capturing a short recording:

```bash
jcmd 18420 JFR.start name=memory-investigation settings=profile duration=180s filename=/tmp/memory-investigation.jfr
```

Then view the summary and filter events:

```bash
jfr summary /tmp/memory-investigation.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.ClassLoad /tmp/memory-investigation.jfr
```

Event names, availability, and settings depend on the JDK. Check `jfr metadata` or the JMC event browser if an event is not present in the recording.

JFR allocation sampling does not record every allocation and does not by itself identify which objects are being retained. Use heap dumps to find retained object graphs; use JFR to find call stacks generating allocations over time.

## 10. Heap Dumps and Finding Object Retaining Paths

When heap retention is suspected, capture a heap dump at an appropriate point:

```bash
jcmd 18420 GC.heap_dump /tmp/memory-investigation.hprof
```

Heap dumps can consume disk space, I/O, and cause pauses depending on the JVM, collector, and dump mechanism. Do not capture them continuously in production. Files can contain user data, tokens, payloads, and sensitive information; protect access permissions.

### 10.1. Analyzing with Eclipse MAT

Common workflow:

1. Open the `.hprof` file in Eclipse Memory Analyzer Tool (MAT).
2. View the Histogram to find classes with abnormally high instance counts or shallow sizes.
3. Use the Dominator Tree to find objects holding a large retained heap.
4. Select a suspicious object and run **Path to GC Roots**.
5. Exclude weak/soft references if the goal is to find strong retaining paths.
6. Identify whether the root belongs to a thread, `ThreadLocal`, static field, class loader, JNI global reference, cache, or queue.
7. Cross-reference the retaining path against the business lifecycle to determine whether the data is still needed or stale.

### 10.2. Shallow Size and Retained Size

- **Shallow size:** the memory of the object itself.
- **Retained size:** the memory that could be freed if the object and the objects kept alive solely through it were no longer reachable.
- **Dominator:** an object through which every path from GC roots to another object must pass.

A `HashMap` has a small shallow size but can hold millions of entries and payloads. When hunting leaks, retained size and dominators are usually more useful than sorting solely by shallow size.

### 10.3. Comparing Multiple Heap Dumps

A single heap dump is only a snapshot. If you suspect a leak growing over time, capture two or more dumps at comparable points in the workload and compare:

- Instance count per class.
- Retained heap per dominator.
- Entry counts in caches/queues/registries.
- Class loader and class counts.
- Root paths retaining the same object types.

Compare after the warm-up phase and under equivalent load. If the second dump has more objects merely because traffic was higher, you cannot conclude a leak yet.

## 11. Designing an Experiment to Confirm a Leak

An effective approach is to create a repeatable workload:

1. Start the application and wait for warm-up to finish.
2. Record baseline heap, RSS, Metaspace, thread count, direct buffers, and pool metrics.
3. Send a batch of requests of fixed size and type.
4. Wait for requests to finish and background tasks to drain the backlog.
5. Observe natural GC and record the post-GC live set.
6. Wait with the system idle long enough for TTL/cleanup to run.
7. Repeat the same batch multiple times.
8. Compare the baseline and post-GC live set after each round.
9. If the live set or native memory rises steadily, capture heap dumps/NMT/OS snapshots at the corresponding milestones.
10. Fix a retaining path or allocation source, rerun the exact same workload, and compare.

Example hypothetical results table:

| Round | Post-GC Heap | Cache entries | Queue depth | RSS |
|---:|---:|---:|---:|---:|
| Baseline | 420 MiB | 8,000 | 0 | 1.1 GiB |
| 1 | 455 MiB | 12,000 | 0 | 1.2 GiB |
| 2 | 490 MiB | 16,000 | 0 | 1.2 GiB |
| 3 | 525 MiB | 20,000 | 0 | 1.3 GiB |
| 4 | 560 MiB | 24,000 | 0 | 1.3 GiB |

If cache entries grow in exact proportion to the batch and there is no eviction, data may be retained without bounds. Check the business requirement: if the cache is supposed to have a maximum size, this is uncontrolled retention; if the cache is designed to store every record permanently, evaluate whether that responsibility belongs in a database rather than the heap.

## 12. Interpreting Common Symptoms

| Symptom | Initial Hypothesis | Evidence to Look For |
|---|---|---|
| Heap grows at startup then stabilizes | Warm-up/cache/pool initialization | Stable post-GC live set, cache/pool reaches bounds |
| Sawtooth heap used with a stable trough | Normal allocation churn | Allocation rate, GC frequency, latency within targets |
| Post-GC heap trough rises steadily under fixed load | Object retention/leak | Heap dump comparison, dominator, GC root path |
| Cache entries grow endlessly | Unbounded cache or broken eviction | Entry count, key cardinality, expiry/eviction metrics |
| Queue depth grows alongside heap | Slow consumer or missing backpressure | Producer/consumer rate, task age, payload retained size |
| Thread count rises across load waves | Thread leak or unbounded pool | Thread dump, thread names, executor lifecycle |
| Metaspace grows across redeploys | Class loader leak or dynamic class generation | Class loader stats, class unloading, root path |
| Heap is stable but RSS grows | Native/direct/mapped/thread memory | NMT, BufferPoolMXBean, smaps/VMMap |
| High allocation but stable post-GC | Object churn | JFR allocation samples, CPU/GC cost |
| OOME occurs while heap is nowhere near max | Metaspace/direct/native/thread or OS/container limit | Exception type, NMT, process/cgroup metrics |

These are initial hypotheses, not automatic conclusions. Verify with multiple data sources.

## 13. Comparisons That Easily Lead to Wrong Conclusions

- Comparing a pre-warm-up heap dump with a dump after caches are populated.
- Comparing two dumps with different traffic, datasets, or tenant counts.
- Comparing heap used at a point in time without considering whether GC just ran.
- Using RSS as a substitute for retained heap or using a heap dump to draw conclusions about native memory.
- Treating heap committed not shrinking after GC as proof of a leak.
- Treating a large object count as a leak without checking whether the objects are still needed.
- Treating every cache that holds data long-term as a bug even when it is bounded and has a clear purpose.
- Calling `System.gc()` repeatedly, altering the workload and drawing conclusions from an unrepresentative measurement.
- Looking only at `OutOfMemoryError` without classifying the OOME type and involved memory region.

For a fair comparison, keep the same JDK, collector, heap flags, container limits, workload, warm-up duration, and observation window.

## 14. Fixes by Root-Cause Category

| Cause | Common Fix |
|---|---|
| Static map holding expired sessions | Add unregister/TTL/eviction and an entry count metric |
| ThreadLocal holding request data | `remove()` in `finally`; audit executors and lifecycle |
| Listener/callback not detached | Unregister/cancel when the component or context closes |
| Unbounded queue | Bounded queue, backpressure, rejection, and payload limits |
| Unbounded cache | Maximum size/weight, TTL, and eviction policy |
| Threads/executors not stopped | Manage lifecycle, shut down executors, and bound workers |
| Old class loader retained | Stop threads/timers, clear registries, unregister listeners, drop old references |
| JNI global reference leak | `DeleteGlobalRef()` at end of lifecycle; verify ownership |
| Direct/native allocation leak | Close/free according to API ownership; bound pools; check native allocator |
| Legitimate warm-up growth | Establish post-warm-up baseline and alert on steady-state |

Do not fix by increasing `-Xmx` before understanding the cause. Increasing heap may delay OOME, but it increases container footprint and does not address native leaks or retaining reference paths.

## 15. Designing Meaningful Memory Alerts

Alerts should reflect trends and risk levels, not just a single snapshot threshold:

- Heap after GC or old-gen occupancy increasing continuously across many cycles.
- Metaspace growing rapidly alongside class count/class loader count.
- Direct buffer usage growing and not dropping after the workload ends.
- RSS/container memory approaching the limit even if heap is stable.
- Queue depth or cache size exceeding business limits.
- Thread count growing continuously or exceeding expected thresholds.
- GC frequency/pauses increasing alongside the post-GC live set.

Base alerts on steady-state baselines, load levels, container limits, and headroom. Use time windows to avoid alerting on warm-up or legitimate short spikes.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Rising heap means a memory leak | Warm-up, caches, pools, and heap expansion can normally increase heap |
| GC not reclaiming objects means the collector is broken | Objects may still be reachable via legitimate or unintended roots |
| High allocation rate means high retained heap | Object churn can be high while objects die young and post-GC live set stays stable |
| A cache holding objects long-term is always a leak | A bounded cache with clear eviction/TTL is intentional retention |
| High RSS proves a heap leak | RSS also includes native memory, mappings, stacks, and other resident pages |
| A heap dump is enough to find every memory leak | Heap dumps do not fully describe native allocations and process mappings |
| Heap committed not dropping after GC is a leak | The JVM can keep committed heap for reuse |
| One snapshot is enough to conclude a leak | Time-series data and comparisons under equivalent workloads are required |
| Increasing `-Xmx` solves every OOME | Metaspace, direct/native memory, threads, or container limits can be the cause |
| Calling `System.gc()` is a reliable leak check | Explicit GC may be disabled, causes pauses, and alters behavior |

## 17. Self-Check

1. Distinguish normal growth, intentional retention, and a memory leak.
2. Why is a sawtooth heap-used pattern not necessarily a leak?
3. How does the post-GC live set help when investigating memory trends?
4. How does allocation pressure differ from retained memory?
5. Under what circumstances can caches, connection pools, and thread pools legitimately increase memory?
6. Name common retaining paths from static collections, `ThreadLocal`, listeners, and queues.
7. Why can old class loaders cause Metaspace to grow after redeploy?
8. If heap is stable but RSS grows, where should the investigation expand?
9. How do JFR allocation samples and heap dumps answer two different questions?
10. How do MAT Path to GC Roots and Dominator Tree help confirm a leak?
11. Design a repeatable experiment to check the post-GC live set.
12. Why must equivalent workloads and configurations be maintained when comparing two heap dumps?

## 18. Key Takeaways

Memory growth is not automatically a leak. Warm-up, caches, pools, class loading, JIT, and heap expansion can increase footprint before stabilizing. Intentional retention is valid when it has clear bounds and lifecycle. Leaks occur when objects or native regions continue to be retained or allocated beyond need. Track time series of heap used, post-GC live set, allocation rate, Metaspace, threads, direct buffers, NMT, RSS, and container memory. Distinguish allocation churn from retained heap; use JFR to find allocation sources, heap dumps/MAT to find GC root paths and dominators, and NMT/OS metrics to investigate native growth. Confirm with a repeatable workload, compare after warm-up, and fix the exact retaining path or allocation source.
