# Allocator Metrics and Off-Heap Memory Diagnostics

A Netty server may still have plenty of Java heap available yet fail with a direct-memory out-of-memory error, or process RSS may climb even after in-flight requests drop. These symptoms are commonly lumped together as a "memory leak," whereas the actual causes vary: the allocator expanded its pool to serve peak load, buffers were not released, outbound writes are holding messages, async callbacks retain views, TLS/native components use off-heap memory, or the container is hitting its memory limit.

Accurate diagnosis requires inspecting **multiple metric layers**. `ByteBufAllocator` metrics describe memory managed by Netty's allocator; `BufferPoolMXBean` reflects NIO pools exposed by the JVM; heap metrics describe the Java heap; while RSS/cgroup reveals how much memory the OS or container sees the process occupying. These figures **do not share the same scope and cannot be added or subtracted directly**.

This lesson belongs to the **Memory Allocation** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The goal is to read `ByteBufAllocatorMetric` and `PooledByteBufAllocatorMetric`, understand arena metrics, distinguish direct memory held by the allocator from live payloads, build dashboards and diagnostic workflows, use the leak detector appropriately, and connect these to reference counting, EventLoops, backpressure, and `EmbeddedChannel` testing.

## 1. Why Must Multiple Memory Layers Be Measured?

In a Netty application, bytes can live in several distinct regions:

- Java heap: application objects, message DTOs, some heap-backed `ByteBuf`s, and metadata.
- Direct memory managed by Netty allocators: pooled or unpooled direct `ByteBuf`s.
- Direct/mapped NIO buffers exposed by JVM buffer pools.
- Native memory of TLS, compression, transports, or other native libraries.
- Thread stacks, metaspace, code cache, and other JVM native regions.
- File/page cache memory or other items accounted into RSS/cgroup by the OS in its own way.

~~~text
                    JVM / Process / Container
+----------------------------------------------------------------+
| Java heap                                                      |
|  - objects, DTOs, heap ByteBuf, queues                         |
|                                                                |
| Direct / off-heap                                              |
|  - Netty PooledByteBufAllocator                                |
|  - unpooled direct buffers                                     |
|  - NIO direct/mapped pools                                     |
|  - TLS/native libraries and other native allocations           |
|                                                                |
| Other process memory                                           |
|  - thread stacks, metaspace, code cache, runtime structures    |
+----------------------------------------------------------------+
                   |                         |
            JVM management APIs        OS / container metrics
            allocator metrics           RSS / cgroup usage
~~~

Not every region in the diagram is visible to a single API. For instance, `PooledByteBufAllocatorMetric.usedDirectMemory()` is an **allocator-scoped** metric, whereas RSS is OS-reported resident memory for the process. Differing values do not necessarily indicate an error.

### Four Questions When Reading a Dashboard

1. **Is heap growing?** If so, inspect object retention, GC, and application queues.
2. **Is allocator direct memory growing?** If so, inspect pool expansion, live buffer counts, retained views, and direct allocations.
3. **Is the JVM direct buffer pool growing?** If so, identify which NIO/direct buffer paths are allocating and retaining data.
4. **Are RSS/cgroup metrics growing?** If so, cross-check every memory region; RSS is not a Netty-specific measurement.

**A single number is never enough to prove a memory leak.** Observe trends over time and correlate them with request rate, connection counts, payload sizes, in-flight tasks, pending writes, and Channel lifecycles.

## 2. ByteBufAllocatorMetric and PooledByteBufAllocatorMetric

`ByteBufAllocator` is the buffer allocation API. It provides `metric()` to inspect general allocator figures.

- `ByteBufAllocatorMetric` is the base metric interface exposing values such as `usedHeapMemory()` and `usedDirectMemory()`.
- `PooledByteBufAllocatorMetric` is the pooled-specific metric interface providing arena counts, cache settings, and a list of arena metrics.
- `PoolArenaMetric` provides allocation/deallocation counters and arena status.
- These metrics **are not** business statistics such as "pending requests" or "total payload not yet received by clients."

Example retrieving metrics from the shared allocator:

~~~java
import io.netty.buffer.ByteBufAllocatorMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMetricExample {
    private AllocatorMetricExample() {}

    public static void printMetrics() {
        PooledByteBufAllocator allocator =
                PooledByteBufAllocator.DEFAULT;

        PooledByteBufAllocatorMetric pooled = allocator.metric();
        ByteBufAllocatorMetric basic = allocator.metric();

        System.out.println("allocator.heap.bytes="
                + basic.usedHeapMemory());
        System.out.println("allocator.direct.bytes="
                + basic.usedDirectMemory());

        System.out.println("heap.arenas="
                + pooled.numHeapArenas());
        System.out.println("direct.arenas="
                + pooled.numDirectArenas());
        System.out.println("chunk.bytes="
                + pooled.chunkSize());
    }
}
~~~

