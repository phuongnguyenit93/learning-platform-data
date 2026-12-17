# Limiting Total Memory by Buffer Count and Concurrent Tasks

## 1. Why Must Memory Be Accounted for by Both Buffers and Concurrency?

A small buffer may be safe when used in isolation, yet hundreds of concurrent tasks holding buffers will generate substantial memory consumption. Conversely, bounding only task count is insufficient if each task can allocate a very large buffer or retain multiple copies of the same payload.

For example, a file-processing task uses three 256 KiB buffers: a read buffer, a transform buffer, and a write buffer. With 40 concurrent tasks, the buffer capacities alone already total:

\[
40 \times 3 \times 256\ KiB = 30\ MiB
\]

This figure excludes idle buffers in pools, object wrappers, parsers, queues, TLS/network buffers, data copies, and other native memory. If task concurrency doubles, task-bound memory roughly doubles as well.

A safe design must bound simultaneously:

- **In-flight tasks:** tasks currently running or holding resources while waiting to run.
- **Buffer count:** total buffers allocated or leased.
- **Total retained bytes:** total capacity of buffers and associated memory regions.
- **Queue/backlog:** tasks or chunks waiting for consumers.

This is core to runtime buffering and streaming management: every task has a finite budget, and the combined budget across all tasks must remain within heap, direct memory, and container limits.

## 2. Distinguishing Buffer, Capacity, Limit, and Actual Used Bytes

With `java.nio.ByteBuffer`, the key concepts are:

- `capacity`: maximum bytes the buffer backing storage can hold.
- `position`: current read/write index.
- `limit`: boundary of readable or writable data in the current mode.
- `remaining()`: bytes still available to read/write, equal to `limit - position`.

`remaining()` is not the memory footprint held by the buffer. A buffer with a 16 MiB capacity may have only 10 bytes left to read while still holding 16 MiB of backing storage.

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
buffer.put(payload);
buffer.flip();

