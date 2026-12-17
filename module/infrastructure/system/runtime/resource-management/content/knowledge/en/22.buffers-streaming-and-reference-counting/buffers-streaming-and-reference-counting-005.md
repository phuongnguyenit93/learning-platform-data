# Slice, Duplicate, and Underlying Memory Sharing Relationships

Java NIO allows creating multiple views over the same data region. One view can expose a small segment via slice(), another can read the entire region via duplicate(), and a read-only view can share data while blocking writes through that view itself. Views have independent position, limit, and mark, yet byte mutations in the shared memory region remain visible from other views.

This is an efficient way for parsers, codecs, and streaming pipelines to share data without copying every field or frame. However, a view is not an independent copy. Retaining a small slice can keep a large backing array or direct allocation alive; writing through one alias can alter data another consumer is reading; and view lifetime management must follow the memory owner.

A related concept is reference counting in libraries like Netty. JDK ByteBuffer has no retain()/release() and uses no public reference count. Netty ByteBuf has explicit reference counting; derived views typically share the counter with the root buffer. Therefore, you must know which views merely share the reference count and which increment the counter so ownership can be safely transferred across threads or asynchronous callbacks.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps learners understand the relationship between views and underlying memory, control heap/direct memory, avoid unnecessary copies, prevent use-after-release, and build streaming pipelines with clear backpressure and cleanup.

## Learning Objectives

After this lesson, learners will be able to:

- Explain Buffer position, limit, and capacity.
- Distinguish slice(), duplicate(), and asReadOnlyBuffer().
- Identify the data region a view shares with the original buffer.
- Distinguish independent cursor state from shared byte contents.
- Understand the effects of flip(), clear(), compact(), and absolute access.
- Handle byte order when creating views over binary data.
- Recognize that a small slice can retain a large backing allocation.
- Distinguish JDK ByteBuffer lifecycles from Netty ByteBuf.
- Use retain()/release() and retainedSlice()/retainedDuplicate() with proper ownership.
- Transfer buffers safely across threads, executors, or streaming pipelines.
- Design backpressure and cap retained byte counts.
- Monitor direct memory, pooled buffers, reference-count leaks, and use-after-release.

## 1. Buffer State: position, limit, and capacity

A Buffer has three indicators governing reading/writing:

- **capacity:** maximum number of elements in the buffer, unchanged after creation.
- **limit:** boundary beyond which reads/writes cannot pass.
- **position:** current index for the next read or write.

For ByteBuffer, these indices are counted in bytes. The following invariant always holds:

\[
0 \le position \le limit \le capacity
\]

Example with position = 4, limit = 7, and capacity = 16:

~~~text
index:       0   1   2   3   4   5   6   7   8 ... 15
             ^               ^           ^           ^
             start           position    limit       capacity
                             |-----------|
                              remaining
~~~

Relative operations such as get(), put(), and bulk read/write advance position. Absolute operations such as get(index) and put(index, value) access by index without changing position; for single-element absolute overloads, index must lie within [0, limit).

### 1.1. Switching from Writing to Reading

A new buffer starts in write mode with position = 0 and limit = capacity. After writing N bytes, position = N. Calling flip() sets limit = N and position = 0 to read the newly written region.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

buffer.flip();
while (buffer.hasRemaining()) {
    consume(buffer.get());
}
~~~

### 1.2. clear() Does Not Erase Data

clear() only sets position = 0, limit = capacity, and discards mark. It does not write zeros over old bytes. If a buffer is reused across tenants or holds secrets, zero its contents per policy before returning it to the pool.

### 1.3. compact() Preserves Unread Bytes

compact() shifts remaining bytes from position to limit to the start of the buffer, places position right after the shifted region, and sets limit = capacity. It mutates the memory region, so every view sharing that region can observe the compaction result.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {1, 2, 3, 4, 5});
buffer.flip();

buffer.get();
buffer.get();
buffer.compact();

