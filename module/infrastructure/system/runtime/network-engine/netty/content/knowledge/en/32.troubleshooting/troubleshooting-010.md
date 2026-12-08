# Leak Warnings and Tracing Reference Retention Paths

In Netty, many objects carrying network data such as `ByteBuf` and `ByteBufHolder` use reference counting for memory management. This mechanism enables Netty to reuse memory regions efficiently, especially with direct buffers and pooled allocators. In return, every processing branch must clearly specify who owns a reference and when release responsibility is handed off. A single branch forgetting `release()`, holding a buffer in a queue too long, or mishandling an error path can keep memory retained even when the application no longer needs that data.

This lesson focuses on reading leak warnings, reconstructing the lifecycle of a `ByteBuf`, finding where ownership is lost, and fixing bugs without introducing double releases or use-after-release errors. This skill is essential when building asynchronous clients/servers with Netty, where data passes through EventLoops, pipeline handlers, codecs, background tasks, and callbacks that can complete at different times.

## 1. Understanding Leak Warnings Correctly

A reference-counted object typically starts with `refCnt()` equal to 1. Each `retain()` increments the reference count; each `release()` decrements it. When the count drops to 0, the object releases the resource it manages. For `ByteBuf` allocated from an allocator, the resource may be heap or direct memory managed by the allocator/pool.

A leak occurs when the application fails to bring the count to 0 and no useful Java references remain to continue calling `release()`. The memory therefore stays retained under reference counting. The Garbage Collector manages Java object lifecycles, yet it does not replace Netty's `release()` calls. Consequently, a `ByteBuf` can no longer be in use by the application while its underlying memory has not been returned to the allocator.

A typical warning looks like `LEAK: ByteBuf.release() was not called before it's garbage-collected`. Exact wording depends on the Netty version and object type. This warning indicates the leak detector observed a tracked resource being garbage-collected without being properly closed. It does not necessarily pinpoint the exact line that forgot to release: the allocation trace usually shows where the resource was created, while recent access records (if enabled) help trace where the resource traveled.

Distinguish these four situations before making fixes:

| Symptom | Common sign | Investigation direction |
|---|---|---|
| Reference leak | Leak detector reports resource garbage-collected before release | Find the final owning branch that failed to release or transfer ownership cleanly |
| Double release | `IllegalReferenceCountException`, count decremented past 0 | Find two places both believing they own the last reference |
| Use-after-release | Accessing a buffer with `refCnt()` equal to 0 or already released | Find code using data after handoff or after the handler returned |
| Retaining resources too long | Not necessarily a leak report, yet live buffer count or direct memory climbs | Inspect queues, caches, background tasks, and stalled threads |

Leaking and retaining resources too long are related yet not identical. A buffer still validly referenced in a queue may not trigger leak detector warnings, yet if the queue is unbounded or tasks never finish, memory still grows. Conversely, double release normally fails immediately when decrementing the count, rather than appearing as a leak.

## 2. Reading and Configuring ResourceLeakDetector

Netty provides `ResourceLeakDetector` to sample reference-counted resources and log when a neglected resource is detected. Common levels are:

| Level | General behavior | When to use |
|---|---|---|
| `DISABLED` | Disables leak tracking | Use only after carefully assessing impact and ensuring other monitoring exists |
| `SIMPLE` | Samples allocations with low overhead | Default level suitable for many normal runtime environments |
| `ADVANCED` | Samples allocations and records recent access history | Investigating bugs in a reproducible environment where knowing buffer travel paths is needed |
| `PARANOID` | Tracks every created resource | Controlled testing, especially when trying to catch rare bugs |

Names and configuration details can vary across Netty versions. In a test or dedicated diagnostic process, you can set the level programmatically:

```java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.ADVANCED);
```

To maximize detection in an isolated test, use:

```java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

`PARANOID` can significantly increase tracking overhead and log volume. Avoid enabling it broadly in production hoping to catch a bug; reproduce in a test environment or a controlled diagnostic instance. When changing the static level inside a test suite, save the previous level and restore it in `finally` so subsequent tests are unaffected.

When reading logs, focus on these sections:

1. **Resource type and leak message:** identify whether the tracked object is a `ByteBuf`, a holder, or another reference-counted resource.
2. **Allocation trace:** locate where it was allocated. This is the starting point for reconstructing its lifecycle, not necessarily the bug site.
3. **Recent access records:** if the tracking level records history, inspect the last handlers or operations that touched the resource.
4. **Application-supplied hints:** calls to `touch(hint)` can add context such as queue names, decode stages, or background tasks.

Example attaching a breadcrumb when passing a buffer across an async boundary:

```java
ByteBuf retained = input.retainedDuplicate();
retained.touch("queued for asynchronous message processing");
```

`touch()` neither increments nor decrements the reference count, nor does it fix ownership bugs. It only adds diagnostic context when a leak-aware buffer records access trails at the current level. Use short, stable, meaningful hints; avoid putting sensitive request data into logs.

Leak detection relies on sampling and object garbage collection, so warnings may appear long after the buggy code path ran. Do not treat the absence of immediate log warnings right after a request as proof that no leak exists. Combine logs with reference count checks, error-path tests, and memory monitoring over a sufficient time window.

## 3. Reconstructing ByteBuf Lifecycle and Ownership

When tracing a leak, map out the buffer's path as steps with clear owners:

```text
allocate / decode
       |
       v