System.out.println(buffer.capacity()); // 16 MiB
System.out.println(buffer.remaining()); // Readable byte count
```

When budgeting memory, use capacity or backing allocation size—do not use `remaining()` to estimate retained memory.

### 2.1. Heap Buffers and Direct Buffers

| Type | Creation | Primary memory area | Characteristics |
|---|---|---|---|
| Heap buffer | `ByteBuffer.allocate(size)` | Java heap | Easy for GC to manage, has backing array; fits most application processing |
| Direct buffer | `ByteBuffer.allocateDirect(size)` | Native/direct memory | Can reduce copies on some I/O paths; higher allocation/reclamation cost and requires off-heap monitoring |

A direct buffer still has its `ByteBuffer` object on the heap, while its main data region sits off-heap. Therefore, heap dumps may not reflect the full direct memory in use.

Direct buffers are not automatically better than heap buffers. Use them only when profiling demonstrates I/O or native interop gains that outweigh management costs. Creating large direct buffers per request and discarding them increases native memory pressure and makes reclamation dependent on GC/Cleaner.

## 3. A Buffer View Can Retain a Large Memory Region

`slice()`, `duplicate()`, and `asReadOnlyBuffer()` typically create views sharing backing storage with the original buffer; they do not copy all the data. This avoids copying, but has an ownership consequence: a small view can keep the parent buffer's large memory region alive.

```java
ByteBuffer parent = ByteBuffer.allocateDirect(8 * 1024 * 1024);
parent.position(0);
parent.limit(128);
ByteBuffer smallView = parent.slice();
```

`smallView` only exposes 128 bytes, yet the 8 MiB backing allocation remains retained as long as the view or parent references that region. Placing a small view into a long-lived cache can inadvertently retain an entire large buffer.

Distinguish:

- `slice()` / `duplicate()` / read-only view: shares data with the original buffer.
- Copy to a new buffer/array: creates an independent data region and consumes additional memory.
- Small view of a large buffer: narrows visibility, not necessarily backing allocation.

When a small data slice needs to be kept long-term, consider copying just that segment into its own small region so the large backing storage can be released sooner. This trades one copy for earlier release of large backing storage.

## 4. Memory Budget Formulas

A simple model for workloads with fixed-size buffers:

\[
M_{tasks} = N_{tasks} \times N_{buffers/task} \times B_{buffer}
\]

Where:

- `N_tasks`: number of concurrent tasks holding buffers.
- `N_buffers/task`: maximum buffers each task holds simultaneously.
- `B_buffer`: capacity of each buffer.

The total budget must add pools and queues:

\[
M_{total} = M_{fixed} + M_{pool} + M_{tasks} + M_{queue} + M_{overhead} + M_{headroom}
\]

- `M_fixed`: baseline heap/native memory of the service, clients, and runtime.
- `M_pool`: allocated buffer pool, including idle buffers still retained.
- `M_tasks`: buffers actively used by tasks.
- `M_queue`: payloads/chunks waiting for processing.
- `M_overhead`: wrappers, alignment, allocator metadata, parsers, and intermediate copies.
- `M_headroom`: margin for bursts, GC, native allocations, and other activities.

Do not double-count a buffer pool. If `M_pool` already encompasses all physical buffers owned by the pool, `M_tasks` should only account for separate off-pool allocations or follow a consistent accounting model. Keep metric definitions and formulas aligned with actual ownership.

### 4.1. Sizing Example

Suppose a pipeline has:

- 24 concurrent tasks.
- Up to 2 buffers held per task.
- Each buffer has 512 KiB capacity.

Memory for actively used buffers:

\[
24 \times 2 \times 512\ KiB = 24\ MiB
\]

If each task also keeps one 512 KiB chunk in a queue waiting to be written, the queue adds 12 MiB. Total buffer payload already reaches 36 MiB, excluding idle pool capacity and overhead.

Raising concurrency from 24 to 96 without changing buffer size increases per-task buffer memory from 24 MiB to 96 MiB. Thus, changing thread/worker counts also alters the memory budget.

### 4.2. Sizing Concurrency from Budget

If each task has a measured peak buffer usage of `B_task_peak`, memory-bounded concurrency can be estimated as:

\[
N_{tasks} \le \left\lfloor
\frac{M_{task\_budget}}{B_{task\_peak}}
\right\rfloor
\]

`M_task_budget` is the memory reserved for task buffers after subtracting pool, baseline, queue, and headroom. This is the memory bound; CPU, disk, network, and downstream systems may require lower concurrency.

## 5. Count Both Buffer Count and Total Bytes

Bounding only total bytes still allows millions of tiny buffers, causing object overhead, bookkeeping, and GC pressure. Bounding only buffer count allows a few huge buffers to exhaust memory.

Therefore, for buffer pools or variable-sized pipelines, enforce at least two bounds:

1. `maxBuffers`: maximum number of buffers/leases.
2. `maxBytes`: maximum total capacity retained.

You can add `maxInFlightTasks`, `maxQueuedTasks`, and `maxQueuedBytes`. A task is admitted only when sufficient quota remains across the required layers.

For fixed-size buffers of size `B`, capping buffer count at `N` also implies an approximate byte limit of `N × B`. For variable-size buffers, track actual bytes or reserve by maximum size prior to allocation.

## 6. Keep Buffer Sizes Fixed When Streaming

Streaming processes large data by reading and handling chunks instead of retaining the entire payload in heap.

```java
void copy(InputStream input, OutputStream output) throws IOException {
    byte[] chunk = new byte[64 * 1024];
    int count;

    while ((count = input.read(chunk)) != -1) {
        output.write(chunk, 0, count);
    }
}
```

Here a single 64 KiB buffer is reused for the entire stream. Memory does not scale with total file size; it depends on chunk size and internal input/output buffers.

If multiple tasks run concurrently, each with its own chunk, the chunk budget is `N_tasks × chunk_size`. A buffer pool can be used for reuse, but the pool must cap total bytes and idle buffers. Never retain large buffers after load drops just because a pool lacks eviction.

### 6.1. Reusing ByteBuffer with Channels

```java
void copy(FileChannel source, WritableByteChannel target)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

    while (source.read(buffer) != -1) {
        buffer.flip();
        while (buffer.hasRemaining()) {
            target.write(buffer);
        }
        buffer.clear();
    }
}
```

The example assumes `target` is a blocking channel and uses one direct buffer per copy. With non-blocking channels, `read()` or `write()` can return `0`; code must wait for readiness via `Selector` rather than busy-spinning. Even with regular blocking channels, handle partial writes using `while (buffer.hasRemaining())`.

Do not pass a view of this buffer to another async task and then call `clear()` to read the next chunk before the old consumer finishes. Views share backing storage; premature reuse causes the consumer to read overwritten data.

## 7. Limiting Concurrent Tasks

A straightforward way is using a semaphore to cap running or admitted tasks:

```java
Semaphore inFlight = new Semaphore(24, true);

