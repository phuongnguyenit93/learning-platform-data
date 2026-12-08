# Pooled Allocator and Direct Memory Metrics

## 1. Why Do Netty Servers Need to Monitor Off-Heap Memory?

A Netty service handling many TCP/WebSocket connections typically reads and writes data using `ByteBuf`. Many `ByteBuf` instances are allocated in **direct memory** (native memory outside the Java heap) to optimize the I/O path. Netty can reuse memory regions via a **pooled allocator** to reduce repeated allocation and deallocation overhead.

Suppose a gateway receives tens of thousands of frames per second. The Java heap graph stays steady at 40% and GC looks normal, yet the process consumes more and more RAM until it can no longer allocate direct buffers. Watching only heap `jvm_memory_used_bytes` might lead an operator to mistakenly conclude the server has no memory issue.

In the **Observability** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, we learn how to observe `PooledByteBufAllocator`, arena/pool metrics, direct memory, caches, `ByteBuf` lifecycles, and contextual metrics (Channels, EventLoops, backpressure). The goal is to understand **what is being retained**, **what is being reused**, and **what might be leaking**, so you can build meaningful dashboards and alerts.

> A single direct memory measurement is rarely enough to conclude there is a leak. Cross-reference allocation/deallocation rates, active buffer counts, connection counts, traffic volume, pending write buffers, and total process memory.

## 2. Heap, Direct Memory, and RSS Are Not the Same Quantity

| Concept | Where It Is Used | What the Metric Shows |
|---|---|---|
| **Java heap** | Java objects, DTOs, some heap `ByteBuf`s, metadata | Heap memory managed and GC'd by the JVM |
| **Direct/native buffer memory** | Off-heap regions for direct `ByteBuf`s and I/O structures | Can create native memory pressure even with spare heap |
| **Pooled allocator memory** | Chunks/pages/arenas managed by a `PooledByteBufAllocator` | Can include both memory serving requests and memory retained for reuse |
| **JDK direct buffer pool** | Direct `ByteBuffer`s tracked by JDK via `BufferPoolMXBean` | Sees only allocations made through mechanisms tracked by the JDK bean |
| **Process RSS** | Resident RAM pages of the entire process | Includes many sources: heap, native buffers, thread stacks, code, libraries… |
| **Container memory usage/limit** | Container/cgroup memory accounting | Practical operational limit that can trigger process OOM kill |

Some Netty direct allocation paths may manage native memory differently from direct `ByteBuffer`s tracked by `BufferPoolMXBean`. Therefore, JVM bean metrics may **not represent all Netty direct memory**. Meanwhile, `PooledByteBufAllocatorMetric.usedDirectMemory()` describes only the allocator being measured—**not total RSS** and not all native libraries.

Do not add dashboard figures mechanically: RSS and component memory counters overlap. Heap usage, direct-buffer usage, allocator usage, and RSS are **complementary views**, not disjoint buckets that sum cleanly to a total.

### A Common Incident Pattern

~~~text
Heap after GC:           ~1.2 GiB, fairly steady
Netty pooled direct:     rises from 0.5 GiB to 2.6 GiB
JDK direct pool:         reports much lower
Process/container RSS:   approaches memory limit
Outcome:                 risk of native-memory exhaustion / OOM
~~~

These numbers are hypothetical. To find the root cause, identify which allocator Channels actually use and read the matching metrics.

## 3. How Does PooledByteBufAllocator Manage Memory?

`PooledByteBufAllocator` is a Netty `ByteBufAllocator` implementation. It maintains pools of memory regions for reuse rather than requesting and returning native memory on every message:

~~~mermaid
flowchart TD
    A[Channel / Handler requests ByteBuf] --> B[PooledByteBufAllocator]
    B --> C[Heap arenas]
    B --> D[Direct arenas]
    D --> E[Chunks]
    E --> F[Pages / subpages]
    D --> G[Thread-local caches]
    F --> H[ByteBuf in use]
    G --> H
    H --> I[release]
    I --> G
    I --> F
~~~

This diagram illustrates the concept, not every internal allocation path across all Netty versions. Exact structures, size classes, and cache mechanics vary by version.

