# Distinguishing Allocation Rate from Live Data Set

## 1. Two Metrics Answering Two Different Questions

When monitoring the memory of a Java application, two questions must be separated: how much new data does the application create per second, and at a given point in time, how many objects must be retained because they are still reachable?

The first question is about **allocation rate**. The second question is about **live data set** (or **live set**). They are related, yet they are not the same metric.

Allocation rate is a rate over time, typically measured in bytes/second or objects/second. Live set is the amount of data at a point in time, typically estimated from objects remaining reachable after the garbage collector (GC) identifies and reclaims dead objects.

One application may allocate hundreds of MiB per second yet retain only a few tens of MiB after GC. Another application may allocate very little per second yet retain a multi-GiB cache for a long time. These two applications have very different memory profiles and operational challenges.

| Metric | Question | Common units | What it reflects |
|---|---|---|---|
| Allocation rate | How fast are objects created? | MiB/s, bytes/s, objects/s | Pressure from creating new data |
| Live set | How much data is still retained? | MiB, GiB, object count | Size of reachable objects |
| Heap used | How much heap is used at snapshot? | MiB, GiB | Space currently used and not yet reclaimed at measurement time |
| Heap committed | How much heap has the JVM committed from the OS? | MiB, GiB | Heap capacity currently available to the JVM |
| Heap max | Configured/permitted maximum heap limit | MiB, GiB | Heap ceiling of the JVM |
| Process RSS | How much resident RAM does the process occupy? | MiB, GiB | Heap plus native memory, thread stacks, code cache, and other regions |

To diagnose GC or memory leaks, do not substitute one metric for all others. In particular, heap used is not synonymous with live set, and total allocated bytes is not synonymous with retained bytes.

## 2. What Is Allocation Rate?

### 2.1. Definition

Allocation rate is the amount of memory an application allocates per unit of time. It can be measured in two ways:

- **Byte allocation rate:** total bytes allocated per second.
- **Object allocation rate:** number of objects/arrays allocated per second.

Byte allocation rate is usually more useful when evaluating memory pressure, because one million small objects and one million large arrays produce vastly different data volumes.

If an allocation counter increases from $A_1$ to $A_2$ over interval $\Delta t$, it can be estimated as:

```text
allocation rate = (A₂ - A₁) / Δt
```

For example, a thread allocated an additional 600 MiB over 20 seconds:

```text
allocation rate = 600 MiB / 20 s = 30 MiB/s
```

This is the allocation rate during the measurement window. It does not mean the heap grows by 30 MiB every second, because GC can reclaim most objects created during that interval.

### 2.2. What Causes Allocations?

In Java, allocations can come from:

- Instantiating objects with the `new` operator.
- Creating arrays such as `new byte[...]` or `new Object[...]`.
- Boxing, which may create wrapper objects when not optimized away.
- String concatenation and string processing operations.
- Collections expanding backing arrays or creating nodes/entries.
- Streams, lambdas, iterators, `Optional`, and other abstractions when they actually materialize objects.
- Serialization, JSON mapping, logging, and frameworks creating intermediate objects.
- Libraries creating buffers, request/response wrappers, or temporary objects.
- Auxiliary objects created by the runtime or libraries.

Not every object-creation expression in source code necessarily results in a physical heap allocation. The JIT may apply escape analysis, scalar replacement, or dead-code elimination. Conversely, a simple-looking source line can generate many auxiliary objects after compilation.

Therefore, to know actual allocations, measure at runtime rather than simply counting occurrences of `new` in source code.

### 2.3. TLAB Makes Allocation Fast, Not Free

HotSpot typically assigns each thread a small allocation region called a Thread-Local Allocation Buffer (TLAB). When an object fits in the TLAB, the thread can allocate by advancing a pointer in its private region, reducing the need for cross-thread synchronization on the normal allocation path.

When a TLAB runs out of space, the JVM must acquire a new TLAB or fall back to the slow path. Large objects may also be allocated outside the TLAB according to collector policy. Thus, not every object goes through the exact same allocation path.

