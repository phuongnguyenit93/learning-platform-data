# Handling Release on Error, Timeout, and Subscription Cancellation Paths

Reference-counted buffers are returned to the allocator or freed only when ownership terminates properly. Under normal execution, code typically calls release() after finishing work. However, real systems also encounter exceptions, timeouts, cancellations, executor rejections, mid-stream subscriber stops, and buffers evicted from queues. Cleaning up only on the success path leaks buffers. Releasing the same reference across multiple branches causes double release or use-after-release errors.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, ownership must be designed as part of control flow: who receives the buffer, who is responsible for releasing it, when ownership transfers, and which terminal branch guarantees cleanup. With pooled Netty ByteBuf or Spring DataBuffer, timely release directly affects native memory, direct buffer pools, latency, and process stability.

## 1. How Does Reference Counting Work?

A reference-counted object maintains a counter of currently valid ownerships/references. With Netty ByteBuf, buffers typically start with refCnt() == 1.

- retain() increments the reference count.
- release() decrements the reference count.
- When the count reaches 0, memory can be returned to the allocator or freed.
- Calling release more times than retained references can throw IllegalReferenceCountException.
- Accessing the buffer after count reaches 0 is use-after-release.

Reference count is not the same as the number of Java variables pointing to the object. A Java variable may still exist while the buffer is already released to 0; conversely, a buffer may no longer be used by business code yet still have a count above 0 because a branch missed release.

Not every buffer is reference-counted. Standard JDK ByteBuffer relies on reachability and runtime cleanup; it has no retain()/release(). Only call retain/release when the buffer type's API explicitly defines that contract.

## 2. Core Rule: Every Ownership Must Have One Release

Treat each reference count as a cleanup obligation. When code creates a buffer or receives ownership from an API, it must terminate that obligation exactly once by releasing or transferring ownership to another component.

A simple ownership table:

| Event | Current owner | Responsibility |
|---|---|---|
| Buffer created with refCnt 1 | Creator code | Release when done or transfer ownership |
| Buffer received under transfer contract | Receiving consumer | Release after use |
| retain() called to create extra ownership | Caller of retain | Release the newly retained reference |
| Buffer passed to another queue/task | New consumer after successful enqueue | New consumer releases |
| Message forwarded to next handler | Next receiving handler | Next handler processes/releases per contract |

Never release merely because a local variable leaves scope. Never hold a buffer merely because a Java object remains reachable. What governs release is the ownership contract of the APIs and handoff code.

## 3. Design Ownership Before Writing try/finally

For each processing path, answer four questions:

1. Where is the buffer created or from which API is it received?
2. Right now, which component owns the reference needing release?
3. When enqueuing or calling an async API, does ownership transfer immediately or is retain/copy needed?
4. If the operation succeeds, throws an exception, times out, or is cancelled, who releases?

If you cannot point to a single owner for every reference, the code is prone to leaks or double releases. A helpful convention is documenting ownership right in method names/contracts: whether a function merely borrows the buffer for the call or takes ownership and releases upon completion.

## 4. Releasing on Success and Exception Paths

For buffers allocated and used synchronously within a function, try/finally is straightforward:

~~~java
ByteBuf buffer = allocator.buffer();
try {
    encodeMessage(buffer);
    writeToStorage(buffer);
} finally {
    buffer.release();
}
~~~

If encodeMessage() or writeToStorage() throws an exception, finally still executes. This fits when the current function retains ownership throughout its usage.

Never place release only at the end of the happy path:

~~~java
ByteBuf buffer = allocator.buffer();
encodeMessage(buffer);
writeToStorage(buffer);
buffer.release(); // Skipped if an earlier step throws an exception.
~~~

If ownership is transferred to another API, do not apply this finally pattern mechanically. Ownership transfer must follow the receiving API's contract.

## 5. Safe Release When Handling Messages in Netty