Concepts to distinguish:

- **Arena:** management unit for heap/direct pools. Multiple arenas reduce thread contention; arena count does not equal Channel or buffer count.
- **Chunk:** relatively large backing memory block subdivided by the allocator. Even if only a few buffers use parts of a chunk, the whole chunk may stay retained in the pool.
- **Page/subpage:** subdivisions of a chunk for smaller allocations. Exact sizes and mechanics depend on configuration and version.
- **Thread-local cache:** entries kept near the allocating thread to satisfy subsequent requests faster. Caching cuts allocation churn, but also prevents memory from returning to the OS immediately upon `release()`.
- **Pooled vs. unpooled:** `PooledByteBufAllocator` reuses chunks; `UnpooledByteBufAllocator` behaves differently. Pooled allocator metrics do not automatically reflect other unpooled `ByteBuf`s in the application.

This explains why **releasing buffers does not necessarily make the direct memory chart drop immediately**. The pool may retain chunks for reuse; that is expected behavior. A "high flat plateau" is not automatically a leak.

## 4. Key Netty Metric APIs

Netty exposes `PooledByteBufAllocatorMetric` via `allocator.metric()`. Typical APIs in the Netty 4.x line:

| API | How to Read It |
|---|---|
| `usedDirectMemory()` | Estimated direct memory managed/used at pool level by **this allocator** |
| `usedHeapMemory()` | Estimated heap memory managed by this allocator |
| `numDirectArenas()` | Number of direct arenas in the allocator |
| `numHeapArenas()` | Number of heap arenas in the allocator |
| `numThreadLocalCaches()` | Count of tracked thread-local caches; **not** cached bytes |
| `chunkSize()` | Configured chunk size of the allocator |
| `directArenas()`, `heapArenas()` | Lists of `PoolArenaMetric` for inspecting per-arena activity |
| `dumpStats()` | Detailed text statistics for diagnostics; can be expensive—use sparingly, never per request |

`PoolArenaMetric` offers deeper visibility:

| Arena API | Interpretation |
|---|---|
| `numAllocations()` | Cumulative allocations counted by the arena |
| `numDeallocations()` | Cumulative deallocations/returns counted by the arena |
| `numActiveAllocations()` | Allocations currently considered active at sample time |
| `numActiveBytes()` | Active bytes per arena accounting; may reflect backing chunks rather than useful payload total |
| `numSmallAllocations()`, `numNormalAllocations()`, `numHugeAllocations()` | Allocation breakdown by size class, if provided by the API/version |
| Chunk lists and chunk metrics | Analyze chunk utilization during deep investigations |

Specific APIs and size classes can vary across Netty versions. Check signatures for your exact version rather than copying assumptions from another release.

**Three interpretation rules:**

1. `usedDirectMemory()` is **an estimate for one allocator**, not a "currently leaking" counter and not necessarily equal to payload bytes of application-referenced `ByteBuf`s.
2. `numActiveAllocations()` reports active allocations per arena accounting. Seeing it rise with active requests/connections is normal; normalize against load.
3. Total `allocations` and `deallocations` are cumulative counters. Large numbers alone do not prove a bug; their rate of change and divergence after load drops help form hypotheses.

### Units and Sampling Timing

- Memory: **bytes**; avoid mixing bytes with MiB/MB on the same panel.
- Arena/cache/active allocation counts: **count/gauge**.
- Cumulative allocations and deallocations: **counters**; compute rates over a time window rather than plotting raw cumulative totals to compare throughput.
- Consecutive samples are **point-in-time approximations**. Concurrent allocations/deallocations across threads mean readings do not form a strictly atomic snapshot.

## 5. Measure the Allocator Your Channels Actually Use

A common observability mistake is reading metrics from `PooledByteBufAllocator.DEFAULT` while a pipeline, client, or library installed a separate allocator. The dashboard still displays numbers, yet misses the primary source of memory pressure.

Example of configuring a shared allocator explicitly:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelOption;

// Create/select allocator at application level and register metrics on that exact instance.
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;

// TCP client:
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.ALLOCATOR, allocator);

// TCP server: childOption applies to accepted Channels.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOCATOR, allocator);
~~~