TLAB makes the common allocation path cheaper, yet allocation still consumes memory, requires object-state initialization, and creates work for GC. An application with a very high allocation rate can still burn significant CPU and memory bandwidth even if most objects die very quickly.

### 2.4. Allocation Rate Is Not Heap Growth Rate

Suppose a request creates 5 MiB of temporary objects and the service handles 20 requests per second. The allocation rate is roughly:

```text
5 MiB/request × 20 request/s = 100 MiB/s
```

If request objects are no longer referenced after the response completes, GC can reclaim most of that data in subsequent cycles. Heap used will rise and fall with the rhythm of allocation and reclamation.

You can visualize it as:

```text
Heap used
  ^
  |       /|       /|       /|
  |      / |      / |      / |
  |_____/  |_____/  |_____/  |____> time
       GC       GC       GC

Allocation rate: stream of new objects entering the heap
Live set:        what remains after dead objects are reclaimed
```

The sawtooth pattern is a general model commonly seen in workloads with many short-lived objects. The exact shape depends on the collector, heap size, GC timing, and workload characteristics.

## 3. Live Set and Reachable Objects

### 3.1. What Is a Live Object?

An object is considered live if GC determines it is still reachable from GC roots under Java and collector reference rules. Common roots include:

- References in stacks of active threads.
- Static fields and retained class state.
- JNI references and certain JVM-managed handles.
- Monitors, runtime structures, and other internal roots.
- References from other objects already determined to be live.

If an object no longer has a strong reachability path from GC roots, it becomes eligible for collection. That does not mean it is reclaimed the instant its last reference disappears; the collector reclaims it according to its own schedule and algorithm.

Special reference types such as weak, soft, phantom, and legacy finalization have their own rules. Do not oversimplify all references to "has a reference = alive, no reference = dead" while ignoring reference types and their processing rules.

### 3.2. When Is Live Set Measured?

In practice, live set is typically estimated by the amount of data remaining after an appropriate GC cycle or by analyzing a heap dump. This is a point-in-time measurement, not the cumulative total of objects ever created.

Keep in mind:

- With collectors that have concurrent phases, the heap can change while GC is running; log figures may reflect different points within the cycle.
- Post-GC heap can still contain free space, padding, fragmentation, or memory-management metadata.
- Some collectors may retain live objects in regions/spaces not yet reclaimed at the exact same moment.
- Taking a heap dump snapshot can alter timing and carry significant overhead.
- Objects can be temporarily retained by local variables, stack frames, caches, queues, or waiting threads.

Thus, live set is the concept of retained objects, whereas post-GC heap used is an approximation dependent on the collector and measurement timing.

### 3.3. Retained Size and Shallow Size

When analyzing a heap dump, distinguish:

- **Shallow size:** the memory occupied directly by the object itself, excluding referenced objects.
- **Retained size:** the memory that could be freed if that object and objects kept alive solely through it became unreachable; typically computed by heap analyzers using a dominator tree.

For example, a cache object has a small shallow size yet holds millions of entries and byte arrays. The cache's shallow size may be just a few dozen bytes, while its retained size reaches multiple GiB.

Retained size helps pinpoint which object or collection holds large amounts of memory. To understand why it stays alive, trace the reference chain back to a GC root.

## 4. Heap Used, Committed, Max, and Process Memory

### 4.1. Heap Used

Heap used is the amount of heap reported by the JVM as currently in use at snapshot time. This figure can include both live objects and dead objects not yet reclaimed by GC.

Example:

- After GC, heap used is 300 MiB.
- During a processing burst, the application allocates another 400 MiB.
- Before the next GC, heap used may approach 700 MiB.
- After GC, if most new objects have died, heap used may drop back close to 300 MiB plus any newly retained live data.

Hence, heap used at a single point in time is insufficient to conclude a memory leak.

### 4.2. Heap Committed

Heap committed is the heap capacity the JVM has committed and has ready for use. It can be much larger than the amount of live objects.

The JVM may expand or shrink committed heap depending on the collector and configuration. Committed heap also does not necessarily map one-to-one with physical resident RAM at every moment.

### 4.3. Heap Max

