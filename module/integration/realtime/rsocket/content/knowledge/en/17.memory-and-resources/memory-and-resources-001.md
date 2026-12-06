# Heap Memory, Direct Memory, and Netty ByteBuf

## Lesson Objectives

RSocket runs on reactive networking libraries such as Reactor Netty and Netty. Data can pass through several different memory regions before reaching the handler: transport-layer buffers, ByteBuf, RSocket payloads, deserialized Java objects, and application queues. Without understanding the ownership and lifecycle of these memory regions, an application may suffer heap growth, direct memory exhaustion, or ByteBuf leak errors even while the garbage collector is still running.

After this lesson, you will be able to:

- Distinguish between heap memory, direct memory, and memory managed by Netty's allocator.
- Understand the role of ByteBuf and the differences between heap/direct and pooled/unpooled.
- Manage reference counts using retain and release.
- Identify buffer ownership when passing through an asynchronous pipeline.
- Understand the memory cost when RSocket reassembles large payloads.
- Design payload, stream, queue, and concurrency limits to control memory usage.
- Detect and investigate memory leaks, direct memory exhaustion, and buffer release errors.

## Why Understand Multiple Memory Regions?

An RSocket request does not necessarily occupy only the memory size of the final Java object. While receiving data, the system may hold frames, fragments, reassembly buffers, payloads, deserialized objects, and data waiting to be processed.

For example, a payload has 8 MiB of serialized data. During processing, the receiver may need memory for fragments, the reassembled payload, copies made during decoding, and application objects. If multiple streams receive large payloads concurrently, total memory usage can rise rapidly.

Three important areas should be distinguished:

| Memory Region | Used For | Primary Management Mechanism |
|---|---|---|
| Java heap | Java objects, DTOs, Strings, collections, queues, and most application data | Garbage collector |
| Direct/native memory | Off-heap buffers, I/O buffers, and certain network memory regions | Buffer lifecycle, allocator, and runtime release mechanisms |
| Netty ByteBuf allocator | Heap or direct buffers allocated by Netty, which can be pooled for reuse | Reference counting and allocator |

Netty ByteBuf is not a third independent memory region completely separate from heap and direct memory. ByteBuf is a buffer management abstraction; the underlying data can reside on heap or direct memory. The allocator may allocate directly or obtain a pooled region.

## Heap Memory

The Java heap holds objects created in the application: DTOs, Strings, collections, wrappers, deserialized objects, and many request-management structures.

Example:

~~~java
byte[] data = new byte[1024 * 1024];
String message = new String(data);
List<Quote> quotes = new ArrayList<>();
~~~

These objects are managed by the garbage collector when they are no longer reachable from application roots. If a queue holds references to millions of objects, the GC cannot reclaim them even if the application no longer needs them functionally.

Common causes of heap growth in realtime applications:

- Keeping unbounded event history.
- Unbounded request or response queues.
- Caches without eviction or TTL.
- Buffering an entire file before processing.
- Retaining subscriptions or callbacks that prevent objects from being collected.
- Converting ByteBuf to byte[] or String repeatedly, creating large copies.

Heap exhaustion usually manifests as OutOfMemoryError: Java heap space or GC overhead limit exceeded. Inspect heap dumps, retained sizes, object histograms, and reference chains retaining objects.

## Direct Memory

Direct memory is off-heap memory used by direct buffers. Java provides ByteBuffer.allocateDirect() to create a direct ByteBuffer. Networking libraries often use direct buffers to reduce certain copies between the heap and native I/O.

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(64 * 1024);
direct.put(data);
direct.flip();
~~~

The ByteBuffer object still has a wrapper on the heap, but the main data region resides off-heap. Direct buffers are not reclaimed in the same way as a regular byte[]; release depends on the wrapper's lifecycle, the runtime, and internal cleaner mechanisms. The public ByteBuffer API does not provide a common release() method like Netty ByteBuf.

Direct memory can be exhausted even when the heap still has plenty of space. A common error is OutOfMemoryError: Direct buffer memory. Simply increasing -Xmx does not necessarily solve this error.

The JVM has the -XX:MaxDirectMemorySize option to set a limit for direct ByteBuffer memory. How Netty allocates and tracks native memory also depends on the Netty version, JVM, and allocator path. In operations, monitor both heap and direct/native memory instead of inferring direct memory usage solely from heap usage.

## Netty ByteBuf

Netty provides ByteBuf for efficient reading and writing of data. ByteBuf has a readerIndex and writerIndex, helping manage the region that has been read and the region available for further reading.

