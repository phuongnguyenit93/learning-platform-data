# Memory Pools, Object Allocation, and GC Pressure in Netty

## 1. Why Does Memory Management Determine Netty Server Performance?

Netty builds asynchronous network clients and servers on `EventLoop`, `Channel`, and pipeline handlers. A single EventLoop can serve many connections, yet every packet still requires memory to receive, decode, process, and write data. As load grows, memory buffer allocations, Java object creation, and data retained in queues can affect throughput, tail latency (p95/p99), CPU usage, and garbage collector (GC) pause times.

Imagine a server processing tens of thousands of messages per second. If every message passes through multiple byte arrays, strings, and intermediate objects, Java heap allocation rates can climb rapidly even when business logic is tiny. Conversely, simply switching to direct memory or enabling pooling does not automatically solve everything: the program can still retain `ByteBuf`s too long, leak references, or pile unsent data into memory.

Lesson objectives:

- Understand the relationship between Java heap, direct memory, `PooledByteBufAllocator`, reference counting, and GC.
- Choose `ByteBuf` allocation strategies suited for network I/O and eliminate unnecessary data copies.
- Manage ownership and `ByteBuf` lifecycles as data flows through pipelines, handlers, and `Future`s.
- Identify sources of short-lived object churn, long-lived reference retention, and rising GC pressure.
- Measure the right metrics before tuning the allocator, EventLoop, backpressure, or JVM settings.

## 2. Four Memory Layers to Distinguish

In Netty, watching only the Java heap chart misses many issues. Each memory layer has different allocation, reclamation, and observability mechanics.

| Layer | What Does It Hold? | Lifecycle and How to Observe |
|---|---|---|
| **Java heap** | POJOs, `ByteBuf` wrappers, handlers, `Future`s, `String`s, `byte[]`, codec structures, and heap-backed buffer regions | Managed by GC; inspect allocation rate, heap occupancy, GC pauses, object histograms, and JFR |
| **Direct / off-heap memory** | Backing storage of direct `ByteBuf`s, direct `ByteBuffer`s, and other native components | Not counted as Java heap objects; monitor direct/native memory and appropriate limits |
| **Allocator pool / cache** | Arenas, chunks, pages, reusable regions, and Netty thread-local caches | Retains allocated regions for reuse; observe allocator metrics and process memory |
| **Kernel / socket buffers** | TCP receive/send buffers and OS resources | Managed outside the Java heap; observe using OS tools and networking metrics |

These layers are related, but cannot be naively summed: an active direct `ByteBuf` may reside inside a chunk already held by the allocator. **Memory retained by the allocator**, **bytes currently in use by `ByteBuf`s**, and **process RSS** are distinct concepts.

A useful rule of thumb:

> Pools reduce allocation cost and reuse memory regions; GC manages Java objects; reference counting determines when `ByteBuf`s can return memory to the allocator. These three mechanisms work together, but do not replace one another.

## 3. ByteBuf and the Differences Between Pooled, Unpooled, Heap, and Direct

**ByteBuf** is Netty's buffer abstraction, providing `readerIndex`, `writerIndex`, capacity, read/write operations, and often reference counting. Two orthogonal dimensions of `ByteBuf` must be understood separately:

1. **Memory location:** heap buffers store data in memory accessible on the Java heap; direct buffers use off-heap memory, often fitting I/O paths that support direct/native memory.
2. **Allocation strategy:** pooled buffers obtain memory from a pool for reuse; unpooled buffers allocate memory outside that pooling mechanism.

Thus, a `ByteBuf` can be pooled direct, pooled heap, unpooled direct, or unpooled heap. Do not equate "direct" with "pooled."

| Choice | Characteristics | When to Consider |
|---|---|---|
| Pooled direct | Reduces frequency of requesting/freeing direct memory from the OS; carries pool management overhead | Repeated network I/O, steady load, high allocation rates |
| Pooled heap | Reuses heap-backed data regions | Pipelines favoring array/heap operations with measured benefit |
| Unpooled direct | Allocates direct memory outside the pool; frequent create/destroy can be expensive | Special cases, long-lived buffers, or infrequent allocation |
| Unpooled heap | Simple, easy interaction with Java arrays, but creates heap pressure under continuous allocation | Small data, low allocation rates, tests, or APIs requiring `byte[]` |