`clientGroup`, `bossGroup`, and `workerGroup` are `EventLoopGroup` instances created by the application; the abbreviated snippet highlights allocator wiring.

If the server uses another allocator for codecs or third-party libraries, measure that allocator too. If components bypass pooled allocators, pooled metrics stay flat even as native memory climbs. Maintain an **inventory of allocation sources**: Netty Channel allocators, application direct buffers, JNI/native libraries, and JDK direct buffers.

Never create a separate `PooledByteBufAllocator` per Channel just to simplify metrics. That defeats shared pooling, increases chunk retention overhead, and makes metric series unmanageable.

## 6. Exporting Metrics with Micrometer

The snippet below shows integration if the application uses **Micrometer**. It binds metrics to a specific allocator instance. The registry can export to Prometheus, OTLP, or any monitoring backend per your architecture.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.netty.buffer.PoolArenaMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

final class NettyAllocatorMetrics {
    private NettyAllocatorMetrics() {}

    static void bind(MeterRegistry registry,
                     PooledByteBufAllocator allocator,
                     String poolName) {
        final PooledByteBufAllocatorMetric m = allocator.metric();
        final Tags tags = Tags.of("pool", poolName);

        Gauge.builder("netty.allocator.direct.used", m,
                PooledByteBufAllocatorMetric::usedDirectMemory)
            .description("Estimated pooled direct memory")
            .baseUnit("bytes")
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.heap.used", m,
                PooledByteBufAllocatorMetric::usedHeapMemory)
            .baseUnit("bytes")
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.direct.arenas", m,
                x -> x.numDirectArenas())
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.thread.caches", m,
                x -> x.numThreadLocalCaches())
            .tags(tags)
            .register(registry);

        Gauge.builder("netty.allocator.direct.active.allocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numActiveAllocations)
                      .sum())
            .tags(tags)
            .register(registry);

        FunctionCounter.builder("netty.allocator.direct.allocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numAllocations)
                      .sum())
            .tags(tags)
            .register(registry);

        FunctionCounter.builder("netty.allocator.direct.deallocations", m,
                x -> x.directArenas().stream()
                      .mapToLong(PoolArenaMetric::numDeallocations)
                      .sum())
            .tags(tags)
            .register(registry);
    }
}
~~~

During application startup:

~~~java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
NettyAllocatorMetrics.bind(registry, allocator, "tcp-server");
~~~

This **example targets Netty 4.x and Micrometer with matching APIs**; bootstrap, Channel, and EventLoopGroup imports belong in your application configuration. In real deployments, verify your Micrometer/Netty versions, avoid registering identical name + tag combinations repeatedly, and keep a reference to the allocator throughout the metric's lifetime.

Counts from `PoolArenaMetric` are summed whenever the monitoring system scrapes gauges/counters. With large arena counts, verify scrape cost. Never scan every chunk/subpage on every request or call `dumpStats()` every second.

**Exported metric names** follow your registry's conventions. For example, Prometheus converts dots to underscores and appends unit/counter suffixes. Confirm exact exported names before building dashboard queries.

### Should You Add Arena or Channel Labels?

Never attach `channelId`, client address, `requestId`, or a dynamic label per buffer to metrics. Tens of thousands of connections create excessive cardinality and break the observability backend.

Low-cardinality labels usually suffice: `service`, `instance`, `pool` (bounded configured names), `transport`, or `role`. To inspect a specific Channel, rely on sampled/bounded tracing and logs rather than per-Channel metrics.

## 7. From Raw Counters to Diagnostic Dashboards

A minimal dashboard should have **four panel groups**:

| Panel | Companion Metrics | What to Look For |
|---|---|---|
| **Memory & limits** | pooled direct bytes, pooled heap bytes, process RSS, container memory limit, JVM heap, JDK direct buffer pool | Does direct memory growth match RSS? How much headroom remains? |
| **Allocation lifecycle** | active allocations, allocation rate, deallocation rate, arena/cache counts | Do active buffers return to baseline after load drops? |
| **Load & queues** | active Channels, inbound/outbound bytes, messages/s, in-flight requests, write buffers/writability | Is memory rising due to traffic or abnormal buffer retention? |
| **Runtime health** | EventLoop lag, GC pauses, worker queues, p95/p99 latency, exceptions/OOM/rejected tasks | Are CPU stalls or backlogs pinning memory? |

