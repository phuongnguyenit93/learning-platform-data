# OutOfDirectMemoryError and Off-Heap Memory Pressure

In Netty applications, network data is typically stored in `ByteBuf`. When the allocator allocates direct memory, that data region resides outside the Java heap. Consequently, an application can still have ample free heap space yet encounter `OutOfDirectMemoryError` or direct buffer allocation failures. This incident typically occurs when memory is held longer than expected, a code branch forgets to release a `ByteBuf`, outbound queues grow rapidly, or direct memory limits do not fit actual load.

This lesson belongs to the **Troubleshooting** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module covers building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; it also builds proficiency in managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The content focuses on recognizing off-heap memory pressure, collecting evidence, and selecting remediations based on root cause.

## Objectives

After this lesson, you can:

- Distinguish Java heap, direct memory, and other native memory regions of a process.
- Explain why Netty uses direct `ByteBuf`, why allocator pools may retain memory for reuse, and why high memory metrics alone are insufficient to conclude a memory leak.
- Categorize common causes: missing `release()`, holding references too long, unbounded queues, large payloads, burst load, and misconfigured limits.
- Collect metrics from Netty's allocator, `BufferPoolMXBean`, the JVM, and the OS to locate where memory grows.
- Properly fix `ByteBuf` lifecycles, bound incoming data, apply backpressure, and budget memory while accounting for container limits.

## 1. Where Does Direct Memory Reside?

The Java heap holds Java objects and is managed by the garbage collector. Direct buffers keep their backing data outside the heap; the `ByteBuffer` or `ByteBuf` object representing that region still has metadata and wrapper objects on the heap. Even when the heap has free space, the process can exhaust direct memory because these two budgets are separate.

Netty provides `ByteBuf` for applications working with binary data. A `ByteBuf` can be heap-backed or direct-memory-backed. Direct buffers are generally useful for I/O because they can avoid extra copies between JVM memory and native memory used by the transport. Exact benefits depend on the JDK, OS, transport, and data path; direct memory does not automatically make every operation faster.

Do not equate direct memory with all native memory. A JVM process also uses native memory for metaspace, code cache, thread stacks, native libraries, internal JVM structures, and other components. A process can face native memory pressure even when direct buffers have not hit their limit.

### Related Limits

`-XX:MaxDirectMemorySize` sets a cap on the amount of direct buffer memory managed by the JVM under JDK rules. For example:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

Check the actual effective value on the running JVM. When not explicitly configured, the default depends on the JVM implementation and version; do not infer the limit solely from `-Xmx` while ignoring JVM flags and allocator behavior.

Netty uses different direct buffer allocation paths depending on version, JDK, and configuration. Some paths rely on JDK management mechanisms; some versions or settings can allocate direct memory bypassing standard cleaners and track budgets through Netty's internal utilities. Therefore, error messages, Netty metrics, and `BufferPoolMXBean` metrics may not match identically. During investigation, record the Netty/JDK versions and actual allocator type.

### Recognizing Error Messages

| Symptom | Meaning to inspect |
|---|---|
| `io.netty.util.internal.OutOfDirectMemoryError` | Netty cannot allocate direct memory within the limit enforced by Netty's allocation path. Check allocator, used capacity, and retained `ByteBuf`s. |
| `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory` | The JDK refused direct buffer allocation under the JVM's direct memory budget. Check `MaxDirectMemorySize`, buffer pool metrics, and buffer lifecycles. |
| `OutOfMemoryError: Java heap space` | Heap is exhausted; may relate to wrappers, queues, or on-heap data copies. This is a different budget from direct memory. |
| `unable to create native thread` or process killed by OS/container | May reflect native memory pressure, thread limits, or OS/container memory limits. Do not attempt to fix this by merely raising direct memory. |

Error names and messages can vary across JDK/Netty versions. Save the full stack trace and the first error line to identify which component rejected the allocation.

## 2. Netty Allocator and Memory Lifecycle

### Pooling Does Not Mean a Leak