In Netty, it is generally best to obtain the allocator via **`ChannelHandlerContext.alloc()`** or configure `ChannelOption.ALLOCATOR`. Key APIs:

~~~java
ByteBufAllocator allocator = ctx.alloc();

ByteBuf io     = allocator.ioBuffer(4096);      // Suited for I/O direction.
ByteBuf heap   = allocator.heapBuffer(4096);    // Requests heap-backed.
ByteBuf direct = allocator.directBuffer(4096);  // Requests direct-backed.

try {
    io.writeByte(1);
    // Use the buffers...
} finally {
    io.release();
    heap.release();
    direct.release();
}
~~~

This snippet only illustrates choosing an allocator and releasing buffers; in application code, each buffer must be released at the right time according to actual ownership. **`ioBuffer()`** prefers memory favorable for I/O depending on the allocator and runtime environment; do not assume every allocator returns a direct buffer in every situation.

### 3.1. How Does the Pool Work Internally?

**PooledByteBufAllocator** manages arenas for heap/direct memory. Arenas use chunks, pages, size classes, and thread-local caching mechanisms to reuse memory. Exact internal names, structures, and parameters can vary across Netty versions; applications should avoid depending on internal implementation details unnecessarily.

A typical allocation cycle:

1. A handler requests a `ByteBuf` from the allocator.
2. The allocator searches for a suitable region in caches or arenas; when needed, the pool allocates additional memory.
3. The handler reads/writes data. The `ByteBuf` may be a small heap wrapper referencing pooled memory.
4. When the reference count drops to 0, the memory region is returned for reuse; it is not necessarily returned immediately to the OS.

Pooling reduces allocation cost under high load, with trade-offs:

- **Memory retention:** the allocator may continue holding chunks and thread caches after load drops, causing RSS to decline slowly.
- **Fragmentation and size classes:** the actual allocated region size may exceed the stored payload bytes.
- **Arenas and caches:** too many arenas/caches can increase retained memory overhead, especially with very many threads.
- **Wrappers and metadata:** creating pooled `ByteBuf`s can still allocate or use Java objects; pooling does not guarantee a Java allocation rate of zero.

Do not judge a pool solely by whether RSS drops immediately after each request. Evaluate throughput, latency, allocation rate, retained memory, and stability across multiple load levels together.

## 4. Lifecycle of a Message and Where Allocations Occur

Example network pipeline:

~~~mermaid
flowchart LR
    A[TCP receives bytes] --> B[Allocator provides ByteBuf]
    B --> C[Frame decoder]
    C --> D[Business handler]
    D --> E[Encoder]
    E --> F[Outbound ByteBuf]
    F --> G[Socket write and completion]
    B -. pooled memory .-> P[Pool]
    F -. release on completion .-> P
    C -. ByteBuf view or POJO .-> H[Java heap and GC]
    D -. String, arrays, Future .-> H
~~~

Common points that create allocations or copies:

- **Socket reads:** need space for inbound data; buffer sizes and read counts affect allocation.
- **Framing:** reassembling TCP fragments into frames. If a decoder copies every frame into a new `byte[]`, allocations spike.
- **Parsing:** creating `String`s, `Map`s, domain objects, regex matchers, or temporary collections.
- **Business logic:** creating lambdas, closures capturing payloads, `CompletableFuture`s, executor tasks, or intermediate objects.
- **Encoding:** converting DTO → `String` → `byte[]` → `ByteBuf` can repeat multiple copy steps.
- **Outbound:** when clients read slowly, `ByteBuf`s and related objects stay alive longer in write queues.

Allocation count is only part of the story. Object size and **lifetime** determine whether allocations pressure young GC, promote to the old generation, or retain direct memory for long periods.

## 5. Reference Counting and ByteBuf Ownership

For reference-counted `ByteBuf`s, Netty uses **`retain()`** and **`release()`**. By convention, a newly created `ByteBuf` has a reference count of 1. **`retain()`** increments the count, **`release()`** decrements it; when it hits 0, the data must no longer be used and the backing memory can be reused.

The hard part is not incrementing or decrementing `refCnt`, but knowing **who is responsible for the final release**:

| Situation | Typical Responsibility |
|---|---|
| Creating a new `ByteBuf` and finishing with it locally | Creator is responsible for releasing it, including error branches |
| Passing `ByteBuf` to outbound pipeline via successful `write`/`writeAndFlush` | Ownership transfers to the pipeline; do not release immediately after sending |
| **`SimpleChannelInboundHandler`** handling specified message type with auto-release | Base class releases inbound after `channelRead0`; must `retain` beforehand if kept beyond callback |
| **`ChannelInboundHandlerAdapter`** consumes inbound message without forwarding | Handler must release the message in `finally` or equivalent |
| **`ChannelInboundHandlerAdapter`** calls `fireChannelRead` to pass message onward | Transfers ownership down the pipeline; do not release the forwarded message |
| Keeping a slice/duplicate sharing backing memory beyond parent lifetime | Use `retainedSlice()`/`retainedDuplicate()` or explicit `retain`; release the matching number of times |

**Never** continue reading or writing a buffer after `refCnt` has reached 0. With pooled memory, its contents may be reused by another connection, causing subtle data corruption that is very hard to reproduce.

### 5.1. Echo Handler Example

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CopyEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        int length = input.readableBytes();
        ByteBuf output = ctx.alloc().ioBuffer(length);
        boolean transferred = false;

        try {
            // Copy directly between two ByteBufs; avoid creating an intermediate byte[].
            output.writeBytes(input, input.readerIndex(), length);

            // After a successful call, the outbound pipeline owns output.
            ctx.writeAndFlush(output);
            transferred = true;
        } finally {
            // If not handed off to the pipeline, the handler must still release memory.
            if (!transferred) {
                output.release();
            }
        }
        // input is auto-released by SimpleChannelInboundHandler after the callback.
    }
}
~~~

This handler illustrates ownership, not the most efficient way to write an echo. For a pure echo, you can avoid copying by forwarding the inbound buffer itself with an appropriate **`retain()`**; however, you must carefully account for base-class auto-release and outbound writes. In real protocol responses, applications often encode new headers or payloads, so choosing copy vs. zero-copy depends on business logic.

In the example, once `writeAndFlush` is called and returns normally, the handler must not immediately release `output`: socket writes are asynchronous. Netty completes or fails the write request and releases the buffer according to the pipeline/outbound lifecycle. Handle `ChannelFuture` failures and close the channel when needed; avoid retaining an extra buffer reference just for logging.

### 5.2. Slice, Duplicate, and Retained Views

Operations like **`slice()`** and **`duplicate()`** create views sharing memory with the original buffer without incrementing the reference count. They are often useful for decoding frames without copying data, but require lifecycle management:

~~~java
// Assume input is still owned by the current handler.
int payloadLength = input.readableBytes();
ByteBuf payload = input.readRetainedSlice(payloadLength);

// payload holds a reference keeping backing memory alive after input is released.
// When passing payload to the next handler, ownership transfers down the pipeline.
ctx.fireChannelRead(payload);
~~~

If you only call **`readSlice()`** and keep the view after `input` is released, the program may access memory already returned to the pool. Conversely, using **`retainedSlice()`** and forgetting to release it causes a leak. Document ownership contracts clearly across handlers, encoders, decoders, and callbacks.

**CompositeByteBuf** can join multiple components without copying full payloads, though it carries component management overhead, can increase the number of live memory regions, and changes I/O characteristics. Use it only when copy cost has been measured as significant; remember to release the composite and components per the API's ownership contract.

## 6. Reducing Object Allocations and Data Copies

Performance tuning must start from profiling evidence, not the assumption that every new object is bad. The JVM allocates short-lived objects very quickly; the goal is to eliminate allocations that represent a large share of overhead and increase GC or latency.

### 6.1. Avoid Multi-Step Conversion Chains

Inefficient path:

~~~text
ByteBuf -> byte[] -> String -> JSON/DTO -> String -> byte[] -> ByteBuf
~~~

Better path when the protocol permits:

~~~text
ByteBuf -> frame view -> required parser -> encode directly into ByteBuf
~~~

For example, when copying binary payloads between two `ByteBuf`s:

~~~java
int count = source.readableBytes();
destination.writeBytes(source, source.readerIndex(), count);
~~~

This avoids allocating a temporary `byte[]`. However, it is still a **data copy** from source to destination, not zero-copy. When payload mutation is unnecessary and lifetimes allow, a retained view or composite can avoid copying; weigh the benefit against complexity and reference counting.

### 6.2. Optimize Based on Actual Hot Paths