handler A owns one reference
       |
       +---- consume and release
       |
       +---- transfer to handler B
       |
       +---- retain, then hand to async task
                                  |
                                  v
                         task completes or fails
                                  |
                                  v
                              release
```

At each arrow, answer two questions: which reference is being transferred, and who must release it when work finishes? If you cannot answer, that is the spot in code to examine closely.

### Handlers Receiving Inbound Data

With `ChannelInboundHandlerAdapter`, the handler receives the message and must manage releasing when consuming it. If the handler forwards the message via `ctx.fireChannelRead(msg)`, ownership of the reference passes to the next handler; the current handler must not release afterward once forwarded.

Example handler consuming a `ByteBuf` without forwarding:

```java
public final class InspectAndDiscardHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            if (msg instanceof ByteBuf buf) {
                inspect(buf);
            }
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf buf) {
        // Read data synchronously while the handler owns the message.
    }
}
```

The example above suits cases where the handler genuinely consumes or discards the message. If forwarding is needed, forward exactly once and do not release after handing ownership downstream. When a handler handles only certain message types, unhandled types also need an explicit forwarding or release path.

`SimpleChannelInboundHandler<T>` automatically releases accepted messages after `channelRead0()` finishes by default, making it convenient for synchronous processing:

```java
public final class LoggingHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        logHeader(msg);
        // msg is automatically released by SimpleChannelInboundHandler after the method returns.
    }
}
```

If you need to keep the message after `channelRead0()` returns, call `retain()` or create a retained view before storing or handing it off to another task. Otherwise, auto-release invalidates the buffer while the background task accesses it.

### Handing Buffers Off to Asynchronous Tasks

A common mistake is passing `msg` directly to an executor and letting the handler return. With `SimpleChannelInboundHandler`, the message gets auto-released; with other handlers, ownership may be transferred or freed elsewhere. The background task can then read a buffer with zero references remaining.

Create a retained reference for the task, then release it in `finally` when the task finishes:

```java
public final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor executor;

    public AsyncHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ByteBuf taskBuffer = msg.retainedDuplicate();
        try {
            executor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException e) {
            // Executor rejected the task: the task never assumed ownership of the buffer.
            taskBuffer.release();
            throw e;
        }
    }

    private void process(ByteBuf buffer) {
        // Access the buffer only while the task holds its reference.
    }
}
```

In this example, `retainedDuplicate()` creates a view with independent reader/writer indices while sharing memory and reference count with the original buffer; the retained operation increments the reference count. `SimpleChannelInboundHandler` then releases its inbound reference, while the background task releases its received reference. The executor rejection branch must also release because no task took responsibility.

If the executor supports task cancellation, timeouts, or shutdown, ensure any task evicted before running also releases the buffer assigned to it. Do not rely solely on `release()` inside the `Runnable` body while ignoring tasks dropped from a queue before their body ever starts. For application-managed queues, define clearly who cleans up remaining items on channel close or service stop.

### Allocating Buffers and Passing to the Outbound Pipeline

When the application allocates a new buffer to write to a channel, after calling `write()` or `writeAndFlush()` successfully, ownership of the message passes to the outbound pipeline/Netty. Do not release the buffer again on the caller side after handoff. If creation or encoding fails before handoff, the caller remains responsible for releasing the buffer.

A pattern for managing error branches:

```java
ByteBuf response = ctx.alloc().buffer();
try {
    encodeResponse(response);
    ctx.writeAndFlush(response);
    response = null; // Ownership transferred to the outbound pipeline.
} finally {
    ReferenceCountUtil.safeRelease(response);
}
```

After the write call, the variable is set to `null` so the `finally` block frees the buffer only if encoding or handoff failed prior to that point. When an outbound handler creates a new message or holds a message to write later, apply the exact same rule: each reference has exactly one owner at any point in time.

`ReferenceCountUtil.safeRelease()` is useful in certain cleanup branches where a secondary release failure could obscure an earlier error. It does not substitute for proper ownership design. Using `safeRelease()` to mask all failures can hide double releases and broken handoff branches.

## 4. Places Where Reference Trails Easily Get Lost

### Derived Buffers: slice, duplicate, and copy

Not every API producing a new buffer allocates independent memory. APIs like `slice()`, `readSlice()`, and `duplicate()` create views sharing backing memory and reference count with the original buffer; they do not automatically increment the reference count. If the view is kept past the original buffer's release, the view becomes invalid.

APIs like `retainedSlice()`, `readRetainedSlice()`, and `retainedDuplicate()` create views that acquire an additional reference. Each acquired reference must still be released exactly once. `copy()` creates an independent data region with its own reference count lifecycle, at the cost of a memory copy.

| API | Backing memory | Reference count effect | Ownership note |
|---|---|---|---|
| `slice()` / `readSlice()` | Shared with original buffer | Does not auto-increment | Use only while the original buffer's lifecycle is guaranteed |
| `duplicate()` | Shared with original buffer | Does not auto-increment | Independent indices, lifecycle still tied to shared ref |
| `retainedSlice()` / `readRetainedSlice()` | Shared with original buffer | Increments by one reference | Must release the view after use |
| `retainedDuplicate()` | Shared with original buffer | Increments by one reference | Suitable when the view must outlive the current reference |
| `copy()` | Independent memory | Starts with its own count | Must release the copy on its own lifecycle |

A common mistake is calling `slice()`, putting the view into a queue, and letting the original buffer release when the handler exits. The opposite mistake is calling `retainedSlice()` and forgetting to release the view when the queue finishes. Also avoid releasing both the view and the original buffer multiple times under the assumption they have separate counts: views share the same reference count unless the API states otherwise.

### CompositeByteBuf and ByteBufHolder

`CompositeByteBuf` manages the components added to it. When adding components, check the exact API used and Netty's ownership convention: components are handed over to the composite to manage, and when the composite is released, its components are released as well. Do not continue releasing a component whose ownership was transferred unless you explicitly retained an extra reference.

`ByteBufHolder` types, such as messages wrapping a buffer, implement `ReferenceCounted` and delegate lifecycle management to their internal content. When handling a holder, manage the holder through its API; do not arbitrarily release both the holder and its inner buffer as though they were two independent resources. If you must retain the inner content separately, use the appropriate retained API and clearly document who owns the new reference.

### Queues, Caches, and Error Branches

Focus on inspecting these spots in code:

- `Queue`, `List`, map, or cache holding `ByteBuf`/holders after a handler returns.
- Callbacks, `Promise`, `Future`, or background tasks that may never run on timeout, cancellation, executor shutdown, or channel close.
- Exception branches returning early before `release()` or before handing off the message.
- Bounded queues that drop messages when full without releasing them.
- Handlers that forward a message on one branch yet release it in a `finally` covering all branches.
- Buffers retained on enqueue yet never released on dequeue, processing failure, or queue cleanup.
- Custom decoders, aggregators, or handlers holding accumulated data across reads without completing or cleaning up when the channel closes.

For queues, wrap enqueue and release conventions inside an abstraction with clear rules. For instance, if the queue owns the buffer upon successful enqueue, the consumer must release after processing, while failed enqueue paths must release immediately on the producer side. Apply this convention on queue shutdown and item eviction as well.

## 5. Procedure for Tracing a Leak Report

When a leak warning appears, follow this sequence to narrow the scope:

1. **Collect full logs.** Preserve the allocation trace, recent access records, thread name, buffer type, and timestamp. A single truncated log line is rarely enough to reconstruct the path.
2. **Reproduce under control.** Identify the request, protocol frame, payload size, and concurrency that trigger the leak. Use `ADVANCED` for history details; use `PARANOID` only in tests or isolated processes.
3. **Start from the allocation trace.** Locate where the buffer was created or codec-allocated. List handlers and services that could receive that resource.
4. **Trace every branch.** For each receiver, check whether it consumes, forwards, retains, enqueues, or derives a view. Audit success, exception, cancellation, timeout, and channel-close branches.
5. **Reconcile retains and releases.** Every `retain()` or retained API call must have a terminal site responsible for releasing it. Every handoff must have a clear receiving owner.
6. **Fix at the ownership boundary.** Add release on the branch that genuinely ends ownership, or retain before handing to longer-lived work. Avoid speculative releases across multiple layers.
7. **Check the opposite error.** After fixing the leak, verify no double release or use-after-release appears, especially with auto-releasing handlers or cancellable tasks.
8. **Rerun tests and observe.** Run reproduction tests, check leak logs, and monitor memory trends under matching load. Leak detection does not replace checking queue bounds and buffer retention times.

A helpful technique is drawing an ownership table for the investigated path:

| Point in flow | Action | Owner after action | Expected release site |
|---|---|---|---|
| Decoder allocates | Creates buffer with initial ref count | Decoder / receiving handler | Consuming handler or downstream handler |
| Handler forwards | `ctx.fireChannelRead(msg)` | Downstream handler | Downstream handler or where it forwards next |
| Handler dispatches to worker | `retainedDuplicate()` then enqueue succeeds | Worker / task | Task `finally` or cancelled-task cleaner |
| Worker completes | Finishes processing | No remaining owner for worker ref | `release()` in `finally` |
| Creates outbound message | `writeAndFlush(msg)` | Outbound pipeline / Netty | Netty during write processing |

This table reveals two symmetric bugs: a reference with nobody responsible for releasing it, or two components both thinking they are the owner and both releasing it.

## 6. Testing Ownership and Release Paths

`EmbeddedChannel` lets you test handlers and pipelines without opening real sockets. For reference counting tests, verify input messages, output messages, buffers held by tasks, and items remaining in queues.

Example test skeleton ensuring leftover messages inside the channel are cleaned up:

```java
ResourceLeakDetector.Level previous = ResourceLeakDetector.getLevel();
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);