Heap max is the maximum heap capacity the JVM can use under its configuration and environment. Common options:

```bash
java -Xms512m -Xmx4g -jar app.jar
```

- `-Xms` sets the initial or minimum heap size per configuration.
- `-Xmx` sets the maximum heap size.

If the live set approaches heap max, the JVM has little room to absorb allocation bursts and little headroom for the collector. However, raising heap max does not automatically fix memory leaks or allocation churn; it only changes the heap budget and may delay when the issue surfaces.

### 4.4. Process RSS Is Not the Heap

Process RSS can include:

- Resident Java heap.
- Metaspace and class metadata.
- JIT code cache.
- Platform thread stacks.
- Direct buffers and native allocations.
- JNI/native libraries.
- GC data structures, compiler, and JVM internal memory.
- Memory-mapped files and other regions.

A process with low heap used but high RSS may still be consuming significant native memory. When RSS grows while heap live set stays stable, widen the investigation to direct buffers, thread counts/stacks, metaspace, JNI, and native libraries.

With HotSpot, you can enable Native Memory Tracking (NMT) at startup to track some internal JVM memory categories:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT helps classify areas like threads, classes, code, GC, and compiler. This tool carries overhead and does not replace OS RSS metrics; it also does not necessarily track every allocation managed independently by third-party native libraries.

## 5. Relationship Between Allocation Rate, Object Lifetime, and Live Set

### 5.1. Lifetime Determines How Much Allocation Is Retained

Two applications with the exact same allocation rate can still have vastly different live sets if their objects have different lifetimes.

A useful estimation model in steady-state workloads is:

```text
average live data ≈ allocation rate × average object lifetime
```

This is an intuitive application of Little's Law to allocated data. For the formula to be meaningful, the workload must be relatively steady; lifetime must be interpreted on a byte-weighted basis if object sizes vary widely. This is an estimate, not an exact formula for every collector or fluctuating workload.

Example with a 40 MiB/s allocation rate:

| Average lifetime | Estimated live data |
|---:|---:|
| 0.25 seconds | 10 MiB |
| 2 seconds | 80 MiB |
| 10 seconds | 400 MiB |
| 30 seconds | 1,200 MiB |

With the same 40 MiB/s allocation rate, if objects live longer, the amount of retained data grows dramatically.

### 5.2. Not Every Object Lives for the Same Duration

A real workload typically has multiple lifetime cohorts:

- Objects living only within a single method.
- Objects living until a request completes.
- Objects sitting in a queue waiting for workers.
- Objects living for a session or transaction.
- Cache entries living until TTL or eviction.
- Objects living for the entire application lifetime.
- Class metadata or runtime objects with their own lifecycles.

The lifetime distribution matters more than a single average. A small group of large, long-lived objects can dominate the live set even if most other objects are reclaimed rapidly.

### 5.3. Retention Paths Create the Live Set

Objects persist because a reference path remains from a root. Common retention paths:

- Static maps or singletons holding caches.
- Global collections that fail to remove old entries.
- `ThreadLocal` retaining objects for the thread's lifetime.
- Queues with backlogs where consumers are slower than producers.
- Registered listeners/observers that are never unregistered.
- Callbacks, futures, or tasks capturing request contexts.
- `ClassLoader` or plugin registries retaining obsolete classes and objects.
- Session or connection pools with poorly bounded limits.

If an object is no longer needed functionally yet remains reachable, GC cannot reclaim it. This is a form of retention leak; the cause usually lies in reference lifecycle management, not a GC "failing to work."

## 6. Four Workload Archetypes Combining Allocation Rate and Live Set

Allocation rate and live set are two independent axes. Workloads can be grouped into four quadrants:

| Allocation rate | Live set | Characteristics | Common risks |
|---|---|---|---|
| Low | Low | Few objects created and little data retained | Usually minimal heap pressure |
| High | Low | Many short-lived objects reclaimed frequently | Frequent young GCs, higher CPU and memory bandwidth |
| Low | High | Few new objects, large caches/graphs held long-term | Large baseline heap, old-gen pressure, retention leaks |
| High | High | High object-creation throughput and heavy long-lived data | GC must handle both heavy allocation and retaining/relocating large data |