`PooledByteBufAllocator` reuses memory regions to reduce repeated allocation and deallocation overhead. The allocator organizes memory into arenas, chunks, and smaller sub-units to serve different buffer sizes. When a `ByteBuf` is released, the memory can return to the pool for reuse rather than being immediately returned to the OS.

As a result, memory held by the allocator may stay elevated after a load burst ends. That can be normal pooling behavior. Distinguish:

- **Memory allocated/held by the pool:** regions owned by the allocator to serve future allocations.
- **Memory currently used by live buffers:** `ByteBuf`s not yet released or holding valid references.
- **Process resident memory:** actual memory pages resident in RAM as measured by the OS.

These three quantities need not be equal. A single chart is not enough to conclude a leak exists. Observe trends over multiple load cycles and correlate with active buffer counts, queues, traffic volume, and connection close times.

### Reference Counting Governs Release Timing

Many Netty `ByteBuf` implementations implement `ReferenceCounted`. When a buffer is created, its reference count typically starts at one. `retain()` increments the reference count; `release()` decrements it. When the count reaches zero, Netty can return the region to the allocator or free it under its corresponding mechanism.

Practical rules:

1. Identify which handler or component owns the message at every point in the pipeline.
2. A component that consumes a message must release it once for each ownership stake it holds.
3. If forwarding a message to the next handler with `ctx.fireChannelRead(msg)`, ownership is transferred; the current handler must not release the message after forwarding.
4. If keeping a message for asynchronous processing after the current callback ends, acquire an extra reference via `retain()` or create an appropriate retained view, then `release()` when the work finishes.
5. If creating a new buffer and passing it to the outbound pipeline via `write()` or `writeAndFlush()`, the pipeline takes ownership of the message. Do not release that buffer again as if you still owned it.

`SimpleChannelInboundHandler` automatically releases accepted messages after `channelRead0()` finishes by default. If you must keep or transfer the message beyond the callback's lifecycle, increment the reference count before the callback exits. With `ChannelInboundHandlerAdapter`, the handler normally manages releasing if it consumes the message.

Example: a handler completely consumes a `ByteBuf` and does not forward it down the pipeline:

~~~java
public final class InspectHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ByteBuf in = (ByteBuf) msg;
            inspect(in);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf in) {
        // Read data within readerIndex()/writerIndex() bounds.
    }
}
~~~

This example is appropriate only when the handler genuinely consumes the message. If the handler must pass the message intact to the next step, forward it and let the receiving handler manage its lifecycle:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg); // Transfer ownership to the next handler.
}
~~~

When you need to retain a slice of the original buffer past the callback, use a retained view:

~~~java
ByteBuf part = in.retainedSlice(offset, length);
submitForAsyncProcessing(part); // Receiver must release when done.
~~~

Regular `slice()` and `duplicate()` create views sharing memory without incrementing the reference count. If a view outlives the original buffer, use the retained variant or call `retain()` properly. Maintain an explicit contract on which component releases the view.

## 3. Common Causes

### 3.1. Missing Release or Mishandled References

This is the group to inspect early when memory grows steadily over time. Bugs often hide in custom handlers, error branches, async callbacks, custom decoders, or copy/retained-slice logic.

Common anti-patterns:

- A handler consumes a `ByteBuf` without calling `release()`.
- Calling `retain()` to pass a buffer to an executor, then forgetting to release on either the success or failure branch.
- Creating a `retainedSlice()` for a task, where the task gets cancelled or evicted from a queue without releasing.
- Releasing a message after already forwarding it to another handler, causing `IllegalReferenceCountException` downstream.
- Using `SimpleChannelInboundHandler` while keeping a message past the callback without calling `retain()`; this can surface as a buffer released before the async task reads it.

A leak does not necessarily increase heap proportionally. The wrapper object can be tiny while the direct memory region is far larger.

### 3.2. Queues Holding Buffers Longer Than Release Rate

An application can manage reference counts accurately yet still run out of direct memory if it receives data faster than it processes it. For instance, each message is placed into a queue awaiting database writes or an external service call. If the queue is unbounded, each entry can keep a `ByteBuf` alive for a long time.