// The first two unread bytes were consumed.
// Bytes 3, 4, 5 are moved to the beginning of the buffer.
~~~

Never call compact() while another consumer is reading the same data region without appropriate synchronization/ownership.

## 2. Slice: A View over a Subregion

slice() creates a new buffer whose contents start at the original buffer's current position and extend to its current limit. The new view has:

- position = 0.
- limit = remaining byte count of the original buffer.
- capacity = remaining byte count of the original buffer.
- byte region shared with the original buffer, without copying.

Example:

~~~java
ByteBuffer parent = ByteBuffer.allocate(16);
parent.position(4);
parent.limit(12);

ByteBuffer slice = parent.slice();

// slice: position=0, limit=8, capacity=8
slice.put(0, (byte) 99);

// The byte at index 4 of parent also changes.
byte value = parent.get(4);
~~~

Slice has its own index 0, yet index 0 of slice corresponds to index 4 of parent in this example. Changing slice's position/limit does not alter parent's position/limit; changing bytes in the shared region is visible from both.

### 2.1. Slice with Index and Length

Since Java 13, ByteBuffer provides slice(index, length) to create a view over a specific region indexed relative to the original buffer. This method does not need to mutate the original buffer's position/limit:

~~~java
ByteBuffer field = parent.slice(4, 8);
~~~

Index and length must be valid within the buffer's limit. The new view starts at index 0 with capacity and limit equal to length.

On older JDKs, you can temporarily adjust position/limit and call slice(), but restore state in a finally block or use duplicate() as a temporary cursor to avoid affecting the caller.

### 2.2. Slice Is Useful for Parsing

Suppose a frame consists of a 4-byte header and a remaining payload. A parser can create a payload view:

~~~java
ByteBuffer frame = receiveBuffer.slice();
if (frameLength < 0 || frameLength > frame.remaining()) {
    throw new IllegalArgumentException("Invalid frame length");
}
frame.limit(frameLength);

ByteBuffer header = frame.slice(0, 4);
ByteBuffer payload = frame.slice(4, frameLength - 4);

parseHeader(header);
dispatchPayload(payload);
~~~

Views avoid copying the payload. However, if dispatchPayload retains the view long-term, the receiveBuffer backing memory may not be reusable or reclaimable as planned. Decide whether the payload is processed synchronously, copied to dedicated storage, or protected by a separate lease/reference.

## 3. Duplicate: Independent Cursor over the Same Data Region

duplicate() creates a new buffer sharing the same content, capacity, position, and limit as the original buffer at call time. Both buffers maintain separate cursor state while sharing byte data.

~~~java
ByteBuffer source = ByteBuffer.allocate(16);
source.put(new byte[] {10, 20, 30, 40});
source.flip();
source.position(1);

ByteBuffer reader = source.duplicate();

// Only reader advances position.
byte value = reader.get();

// source still has position = 1.
int originalPosition = source.position();
~~~

Duplicate is helpful when two consumers need to read the same data with separate cursors. It is also useful so a method does not alter the caller's position/limit.

### 3.1. Duplicate Is Not a Snapshot

If one thread writes bytes through source, reader may observe the new bytes. Duplicate does not guarantee a consistent snapshot and does not establish a memory barrier for data shared across threads.

If two threads access the same data region, define ownership, synchronization, or a safe handoff. Independent cursors do not mean independent contents.

### 3.2. Using duplicate to Read Without Modifying the Caller's Cursor