Practical examples once confirmed by profiling:

- **Codecs:** let **`ByteToMessageDecoder`** and suitable decoders handle TCP fragmentation; avoid allocating a full `byte[]` on every `channelRead` unnecessarily.
- **Strings and charsets:** do not call `ByteBuf.toString(charset)` just to inspect a few binary fields; parse small fields directly or decode once.
- **Logging:** avoid hex dumps, long `String` formatting, or serializing entire messages at high log levels on the hot path. Guard log level checks before expensive formatting.
- **Buffers:** reuse allocators and read-only content with clear ownership contracts; never share a mutable `ByteBuf` across `Channel`s.
- **Handlers:** stateless handlers can be considered for `@Sharable` when genuinely thread-safe. Stateful per-connection handlers must be instantiated per channel or given isolated state; never share blindly just to save allocations.
- **Tasks/Futures:** minimize redundant callback chains or unnecessary executor hops; equally, avoid doing computation or blocking on the EventLoop just to save one `Future`.
- **Buffer growth:** estimate bounded message sizes on initial allocation to prevent repeated resizing. Never allocate huge buffers directly from an untrusted client-supplied length field.

When parsers must create domain objects, keeping models clear and well-tested is often more important than saving a few small objects. Prioritize optimizations backed by data that do not complicate resource safety.

## 7. When Does GC Rise and Why Might Increasing the Pool Not Help?

GC pressure typically arises from **heap allocation rate**, surviving objects per cycle, and reference retention patterns:

1. **High allocation rate:** every message creates multiple `String`s, arrays, DTOs, or log events; young GC runs frequently.
2. **Longer-lived objects:** `Future`s, queues, lambdas, or caches hold payloads and metadata across multiple GC cycles; objects get promoted.
3. **Missing backpressure:** outbound queues or task queues grow, holding buffers/direct memory along with Java wrappers on the heap.
4. **Reference leaks:** a `ByteBuf` is no longer reachable in business paths, yet `refCnt` remains > 0, preventing the pool from reusing that memory.
5. **Native/direct memory pressure:** heap may stay flat while RSS or direct memory climbs due to pools, long-held buffers, or other native components.

Therefore:

- Reducing **GC pauses** may come from shrinking object chains, bounding queues, or shortening lifetimes—not necessarily from enlarging pools.
- Reducing **direct memory** may come from fixing leaks, limiting queued connections, and tuning pool/cache sizes; GC logs alone will not show the cause.
- Increasing **Xmx** may merely delay GC or leave less room for off-heap memory; account for the entire process/container memory budget.

A simple mental model for pending outbound data:

~~~text
Pending outbound memory ≈
    total bytes unsent/uncompleted across all Channels
  + overhead of buffers and associated metadata
  + allocator-retained regions kept for reuse.
~~~

Do not take this formula as exact RSS: allocator pools, kernel buffers, TLS buffers, thread stacks, and other native libraries also contribute to actual memory usage.

### 7.1. Backpressure Protects Both the Pool and GC

Netty exposes **`Channel.isWritable()`**, the **`channelWritabilityChanged()`** event, and **`WriteBufferWaterMark`** to indicate pending outbound volume per channel. If a producer keeps sending without limit to a slow-reading peer, no pool can "save" the application from memory growth.

Common strategies:

- Pause or throttle data production when a channel becomes unwritable.
- Bound concurrent requests/payloads per connection and globally.
- Resume production only when the channel becomes writable again and queues have drained.
- Use `autoRead` or protocol-appropriate inbound throttling; avoid disabling reads indefinitely in ways that deadlock required progress.
- Enforce frame and message size limits so clients cannot force huge buffer allocations.

Do not treat **`isWritable()`** as proof that all data has crossed the network or been processed by the remote peer; it is an internal backpressure signal tied to the write buffer.

## 8. Configuring the Allocator and Measuring with Netty Metrics

For a TCP server using Netty 4.1, you can configure the allocator for child channels with **`ChannelOption.ALLOCATOR`**. Below is an illustrative snippet applied during `ServerBootstrap` setup:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import io.netty.channel.ChannelOption;

public final class AllocatorConfiguration {
    private static final PooledByteBufAllocator POOL =
            PooledByteBufAllocator.DEFAULT;

    public static void configureChildChannels(ServerBootstrap bootstrap) {
        bootstrap.childOption(ChannelOption.ALLOCATOR, POOL);
    }