### 6.1. High Allocation, Low Live Set: Allocation Churn

Example: an API receives JSON requests, creating DTOs, maps, Strings, and intermediate response objects. Once the request finishes, most objects are unreferenced.

Signs:

- High allocated bytes/s.
- Frequent young GCs.
- Heap used climbs quickly between GCs and drops sharply afterward.
- Post-GC usage remains relatively stable.
- Object counts in post-GC heap dumps do not grow substantially over time.

This may be a valid workload, yet it burns CPU creating and reclaiming too many objects. Optimizations can include reducing copies, avoiding redundant conversions, eliminating intermediate objects, using more efficient APIs, or bounded, deliberate buffer reuse.

Do not immediately pool every small object. Pooling can extend lifetime, raise retention, introduce synchronization, and forfeit JIT optimizations. Only consider pooling when profiling proves a specific allocation is a bottleneck and pool management overhead is lower than the gain.

### 6.2. Low Allocation, High Live Set: Retained Heap

Example: an application loads a large catalog at startup and keeps it in a cache. Afterward traffic and allocation rate are low, yet the cache retains multiple GiB.

Signs:

- Low allocated bytes/s.
- Post-GC heap remains high.
- Histograms show high entry/object counts.
- Dominator tree points to a cache, static map, or root holding a large graph.

This is not necessarily a memory leak. Caching may be intentional by design. Evaluate maximum capacity, TTL, eviction, hit rate, and business requirements. If objects are no longer needed yet remain reachable, fix the retention path.

### 6.3. High Allocation, High Live Set: High Throughput and High Retention

Example: an event-processing pipeline allocates many objects per second while queues and batch buffers retain many pending events.

Signs:

- High allocated bytes/s.
- Queue depth and live object counts grow with load.
- Survivor/promotion or old-gen occupancy rises.
- GC consumes heavy CPU or pauses lengthen as the heap nears its limit.
- When producers outpace consumers, the live set may keep growing.

Measure producer rate, consumer throughput, queue depth, object size, and lifetime together. Solutions may include backpressure, bounded queues, shrinking payloads, speeding up consumers, or changing how batches are buffered. Simply increasing the heap only delays outages if queues grow unbounded.

### 6.4. Low Allocation, Low Live Set

This is usually an idle workload or a lightweight task. If process RSS is still high, inspect native memory, metaspace, thread stacks, direct buffers, or memory mappings instead of blaming heap objects by default.

## 7. Generational GC: Where Allocation Rate and Survival Rate Meet

### 7.1. The Generational Hypothesis

Many collectors use a generational model based on the observation that most objects die young. The heap is organized into regions or generations with analogous roles:

- An area for new allocations, commonly called Eden or the young generation.
- Areas holding objects surviving one or more cycles, commonly called Survivor spaces.
- An area holding longer-lived objects, commonly called the Old generation or Old regions.

Details differ by collector. G1 uses regions rather than fixed contiguous spaces, yet still assigns regions Eden, Survivor, and Old roles. Generational ZGC introduces generational separation in modern JDKs. Some modes/collectors use different models; read the documentation for your exact JDK and active collector.

### 7.2. High Allocation Rate Makes Young Collections More Frequent

If an application allocates rapidly, space reserved for new objects fills up faster. The collector must collect this area to reclaim capacity.

When most objects are short-lived, GC can reclaim substantial data at relatively low cost. This is why a high allocation rate does not automatically imply a high live set or a memory leak.

Even so, every collection has costs: pausing or coordinating application threads, scanning roots, processing remembered sets/card tables depending on collector, copying/evacuating live objects, and updating references.

### 7.3. Survival Rate and Promotion

An object surviving multiple young collection cycles may be kept in Survivor or promoted to the area for long-lived objects, depending on collector and age/capacity policies.

Terms:

- **Survival rate:** proportion of bytes or objects surviving a collection.
- **Promotion rate:** rate at which bytes move to the old/long-lived area.
- **Promotion pressure:** pressure on the long-lived region caused by many surviving objects.
- **Old-gen occupancy:** amount of data occupying old/long-lived regions at snapshot.