~~~java
static byte[] copyRemaining(ByteBuffer input) {
    ByteBuffer view = input.duplicate();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
~~~

This method does not change input's position. Still, it copies data into a new byte array; duplicate only avoids cursor mutation, not the copy cost of allocating result.

## 4. Read-Only Views

asReadOnlyBuffer() creates a view that forbids writes through that view. Contents remain shared with the original buffer:

~~~java
ByteBuffer writable = ByteBuffer.allocate(8);
writable.put(new byte[] {1, 2, 3, 4});
writable.flip();

ByteBuffer readOnly = writable.asReadOnlyBuffer();
byte first = readOnly.get();

// readOnly.put((byte) 9); // throws ReadOnlyBufferException
~~~

If another writable alias mutates bytes, the readOnly view sees those changes. Read-only only prevents writes via that view; it does not make data globally immutable.

Use read-only views to pass data to read-only consumers when the producer guarantees not to modify the memory while consumers use it. If the producer resumes reusing the buffer, the read-only view can observe mutated data.

## 5. Comparing slice, duplicate, and Read-Only Views

| Method | Data region | Cursor state | Writable through view? | Copies bytes? |
|---|---|---|---|---|
| slice() | Remainder from position to limit | New, position 0 | Yes if source is writable | No |
| slice(index, length) | Specified region | New, position 0 | Yes if source is writable | No |
| duplicate() | Entire buffer region | Copies current position/limit | Yes if source is writable | No |
| asReadOnlyBuffer() | Entire buffer region | Copies current position/limit | No | No |

Views have independent marks not inherited as shared cursor state. Calling position(), limit(), mark(), or reset() on one view does not control other views.

### 5.1. View Byte Order

ByteBuffer has a byte order for interpreting multi-byte primitives like short, int, long, float, and double. View-creation methods such as slice(), duplicate(), and asReadOnlyBuffer() initialize the new buffer's byte order to BIG_ENDIAN per ByteBuffer's contract. If a protocol uses LITTLE_ENDIAN, set order explicitly on each view:

~~~java
ByteBuffer payload = parent.slice()
        .order(ByteOrder.LITTLE_ENDIAN);

int length = payload.getInt();
~~~

Never assume views automatically preserve the byte order configured on the parent buffer. Explicitly set order where fields are parsed.

## 6. Views Do Not Own a Separate Memory Copy

The most critical resource point is that a view is simply a small object describing how to access a data region. It does not create an independent allocation.

### 6.1. A Small Slice Can Retain a Large Allocation

Suppose an application allocates a 64 MiB direct buffer to receive a batch, creates a 1 KiB slice for one record, and stores that record in a cache. The 1 KiB view can keep the reference to the 64 MiB allocation alive. If many small slices are retained across multiple batches, direct memory climbs even though every view has a tiny capacity.

The same occurs with heap buffers: a small slice can keep a large backing byte[] reachable.

When data must outlive the original region:

- Copy only that small segment into an appropriately sized buffer/array.
- Or hold an explicit owner/lease for the whole allocation if avoiding copies.
- Never retain views indefinitely in caches or large object graphs without accounting for retained memory.

### 6.2. Direct ByteBuffers and Native Memory

ByteBuffer.allocateDirect() allocates off-heap memory. Direct buffers can cut some copies in native I/O, but allocation/reclamation is usually costlier than heap buffers and consumes native memory.

JDK ByteBuffer has no portable close() or release(). Direct memory is normally reclaimed per GC/implementation lifecycles; do not rely on System.gc() or internal cleaners as routine management.

A live view can keep the root allocation alive. Therefore, measure direct memory and inspect references to slices/duplicates when investigating rising native memory.

### 6.3. Do Not Confuse View Capacity with Retained Memory

A slice's capacity describes only the region accessible through that view. It does not reveal the size of the root allocation retained by the view. Metrics summing only view capacities can underreport retained memory.

If your application manages an allocator/pool, track:

- Root allocation count and total allocated bytes.
- Total leased bytes.
- Total idle bytes in the pool.
- Live views/leases if measurable.
- Allocation hold duration and copy count.

## 7. Buffer Sharing and Concurrency

Multiple views have separate cursors yet shared contents. This is a common source of races when one thread reads while another thread reuses the buffer.

### 7.1. Safe Handoff

A simple pattern:

1. Producer finishes writing data.
2. Producer stops mutating the memory region.
3. Producer publishes the view through a concurrent queue or handoff mechanism with memory visibility.
4. Consumer reads the view.
5. Consumer signals completion.
6. Owner reuses or releases memory only after step 5.

A concurrent queue or executor submission establishes proper happens-before for reference publication, yet does not stop the producer from mutating contents after publication. The ownership protocol must guarantee the byte region stays immutable while the consumer reads.

### 7.2. Never Share One Mutable ByteBuffer Across Threads

ByteBuffer is not thread-safe. Two threads using the same object can race on position/limit. Duplicate creates separate cursors, yet concurrent writes to overlapping byte ranges still cause data races.

If multiple consumers only read, publish data after writing completes and keep contents immutable until every consumer finishes. If multiple writers must write, partition into non-overlapping regions or synchronize explicitly.

### 7.3. Buffer Pools and Ownership

If a buffer comes from a pool:

- The borrower receives a lease.
- Creating a slice/duplicate does not create a new lease.
- Never return the root buffer to the pool while views remain in use by consumers.
- Once the last consumer completes, the owner returns the buffer per pool contract.
- Never let one consumer release a buffer that another consumer is still using.

For custom pools, use a lease object counting consumers or one-way ownership transfer. Do not infer consumer count from the number of ByteBuffer views in existence.

## 8. JDK ByteBuffer Has No Reference Counting

JDK ByteBuffer and Netty ByteBuf differ in APIs and lifecycles.

| Trait | JDK ByteBuffer | Netty ByteBuf |
|---|---|---|
| Slice/duplicate share contents | Yes | Yes |
| Independent cursor state | Yes | Yes |
| Public reference count | No | Yes |
| retain()/release() | None | Yes |
| Direct memory lifecycle | Mostly GC/implementation-driven | Manageable via allocator and reference count |
| Use after release | No public release concept | Invalid once refCnt reaches 0 |

Never call release() on a ByteBuffer, and do not apply Netty reference-counting rules to infer pure JDK ByteBuffer lifecycles.

### 8.1. JDK ByteBuffer View Lifetime

For heap buffers, views keep backing storage reachable. For direct buffers, views can maintain an attachment to the root region so memory is not reclaimed while views remain live. Applications still have no portable release API to end lifetime early.

Primary mitigations are limiting reference scopes, avoiding long-lived cached views, and copying small slices to decouple lifetimes from large allocations.

## 9. Netty ByteBuf and Reference Counting

Netty ByteBuf uses reference counting to manage pooled/unpooled buffers, especially direct memory. When refCnt drops to 0, the buffer is freed or returned to the allocator pool per implementation.

Operations:

- retain(): increments the reference count and returns the same buffer.
- release(): decrements the reference count; returns true if refCnt reaches 0.
- slice()/duplicate(): create derived views sharing memory and reference count, typically without incrementing the counter.
- retainedSlice()/retainedDuplicate(): create derived views and increment the reference count.

### 9.1. Derived Views Do Not Automatically Add a New Reference

~~~java
ByteBuf root = allocator.buffer(1024);
ByteBuf view = root.slice(100, 200);

// view and root share the reference count.
// slice() does not retain an extra ownership reference.
~~~

If root has refCnt = 1, view observes that same counter = 1. Calling root.release() can drop the counter to 0 and invalidate view.

Never release both root and view as if each object held an independent reference. Release only the exact number of references the code owns/retained.

### 9.2. Retained Views for New Ownership

~~~java
ByteBuf root = allocator.buffer(1024);
ByteBuf child = root.retainedSlice(100, 200);

// refCnt increments by one reference for child.
root.release();

try {
    consume(child);
} finally {
    child.release();
}
~~~

Here child owns a separately retained reference. Releasing root does not destroy the memory while child still holds its reference. Once the consumer finishes, release child to return the reference.

### 9.3. retainedDuplicate()

~~~java
ByteBuf independentCursor = source.retainedDuplicate();
try {
    parse(independentCursor);
} finally {
    independentCursor.release();
}
~~~

retainedDuplicate() creates separate cursor state and increments reference count. Contents remain shared; mutating bytes through one alias still affects the other alias.

### 9.4. readSlice and readRetainedSlice

ReaderIndex-advancing APIs also come in derived/retained pairs:

- readSlice(length): view sharing the current reference count, no retain.
- readRetainedSlice(length): view retaining an additional reference.

Choose based on ownership. If the consumer processes synchronously inside the same handler before the owner releases the buffer, derived slice can work. If handing off to a queue or worker outliving the handler, a retained slice or equivalent reference handoff is generally needed.

## 10. Passing ByteBuf to Async Workers

A common Netty bug is keeping a ByteBuf that the framework auto-releases after the handler returns and passing a view to an executor. The worker later accesses a released buffer.

Safe ownership transfer example:

~~~java
ByteBuf retained = incoming.retainedSlice();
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
~~~

In the example:

- retainedSlice() increments the reference count before handoff.
- The worker owns the new reference and must release it in finally.
- If the executor rejects the task, the caller still owns the reference and must release immediately.
- The original reference is managed by the inbound handler per framework contract.

When using SimpleChannelInboundHandler with default auto-release, the inbound message may be released when channelRead0() returns. Retain before handing the buffer to a worker. If a handler manages release manually, clearly specify who releases the root reference and never release twice.

### 10.1. Never Swallow Release Errors

Release in finally must run across every path:

- Processing succeeds.
- Parsing throws an exception.
- Task is cancelled.
- Executor rejects.
- Pipeline closes or channel becomes inactive.

If a task can be cancelled before starting, the task owner must know which references are held and release them. Calling Future.cancel() alone does not automatically release a ByteBuf captured inside an unexecuted Runnable.

### 10.2. One Reference, One Release Obligation

Simple rule:

- Every successful retain creates one extra release obligation.
- A non-retained derived view creates no extra release obligation.
- Never release the same ownership reference twice.
- Never use a buffer after its final reference is released.

## 11. Streaming, Chunks, and Backpressure

Streaming limits data retained in heap/direct memory. However, if producers generate chunks faster than consumers process them, ByteBuffer/ByteBuf queues can still grow unboundedly.

### 11.1. Bound by Bytes, Not Only Chunk Count

Chunks vary in size. A queue of 100 chunks might hold 100 KiB or many GiB depending on payload. Monitor pending bytes and enforce aggregate bounds.

A pipeline should define:

- Max chunk size.
- Max pending bytes per connection/task.
- Max pending bytes service-wide.
- Bounded queue.
- Producer pause/resume or demand-based flow control.
- Timeout for slow consumers.

### 11.2. Backpressure

When consumers lack capacity:

1. Stop requesting more chunks or pause upstream reading.
2. Keep pending bytes within budget.
3. Resume when consumers release buffers and queues drain.
4. Reject/cancel tasks if hard limits are breached.

Do not hold buffers in unbounded queues just to avoid losing data. If durable buffering is needed, write to disk or a message broker under a dedicated policy.

### 11.3. Buffer Reuse

Buffers can be reused after the last consumer finishes. With JDK ByteBuffer, applications need leases/states to know when no consumers remain. With Netty ByteBuf, reference counts manage lifetimes, yet do not replace backpressure and byte limits.

## 12. Copy or Share?

Zero-copy does not always save overall resources. Sharing views saves CPU copies and new allocations, but can retain large backing allocations longer.

| Scenario | Usually appropriate choice | Rationale |
|---|---|---|
| Synchronous field parsing within one frame | slice | Avoids copy and has short lifetime |
| Multiple parsers needing separate read-only cursors | duplicate or read-only view | Independent cursors, shared data |
| Storing small payload longer than a large batch | copy small payload | Decouples lifetime from large allocation |
| Passing Netty buffer to worker | retainedSlice/retainedDuplicate | Preserves reference across handoff |
| Consumer finishes before owner releases | derived slice | No extra reference needed while ownership remains valid |
| Sensitive data needing zeroing before reuse | Copy or zero dedicated region | Avoids zeroing shared memory while another alias reads |

### 12.1. Calculating Retained Memory

If 100 views of 1 KiB capacity each retain 100 root allocations of 8 MiB, retained memory can be roughly 800 MiB rather than 100 KiB. Actual retention depends on how many root allocations the views span, but the principle is to count retained allocations rather than view capacity alone.

### 12.2. Cost of Copying

Copying costs CPU and memory bandwidth while creating new allocations. However, copying can help:

- Free large root allocations earlier.
- Decouple ownership between producer and consumer.
- Produce immutable data for caches.
- Avoid complex reference-count handoffs.
- Zero regions holding secrets independently without affecting other aliases.

Measure retained memory, allocation rate, GC, direct memory, and throughput before deciding.

## 13. Handling Byte Order and Region Bounds

When a parser creates views:

- Validate frame length before slicing.
- Never allow negative lengths or lengths exceeding remaining.
- Set byte order explicitly on the view.
- Never read fields if remaining is insufficient.
- Use absolute access when cursors must stay untouched.
- Clarify whether the view is writable or read-only.

Example:

~~~java
static ByteBuffer payloadView(
        ByteBuffer input,
        int headerLength,
        int payloadLength) {

    if (headerLength < 0 || payloadLength < 0) {
        throw new IllegalArgumentException("Negative length");
    }
    if (headerLength > input.remaining()
            || payloadLength > input.remaining() - headerLength) {
        throw new IllegalArgumentException("Frame exceeds available bytes");
    }

    ByteBuffer view = input.duplicate();
    view.position(input.position() + headerLength);
    view.limit(view.position() + payloadLength);
    return view.slice().order(input.order());
}
~~~

The function uses duplicate to leave input's position/limit untouched. After slicing, it restores byte order from input because new views default to BIG_ENDIAN. Callers must ensure the data region is not reused by the producer while payloadView remains in use.

## 14. Direct Buffer Pooling and Cleanup

Direct buffers can reduce some copies with native I/O, yet direct buffer pools can retain more native memory longer than normal heap objects.

Monitor:

- Total allocated and active direct memory.
- Root allocation count.
- Total capacity of idle and borrowed buffers.
- Buffers held past lease deadlines.
- Reuse ratio vs. fresh allocations.
- Allocation failures and container memory pressure.

Do not cache small slices if they pin large allocations. If a pool has a byte limit, reservations must charge root allocation size rather than slice capacity alone.

### 14.1. Never Free Direct ByteBuffers via Internal APIs

Pure JDK ByteBuffer provides no public release(). Avoid reflection into Cleaner or calling non-portable internal APIs. Let GC manage lifecycles per JDK contract, shorten reference lifetimes, and consider allocators with explicit release APIs when tight native memory management is required.

### 14.2. Zeroing and Sensitive Data

If a buffer contains credentials, tokens, or tenant data, never return it to a pool while readable aliases remain. Zeroing bytes before reuse is safe only when the owner confirms no consumers remain.

For a slice, zeroing the view clears only the subregion; zeroing the parent affects other views. Read-only views cannot zero themselves, though another writable alias can still modify the data.

## 15. Netty Leak Detection

Netty provides a leak detector for reference-counted objects. Checking levels can be raised in dev/test to spot unreleased ByteBufs. Leak detection incurs overhead and may use sampling, so it does not replace ownership discipline.

When investigating:

- Locate the buffer creation site and every retain.
- Trace every matching release.
- Inspect tasks rejected/cancelled before execution.
- Check exception paths and channel close.
- Check handler auto-release behavior.
- Inspect derived views passed to queues/workers.

Leak detectors can identify where an object was allocated, yet designers must still determine the owner and correct release point.

## 16. Common Mistakes

- **Treating slice as a copy:** bytes remain shared with the root region.
- **Treating duplicate as a snapshot:** bytes can change via another alias.
- **Treating independent cursors as thread-safe:** shared contents can still race.
- **Retaining a small slice from a large direct buffer:** pins the large root allocation.
- **Using a read-only view as immutable data:** another writable alias can still mutate bytes.
- **Assuming byte order is preserved:** new ByteBuffer views default to BIG_ENDIAN.
- **Calling clear() to erase secrets:** clear only resets cursors, not zeroing bytes.
- **Calling compact() while another consumer reads:** shifts shared memory contents.
- **Releasing root ByteBuf while derived views remain in use:** reference count can drop to 0.
- **Calling release() on every view:** non-retained slice/duplicate does not create a new ownership reference.
- **Forgetting to release retainedSlice():** native memory/pooled buffer leaks.
- **Failing to release on executor rejection:** retained reference leaks.
- **Cancelling a Future without freeing captured buffers:** unexecuted tasks still hold references.
- **Unbounded chunk queues:** backpressure is bypassed and memory grows.
- **Counting slice capacity instead of root allocation:** underestimates retained memory.
- **Using internal Cleaner APIs for ByteBuffer:** implementation-dependent and non-portable.

## 17. Workflow for Designing Buffer Views and Ownership

**1. Identify the root region.** Know whether the buffer comes from heap, direct allocation, mapped region, or allocator/pool.

**2. Choose the view.** Use slice for subregions, duplicate for separate cursors, and read-only views for read-only consumers.

**3. Validate bounds.** Check header length, payload length, and remaining before creating a view.

**4. Set byte order.** Configure explicitly on each view if the protocol uses a byte order other than BIG_ENDIAN.

**5. Define lifetime.** Views may only be used while the owner keeps the root region valid.

**6. Thread handoff.** Publish data after writes finish and do not reuse byte regions while consumers read.

**7. Manage reference counts with Netty.** Call retain/retainedSlice before handoff; release exactly once along every path.

**8. Bound streaming.** Use bounded queues, chunk caps, and pending-byte budgets.

**9. Decide copy vs. share.** Weigh retained memory and ownership complexity against copy cost.

**10. Observe.** Measure direct memory, root allocations, retained bytes, reference-count leaks, and buffer hold durations.

## 18. Operations Checklist

- [ ] Understand buffer position, limit, and capacity.
- [ ] Distinguish slice, duplicate, and read-only views.
- [ ] Never assume a view creates a data copy.
- [ ] Cursor state is independent while shared contents are explicitly managed.
- [ ] Bounds validated before slicing frames/payloads.
- [ ] Byte order explicitly set on new views.
- [ ] No small views retained that unintentionally pin large allocations.
- [ ] Buffers published only after producer finishes writing.
- [ ] Producers never reuse memory while consumers read.
- [ ] Buffer pools have owners/leases and byte budgets.
- [ ] Never use clear() as a data-erasure operation.
- [ ] Never compact memory while another alias is reading.
- [ ] Distinguish JDK ByteBuffer from Netty ByteBuf.
- [ ] Every retain has a matching release.
- [ ] Non-retained derived views are not released as separate references.
- [ ] Retained views are released across success, error, rejection, and cancellation paths.
- [ ] Async tasks have explicit ownership for captured buffers.
- [ ] Streaming queues enforce byte limits and backpressure.
- [ ] Monitor direct memory, retained allocations, allocation rate, and leak detector.

Slice and duplicate create independent cursor views over shared root byte regions. They avoid copies and aid parsing/streaming, yet do not grant independent lifetimes to allocations. For JDK ByteBuffer, manage via reference scope and GC contracts; for Netty ByteBuf, manage every ownership reference with retain/release. When passing views across threads or retaining payloads past the original frame, choose copy or retained view deliberately, bound pending bytes, and reuse memory only after the final consumer completes.