    public static void printSnapshot() {
        PooledByteBufAllocatorMetric m = POOL.metric();
        System.out.printf(
                "directBytes=%d heapBytes=%d directArenas=%d " +
                "heapArenas=%d threadCaches=%d%n",
                m.usedDirectMemory(),
                m.usedHeapMemory(),
                m.numDirectArenas(),
                m.numHeapArenas(),
                m.numThreadLocalCaches());
    }
}
~~~

In a real application, export metrics periodically rather than printing directly on the EventLoop. Some APIs/metrics depend on the Netty version; check the documentation for your exact version and verify that polling metrics at high frequency adds negligible overhead.

`PooledByteBufAllocator` numbers reflect the state of **this allocator's own pool**. They do not capture all JVM allocations, native libraries, other JDK direct buffers, or socket buffers. The allocator's "used" value does not necessarily equal "application payload bytes still needed"; correlate with RSS, heap, and real traffic before concluding.

### 8.1. Knobs Worth Considering

| Parameter / Decision | Possible Effect | Signals to Inspect First |
|---|---|---|
| Pooled vs. unpooled allocator | Reduces continuous allocation cost but increases retained memory | High allocation rate, alloc/free consuming CPU |
| Heap vs. direct `ByteBuf` | Changes access cost, copying, and off-heap footprint | Actual I/O profile, serializers, TLS, and array-based APIs |
| Number of heap/direct arenas | Affects contention, pool footprint, and fragmentation | Contention/alloc latency, RSS, EventLoop thread count |
| Thread-local caches | Can lower contention on recurring threads; increases retention | Many threads, bursty workloads, post-load memory footprint |
| Buffer / frame sizing | Reduces reallocations or avoids over-reservation | Message size distribution, outliers, oversized errors |
| `WriteBufferWaterMark` and queue caps | Controls pending data for slow clients | Outbound queue, writability state, p99 latency |
| EventLoop and extra worker counts | Affects scheduling, cache locality, and thread overhead | CPU utilization, event-loop lag, task queues |

Netty exposes allocator configuration properties (such as the **`io.netty.allocator.*`** family), though names, defaults, evaluation timing, and semantics can differ across versions. Change one variable purposefully, apply it at bootstrap if read during initialization, and verify with metrics and load tests. Do not pick arbitrarily larger values assuming more arenas or caches are always better.

## 9. How to Measure and Diagnose Root Causes

Place metrics side by side over time; a single metric easily misleads.

| Group | Metrics to Observe | Helps Answer |
|---|---|---|
| Performance | Requests/second, bytes/second, p50/p95/p99 latency, error rate | Is the application actually faster and more stable? |
| Heap & GC | Heap occupancy, allocation bytes/sec, GC count/pause time, object allocation profile | Are too many objects created or retained too long? |
| Native / direct | Process RSS, direct memory usage, allocator metrics, Native Memory Tracking if available | Is off-heap memory growing from the pool or elsewhere? |
| Netty runtime | EventLoop lag, pending tasks, Channel writability, pending outbound bytes | Where is the bottleneck, and are queues growing? |
| Connections | Channel count, TLS connections, frame sizes, read/write throughput | Is memory usage proportional to connections/load? |
| Correctness | Leak detector, `IllegalReferenceCountException`, decoder errors, and timeouts | Did optimizations break ownership or protocol semantics? |

Example diagnostic patterns:

**Scenario A — Throughput drops, young GC increases, direct memory is stable.** Check an allocation flame graph or JFR first. The culprit may be log formatting, `String` parsing, or temporary DTO lists. Enlarging the direct memory pool is unlikely to fix this.

**Scenario B — Heap is relatively flat, but RSS climbs steadily with leak reports.** Inspect un-released retains, pending writes, and pool metrics. Distinguish active direct memory, retained pool regions, and other native memory. Audit reference-count lifecycles before resizing the heap.

**Scenario C — p99 spikes when a cohort of clients is very slow.** Watch pending outbound data and `channelWritabilityChanged`. If queues grow and memory balloons, apply backpressure and data limits rather than tuning the allocator alone.

**Scenario D — Pool holds high memory even after load drops.** This can be legitimate cache/chunk retention or a leak. Inspect metrics, observe steady-state idle behavior, and cross-check with the leak detector; do not label something a "leak" from a single RSS snapshot.

