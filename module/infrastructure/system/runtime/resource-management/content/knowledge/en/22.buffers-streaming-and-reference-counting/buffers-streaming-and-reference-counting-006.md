# Buffer Ownership Across Asynchronous Pipelines

In an asynchronous pipeline, a producer may finish generating data and return before the consumer actually reads or transmits it. If the producer reuses the buffer immediately after enqueuing, the consumer may read overwritten new data instead of the old payload. If the producer frees the buffer before the completion callback, the consumer may access memory already returned to a pool. Conversely, if each stage retains buffers without clear release rules, heap/direct memory climbs and pools exhaust even though work has finished.

The core issue is **ownership**: who is responsible for keeping the buffer valid, who is permitted to mutate contents, and when ownership is transferred or terminated. In pipelines with multiple stages, callbacks, retries, fan-out, and cancellation, an explicit ownership contract is required at every asynchronous boundary.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, limit load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus here is managing buffer lifetimes across pipelines to avoid use-after-release, double release, mutation races, and memory leaks.

## 1. Why Does Ownership Matter in Async Pipelines?

A pipeline typically consists of these steps:

~~~text
Producer -> Encode -> Queue -> Worker -> Network/File I/O -> Completion
~~~

These steps can execute on different threads and finish at different times. The producer may enqueue a buffer and immediately handle another request; a worker reads the buffer later; a network write may finish inside a callback long after the send method returned.

Without defined ownership, four common bugs occur:

- **Use-after-release:** a consumer reads a buffer after the owner already returned it to the pool or released the final reference.
- **Mutation race:** a producer overwrites or alters memory while a consumer is reading it.
- **Double release:** two stages both believe they are the final owner and free the same resource twice.
- **Leak:** a stage retains a reference/lease after work ends, preventing the buffer from returning to the pool.

With direct buffers or buffer pools, ownership bugs can drive up native memory in ways heap dumps do not fully show. With heap buffers, leaks can retain large object graphs and increase GC pressure.

## 2. Distinguishing Buffer, View, and Backing Memory

In Java NIO, `ByteBuffer` has position, limit, capacity, and mark. These properties govern how a view reads/writes, yet do not always represent independent memory.

| API | Memory region | Position/limit state |
|---|---|---|
| `duplicate()` | Shares backing buffer contents | Independent position/limit |
| `slice()` | Shares remaining content region | New view starting at current position |
| `asReadOnlyBuffer()` | Shares contents, read-only view | Independent position/limit |
| `ByteBuffer.allocate()` | New heap memory region | New buffer |
| `ByteBuffer.allocateDirect()` | New direct memory region | New buffer |
| `ByteBuffer.wrap(array)` | Shares the passed array | Buffer view over that array |

`duplicate()` and `slice()` do not copy bytes. Mutating contents through one view is visible through another view. `asReadOnlyBuffer()` blocks writes through that view itself, yet other code can still mutate backing storage through a writable view.

Therefore, do not treat duplicate/slice as an independent copy for handing off to another thread if the producer might still mutate contents. To get an independent snapshot, copy into new memory or transfer backing storage ownership under an explicit contract.

### 2.1. Position/limit Is Not Ownership

Two views can have different positions while still pointing to the same memory region. Calling `clear()`, `flip()`, or `compact()` on one view does not necessarily alter another view's position; however, if both views access contents, mutations can still race.

`ByteBuffer` is not designed for multiple threads to concurrently mutate state or contents without synchronization. Creating `duplicate()` separates position/limit—it does not make contents thread-safe.

### 2.2. Pooled Buffers Have Dedicated Leases

If a buffer comes from a pool, returning the buffer normally ends the lease. A live `slice()` can still reference the root buffer's backing storage. If the pool reuses backing storage while a slice is still used by a consumer, data will be overwritten.

Consequently, the root memory lease must outlive the longest lifetime of every view using it. If multiple consumers hold views concurrently, use reference counting or a join/completion mechanism to know when all have finished.

## 3. Ownership, Borrowing, and Sharing

There are three ways to pass a buffer across a boundary:

| Mechanism | Meaning | Responsibility |
|---|---|---|
| Transfer ownership | Current stage transfers ownership to the next stage | Sender stops using it; receiver is responsible for release |
| Borrow | Another stage borrows read/write access within a defined scope | Borrower must not retain the buffer past scope end |
| Shared ownership | Multiple stages concurrently retain usage rights | Each owner holds its own reference/lease and releases once |

Transfer is usually simplest for linear pipelines. Borrow suits synchronous calls. Shared ownership requires reference counts, lease tokens, or equivalent lifetime tracking.

Document rules directly in the API:

1. Does the receiving function take ownership?
2. If taking ownership, may the caller continue using the buffer?
3. If only borrowing, what is the maximum call lifetime?
4. If sharing, how does each consumer acquire its reference?
5. Who releases when enqueue fails, a task is rejected, or an operation is cancelled?
6. Who releases if a callback never fires due to shutdown or framework failure?

Never leave answers to caller guesswork.

Ownership transfer also requires **safe publication**. Use thread-safe queues, `Executor`, completion stages, or synchronization with a memory-visibility contract so writes made before submission are visible to consumers. An unsynchronized custom queue may pass the reference without guaranteeing visibility. After handoff, the producer must stop mutating unless the contract explicitly permits synchronized shared mutable state.

## 4. Transferring Ownership Through an Async Queue

With an async queue, successful enqueue is normally the ownership transfer point:

~~~text
Before enqueue:
Producer owns buffer

Enqueue accepted:
Producer transfers ownership to queue

Worker dequeues:
Queue transfers ownership to worker

Worker completes:
Worker releases buffer or transfers to next stage
~~~

If enqueue is rejected, ownership remains with the producer; the producer must release or retry per policy. Never both return a buffer to the pool and leave it inside the queue.

An API can make the contract explicit:

~~~java
// Returns true if the queue takes ownership and will release after processing.
// Returns false if the caller retains ownership of the buffer.
boolean offerOwned(BufferLease lease);
~~~

API names and documentation must clarify exception behavior. If the queue takes ownership before throwing, the caller must not release again. A clean contract is transferring ownership only upon successful return; if rejected/thrown prior to acceptance, ownership stays with the caller.

### 4.1. Example with a Bounded Queue

~~~java
boolean submit(BufferLease lease) {
    if (!queue.offer(lease)) {
        return false; // Caller still owns lease.
    }
    return true; // Queue took ownership.
}

void workerLoop() {
    BufferLease lease = queue.take();
    try {
        process(lease.buffer());
    } finally {
        lease.close(); // Worker releases after processing.
    }
}
~~~

This is pseudocode using `BufferLease` to express ownership; `BufferLease` must be implemented per the application's pool/reference-count contract. In production, also handle interruption, queue shutdown, task exceptions, and draining the queue so every accepted lease has a cleanup path.

## 5. JDK ByteBuffer Has No Built-In Reference Counting

`ByteBuffer` does not provide `retain()`/`release()` like some networking libraries. For heap buffers, GC reclaims objects once unreferenced. For direct buffers, native memory reclamation time cannot be controlled via `ByteBuffer.close()` because the standard API lacks such a close method; reclamation depends on JVM/implementation internals and Cleaner/GC.

If using a direct buffer pool, the pool normally hands out a dedicated wrapper/lease. Callers must return the lease through the pool API rather than assuming leaving scope releases it.

A simple ownership-transfer pattern:

~~~java
BufferLease lease = bufferPool.acquire();
try {
    fill(lease.buffer());
    if (queue.offer(lease)) {
        // Queue owns the lease from here on.
        lease = null;
    }
} finally {
    if (lease != null) {
        lease.close();
    }
}
~~~

The example assumes `queue.offer()` takes ownership only when returning `true` and does not retain the lease if returning `false` or throwing an exception. If the queue API has a different contract, adjust cleanup accordingly. Setting the `lease` variable to `null` only signals ownership transfer; it is not memory management by itself.

## 6. How Does Reference Counting Work?

Reference counting tracks how many owners still hold permission to use a memory region. Upon creation, ref count typically starts at 1. Before sharing with an additional owner, increment the count prior to handoff. Each owner releases exactly once when done. When the count hits 0, backing storage can be freed or returned to the allocator.