Netty handlers have different ownership policies. With ChannelInboundHandlerAdapter, the handler generally receives ownership of the inbound message and must release it if consumed; if forwarded via ctx.fireChannelRead(msg), ownership passes onward per pipeline contract.

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean forwarded = false;
    try {
        if (msg instanceof ByteBuf buffer) {
            process(buffer);
            return;
        }

        forwarded = true;
        ctx.fireChannelRead(msg);
    } finally {
        if (!forwarded) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

This example illustrates a handler that consumes ByteBuf or forwards other message types. In production code, determine precisely whether forwarding succeeded and handle pipeline exceptions per Netty contracts. Never release a message after transferring ownership to the next handler.

## 6. SimpleChannelInboundHandler Auto-Releases Messages

SimpleChannelInboundHandler typically releases inbound messages automatically after channelRead0() completes when autoRelease is enabled (commonly enabled by default in standard constructors).

~~~java
final class FrameHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf message) {
        processSynchronously(message);
    }
}
~~~

In this synchronous example, do not call message.release() again because the handler will auto-release after the callback.

If data must outlive channelRead0(), retain or create a retained view before returning, then release the new reference in the async owner. Never store message directly in a field/queue for post-callback use while auto-release stays enabled.

## 7. Passing ByteBuf to an Async Task