Placing two charts side by side is often revealing:

~~~text
Time --->

Load (requests/s):           /\______/\__________
Active allocations:          / \______/ \________   (returns to baseline)
Pooled direct used bytes:    /---------\________   (retains chunks then stabilizes)

Load (requests/s):           /\______/\__________
Active allocations:          /  /  /  /  /  /  /   (keeps climbing after load drops)
Pooled direct used bytes:    /  /  /  /  /  /  /
                              ^ investigate retained ByteBuf / in-flight work
~~~

These sketches illustrate trend shapes, not absolute proof. Scrape resolution, caches, chunk size, and thread-count shifts can produce staircase steps on charts.

### Allocation and Deallocation Rates

If cumulative counters exist for direct arenas, you can compute:

~~~text
allocation_rate   = rate(direct_allocations_total[5m])
deallocation_rate = rate(direct_deallocations_total[5m])

active_allocation_trend = change in direct_active_allocations over time
~~~

These names are **illustrative** after monitoring-system normalization. `rate()` represents PromQL-style computation; match actual exported names from your registry.

Under steady load, allocation and deallocation rates share a similar order of magnitude over long windows, though they need not match second-by-second. Persistent divergence accompanied by rising active allocations and RSS warrants investigation. **A gap between the two counters alone does not prove a leak** due to pool behavior, timing, configuration, and sampling windows.

## 8. Reading Charts Without Confusing Caching with Leaks

### Case A: Direct Memory Rises Then Plateaus

- Traffic climbs; the allocator requests more chunks.
- After load drops, many `ByteBuf`s are released.
- The pool retains part of that memory for reuse, so `usedDirectMemory()` does not drop back to process-startup levels.
- `numActiveAllocations()` returns near baseline alongside Channel and in-flight counts.

This usually shows the pool working as intended. Keep monitoring headroom and plateau stability across multiple load cycles before assuming a leak.

### Case B: Active Allocations Keep Rising After Load Drops

- Channel and in-flight request counts have returned to normal.
- `numActiveAllocations()` or per-arena active metrics keep climbing.
- Pooled direct memory and RSS trend upward across repeated identical traffic waves.

This is an **investigation signal**, potentially from missing `release()`, tasks retaining `ByteBuf`, unbounded queues, or uncleaned streams. Audit timeout, exception, Channel-close, and async-callback paths before drawing conclusions.

### Case C: Very High Allocation Rate with Stable Active Counts

- Both `allocation_rate` and `deallocation_rate` are high.
- Active allocations and direct bytes remain fairly flat.
- CPU climbs with traffic or codec processing slows down.

The system may be experiencing **allocation churn**: lots of tiny buffers allocated and freed rapidly, whether pooled efficiently or poorly tuned. Base optimizations on real profiling; ad-hoc buffer reuse introduces ownership bugs more dangerous than the savings.

### Case D: RSS Rises While Pooled Direct Metric Stays Flat

Another memory consumer is growing: committed heap, JDK buffers, thread stacks, JNI, native libraries, unpooled direct buffers, or another allocator. Do not just raise the pooled allocator limit. Inspect those allocation sources and process/container stats.

### Case E: Many Slow Channels and Growing Outbound Backlogs

Slow client readers can force the server to hold thousands of responses queued for writing. Rising direct memory may reflect **unimplemented outbound backpressure**, even when inbound buffers are always released properly. Check `Channel.isWritable()`, watermarks, queued responses, in-flight limits, and slow-consumer policies.

## 9. Setting Alerts and Memory Budgets

Never pick a fixed rule like "direct memory above 500 MiB is an error" for all deployments. Tie thresholds to:

- Process/container memory limits and budgets for Java heap, thread stacks, JVM internals, native libraries, TLS/compression, and buffers.
- Expected Channel counts, frame sizes, peak traffic, in-flight requests, and write backlogs.
- Normal chunk/cache retention under load; `chunkSize()` and arena counts shape baseline overhead.
- Desired response time and tolerance for false positives.

