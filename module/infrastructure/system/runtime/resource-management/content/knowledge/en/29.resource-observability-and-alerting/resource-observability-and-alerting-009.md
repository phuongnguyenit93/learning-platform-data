# Measuring Direct Buffers, Caches, Queues, and Total Retained Bytes

## Objectives

A JVM can have low heap usage while the process still creeps toward the container memory limit. Direct buffers, mapped buffers, caches, queues, and in-flight requests can retain huge amounts of bytes off-heap or keep large object graphs alive inside the heap. Looking only at entry counts, queue depth, or heap used misses major pieces of the memory footprint.

Measuring resources in bytes helps answer:

- How many bytes of direct buffers are currently in use?
- How much capacity is the allocator holding for reuse?
- How much data and metadata does a cache retain?
- How much pending payload is sitting in queues?
- How many bytes are retained by in-flight operations?
- What is the total memory attributable to these groups?
- Are numbers double-counted across views, caches, queues, and allocators?

After this lesson, learners can:

- Distinguish requested, allocated, capacity, in-use, and retained bytes.
- Read `BufferPoolMXBean` for direct and mapped buffers.
- Monitor pooled allocator memory and separate active from reserved memory.
- Measure caches by weight rather than entry count alone.
- Measure queues and in-flight payloads in bytes.
- Design byte budgets with lifecycle-bound acquire/release.
- Avoid double-counting `ByteBuffer` views and shared object graphs.
- Reconcile JVM metrics with RSS and cgroup memory.
- Build dashboards, alerts, and runbooks for memory retention.

Examples use Java/JMX, Linux, and pseudocode. Specific metrics depend on JDK, allocator, cache library, queue implementation, and container runtime; always verify the semantics of your running versions.

## 1. Why Measure in Bytes?

Object or entry counts do not accurately reflect memory cost. A cache with 10,000 tiny entries can be lighter than one with 500 entries holding large payloads. A queue with 100 tasks can hold 1 MiB or 1 GiB depending on payloads and object graphs.

Example:

| Structure | Count | Average Retained Size | Estimated Payload |
| --- | ---: | ---: | ---: |
| Cache A | 10,000 entries | 1 KiB | 9.77 MiB |
| Cache B | 500 entries | 256 KiB | 125 MiB |
| Queue A | 100 tasks | 4 KiB | 0.39 MiB |
| Queue B | 100 tasks | 2 MiB | 200 MiB |

Counts remain useful for measuring cardinality and per-entry overhead, but must be paired with byte weights to understand memory.

## 2. Distinguishing Byte Types

Memory metrics often carry distinct semantics:

| Concept | Meaning |
| --- | --- |
| Requested bytes | Bytes requested by the caller |
| Allocated bytes | Bytes actually granted by the allocator for the allocation |
| Capacity bytes | Storage capacity a buffer can hold |
| In-use bytes | Capacity currently held by callers or operations |
| Idle/cached bytes | Capacity retained by a pool for reuse |
| Retained bytes | Memory still held or managed by a structure |
| Reserved/committed bytes | Memory reserved or committed for a region |
| Resident bytes | Memory pages currently in RAM as reported by the OS |

Do not substitute these metrics for one another. A pool can have low in-use bytes while holding high retained capacity; process RSS can be lower than reserved capacity if some pages are not yet resident.

## 3. Direct Buffers Do Not Live in the Java Heap

Java NIO allows creating direct buffers:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);
~~~

A direct buffer's data region resides outside the Java heap and can suit native I/O. Even so, direct memory still consumes process/container memory.

Direct buffers can eliminate certain copies, though they do not guarantee every I/O path is zero-copy. Allocation costs, page faults, native allocations, and lifecycle cleanup still must be accounted for.

Heap buffers and direct buffers have different lifecycles:

- Heap buffer: wrapper object and backing array reside in the heap and are managed by GC.
- Direct buffer: wrapper object resides in the heap while backing data sits off-heap; reclamation is managed internally by the JVM.
- Pooled direct buffer: an allocator can retain chunks/pages for reuse after callers release buffers.

## 4. Reading BufferPoolMXBean

