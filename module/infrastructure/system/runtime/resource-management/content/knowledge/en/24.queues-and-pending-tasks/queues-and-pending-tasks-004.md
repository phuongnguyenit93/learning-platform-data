# Per-Item Size Limits and Total Byte Budgets in Queues

## 1. Why does a queue need two memory limits?

A bounded queue is typically configured by maximum item count. For example, an `ArrayBlockingQueue` with capacity 500 means the queue will not hold more than 500 elements at once. This limit controls entry count, not the amount of memory the queue retains.

If each element is a small object of a few hundred bytes, 500 elements are lightweight. If each element holds a 4 MiB payload, that same queue can retain roughly 2 GiB of payload before counting object wrappers, metadata, and copies. Therefore, an item-count limit alone cannot protect the heap or container memory limit when payload sizes vary.

A safe queue must control at least two quantities:

1. **Maximum size per item:** prevents a single message or payload from consuming too much memory.
2. **Total bytes retained in the queue or pipeline:** prevents many valid items from accumulating past the budget.

An item-count limit remains useful because every entry carries overhead and the system must bound waiting tasks. In practice, combine all three limits: item count, maximum per-item size, and total bytes.

If you limit only total bytes, millions of tiny items can still generate massive object counts and management overhead. If you limit only per-item size, many medium items can still accumulate to exhaust memory. If you limit only item count, a single huge item can consume most of the budget.

This lesson explains how to define what sizes to measure, design concurrency-safe byte budgets across multiple producers, enforce limits before payload allocation, handle unknown-size items, and verify the system under concurrent load.

## 2. Distinguishing item size from queue capacity

### 2.1. Logical size of an item

An item can be:

- A message received from a broker.
- An HTTP request body or response body.
- A record waiting to be processed.
- A streaming data chunk.
- An object holding a byte array, `ByteBuffer`, or `ByteBuf`.
- A task with payload and accompanying metadata.

The limited size must reflect the data the system actually retains. For binary payloads, bytes can be measured directly. For complex objects, serialized size does not necessarily equal retained heap size. One object may reference many other objects, buffers, or shared data.

Before setting limits, define the unit clearly:

- Payload bytes received from the source.
- Bytes after decoding or decompression.
- Bytes retained by the queue.
- Actual bytes allocated in heap/direct memory.
- Or an estimate with a measured overhead multiplier.

Do not mix these quantities in the same metric.

### 2.2. Count-based queue capacity

If a queue has capacity N, waiting entries never exceed N. For example:

    BlockingQueue<Message> queue = new ArrayBlockingQueue<>(500);

This limit has no knowledge of how many bytes each `Message` contains. It only bounds how many objects are inserted into the queue.

Queue capacity still matters because each entry has fixed overhead: references, nodes, object headers, metadata, callbacks, and scheduling state. A linked-list queue maintains a separate node per element; an array-backed queue allocates a reference array sized to capacity.

### 2.3. Byte limits

Let:

- S_i: accounted size of the i-th element, in bytes.
- Q: set of elements currently in the queue.
- B_Q: total bytes of waiting elements.
- B_max: maximum byte budget allocated to the queue.

Total bytes in the queue:

\[
B_Q = \sum_{i \in Q} S_i
\]

Condition to admit an additional item of size S:

\[
S \le S_{\text{item,max}}
\]

and:

\[
B_Q + S \le B_{\max}
\]

In code, write the addition check as `S <= Bmax - BQ` after validating non-negative values to avoid integer overflow when adding large numbers.

The total byte limit and per-item limit address different risks. An item must pass per-item validation before consideration; the queue then checks whether sufficient aggregate budget remains.

## 3. Choosing limits aligned with the memory budget

### 3.1. Start from the process budget

Do not dedicate the entire heap to the queue. The application also needs memory for:

- Objects currently being processed.
- Threads and task contexts.
- Caches, sessions, and connection pools.
- Producer/consumer buffers.
- Temporary buffers for decoding, encoding, compression, or decompression.
- Other queues and frameworks.
- GC headroom and load variance.

A 2 GiB max heap does not mean the queue can use 2 GiB. Carve out a dedicated queue budget after subtracting what other components and safety margins require.

For direct/native buffers, factor in container memory limits as well. Heap may have headroom while RSS exceeds limits due to direct memory, thread stacks, metaspace, and native allocations.

### 3.2. Estimating payloads and overhead