void processRequest(Request request) {
    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException("Too many in-flight tasks");
    }

    try {
        processWithBoundedBuffers(request);
    } finally {
        inFlight.release();
    }
}
```

The example uses non-blocking `tryAcquire()` so it creates no additional waiters on the semaphore; callers are rejected immediately when permits run out. If choosing bounded waiting over fail-fast, bound the waiter count separately because a timeout alone does not cap how many threads can wait concurrently. The semaphore permit must be held for the entire duration the task owns buffers, not just until the task starts. If the task executes asynchronously, permit ownership must transfer to the task and be released only when the task completes or finishes cleanup. If submission is rejected, the caller must release the permit immediately.

This semaphore bounds task count, not byte count. If a task can hold very large buffers, add a byte budget. Conversely, if a task can create a massive number of buffers, add a buffer-count budget.

## 8. Bounded Queues: Queued Tasks Can Also Hold Memory

Executor queues do not only hold Runnables. Tasks can retain request bodies, `byte[]`, `ByteBuffer`, callbacks, and contexts. If an application reads the payload first and then submits the task, the queue can retain full payloads for many waiting tasks.

Submit small metadata first and read/allocate buffers only when a worker begins processing. The queue must be bounded:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());
```

With this configuration, the executor creates workers up to `corePoolSize`. Once core workers are busy, new tasks are enqueued; once the queue is full, the executor adds workers up to `maximumPoolSize`; if the queue is full and max workers are reached, `AbortPolicy` rejects the task. Queue capacity is measured in tasks, not bytes. If each Runnable retains a 20 MiB payload, a 64-element queue can still hold substantial memory.

Options:

- Queue only paths, IDs, or small metadata; workers open/read payloads upon starting.
- Bound both task count and total queued payload bytes.
- Apply backpressure so producers create tasks only when consumers have capacity.
- Reject early when the queue or byte budget is full.

## 9. Weighted Byte Budgets for Variable-Sized Buffers

When buffers vary in size, a permit-counting semaphore does not accurately represent memory. Use a byte-based budget: before allocating, reserve the expected byte count; when the buffer is returned or no longer used, release the exact byte count.

The example below is a fail-fast counter using CAS. It does not allocate buffers and has no wait queue; when quota is exhausted, callers must reject or apply a separate bounded-waiting policy.

```java
final class ByteBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    ByteBudget(long limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limit) {
            throw new IllegalArgumentException("Invalid reservation size");
        }

        for (;;) {
            long current = reserved.get();
            if (bytes > limit - current) {
                return null;
            }
            if (reserved.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        long remaining = reserved.addAndGet(-bytes);
        if (remaining < 0) {
            throw new IllegalStateException("Byte budget released twice");
        }
    }

    static final class Lease implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                owner.release(bytes);
            }
        }
    }
}
```

Usage:

```java
ByteBudget.Lease lease = budget.tryReserve(bufferSize);
if (lease == null) {
    throw new RejectedExecutionException("Buffer memory budget exhausted");
}

try (lease) {
    ByteBuffer buffer = ByteBuffer.allocate(bufferSize);
    process(buffer);
}
```

The Lease represents the budget slice owned by the operation and guarantees at-most-once release. In production code, ensure the lease outlives the buffer and all views/consumers still using it; do not close the lease while an async consumer still holds a reference.