## 10. Leak Testing and Performance Benchmarking

### 10.1. Testing for Leaks with the Right Tool

Netty includes **`ResourceLeakDetector`** to help catch buffers allocated without proper lifecycle release. You can raise leak detection in test environments:

~~~java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
// Enable this level only for controlled testing;
// run performance benchmarks with an appropriate observation setting.
~~~

`PARANOID` carries high overhead and should not be left enabled casually during throughput measurements. Lower sampling levels may miss leaks in short runs. A leak detector does not replace auditing `retain`/`release` contracts, especially along error paths and `Future` cancellations.

With **`EmbeddedChannel`**, you can test decoders/handlers without real sockets. At the end of a test, call **`finishAndReleaseAll()`** to release inbound/outbound messages remaining in the channel. This cleans up test resources, but does not prove references held externally by application code were freed; ownership tests and leak detection remain necessary.

### 10.2. Benchmarks Must Be Fair

An evaluation methodology for changes:

1. **Establish a baseline:** identical Java version, Netty version, GC settings, EventLoop count, CPU, network, and message sizes.
2. **Keep workloads representative:** small/large messages, binary/text, short/long-lived connections, burst rates, and slow-reading peers.
3. **Warm up:** warm JIT, TLS, allocator pools, and codecs before capturing comparison data.
4. **Measure the same metric suite:** throughput, p99, heap allocation rate, GC pauses, RSS, direct pool, errors/leaks.
5. **Change one variable per run:** e.g., replace an intermediate `byte[]` with direct `ByteBuf` writes, or adjust a pool setting. Each change needs a hypothesis and success criteria.
6. **Run long enough:** cover ramp-up, steady load, and ramp-down to observe how memory is retained; repeat runs to rule out noise.
7. **Verify correctness:** no corrupted frames, no unbounded `refCnt` growth, no memory limit violations, and no lost backpressure signals.

Isolated allocation microbenchmarks are useful for spotting hotspots, but production decisions must also rely on end-to-end benchmarks with sockets, TLS, codecs, and realistic load.

## 11. Hands-On Exercise

**Context:** A Netty TCP gateway receives binary frames, inspects headers, and forwards payloads to a backend. As traffic increases, p99 degrades and GC runs more often. The gateway currently allocates `byte[]` and `String`s for every frame and allocates a new `ByteBuf` for each response; some slow-reading clients cause pending writes to accumulate.

Requirements:

1. Build a baseline: record frame sizes, Channel count, requests/sec, p99, allocation rate, GC pauses, pool metrics, and outbound backlog.
2. Audit the pipeline: identify `ByteBuf` → `byte[]` → `ByteBuf` copy steps that can be eliminated via `ByteBuf` APIs or retained views; never keep a view after its parent buffer is released.
3. Diagram ownership for an inbound frame, an outbound `ByteBuf`, and error, timeout, and `channelInactive` paths.
4. Use `ctx.alloc()` consistently; compare pooled/default against an alternative allocator in an equivalent-condition benchmark.
5. Add payload size limits and a mechanism to pause/throttle producers when a `Channel` becomes unwritable.
6. Run leak tests covering malformed decoding, write failures, and unexpected channel closures.
7. Compare before and after, accepting changes only when improvements are measured without introducing data corruption or uncontrolled memory retention.

### Self-Assessment Questions

1. Why can a pooled direct `ByteBuf` still involve GC even though its data region sits off-heap?
2. What is the difference between reducing `ByteBuf` allocations and reducing temporary Java objects?
3. Why can a buffer with `refCnt > 0` push RSS up even when no requests are actively running?
4. When can `readSlice()` cause bugs and `retainedSlice()` cause leaks?
5. Why should you measure p99, pending write bytes, and RSS alongside GC pauses when tuning the allocator?
6. When memory remains held in the pool after peak hours, how do you distinguish legitimate reuse caching from a lifecycle bug?

## 12. Conclusion

Netty memory performance comes from **sensible allocation, strict ownership control, and bounding retained data**. `PooledByteBufAllocator` helps reuse memory regions, but you still must understand heap vs. direct memory, close `retain`/`release` lifecycles, avoid redundant objects/copies, and enforce backpressure. Keep optimizations only when benchmarks demonstrate throughput or latency gains while GC, memory footprint, and pipeline correctness remain under control.