**Illustrative budgeting example only:**

~~~text
Container memory limit:                 4096 MiB
Reserve for heap + JVM + stacks:        2048 MiB
Reserve for other native & safety margin: 768 MiB
Target budget for pooled direct:        1280 MiB

Notable alert conditions:
- pooled direct approaches budget across multiple measurement windows;
- or RSS approaches container limit;
- or active allocations keep rising while traffic does not rise.
~~~

This is not an exact formula: observed memory categories overlap, committed heap differs from used heap, and margins are essential. Always calibrate against real workload measurements. If multiple pooled allocators exist, aggregate the actual set in use without double-counting while independently monitoring RSS/container usage.

Good alerting has **two layers**:

1. **Absolute pressure:** direct bytes/RSS nearing budget, allocation failures, OOM, container memory pressure.
2. **Trend anomaly:** after normalizing for Channel/in-flight counts and throughput, active allocations or baseline memory slopes upward over a sustained window.

Pair alerts with an on-call runbook: inspect dashboards, identify the allocator/instance, compare against load, enable targeted diagnostics, and shed load safely.

## 10. ByteBuf Reference Counting: Common Risk Sources

Netty uses reference-counted `ByteBuf`s. When a buffer is no longer owned, the responsible party must release it the exact matching number of times. Code patterns to master:

### 10.1. Handler That Auto-Releases Inbound

~~~java
final class SafeInboundHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int length = msg.readableBytes();
        if (length > 1024) {
            ctx.close();
            return;
        }

        // Short synchronous handling; do not retain msg beyond callback.
        // SimpleChannelInboundHandler auto-releases msg by default.
        processHeader(msg);
    }
}
~~~

With `SimpleChannelInboundHandler<ByteBuf>`, default behavior auto-releases inbound messages once `channelRead0()` finishes. Do not manually call `release()` inside the callback unless you changed ownership.

### 10.2. Passing Buffers to Workers

The following snippet is **wrong**:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> parseLargePayload(msg));
    // When channelRead0 returns, the handler may auto-release msg.
    // Worker accesses freed msg -> risk of IllegalReferenceCountException.
}
~~~

Safer approach for small, bounded payloads:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 4096) {
        ctx.close();
        return;
    }
    byte[] ownedCopy = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), ownedCopy);

    // ownedCopy has a lifecycle independent of the original ByteBuf.
    // Executor queue must be bounded and handle rejections.
    submitBoundedWork(ownedCopy);
}
~~~

For large payloads where retaining `ByteBuf` is mandatory, define explicitly who calls `retain()`, who calls `release()`, and what happens on rejection, timeout, cancellation, and Channel close. **`retain()` does not make a `ByteBuf` thread-safe.** Avoid reading/mutating the same buffer concurrently across threads without clear ownership and synchronization.

### 10.3. Frequently Overlooked Error Paths

- A decoder allocates a `ByteBuf` then throws an exception before forwarding it downstream.
- A worker task is rejected after retaining a buffer.
- A request times out while a Future/callback still holds a reference.
- A Channel goes inactive while its outbound queue still holds buffers.
- A handler calls `retain()` and returns early without a matching release path.
- Code calls `writeAndFlush(buf)` and then manually calls `release()`, despite having transferred ownership to the pipeline.

Some bugs cause leaks, while others cause double-release/use-after-release. Both require testing, even though memory charts show different symptoms.

## 11. Diagnostic Tools Complementing Metrics

### ResourceLeakDetector

Netty includes **ResourceLeakDetector** to help spot unreleased buffers. Set detection level per investigation phase, e.g., via JVM property:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Levels typically include `disabled`, `simple`, `advanced`, and `paranoid` (version-dependent). Deeper levels add higher CPU and memory cost; enable selectively in tests/staging or per incident procedure. Because detection relies on sampling and GC reachability, **no leak log does not prove zero leaks**. Conversely, flat high pooled direct memory does not prove a leak.

Combine leak detection with tests covering Channel closes, errors, timeouts, worker cancellations, and exception paths. Inspect allocation/access stack traces to trace ownership.

### Other Information Sources

