# Reference Counting and Retain-Release in Libraries Like Netty

Netty manages many buffers using reference counting to free memory deterministically when the application stops using them. A ByteBuf object typically starts with a reference count of 1. Whenever an owner needs to hold the resource longer or grant usage rights to another owner, the reference count must be incremented with retain; each owner must decrement exactly one reference with release when finished.

The most important rule is ownership: at every moment it must be clear who is responsible for releasing the buffer. When passing a buffer through pipelines, queues, or asynchronous tasks, ownership must be transferred explicitly. Releasing too early lets other code access freed memory; forgetting to release retains direct memory or pooled buffers long-term.

## 1. Why Does Netty Use Reference Counting?

The Java garbage collector manages Java object lifecycles, yet does not directly know when the application has finished using native memory represented by an object. A Netty ByteBuf can use heap memory or direct memory. Direct buffers are typically backed by native memory and may be reused by an allocator.

Reference counting allows logical resources to be released as soon as the remaining owner count hits 0, instead of waiting for GC to determine the wrapper object is unreachable.

### 1.1. GC and Reference Counting Are Different Mechanisms

| Mechanism | What it tracks | When the resource is freed |
| --- | --- | --- |
| Java GC | Whether Java objects remain reachable | When the collector reclaims unreachable objects |
| Netty reference count | Number of active ownership rights to the resource | When release drops the reference count to 0 |
| Pooled allocator | Memory regions managed and reused by the allocator | When the buffer is released, memory can return to the pool |

A ByteBuf can still have live Java references while already having a reference count of 0. At that point, the wrapper object exists, yet its contents are no longer valid to access. Conversely, if the application forgets to release, GC may reclaim the wrapper later and the leak detector reports it afterward; that does not substitute for proper release.

### 1.2. Reference Counting Does Not Mean Pooling

Reference counting determines when a resource has no remaining owners. Pooling is a strategy that retains memory regions or instances for reuse. Netty can combine both: release removes all references from a buffer, and a pooled allocator can then reuse the memory region instead of immediately returning it to the OS.

Whether using PooledByteBufAllocator or UnpooledByteBufAllocator, applications must still release every buffer they own per contract.

## 2. The refCnt, retain, and release Model

For a newly allocated ByteBuf, the reference count typically starts at 1.

~~~java
ByteBuf buffer = ctx.alloc().buffer();
System.out.println(buffer.refCnt()); // 1
~~~

Key operations:

- refCnt(): reads the current reference count.
- retain(): increments the reference count and returns the same object.
- retain(increment): increments by a specified amount.
- release(): decrements one reference; returns true if reference count reaches 0 and the resource is freed.
- release(decrement): decrements by a specified amount.
- touch(hint): records diagnostic hint information for the leak detector; does not change the reference count.

Example:

~~~java
ByteBuf buffer = ctx.alloc().buffer();
buffer.writeBytes(payload);

buffer.retain();       // refCnt: 2
buffer.release();      // refCnt: 1
buffer.release();      // refCnt: 0, resource is freed
~~~

Every retain must have a matching release. Never release more references than owned. Calling release when count is already 0 or accessing the buffer after release can trigger IllegalReferenceCountException.

### 2.1. Reference Count Is Owner Count, Not Java Variable Count

Two Java variables pointing to the same ByteBuf do not automatically create two references:

~~~java
ByteBuf first = ctx.alloc().buffer();
ByteBuf second = first;

System.out.println(first.refCnt()); // still 1
~~~

first and second are two aliases for the same object. If one variable releases while the other keeps using it, the other may access an exhausted buffer. Creating another variable does not retain additional ownership.

### 2.2. Each Owner Releases Exactly Once

A useful mental model:
- A newly created buffer has one owner.
- When an owner hands the buffer over completely to another component, the old owner no longer releases; the receiving component becomes responsible for releasing.
- When the old owner still needs it after passing it to a new owner, it must retain an extra reference.
- Each owner releases exactly one reference when done.