~~~java
ByteBuf buffer = PooledByteBufAllocator.DEFAULT.directBuffer(1024);
try {
    buffer.writeBytes(data);

    int readable = buffer.readableBytes();
    byte[] copy = new byte[readable];
    buffer.getBytes(buffer.readerIndex(), copy);

    process(copy);
} finally {
    buffer.release();
}
~~~

This example creates a direct ByteBuf from the pooled allocator, writes data, copies the readable portion into a byte[], and then releases the ByteBuf. In production code, only copy to byte[] when the application genuinely needs independent data; copying can increase CPU and heap costs.

### Heap ByteBuf vs. Direct ByteBuf

ByteBuf can store data on heap or direct memory:

| Type | Data Memory Region | Characteristics |
|---|---|---|
| Heap ByteBuf | Java heap | Can access the backing array when supported by the implementation; subject to GC |
| Direct ByteBuf | Direct/native memory | Suitable for certain I/O paths; requires reference count lifecycle management |

Direct is not always faster than heap for every operation. If an application continually converts direct buffers into byte[] for processing, the benefit of reducing copies may be lost. Measure against your actual workload.

### Pooled vs. Unpooled

Pooled/unpooled describes how the allocator manages memory regions, not whether they reside in heap or direct memory:

- **Pooled allocator:** reuses already allocated memory regions to reduce the cost of frequent allocation/deallocation.
- **Unpooled allocator:** allocates buffers without using the corresponding pooling mechanism.

Therefore, you can encounter heap pooled, direct pooled, heap unpooled, and direct unpooled depending on the allocator. When a ByteBuf is released, pooled memory may be returned to the pool for reuse rather than immediately returned to the operating system. Thus, the process's direct memory level may remain high even after buffers have been properly released.

A stable direct memory usage level is not necessarily a leak. What warrants investigation is an unrecoverable upward trend, the number of retained buffers, reference counts, and allocator metrics.

## Reference Counting: retain and release

Unlike ordinary Java objects, many Netty ByteBuf instances use reference counting. When a buffer is created, it has an initial reference count. Each time another component needs to keep the buffer longer than the current lifecycle, it can call retain to increment the reference count. When no longer in use, each ownership must be released exactly once.

Core rules:

1. The component that creates a buffer is responsible for releasing it if ownership is not transferred.
2. When transferring a buffer to another component under an ownership transfer contract, the sender must not continue releasing that same ownership.
3. When a buffer needs to be kept beyond the current callback or scope, it must be retained using the proper API.
4. Every retain requires a corresponding release.
5. Never release the same ownership twice.

If the reference count reaches 0, Netty may free the memory or return it to the allocator pool. Calling release too many times can cause an IllegalReferenceCountException or errors from accessing a freed buffer.

### Example of retaining when creating an independently-lived view

Methods like slice(), duplicate(), and their variants create views that can share the underlying memory. Regular views do not necessarily increment the reference count. If a view needs to outlive the original buffer, use the corresponding retained variant:

~~~java
ByteBuf source = allocator.buffer();
source.writeBytes(data);

ByteBuf view = source.retainedSlice(0, source.readableBytes());
try {
    process(view);
} finally {
    view.release();
}

source.release();
~~~

retainedSlice() increments the reference count so the view has its own ownership. Once processing finishes, release the view and release the source buffer according to each side's ownership.

Conversely, copy() creates an independent data region, which incurs allocation and copying costs but does not share content with the original buffer.

### Avoid releasing while another component is still using it

For example, a handler receives a ByteBuf and offloads processing to another scheduler. If the handler releases the buffer immediately after submitting the asynchronous task, the worker may read already-freed memory.

Retain before passing usage rights to the asynchronous task, then release in the task's completion branch. In many cases, a simpler approach is to decode or copy the required data before leaving the callback that receives the buffer.

## Buffer Ownership in the Netty Pipeline

In a Netty pipeline, ownership must be clear at each step. A handler can:

- Read the buffer and process it immediately within the callback.
- Forward the buffer to the next handler.
- Create a retained slice for asynchronous processing.
- Copy the required data into an application object.
- Release the buffer when not forwarding it.

For outbound writes, when a buffer is passed to the pipeline via write(), ownership is transferred according to Netty's contract. Do not continue releasing the same ownership after it has been successfully transferred. If the write operation throws a synchronous error before the pipeline takes ownership, the code still needs to release the created buffer.

For inbound handlers, check the base class type and processing contract. SimpleChannelInboundHandler typically auto-releases the accepted message after the callback; ChannelInboundHandlerAdapter does not automatically exhibit the same behavior. Do not copy a release pattern from one handler to another without checking ownership.