EmbeddedChannel channel = new EmbeddedChannel(new MyInboundHandler());
try {
    ByteBuf input = Unpooled.copiedBuffer("hello", CharsetUtil.UTF_8);
    channel.writeInbound(input);

    // Read and assert results per the handler's contract.
    Object inbound = channel.readInbound();
    ReferenceCountUtil.release(inbound);
} finally {
    channel.finishAndReleaseAll();
    ResourceLeakDetector.setLevel(previous);
}
```

This snippet is an illustrative skeleton; real tests must adjust message types and ownership assertions to match the handler under test. If the handler dispatches messages outward via an application queue or executor, `finishAndReleaseAll()` does not automatically free resources held by the application's queues/tasks. Tests must shut down queues, await or cancel tasks via application mechanisms, and release all remaining items.

In addition to leak detection, you can check `refCnt()` at boundaries where ownership contracts are well defined. For example, after a consumer releases a test-managed buffer, verify the reference count reached 0. Do not assert intermediate ref count values while multiple valid handlers or tasks share a buffer; check at points where ownership has ended.

Include dedicated tests for:

- Normal message handling and forwarding across multiple handlers.
- Handler discarding a message or throwing an exception before forwarding.
- Executor accepting a task, rejecting a task, and cancelling tasks on shutdown.
- Full queue, queue closure, and service cleanup of unprocessed items.
- Derived buffers used after the original handler returns.
- Channel closing while messages or tasks still hold references.

## 7. Investigation Example: Leak Appearing Only When Workers Stall

Suppose a handler receives a `ByteBuf`, calls `executor.execute(() -> decode(msg))`, and returns. Under light load, workers run fast so the bug goes unnoticed. When the executor backs up, the handler returns before the worker reads the data. If the handler is a `SimpleChannelInboundHandler`, Netty auto-releases the message after `channelRead0()`, causing the worker to hit `IllegalReferenceCountException`. If code adds `retain()` to avoid that error, yet tasks get evicted from the queue during shutdown without running `finally`, the reference leaks instead.

Investigate across two boundaries. First, on successful enqueue, the task must receive its own reference via a retained API; on enqueue failure, the producer must release that reference. Second, when the task finishes running, it releases in `finally`; when a task is cancelled before running, the cancellation mechanism must release on the task's behalf. Then test normal executor execution, full-queue rejection, and shutdown.

The key insight is that a `finally` inside the task body covers only tasks whose body actually started executing. It does not cover a `Runnable` evicted from a queue before running. Queue ownership design must account for unstarted task lifecycles as well.

## 8. Principles to Prevent Leaks in Netty Code

- Document an explicit ownership contract for every handler: consume, forward, or retain for later processing.
- Use `SimpleChannelInboundHandler` for synchronous processing suited to auto-release; retain whenever extending lifetime past method return.
- Use `try/finally` for references currently owned by the code, especially when exceptions occur.
- When enqueuing or dispatching to an executor, cover successful acceptance, rejection, cancellation, and shutdown.
- Distinguish reference-sharing view APIs from retained APIs; never assume a new Java object has an independent ref count.
- Annotate with `touch(hint)` at hard-to-trace boundaries during investigation, without treating hints as lifecycle management.
- Never use `safeRelease()` to mask an unclear ownership model.
- Combine leak detection with reference count tests, exception/cancellation tests, and queue/direct-memory monitoring.

When a warning appears, start at the allocation trace, follow every handoff, and find the last component responsible for the reference. When every reference has a single owner and every exit branch has a matching release, leak investigations become systematic—and the risk of turning a leak fix into a double release or use-after-release drops substantially.