Never use refCnt as a substitute for an ownership contract. Patterns like "if refCnt is greater than 0, release" can mask double-release bugs or race conditions.

## 3. Ownership When Creating and Using ByteBuf

Code that allocates a buffer normally owns the initial reference and must release it unless transferring ownership elsewhere.

~~~java
ByteBuf buffer = ctx.alloc().buffer();
try {
    buffer.writeBytes(payload);
    process(buffer);
} finally {
    buffer.release();
}
~~~

This pattern works when process uses the buffer synchronously and does not retain it after returning.

### 3.1. ByteBuf Is Not AutoCloseable

ByteBuf does not implement AutoCloseable in a way usable directly with try-with-resources. Use try-finally or a custom lease abstraction to guarantee release on both success and exception paths.

~~~java
ByteBuf buffer = allocator.buffer();
try {
    encode(buffer);
    sendOrProcess(buffer);
} finally {
    ReferenceCountUtil.release(buffer);
}
~~~

This snippet is only valid if sendOrProcess does not take ownership and does not retain the buffer after returning. If the method forwards the buffer into a pipeline or async task, define clearly which party is responsible for releasing.

### 3.2. Using safeRelease in Cleanup

ReferenceCountUtil.release(obj) releases an object if it supports reference counting. ReferenceCountUtil.safeRelease(obj) performs safer cleanup in certain error-handling paths so release failures do not mask the original exception.

safeRelease is no substitute for clear ownership. Use it in cleanup when preventing secondary exceptions, while still ensuring each reference is released once.

## 4. Passing Ownership Through a Netty Pipeline

A Netty pipeline passes messages across multiple handlers. When a handler passes a message to the next handler, check whether the current handler auto-releases messages.

Two common handler types have different semantics:
- ChannelInboundHandlerAdapter does not automatically release inbound messages.
- SimpleChannelInboundHandler typically auto-releases accepted messages after the channelRead0 callback finishes, if autoRelease is enabled (normally enabled by default).

### 4.1. ChannelInboundHandlerAdapter

With ChannelInboundHandlerAdapter, the handler receives ownership of the message and must choose:
- Process and release.
- Forward the message to the next handler and transfer ownership.
- Keep the message for async work, in which case retain a valid reference and release after completion.

Example forwarding directly to the next handler:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
}
~~~

In this case, ownership transfers downstream in the pipeline. The current handler does not release after forwarding.

If the handler consumes the message without forwarding:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        process(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

If the message is not reference-counted, ReferenceCountUtil.release will not decrement any reference count on it.

### 4.2. SimpleChannelInboundHandler Auto-Releases

SimpleChannelInboundHandler can automatically release the message after channelRead0 finishes. This is convenient when a handler processes the message solely within a synchronous callback.

This behavior depends on the handler's autoRelease configuration. If constructed with autoRelease=false, the application must manage the inbound reference manually and release or transfer ownership per contract.

~~~java
final class InspectHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        inspect(message);
    }
}
~~~

After channelRead0 finishes, the framework releases the message per the autoRelease contract. Do not call release again unless the handler retained a separate reference.

### 4.3. Forwarding from SimpleChannelInboundHandler

If the message must be passed to the next handler, retain before forwarding because SimpleChannelInboundHandler will release the reference it received after the callback:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message.retain());
}
~~~

retain creates an extra reference for the forwarded message. When the callback completes, auto-release decrements the original reference; downstream handlers are responsible for releasing the received reference.

Do not retain unless transferring additional ownership. Unnecessary retains create extra references and can cause leaks.

### 4.4. MessageToMessageDecoder

MessageToMessageDecoder manages releasing the inbound message after decoding. Objects added to the output list are forwarded through the pipeline per the decoder's contract.

If the decoder creates a new output ByteBuf, do not release that output immediately after adding it to the output list; ownership of the output has been handed to the decoder/pipeline. The input message is handled by the framework per its auto-release contract.

Check documentation for the exact base class before adding manual releases; releasing a second time can cause a double-release.

## 5. Retaining When Passing to an Asynchronous Task