In a typical Spring RSocket application, handlers receive deserialized DTOs and do not need to manually release ByteBufs. Buffer management is usually handled by the transport and framework. When working directly with ByteBuf or reference-counted Payload, ownership responsibility moves to application code per the specific API.

## ByteBuf and Payload in RSocket

RSocket Java builds payloads on top of implementation buffers. A Payload contains Data and Metadata, and the transport/decoder determines how buffers are held and handed to the application layer.

With standard Spring usage:

~~~java
@MessageMapping("quotes.latest")
Mono<Quote> latest(QuoteRequest request) {
    return quoteService.findLatest(request.symbol());
}
~~~

The handler works with DTOs and Reactor types. There is no need to call ByteBuf.release() for these DTOs.

When using low-level RSocket APIs and receiving Payload directly, read the contract of the configured decoder. Some decode modes may copy the data, whereas zero-copy mode maintains a link to the ref-counted buffer. If using PayloadDecoder.ZERO_COPY, code must release the Payload at the appropriate time after reading completes; if holding data for an asynchronous task, retain or make a copy per the library version's contract.

Do not release a Payload while an asynchronous pipeline is still reading Data or Metadata. Nor should you defensively retain every Payload without a corresponding release plan.

## How Do Fragmentation and Reassembly Affect Memory?

RSocket can split a large payload into multiple frames for transmission. The receiver reassembles the fragments into a complete payload before delivering it to the handler. This reduces the size of each frame on the wire, but it does not eliminate the memory needed for the complete payload.

For example, a 12 MiB payload is split into multiple 64 KiB fragments. The receiver still has to hold enough data to reassemble the payload before the handler processes it. If multiple streams do this concurrently, memory usage can grow substantially.

A rough estimate:

~~~text
Concurrent reassembly memory
≈ number of payloads currently being reassembled × average payload size
~~~

For example, 40 concurrent payloads, each around 8 MiB, already require about 320 MiB of raw payload data before accounting for overhead, wrapper objects, decode copies, and buffers at other layers. This is only a data-volume estimate, not an exact prediction of heap/direct memory.

Combine the following:

- maxInboundPayloadSize to limit payload size after reassembly.
- fragment size to control outbound frame size.
- Limits on the number of active streams or requests.
- Backpressure and bounded queues.
- Timeouts for streams or long-running operations.
- Application-layer chunking for files or large data that need incremental processing.

## Backpressure Alone Does Not Guarantee Bounded Memory

Backpressure throttles the number of items a consumer requests. However, a single item could be a 20 MiB payload. If a consumer requests 100 items at once, the total retained data can still be huge.

In addition, buffering operators can hold data in a queue. For example, an unbounded onBackpressureBuffer() can cause the heap to grow continuously when the producer is faster than the consumer.

A safe design needs to specify:

- Maximum number of pending items.
- Maximum total byte capacity if payloads vary in size.
- Behavior when the queue is full: reject, drop, coalesce, or persist durably.
- Number of allowed concurrent streams.
- Maximum duration an item is kept in the queue.

When payload sizes vary widely, limiting only the item count is insufficient. An application-level byte budget may be needed to control total queued data.

## Stream-Lifecycle Resource Management

A stream may hold subscriptions, ByteBufs, Payloads, queues, timers, or listeners. When the stream completes, errors, or cancels, associated resources must be released.

With Reactor, doFinally is an appropriate hook to observe all terminal signals:

~~~java
Flux<Quote> stream = quoteService.watch(symbol)
    .doFinally(signal -> {
        metrics.recordTermination(symbol, signal.name());
        releaseStreamResources(symbol);
    });
~~~

If resources are allocated per subscription, create resources per subscription and tie cleanup to the same lifecycle. Avoid creating ByteBufs or listeners outside the pipeline and forgetting to release them when the publisher is never subscribed to.

For asynchronous cleanup, use appropriate resource management mechanisms such as using or usingWhen so resources are closed across complete, error, or cancel signals. Cleanup should be idempotent and non-blocking on the event loop.

## Detecting ByteBuf Leaks

Netty has ResourceLeakDetector to detect certain cases where allocated buffers are not properly released. In testing or investigation environments, a higher detection level can be enabled via a JVM property:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

The PARANOID level adds significant overhead, so it should only be enabled in tests or a controlled investigation session. For regular runtime environments, choose a detection level suited to observability cost and actual load.

When a leak is detected:

1. Inspect the stack trace where the buffer was allocated.
2. Trace the path through which the buffer passed across handlers or publishers.
3. Identify where ownership was transferred.
4. Check every complete, error, cancel, and synchronous exception branch.
5. Check whether retained slices/duplicates have corresponding releases.
6. Write a test reproducing the failing branch and verify the buffer is released.