`PooledByteBufAllocator.DEFAULT` is a shared allocator. In real applications, inspect the allocator configured on the bootstrap or retrieved from `ctx.alloc()`; never instantiate a new allocator per request just to read metrics.

### Meaning and Limits of Summary Metrics

| Metric | Meaning | Do Not Interpret As |
| --- | --- | --- |
| `usedHeapMemory()` | Heap memory reported as managed/used by the allocator | Total Java heap used across the entire JVM |
| `usedDirectMemory()` | Direct memory reported as managed/used by the allocator | Total native memory or exact live payload bytes |
| `numHeapArenas()` | Number of heap arenas in the pooled allocator | Number of existing heap buffers |
| `numDirectArenas()` | Number of direct arenas | Number of direct `ByteBuf`s used by requests |
| `chunkSize()` | Chunk size per allocator configuration/implementation | Bytes containing useful payload |
| `smallCacheSize()/normalCacheSize()/tinyCacheSize()` | Allocator cache size configuration | Exact bytes occupied by caches at all instants |

`usedDirectMemory()` may return a special sentinel when an allocator manages no direct arenas or when an implementation does not provide that figure. Handle negative/unavailable values per your running version's contract; **do not convert them to 0 and claim direct memory is zero**.

A pooled allocator may retain allocated chunks for reuse. Hence allocator metrics can remain high after requests finish and buffers are released. That is why allocator metrics must be paired with live allocation counts, leak detection, queues, and workload data.

## 3. Reading Per-Arena Metrics

`PooledByteBufAllocatorMetric` exposes the heap and direct arenas. Each `PoolArenaMetric` offers insight into allocations and deallocations within that arena.

Commonly useful counters/gauges:

- `numAllocations()`: allocation count recorded by the arena.
- `numDeallocations()`: deallocation count recorded.
- `numActiveAllocations()`: active allocation count as tracked by the allocator.
- `numActiveTinyAllocations()`, `numActiveSmallAllocations()`, `numActiveNormalAllocations()`, `numActiveHugeAllocations()`: active allocations broken down by size bucket.
- `numTinySubpages()`, `numSmallSubpages()`, and `numChunkLists()`: structures managing small regions and chunk lists.

Exact API details can vary across Netty versions; call only methods exposed by your artifact. The example below aggregates arena metrics in Netty 4.x:

~~~java
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class ArenaMetrics {
    private ArenaMetrics() {}

    public static void printDirectArenas() {
        PooledByteBufAllocatorMetric metric =
                PooledByteBufAllocator.DEFAULT.metric();

        int index = 0;
        for (PoolArenaMetric arena : metric.directArenas()) {
            System.out.printf(
                    "direct.arena.%d allocations=%d deallocations=%d "
                    + "active=%d tiny=%d small=%d normal=%d huge=%d%n",
                    index++,
                    arena.numAllocations(),
                    arena.numDeallocations(),
                    arena.numActiveAllocations(),
                    arena.numActiveTinyAllocations(),
                    arena.numActiveSmallAllocations(),
                    arena.numActiveNormalAllocations(),
                    arena.numActiveHugeAllocations());
        }
    }
}
~~~

Allocation/deallocation counters are generally **cumulative counters** over the arena's lifetime. On dashboards, compute deltas/rates between two samples:

\[
allocationRate = \frac{allocations_t - allocations_{t-1}}{\Delta t}
\]

\[
deallocationRate = \frac{deallocations_t - deallocations_{t-1}}{\Delta t}
\]

Do not compare raw cumulative counters across two different processes or across an allocator reset without accounting for resets. `numActiveAllocations()` is a point-in-time gauge useful for tracking trends, yet does not necessarily equal active request count because one request can hold multiple buffers or one buffer can span multiple pipeline steps.

### Should You Sum Across the Arena List?

You can sum active allocations to observe overall trends, while still preserving heap/direct and per-arena breakdowns. Summing everything into a single total can let one anomalous arena hide behind the remaining arenas.

Aggregation example:

~~~java
long totalActiveDirect = metric.directArenas().stream()
        .mapToLong(PoolArenaMetric::numActiveAllocations)
        .sum();