For roughly fixed-size payloads:

\[
B_{\text{payload}} \approx N \times S
\]

Where N is max items and S is payload size per item.

Actual memory can be estimated as:

\[
M_{\text{queue}} \approx
B_{\text{payload}} +
M_{\text{entry}} +
M_{\text{metadata}} +
M_{\text{copies}}
\]

If each item is an object graph, use a heap profiler to measure retained size. Never assume a wrapper object costs only a few dozen bytes while ignoring underlying byte arrays or referenced objects.

For example, a queue holds 200 items of 512 KiB payload each. Payloads occupy about 100 MiB. If ingestion and decoding keep an extra copy per item, data memory approaches 200 MiB before overhead.

### 3.3. Setting byte and item-count limits together

An illustrative configuration:

| Limit | Example value | Purpose |
|---|---:|---|
| Maximum item count | 400 | Bounds entry count and waiting tasks |
| Maximum per-item size | 2 MiB | Prevents a single oversized payload |
| Total payload bytes | 128 MiB | Bounds total retained data |
| Max decompressed payload | 8 MiB | Protects against compressed payload expansion |

These numbers merely illustrate how limits combine. Production settings must reflect payload distributions, memory budgets, throughput, processing times, and SLOs.

### 3.4. Constraints between limits

If `maxItemBytes` exceeds `maxQueueBytes`, an item valid under the per-item limit still cannot enter even an empty queue. While occasionally intentional, this usually indicates a confusing configuration.

An operationally sound configuration normally satisfies:

\[
0 < S_{\text{item,max}} \le B_{\max}
\]

If the system handles diverse payload sizes, split queues by size class or business tier so large payloads cannot starve the budget reserved for small messages.

## 4. Choosing a consistent byte definition

### 4.1. Payload bytes are not always memory bytes

A `byte[]` holding a 1 MiB payload occupies at least 1 MiB of data plus object header and alignment. A message object may retain strings, maps, metadata, headers, and nested objects.

With `ByteBuffer` or `ByteBuf`, `remaining()` may be much smaller than the backing buffer's capacity. A small slice can pin an entire large allocation. If the queue accounts only `remaining()` while retaining a reference to a 16 MiB backing buffer, metrics undercount actual retained memory.

Pick one of these accounting policies:

- **Payload budget:** bounds business or wire payload bytes; simple and easy to explain.
- **Allocated capacity budget:** accounts for full buffer/backing allocation capacity; suited for protecting allocator memory.
- **Estimated retained-size budget:** accounts for object graphs and measured overhead; suited for queues holding complex objects.
- **Conservative budget:** uses worst-case sizes or safety multipliers to avoid undercounting.

Document clearly what the metric measures in both its name and runbooks. `queued_payload_bytes` and `queued_allocated_bytes` must not be used interchangeably.

### 4.2. Compressed vs. decompressed data

A 200 KiB compressed payload can expand to 20 MiB after decompression. If limits check only wire bytes, the application can still run out of memory during decoding.

Enforce separate limits for:

- Wire bytes.
- Post-decompression or decoded bytes.
- Number of objects or records produced from a message.
- CPU or processing time per item if needed.

When streaming decompression, track cumulative output bytes and abort immediately upon exceeding the limit. Do not wait until decompression completes to check.

### 4.3. Unknown-size content

`Content-Length` or producer-declared sizes may be missing, wrong, or untrusted. For streams of unknown length, count actual bytes while reading.

Given a `maxItemBytes` limit, before buffering n more bytes verify:

\[
n \le S_{\text{item,max}} - S_{\text{read}}
\]

This check both enforces the limit and prevents integer overflow. Do not read an entire stream into a `byte[]` before checking total size, because memory is already consumed before the limit takes effect.

If a payload exceeds the item limit yet must be processed, split it into bounded chunks or stream directly to quota-bounded storage.

## 5. Checking size before allocation

### 5.1. Validating declared sizes

If the source supplies a size, check it before allocating:

    long declaredBytes = message.contentLength();

    if (declaredBytes < 0 || declaredBytes > MAX_ITEM_BYTES) {
        throw new PayloadTooLargeException();
    }

Never allocate arrays or buffers using a client-supplied size before validation. Negative or huge values can cause allocation failures, overflow, or memory pressure.

However, declared length is only an initial hint. While reading the stream, still check actual bytes read because the sender may transmit more or less than declared.

### 5.2. Counting bytes while reading a stream