This is an application-layer admission budget, not an allocator capable of forcing immediate JVM memory reclamation. With heap arrays, objects may await GC after losing references. With `ByteBuffer.allocateDirect()`, native memory can likewise be reclaimed lazily by Cleaner. If an allocator rounds allocations up to size classes or alignment, reserve the actual retained allocation size or include margin rather than raw payload bytes alone. For stricter native memory lifecycle control, use an allocator/pool with an explicit release API and hold the lease until the allocator confirms the buffer has been returned.

## 10. Combining Task Budgets, Buffer-Count Budgets, and Byte Budgets

A pipeline can combine three quota types:

| Budget | Bounds | Protects |
|---|---|---|
| Task permits | Number of in-flight tasks | CPU, workers, request context, and total concurrency |
| Buffer permits | Number of leased buffers | Object count, bookkeeping, and allocation count |
| Byte budget | Total retained byte capacity | Heap/direct memory |

Admission should reserve quotas in a consistent order. If a task permit is acquired but the byte budget is exhausted, release the task permit immediately. If executor submission is rejected after reserving buffers/bytes, release all leases that the task has not yet taken ownership of.

For async tasks, also handle cancellation while still queued. Since the Runnable body has not executed, `finally` inside the task will not run. The caller/coordinator remains the lease owner until the task starts and accepts ownership; if the task is removed from the queue, the caller must release the reservation. Once the task runs, the task releases after the last consumer stops using the buffer.

## 11. Buffer Pools and Idle Memory

Buffer pools reduce allocation churn and reuse memory regions, but idle buffers still consume memory if the pool keeps backing storage alive.

Example of a pool with 100 direct buffers of 1 MiB each:

\[
M_{pool} = 100 \times 1\ MiB = 100\ MiB
\]

Even when only 5 buffers are currently leased, the pool may still retain 100 MiB allocated. Therefore, `inUseBytes` and `retainedPoolBytes` metrics must be distinguished.

A pool should have:

- Maximum buffer count.
- Maximum retained bytes.
- Maximum idle buffers/bytes.
- Size classes or buckets to limit fragmentation.
- Borrow timeout and waiter limit.
- Eviction/trimming when load drops.
- State reset/clear prior to reuse.
- Exactly-once return and invalidation when buffers/resources are corrupted.

Do not create an unbounded pool merely to cut allocations. Pools can turn brief memory spikes into prolonged memory retention.

## 12. Buffer Sizes and Fragmentation

Buffers that are too small increase I/O calls, callbacks, queue entries, and bookkeeping. Buffers that are too large increase per-task memory, especially when concurrency is high or many tasks use only a fraction of capacity.

Choose chunk sizes by measuring throughput, latency, and memory under realistic load. A few size classes—such as 8 KiB, 64 KiB, and 256 KiB—can be used instead of arbitrary sizes. However, size classes can cause internal fragmentation: a task needing 70 KiB receives a 128 KiB bucket.

For each size class, monitor:

- Active and idle buffer counts.
- Total capacity vs. actual data bytes.
- Ratio of buffers used near full capacity.
- Frequency of fresh allocations or pool waits.
- Excess bytes retained because buckets exceed demand.

Do not rely solely on `limit` or `position` to measure memory allocation; backing capacity and allocator buckets reflect actual retained memory.

## 13. Buffer Reference Counting and Ownership

Some networking libraries like Netty use reference counting for `ByteBuf`. Each buffer tracks active references; `retain()` increments the count and `release()` decrements it. When the count hits 0, the buffer is returned to the allocator/pool for reuse or freed per implementation.

Basic rules:

- Components receiving a buffer are responsible for releasing it per the API contract.
- When passing a buffer to another async task, preserve valid ownership before the current callback ends.
- Every retain must have a matching release.
- Never use a buffer after its reference count reaches 0.
- Never release the same ownership twice.
- Released buffers must not be placed back into queues or caches.

With Netty `ByteBuf`, `slice()` and `duplicate()` create views that share the reference count without incrementing it. `retainedSlice()` and `retainedDuplicate()` increment the reference count so the view can outlive the current reference's lifecycle. APIs like `readSlice()` and `readRetainedSlice()` differ in this same ownership aspect.