When an auto-release handler receives a message that needs processing on another executor, create a retained duplicate so the new task has its own reference:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ByteBuf message) {

    ByteBuf retained = message.retainedDuplicate();

    try {
        worker.execute(() -> {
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
}
~~~

retainedDuplicate() creates a view with independent indices and increments the reference count of shared memory. After the callback ends, SimpleChannelInboundHandler releases the original reference; the task holds the retained reference and must release it in finally.

The executor rejection branch must also release immediately because the task never assumed ownership. In practice, handle any other synchronous executor exceptions per its contract. Never use the retained view after the task releases it.

## 8. Duplicate and Slice Normally Do Not Auto-Retain

duplicate(), slice(), and readSlice() typically create views sharing the reference count with the root buffer without incrementing the count. A view does not gain independent ownership simply by being a new Java object.

Netty provides variants such as retainedDuplicate(), retainedSlice(), or readRetainedSlice() to create views and increment reference counts per contract.

| API | View shares data region? | Increments reference count? |
|---|---|---|
| duplicate() | Yes | No |
| slice() | Yes | No |
| readSlice() | Yes | No |
| retainedDuplicate() | Yes | Yes |
| retainedSlice() | Yes | Yes |
| readRetainedSlice() | Yes | Yes |

If the view is used synchronously within the root owner's lifetime, no extra retain is needed. If the view outlives that lifetime or transfers to another owner, use a retained variant or copy the data.

## 9. Releasing When a Queue Rejects or Is Shut Down

A buffer retained before enqueuing must be released if enqueue fails. Bounded queues can reject when full; executors can reject when shut down.

Ownership procedure:

1. Retain/copy the buffer to prepare transfer to the consumer.
2. Attempt enqueue.
3. If enqueue succeeds, the new consumer owns that reference.
4. If enqueue fails, the producer remains responsible for releasing the retained reference.

Never retain and assume the queue will certainly accept. Nor release immediately after successful enqueue if the consumer will read the buffer afterward.

When shutting down a queue, specify whether the queue drains or discards. If discarding, shutdown code must iterate over pending items and release each queue-owned buffer. Clearing a queue without cleaning up reference-counted elements can leak native memory.

## 10. Releasing When a Subscriber Receives a Buffer

Reactive Streams defines onNext, onError, onComplete, and cancel signals, yet does not dictate that all payloads are reference-counted. Ownership of ByteBuf/DataBuffer depends on the specific publisher and framework.

If the contract transfers buffer ownership to the subscriber, the subscriber must handle every path:

~~~java
@Override
public void onNext(ByteBuf buffer) {
    try {
        consume(buffer);
    } finally {
        buffer.release();
    }
}
~~~

If consume() throws an exception, finally still releases. If the subscriber hands the buffer off to another task, it must retain/copy or explicitly transfer ownership instead of releasing right after enqueue.

Do not add release solely because you see a ByteBuf in onNext(). First confirm whether the publisher transfers ownership to the subscriber or only lends the buffer during the callback.

## 11. onError and onComplete Do Not Automatically Release Retained Buffers

Terminal signals end the subscription, yet do not automatically release buffers the application already retained or moved into custom queues.

For example, a subscriber may receive 10 buffers, enqueue 8 to a worker, and then receive onError. The subscription ends, yet 8 buffers still belong to the queue/worker. Each buffer's owner must still clean up.

Establish a policy:

- Buffers currently being processed: worker releases in finally.
- Buffers waiting in a queue: queue owner drains and releases on cancellation.
- Buffers whose ownership was not transferred: subscriber releases.
- Buffers retained for another branch: that branch releases its own reference.

Counting onNext calls and terminal signals is not enough to prove reference counts reached 0.

## 12. Cancelling a Subscription Differs from Releasing Buffers

Subscription.cancel() asks the publisher to stop emitting further signals to the subscriber per Reactive Streams contracts. It does not mean every previously emitted buffer is automatically released.

Upon cancel:

- The publisher must stop sending more onNext signals per contract.
- The subscriber stops accepting new work.
- Buffers currently in processing are released by their current owner once work truly stops.
- Buffers sitting in queues must be drained/released.
- Buffers transferred to other tasks must be cleaned up by those tasks.
- Buffers dropped by operators need discard hooks or dedicated cleanup.

Cancel is a flow-control signal. Release terminates resource ownership. The two operations are related, yet do not replace each other.

## 13. Timeouts Often Trigger Cancellation, Yet Do Not Immediately Halt All Work

In reactive pipelines, timeout() can emit a timeout error and cancel the upstream subscription. However, a task already dispatched to an executor or an active native operation might not halt immediately just because the upstream subscriber timed out.

Example:

~~~java
source
    .timeout(Duration.ofSeconds(2))
    .doOnError(TimeoutException.class, error -> recordTimeout())
    .doFinally(signal -> recordTermination(signal));
~~~

The example illustrates timeout and observing terminal signals. doFinally is invoked with COMPLETE, ERROR, or CANCEL; it does not automatically know about buffers sitting in custom queues to release them.

If a worker task is still using a buffer, do not release from a timeout callback while the worker has not stopped accessing it. Send cancellation to the worker and let the owner currently using the buffer release after it finishes or confirms termination.

## 14. Releasing Buffers Discarded by Operators in Reactor

Some operators drop elements due to filter, take, cancellation, prefetch, or demand changes. With pooled buffers, configure cleanup for discarded elements.

Reactor supports doOnDiscard for discard-capable operators:

~~~java
Flux<ByteBuf> decoded =
        inbound
            .map(this::decode)
            .filter(this::isUseful)
            .take(100)
            .doOnDiscard(
                    ByteBuf.class,
                    buffer -> ReferenceCountUtil.release(buffer)
            );
~~~

Place the hook where upstream discard-capable operators can see it. Verify specific operators and versions because not every operator or drop path passes through discard hooks.

doOnDiscard does not replace cleanup for self-managed queues, fields retaining buffers, or tasks that already accepted ownership. Those sites still require explicit release.

## 15. Spring DataBuffer and DataBufferUtils.release

In Spring WebFlux, DataBuffer can wrap pooled native buffers. With pooled implementations, applications must follow the release contract.

Spring provides DataBufferUtils.release(dataBuffer) to free buffers when the implementation requires release. In Reactor pipelines, register a discard hook:

~~~java
Flux<DataBuffer> body =
        source
            .filter(this::isAccepted)
            .doOnDiscard(
                    DataBuffer.class,
                    DataBufferUtils::release
            );
~~~

This hook suits DataBuffers dropped by discard-capable operators. Never manually release buffers already consumed and released by the framework per contract; double release can cause errors.

When writing custom operators or moving DataBuffers into custom queues, document ownership and clean up buffers received but no longer forwarded.

## 16. Resource Cleanup on Terminal Signals

doFinally() is helpful for observing or cleaning up a resource owned by a publisher across the entire subscription:

~~~java
source.doFinally(signalType -> {
    releaseSubscriptionScopedResource();
    recordTermination(signalType);
});
~~~

It runs when the subscription completes, errors, or cancels. However, do not use a single doFinally to release all buffers emitted by a Flux: there may be multiple buffers, some already handed to other consumers or under async processing.

Separate resource scopes:

- Resources bound to the whole subscription: clean up in terminal hook.
- Each buffer in onNext: clean up per element ownership.
- Discarded buffers: discard hook.
- Buffers transferred to other tasks: task owner releases.
- Pending queues on cancel: queue owner drains and releases.

## 17. Using usingWhen for Resources with Async Cleanup

Reactor usingWhen fits when a publisher acquires a resource and cleans up asynchronously on complete, error, or cancel.

~~~java
Mono<Result> result = Mono.usingWhen(
        acquireLease(),
        lease -> processWithLease(lease),
        Lease::closeAsync,
        (lease, error) -> lease.closeAsync(),
        Lease::closeAsync
);
~~~

Lease is an application-defined abstraction; the example shows identical cleanup across all three terminal paths. If cleanup must distinguish success/error/cancel, supply distinct functions instead of sharing one method.

Use usingWhen when resource lifetime must span the entire publisher. Do not acquire a resource upfront and build a publisher without attaching cleanup to the cancellation path; subscribers may cancel before the operation completes.

## 18. Races Between Completion and Cancellation

A tricky scenario occurs when a worker completes at the exact moment a subscriber times out or cancels. If both branches release the same reference, double release happens. If cancellation releases before the worker stops accessing the buffer, use-after-release happens.

Do not solve races by calling release() in every callback without an ownership protocol. Designate a single owner responsible for final release and synchronize state transitions.

A simple state model:

| State | Owner | Action |
|---|---|---|
| CREATED | Producer | May release or transfer |
| QUEUED | Queue/consumer | Consumer receives or queue cleans up on discard |
| RUNNING | Worker | Worker holds buffer while processing |
| CANCELLING | Worker/coordinator | Stops work; does not release while still accessed |
| TERMINATED | No remaining owner | Corresponding reference released |

If one reference truly needs to be shared across concurrently running branches, retain for each branch and let each release its own reference. Avoid sharing one reference without a mechanism identifying which branch finishes last.

## 19. Idempotent Cleanup Pattern for a Lease

An application-managed lease can guard release against repeated close calls using atomic state:

~~~java
final class BufferLease implements AutoCloseable {
    private final AtomicReference<ByteBuf> owned;

    BufferLease(ByteBuf buffer) {
        this.owned = new AtomicReference<>(buffer);
    }

    ByteBuf buffer() {
        ByteBuf value = owned.get();
        if (value == null) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() {
        ByteBuf value = owned.getAndSet(null);
        if (value != null) {
            value.release();
        }
    }
}
~~~

This illustrates idempotent close for a single owner. AtomicReference prevents two close calls from releasing the same reference. It does not guarantee safety if one thread uses the buffer while another thread calls close(); callers must still coordinate so release never happens during active access.

Never use safeRelease() or idempotent wrappers to mask broken ownership everywhere. Double release is normally a bug to fix at the handoff boundary.

## 20. Cancellation Before Task Starts vs. While Task Is Running

Two cases require different handling:

- **Task still in queue:** coordinator can remove the task from the queue and release the buffer if the task will never execute.
- **Task currently running:** worker remains owner; cancellation merely requests stopping. Worker releases in finally once it stops accessing the buffer.

If the executor cannot remove tasks or cannot tell whether a task started, use a wrapper/state machine so only one side takes ownership and performs cleanup. Never release from a cancellation callback merely because the Future transitioned to cancelled; background work may still be running depending on APIs and cancellation implementation.

For interruptible tasks, handle InterruptedException, restore interrupt status when appropriate, and still clean up in finally.

## 21. When Enqueue Fails, Release the Newly Retained Reference

Example transferring a buffer into a bounded queue:

~~~java
ByteBuf retained = source.retainedDuplicate();

if (!queue.offer(retained)) {
    retained.release();
    throw new RejectedExecutionException("Buffer queue is full");
}

// Queue has taken ownership of retained.
~~~

After offer() succeeds, the producer does not release the transferred reference. The queue/consumer must release when finished processing or when the queue drains.

If the queue can shut down concurrently with offer, synchronize accepting/closing state so no buffer is enqueued after the final drain. A plain concurrent queue does not solve shutdown lifecycle by itself.

## 22. Draining Queues on Cancellation or Shutdown

When a pipeline cancels, queues may still hold buffers not yet taken by consumers. The queue owner must stop accepting new items, then drain remaining items and release each per ownership.

~~~java
void discardPendingBuffers(Queue<ByteBuf> queue) {
    ByteBuf buffer;
    while ((buffer = queue.poll()) != null) {
        buffer.release();
    }
}
~~~

This example works only when the queue holds references exclusively owned by the queue. If consumers can poll concurrently, ownership transfers to the consumer upon successful poll and the consumer must release. Never release an item after a consumer has dequeued it.

In production, coordinate shutdown with producers/consumers so no enqueues occur after draining completes.

## 23. Do Not Hold Buffers in Retry or Fallback Past Lifetime

Retries/fallbacks add branches and complicate ownership:

- If a retry creates a new request, release the old attempt's buffer before or after confirming the old attempt stopped accessing it.
- If fallback reuses payload, copy or retain a dedicated reference per contract.
- If timeout triggers fallback while upstream still runs, do not release buffers still used by upstream.
- If a cache retains a buffer, the cache becomes an owner and needs eviction cleanup.

Never reuse the same ByteBuf after releasing it. If data is needed for retries, keep an independent representation or retain enough references and release each per branch.

## 24. Exceptions During Cleanup and Release Errors

Cleanup itself can throw, such as releasing an invalid reference count or failing lease close. If cleanup is inside finally, exceptions from finally can suppress the original exception if handled carelessly.

For resources whose close() throws checked exceptions, try-with-resources manages suppressed exceptions automatically. ByteBuf.release() does not normally declare checked exceptions, yet can throw runtime errors when ownership is wrong.

When cleaning up multiple resources, ensure a release failure on one resource does not skip cleaning up remaining resources. Collect cleanup exceptions, attach them as suppressed to the original error, and log enough context for investigation.

Do not catch and ignore IllegalReferenceCountException. It often signals a double release or use-after-release that must be fixed.

## 25. Distinguishing release, close, cancel, and dispose

APIs use different verbs:

| Operation | Typical meaning | What it does not guarantee |
|---|---|---|
| release() | Decrement buffer reference count | Does not stop another task using the buffer |
| close() | End lease/stream/resource per API | Does not always free native memory immediately |
| cancel() | Ask publisher/operation to stop emitting or running | Does not auto-release payloads already transferred to consumers |
| dispose() | Close resource per abstraction/framework | Does not replace cleanup for objects with separated ownership |
| retain() | Create extra ownership reference | Does not create a data copy |

Always read the contract of the specific resource type. A close() method on a pooled connection may return a lease to a pool; release() on ByteBuf decrements ref count; cancel() on Subscription stops upstream. Never treat these terms as synonyms.

## 26. Leak Detection in Netty

Netty provides ResourceLeakDetector to detect some unreleased ByteBufs. Detection level can be configured via system properties:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Levels such as SIMPLE, ADVANCED, and PARANOID carry different observation costs. PARANOID inspects more thoroughly with substantial overhead; suitable for tests or short-term debugging, not broad production use without evaluating impact.

Leak detection is a diagnostic tool, not an auto-release mechanism. Leak stack traces typically point to where the buffer was allocated or where access hints were recorded; use them to trace ownership and find the terminal path missing cleanup.

## 27. Testing Every Terminal Path

Testing only the happy path is insufficient for resource lifecycles. Test:

| Scenario | Expectation |
|---|---|
| Processing succeeds | Buffer released exactly once |
| Consumer throws exception | finally still releases |
| Executor rejects | Retained reference is released |
| Queue full | Producer releases untransferred reference |
| Timeout before task starts | Pending buffers drained/released |
| Cancel while task runs | Worker stops safely then releases |
| onError/onComplete | Retained buffers and pending queues cleaned up |
| Operator discard | Discard hook releases dropped items |
| Shutdown | No enqueues after drain; pending buffers released |
| Competing terminal callbacks | No double release and no use-after-release |

With Netty, you can assert refCnt() in unit tests on buffers created and owned by the test. Never call refCnt() in production code to replace an ownership protocol; it is state observation, not synchronization.

## 28. Metrics for Buffer Lifecycles

Track both counts and bytes:

- Buffers acquired/created.
- Buffers released.
- Outstanding reference-counted buffers or application-managed lease counts.
- Bytes in-use and bytes pending in queues.
- Queue depth and discarded item counts.
- Executor rejections.
- Cancellations and timeouts per pipeline.
- Netty leak detector reports.
- Direct memory, pooled allocator usage, and process RSS.

Acquire/release counters are useful only if every path is instrumented consistently. If a library allocates internally where the application cannot observe individual buffers, use allocator/framework metrics alongside queue depth and native memory trends.

Never label metrics with buffer IDs or request IDs because cardinality grows unboundedly. Use low-cardinality labels like pipeline name, component, destination group, or payload class.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Releasing only on success path | Leaks on exception/timeout | finally or terminal cleanup by owner |
| Releasing in timeout callback while worker runs | Use-after-release | Worker releases after stopping access |
| Forgetting release on executor rejection | Reference leaks | Release in rejection branch |
| Calling queue.clear() on shutdown | Pending buffers stay unreleased | Drain and release each element |
| Using duplicate/slice as new ownership | Root buffer may release prematurely | Use retained variant or copy |
| Releasing inside SimpleChannelInboundHandler | Double release due to autoRelease | Understand autoRelease contract |
| Not releasing in ChannelInboundHandlerAdapter | Inbound message leaks | Release after consume or forward ownership |
| Using doFinally to release all items | Misses emitted buffers or pending queues | Clean up per owner and via discard hook |
| Cancelling subscription while abandoning received buffers | Buffers stay retained | Dedicated consumer/queue cleanup |
| Using safeRelease to mask bugs | Hides double releases | Fix ownership and release pairing |
| Using ByteBuf after release | IllegalReferenceCountException or corrupted data | Do not use after ownership ends |

## 30. Workflow for Designing Error-Path Release

1. **Inventory resources:** ByteBuf, DataBuffer, leases, queue items, streams, or native buffers.
2. **Identify contracts:** which APIs transfer ownership, which only borrow.
3. **Map owners:** producer, handler, queue, worker, subscriber, or framework.
4. **Mark transfer points:** successful enqueue, retained view, callback, or outbound write.
5. **Define terminal paths:** success, error, timeout, cancel, reject, and shutdown.
6. **Assign a single cleanup owner:** every reference has exactly one owner responsible for release.
7. **Handle races:** never release while workers still access; synchronize state transitions.
8. **Clean up discards:** configure hooks for supporting operators and drain custom queues.
9. **Test:** all terminal branches and competing races.
10. **Observe:** ref-count errors, leak detector, outstanding bytes, and native memory.

## 31. Review Checklist

- [ ] Determined whether buffers use reference counting or rely on GC.
- [ ] Every reference has exactly one owner responsible for release.
- [ ] All success, exception, timeout, cancellation, and rejection paths perform cleanup.
- [ ] Never release a buffer while workers or consumers still access it.
- [ ] Ownership transfers to queue/task only after enqueue succeeds.
- [ ] Pending queues are drained and released on cancel/shutdown.
- [ ] Duplicate/slice properly retained when outliving original owner lifetime.
- [ ] Checked autoRelease behavior on Netty handlers.
- [ ] Configured discard hooks for supporting operators/frameworks.
- [ ] Not using doFinally in place of per-item cleanup.
- [ ] Not confusing subscription cancel with releasing already-received payloads.
- [ ] Never using buffers after release or returning leases to pools.
- [ ] Completion/cancel races have one deterministic cleanup owner.
- [ ] Tests cover exception, timeout, reject, cancel, discard, and shutdown.
- [ ] Environment-appropriate leak detection and metrics are in place.

Releasing on error, timeout, and cancellation paths is part of the ownership contract, not an afterthought after business logic. For every buffer, identify a single owner at any point in time, transfer ownership explicitly on enqueue or dispatch, and ensure the final owner releases only once all access stops. Combining try/finally, discard hooks, queue draining, cancellation coordination, and leak detection prevents both native memory leaks and double-release/use-after-release bugs.