- **`PooledByteBufAllocatorMetric.dumpStats()`:** detailed arena/chunk snapshot for manual diagnosis; limit frequency and log size.
- **Java Flight Recorder (JFR), CPU profilers, and thread dumps:** uncover blocked EventLoops, encode/decode cost, contention, and related GC.
- **`BufferPoolMXBean`:** inspect JDK-tracked direct buffers; compare against Netty metrics.
- **RSS/container metrics and JVM Native Memory Tracking (if enabled):** help break down native memory pressure; each tool covers a distinct scope and may miss allocations outside the JVM.
- **Application traces/logs:** correlate memory shifts with request types, codecs, frame sizes, or specific deploys; never log raw sensitive payloads.

Do not rely solely on heap dumps: a heap dump shows Java objects referencing direct buffers or queues holding them, but native payloads live outside the Java heap.

## 12. Testing with EmbeddedChannel and Controlled Load Tests

`EmbeddedChannel` tests handlers without opening real sockets. For code reading/writing `ByteBuf`, test **both happy paths and failure paths**:

1. Receive valid messages and verify inbound buffers are released per ownership contract.
2. Send oversized, malformed, or truncated frames; verify decoders/handlers do not retain buffers indefinitely.
3. For handlers calling `retain()` before offloading to workers, verify references are released on worker success, rejection, timeout, and cancellation.
4. Close the Channel while outbound queues hold messages; verify buffers are cleaned up.
5. At test end, call `finishAndReleaseAll()` as appropriate to free any messages still queued inside `EmbeddedChannel`.
6. Measure `numActiveAllocations()` before/after multiple test iterations under fixed load; beware shared pools across parallel tests skewing absolute counts.

Simple ownership check example:

~~~java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
ByteBuf buf = allocator.directBuffer(128);
try {
    buf.writeInt(42);
    // Simulate synchronous work while owning the buffer.
    assertEquals(42, buf.getInt(0));
} finally {
    buf.release(); // Single release matching the reference owned here.
}
assertEquals(0, buf.refCnt());
~~~

In multithreaded tests, avoid asserting on a single `usedDirectMemory()` snapshot right after `release()` to claim memory returned to the OS; pooled chunks often stay cached for reuse. Verify reference counts/ownership, leak logs, and metric trends across repeated load cycles.

### Load Testing Pattern

Run two identical cycles:

~~~text
Cycle 1: warm-up -> 5 min normal load -> 5 min peak load -> 5 min idle
Cycle 2: repeat the exact same scenario
Sample every 10–30 seconds:
  pooled direct/heap, active allocations, allocation/deallocation rates,
  Channel count, in-flight, EventLoop lag, outbound backpressure, RSS,
  allocation failures, and GC.
~~~

Compare remaining active buffers after idle and the post-warm-up memory baseline. If the baseline climbs across identical load cycles, investigate; if it plateaus at a steady level and reuses memory, pooling is likely operating normally. Never draw absolute conclusions from one short run.

## 13. Runbook for Abnormal Direct Memory Growth

When direct memory pressure alerts fire, follow this order:

1. **Determine scope:** single instance or cluster-wide? Is Netty pooled direct climbing or only RSS? Did traffic, connections, or deployments change?
2. **Identify allocation source:** which `PooledByteBufAllocator` instance is active; are there custom allocators, JDK direct buffers, JNI, or other libraries?
3. **Correlate active allocations and alloc/dealloc rates:** do they scale with requests/Channels or keep rising after load drops?
4. **Inspect queues and slow consumers:** Channel writability, write backlogs, in-flight work, worker queues, p99 frame sizes, and timed-out tasks.
5. **Trace ownership paths:** how are `ByteBuf`s retained/released across decoders, handlers, retries, callbacks, and exception paths?
6. **Gather deeper evidence:** targeted stats snapshots, selective leak detection, JFR/thread dumps, heap references, and native memory observations.
7. **Mitigate operational risk:** cap in-flight work, reject overload, throttle inbound reads, close offending connections, or drain traffic safely—avoid triggering cluster-wide simultaneous reconnects.
8. **Fix root cause and re-measure:** add missing releases, bound queues, or tune caches based on evidence; run repeated load tests and compare baselines across cycles.