The JVM exposes `BufferPoolMXBean` to observe buffer pools such as `direct` and `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    String name = pool.getName();
    long count = pool.getCount();
    long capacity = pool.getTotalCapacity();
    long memoryUsed = pool.getMemoryUsed();

    System.out.printf(
        "%s count=%d capacity=%d memoryUsed=%d%n",
        name, count, capacity, memoryUsed
    );
}
~~~

Key fields:

- `getCount()`: number of buffers in the pool.
- `getTotalCapacity()`: total capacity of the buffers.
- `getMemoryUsed()`: JVM-estimated memory used for the pool.

Some implementations may return `-1` when a value cannot be estimated. Preserve unknown/unavailable state separately; never convert `-1` to `0`, which causes dashboards to falsely report zero memory.

Pool names are typically `direct` and `mapped` on HotSpot, but do not hardcode assumptions about pool names or sets across all JVM vendors.

## 5. Capacity Does Not Equal Memory Used

`getTotalCapacity()` sums buffer capacities. `getMemoryUsed()` is the JVM's estimate of memory used for the pool; the two numbers can differ due to alignment, allocation granularity, and implementation details.

Do not interpret:

- `totalCapacity` as exact RSS.
- `memoryUsed` as all native memory of the process.
- `count` as the number of requests currently using buffers.

`BufferPoolMXBean` observes pools exposed by the JVM. It does not automatically aggregate all native allocations from JNI, C/C++ libraries, Netty allocators, or application memory mappings.

Measure both direct and mapped pools, and reconcile them with native memory and container memory.

## 6. Direct Buffer Capacity and Memory Limits

The JVM can cap direct buffer allocations via `MaxDirectMemorySize`:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

This limit is not the container memory limit. The process still needs heap, metaspace, code cache, thread stacks, native libraries, mapped memory, and other native regions.

Do not set `MaxDirectMemorySize` equal to the entire container memory limit. Leave headroom for other regions and verify whether your specific allocator obeys this cap or maintains a separate native allocation budget.

When direct buffer allocation fails, the JVM can throw an `OutOfMemoryError` related to direct buffer memory. Distinguish this error from Java heap space errors and container OOM kills.

## 7. Pooled Allocators: Active vs. Reserved Memory

A pooled allocator can retain chunks/pages after callers release buffers to serve future acquisitions.

Concepts:

- Active/in-use: capacity currently held by callers.
- Pooled/idle: capacity with no current caller, retained by the allocator.
- Reserved/allocated: memory regions requested by the allocator from the OS or native allocator.
- Unused capacity in chunks: space not currently assigned to an active allocation.

A pool can report high reserved memory after traffic drops even while in-use bytes are already low. This may be intentional retention by design rather than a leak.

What matters is having a maximum retained capacity, an eviction policy, and metrics separating active from idle memory.

## 8. Netty Allocator Metrics

If an application uses Netty `PooledByteBufAllocator`, the allocator exposes metrics via `PooledByteBufAllocatorMetric` and arena metrics. Illustrative example:

~~~java
PooledByteBufAllocatorMetric metric =
    PooledByteBufAllocator.DEFAULT.metric();

long usedHeap = metric.usedHeapMemory();
long usedDirect = metric.usedDirectMemory();
int heapArenas = metric.numHeapArenas();
int directArenas = metric.numDirectArenas();
int threadLocalCaches = metric.numThreadLocalCaches();
~~~

Verify metric APIs and method names against your exact Netty version. `usedDirectMemory`/`usedHeapMemory` reflect memory managed by the allocator per implementation; do not assume they equal bytes actively used by application payloads.

To understand fragmentation and retention, also inspect arena/chunk/subpage metrics if exposed by your version, along with active buffer counts and allocation/deallocation rates.

## 9. Do Not Confuse Pool Retention with Leaks

| Phenomenon | In-Use | Idle/Reserved | Trend After Load Drops |
| --- | --- | --- | --- |
| Pool retention | Drops | May remain high | Plateaus at cache cap |
| Leak | Rises or fails to drop | Unexplained portion growing | Keeps climbing across cycles |
| Allocation churn | Fluctuates | May rise/fall continuously | High allocation rate |
| Fragmentation | May stay below capacity | Capacity inefficiently distributed | High memory despite low requested bytes |

A pool configured to cache chunks for reuse may not immediately return memory to the OS. Inspect in-use, allocator retained, leak detectors, and memory limits before jumping to conclusions.

## 10. Caches Must Be Measured by Weight

Cache entry counts do not reflect memory when values vary in size.

Estimate cache weight:

\[
W_{\text{cache}} =
\sum_{i=1}^{N}
W(\text{key}_i,\text{value}_i)
\]

Weight can include:

- Key bytes or object estimate.
- Value payload bytes.
- Estimated metadata/entry overhead.
- Auxiliary structures owned by the cache.

Weight does not necessarily equal exact retained heap size. If values reference objects shared elsewhere, summing the full object graph per cache entry double-counts shared memory.

## 11. Caffeine maximumWeight

With Caffeine, use a weigher to bound the cache by weight:

~~~java
Cache<String, Payload> cache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, Payload value) ->
        estimateBytes(key, value))
    .recordStats()
    .build();
~~~

This example uses 256 MiB as an illustrative maximum weight. Caffeine's `Weigher` returns an `int` per entry; designs must handle oversized entries without producing negative estimates or integer overflow.

Weight is an application-model estimate, not a heap profiler. `maximumWeight` caps total weight managed by the cache per library semantics; it does not cap the entire object graph a cache might indirectly reference under every configuration.

## 12. TTL Is Not a Memory Cap

Expire-after-write/access controls entry age, not peak memory:

- A burst can insert millions of entries before TTL expires.
- Expire-after-access can keep hot entries alive indefinitely.
- Cleanup may run only during maintenance cycles.
- A brand-new entry can still be huge despite short age.

Combine:

- `maximumSize` or `maximumWeight`.
- Freshness-appropriate TTL.
- Admission policies to skip caching low-reuse data.
- Value size limits.
- Eviction metrics.

Never rely on TTL alone to protect container memory.

## 13. Estimating the Cache Object Graph

Java objects carry headers, alignment, references, and metadata. Payload size does not equal retained heap size.

For example, a cache value holding:

~~~text
Cache entry
  +-- key String
  +-- value wrapper
  |     +-- byte[] payload
  |     +-- List
  |     |    +-- element objects
  |     +-- Map
  |          +-- nodes and values
  +-- cache node / policy metadata
~~~

Weighing only `byte[] payload` underestimates retained heap. Use heap dumps, JOL, or a profiler to calibrate your model on representative workloads.

If multiple entries share a reference to the same object, do not count that object as if each entry owned a private copy. Clarify ownership and shared graphs before estimating.

## 14. Queue Depth Alone Is Not Enough for Queue Memory

A queue with 1,000 tasks can hold very little or huge amounts of memory. Each task can retain:

- Payload byte arrays.
- Direct buffers.
- Request/response objects.
- Closures and captured variables.
- Trace contexts.
- Futures and callbacks.
- References to sessions, connections, or cache entries.

Therefore, track all of:

- Queue depth.
- Queue retained bytes.
- Queue age.
- Estimated task weight.
- Rejected task count.

Queue depth shows task volume; queue bytes show memory pressure; queue age shows latency and deadline risk.

## 15. Measuring Queues in Bytes

Each task needs an estimated byte weight at enqueue time. When dequeued, shift accounting from queued bytes to in-flight bytes; reduce total retained bytes only when the operation finishes and releases the payload.

~~~text
Producer
   |
   | reserve byte budget
   v
Bounded queue
   |  queued bytes
   |
   | dequeue / ownership transfer
   v
In-flight worker
   |  in-flight bytes
   |
   | completion / cleanup
   v
Release byte budget
~~~

Do not drop total retained bytes immediately upon dequeue if the worker still holds the payload. Moving from queue to worker transfers ownership; it does not make bytes vanish.

## 16. Byte Budgets for Queues and In-Flight Work

A simple budget caps total bytes held across queued and active work:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

final class ByteBudget {
    private final long limit;
    private final AtomicLong used = new AtomicLong();

    ByteBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    Lease tryAcquire(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("negative bytes");
        }
        while (true) {
            long current = used.get();
            if (bytes > limit - current) {
                return null;
            }
            if (used.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("negative bytes");
        }
        while (true) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("byte budget underflow");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }

    static final class Lease implements AutoCloseable {
        private final ByteBudget budget;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(ByteBudget budget, long bytes) {
            this.budget = budget;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                budget.release(bytes);
            }
        }
    }
}
~~~

If insufficient budget remains, `tryAcquire` returns `null`; if successful, it returns a `Lease` holding the reserved byte amount. `release` stays private so only `Lease` can invoke it. `AtomicBoolean` makes `close` idempotent, preventing one owner from closing the same lease twice and subtracting another owner's reservation.

Pass the lease with task ownership through the queue and worker; close the lease when the operation truly stops holding the payload.

Never close the lease on caller timeout if the worker is still using the data. If ownership transfers to an async callback, that callback owns closing the lease.

## 17. Leases and Byte Reservation Ownership

Admission example:

~~~java
ByteBudget.Lease lease = budget.tryAcquire(estimatedBytes);
if (lease == null) {
    rejectAsOverloaded();
    return;
}

boolean offered;
try {
    offered = queue.offer(new WorkItem(payload, lease));
} catch (RuntimeException | Error failure) {
    lease.close();
    throw failure;
}
if (!offered) {
    lease.close();
    rejectAsQueueFull();
}
~~~

The worker receives `WorkItem` and closes `lease` in a `finally` block after processing finishes, or passes `lease` to a callback if work is asynchronous. This pattern ensures only one component owns the lease at any time.

## 18. Admitting to a Byte-Budgeted Queue

Basic sequence:

1. Validate payload and compute estimated retained bytes.
2. Check maximum task count.
3. Reserve byte budget.
4. Enqueue task.
5. If enqueue fails, release the reservation immediately.
6. When the worker dequeues, move bytes from the queued gauge to the in-flight gauge.
7. When processing completes and payloads are released, decrement in-flight bytes and release the lease.

If enqueue rejects after reservation, close the lease to return capacity. If a worker can dequeue immediately right as a producer enqueues, update queued/in-flight gauges via a synchronized wrapper or an atomic state transition to prevent negative values or transient double-counting.

Both task count capacity and byte budget must be checked together. One huge task can breach the byte budget even when queue slots remain.

## 19. In-Flight Request Bytes

Payloads currently being processed also occupy memory:

- Request bodies buffered into heap/direct buffers.
- Decompressed bodies, which can exceed compressed payloads.
- Response buffers.
- Serialization copies.
- TLS/network buffers.
- Intermediate copies across transformation pipelines.

A 2 MiB request payload may briefly maintain multiple copies. Across 100 concurrent requests, peak payload memory can far exceed 200 MiB.

Estimate:

\[
B_{\text{in-flight}} =
\sum_i
N_i \times S_i \times K_i
\]

Where:

- `N_i`: concurrent requests of class `i`.
- `S_i`: average or conservative percentile payload size.
- `K_i`: number of concurrent buffer-equivalent copies.

Use max body sizes, concurrency caps, and streaming to control peaks.

## 20. Streaming and Byte Accounting

Streaming reduces full-payload materialization yet still needs bounds on outstanding bytes:

- Chunks being read.
- Chunks being transformed.
- Chunks awaiting downstream writes.
- Chunks being flushed.

In multi-stage pipelines, multiple stages may reference the same chunk. Count unique backing allocations or lease ownership rather than counting every reference as a brand-new allocation.

Backpressure should pause producers when outstanding bytes reach budget. Capping chunk count alone is insufficient if chunk sizes vary.

## 21. Avoiding Double-Counting ByteBuffer Views

`ByteBuffer.slice()` and `duplicate()` create views sharing the underlying memory with the original buffer. Two views are not two separate allocations.

~~~java
ByteBuffer parent = ByteBuffer.allocateDirect(4096);
ByteBuffer slice = parent.slice();
ByteBuffer duplicate = parent.duplicate();
~~~

If `parent`, `slice`, and `duplicate` are all referenced, do not count 4 KiB three times when estimating direct memory. Count the backing allocation once; track view/owner counts separately if lifecycle monitoring is needed.

If a pool reclaims backing memory for reuse while an old view is still active, use-after-release or silent data corruption can happen. Ownership rules must ensure every view finishes its lifetime before release.

## 22. Netty ByteBuf and Reference Counting

Netty `ByteBuf` uses reference counting and derived views. Normal derived views share the parent's reference count; retained views increment the count per API contract.

To measure retained bytes:

- Count the backing allocation capacity once.
- Do not add capacity again for each slice/duplicate sharing memory.
- Hold the lease until reference counts/lifecycles permit release.
- Monitor leak detectors and allocator metrics.

Do not use `refCnt()` as an accurate total-memory metric: it is a per-buffer reference state, not a byte total, and can mutate concurrently.

## 23. Aggregating Retained Bytes Without Double-Counting

An aggregation model:

\[
B_{\text{tracked}} =
B_{\text{direct active}} +
B_{\text{pool idle}} +
B_{\text{cache owned}} +
B_{\text{queue}} +
B_{\text{in-flight}}
\]

Sum only groups with disjoint ownership and zero overlap. For example:

- If a queue holds a `ByteBuf` allocated from the pool, those bytes are already in `direct active`; do not add them again into total tracked.
- Queue bytes classify by owner/lifecycle, while allocator active bytes classify by allocator.
- If a cache holds objects with `byte[]` payloads, cache weight classifies part of the heap, which is already included inside `heap used`.

Consequently, maintain two separate dashboards:

1. **Ownership/accounting view**: bytes owned by caches, queues, requests, and pool active/idle lifecycles.
2. **Process/container view**: heap, direct/mapped, RSS, and cgroup memory.

Do not sum gauges from both views into a single figure when they measure the same allocations from different angles.

## 24. Retained Heap Memory vs. Heap Used

Heap used is the number of heap bytes the JVM considers in use at measurement time. It does not identify which objects retain that memory.

Caches, queues, and in-flight requests can anchor object graphs that GC cannot collect. To find owners:

- Monitor cache weight and queue/in-flight byte counters.
- Use heap dumps when analyzing dominator trees and retained sizes.
- Use JFR allocation events or profilers to observe allocation rates.
- Inspect large object graphs and reference paths to GC roots.

Do not add cache weight directly onto heap used as "total heap"; cache weight is a subset breakdown of heap.

## 25. Direct, Mapped, and Native Memory

Process memory spans multiple regions:

| Region | Example |
| --- | --- |
| Java heap | Objects, caches, queued tasks |
| Direct buffers | `ByteBuffer.allocateDirect` |
| Mapped memory | `FileChannel.map`, memory-mapped indexes |
| Metaspace | Class metadata |
| Code cache | JIT compiled code |
| Thread stacks | Platform thread stacks |
| JNI/native libraries | Native allocations outside the JVM heap |
| Other runtime memory | GC structures, compiler, JVM internals |

`BufferPoolMXBean` exposes direct and mapped pools, though it does not cover all native memory.

HotSpot Native Memory Tracking (NMT) helps categorize certain JVM-managed native memory:

~~~text
-XX:NativeMemoryTracking=summary
~~~

When enabled at JVM startup, you can run `jcmd VM.native_memory summary` or `baseline`/`diff` depending on version. NMT adds overhead and does not cover every native library allocation outside the JVM.

## 26. RSS and Cgroup Memory

RSS reflects resident process pages as reported by the OS. Cgroup memory usage can include anonymous memory, file cache, shared memory, and other charges depending on kernel/cgroup version.

In cgroup v2:

- `memory.current`: memory currently charged to the cgroup.
- `memory.max`: hard limit if configured.
- `memory.high`: pressure/throttling reclaim threshold.
- `memory.stat`: memory breakdown by type.
- `memory.events`: `high`/`max`/`oom` events.
- `memory.pressure`: PSI memory pressure if exposed.

Do not equate JVM RSS with cgroup `memory.current`. Shared pages, page cache, tmpfs, and memory from other processes in the cgroup can cause the two values to diverge.

## 27. Total Container Memory Budget

A planning budget model:

\[
B_{\text{container}} =
B_{\text{heap}} +
B_{\text{direct}} +
B_{\text{mapped}} +
B_{\text{stacks}} +
B_{\text{metaspace/code}} +
B_{\text{native}} +
B_{\text{file/shmem}} +
B_{\text{headroom}}
\]

This is a planning model, not an exact runtime sum across metrics. Some regions overlap or use different accounting; calibrate against cgroup `memory.stat` and profilers.

Heap max must never be set equal to the container memory limit. Reserve headroom for direct/mapped buffers, thread stacks, metaspace, native libraries, and file/shared memory.

## 28. Queue Memory and Container OOM

An unbounded queue can retain request contexts, payloads, and object graphs. Heap dumps may reveal millions of tasks or closures pinned inside queues.

Even when queue count is bounded, payload size can remain unbounded. Enforce:

- Max queue item count.
- Max retained bytes.
- Max payload size.
- Max queue age.
- Admission/rejection policies.
- Cleanup on cancellation or deadline expiration.

If a queue holds direct buffers, memory can grow off-heap. Track both queue ownership bytes and direct allocator metrics, while avoiding double-counting backing allocations in aggregate accounting.

## 29. Cache Memory and Eviction

Caches need:

- Maximum size or maximum weight.
- Freshness-appropriate TTL/TTI.
- Admission policies.
- Eviction policies.
- Hit/miss/eviction metrics.
- Weight estimation and value size limits.

A high cache hit rate does not prove efficiency if weight is excessive or eviction causes churn. Measure both memory saved/latency gains and retained bytes.

When traffic subsides, a cache may legitimately hold memory up to `maximumWeight` or expiry. That is intentional retention when within budget; if cache weight keeps climbing past the cap, audit the weigher and cache implementation.

## 30. Direct Buffer Pool and Cache Interaction

A cache might store `ByteBuffer` or `ByteBuf` instances. Cache entries then hold references to buffers and prevent them from being released or returned to the pool.

Risks:

- Caches retain direct buffers longer than intended.
- Evictions skip release if cache lifecycles lack cleanup hooks.
- Buffers are released while caches still hold stale references.
- Both cache and allocator report the memory, leading to double-counting.

If a cache owns reference-counted `ByteBuf`s, eviction/removal listeners must release references strictly per contract. With standard direct `ByteBuffer`s, there is no explicit public release API; evaluate whether to cache backing objects or use an allocator with explicit lifecycle control.

## 31. Measuring Allocation Rate and Retention

Snapshots show current state; rates show direction:

- Direct buffer allocation count/bytes per second.
- Deallocation/release rate.
- Cache insert/evict rates.
- Queue admitted/completed bytes per second.
- In-flight bytes growth.
- Pool reserved capacity growth.

If allocation rate is high while in-use stays flat, churn is likely. If in-use/retained rises steadily across cycles and does not drop after load subsides, investigate leaks or cache growth.

Compare before, during, and after load; run soak tests to verify memory plateaus instead of climbing continuously.

## 32. Metrics to Collect

| Metric | Type | Meaning |
| --- | --- | --- |
| `direct_buffer_capacity_bytes` | Gauge | Direct buffer pool capacity |
| `direct_buffer_memory_used_bytes` | Gauge | JVM-reported memory for direct pool |
| `mapped_buffer_capacity_bytes` | Gauge | Mapped buffer capacity |
| `mapped_buffer_memory_used_bytes` | Gauge | JVM-reported memory for mapped pool |
| `allocator_active_bytes` | Gauge | Active buffer capacity |
| `allocator_reserved_bytes` | Gauge | Memory held/allocated by allocator |
| `allocator_allocations_total` | Counter | Total allocations |
| `allocator_deallocations_total` | Counter | Total deallocations |
| `cache_weight_bytes` | Gauge | Retained cache weight |
| `cache_entries` | Gauge | Entry count |
| `cache_evictions_total` | Counter | Eviction count |
| `queue_retained_bytes` | Gauge | Bytes held by queues |
| `in_flight_payload_bytes` | Gauge | Payload bytes actively being processed |
| `retained_work_bytes` | Gauge | Total bytes under ownership model |
| `cgroup_memory_current_bytes` | Gauge | Memory charged to cgroup |
| `process_resident_memory_bytes` | Gauge | Process RSS |

Metric names are suggestions. Definitions and units must stay stable, especially across allocator or exporter upgrades.

## 33. Metric Cardinality and Aggregation

Never create metrics keyed by raw request ID, session ID, full URL, or arbitrary cache key. Every new key creates a new time series, turning monitoring itself into a source of memory growth.

Aggregate by:

- Pool name.
- Cache name.
- Queue name.
- Workload class.
- Dependency name.
- Buffer type (`direct`/`mapped`/`heap`).
- Outcome.

If you need to find oversized entries, use bounded top-N reports, sampled logs, or profilers. Never turn every cache key into a label.

## 34. Memory Ownership Dashboards

Dashboards should include panels for:

1. Direct/mapped buffer capacity and memory used.
2. Allocator active and reserved bytes.
3. Cache weight, entry count, hits/misses, and evictions.
4. Queue count, retained bytes, and oldest age.
5. In-flight payload bytes and request concurrency.
6. Heap used/committed and allocation rate.
7. RSS and cgroup `memory.current`/`max`/`high`.
8. Container memory headroom and growth rate.

Align panels on the same timeline to spot where memory climbs first—for example, queue bytes climbing before heap, or direct pool reserved climbing during a burst and then holding steady.

## 35. Alerting on Budgets and Time-to-Limit

Do not alert only when a gauge crosses a fixed percentage. Combine:

- Utilization against budget.
- Growth rate over a window.
- Estimated time-to-limit.
- OOM/eviction/rejection events.
- SLO impact.

Estimate:

\[
T_{\text{to limit}} =
\frac{B_{\text{limit}} - B_{\text{used}}}
{R_{\text{growth}}}
\]

Use only when growth rate is positive and reasonably steady. This is an early-warning estimate, not an exact forecast when workloads shift.

Example alerts:

- Direct memory rising steadily with shrinking headroom.
- Cache weight hitting maximum while evictions surge.
- Queue retained bytes climbing alongside oldest age.
- In-flight bytes climbing while completion rate drops.
- Cgroup `memory.current` approaching `memory.max`.
- `memory.events` emitting `high`/`max`/`oom`.

## 36. Runbook When Direct Memory Rises

1. Determine whether direct, mapped, or native memory is growing.
2. Read `BufferPoolMXBean` count/capacity/memoryUsed.
3. Read allocator active/reserved metrics if using Netty or another pool.
4. Compare in-use against idle/retained capacity.
5. Check active requests/streams and in-flight payload bytes.
6. Audit buffer release/reference-count lifecycles.
7. Look for caches or queues holding buffer references.
8. Check direct memory limits and cgroup headroom.
9. Use NMT/JFR/profilers to pinpoint allocation sources when needed.
10. Verify memory plateaus once load drops.

Do not conclude a leak simply because direct memory does not fall immediately; pools retain capacity for reuse.

## 37. Runbook When Cache or Queue Bytes Rise

1. Identify which cache or queue is growing.
2. Compare entry count against weight/retained bytes.
3. Inspect value/task size distributions.
4. Check `maximumWeight`, queue byte budgets, and payload limits.
5. Check TTL, eviction, and admission policies.
6. Look for expired-deadline tasks or slow consumers.
7. Check producer/consumer rates and queue age.
8. Check whether caches retain shared objects or direct buffers.
9. Verify cleanup on cancellation, rejection, and exceptions.
10. Throttle admission or shed load if memory headroom is low.

Never enlarge queue capacity just to cut rejections. Larger queues worsen heap/direct retention and latency.

## 38. Testing Memory Accounting

Tests should cover:

- Direct buffer allocate/release and pool reuse.
- `ByteBuffer` `slice`/`duplicate` not being double-counted.
- Netty retained views releasing exactly once.
- Cache weights reflecting payload size distributions.
- Cache eviction releasing reference-counted resources per contract.
- Queue byte budgets rejecting tasks exceeding caps.
- Rolling back reservations when enqueue fails.
- Queue-to-in-flight transitions not prematurely reducing total retained bytes.
- Cancellations/timeouts not releasing leases while workers still use payloads.
- Streaming keeping outstanding bytes within budget.
- Reconciling application memory accounting with RSS and cgroups.
- Soak tests proving memory plateaus after peaks.

Reconcile application byte counters against profilers/heap dumps and allocator metrics. Discrepancies can come from metadata, object overhead, shared pages, or estimation models; document tolerances rather than pretending a single metric is exact.

## 39. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring only heap used | Misses direct/mapped/native memory | Read buffer pools and cgroups |
| Measuring only queue depth | Misses payload byte footprints | Track weighted queue bytes |
| Counting only cache entries | Misses oversized values | Enforce `maximumWeight` and size distributions |
| Treating `totalCapacity` as RSS | Mixes up semantics | Separate capacity, `memoryUsed`, and resident |
| Treating pool reserved as a leak | False alarm on allocator caching | Compare active vs. idle/reserved |
| Adding queue bytes to allocator active bytes | Double-counts the same `ByteBuf` | Separate ownership view and process view |
| Counting each `ByteBuffer` slice as a new allocation | Inflates direct memory numbers | Count backing allocations once |
| Treating TTL as a memory cap | Bursts create unbounded peaks | Enforce `maximumSize`/`maximumWeight` and admission |
| Releasing byte budget on dequeue | Omits in-flight payloads | Release only when the operation finishes |
| Releasing resources on caller timeout | Worker still uses buffer | Tie leases to actual completion |
| Caching `ByteBuf` without releasing on eviction | Direct memory leak | Use cleanup hooks per ownership contract |
| Using raw keys as metric labels | Inflates monitoring cardinality | Aggregate labels and bounded top-N |

## 40. Checklist for Measuring Direct Buffers, Caches, Queues, and Retained Bytes

- [ ] Distinguished requested, allocated, capacity, in-use, idle, and retained bytes.
- [ ] Reading `BufferPoolMXBean` direct and mapped pools.
- [ ] Not treating `BufferPoolMXBean` as all native memory.
- [ ] Tracking allocator active and reserved memory separately.
- [ ] Configured maximum direct/pooled memory aligned with container budget.
- [ ] Caches have `maximumWeight` or size bounds alongside TTL.
- [ ] Weighers calibrated against real object graphs.
- [ ] Queues enforce both count caps and byte budgets.
- [ ] In-flight payload bytes tracked through completion.
- [ ] Reservations rolled back when enqueue fails.
- [ ] Lease releases are idempotent and bound to the right owner.
- [ ] `ByteBuffer` views are not counted as separate allocations.
- [ ] Netty `ByteBuf` retain/release and eviction cleanup obey contracts.
- [ ] Avoided double-counting queue/cache ownership with allocator/process memory.
- [ ] Monitoring heap, direct, mapped, RSS, and cgroup memory.
- [ ] Measuring allocation/release rates and post-peak retention.
- [ ] Metric labels keep low cardinality.
- [ ] Alerts include utilization, growth rate, time-to-limit, and OOM events.
- [ ] Runbooks exist for direct memory, cache weight, and queue bytes.
- [ ] Load/soak tests confirm memory plateaus and headroom.

Measuring direct buffers, caches, queues, and total retained bytes requires combining ownership accounting with JVM and OS metrics. `BufferPoolMXBean` reports counts, capacities, and memory used for JVM-exposed pools; custom allocators need active/reserved metrics; caches need weights; queues and requests need lifecycle-aware byte budgets. When tasks move from queue to in-flight, bytes remain retained and are released only once the operation truly finishes. Avoid double-counting shared `ByteBuffer` views or identical allocations across dashboards. Finally, reconcile heap/direct/mapped memory against RSS and cgroup memory, put hard caps on caches/queues, and alert on headroom plus growth rates to catch memory pressure before OOM.