### 13.1. Passing Buffers to Async Tasks

Illustrative example acquiring an extra reference before handing off to an executor:

```java
ByteBuf retained = incoming.retainedSlice();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RuntimeException | Error rejected) {
    retained.release();
    throw rejected;
}
```

If submission succeeds, the task is responsible for releasing in `finally`. If submission fails, the caller releases the retained reference because the task will not run. This is a common leak point when queues fill up or executors shut down.

In a Netty pipeline, know which handlers auto-release messages. For instance, `SimpleChannelInboundHandler` typically auto-releases messages after the callback; if keeping a `ByteBuf` past the callback, retain it before returning. Do not retain blindly if downstream handlers or the framework already transfer ownership per contract.

## 14. Reference Count Reaching 0 Does Not Mean the OS Immediately Reclaims Memory

With pooled allocators, `release()` returns memory regions to the pool/arena for reuse. The allocator may continue holding reserved native memory rather than returning it immediately to the OS. Consequently:

- `inUseBytes` may drop after release.
- `poolRetainedBytes` or process RSS may stay high.
- Subsequent allocations can reuse the returned memory.
- Only allocator eviction/trimming or shutdown may reduce long-retained memory, depending on the implementation.

Do not conclude there is a leak merely because RSS does not fall right after release. Distinguish buffers still held by borrowers, idle buffers in pools, and memory reserved by allocators.

Conversely, if reference counts fail to reach 0, buffers are not returned to the pool and in-use memory can climb steadily. Library leak detectors, retain stack traces, and active lease metrics help locate lost ownership.

## 15. Direct ByteBuffers and Native Memory Limits

`ByteBuffer.allocateDirect()` allocates memory off-heap. The JVM tracks direct buffer pools; `-XX:MaxDirectMemorySize` can cap the direct buffer capacity the JVM allows per implementation. This limit is not the total native memory limit of the process/container.

A process/container also consumes memory for:

- Java heap.
- Metaspace and code cache.
- Thread stacks.
- JNI/native library allocations.
- TLS, networking, and allocator arenas.
- Memory-mapped files and other mappings.
- Runtime, libc, and kernel structures charged to cgroups depending on the platform.

Therefore, do not set `MaxDirectMemorySize` equal to all remaining container memory. Leave headroom for other native allocations and monitor RSS/cgroup memory.

JDK `ByteBuffer` provides no portable public `close()` to free direct memory immediately. Reclamation is typically tied to object/Cleaner lifecycles and can occur lazily. If deterministic release is required, use a library/allocator with an explicit release API and follow its ownership rules.

## 16. Avoiding Unnecessary Copies

Each copy of a large payload can temporarily double memory usage. For example, reading into a `byte[]`, copying into a `ByteBuffer`, and then building a `String` before parsing can hold multiple representations concurrently.

Ways to cut copies:

- Use reusable buffers with a fixed chunk size.
- Stream directly from source to sink when the full payload is not needed.
- Use `ByteBuffer.slice()`/`duplicate()` when only a short-lived view is needed and the backing buffer stays valid.
- Use streaming parsers instead of parsing huge JSON/XML payloads into full object trees.
- Avoid `toByteArray()` or `readAllBytes()` when chunked processing is possible.
- Transfer buffer ownership instead of copying when the framework supports it and lifecycles are clear.

Zero-copy is not free: views can retain large backing storage, buffers can be held longer, and consumers must obey reference counting. Measure memory retention and latency rather than optimizing copy count alone.

## 17. Backpressure Connects Producer and Consumer

If the producer reads data faster than the consumer processes it, queues accumulate buffers. Streaming bounds memory only when pipelines enforce backpressure or bounded queues.

A safe pipeline can operate as follows:

```mermaid
flowchart LR
    A[Producer / socket] --> B[Fixed-size buffer]
    B --> C[Bounded queue]
    C --> D[Limited consumers]
    D --> E[Release or return buffer]
    E -. capacity available .-> A
```

When the queue is full, the producer must pause reading/requesting the next chunk, or reject/cancel operations per policy. Never allocate unbounded buffers to hold data waiting on consumers.