Similar situations occur when:

- Blocking tasks are submitted to an unbounded executor while the EventLoop keeps reading data.
- Slow outbound connections cause pending write bytes to pile up.
- A slow downstream service accumulates in-flight requests awaiting responses.
- The application stores raw payloads in caches or retry queues instead of bounded, appropriately sized data.

In this category, arbitrarily adding `release()` calls can trigger use-after-release bugs. Instead, bound pending work, design backpressure, and release only when ownership truly ends.

### 3.3. Large Payloads or Unbounded Incoming Data

A single connection can demand huge buffers if the protocol permits unbounded frames or the decoder waits indefinitely for data. Areas to review:

- Frame size limits in decoders.
- Content size limits in `HttpObjectAggregator` or similar aggregators.
- Handling of `Content-Length` and data fragmented across multiple reads.
- Protections against clients sending slow headers/bodies or never completing a frame.
- Concurrent connection counts and maximum buffered data per connection.

Limiting a single message is insufficient if the number of concurrent messages is unbounded. Calculate budgets based on both maximum size and concurrency.

### 3.4. Burst Load and Insufficient Direct Memory Budget

A configuration can pass small tests yet fail when connection counts, message sizes, or concurrent tasks grow. If metrics show buffers are released properly and memory settles back down after load, the current budget may simply be insufficient for legitimate traffic.

Even then, do not raise `MaxDirectMemorySize` blindly upon seeing an error. First determine:

- Whether direct memory is being allocated by the JDK or Netty's allocation path.
- Active limits and remaining process/container memory headroom.
- Peak usage under expected load, including bursts and periods of slow downstream dependencies.
- Memory reserved for heap, metaspace, thread stacks, code cache, and native libraries.

Increasing direct memory inside a container with low RAM limits can push total RSS over the limit and get the process killed by the OS.

### 3.5. Multiple Native Memory Sources Causing Combined Pressure

Netty is not the only component using native memory. TLS providers, compression libraries, database drivers, JNI libraries, and other subsystems can allocate their own native memory. If direct buffer metrics remain flat while RSS keeps climbing, widen the investigation to these sources and container memory limits.

## 4. Evidence-Based Diagnostic Procedure

### Step 1: Capture Context and Stack Trace

Collect at the time of failure:

- Full stack trace and the failed allocation message.
- JDK, Netty, transport, and allocator versions in use.
- JVM flags related to heap/direct memory, container RAM limits, and process memory usage.
- Active connection counts, receive/send rates, message sizes, in-flight requests, and queue depths.
- Recent deployments, configuration changes, or traffic pattern shifts.

The stack trace helps distinguish failures during Netty allocator allocation from JDK direct `ByteBuffer` creation. This is key to picking the right metric source next.

### Step 2: Observe Netty Allocator

With `PooledByteBufAllocator`, read its metrics to track memory held by the allocator. For example:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();
~~~

Export these values periodically to your metrics system tagged by instance. Metric names/APIs may differ if the application uses a different allocator or Netty version. Some allocators do not expose equivalent metrics; unavailable values must not be interpreted as zero.

`usedDirectMemory()` reflects memory the allocator reports as used/retained per its implementation. It is not an exact measure of live payload bytes across all active messages. Combine it with pending bytes, in-flight message counts, and OS metrics.

### Step 3: Read JDK Direct Buffer Metrics