Example of bounded stream reading:

    long total = 0;
    byte[] chunk = new byte[8192];

    for (int n; (n = input.read(chunk)) != -1; ) {
        if (n > MAX_ITEM_BYTES - total) {
            throw new PayloadTooLargeException();
        }

        total += n;
        processChunk(chunk, 0, n);
    }

This processes chunk-by-chunk without assembling the whole payload in a single array. `processChunk` must consume or copy data before `chunk` is overwritten on the next read. If it retains data asynchronously, it must use a dedicated buffer and account that memory against the budget.

If a complete item must be materialized for queueing, use a bounded builder or spool temporarily to quota-bounded storage. Check before growing buffers; avoid careless use of `ByteArrayOutputStream.toByteArray()`, which creates an extra full copy of the payload.

### 5.3. Splitting large payloads into chunks

When a large document must be streamed rather than queued whole:

- Split data into chunks not exceeding `maxChunkBytes`.
- Give each chunk a sequence number or offset so consumers can reassemble in order if needed.
- Limit total bytes of waiting chunks.
- Limit in-flight chunks.
- Pause producers when consumers fall behind.
- Free each chunk once the consumer finishes with it.

Chunking does not automatically reduce memory. If a producer generates all chunks upfront and enqueues them all, memory still spikes. Generate and transfer chunks one by one under backpressure.

## 6. Designing byte budgets for multiple producers

### 6.1. Why check-then-enqueue races

A buggy pattern reads `queuedBytes`, checks for space, and then enqueues:

    if (queuedBytes + itemBytes <= MAX_QUEUE_BYTES) {
        queue.offer(item);
        queuedBytes += itemBytes;
    }

With concurrent producers, two threads can read the same stale count, both see enough space, and both enqueue. Total bytes then exceed the limit.

For example, 1 MiB remains in the queue. Producers A and B each hold a 700 KiB payload. Both check before updating, so both are admitted and the queue exceeds its budget by 400 KiB.

Checking and reserving budget must be atomic. Use a lock, a byte-weighted semaphore, or a synchronized budget allocator.

### 6.2. Byte budgets with reservation tokens

A clean design requires producers to reserve bytes before inserting into the queue. Reservations are returned if enqueue fails and released only when the consumer finishes processing.

Model:

1. Producer validates `itemBytes` is within the per-item limit.
2. Producer requests a reservation from the byte budget.
3. If insufficient bytes remain within the timeout, the producer waits or fails with overload.
4. Producer enqueues the item along with the reservation.
5. Consumer dequeues and processes the item.
6. Consumer closes the reservation in `finally`.
7. If enqueue fails or is interrupted, the producer closes the reservation.

Holding the reservation until processing completes makes the budget bound both waiting items and dequeued items still held by consumers. This protects total outstanding pipeline data. It is stricter than a queue-only cap and avoids queues looking empty while consumers hold excessive payloads.

### 6.3. ByteBudget example with timeout

Required imports for the example:

    import java.util.concurrent.TimeoutException;
    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.BlockingQueue;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.atomic.AtomicBoolean;
    import java.util.concurrent.locks.Condition;
    import java.util.concurrent.locks.ReentrantLock;