long totalDirectAllocations = metric.directArenas().stream()
        .mapToLong(PoolArenaMetric::numAllocations)
        .sum();
~~~

These are allocator statistics, not message or connection counts. Do not use them directly as request quotas without an application conversion model and separate limits.

## 4. Do Not Confuse Allocator Memory with Live Payload Bytes

A `ByteBuf` with a 64 KiB `capacity()` does not necessarily hold 64 KiB of readable payload. Valid payload is `readableBytes()`. Conversely, a retained view holding only 32 bytes can still keep a larger parent storage alive.

~~~text
Allocator direct memory (e.g., 256 MiB)
+-------------------------------------------------------+
| Chunks / pages retained by allocator                  |
|                                                       |
|  [active allocations] [free slots] [cache/reusable]   |
|                                                       |
+-------------------------------------------------------+

Application readable payload (e.g., 18 MiB)
+-------------------------------------+
| Only currently readable data        |
+-------------------------------------+

These two measurements cover different scopes.
~~~

| Concept | What Does It Measure? | How to Observe |
| --- | --- | --- |
| Readable payload | Bytes currently readable inside each buffer | `readableBytes()` at processing points |
| `ByteBuf` capacity | Logical capacity of the buffer | `capacity()` |
| Active allocation count | Allocations still tracked as active by the allocator | `PoolArenaMetric` |
| Allocator used memory | Memory currently managed/retained by the allocator | `ByteBufAllocatorMetric` |
| Pending outbound | Data queued for write yet not fully processed | Channel writability, write buffers, app metrics |
| Process RSS | Resident memory pages of the process | OS/container metrics |

There is no single public API that sums `readableBytes()` across the entire server without traversing application-owned buffers/queues yourself. To measure pending payloads, count at application boundaries: increment byte counts on enqueue, decrement on completion/discard. Never attempt to inspect internal allocator structures to infer request contents.

## 5. Observing Direct Memory via JVM BufferPoolMXBean

The JVM exposes `BufferPoolMXBean` to monitor buffer pools such as `direct` and `mapped`. Useful readings:

- `getCount()`: number of buffers in the pool.
- `getTotalCapacity()`: total capacity of the buffers.
- `getMemoryUsed()`: memory used from the buffer pool's perspective.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class JvmBufferPoolMetrics {
    private JvmBufferPoolMetrics() {}

    public static void printBufferPools() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {

            System.out.printf(
                    "jvm.bufferPool.%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Pool names normally include `direct` and `mapped`, yet always read names provided by the JVM rather than hard-coding indices. `getMemoryUsed()` may be undefined in some implementations; check the returned value per contract before exporting metrics.

**Do not assume `BufferPoolMXBean` covers all Netty native memory.** Netty can use different allocation paths depending on version, platform, and cleaner/no-cleaner mechanics; TLS/native libraries also maintain separate memory. JVM buffer pool numbers are a complementary perspective, not a replacement for allocator metrics or OS metrics.

### Cross-Checking the Allocator Against JVM Buffer Pools

If `allocator.usedDirectMemory` rises alongside `jvm.bufferPool.direct.memoryUsed`, it warrants investigation without proving both count the exact same allocations. If allocator metrics stay flat while JVM direct pools climb, look for other components calling `ByteBuffer.allocateDirect`. If JVM pools stay flat while RSS climbs, memory may come from native libraries, thread stacks, or regions outside both metrics.

Never sum the two figures into "total direct memory" unless you have proven they do not overlap.

## 6. Heap, RSS, and cgroup: Three Complementary Perspectives

### Java Heap

`MemoryMXBean` provides used/committed/max heap. Heap used typically fluctuates with GC cycles; heap committed can exceed used and is retained by the JVM for future object allocations.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapMetrics {
    private HeapMetrics() {}

    public static void printHeap() {
        MemoryUsage usage = ManagementFactory
                .getMemoryMXBean()
                .getHeapMemoryUsage();

        System.out.printf(
                "jvm.heap.used=%d committed=%d max=%d%n",
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Heap committed is not heap used. Likewise, direct memory retained by allocators is not counted in heap used. A flat heap graph does not prove process memory is not growing.

### RSS and Container Memory

RSS (Resident Set Size) is the process's memory pages currently resident according to the OS. In containers, cgroup memory usage may include additional memory categories depending on kernel/runtime configuration. This perspective is vital when running the JVM in Kubernetes or memory-limited containers.

~~~text
Process / container memory budget
+---------------------------------------------------------+
| Java heap                                               |
| Direct / Netty allocator / NIO                          |
| Metaspace / code cache / thread stacks                  |
| TLS / native libraries / other native                   |
| Kernel-accounted memory (depends on cgroup ver/config)  |
+---------------------------------------------------------+
                      |
                  cgroup limit
                      |
           exceeding limit -> OOM kill may occur
~~~

RSS does not measure "how many `ByteBuf`s Netty is holding." When RSS grows, compare allocator metrics, heap, JVM buffer pools, native memory, and container working set. An application can get container OOM-killed even while Java heap stays well below `-Xmx` because direct/native memory and other regions consume the budget too.

### JVM Direct Memory Limits

`-XX:MaxDirectMemorySize` can bound direct buffer allocations managed by the JVM through corresponding NIO paths. However, do not treat it as the sole limit on **all native memory in the process**. Netty may use platform/version-dependent allocation paths, while TLS/native libraries and thread stacks draw from their own budgets.

When hitting errors like `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`, check:

- Size and count of active direct allocations.
- Whether buffers are released properly on every branch.
- Whether retained views sit inside queues/callbacks.
- Whether outbound writes and slow peers prolong buffer lifetimes.
- `MaxDirectMemorySize` and the container memory budget.
- Other direct buffer pools and native libraries.

Increasing the limit may merely postpone the failure if the root cause is a leak or unbounded backlog. Never use `OutOfMemoryError` as a normal backpressure mechanism.

## 7. ResourceLeakDetector: Detecting Unreleased Buffers

Netty includes `ResourceLeakDetector` to flag cases where reference-counted resources lose ownership without proper release. The detector uses tracking/leak records and can impact performance depending on its configured level.

Common levels:

| Level | General Meaning | Usage |
| --- | --- | --- |
| `DISABLED` | Disables leak detection | Consider only after understanding trade-offs and measuring |
| `SIMPLE` | Samples a subset of resources | Lower overhead, suited for routine observation depending on config/version |
| `ADVANCED` | Collects extra access/hint information | Investigating in test/staging environments |
| `PARANOID` | Tracks every eligible resource | Focused testing or reproducing leaks; high overhead |

Defaults and sampling details can vary across Netty versions. Do not assume the detector catches every ownership bug or every native allocation. It is specifically built for `ByteBuf` leaks, not as a comprehensive profiler for all native memory.

Can be configured via system property at startup:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Or configured early in code:

~~~java
import io.netty.util.ResourceLeakDetector;

public final class LeakDetectionSetup {
    private LeakDetectionSetup() {}

    public static void configureForDiagnostics() {
        ResourceLeakDetector.setLevel(
                ResourceLeakDetector.Level.ADVANCED);
    }
}
~~~

Configure this before generating the workload under inspection; it is a process-wide setting and should not be flipped arbitrarily per Channel. Use `PARANOID` in tests/staging for controlled reproduction, then measure overhead to pick an appropriate level for production.

### Using touch() to Add Context

When a buffer passes through multiple layers, `touch(hint)` lets the leak detector record hints about where the buffer traveled:

~~~java
ByteBuf payload = ctx.alloc().buffer(128);
payload.writeBytes(data);

// Add a short hint containing no payload or secrets.
payload.touch("before-command-encoder");

ctx.writeAndFlush(payload);
~~~

`touch` does not retain, copy, or alter ownership. Hints should be safe stage names or technical markers; **never** embed tokens, personal information, or sensitive payloads in leak records.

### Leak Detector Does Not Replace Ownership Review

Zero leak warnings does not prove every buffer was properly released. Sampling can miss cases; a buffer kept inside a collection or future still has a strong owner and will not be flagged as a leak even as memory grows. Also audit queues, retained references, timeouts, and lifecycles.

## 8. Collecting Periodic Allocator Snapshots

Do not print thousands of log lines per allocation. Instead, sample snapshots periodically from a dedicated metrics coordinator, e.g., every 15–60 seconds depending on operational needs. Sampling too frequently can add overhead and clutter dashboards.

Example building an aggregated snapshot:

~~~java
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public record AllocatorSnapshot(
        long heapBytes,
        long directBytes,
        long heapActiveAllocations,
        long directActiveAllocations,
        long heapAllocations,
        long directAllocations,
        long heapDeallocations,
        long directDeallocations) {}

public final class AllocatorSnapshotReader {
    private AllocatorSnapshotReader() {}

    public static AllocatorSnapshot read(
            PooledByteBufAllocator allocator) {

        PooledByteBufAllocatorMetric metric = allocator.metric();

        return new AllocatorSnapshot(
                metric.usedHeapMemory(),
                metric.usedDirectMemory(),
                active(metric.heapArenas()),
                active(metric.directArenas()),
                allocations(metric.heapArenas()),
                allocations(metric.directArenas()),
                deallocations(metric.heapArenas()),
                deallocations(metric.directArenas()));
    }

    private static long active(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numActiveAllocations();
        }
        return total;
    }

    private static long allocations(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numAllocations();
        }
        return total;
    }

    private static long deallocations(
            Iterable<PoolArenaMetric> arenas) {
        long total = 0;
        for (PoolArenaMetric arena : arenas) {
            total += arena.numDeallocations();
        }
        return total;
    }
}
~~~

This snippet uses arena metric methods available in matching Netty 4.x APIs. If a specific version omits a method, check your actual artifact instead of using reflection on private allocator fields.

### Exporting Metrics as Gauges/Counters

| Snapshot Field | Recommended Metric Type | Notes |
| --- | --- | --- |
| `heapBytes`, `directBytes` | Byte gauge | Can rise/fall with pooling; not live payload |
| `heapActiveAllocations`, `directActiveAllocations` | Gauge | Active count per allocator |
| `heapAllocations`, `directAllocations` | Counter or delta | Counters reset on process restart |
| `heapDeallocations`, `directDeallocations` | Counter or delta | Compare rate against allocations |
| JVM heap used/committed | Byte gauge | Read from `MemoryMXBean` |
| JVM direct/mapped pools | Count/byte gauges | Read per `BufferPoolMXBean` |
| Process RSS/cgroup | Byte gauge | Collected from OS/container metrics |
| Channel writable count | Gauge/count | Application-maintained metric |
| In-flight requests/bytes | Gauge | Counted at application boundaries |

Keep metric label cardinality low. Never use Channel ID, user ID, request ID, or arbitrary payloads as labels creating millions of time series. To debug individual connections, use sampled logs/traces with proper access controls.

## 9. A Workflow for Diagnosing Rising Direct Memory

When direct memory or RSS climbs, follow a structured sequence rather than swapping allocators before identifying the root cause.

~~~text
Alert: direct memory / RSS rising
              |
              v
  Compare heap, allocator, JVM pools, RSS
              |
              v
  Are active allocations increasing?
       /                  \
     Yes                  No / steady
     |                         |
     v                         v
Audit retains,            Pool holding free space?
pending writes,                 |
async queues,                   v
missing releases         Compare load cycles,
     |                   allocator metrics, RSS
     v                         |
Leak detector or               v
ownership bug?           Plateaus and reuses?
     |                         |
     v                         v
Fix lifecycle/limits     Check other native memory
     |
     v
Re-run controlled workload
~~~

### Step 1: Identify Which Metrics Are Growing

- Is heap used growing?
- Is allocator `usedDirectMemory` growing?
- Is the JVM `direct`/`mapped` buffer pool growing?
- Is RSS/cgroup growing?
- Is a single metric climbing or are several climbing together?

Do not collapse everything into "direct memory." Record timestamps, Netty/JDK versions, allocator configuration, process/container limits, and traffic load at the time of observation.

### Step 2: Compare Active Allocations and Alloc/Dealloc Rates

If `numActiveAllocations()` climbs steadily, look for where buffers are held longer than expected. If allocation/deallocation rates are both high while active counts stay steady, that may simply be normal high-throughput allocation and reuse. If allocator bytes rise while active allocations fall after a burst, the pool may be retaining regions.

Allocation/deallocation counters are cumulative and depend on how the allocator accounts across arenas/caches. Do not expect both counters to stay identical at every instant or subtract them to get live bytes.

### Step 3: Locate Owners Retaining Buffers

Audit common paths:

- `SimpleChannelInboundHandler` receiving a `ByteBuf` while an async task retains it without proper copying/retaining.
- `retainedSlice()`/`retainedDuplicate()` adding a reference whose cancellation/rejection branch forgets to release.
- A handler allocating a buffer and throwing an exception before transferring ownership.
- Pending outbound writes due to slow peers where write futures have not completed.
- `ChannelGroup` broadcasts writing to many channels, keeping multiple writes alive concurrently.
- Business queues holding payloads/`ByteBuf` without bounds or deadlines.
- Closed Channels whose registries/sessions/tasks fail to clean up.

### Step 4: Inspect EventLoop and Backpressure

A blocking handler can stall writes, lengthening buffer lifetimes. Slow-reading peers can also turn Channels unwritable. Check:

- `Channel.isWritable()` and `channelWritabilityChanged`.
- `WriteBufferWaterMark` low/high thresholds.
- Pending outbound bytes and write future completion latency.
- In-flight request counts, executor queue sizes, rejections/timeouts.
- EventLoop task latency/lag and handler execution durations.

Watermarks are only signals. Producers must actually throttle, pause reads, or enforce drop/reject/close policies instead of pushing into an unbounded queue.

### Step 5: Enable Leak Detection Under Control

In test/staging, enable `ADVANCED` or `PARANOID` to capture helpful stack traces and hints. Replay the same traffic pattern, inspect warnings, and trace ownership paths. After fixing, re-run tests covering success, errors, cancellations, closes, and timeouts.

### Step 6: Cross-Check Native/Process Memory

If allocator active counts are flat while RSS keeps climbing, check NIO pools, TLS/native libraries, thread counts/stacks, metaspace/code cache, and container memory. Native Memory Tracking (NMT) can help diagnose certain JVM memory categories; it does not necessarily record all third-party native library allocations. Use appropriate OS/container tools and never treat NMT as a complete accounting of all native memory.

## 10. Interpreting Common Chart Patterns

| Observed Pattern | Likely Explanation | Next Action |
| --- | --- | --- |
| Allocator bytes rise during warm-up then plateau; active allocations steady | Pool expanded and is reusing | Verify across multiple load cycles; confirm budget is acceptable |
| Allocator bytes rise; active allocations also rise continuously | Growing live buffers, load, or leak/retention | Audit owners, queues, retained views, pending writes |
| Allocator bytes high yet active allocations low after peak | Pool retaining free regions for reuse | Monitor plateau, allocator version, and memory limits; avoid forcing shrink needlessly |
| Active allocations steady; RSS rises | Off-allocator memory or untracked regions | Check JVM pools, NMT, thread count, TLS/native libs, OS |
| Heap climbs; direct allocator steady | Object graphs, DTOs, queues, or heap caches | Heap dump/GC analysis, request/session retention |
| Direct allocator climbs; heap flat | Direct buffer allocations/retention or pool growth | Arena metrics, leak detector, direct limits |
| Pending writes climb alongside non-writable channels | Slow peer / unhandled backpressure | Throttle producer, bounded queues, timeout/close policy |
| Active allocations drop while allocator bytes do not | Free memory regions remain retained | Likely normal pooling; observe next cycle |
| Active allocations, pending bytes, and RSS all climb | Workload/queue pressure or leak | Shed load first, inspect ownership and in-flight limits |

These patterns are **diagnostic heuristics**, not automatic verdicts. For example, rising allocator bytes with steady active allocations can still reflect new chunk allocations due to fragmentation or shifting payload sizes. Always compare identical loads over time.

## 11. Example: Server Configuration and Metric Collection Without Blocking the EventLoop

A Netty 4.x server can share the same allocator across parent/child channels. Metric collection should run in an independent observer rather than logging or running heavy queries inside `channelRead0`.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class MemoryAwareBootstrap {
    private MemoryAwareBootstrap() {}

    public static Channel bind(
            String host,
            int port,
            EventLoopGroup boss,
            EventLoopGroup workers,
            PooledByteBufAllocator allocator,
            ChannelHandler childHandler)
            throws InterruptedException {

        return new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.ALLOCATOR, allocator)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(
                                32 * 1024, 64 * 1024))
                .childHandler(childHandler)
                .bind(host, port)
                .sync()
                .channel();
    }
}
~~~

`bind()` and `sync()` in this example are invoked from the startup coordinator thread, **not** an EventLoop callback. In real applications, manage boss/worker group and server channel lifecycles in the bootstrap layer.

A metrics reporter can take periodic snapshots from a dedicated scheduler/executor:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class MemoryMetricsReporter implements AutoCloseable {
    private final ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final PooledByteBufAllocator allocator;

    public MemoryMetricsReporter(
            PooledByteBufAllocator allocator) {
        this.allocator = allocator;
    }

    public void start() {
        scheduler.scheduleAtFixedRate(() -> {
            AllocatorSnapshot snapshot =
                    AllocatorSnapshotReader.read(allocator);

            // Replace with the application's metrics backend.
            publish(snapshot);
        }, 0, 30, TimeUnit.SECONDS);
    }

    private void publish(AllocatorSnapshot snapshot) {
        // Export gauges/counters; never log per request.
    }

    @Override
    public void close() {
        scheduler.shutdown();
    }
}
~~~

This snippet illustrates isolating metrics from EventLoops; production requires catching exceptions in the reporter so one publish failure does not halt periodic scheduling, plus awaiting shutdown with a deadline in the lifecycle coordinator. Never use this scheduler to hold buffers or perform blocking work.

## 12. Testing Metrics and Leak Behavior Without Asserting RSS

Allocator tests should verify the **ownership contract** and metric readability, rather than asserting RSS or `usedDirectMemory()` returns to 0 after `release()`. The pool may keep chunks for reuse.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AllocatorMetricTest {

    @Test
    void pooledBufferReleaseReturnsReference() {
        PooledByteBufAllocator allocator =
                PooledByteBufAllocator.DEFAULT;

        ByteBuf buffer = allocator.directBuffer(256);
        assertTrue(buffer.refCnt() > 0);

        buffer.writeInt(1234);
        assertTrue(buffer.release());
        assertEquals(0, buffer.refCnt());

        PooledByteBufAllocatorMetric metric = allocator.metric();
        assertNotNull(metric);

        // Only confirm metric is readable; do not demand memory == 0.
        assertTrue(metric.numDirectArenas() >= 0);
    }
}
~~~

This test does not claim the buffer returned to the OS. Nor does it verify the leak detector catches every bug. Additional ownership tests should cover:

- Retaining and releasing the exact matching number of times.
- Releasing retained views on task success/failure/cancellation.
- Releasing buffers when the executor rejects tasks.
- Outbound write failures and Channel close.
- Slow peers raising pending writes while queues remain bounded.
- Server shutdown while requests remain in-flight.

### Testing Pipelines with EmbeddedChannel

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MemoryPipelineTest {

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            ctx.writeAndFlush(msg.retainedDuplicate())
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    @Test
    void retainedOutboundBufferIsReleasedByTest() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        1028, 0, 4, 0, 4),
                new LengthFieldPrepender(4),
                new EchoHandler());

        try {
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals('P', response.getUnsignedByte(
                        response.readerIndex()));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies a pipeline path and releases the outbound buffer whose ownership was handed to the test. It does not verify direct allocator behavior or OS RSS. Use leak detection in additional test suites and run integration tests on real transports to uncover behaviors that appear only with concurrent EventLoops and Channels.

## 13. Native Memory Tracking and Process Diagnostic Tools

JVM Native Memory Tracking (NMT) can be enabled at JVM startup, for example:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Once the process is running, you can inspect the summary with the matching JDK tool:

~~~text
jcmd <pid> VM.native_memory summary
~~~

NMT reveals JVM-managed memory categories such as classes, threads, code, GC, and certain internal/native categories. However, NMT incurs overhead and **does not necessarily track all allocations from third-party native libraries**. Enabling NMT typically requires startup flags; do not assume it can be turned on fully after the process has started.

A complementary toolset:

| Tool | Perspective | Limitation |
| --- | --- | --- |
| Netty allocator metrics | Allocator memory and arenas | Does not cover all native memory |
| `BufferPoolMXBean` | Direct/mapped NIO buffer pools exposed by JVM | Does not necessarily cover all Netty/native paths |
| `MemoryMXBean` / GC logs | Heap and GC behavior | Does not directly explain direct memory |
| NMT + `jcmd` | Selected JVM native memory categories | Not a complete profiler for every native allocation |
| OS process RSS | Resident memory pages | Does not pinpoint exact owners |
| Container/cgroup metrics | Memory accounted against container limit | Scope varies by cgroup/kernel/runtime |
| Heap dump | Object retention in Java heap | Does not capture direct/native memory contents |
| Netty `ResourceLeakDetector` | Selected unreleased reference-counted resources | Sampling/overhead; not an overall memory profiler |

Aligning timestamps across tools is vital. A heap dump taken minutes after an alert will not necessarily explain a brief direct-memory spike that already passed.

## 14. Common Metric Interpretation Mistakes

| Wrong Conclusion | Why It Is Wrong | Proper Interpretation |
| --- | --- | --- |
| "`release()` ran and RSS did not drop, definitely a leak." | Pools and the JVM may retain memory for reuse | Compare active allocations, allocator bytes, workload, and RSS across cycles |
| "`usedDirectMemory` equals live payload bytes." | Allocator memory and readable payloads differ in scope | Pair active metrics with app-owned pending bytes |
| "Heap is low so OOM is impossible." | Direct/native/container budgets are finite too | Monitor total process/container memory |
| "`BufferPoolMXBean` direct equals all Netty direct." | Allocation paths depend on JVM/Netty/platform | Use alongside allocator metrics and OS metrics |
| "Large `numAllocations` means a leak." | Cumulative counter grows naturally during normal traffic | Inspect rates, active counts, and deallocations |
| "No leak warnings means every release is right." | Detector has sampling and scope limits | Audit ownership, test error/cancel/close branches |
| "Increasing `MaxDirectMemorySize` fixes it." | May just postpone errors or trigger container OOM | Fix owners/backlogs and total memory budget |
| "Disabling pooling fixes memory leaks." | Does not fix retains/queues/outbound ownership; raises allocation cost | Fix lifetimes/limits first, then benchmark allocators |
| "Low watermark means memory is bounded." | Watermarks only signal writable state; producers must react | Enforce backpressure and bounded queues |
| "`numActiveAllocations` equals in-flight requests." | One request may use multiple buffers or none | Count requests separately at the app layer |

## 15. Real-World Scenario: Direct Memory Elevated as Traffic Drops

A Netty gateway runs in a container with a 2 GiB memory limit. After a peak, traffic drops 70% and heap used returns near baseline, yet process RSS stays high. Dashboards show `PooledByteBufAllocator.usedDirectMemory` remains elevated; several connections have pending writes and the business executor still has running tasks.

Investigation procedure:

1. Capture timestamp-aligned snapshots of heap used/committed, allocator heap/direct, arena active allocations, JVM direct/mapped pools, and RSS/cgroup.
2. Inspect in-flight requests, executor queues, retained views, and pending write futures. Identify non-writable connections and pending durations.
3. If active allocations dropped while allocator bytes sit on a plateau, verify via another comparable load cycle that the pool is holding chunks for reuse.
4. If active allocations do not drop, enable controlled leak detection and trace async success/failure/cancel branches, `channelInactive`, and executor rejections.
5. If allocator metrics stay flat while RSS keeps climbing, check NIO pools, TLS/native libraries, thread stacks, metaspace, and container metrics.
6. Tune frame limits, in-flight quotas, bounded queues, write watermarks, and producer pause/drop/close policies if pending data is the culprit.
7. Re-run a controlled workload; compare across the same time window rather than a single memory snapshot.

In this case, **high RSS after a peak does not automatically prove a leak**. Yet if active allocations, pending bytes, or task counts fail to return to normal, hunt down uncleaned ownership or queues. Valid pooling and real backlogs can coexist.

### Self-Check Questions

1. **Does `usedDirectMemory()` measure total process native memory?** No. It is scoped to the Netty allocator.
2. **Is `numAllocations()` a gauge or a counter?** A cumulative counter; examine deltas/rates and watch for resets when processes/allocators restart.
3. **Does `numActiveAllocations()` equal in-flight requests?** No. It counts allocator-level allocations, while a single request can hold multiple buffers.
4. **Can `BufferPoolMXBean` replace allocator metrics?** No; both sources observe different scopes.
5. **What does rising RSS with steady direct allocator metrics suggest?** Memory may sit in JVM/native libraries/thread stacks or elsewhere; cross-check other layers.
6. **Why does calling `release()` not force allocator bytes to drop?** The pool may retain freed memory for reuse.
7. **Does the leak detector prove every buffer is safe when silent?** No; ownership reviews and lifecycle tests are still needed.
8. **Should `PARANOID` run continuously in production?** Not by default; high overhead, normally used selectively in diagnostics/tests.
9. **What does `touch(hint)` do?** Adds a hint for leak tracking; does not retain/copy and does not change ownership.
10. **Does `WriteBufferWaterMark` prevent direct memory from growing on its own?** No. Producers must respond to writable state and bound queues.
11. **Does `-XX:MaxDirectMemorySize` cap all native memory?** No; its scope depends on allocation paths and JVM behavior.
12. **Which metrics should accompany allocator metrics?** Heap, JVM buffer pools, RSS/cgroup, connections, in-flight work, pending writes, executor queues, and EventLoop lag.

**Key takeaway:** Diagnosing Netty off-heap memory requires combining **allocator metrics, arena allocation/deallocation counters, JVM buffer pools, heap, native/process RSS, and workload state**. `usedDirectMemory` is not live payload bytes; `release()` does not force pools to return memory to the OS; leak detectors do not replace ownership reviews. Observe over time, track pending writes/in-flight tasks, enforce queue limits and backpressure, and only then determine whether you are seeing pool retention, valid backlogs, or an actual memory leak.