A Netty callback normally returns quickly, whereas a worker task may execute later. If a handler auto-releases the message when the callback finishes, the worker cannot use the buffer unless retained before submission.

~~~java
final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor worker;

    AsyncHandler(Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        ByteBuf retained = message.retain();

        try {
            worker.execute(() -> {
                try {
                    process(retained);
                } catch (Exception failure) {
                    recordFailure(failure);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            retained.release();
            throw rejected;
        }
    }
}
~~~

Here:
1. The handler receives a pipeline-owned reference.
2. retain creates an extra reference for the worker.
3. When channelRead0 completes, SimpleChannelInboundHandler releases the original reference.
4. Once the worker finishes, it releases its own reference.
5. If the executor rejects the task, the handler immediately releases the newly retained reference.

Omitting retain allows the worker to run against a released buffer. Forgetting release inside the worker leaves the buffer retained until caught by the leak detector.

### 5.1. Release Only After Async Work Truly Completes

Never release immediately after submit if the task has not finished reading the buffer. The reference must stay alive until the last operation stops using the memory region.

If the worker launches another future or callback, ownership must persist until completion of that operation. Do not rely on when the submit method returns.

### 5.2. Executor Rejection Is a Cleanup Path

Bounded executors can reject tasks when queues are full or shut down. If code retains before submitting, it must release the reference when submission fails.

Do not handle exceptions solely inside the Runnable; the Runnable may never run if rejected. This is a common leak vector at the boundary between Netty event loops and worker pools.

### 5.3. Cancellation Also Requires Clear Ownership

If a task is cancelled before starting, cleanup must still release the reference assigned to the task. If the task is running and still using the buffer, do not release from the cancelling thread until the operation actually stops.

You can use a stateful task wrapper to ensure cleanup happens once across run, reject, and cancel paths. That design requires state synchronization; never call release across multiple callbacks without idempotency.

When shutting down an executor, tasks sitting in the queue may not have run. If the queue holds retained ByteBufs, the shutdown owner must iterate over removed tasks and release their references. Waiting only for running workers to finish is insufficient to clean up unexecuted tasks.

## 6. Fan-Out: One Message Used by Multiple Consumers

One message may be dispatched to multiple workers or processing branches. Each independent owner needs its own reference.

Example creating two retained views:

~~~java
ByteBuf forAudit = message.retainedDuplicate();
ByteBuf forBusiness = message.retainedDuplicate();

submitAudit(forAudit);
submitBusiness(forBusiness);
~~~

Each branch must release its view after processing. If one branch rejects, that branch must release immediately. If one branch retains the buffer longer, the other branch's reference must not be released on its behalf.

retainedDuplicate creates a view with independent indices and increments the shared reference count. Backing memory remains shared; it is not an independent data copy.

### 6.1. Copy When Independent Data Is Needed

If two consumers need to mutate contents independently, use copy rather than duplicate:

~~~java
ByteBuf independent = message.copy();
~~~

copy allocates a new buffer and copies bytes. The new buffer starts with its own reference count. The caller owns and must release it.

Choose between retainedDuplicate and copy by semantics:
- retainedDuplicate: shares contents, saves copying, must avoid concurrent mutation.
- copy: independent contents, costs allocation and CPU copy, separates data ownership.

## 7. Derived ByteBuf: slice, duplicate, and Retained Variants

Several APIs return views over the same memory region. Not every view increments the reference count.

| API | Shares byte region? | Increments reference count? | When to use |
| --- | --- | --- | --- |
| slice() | Yes | No | Short-lived view within same ownership |
| duplicate() | Yes | No | View with independent indices, same lifetime |
| retainedSlice() | Yes | Yes | Transferring view to another owner |
| retainedDuplicate() | Yes | Yes | Transferring duplicate to another owner |
| readSlice(length) | Yes | No | Reading part of buffer within same lifetime |
| readRetainedSlice(length) | Yes | Yes | Returning view to another owner |
| copy() | No, creates new byte region | New buffer has its own count | Independent data required |

### 7.1. slice Does Not Keep the Resource Alive Longer

~~~java
ByteBuf slice = parent.slice(index, length);
~~~

slice shares the reference count with parent. If parent is released down to 0, slice becomes invalid even though the slice variable still exists.

If the slice will be stored past when the parent's owner may release, use retainedSlice or retain an appropriate reference.

### 7.2. retainedSlice

~~~java
ByteBuf part = parent.retainedSlice(index, length);
try {
    processPart(part);
} finally {
    part.release();
}
~~~

retainedSlice increments the reference count so the view can have ownership independent of the caller's parent reference. Still, it shares byte contents with parent; do not assume data was copied.

### 7.3. readSlice and readRetainedSlice

readSlice(length) advances the original buffer's readerIndex and returns a non-retained view. readRetainedSlice(length) does the same while retaining an additional reference.

If a parser returns a slice to another layer after the input buffer is compacted or released, readRetainedSlice is generally appropriate. If processed synchronously right within the current scope, readSlice may suffice.

### 7.4. duplicate and retainedDuplicate

duplicate creates a view with separate readerIndex/writerIndex while sharing content and reference count. retainedDuplicate adds a reference so the view can be held by another owner.

Do not use duplicate to create a mutation-safe copy. Both views observe the same byte region; mutating contents through one view appears in the other.

## 8. ByteBufHolder and Message Wrappers

Some Netty message types contain an internal ByteBuf and implement ByteBufHolder, such as FullHttpRequest, FullHttpResponse, and WebSocket frames.

A holder's reference count is tied to its content. Releasing the holder also releases content per the holder's contract. When passing a holder through a pipeline, manage the holder's ownership as a reference-counted message.

~~~java
FullHttpResponse response = new DefaultFullHttpResponse(
        HttpVersion.HTTP_1_1,
        HttpResponseStatus.OK,
        content);
~~~

When creating a holder, clarify who owns content and holder. Never release content separately and then release the holder unless those two references were independently retained. Avoid double-releasing the same underlying buffer.

### 8.1. Retaining Content After the Holder Is Released

If content must be kept after the holder is released, retain content or create a retained view before releasing the holder. Ensure each new reference has an owner and a matching release.

Never extract content and assume releasing the holder does not affect it; holder and content typically share a reference-count lifecycle.

## 9. Outbound Pipeline and Ownership Transfer on Write

When sending a reference-counted message through an outbound pipeline, the application transfers ownership to the Netty pipeline:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);
ctx.writeAndFlush(response);
~~~

After passing the message to the outbound pipeline, do not release the same reference again. Netty manages the message in outbound buffers and releases it along the pipeline's send or error lifecycle.

If the application still needs the buffer after sending, retain an extra reference before handoff and release that separate reference when done.

### 9.1. When Encoding Fails Before Handoff

If a buffer is created but not yet handed to the pipeline and encoding throws, code remains the owner and must release:

~~~java
ByteBuf response = ctx.alloc().buffer();
try {
    encode(response);
} catch (RuntimeException | Error failure) {
    response.release();
    throw failure;
}

ctx.writeAndFlush(response); // ownership transfers to outbound pipeline
~~~

In production, helper constructs can ensure cleanup if message preparation fails. The key rule is releasing only references still held by the current owner.

### 9.2. Promise/Future Does Not Create an Extra Reference

Receiving a ChannelFuture or adding a listener does not automatically retain the message. If a listener needs to access the buffer after the outbound pipeline finishes processing it, ensure the message stays alive or create a separate retained reference prior to handoff.

Typically it is better to record small metadata or copy needed fields rather than retaining an entire payload just for a logging callback.

## 10. CompositeByteBuf and Component Ownership

CompositeByteBuf combines multiple ByteBufs into one logical buffer without necessarily copying all data. When adding components, follow the API's ownership contract: components are transferred to the composite to manage and are released when the composite is released.

~~~java
CompositeByteBuf composite = allocator.compositeBuffer();
composite.addComponent(true, header);
composite.addComponent(true, payload);
sendOrProcess(composite); // ownership transfers to receiver
~~~

The example illustrates the happy path. After adding components succeeds, the composite is responsible for managing them. Do not release header or payload again for the transferred references. If an add fails, release the composite to free already-added components and separately release any components whose ownership was not yet transferred. Forward the composite to the pipeline only after all components are added successfully.

If the composite is passed to a pipeline, ownership of the composite transfers onward; do not release that reference after handoff.

## 11. Pooled Allocators and Native Memory

Netty can allocate ByteBufs from PooledByteBufAllocator or UnpooledByteBufAllocator. Pooled allocators manage memory regions in arenas/chunks and reuse them to reduce allocation costs. Releasing to 0 returns the buffer to the allocator; the memory region may remain held by the allocator for reuse instead of returning immediately to the OS.

### 11.1. Release Does Not Necessarily Lower RSS Immediately

After releasing a pooled buffer:
- The ByteBuf is no longer valid for the caller.
- The allocator can reuse the memory region.
- Reserved direct memory or RSS may not drop immediately.
- The pool/arena may retain memory to serve subsequent workloads.

Therefore, observing that RSS or direct memory does not fall right after release does not by itself prove a leak. Inspect active allocations, allocator metrics, leak reports, and load trends.

### 11.2. Pooling Does Not Exempt Release

An unreleased pooled buffer still occupies allocator capacity and cannot be reissued elsewhere. If multiple owners hold buffers too long, pool pressure rises or extra chunks must be allocated.

Never cache buffers indefinitely in application caches simply because the allocator is pooled. Allocator pools and application caches are separate layers.

### 11.3. Heap Buffers and Direct Buffers

Heap buffers use heap memory; direct buffers use native memory per the JVM/Netty implementation. Both follow reference counting when managed by Netty.

Direct memory may not show up fully in heap dumps. When investigating, combine:
- Netty allocator metrics.
- JVM direct buffer pool metrics.
- Process RSS/container memory.
- Resource leak detector.
- Active buffer counts and capacity sizes.

## 12. Thread Safety: Safe Reference Counting Does Not Make Buffer Contents Thread-Safe

Netty's reference counts are designed to update safely in supported scenarios, yet that does not make ByteBuf a thread-safe data structure.

Distinguish:
- Atomic retain/release manages lifetime.
- readerIndex/writerIndex are mutable state.
- Byte contents can be modified.
- Derived views can share the same memory region.

Do not let multiple threads concurrently read/write and alter indices of a ByteBuf without synchronization or an ownership contract. The simplest approach is passing a single exclusive owner per buffer or creating a copy when independent processing is required.

### 12.1. Handoff Between Event Loop and Workers

When handing off a buffer from a Netty event loop to a worker:
1. Retain before putting into a queue.
2. Ensure the queue is bounded.
3. The worker receives ownership of the reference.
4. The worker releases in finally.
5. If enqueue is rejected/cancelled before execution, release the retained reference.
6. Never let the event loop keep mutating the buffer after handoff while the worker reads.

Do not run long CPU/blocking work on the event loop merely to avoid retaining. Keep event loops responsive; explicit ownership enables safe handoffs.

### 12.2. Do Not Retain Views Past Parent Recycling

A non-retained slice or duplicate still depends on the parent's lifetime. If the parent releases to 0, the allocator can reuse that memory for another buffer. The stale view may read unrelated data or throw IllegalReferenceCountException.

Whenever a view outlives the parent's synchronous scope, use a retained view or copy.

## 13. Leaks, Double-Release, and Use-After-Release

Three common lifecycle bugs:

| Error | Cause | Symptom |
| --- | --- | --- |
| Leak | A reference is never released | Direct memory/allocator usage grows, leak detector alerts |
| Double-release | One owner releases the same reference multiple times | IllegalReferenceCountException or failure elsewhere |
| Use-after-release | Buffer accessed after reference count reaches 0 | IllegalReferenceCountException or invalid behavior |

### 13.1. Common Leak Paths

- Exception thrown before finally cleanup.
- Task rejected by executor after retain.
- Future cancelled without releasing the reference.
- Handler forwards message without retaining in an auto-release handler.
- Handler retains for debugging without releasing.
- Slice kept after parent release without using retainedSlice.
- Consumer drops message without releasing.
- Outbound message created but never handed off or cleaned up.
- Shutdown abandons a queue containing ByteBufs.
- Fan-out where one branch fails to finish cleanup.

### 13.2. Common Double-Release Paths

- SimpleChannelInboundHandler auto-releases while code also releases manually.
- MessageToMessageDecoder auto-releases input and code releases again.
- Ownership transferred to pipeline, then caller releases the same reference anyway.
- Two callbacks both assume they are the sole owner.
- Cleanup in both catch and finally releases one reference.
- Releasing parent and then releasing a non-retained slice as if they were two independent references.

Every reference needs one owner and one clear release point. Naming variables or wrappers by ownership—such as ownedBuffer, retainedForWorker, or outboundMessage—makes code reviews easier.

## 14. ResourceLeakDetector

Netty provides ResourceLeakDetector to detect certain reference-counted resources that are garbage collected without being properly released. Leak detection supports multiple levels:

| Level | Purpose | Relative cost |
| --- | --- | --- |
| DISABLED | Disables leak detection | Lowest |
| SIMPLE | Sampling-based detection | Low |
| ADVANCED | Captures additional access records | Higher |
| PARANOID | Tracks every monitored allocation | Highest |

Exact precision and cost depend on Netty version and workload. PARANOID can add substantial overhead, making it better suited for tests or controlled investigations.

### 14.1. Enabling Leak Detection in Tests

Can be configured via system property before Netty initializes the relevant components:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

Or configured via API:

~~~java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
~~~

Avoid leaving PARANOID enabled across production long-term without evaluating overhead. Enable it in integration tests or a reproduction environment.

### 14.2. Using touch to Add Context

~~~java
buffer.touch("after decode, before async dispatch");
~~~

touch neither retains nor releases. It supplies hints to the leak detector so reports include extra context on where the buffer was used. Effectiveness depends on the leak detection level and version.

### 14.3. Leak Detector Does Not Replace Ownership Review

Leak detectors may only report when an object is GC'd and are not guaranteed to catch every bug immediately. They are not cleanup mechanisms. A buffer kept permanently referenced will not be GC'd and will produce no leak report even though the application forgot to release it.

Review success, exception, rejection, cancellation, timeout, channel close, and shutdown paths.

## 15. Example: Passing ByteBuf to a Worker with a Bounded Queue

A realistic handler bounds the worker queue and preserves ownership until processing finishes.

~~~java
final class DecodeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final ThreadPoolExecutor workers;

    DecodeHandler(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        ByteBuf retained = message.retain();

        try {
            workers.execute(() -> {
                try {
                    decodeAndPersist(retained);
                } catch (Exception failure) {
                    recordFailure(failure);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            retained.release();
            recordRejected(rejected);
        }
    }
}
~~~

In the example:
- SimpleChannelInboundHandler auto-releases the inbound reference after the callback.
- retain creates a reference for the worker.
- The worker releases whether decode succeeds or throws an exception.
- Rejection releases immediately because the task will not execute.
- The ThreadPoolExecutor queue must be bounded so retained buffers do not grow unboundedly.

If the worker hands the buffer to another async API, the reference must stay alive until that async operation finishes. Do not release in the worker's finally block if an external callback still uses the buffer.

## 16. Example: Creating an Outbound ByteBuf and Transferring Ownership

~~~java
void writeResponse(ChannelHandlerContext ctx, byte[] payload) {
    ByteBuf response = ctx.alloc().buffer(payload.length);

    try {
        response.writeBytes(payload);
    } catch (RuntimeException | Error failure) {
        response.release();
        throw failure;
    }

    ctx.writeAndFlush(response);
}
~~~

Before calling writeAndFlush, code owns the buffer. If encoding fails, code releases. Once handed to the outbound pipeline, ownership transfers to Netty; the caller does not release that same reference again.

If a listener needs data after the write finishes, hold a separate reference or copy needed metadata. Never assume ChannelFuture automatically retains a reference for callbacks.

## 17. Testing Ownership and Lifecycle

Tests should verify both success and failure paths:

- New buffers have the expected reference count.
- Every retain has a matching release.
- Auto-release handlers are not released twice.
- Forwarding through SimpleChannelInboundHandler retains properly.
- Accepted tasks release upon completion.
- Executor rejection releases the retained reference.
- Cancellation does not release while the task still uses the buffer.
- Derived views do not outlive parents unless retained.
- Outbound handoffs are not released again by callers.
- Composite buffers release components per ownership.
- Shutdown releases pending queued and owned resources.

Basic verification example:

~~~java
@Test
void retainedViewKeepsBufferAliveUntilBothOwnersRelease() {
    ByteBuf parent = Unpooled.buffer();
    parent.writeByte(42);

    ByteBuf view = parent.retainedSlice(0, 1);
    assertEquals(2, parent.refCnt());

    parent.release();
    assertEquals(1, view.refCnt());
    assertEquals(42, view.readByte());

    view.release();
    assertEquals(0, parent.refCnt());
}
~~~

This test illustrates that retainedSlice creates an additional shared reference. In real suites, add exception/rejection/cancellation tests and run with an appropriate leak detection level.

## 18. Metrics and Diagnostics

Monitor:
- Buffers allocated and released by type.
- Heap/direct memory and allocator metrics.
- Number of ByteBufs held in worker queues.
- Total pending bytes per connection/channel.
- Duration from allocation to release.
- Leak report count.
- IllegalReferenceCountException count.
- Tasks rejected/cancelled while owning buffers.
- Buffers still held across shutdown.
- Pool arena/chunk usage if exposed by the allocator.

Do not watch heap usage alone. Direct memory and pooled allocator usage can climb while heap remains relatively stable. Combine Netty metrics, JVM BufferPoolMXBean, process RSS, and container memory limits.

When a leak report appears:
1. Record the allocation site and access hints.
2. Identify the initial owner.
3. Trace every handoff across pipelines, queues, and futures.
4. Check exception, rejection, cancellation, and shutdown branches.
5. Count retain/release per owner.
6. Write a regression test for the leaking path.
7. Run tests with high leak detection level in a controlled environment.

## 19. Ownership Checklist

- [ ] Every ByteBuf has a clear owner at all times.
- [ ] Newly allocated buffers are released unless ownership is transferred.
- [ ] Every retain has exactly one matching release.
- [ ] Java aliases are not mistaken for new reference counts.
- [ ] Verified whether handlers auto-release messages.
- [ ] Retained before forwarding messages from auto-release handlers to other owners.
- [ ] Never released after transferring ownership to the outbound pipeline.
- [ ] Used retainedSlice/retainedDuplicate when views outlive the parent.
- [ ] Used copy when independent byte regions are needed.
- [ ] Async tasks release along all success/failure paths.
- [ ] Executor rejection and cancellation paths perform cleanup.
- [ ] Never released while operations still use the buffer.
- [ ] Never accessed buffers after release drops count to 0.
- [ ] Mutable ByteBufs are not shared across threads without ownership/synchronization.
- [ ] CompositeByteBuf and ByteBufHolder released per contract.
- [ ] Leak detector enabled in appropriate test environments.
- [ ] Monitored direct memory, allocator usage, and queue-held bytes.
- [ ] Shutdown drains or releases buffers remaining in queues.

Reference counting in Netty is a verifiable ownership contract: each owner holds one reference and releases exactly once when finished. retain does not copy data; derived views typically share memory regions and lifetimes; auto-release handlers, async tasks, and outbound pipelines each have distinct handoff rules. When ownership is explicit at every boundary, buffers stay alive until the exact right moment, and every error branch cleans up, applications avoid direct memory leaks, double-release errors, and accessing freed buffers.