The leak detector does not guarantee detection of every bug and may only report when a buffer has been garbage-collected without being released. The absence of leak warnings also does not prove that the code manages ownership correctly.

## Monitoring Heap, Direct Memory, and the Allocator

Do not look solely at heap charts. An RSocket application can have a stable heap while direct memory rises, or stable direct memory while the heap grows due to queues and DTOs.

Useful observation sources:

| Source | Information to Monitor |
|---|---|
| JVM heap metrics | Heap used/committed, GC pauses, allocation rate |
| BufferPoolMXBean | Capacity and count of direct/mapped buffers tracked by the JVM |
| Netty allocator metrics | Heap/direct memory regions managed by the allocator, pool usage per version API |
| Process/container metrics | RSS, native memory, container limits, and total usage |
| RSocket/application metrics | Stream count, payload size, in-flight requests, queue depth, and limit-exceeded errors |

If Native Memory Tracking is enabled at JVM startup, JVM diagnostic tools can be used to inspect native memory statistics. Keep in mind that a process's RSS includes many types of memory regions, not just direct ByteBuffers.

Common symptoms:

- Continuous heap growth: check collections, caches, queues, DTOs, and retained subscriptions.
- Direct buffer memory OOME: check the direct memory cap, unreleased ByteBufs, concurrent large payloads, and the allocator.
- Increasing RSS with stable heap/direct metrics: also inspect thread stacks, native libraries, memory mappings, and other native regions.
- Direct memory remains high but does not grow over time: the allocator may be retaining pooled memory for reuse; compare pool metrics and retained buffer counts before concluding a leak.

## Designing a Memory Budget for RSocket

Budget based on concurrency limits rather than choosing only a single payload limit.

For example, suppose:

- Maximum inbound payload: 8 MiB.
- Up to 20 concurrent streams that can reassemble large payloads.
- Application queue of at most 100 items, each up to 64 KiB.
- Every stream has clear timeouts and cleanup.

The reassembly portion may need up to roughly 160 MiB if all streams receive payloads near the limit simultaneously. The queue may need up to an additional ~6.25 MiB of raw data, excluding objects and overhead. This is an illustrative budget to show the impact of concurrency; in implementation, measure with realistic payloads and include copies.

Principles:

- Set maxInboundPayloadSize according to business requirements.
- Limit the number of active requests/streams.
- Bound queues by both item count and bytes.
- Avoid unbounded buffering.
- Release Payloads/ByteBufs according to exact ownership.
- Monitor heap, direct memory, the allocator, and RSS.
- Test multiple concurrent streams with large payloads, not just a single isolated request.

## Testing and Troubleshooting

Scenarios to include:

1. Allocate and release ByteBuf in the success path.
2. Exception thrown after allocation but before ownership transfer.
3. Buffer transferred to asynchronous processing and remains valid.
4. retainedSlice or retainedDuplicate is released exactly once.
5. Stream cancellation while buffers are held.
6. Large payload fragmented and reassembled within limits.
7. Payload exceeding maxInboundPayloadSize is rejected.
8. Multiple concurrent streams putting pressure on direct memory.
9. Queue full when the producer outpaces the consumer.
10. Use the leak detector in tests to catch paths missing a release.

When encountering an OutOfMemoryError, record the error type and when it occurred. Heap dumps are useful for Java heap; direct/native memory additionally requires BufferPoolMXBean, allocator metrics, process metrics, and native memory tools. Raising heap or direct memory limits without finding the root cause may only postpone the next failure.

## Memory Management Checklist

Before deploying RSocket under real load, answer:

1. How much heap do application objects occupy, and how much direct memory do transport buffers occupy?
2. Where are ByteBufs created, and who owns the responsibility to release them?
3. Are buffers held across callbacks or asynchronous tasks?
4. Does every retain have a corresponding release across complete, error, and cancel?
5. Does the payload decoder use zero-copy, and who releases the Payload?
6. Are maxInboundPayloadSize and fragment size configured on both sides?
7. Are stream counts, queues, and total pending bytes bounded?
8. Are direct memory, heap, and the Netty allocator monitored separately?
9. Is leak detection used during testing or investigation?
10. Are there load tests with multiple large concurrent payloads?

Heap, direct memory, and Netty ByteBuf have different lifecycles. The garbage collector manages Java objects, whereas reference-counted ByteBufs require precise ownership and release. By combining payload limits, concurrency bounds, queue limits, backpressure, and allocator monitoring, an RSocket application can process realtime data while keeping resources under control.