A high allocation rate combined with a high survival rate can drive up the promotion rate. As the old region/generation fills up, the collector must process more long-lived data, potentially increasing concurrent work or mixed/full collections depending on collector.

### 7.4. Large Objects and Special Allocations

Some collectors have dedicated paths for large objects. For instance, G1 uses the humongous object concept for objects exceeding a region-based threshold. Large arrays can create region pressure and fragmentation distinct from many small objects.

When overall allocation rate looks moderate yet GC struggles, inspect object size distributions, large arrays, allocation failures, and region occupancy rather than just total MiB/s.

## 8. Measuring Allocation Rate in Java

### 8.1. Measuring with `ThreadMXBean` on HotSpot/OpenJDK

HotSpot provides the `com.sun.management.ThreadMXBean` extension to read bytes allocated by a thread. This is not a mandatory portable API across every JVM, but it is useful when measuring a workload segment on a single thread.

Example:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public final class AllocationRateProbe {
    public static void main(String[] args) {
        ThreadMXBean bean =
            (ThreadMXBean) ManagementFactory.getThreadMXBean();

        if (!bean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException(
                "Thread allocation measurement is not supported"
            );
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long beforeBytes = bean.getThreadAllocatedBytes(threadId);
        long startNanos = System.nanoTime();

        runWorkload();

        long elapsedNanos = System.nanoTime() - startNanos;
        long afterBytes = bean.getThreadAllocatedBytes(threadId);

        if (beforeBytes < 0 || afterBytes < beforeBytes || elapsedNanos <= 0) {
            throw new IllegalStateException("Invalid allocation measurement");
        }

        long allocatedBytes = afterBytes - beforeBytes;
        double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
        double mibPerSecond =
            allocatedBytes / (1024.0 * 1024.0) / elapsedSeconds;

        System.out.printf(
            "Allocated: %.2f MiB, rate: %.2f MiB/s%n",
            allocatedBytes / (1024.0 * 1024.0),
            mibPerSecond
        );
    }

    private static void runWorkload() {
        // Call the workload to measure here.
    }
}
```

How to read the output:

- Sample the counter before and after the same workload segment.
- Use `System.nanoTime()` to measure elapsed duration.
- Divide increased bytes by execution time.
- Repeat multiple times with representative workloads and load levels.

Limitations:

- This API is a JDK extension, not a portable contract across every JVM.
- Measuring the current thread excludes allocations performed by other worker threads.
- Counters may be unavailable or return negative values if a thread is no longer valid/supported.
- Enabling instrumentation and running probes can add overhead; do not treat results from a small microbenchmark as representative of production.
- Allocations eliminated by the JIT will not show up as physical heap allocations in runtime measurements.

If the workload uses executors or multiple threads, measure the relevant threads or use JFR/profilers capable of aggregating per-thread allocations.

### 8.2. Measuring Heap Usage with `MemoryMXBean`

The Java Management API provides a heap usage snapshot:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapUsageProbe {
    public static void printHeapUsage() {
        MemoryUsage usage =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.printf(
            "used=%d MiB, committed=%d MiB, max=%d MiB%n",
            toMiB(usage.getUsed()),
            toMiB(usage.getCommitted()),
            toMiB(usage.getMax())
        );
    }

    private static long toMiB(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024L * 1024L);
    }
}
```

`getUsed()` is heap usage at snapshot time, not exact live set. `getCommitted()` and `getMax()` likewise do not indicate how many objects are reachable. Combine this snapshot with GC logs and post-collection data.

### 8.3. `MemoryPoolMXBean` and `GarbageCollectorMXBean`

`MemoryPoolMXBean` provides usage by pool/region exposed by the JVM. Pool names and partitions depend on the collector; do not hardcode assumptions that every JVM has `Eden Space`, `Survivor Space`, and `Old Gen`.

`GarbageCollectorMXBean` provides cumulative collection counts and collection times at the collector level. You can take deltas between two snapshots to compute GC frequency and GC time over an interval. These counters alone do not tell you allocation rate or live set.

## 9. Using GC Logs to Distinguish Churn from Retention

### 9.1. Enabling GC Logging

On JDK 9 and later, unified logging can be enabled as follows:

```bash
java -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags -jar app.jar
```

On JDK 8, you can use:

```bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
```

Exact syntax and appropriate detail depend on the JDK version and collector. GC logs can provide:

- Timestamp and type of collection.
- Heap/pool usage before and after collection.
- Pause duration.
- Eden, Survivor, Old, or region info depending on collector.
- Object/survivor age and promotions where supported by the collector.
- Concurrent phases, allocation failures, or signs of memory pressure.

### 9.2. Reading Before/After GC

An illustrative log line:

```text
Pause Young: 640M->180M(2048M), 0.025s
```

This can be read generally as:

- Before collection, heap usage was about 640 MiB.
- After collection, heap usage was about 180 MiB.
- Heap capacity reported in parentheses is about 2,048 MiB.
- The pause for this example collection was about 25 ms.

The 180 MiB after collection is an indicator of remaining data and heap state per collector, not an exact measurement of the retained object graph. Compare equivalent GCs under the same workload.

### 9.3. Recognizing Allocation Churn

Common signs:

- Frequent young collections.
- Heap used rises quickly between collections.
- Heap used drops sharply after collection.
- Post-GC levels stay stable across many cycles.
- Promotion and old occupancy do not climb abnormally.

This suggests many objects are allocated and die early. Continue measuring allocations by class, method, and thread to find the source of churn.

### 9.4. Recognizing a Growing Live Set

Notable signs:

- Post-GC heap climbs across cycles under comparable workload.
- Old-gen/old-region occupancy rises persistently.
- High promotion rate or objects surviving many collections.
- GC reclaims steadily less relative to pre-collection heap usage.
- Heap approaches its limit even without corresponding traffic growth.

This is a sign to investigate retention, though not yet proof of a memory leak. Live set can legitimately grow due to cache warmup, session counts, loaded datasets, or growing workload. Compare at equivalent traffic, warmup duration, and business state.

## 10. Using JFR and Heap Dumps to Find Allocation and Retention Sources

### 10.1. Java Flight Recorder

JFR supports observing allocations via events and sampling. On supporting JDKs, you may encounter events such as:

- `jdk.ObjectAllocationSample`: allocation samples, useful for finding classes/methods creating heavy data.
- `jdk.ObjectAllocationInNewTLAB`: events associated with allocations triggering a new TLAB.
- `jdk.ObjectAllocationOutsideTLAB`: allocations occurring outside TLABs.
- Other thread/allocation/GC events depending on runtime and recording configuration.

Not every event is enabled by default or identical across versions. Allocation samples are sampled data, not exact records of every object. Finer-grained events may incur higher overhead; check event metadata and recording configuration for your exact JDK.

Start a recording:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

View summary:

```bash
jfr summary allocation.jfr
```

Print allocation samples if present in the recording:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

JFR helps answer which classes or call paths produce notable allocations. To measure exact total allocation, use appropriate counters or a profiler with verified allocation accounting; do not sum raw samples and treat them as exact total bytes.

### 10.2. Heap Histogram

A histogram shows object counts and total shallow size per class at sample time. On HotSpot, you can use:

```bash
jcmd <pid> GC.class_histogram
```

A histogram can reveal which `byte[]`, `String`, `HashMap` nodes, or DTOs account for many objects/bytes. A histogram does not show the full reference chain keeping objects alive.

Running a histogram can have noticeable impact depending on heap size and options. Use it in a controlled manner in production and consult documentation for the running JDK.

### 10.3. Heap Dump and Dominator Tree

A heap dump can be captured on HotSpot:

```bash
jcmd <pid> GC.heap_dump filename=heap.hprof
```

Heap dumps can be opened in Eclipse MAT or compatible tools to examine:

- Per-class histogram.
- Shallow size and retained size.
- Dominator tree.
- Paths to GC roots.
- Collections, maps, queues, or objects retaining large graphs.

Heap dumps can be huge, time-consuming, and cause pauses/process impact. They can also contain passwords, tokens, customer data, and sensitive payloads. Control access permissions, storage locations, and retention. Capture dumps following approved operational procedures.

### 10.4. Distinguishing High-Allocation Objects from High-Retention Objects

Two questions need different tools:

- To know **who allocates objects**, use JFR allocation events/samples or an allocation profiler to inspect classes, methods, and threads.
- To know **who retains objects**, use a heap dump, dominator tree, and paths to GC roots.

A class may appear heavily in allocation profiles yet barely exist in the post-GC heap. Conversely, a cache entry created long ago may not appear in recent allocation samples yet still retain multiple GiB.

## 11. Analyzing Memory Leaks and Allocation Churn

### 11.1. Allocation Churn Is Not Necessarily a Leak

Allocation churn occurs when an application creates many temporary objects and GC must reclaim them continuously. Post-GC heap can remain stable even at a very high allocation rate.

Example:

```java
static byte[] buildResponse(byte[] request) {
    byte[] response = new byte[request.length * 2];
    // Populate response data.
    return response;
}
```

If `response` is sent and no longer referenced, the object can be reclaimed. However, if each request creates multiple copies, Strings, and intermediate buffers, the allocation rate rises even with a stable live set.

### 11.2. A Memory Leak Is Unintended Retention

A memory leak in Java is usually an object no longer needed functionally that remains reachable via a reference chain. Example:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class RequestRegistry {
    private static final Map<String, RequestContext> REQUESTS =
        new ConcurrentHashMap<>();

    public static void register(String id, RequestContext context) {
        REQUESTS.put(id, context);
    }

    // Without a remove/expiry mechanism, the map can grow forever.
}
```

If the request completes without removing its entry, the registry continues holding `RequestContext` and the entire object graph it references. Allocation rate may be low after the initial phase, yet the live set keeps growing.

How to investigate:

1. Compare post-GC heap at checkpoints with comparable load.
2. Capture a heap dump when live set is high.
3. Inspect the dominator tree to find roots holding high retained bytes.
4. Follow paths to GC roots to identify which static field, thread, queue, listener, or cache retains the object.
5. Check lifecycle: are entries removed, expired, closed, or deregistered?
6. Verify fixes using the same workload and measurement approach.

### 11.3. Cache Growth Is Not Automatically a Leak

A cache can raise the live set during warmup and then reach a steady state. Distinguish:

- Caches with size/weight bounds and eviction.
- Caches with TTL that do not strictly cap maximum capacity.
- Caches unbounded by input key cardinality.
- Caches holding objects larger than expected.
- Caches retaining classloaders or objects via unintended reference chains.

Inspect cache size, hit/miss rates, eviction counts, key cardinality, and retained size. If the live set grows endlessly under a steady workload without a cap, re-evaluate the retention policy.

## 12. Repeatable Measurement and Diagnosis Workflow

A practical workflow should separate measuring allocation from measuring live set:

### Step 1: Record Baseline

Collect JDK version, collector, `-Xms`/`-Xmx`, container memory limit, thread count, traffic, throughput, and latency. Document warmup time and workload.

### Step 2: Measure Allocation Rate

Use `ThreadMXBean` extensions, JFR, or an allocation profiler. Measure over a long enough window under a representative workload. If multithreaded, analyze both per-thread and aggregate numbers.

### Step 3: Measure Heap Usage and GC Behavior

Record heap used/committed/max, pool usage, GC count/time, and GC logs. Cross-check before/after collection heap, pauses, and promotions.

### Step 4: Estimate Live Set

Compare heap usage after equivalent collections under steady load. When greater precision on the object graph is needed, capture a heap dump and analyze retained sizes.

### Step 5: Classify the Workload

Place allocation rate and live set on two axes: churn, retention, both high, or both low. Do not conclude a leak solely from allocation rate or RSS.

### Step 6: Find Creation or Retention Sources

Use JFR/allocation profilers to locate object producers. Use heap dumps/dominator trees/paths to GC roots to locate retention paths.

### Step 7: Make Targeted Changes

- For churn: reduce intermediate objects, copies, boxing, unnecessary formatting/logging; re-measure.
- For retention: fix lifecycle of caches, queues, listeners, `ThreadLocal`, or registries; add bounds and eviction.
- For both: control producer/consumer balance, payloads, and queues; reduce allocations while bounding queued data.
- For high RSS with low live heap: investigate native memory, metaspace, direct buffers, and thread stacks.

### Step 8: Verify After Changes

Run the same workload, warmup duration, and measurement interval. Compare allocated bytes/s, post-GC heap, promotion, GC CPU/pauses, retained size, throughput, and latency. An optimization that lowers heap used temporarily while worsening CPU or latency may not be a real improvement.

## 13. Metrics and Tools to Read Together

| Metric/Tool | Can answer | Cannot answer by itself |
|---|---|---|
| Thread allocation bytes | How many bytes did a thread allocate during the window? | Which objects remain alive after GC? |
| JFR allocation sample | Which classes/methods show notable allocation? | Exact total allocation if using only samples |
| Heap usage MXBean | What are current heap used/committed/max? | Exact live set |
| GC log | When do collections run, and what are pauses and before/after heap? | Specific reference paths retaining objects |
| `MemoryPoolMXBean` | Pool/region usage reported by runtime | Allocation call paths |
| `GarbageCollectorMXBean` | Cumulative GC count and time | Allocation rate and retention paths |
| Heap histogram | Which classes have high object counts/shallow bytes? | Which objects retain large graphs |
| Heap dump + dominator | Which object graphs hold high retained bytes? | Which method allocated each object without allocation traces |
| OS RSS/native memory tools | How much memory are the process and native regions using? | Heap live set from RSS alone |

Reading metrics along the same timeline helps isolate causes. For example, rising allocation rate with frequent young GCs but stable post-GC heap points to churn; steadily rising post-GC heap with retained size concentrated in one registry points to retention.

## 14. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Allocating 1 GiB means the heap grew by 1 GiB | Most objects may have died and been reclaimed by GC. |
| Heap used is the live set | Heap used can still include unreclaimed garbage. |
| Heap committed is the amount of live objects | Committed is heap capacity reserved by the JVM, not retained object bytes. |
| High RSS proves a Java heap leak | RSS also includes native memory, metaspace, stacks, code cache, and other regions. |
| High allocation rate is always a memory leak | It can simply be many short-lived objects and GC churn. |
| Low allocation rate proves there is no leak | A cache or registry can retain objects long-term despite few new allocations. |
| Frequent GC proves the heap is too small | It may be driven by high allocation rate; inspect survival, pauses, live set, and throughput. |
| Increasing `-Xmx` always fixes the issue | Larger heap may delay OOM without fixing retention leaks or unbounded queues. |
| A histogram shows which objects retain memory | Histograms mainly show counts and shallow size; use dominator/paths to GC roots. |
| JFR allocation sample is an exact byte total | Sampling produces sampled estimates; understand events and estimation rules. |
| Object pools always reduce GC pressure | Pools can extend lifetimes, raise live set, and add synchronization overhead. |

## 15. Key Takeaways

Allocation rate is how fast an application creates new objects and arrays over time. Live set is the amount of objects still reachable and requiring retention at a point in time. An application can have a high allocation rate yet a low live set if objects die quickly; conversely, an application can have a low allocation rate yet a large live set due to caches, queues, sessions, or reference chains retaining data long-term.

Heap used, committed, max, and process RSS are distinct metrics. Snapshot heap used is not synonymous with live set; RSS also includes many off-heap native areas. To understand GC, read before/after collection heap and post-collection trends under the same workload. To locate object creation sources, use allocation profiling/JFR; to locate why objects remain alive, use heap dumps, dominator trees, and paths to GC roots.

An effective investigation measures two independent axes: allocated bytes per second and retained/live data after collection. From there, determine whether the issue is allocation churn, a retention leak, a workload holding large data, or native memory pressure. Optimize only after knowing where objects are created, how long they live, and who is retaining them.