### Diagnostic Example

A server streams live data to slow clients. Inbound traffic is only 5 MiB/s, yet each client holds thousands of queued outbound responses. `usedDirectMemory()` climbs nearly linearly with slow-client count, `isWritable()` is frequently `false`, and active allocations grow.

Priority fix is **outbound backpressure**: cap pending buffers per Channel, throttle frame production, enforce slow-consumer policies, and close connections exceeding thresholds. Merely raising direct-memory limits only delays OOM without fixing the cause.

## 14. Mistakes When Reading Memory Metrics

| Mistake | Why It Is Wrong | Better Practice |
|---|---|---|
| "Heap has headroom so we cannot OOM" | Direct/native memory and container limits are largely independent of used heap | Watch RSS, direct memory, and container limits |
| "High `usedDirectMemory()` means a leak" | Pools retain chunks for reuse | Compare active allocations, load, Connections, and post-idle baseline |
| "`release()` must drop the metric immediately" | Pools/caches may keep backing memory | Verify reference ownership and longer-term trends |
| "`numThreadLocalCaches()` is cached bytes" | It is a count of caches | Read exact units; never treat counts as bytes |
| "`BufferPoolMXBean` is low so Netty direct is low" | Netty allocation paths may bypass the JDK bean | Measure the actual allocator and RSS |
| "High allocation counter means a leak" | Cumulative counters grow over process uptime | Inspect rates, active counts, and deallocation trends |
| "One allocator metric covers the whole app" | Multiple allocators or unpooled/native sources may exist | Inventory allocation sources and bind the right instances |
| "Leaving deep leak detection on forever costs nothing" | Sampling and stack trace capture add real overhead | Enable deliberately and benchmark overhead |
| "Raising direct memory limit is enough" | Unbounded queues/backpressure or leaks persist | Fix ownership and enforce resource bounds |
| "Tag every metric with channel ID" | High cardinality harms metrics backends | Use low-cardinality tags; debug Channels via filtered traces/logs |

## 15. Practice Exercise

A Netty system serves 30,000 TCP/TLS connections. Before a release, pooled direct memory sat around 700 MiB; after release it climbs to 2.1 GiB. JVM heap and requests/sec remain nearly unchanged. Active Channels rise slightly, yet `numActiveAllocations()` climbs steadily; many Channels show `isWritable() == false`, and some business requests suffer long worker queue waits.

Answer the following:

1. Which metrics should you inspect next to distinguish **outbound backlog**, **ByteBuf leak**, and **worker queue retention**?
2. If pooled direct stays elevated yet `numActiveAllocations()` returns to baseline after idle, can you definitively conclude there is a leak? Why or why not?
3. What limits should be placed on in-flight work, write buffers, frame sizes, and data generation rates?
4. When a worker callback is cancelled, who is responsible for releasing a retained `ByteBuf`?
5. Design `EmbeddedChannel` and load tests to verify the root cause is fixed.
6. Why must `PooledByteBufAllocatorMetric` be compared against RSS and JDK direct-buffer metrics without summing all three?

**Hint:** trace buffer ownership paths; correlate active allocations with queued responses and writability; use leak detection for evidence of missing releases; enforce bounded queues/backpressure; test success, error, timeout, cancellation, and Channel close paths. Each metric captures only part of the state, so conclusions require multiple corroborating signals.

## 16. Core Principles to Remember

**Pooled allocators optimize performance by reusing memory, so direct bytes held in the pool do not equal bytes actively used by the app or bytes leaked.** When observing Netty, know the exact allocator, arenas, and allocation sources; read the exact units of `usedDirectMemory()`, `numActiveAllocations()`, `numThreadLocalCaches()`, and allocation/deallocation rates. Correlate them with throughput, Channel count, backpressure, EventLoop lag, RSS, and container limits.

Protect memory by design: enforce proper `ByteBuf` reference counting, bound frames and queues, keep blocking work off the EventLoop, verify with `EmbeddedChannel`, keep metric cardinality low, and apply leak detection selectively. A good dashboard does not merely warn "memory is high"—it explains **why memory grew and which workload is holding it**.