With reactive streams, subscribers call `request(n)` based on actual demand. With NIO, you can suspend `OP_READ` interest when downstream queues are full and re-enable it when capacity returns. With blocking I/O, read in chunks and wait for consumers within task/concurrency limits.

## 18. Cancellation and Buffer Cleanup

When a task times out or is cancelled, all borrowed buffers must be returned once no consumers remain. If a task hands off buffers to child tasks, the parent must not release early before children complete.

A cleanup checklist:

1. Stop the producer or stop requesting new chunks.
2. Mark the task to reject further incoming data.
3. Cancel child operations and wait for them to stop within a grace period.
4. Release references or return leases through the proper owner.
5. Clear queue entries and unprocessed buffers.
6. Return task permits and byte budgets only after buffers are truly unused.
7. Record cleanup failures or reference-count leaks.

A task cancelled while still in an executor queue has not run its task body; `finally` inside the Runnable cannot clean up captured leases if the caller stopped tracking ownership. For async submissions, stipulate that the caller holds the lease until the task assumes ownership, and the caller cleans up on submission failure, rejection, or cancel-before-start.

## 19. Observing Buffer Memory

Do not look only at heap used. Monitor buffers, pools, direct memory, and task counts:

| Metric | Meaning |
|---|---|
| `buffer_count_in_use` | Number of buffers currently held by borrowers |
| `buffer_bytes_in_use` | Total byte capacity currently in use |
| `buffer_pool_count` | Number of buffers held by the pool, including idle and active |
| `buffer_pool_retained_bytes` | Total bytes reserved/retained by the pool |
| `buffer_pool_idle_bytes` | Idle bytes in the pool |
| `buffer_allocation_total` | Total new buffer allocations |
| `buffer_allocation_failure_total` | Failed allocation count |
| `buffer_waiters` | Tasks waiting for buffers or byte budget |
| `buffer_acquire_timeout_total` | Acquire timeout count |
| `buffer_return_total` | Buffer return count |
| `buffer_leak_suspected_total` | Leases/references held abnormally long |
| `buffer_bytes_queued` | Total bytes currently sitting in queues |
| `buffer_tasks_in_flight` | Tasks currently holding buffers |

JVM `BufferPoolMXBean` exposes metrics for pools such as `direct` and `mapped`, including count, total capacity, and memory used. These values help observe direct/mapped buffers, though they may not fully reflect custom pools or third-party allocators.

Combine with:

- Heap used/committed/max and allocation rate.
- GC pauses, promotion, and old-generation occupancy.
- Direct/mapped buffer count, capacity, and memory used.
- Process RSS and container/cgroup memory current/max.
- Thread count, queue depth, and in-flight task count.
- File descriptor/socket count if buffers are tied to I/O.

If using Netty, enable leak detection at an environment-appropriate level and track allocator metrics such as used direct/heap memory, active allocations, and arena/chunk retention. Detailed leak detection carries overhead, so consider sampling levels in production.

## 20. Diagnosing Memory Growth Under Concurrency

When memory climbs during high load, check in order:

1. Are active and queued task counts rising?
2. How many buffers and what maximum capacity does each task hold?
3. Are small buffer views retaining large backing buffers?
4. Are queues holding unbounded payloads or chunks?
5. Is the pool keeping many idle buffers after bursts?
6. Are copies/parsing multiplying payload representations?
7. Is direct memory or a native allocator growing while heap stays flat?
8. Are reference counts/leases released across success, error, timeout, and cancel paths?

Distinguish three patterns:

- **Memory rises then stabilizes under high load:** likely pool warm-up or normal working set.
- **Memory scales with task count and drops when load drops:** concurrency-bound allocations; check peak budget.
- **Memory grows over time even after load and tasks end:** suspect leaks, queue retention, or an untrimmed pool.

Do not force repeated GCs to drop RSS; GC cannot reclaim referenced buffers and does not necessarily return reserved native memory to the OS.

## 21. Testing Buffer Budgets

Tests should verify count, byte, and concurrency bounds:

1. A single task uses at most its permitted buffer count/capacity.
2. Multiple concurrent tasks do not exceed the total byte budget.
3. When buffer count hits the cap, new tasks are rejected or wait boundedly.
4. When byte budget is exhausted by large buffers, new allocations are blocked even if buffer slots remain.
5. When queues fill, producers stop demand or are rejected without accumulating.
6. Tasks throwing exceptions still return buffers/leases.
7. Tasks cancelled before starting still release caller-owned reservations.
8. When child tasks hold retained buffers, parents do not release before children.
9. Double releases are detected; use-after-release does not happen.
10. Small views do not keep large backing buffers alive unexpectedly long.
11. Idle pools are trimmed per policy after bursts.
12. Direct memory and container RSS stay within budget during soak tests.

Use latches/barriers to control concurrent task counts and release timing. Assert metrics mid-test, not solely final results after all tasks complete.

## 22. Common Mistakes

- **Bounding only thread count:** each task can hold varying numbers of buffers/bytes. Also bound buffer count and byte budget.
- **Bounding only bytes:** millions of tiny buffers still cause object/metadata overhead. Also bound buffer count.
- **Using `remaining()` as memory usage:** capacity/backing storage reflects retained memory.
- **Assuming a small slice retains small memory:** views can retain large backing buffers. Copy small segments if kept long-term.
- **Creating direct buffers per request:** native allocations and Cleaners create memory pressure. Reuse via bounded pools.
- **Counting leased buffers while ignoring idle buffers:** pools still retain allocated memory. Track retained bytes.
- **Unbounded queues holding payloads:** queued tasks consume memory too. Bound queues and submit small metadata.
- **Releasing leases before consumers stop:** buffers can be reused while still read. Release after the last consumer.
- **Forgetting to release on executor rejection:** tasks never run so finally never executes. Callers must clean up reservations.
- **Retaining without releasing:** reference counts never reach 0, buffers never return to pools. Balance every retain/release.
- **Double release or use after release:** causes failures and corruption. Each ownership gets one release.
- **Thinking release returns memory immediately to OS:** allocators may retain memory for reuse. Distinguish in-use vs. retained.
- **Using heap metrics to diagnose direct memory:** direct/native allocations are off-heap. Monitor BufferPoolMXBean and RSS.
- **Relying on GC to enforce budgets:** GC does not replace admission control and proper ownership.

## 23. Design Checklist

- Have individual buffer capacities been measured instead of just `remaining()`?
- Are maximum buffers and maximum bytes per task known?
- Does the total budget include idle pools, queues, copies, and parser overhead?
- Are task count, buffer count, and total bytes bounded simultaneously?
- Are buffer/chunk sizes fixed or grouped into size classes?
- Are queues bounded in both entry count and total bytes?
- Do producers experience backpressure when consumers slow down?
- Can buffer views retain unexpectedly large backing allocations?
- Does direct memory fit within container budgets with headroom?
- Does the pool cap retained/idle bytes and apply eviction/trimming?
- Are ownership and reference counts governed by clear retain/release rules?
- Do async cancellation and rejection paths clean up buffers when tasks have not started?
- Are leases released only after the final consumer and exactly once?
- Do metrics distinguish in-use bytes, retained pool bytes, queued bytes, and direct memory?
- Have peak concurrency, queue saturation, cancellation, and soak tests been run?

## 24. Conclusion

Limiting total memory by buffer count and concurrency requires accounting for backing allocation sizes, buffers per task, queues, idle pools, copies, and overhead. Capping threads or buffer counts alone is insufficient when buffer sizes vary; capping bytes alone is insufficient when many tiny buffer objects accumulate.

Establish a byte-based memory budget, bound task and buffer counts, use fixed streaming chunks, bounded queues, and backpressure. For variable-size buffers, reserve byte budget before allocating; for direct/native or reference-counted buffers, retain ownership until the final consumer finishes and release exactly once. Monitor in-use bytes, pool-retained bytes, direct memory, queued bytes, and concurrency separately. These bounds ensure memory scales predictably with load rather than growing uncontrollably across concurrent tasks.