Example:

~~~text
Allocate buffer: refCnt = 1 (Producer)
        |
        | retain for Worker A
        v
refCnt = 2
        |
        | retain for Worker B
        v
refCnt = 3
        |
        +---- Producer release ----> refCnt = 2
        |
        +---- Worker A release ----> refCnt = 1
        |
        +---- Worker B release ----> refCnt = 0
                                      |
                                      v
                              Storage reclaimable
~~~

Key invariants:

- Never hand off to a new owner before retaining/reserving a reference for that owner.
- Every retain must have exactly one matching release.
- Never release the same lease twice.
- Never read/write after an owner has released its reference.
- Never use `refCnt()` as a synchronization lock or check-then-release across threads.

Reference counts may be atomic in libraries, yet that does not make buffer contents thread-safe. It only manages storage lifetime; synchronizing byte accesses remains the application's responsibility.

## 7. Netty ByteBuf: retain, release, and Derived Views

Netty `ByteBuf` supports reference counting. APIs like `retain()` increment the reference count; `release()` decrements it. When the count hits 0, the buffer returns to the allocator/pool or is freed per implementation.

Views like `slice()` and `duplicate()` share memory and the reference count. Retained variants like `retainedSlice()` and `retainedDuplicate()` create views while incrementing the reference count so the view can live independently across a new ownership boundary.

Never assume every view-creating API auto-retains. Read the specific method contract:

| API | Lifetime effect |
|---|---|
| `slice()` / `duplicate()` | Creates derived view without adding an ownership reference |
| `retainedSlice()` / `retainedDuplicate()` | Creates derived view and increments reference count |
| `retain()` | Increments reference count for a new owner |
| `release()` | Returns the current owner's reference |
| `touch(hint)` | Can attach a hint for leak detection; does not alter ownership |

### 7.1. Passing ByteBuf to an Async Worker

In this example, the handler extends `SimpleChannelInboundHandler<ByteBuf>`, which by default releases the inbound message after `channelRead0` completes. The worker needs the data after the handler returns, so it creates a retained view prior to submission:

~~~java
final class DecodeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor worker;

    DecodeHandler(Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ByteBuf workerView = msg.retainedDuplicate();

        try {
            worker.execute(() -> {
                try {
                    decodeAndStore(workerView);
                } finally {
                    workerView.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Task not accepted: handler returns the newly retained reference.
            workerView.release();
            throw rejected;
        }
    }
}
~~~

`retainedDuplicate()` creates a view with independent indices and increments the reference count on shared storage. When `channelRead0` finishes, `SimpleChannelInboundHandler` releases the original inbound reference; the worker view stays valid because it holds its own reference. When the worker finishes, `finally` releases the worker's reference.

The example assumes the executor follows the standard contract: if `execute()` throws `RejectedExecutionException`, the task was neither accepted nor executed. For custom executors with different semantics, an explicit handoff contract is required. Once the task is accepted, the worker is the owner and must release even if decoding throws an exception.

### 7.2. When Handlers Do Not Auto-Release

With `ChannelInboundHandlerAdapter`, the handler is responsible for releasing or forwarding the inbound message per Netty ownership rules. Never copy a `SimpleChannelInboundHandler` pattern onto an adapter and forget to release the original inbound reference.

Always determine which component owns the message at each callback. A handler may:

- Forward the message to the next handler, transferring ownership.
- Consume the message and release it.
- Retain a reference for async work, then release the initial incoming reference per handler contract.

Never both forward ownership and release as if the message were consumed.

## 8. Fan-Out: One Buffer, Multiple Consumers

Fan-out happens when one payload goes to multiple branches: logging, parsing, compression, persistence, or multiple subscribers. Each branch must hold its own usage permission.

With reference-counted buffers:

1. Create a retained view/reference for each branch before submission.
2. Deliver each reference to its corresponding branch.
3. Each branch releases in `finally` upon completion.
4. If a branch is rejected, release the reference reserved for that branch.
5. The producer releases its initial reference after all handoffs finish.

~~~java
ByteBuf logView = source.retainedDuplicate();
ByteBuf parseView = source.retainedDuplicate();

submitOwned(logQueue, logView);       // Queue takes ownership if accepted.
submitOwned(parseQueue, parseView);   // Second queue takes ownership.

source.release(); // Producer returns initial reference after handoffs.
~~~

`submitOwned` in the example is a helper that must define a contract: if the queue rejects before taking ownership, the helper must release the view or hand responsibility back to the caller; never drop the reference. If the first submission succeeds and the second fails, the first branch still owns its reference; the second branch must clean up independently.

If multiple branches need to mutate contents, retained views do not create copies. Branches will observe each other's mutations. When isolation is needed, copy the data for any mutating branch or use an immutable payload.

## 9. Async Network/File Writes: Hold Buffers Until Completion

A send method may return before I/O completes. The buffer must remain valid and un-reused throughout the operation.

### 9.1. Non-Blocking SocketChannel

With `SocketChannel` in non-blocking mode, `write(buffer)` performs a synchronous write attempt to the channel, which may write partially or return 0. Upon return, the buffer still belongs to the caller; the caller keeps the `remaining()` portion and registers `OP_WRITE` to continue sending later.

Never release the buffer simply because the first `write()` returned. Release only when the buffer is fully consumed or the connection closes and remaining bytes are discarded.

### 9.2. AsynchronousSocketChannel and AsynchronousFileChannel

With async APIs taking a `ByteBuffer` and a completion handler/future, the buffer is in use by the running operation. Never mutate, clear, compact, reuse, or return the buffer to a pool until the operation completes per API contract.

If a write completes partially, the remainder must still be sent. Serialize writes on the same channel per API contract; never launch concurrent writes against the same buffer.

Pseudo-flow:

~~~text
Acquire buffer lease
      |
Fill and flip
      |
Start async write
      |
      +---- success, bytes remain ----> schedule next write
      |
      +---- success, no bytes remain -> release lease
      |
      +---- failure/cancel -----------> wait until operation is quiescent,
                                       then release/cleanup once
~~~

For asynchronous operations, the completion callback is a critical boundary. If an API can invoke callbacks for both success and failure, use a single state/owner to guarantee cleanup runs exactly once. If a timeout only tells the caller to stop waiting while underlying I/O keeps running, do not recycle the buffer yet.

## 10. Cancellation and Timeout Do Not Automatically End Ownership

Cancelling a `Future` or timing out a request does not necessarily stop an operation actively using a buffer. The operation may:

- Already be inside native I/O, finishing only when the OS returns.
- Be executing a callback on an executor.
- Be sitting in a queue not yet picked up by a worker.
- Be cancelled, with its cleanup callback not yet executed.
- Lack true interruption/cancellation support.

Therefore, ownership must be tied to actual operation state, not merely Future state.

A safe procedure:

1. Mark the task to reject incoming data.
2. Request cancellation through the supported API.
3. If not yet picked up, the queue owner removes the task and cleans up.
4. If already running, wait for the worker/I/O to finish or confirm abort.
5. Release the lease/reference only once no consumer accesses the buffer.
6. Flag pending cleanup if the operation cannot stop within the deadline.

Never let a request timeout release a buffer while a worker is still reading it. That causes use-after-release even though the caller already saw a timeout error.

## 11. Retries: Retain or Transfer Ownership?

Retries often require keeping the payload to try again, yet should not accumulate unbounded references per retry attempt.

Pick one of two models:

- **One owner holds the payload:** the retry scheduler retains the lease until success, permanent failure, or retry budget exhaustion.
- **Each attempt gets its own lease:** the scheduler retains/clones a reference before each attempt and releases after that attempt ends.

When an attempt fails, know whether the buffer remains intact and replayable. If the operation mutated position/content or already sent part of a stream, retrying the raw buffer may be wrong. Use an immutable source, a duplicate view with its own position, or reconstruct chunks from the source.

Bound retry counts, deadlines, and payload bytes held in retry queues. Never keep large payloads indefinitely when backends fail; spill to durable storage or fail per policy if business rules allow.

## 12. Streaming and Chunk Ownership

For large files or response streams, do not materialize the entire content into a single buffer. Use bounded chunks:

~~~text
Read source chunk
      |
Acquire bounded buffer
      |
Fill chunk
      |
Transfer lease to async consumer
      |
Wait for completion / backpressure
      |
Reuse buffer after release
      |
Read next chunk
~~~

Read the next chunk only when pipeline capacity allows. If the producer reads faster than the consumer, chunk queues grow and pin many buffers. Backpressure must propagate back to the read source: pause file/network reads, reduce demand, or reject early.

Bound all of:

- Number of in-flight buffers.
- Total in-flight bytes.
- Maximum size per chunk.
- Number of tasks waiting on callbacks.
- Buffer hold duration.

Bounding buffer count without bounding bytes can still retain excessive memory if chunk sizes are large. Conversely, a byte budget without an item cap allows thousands of tiny buffers to create object overhead.

## 13. Bounded Queues and Memory Budgets

Every waiting buffer holds a slice of heap/off-heap memory. Calculate total pending bytes:

\[
\text{inFlightBytes}
=
\sum_{\text{owned buffers}}\text{capacity or retained bytes}
\]

Choose `capacity` or `remaining` based on the memory truly retained. With pooled buffers, a small slice can pin a large backing allocation; charge retained allocation size rather than logical slice bytes alone. If multiple views reference one backing allocation, count that physical region once in the memory budget, even though each view still has its own lease/reference lifetime.

Admission control should reserve byte budget before allocating large buffers or reading chunks into memory. Checking only after the producer materializes the payload consumes heap before the queue rejects it.

When budget is exhausted:

- Pause the producer.
- Wait for consumers to release buffers.
- Reject new tasks with a retryable overload error.
- Drop/coalesce data only when semantics permit.
- Never allocate extra buffers to buffer waiting buffers.

Queues must be bounded in both item count and bytes. Set a deadline on admission wait times so tasks do not hold request contexts indefinitely.

## 14. Buffer Pooling and State Reset

Before returning a buffer to a pool, confirm:

- No consumer retains a view or reference.
- No async I/O is reading/writing the buffer.
- The buffer is not attached to any callback or queue.
- Position/limit are reset per pool contract.
- Sensitive contents are cleared if required by security.
- Direct/reference-counted memory is released via the proper API.

Never reset `position`, `limit`, or overwrite contents while another consumer is still using the buffer. State reset does not solve lifetime; ownership termination must be confirmed first.

With pooled ByteBuffers, a returned buffer can be handed to another request immediately. A stale reference from an old task will then read the new request's data, causing elusive bugs and potential cross-tenant data exposure.

## 15. Exceptions, Rejection, and Shutdown

Every exit path needs cleanup:

| Scenario | Responsible owner |
|---|---|
| Enqueue succeeds | Queue/worker takes ownership per contract |
| Enqueue rejected | Producer keeps ownership and releases or retries |
| Worker succeeds | Worker releases or transfers onward |
| Worker throws exception | Worker releases in `finally` |
| Executor rejects task | Submitter releases the reference reserved for the task |
| Async I/O succeeds | Completion handler releases once data is exhausted |
| Async I/O fails | Operation owner cleans up after I/O stops using buffer |
| Cancellation while queued | Queue/cancellation coordinator removes task and cleans up |
| Shutdown | Coordinator drains queue, awaits active operations, and releases resources |

On shutdown, do not simply call `queue.clear()` if the queue owns buffers. Poll each item and release its lease/reference. If workers are processing, wait for them to finish or abort per contract before cleaning up.

Avoid running cleanup in both a cancellation handler and a completion callback without a guard. Use an ownership state or atomic terminal transition so only one branch executes release.

## 16. Metrics and Diagnosing Buffer Leaks

Monitor:

| Group | Metric |
|---|---|
| Capacity | Pooled buffers total/idle/in-use |
| Memory | Heap, direct memory, pooled allocator bytes |
| Pipeline | In-flight buffers, in-flight bytes, queue depth |
| Lifetime | Buffer hold duration p50/p95/p99, oldest outstanding lease |
| Reference count | Retain/release imbalance or leak detector reports if framework-supported |
| Throughput | Bytes produced/consumed per second |
| Backpressure | Producer pause duration, rejected enqueues, admission wait |
| Async I/O | Pending writes, completion latency, cancelled operations |
| Cleanup | Release count, double-release errors, shutdown leftovers |

If heap stays flat while direct memory climbs, inspect direct buffer pools, Netty allocators, and unreleased leases. If in-use buffer count climbs alongside queue depth, check slow consumers or stalled callbacks. If buffer count stays steady while memory grows, inspect retained allocation sizes and views pinning large backing storage.

In Netty, enable leak detection at an environment-appropriate level to catch unreleased buffers. Leak detectors have overhead and level-dependent sampling; they do not replace ownership contracts or production metrics.

## 17. Testing Ownership Across All Exit Paths

Test more than the happy path. At every stage, verify:

1. Enqueue succeeds and the worker releases exactly once.
2. Queue is full and the producer retains cleanup responsibility.
3. Executor rejects right after retain.
4. Worker throws an exception.
5. Fan-out with one branch succeeding and one branch rejected.
6. Async write completes partially and continues.
7. Async write fails or channel closes.
8. Timeout occurs while I/O is still running.
9. Cancellation before a worker picks up the task.
10. Cancellation while a worker is reading the buffer.
11. Shutdown while the queue still has items and while I/O is pending.
12. Buffer returns to pool and is reissued to another consumer; no stale references remain.

Use poison patterns or sequence numbers in tests to catch premature mutation/reuse. For reference-counted buffers, verify counts eventually reach 0 with no `IllegalReferenceCountException`; do not rely on a point-in-time `refCnt()` check alone to prove thread safety.

## 18. Common Mistakes

1. **Reusing buffer immediately after enqueue:** async consumers may read overwritten data.
2. **Treating `duplicate()`/`slice()` as deep copies:** views still share backing storage.
3. **Thinking read-only views make data immutable:** other views can still mutate shared memory.
4. **Releasing immediately on Future cancel:** underlying operations may still use the buffer.
5. **Retaining after submission:** worker may run and release before retain executes.
6. **Forgetting to release on executor rejection:** reference is retained, yet the task never runs.
7. **Releasing in both callback and cancellation paths:** double release.
8. **Using ref count as thread synchronization:** reference counts do not protect contents.
9. **Not cleaning queues on shutdown:** buffers stay pinned even after workers stop.
10. **Bounding only item count:** total bytes can breach the memory budget.
11. **Bounding only logical bytes:** small slices can pin large backing allocations.
12. **Copying payloads at every stage:** unnecessary allocation and memory bandwidth cost.
13. **Sharing mutable buffers across fan-out branches:** mutation races and inconsistent data.
14. **Returning pooled buffers while views remain alive:** other requests can overwrite memory old consumers read.
15. **Not measuring hold duration:** hard to spot stages holding buffers abnormally long.

## 19. Ownership Checklist for Asynchronous Pipelines

- Every buffer/lease has an explicit owner at every point in time.
- APIs document transfer, borrow, or shared ownership.
- Enqueue transfers ownership only upon confirmed acceptance.
- Queue rejection and executor rejection have clear cleanup paths.
- ByteBuffer views are recognized as sharing backing storage.
- Never mutate/recycle buffers while async consumers still use them.
- Reference-counted buffers retain before handoff and release exactly once.
- Each fan-out branch holds its own reference/lease.
- Async I/O keeps buffers alive until completion, including partial writes.
- Timeouts/cancellations are not treated as operation termination if I/O keeps running.
- Retries have explicit ownership and byte budgets.
- Queues are bounded in both item count and bytes.
- Producers apply backpressure before allocating large payloads.
- Shutdown drains queues and handles pending operations before cleanup.
- Metrics monitor in-flight bytes, hold duration, direct memory, and release failures.
- Tests cover success, exceptions, rejections, cancellation, fan-out, and shutdown.

Clear ownership turns buffers into resources with controllable lifetimes across asynchronous pipelines. When every handoff identifies the new owner, every reference has exactly one release, producers respect backpressure, and buffers are reused only after true completion, applications avoid use-after-release, mutation races, double release, and heap/off-heap memory leaks.