The JDK exposes `BufferPoolMXBean` to observe buffer pools, typically including pools named `direct` and `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    if ("direct".equals(pool.getName())) {
        long count = pool.getCount();
        long capacity = pool.getTotalCapacity();
        long memoryUsed = pool.getMemoryUsed();
        // Export count, capacity, and memoryUsed as metrics.
    }
}
~~~

`getTotalCapacity()` is the total capacity of buffers in the pool; `getMemoryUsed()` is an estimate of memory used for the pool. They need not be equal. Values may be unavailable depending on implementation. Notably, these metrics may exclude regions Netty allocates via no-cleaner mechanisms. Therefore, never rely on `BufferPoolMXBean` alone to conclude Netty is not holding direct memory.

### Step 4: Check JVM Configuration and Native Memory

On hosts where you have process access, verify settings with:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

If Native Memory Tracking (NMT) was enabled at JVM startup, inspect the summary:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT must be enabled upfront, e.g. with `-XX:NativeMemoryTracking=summary` or `detail`, and incurs tracking overhead. NMT helps break down many JVM native memory categories but does not precisely track all native allocations from third-party libraries. You cannot enable NMT after an incident has already occurred to retroactively inspect earlier allocations.

Simultaneously monitor RSS/working set and container memory limits. Compare the full picture: committed/used heap, direct memory, metaspace, thread count, native memory, and OS headroom. If total RSS approaches the container limit while direct metrics stay low, look for additional native memory consumers.

### Step 5: Enable Leak Detection Under Control

Netty provides `ResourceLeakDetector` to detect cases where a `ByteBuf` is garbage-collected without being properly released. You can raise the check level via a startup system property:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Common levels are `DISABLED`, `SIMPLE`, `ADVANCED`, and `PARANOID`. Higher levels increase detection likelihood at the cost of higher CPU and tracking metadata overhead. Use `ADVANCED` or `PARANOID` in reproduction environments or controlled diagnostic windows; avoid running heavy levels permanently under high production load without evaluating overhead.

Leak detector can report recent access sites near where a buffer leaked, though it does not always pinpoint the exact missing `release()`. It also does not replace checking queues holding valid buffer references. Seeing no warnings does not conclusively prove the application has no lifecycle bugs.

### Step 6: Correlate Trends Against Load

Observe these time series together:

- Allocator `usedDirectMemory` and JDK direct buffer pool metrics.
- Heap used, GC pauses, and heap allocation rates.
- Connection counts, in-flight requests, executor task counts, and queue depths.
- Pending outbound bytes, channel writable state, and write completion rates.
- RSS/working set, container limits, and thread counts.

Ways to interpret signals:

| Observation | Investigation direction |
|---|---|
| Direct memory climbs across multiple load cycles and does not drop after work finishes | Check leaks, retained buffers, abandoned callbacks, and queues holding references. |
| Direct memory rises alongside pending write bytes, then drops when downstream recovers | Backlog pressure; needs backpressure and queue limits. |
| Allocator metric stays high yet flat after a burst, traffic subsided, and no abnormal live buffers remain | Pool may be retaining chunks for reuse; continue observing over multiple cycles instead of assuming a leak. |
| Direct metrics are flat yet RSS grows | Check other native memory, thread stacks, TLS/compression/JNI, and container limits. |
| Failure appears only when a huge frame or many concurrent frames arrive | Check frame limits, concurrent request caps, and per-connection memory budgets. |

## 5. Remediation by Root Cause

### Fixing Ownership and Reference Counting

For every processing branch, document who owns the message before and after the call. When transferring a message, transfer ownership exactly once. When holding a message across a callback or executor boundary, increment the reference count before the callback ends and release in the receiving task's `finally` block.

Example passing a retained buffer to an executor:

~~~java
ByteBuf retained = input.retainedDuplicate();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
~~~

This snippet assumes `input` remains owned by the current handler and the executor takes ownership of `retained` upon successful submission. If the executor can cancel queued tasks, the cancellation policy must release unprocessed buffers. Avoid having both sides release the same reference.

If a task cannot be enqueued, handle the rejection path immediately. A bounded queue that forgets to release evicted or rejected elements can still leak.

### Applying Backpressure for Outbound Traffic

When a channel writes slowly, `ChannelOutboundBuffer` can accumulate many messages. Configuring `WriteBufferWaterMark` sets low/high thresholds for writable state:

~~~java
WriteBufferWaterMark waterMark = new WriteBufferWaterMark(
    32 * 1024,  // low watermark
    64 * 1024   // high watermark
);

bootstrap.childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
~~~

These values are illustrative only; choose them based on message size, channel count, allocated RAM, and acceptable latency. When `channel.isWritable()` returns `false`, the application should throttle or pause generating more outbound data. When the channel becomes writable again, it can resume sending pending data from a bounded queue.

For inbound traffic, some designs pause reading using `ChannelConfig.setAutoRead(false)` and re-enable it once downstream clears backlog. Design clear resume conditions, handle timeouts, and ensure a channel cannot stay paused indefinitely. The strongest backpressure propagates signals back to the load source when protocol and architecture allow.

Never solve backlogs merely by raising watermarks or queue sizes. Doing so usually turns slow-write errors into higher memory consumption.

### Bounding Frames and Concurrency

Enforce message size limits right at the decoder/aggregator, reject oversized frames, and close connections if the protocol demands it. For instance, with length-field decoders, pass a finite `maxFrameLength` to `LengthFieldBasedFrameDecoder`. Never trust client-declared sizes without bounds and validity checks.

Beyond single-frame limits, set overall bounds on:

- Concurrent requests per channel.
- Pending tasks in executors.
- Total payload bytes held in queues.
- Concurrent connections and sessions transferring large payloads.
- Maximum duration a message is allowed to remain unprocessed.

Byte-based limits are usually far more meaningful than item-count limits when message sizes vary widely.

### Adjusting the Direct Memory Budget

Only increase `-XX:MaxDirectMemorySize` after ruling out leaks and uncontrolled backlogs, and with measurements of legitimate load. Estimate budgets based on concurrent channels, in-flight messages, buffer sizes, pending outbound data, allocator pooling, and other native memory areas.

Example configuration:

~~~text
-Xmx2g
-XX:MaxDirectMemorySize=512m
~~~

This is not a universal recommendation. The total budget must fit within actual RAM limits after accounting for heap, direct memory, metaspace, code cache, thread stacks, TLS/native libraries, and OS overhead. In containers, verify memory limits and actual RSS; raising direct memory without raising the container budget can trigger an OOM-kill.

Limit changes should be paired with representative load tests monitoring peak usage, buffer retention duration, RSS, latency, and error rates. Never rely on `System.gc()` as a routine mitigation: it does not fix reference counting bugs, does not clear backlogs, and can induce pauses.

## 6. Prevention in Design and Testing

### Designing Explicit Ownership

In every handler, clearly state one of these behaviors: consumes message, forwards message, creates new message, or retains message for async work. Avoid ambiguous APIs where callers do not know who must free a buffer. For methods accepting `ByteBuf`, document clearly whether the method only reads, retains a reference, or takes ownership.

Prefer lifecycle-managed constructs when appropriate while still understanding Netty semantics. `try/finally` works well when a handler consumes messages itself; `SimpleChannelInboundHandler` works well when callbacks have synchronous lifecycles. Never rely on garbage collection to free `ByteBuf`s on time.

### Testing Reference Counts

`EmbeddedChannel` lets you test handlers without opening real sockets. Tests should cover success paths, decode failures, processing exceptions, executor task rejections, and channel closure while messages remain pending.

Example test skeleton:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(new MyInboundHandler());
ByteBuf input = Unpooled.directBuffer().writeInt(42);

channel.writeInbound(input);

// Assert business results and reference count state per
// the handler's ownership contract.
channel.finishAndReleaseAll();
~~~

Do not assert that every handler must leave `input.refCnt()` at a single fixed number after `writeInbound`; the expected value depends on whether the handler consumes, forwards, or retains the buffer. Write assertions matching the specific handler's contract. `finishAndReleaseAll()` cleans up remaining messages inside `EmbeddedChannel` when the test ends.

### Load Testing and Operational Monitoring

Load tests should include both steady load and bursts, small and large payloads, slow downstreams, mid-flight client disconnects, outbound write congestion, and executor task rejections. After load stops, monitor whether allocator memory settles at the expected pool level or continues climbing across cycles.

Recommended metrics:

- Netty allocator: held direct/heap memory, arena counts, or pool metrics if exposed by the allocator.
- JVM: heap, GC, direct buffer pools, thread counts, and native memory when NMT is available.
- Netty channels: writable state, pending outbound bytes, and connection counts.
- Application: queue depth/queued bytes, in-flight requests, frame sizes, and processing durations.
- OS/container: RSS/working set, memory limits, and OOM-kill counts.

Set alerts based on trends and service budgets. Alerting solely on a static allocator threshold can trigger false positives because pools retain memory after bursts. Combine thresholds with growth rate, sustained duration, RSS, and backlog metrics.

## 7. Illustrative Scenario

A Netty gateway receives messages from many clients, decodes them into `ByteBuf`s, and dispatches processing tasks to an executor. After traffic increases, direct memory rises steadily and eventually triggers `OutOfDirectMemoryError`. Plenty of heap space remains.

The operations team gathers the following data:

1. `PooledByteBufAllocatorMetric.usedDirectMemory()` increases alongside the number of queued tasks in the executor.
2. The JDK direct buffer pool grows less than the allocator metric, so JMX alone cannot measure all memory held by Netty.
3. The executor queue has no byte-based limit; every task holds a retained view of a message.
4. When a downstream slows down, wait times grow and buffers stay retained longer. The leak detector reports no clear leak because references are still validly held.

The root cause is an unbounded backlog. The engineering team sets a cap on pending bytes, handles executor task rejections, and releases retained views on both completion and eviction branches. They also add read throttling or request rejection when backlogs cross thresholds, along with frame size limits.

After fixing, they retest with slow downstreams and traffic bursts. Queued bytes hit the cap and stabilize; pressured channels are throttled; direct memory no longer grows unboundedly and returns to a stable pool level once load subsides. In this scenario, raising `MaxDirectMemorySize` would only delay failure and increase container OOM-kill risk.

## 8. Incident Runbook

When an incident occurs, follow these steps in order:

1. Save the full stack trace; determine whether the failure came from Netty's allocator or JDK direct buffers.
2. Record JDK/Netty versions, allocator, `MaxDirectMemorySize`, heap limit, and container memory limit.
3. Capture contemporaneous allocator metrics, JDK buffer pools, RSS, queue depth, pending outbound bytes, connection counts, and in-flight requests.
4. Identify the trend: monotonic climb, growth tracking backlog, burst spike, or RSS rising while direct metrics stay flat.
5. Enable leak detection at an appropriate level in a reproducible environment; audit `retain()`, `release()`, retained slices, async callbacks, and exception/cancellation branches.
6. Bound queues/frames/concurrency and add backpressure if data shows buffers are held due to backlogs.
7. Tune direct memory limits only after calculating the whole-process budget and running representative load tests.
8. After deploying the fix, observe at least one high-load cycle and cool-down period to confirm memory stabilizes.

In an emergency mitigation, shed load, pause accepting new requests, or drop excess requests per service policy. Never force-release buffers still in use by other handlers; doing so turns memory pressure errors into use-after-free faults and corrupts processing flows.

## 9. Review Checklist

- [ ] Identified the exact error type and where the failed allocation originated.
- [ ] Checked effective direct memory limits, allocator config, and process/container RAM limits.
- [ ] Correlated Netty allocator metrics, JDK buffer pools, and RSS; understood the limitations of each source.
- [ ] Audited all `retain()`, `release()`, `retainedSlice()` calls and error/cancellation branches.
- [ ] Every queue holding `ByteBuf`s is bounded and has a release policy on rejection/cancellation.
- [ ] Bounded frame sizes, concurrent requests, and pending outbound data.
- [ ] Applied backpressure when channels are non-writable or downstreams are slow.
- [ ] Tested traffic bursts, slow downstreams, disconnects, and executor task rejections.
- [ ] Verified direct memory and RSS stabilize after load ends.

`OutOfDirectMemoryError` signals that an off-heap memory budget has been exhausted. Reliable diagnosis combines stack traces, allocator/JVM metrics, `ByteBuf` lifecycles, and pending work volume. When buffer ownership is explicit, queues are bounded, and backpressure works, Netty applications maintain stable direct memory usage even under fluctuating network load.