The following code illustrates a synchronized byte budget. It uses `long` for byte accounting and returns a lease that can be closed exactly once. Empty items are accepted; count-based queue capacity still bounds their overhead.

    final class ByteBudget {
        private final long capacityBytes;
        private long usedBytes;

        private final ReentrantLock lock = new ReentrantLock();
        private final Condition spaceAvailable = lock.newCondition();

        ByteBudget(long capacityBytes) {
            if (capacityBytes <= 0) {
                throw new IllegalArgumentException("capacityBytes");
            }
            this.capacityBytes = capacityBytes;
        }

        Lease reserve(long bytes, long timeoutNanos)
                throws InterruptedException, TimeoutException {

            if (bytes < 0 || bytes > capacityBytes) {
                throw new IllegalArgumentException("invalid reservation");
            }

            if (bytes == 0) {
                return new Lease(this, 0);
            }

            long remaining = timeoutNanos;
            lock.lockInterruptibly();
            try {
                while (capacityBytes - usedBytes < bytes) {
                    if (remaining <= 0) {
                        throw new TimeoutException("byte budget exhausted");
                    }
                    remaining = spaceAvailable.awaitNanos(remaining);
                }

                usedBytes += bytes;
                return new Lease(this, bytes);
            } finally {
                lock.unlock();
            }
        }

        private void release(long bytes) {
            lock.lock();
            try {
                if (bytes > usedBytes) {
                    throw new IllegalStateException("budget underflow");
                }
                usedBytes -= bytes;
                spaceAvailable.signalAll();
            } finally {
                lock.unlock();
            }
        }

        long usedBytes() {
            lock.lock();
            try {
                return usedBytes;
            } finally {
                lock.unlock();
            }
        }

        static final class Lease implements AutoCloseable {
            private final ByteBudget owner;
            private final long bytes;
            private final AtomicBoolean closed = new AtomicBoolean();

            Lease(ByteBudget owner, long bytes) {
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

Required imports for the example:

`capacityBytes - usedBytes` is used instead of `usedBytes + bytes` to avoid addition overflow. The lock ensures two producers cannot reserve the same portion of the budget concurrently. `Lease.close()` is idempotent so two competing cleanup branches calling `close()` cannot subtract twice.

This is an illustrative implementation. Production code needs metrics for `usedBytes`, wait duration, timeouts, and reservation counts; also consider fairness if large reservations can be starved by continuous small requests. Never hold the lock while reading from the network, writing files, or processing payloads.

### 6.4. Enqueuing and releasing reservations with proper lifecycle

Example combining count-bounded queue and byte budget:

    static final long MAX_ITEM_BYTES = 2L * 1024 * 1024;
    static final int MAX_ITEMS = 400;

    final class PayloadTooLargeException extends RuntimeException {}

    final class PendingMessage {
        final byte[] payload;
        final ByteBudget.Lease lease;

        PendingMessage(byte[] payload, ByteBudget.Lease lease) {
            this.payload = payload;
            this.lease = lease;
        }
    }

    void enqueue(
            byte[] payload,
            BlockingQueue<PendingMessage> queue,
            ByteBudget budget,
            long deadlineNanos)
            throws InterruptedException, TimeoutException {

        long itemBytes = payload.length;

        if (itemBytes > MAX_ITEM_BYTES) {
            throw new PayloadTooLargeException();
        }

        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("request deadline expired");
        }

        ByteBudget.Lease lease =
            budget.reserve(itemBytes, remaining);

        boolean transferred = false;
        try {
            remaining = deadlineNanos - System.nanoTime();

            if (remaining <= 0 ||
                    !queue.offer(
                        new PendingMessage(payload, lease),
                        remaining,
                        TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("queue is full");
            }

            transferred = true;
        } finally {
            if (!transferred) {
                lease.close();
            }
        }
    }

    void consume(PendingMessage item) {
        try {
            process(item.payload);
        } finally {
            item.lease.close();
        }
    }

The queue must have finite capacity, for example:

    int MAX_ITEMS = 400;
    BlockingQueue<PendingMessage> queue =
        new ArrayBlockingQueue<>(MAX_ITEMS);

The deadline is created once at the request boundary, e.g., `System.nanoTime() + TimeUnit.SECONDS.toNanos(2)`, and shared across both the byte-reservation step and the queue-slot wait so total time does not exceed the request budget. The byte budget bounds outstanding payloads; queue capacity bounds entry count.

This example receives an already-allocated `byte[]`, so checking `payload.length` here protects the queue but does not prevent the prior allocation. For large inputs, validate/reserve budget before materializing the payload, or stream in chunks as shown earlier.

In production, `PendingMessage` needs an explicit ownership contract: once `offer` succeeds, the queue/consumer owns the lease; if enqueue fails, the producer closes the lease. If the queue is drained during shutdown and items go unprocessed, shutdown code must close the lease of every discarded item. Example cleanup of remaining items after stopping producers and coordinating consumer shutdown:

    void releaseAbandoned(BlockingQueue<PendingMessage> queue) {
        PendingMessage item;
        while ((item = queue.poll()) != null) {
            item.lease.close();
        }
    }

Do not rely solely on `consume()`, because an item may never reach a consumer. If `process()` merely submits an async callback and returns, the lease must be forwarded and closed when the callback actually completes—never closed when `consume` returns.

### 6.5. Queue-only budget vs. full-pipeline budget

There are two distinct scopes:

- **Queue-only budget:** the reservation is released immediately when the consumer dequeues. It bounds bytes waiting in the queue, excluding payloads currently held by consumers.
- **Outstanding pipeline budget:** the reservation is released only when the consumer finishes or cancels processing. It bounds queued plus in-flight data.

If the goal is protecting total memory, an outstanding budget is usually safer. If you also need exact queue-only byte measurements, track a separate metric decremented on dequeue while retaining the pipeline budget for in-flight safety. Never rely on a queue-only metric to claim the whole pipeline is within its memory budget.

## 7. Limiting items when size is unknown upfront

### 7.1. Never blindly trust Content-Length

HTTP requests may omit `Content-Length`, use chunked transfer encoding, or supply a header that does not match actual bytes. Broker messages may also carry size metadata that differs from the decoded payload.

Therefore:

- Use declared length for early rejection when it clearly exceeds limits.
- Still count actual bytes while reading.
- Check limits before every append/copy.
- Enforce separate limits on decompressed data.
- Abort or reject the stream immediately upon crossing the threshold.

Never allocate a buffer sized to an unvalidated declared length.

### 7.2. Overflow-safe cumulative counters

With a `long totalBytes` counter, check incoming data via:

    if (nextChunkBytes > maxItemBytes - totalBytes) {
        throw new PayloadTooLargeException();
    }
    totalBytes += nextChunkBytes;

This check assumes `totalBytes` has been validated as non-negative and not exceeding `maxItemBytes`. It avoids addition overflow. Never cast `long` to `int` before validating array or `ByteBuffer` bounds.

### 7.3. Handling oversized payloads

When an item exceeds limits, the system can:

- Return a payload-too-large error to the caller.
- Reject the message and route to a dead-letter queue if the broker supports it.
- Split the payload into chunks if business semantics allow.
- Stream to temporary file/object storage with quotas and TTLs.
- Route to a separate pipeline dedicated to large payloads with lower concurrency.

Never automatically expand the queue budget to accommodate an anomalous item. Doing so lets a single client or message monopolize most of the process's memory.

## 8. Backpressure when the byte budget is full

### 8.1. Choosing an explicit policy

When insufficient byte budget remains to admit another item, the producer needs deterministic behavior:

| Policy | Behavior | When suitable |
|---|---|---|
| Timed block | Wait for budget to be released | Producer can safely block |
| Reject | Return an overload error | Caller can retry or handle failure |
| Drop | Discard new or old items per rules | Loss-tolerant data like sampled telemetry |
| Pause/resume | Pause the message source | Broker or source supports flow control |
| Spill | Write to quota-bounded storage | Data must be held longer than RAM allows |
| Shed load | Cut intake or degrade processing | System protection under overload |

The policy must match data semantics. Never drop business commands requiring once or at-least-once processing without a recovery mechanism. Never block event loops or threads holding locks needed by consumers.

### 8.2. Budget wait timeouts

Do not let producers wait indefinitely for byte budget. Timeouts must stay within the request or message deadline. On timeout:

- Return an observable overload or timeout error.
- Release any reservations already acquired.
- Do not hold large payloads in memory while waiting to retry.
- Record budget timeout counts and wait durations.
- Retry with backoff and max attempts if business logic permits.

Retrying immediately against an already-full queue adds extra load right when the system is overloaded.

### 8.3. High watermarks and low watermarks

Two thresholds can govern producer flow:

- When `usedBytes` exceeds the high watermark, pause or throttle producers.
- When `usedBytes` drops below the low watermark, allow producers to resume.

For example, an 80% high watermark and 55% low watermark introduce hysteresis to prevent rapid oscillation. These numbers are illustrative only. Derive thresholds from byte growth rate, producer reaction time, and headroom remaining before the hard cap.

If a producer takes 2 seconds to stop and backlog grows at 12 MiB/second, you need at least 24 MiB of headroom for reaction latency, before accounting for variance and in-flight allocations.

### 8.4. Propagating backpressure to the true source

If the queue is full yet the producer keeps reading fast from sockets, brokers, or files, data simply shifts into an upstream buffer. This does not relieve memory pressure.

Identify the source that can actually be throttled:

- Broker: cap prefetch, pause partitions, or lower unacknowledged message counts.
- HTTP: stop reading the request body, cap concurrent uploads, or fail early.
- File: slow down or pause reads.
- Reactive Streams: request more elements only when downstream signals demand.
- Unpausable sources: apply sampling, dropping, or quota-bounded off-process storage.

Monitor all queues and buffers between the source and consumer, not just the final queue.

## 9. Calculating capacity from load and memory budgets

### 9.1. Calculating total bytes from concurrency

Suppose at most N items are pending, average size is S, and per-item limit is Smax. Average payload estimate:

\[
B_{\text{avg}} \approx N \times S
\]

Worst-case payload limit if every item hits max size:

\[
B_{\text{worst}} = N \times S_{\text{max}}
\]

Do not use averages to guarantee hard bounds. If a queue holds 300 items and each can be up to 1 MiB, worst case is 300 MiB of payload. If the memory budget is only 100 MiB, lower N or Smax, or use a byte budget to admit based on actual size.

### 9.2. Example limit selection

A service has a 160 MiB memory budget for outstanding pipeline data. The rest of the process is reserved for heap objects, processing buffers, and overhead. Testing shows typical payloads are around 128 KiB, though they can reach 1 MiB.

Illustrative configuration:

- `maxItemBytes`: 1 MiB.
- `maxOutstandingBytes`: 96 MiB.
- `maxQueueItems`: 400.
- `maxInFlightItems`: bounded separately by consumer count.
- Remaining 64 MiB reserved for external pipeline buffers and headroom.

If 400 items were all 1 MiB, the byte budget would allow at most 96 MiB outstanding; remaining items must wait or be rejected. The 400-item count limit still bounds entry and metadata overhead.

### 9.3. Computing admissible item count

For uniform payloads of size S and byte budget B:

\[
N_{\text{byte}} = \left\lfloor \frac{B}{S} \right\rfloor
\]

Concurrent admitted items are bounded by:

\[
N_{\text{allowed}} =
\min(N_{\text{queue}}, N_{\text{byte}})
\]

With variable payloads, no single fixed N reflects memory accurately. Each enqueue must request a reservation for that specific item's byte size.

### 9.4. Accounting for in-flight work and copies

If the queue holds 60 MiB of payloads, consumers are processing 20 MiB, and producers are staging another 10 MiB, the pipeline already retains roughly 90 MiB of payloads before overhead. If decoding makes a copy, retention is even higher.

A realistic memory budget should sum:

\[
M_{\text{pipeline}} =
M_{\text{queued}} +
M_{\text{in-flight}} +
M_{\text{producer}} +
M_{\text{copies}} +
M_{\text{metadata}}
\]

This is why outstanding budgets are typically held until consumer completion. Releasing reservations at dequeue causes queue metrics to drop while memory remains pinned by consumers.

## 10. Multiple queues, tenants, and global limits

### 10.1. Per-queue limits alone do not protect the process

An application may have multiple queues. If each queue can retain 128 MiB and there are 10 queues, the theoretical total budget is 1.28 GiB. Each queue looks safe individually, yet their sum can exceed the heap.

You need:

- Per-queue budgets to isolate workloads.
- A global budget for the whole pipeline or process.
- Concurrency and item-count limits per tenant or job type.
- Priority rules so background queues cannot starve critical queues of budget.

When an item must acquire multiple budgets, use a consistent acquisition order to avoid deadlocks. If acquiring global then local budget, every producer must follow that order and roll back the first reservation if the second acquisition fails.

### 10.2. Preventing one tenant from exhausting the byte budget

A single tenant can send many valid but large payloads, leaving other tenants with no room. Enforce quotas:

- Maximum outstanding bytes per tenant.
- Maximum items per tenant.
- Maximum intake rate per tenant.
- Weights or priority tiers when granting budget.
- Separate payload limits by endpoint type.

Do not rely solely on a single global byte budget when multiple customers or workloads require isolation.

### 10.3. Multi-level reservations

When combining global and per-queue budgets, one sequence is:

1. Check per-item maximum.
2. Acquire per-tenant reservation.
3. Acquire per-queue reservation.
4. Acquire global reservation.
5. If any step fails, close already-acquired reservations in reverse order.
6. Enqueue.
7. Consumer closes all reservations upon completion.

In complex systems, a centralized budget coordinator avoids duplicated logic and ordering bugs. Ensure acquisitions use timeouts and never hold one budget's lock while waiting on another budget.

## 11. Measurement and alerting

### 11.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| `queue_items` | Number of items currently waiting |
| `queue_capacity_items` | Item-count limit |
| `queue_payload_bytes` | Total payload bytes currently waiting |
| `queue_allocated_bytes` | Estimated memory bytes retained by queued items |
| `outstanding_bytes` | Bytes admitted and not yet finished processing |
| `in_flight_bytes` | Bytes dequeued and still held by consumers |
| `max_item_bytes_seen` | Largest item size observed |
| `oversized_rejected_total` | Items rejected for exceeding max item limit |
| `byte_budget_wait_seconds` | Time producers wait for byte budget |
| `byte_budget_timeout_total` | Budget wait timeouts |
| `queue_rejected_total` | Queue rejections due to full or expired |
| `oldest_item_age_seconds` | Age of the oldest waiting item |
| `producer_blocked_seconds` | Time producers spend under backpressure |
| `budget_used_ratio` | Ratio of byte budget currently used |

Never create metric labels with request IDs, unbounded tenant IDs, or payload values, as label cardinality can explode. Use bounded-cardinality labels and separate log correlation when investigating individual requests.

### 11.2. Trend-based alerts

Alert when:

- Byte budget frequently exceeds the high watermark.
- `outstanding_bytes` fails to drop after producers stop.
- Queue age grows even though queue item count looks moderate.
- Rejected payload counts spike abruptly.
- Producers wait for budget longer than SLO.
- In-flight bytes climb while consumer throughput falls.
- One tenant consumes a disproportionate share of the global budget.

A queue may be far below its item limit yet nearly out of byte budget. Conversely, it may be near its item limit despite tiny payloads and low byte usage. Monitor both dimensions.

### 11.3. Correlating with heap and container usage

Compare queue byte metrics against heap used, direct memory, and RSS. If queue payload bytes stay flat while heap grows, object overhead, copies, or retained references elsewhere may be responsible. If direct memory climbs, check buffer pools and ownership. If RSS grows unexplained by heap/direct metrics, investigate native memory and thread stacks.

Queue metrics are one piece of evidence, not a complete measure of process memory.

## 12. Testing limits and race conditions

### 12.1. Size boundary testing

Test these cases:

- Item exactly equal to `maxItemBytes`.
- Item one byte below the limit.
- Item one byte above the limit.
- Negative or invalid sizes from metadata.
- Payloads whose declared length is smaller than actual size.
- Small compressed payloads that expand past the decoded limit.
- Total bytes landing exactly on budget.
- Total bytes exceeding budget by one byte.

Boundary tests catch `>` vs. `>=` bugs, KiB/MiB unit errors, and rounding mistakes.

### 12.2. Multi-producer concurrency testing

Have multiple producers enqueue varying payload sizes simultaneously. After every admission, assert the invariant:

\[
0 \le B_{\text{used}} \le B_{\max}
\]

Also verify queue item count never exceeds capacity and no reservations leak when producers time out or are interrupted.

### 12.3. Cleanup testing

Create these scenarios:

- Byte budget reserved, then queue `offer` times out.
- Producer interrupted while waiting on budget.
- Consumer throws an exception during processing.
- Consumer cancelled after dequeuing.
- Queue shut down with unprocessed items remaining.
- Executor rejects the task.
- Retries or redeliveries create new items.
- Two cleanup branches attempt to close the same lease concurrently.

After every scenario, verify `usedBytes` returns to the expected baseline and never goes negative. An idempotent lease prevents double release, but does not replace explicit ownership.

### 12.4. Sustained load testing

Run steady load, bursts, slow consumers, and downstream outages. Track:

- Peak byte usage.
- Queue depth and oldest item age.
- Producer block/reject counts.
- Heap/direct memory/RSS.
- Post-burst drain time.
- Remaining reservations after the pipeline stops.

After load ends, outstanding budget must return to baseline. If metrics stay elevated, check for unfinished tasks, items evicted from the queue without closing leases, or consumers holding buffers too long.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Bounding only item count | Large payloads push the queue over memory budget | Add per-item max and byte budget |
| Bounding only max item size | Many valid payloads accumulate too large | Add total byte limit |
| Bounding only total bytes | Excessive small items create large overhead | Keep item-count queue capacity |
| Checking bytes then updating plain variables | Concurrent producers exceed budget | Use atomic reservations |
| Checking size after reading the full payload | Memory consumed before rejection | Count and validate while reading |
| Blindly trusting `Content-Length` | Sender transmits more bytes than declared | Enforce actual read bytes |
| Reporting payload size instead of allocated size silently | Metrics understate real memory | Define byte semantics and measure overhead |
| Releasing budget on dequeue while consumer keeps payload | In-flight memory goes uncounted | Hold outstanding lease until processing finishes |
| Forgetting to release reservation on failed enqueue | Budget leaks, starving other producers | Use `try/finally` and leases |
| Not cleaning up items on shutdown | Reservations and buffers remain pinned | Drain queue and close leases |
| Using `int` for large byte totals | Overflow breaks checks | Use `long` and overflow-safe subtraction |
| Raising budgets to avoid rejections | Accumulates backlog and increases latency | Tune throughput and backpressure |
| Sharing one budget across all tenants | One workload monopolizes capacity | Add quotas and fairness |

## 14. Illustrative scenario

A service ingests messages from a broker into a processing queue configured for at most 1,000 messages. Most messages are around 16 KiB, but some reach 3 MiB. During a burst, many large messages arrive consecutively and heap spikes rapidly even though queue depth has not hit 1,000 items.

Upon investigation, the team sees the queue limits only message count. They add three limits:

- No single message exceeds 2 MiB.
- Total outstanding payload bytes do not exceed 96 MiB.
- Queue depth does not exceed 600 entries.

Messages larger than 2 MiB are rejected per broker/dead-letter policy. Producers reserve byte budget before materializing payloads when reliable length is available; for unknown-length streams, they count actual bytes and stop upon exceeding the limit. Once enqueued, the reservation travels with the message. Consumers close the reservation in `finally` after processing completes.

In testing, consumers are slowed down to build a backlog. When outstanding bytes hit the high watermark, consumers keep processing while producers pause or wait for budget. The queue never exceeds 96 MiB of outstanding payloads and entry count stays under 600. As consumers recover, budget drains back and producers resume intake.

The team also tests executor rejections and shutdown with queued items. Evicted items are cleaned up so the budget returns to 0 once the pipeline stops. Thus, bounds hold not only on the happy path, but also under timeouts, cancellations, and errors.

Numbers in this example are illustrative. Production values must reflect payload distributions, memory limits, consumer throughput, tolerable wait times, and non-loss requirements.

## 15. Pre-deployment checklist

- [ ] Clearly define what bytes are bounded: payload, allocated capacity, or estimated retained size.
- [ ] Set `maxItemBytes` > 0 and no greater than `maxQueueBytes`.
- [ ] Bound queue item count independently of the byte budget.
- [ ] Include producer buffers, consumer buffers, in-flight items, copies, and metadata.
- [ ] Check size before allocating or materializing payloads.
- [ ] Count actual bytes while reading streams; never blindly trust `Content-Length`.
- [ ] Bound decompressed or decoded data separately.
- [ ] Use `long` and prevent overflow in byte sums.
- [ ] Use atomic reservations for multi-producer safety.
- [ ] Release reservations if enqueue fails, is interrupted, or times out.
- [ ] Hold reservations until consumer completion if the goal is bounding the whole pipeline.
- [ ] Clean up abandoned items on queue shutdown.
- [ ] Choose block, reject, drop, pause, or spill policies when budget is full.
- [ ] Propagate backpressure to the true data source.
- [ ] Consider global budgets and per-tenant quotas when multiple queues exist.
- [ ] Track queue item count, queued bytes, outstanding bytes, and oldest item age.
- [ ] Test multi-producer concurrency, boundary payloads, cancellation, and shutdown.
- [ ] Verify budget returns to baseline after workload stops.

## 16. Conclusion

Limiting item count does not guarantee memory bounds when payload sizes vary. A queue needs limits on per-item size, total bytes, and entry count. Byte budgets must be reserved atomically across concurrent producers, and reservations must be released cleanly in lifecycle paths when enqueue fails or consumers finish.

When designing:

1. Define clearly what bytes are measured and validate payloads before allocation.
2. Use a max item size to stop any single item from consuming excessive memory.
3. Use a total byte budget to keep many items from accumulating over budget.
4. Keep count-based queue capacity to bound per-entry overhead.
5. Count actual bytes while reading streams and constrain decompressed data.
6. Hold reservations until the pipeline no longer retains the data if bounding total outstanding memory.
7. Release reservations across all error, timeout, cancellation, and shutdown paths.
8. Measure queued bytes, in-flight bytes, heap/direct memory, and RSS under realistic load.

Combining per-item and aggregate byte limits gives queues a predictable memory budget. Paired with backpressure and lifecycle-safe cleanup, systems can absorb variable load without accumulating unbounded data in memory.
