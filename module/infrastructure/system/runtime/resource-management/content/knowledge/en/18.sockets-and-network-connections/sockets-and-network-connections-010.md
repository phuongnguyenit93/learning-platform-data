# Limiting Pending Outbound Bytes for Slow Clients

A server can produce responses faster than a client receives data. Clients on weak mobile networks, client applications that stop reading their sockets, congested connections, or clients intentionally reading very slowly all slow down sending. TCP throttles the data stream, yet response payloads already produced by the application can remain sitting in the server's outbound queue.

If a queue bounds only message count or has no limit at all, a single slow client can pin hundreds of megabytes of payloads, ByteBuffers, object graphs, and request contexts on the heap. Many simultaneous slow clients cause heap growth, heavier GC, long-lived file descriptors and sockets, and tie up executors or event loops. This is a runtime resource management problem, not merely a network throughput problem.

The solution is bounding **pending outbound bytes**, both per connection and server-wide; using high/low watermarks to throttle producers; handling partial writes; enforcing deadlines and policies for non-progressing clients; and releasing buffers/queues promptly on connection close. This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module, focusing on CPU, heap/off-heap, threads, files, sockets, connection pools, and buffers.

## 1. Why Do Slow Clients Make Servers Retain Too Many Resources?

TCP provides an ordered byte stream with flow control and congestion control. When a client reads slowly or the client's receive window shrinks, the server cannot push data out as quickly as before. The kernel can buffer some data in its send buffer; the rest remains inside the application's buffers.

With non-blocking I/O, a write call may:

- Write the entire buffer.
- Write only part of the buffer.
- Write 0 bytes because the socket cannot currently accept more data.

Unwritten bytes must be retained for later sending. If the application keeps generating responses and enqueueing them unboundedly, the pending queue grows continuously.

### 1.1. Two Different Buffer Layers

| Layer | Contents | Managed By |
|---|---|---|
| Application outbound queue | ByteBuffers, payloads, frames, and messages not yet accepted by the socket | Application/framework |
| Kernel socket send buffer | Bytes accepted by the OS from the application yet not fully transmitted/acknowledged | Kernel/network stack |

Bounding the application queue does not automatically bound the kernel send buffer. Conversely, increasing the socket send buffer does not solve an unbounded application queue.

With `SocketChannel.write()`, the returned byte count is the number of bytes accepted by the channel. That does not prove the client application read or processed those bytes; data may still sit in the kernel or network path. The application can decrement its own pending queue on successful write, while monitoring separate socket/kernel metrics to understand the full path.

### 1.2. Impact on Heap and Off-Heap

A pending outbound message can retain:

- Encoded payloads as byte arrays or Strings.
- Heap or direct ByteBuffers.
- Frame headers, compression state, and TLS record buffers.
- Objects referencing requests, user/session state, and tracing contexts.
- Callbacks, promises, or completion handles.

Therefore, counting messages alone is insufficient. A queue of 100 1-KiB messages differs drastically from a queue of 100 10-MiB messages. Measure pending bytes and optionally add an item cap to control small-buffer object overhead.

## 2. Counting Bytes Instead of Only Counting Messages

Define a connection's pending bytes as the total payload bytes created and retained for sending by the application that have not yet been accepted by the socket or discarded per policy.

\[
\text{pendingBytes}
=
\sum_{\text{buffer in queue}}\text{remainingBytes(buffer)}
\]

When enqueueing:

\[
\text{pendingBytes}_{new}
\;=\;
\text{pendingBytes}_{old}
+
\text{bytesEnqueued}
\]

When a socket write succeeds:

\[
\text{pendingBytes}_{new}
\;=\;
\text{pendingBytes}_{old}
-
\text{bytesWritten}
\]

When closing the connection and discarding the queue:

\[
\text{pendingBytes}_{new}=0
\]

You must return the exact reserved byte amount to the global budget and clear buffer references. Double-releasing can turn the global counter negative or allow breaching limits; forgetting to release causes the server to falsely reject new connections even with empty queues.

### 2.1. At Least Three Kinds of Limits

| Limit | Purpose |
|---|---|
| Per-connection pending bytes | One client cannot retain excessive memory |
| Global pending bytes | Total server outbound queues stay within heap/off-heap budget |
| Pending item/buffer count | Prevents millions of tiny buffers from creating large object overhead |

Quotas can also be added per tenant, user, route, or response type. One tenant opening many connections should not multiply the per-connection budget unboundedly.

### 2.2. Deriving Budgets from the Memory Budget

Do not dedicate the entire heap to outbound budgets. Reserve most of the heap for in-flight requests, caches, frameworks, GC headroom, and other objects. Allocate only a load-tested slice to outbound queues.

For example, if a service reserves 256 MiB for pending outbound payloads, set the process-wide limit lower to leave room for ByteBuffer/object overhead and variance. Set per-connection limits small enough that a few slow clients cannot consume the entire global budget.

Payload byte count does not equal exact retained heap. A ByteBuffer has object overhead, backing arrays have alignment/metadata, and TLS or frameworks may keep encoded/unencrypted copies. When hard memory bounds are needed, measure retained memory and direct memory under real workloads and set safety budgets lower.

## 3. Choosing Policies When Queues Reach Thresholds

Do not wait until the queue hits its hard cap before acting. Use two watermarks:

- **High watermark:** stop or throttle producing further output for the connection.
- **Low watermark:** allow producers to resume once pending bytes drop sufficiently low.

For example, a 4 MiB high watermark and 2 MiB low watermark per connection. When the queue exceeds 4 MiB, the server marks the connection non-writable and pauses the producer. When the queue drains below 2 MiB, the server re-enables the producer. The gap between the two thresholds prevents rapid toggling when pending bytes oscillate around a single level.

These numbers are illustrative only; size them according to payloads, heap budget, concurrent connections, and network speeds.

### 3.1. Backpressure Toward Producers

When a client is slow, the server must propagate the signal back to data generation:

- Pause reading/consuming from upstream data sources if supported by protocol and framework.
- Signal upstream publishers to slow down or pause subscriptions.
- Generate the next chunk only when the queue has capacity.
- Do not serialize an entire large response before checking budget.
- Enforce deadlines for producers waiting for writability.

If a producer cannot pause, reject or cancel the work. Capping a queue while still building large payloads prior to enqueueing will not protect the heap.

### 3.2. Policies Upon Reaching the Hard Limit

When pending bytes hit the hard cap, choose based on protocol and business semantics:

| Data Type | Potentially Suitable Policy |
|---|---|
| Standard HTTP response | Cancel response/close connection if unable to complete within deadline |
| Droppable telemetry stream | Drop/coalesce old or new samples according to defined rules |
| State snapshots | Keep only the latest snapshot rather than queueing every snapshot |
| File download | Pause reader source, continue in chunks; on deadline expiry, close and let client resume |
| Guaranteed-delivery messages | Halt producer, persist to durable queue, or fail explicitly; never silently drop |
| Non-critical WebSocket events | Drop/coalesce events by type and sequence if protocol allows |

Never randomly drop bytes from a TCP stream. TCP is an ordered byte stream; dropping part of a frame can make the rest unparseable by the client. Dropping is safe only when the application layer defines message boundaries, sequences, and loss semantics.

## 4. High/Low Watermarks and Hard Caps

A configuration typically includes:

- Low watermark: resume producer.
- High watermark: pause producer.
- Hard per-connection cap: reject further data or close the connection per policy.
- Hard global cap: prevent total pending bytes from exceeding server budget.
- Item cap: bound number of buffers/messages.

The high watermark should sit below the hard cap to leave time for producers to stop. The hard cap serves as the final guardrail when producers do not cooperate or races occur.

Example:

| Level | Pending Bytes per Connection | Action |
|---|---:|---|
| Normal | Under 2 MiB | Continue sending/accepting output |
| Low watermark | 2 MiB | If paused and drained to here, resume producer |
| High watermark | 4 MiB | Pause producer, stop generating new chunks |
| Hard cap | 8 MiB | Reject new output or close connection per policy |

Never set the low watermark equal to the high watermark. Hysteresis reduces thrashing and rapid flipping between writable and non-writable states.

## 5. Non-Blocking Writes and Partial Writes

With non-blocking NIO, socket writes do not necessarily consume the whole buffer. The application must retain the remainder and register for writable events to retry.

The following example illustrates a byte-bounded queue for one connection. All methods on `OutboundQueue` must be invoked on the connection's single event-loop thread; the global budget is a thread-safe counter shared server-wide.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.atomic.AtomicLong;

final class ByteBudget {
    private final long limit;
    private final AtomicLong used = new AtomicLong();

    ByteBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        this.limit = limit;
    }

    boolean tryReserve(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be >= 0");
        }
        while (true) {
            long current = used.get();
            if (bytes > limit - current) {
                return false;
            }
            if (used.compareAndSet(current, current + bytes)) {
                return true;
            }
        }
    }

    void release(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be >= 0");
        }
        if (bytes == 0) {
            return;
        }
        while (true) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("Global byte budget over-released");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }
}

final class OutboundQueue {
    private final Deque<ByteBuffer> buffers = new ArrayDeque<>();
    private final long perConnectionLimit;
    private final int maxBuffers;
    private final ByteBudget globalBudget;
    private long pendingBytes;

    OutboundQueue(long perConnectionLimit,
                  int maxBuffers,
                  ByteBudget globalBudget) {
        if (perConnectionLimit < 0 || maxBuffers < 0) {
            throw new IllegalArgumentException("Queue limits must be >= 0");
        }
        this.perConnectionLimit = perConnectionLimit;
        this.maxBuffers = maxBuffers;
        this.globalBudget = globalBudget;
    }

    // Call only on the connection's event loop.
    boolean tryEnqueue(ByteBuffer source) {
        int bytes = source.remaining();
        if (bytes == 0) {
            return true;
        }
        if (buffers.size() >= maxBuffers ||
                bytes > perConnectionLimit - pendingBytes) {
            return false;
        }
        if (!globalBudget.tryReserve(bytes)) {
            return false;
        }

        try {
            // Queue owns the copy; caller may reuse the original buffer upon return.
            ByteBuffer owned = ByteBuffer.allocate(bytes);
            owned.put(source.duplicate());
            owned.flip();
            buffers.addLast(owned);
            pendingBytes += bytes;
            return true;
        } catch (RuntimeException | Error failure) {
            globalBudget.release(bytes);
            throw failure;
        }
    }

    // SocketChannel must be in non-blocking mode; call when channel is writable.
    long flush(SocketChannel channel) throws IOException {
        long writtenTotal = 0;
        while (!buffers.isEmpty()) {
            ByteBuffer head = buffers.peekFirst();
            int written = channel.write(head);
            if (written > 0) {
                pendingBytes -= written;
                globalBudget.release(written);
                writtenTotal += written;
            }
            if (head.hasRemaining()) {
                break; // Partial write or socket currently cannot accept more.
            }
            buffers.removeFirst();
        }
        return writtenTotal;
    }

    long pendingBytes() {
        return pendingBytes;
    }

    // Call only after the connection has stopped writing and the queue is no longer used.
    void discardAfterClose() {
        long discarded = pendingBytes;
        buffers.clear();
        pendingBytes = 0;
        globalBudget.release(discarded);
    }
}
~~~

This example illustrates only per-connection byte budgets and queues; production code also needs low/high watermarks, max frame sizes, deadlines, metrics, and channel close handling. `tryEnqueue` copies the payload so the queue owns its memory; callers must not mutate source during copying. Here source was already created before calling `tryEnqueue`, so the budget controls only the copy inside the outbound queue; the source payload still consumes memory separately. To hard-bound producer memory as well, reserve capacity before serializing or produce bounded chunks and enqueue chunk by chunk. Buffer ownership can be transferred to avoid copying, provided the producer stops touching the buffer after transfer. Queue operations and `pendingBytes` must be serialized on the event loop; never invoke them directly from multiple threads.

When `flush` writes partially, the queue retains the remainder in the head buffer. The event loop keeps `OP_WRITE` enabled; when the queue empties, clear `OP_WRITE` so the selector does not wake constantly on writable sockets. On connection close, stop all flushes before calling `discardAfterClose`, otherwise the byte budget could be released while another write still runs.

### 5.1. Decrement Pending Only When Bytes Are Accepted

Do not decrement pending bytes upon starting a write call. Decrement only by the positive byte count returned. If write returns 0, preserve the remainder and wait for the next writable event.

If write throws IOException or the connection closes, close/stop the connection, fail remaining promises/messages, then run queue cleanup on the event loop to release the exact pending byte count. Never retain buffers after the connection ends.

### 5.2. Copy or Transfer Ownership?

Copying payloads gives the queue independent ownership, but increases allocations and memory bandwidth. Buffer ownership can be transferred from producer to queue to avoid copies, provided the producer guarantees it will no longer read, mutate, or release the buffer.

With direct buffer pools or reference-counted buffers, retain the reference until all writes complete or the connection closes. Never release a buffer right after enqueueing while the queue still uses it.

## 6. Managing the Global Byte Budget

Per-connection limits alone are insufficient when thousands of connections exist. For instance, 10,000 connections each allowed 4 MiB yield a theoretical allowance of ~40 GiB. Even with every connection under its individual cap, the server can still exhaust heap.

The global budget must be reserved before enqueueing and released when:

- Bytes are accepted by socket write.
- Messages are dropped/rejected before sending.
- The connection closes and the queue is discarded.
- The producer fails before ownership transfers to the queue.

If global reservation fails, the producer must receive backpressure/rejection. Never bypass the global budget simply because a per-connection queue still has space.

### 6.1. Splitting Budgets by Tenant or Traffic Class

The global budget can be monopolized by one tenant or connection group. You can partition by:

- Per-connection cap.
- Per-tenant cap.
- Per-route or traffic-class cap.
- Global process cap.

You do not necessarily need multiple independent counters if rollback is complex. One admission controller can manage hierarchical reservations and guarantee single release.

### 6.2. Avoiding Races Between Enqueue and Close

Enqueue, flush, and close must obey the same lifecycle. Concurrent close and enqueue can cause:

- Byte budget reserved yet buffer never added to queue.
- Queue cleared while producer adds another buffer to a closed connection.
- Budget released twice.
- Callbacks writing after socket close.

A common solution is serializing connection operations on the event loop. Other threads submit commands to the event loop; commands themselves must be admission-controlled before queueing onto the event loop so the command queue does not become another unbounded queue.

If using multiple threads directly, use a state machine/lock or atomic reservation covering both enqueue and close; protecting only the counter is not enough.

## 7. Backpressure in Frameworks and Protocols

Many frameworks expose whether a channel is writable:

- Netty provides write buffer watermarks and `Channel.isWritable()`.
- Reactive Streams provides demand/request so subscribers emit only requested elements.
- HTTP/2 has stream-level and connection-level flow control.
- WebSocket frameworks have outbound buffers and message/connection limits depending on implementation.

Use the framework's backpressure mechanism instead of introducing a second unbounded queue. Even when a framework provides watermarks, verify which layer it measures bytes at, whether it includes TLS/compression buffers, and where the server-wide hard limit sits.

### 7.1. HTTP/2 Has Two Flow-Control Layers

HTTP/2 has flow-control windows at both stream and connection levels. A slow stream can hit its own window limit; the overall connection window also caps bytes in flight across the connection. Still, the application can generate payloads and queue them before handing off to the HTTP/2 stack.

Thus, protocol flow control does not replace application admission control. With multiple streams on one connection, bound pending bytes both per stream and per connection so one stream cannot consume all memory for the connection.

### 7.2. TLS and Compression Change Memory Footprint

Logical payloads, encoded frames, and encrypted records may coexist in memory simultaneously. Compression can shrink or expand output depending on data; TLS adds framing and separate buffers.

Measure budgets at the layer where buffers are actually retained. If the framework manages TLS buffers, monitor both application pending bytes and framework/direct memory. Avoid double-counting the same buffer in dashboards, yet do not overlook copies created by encoding/compression.

## 8. Handling Slow or Non-Reading Clients

Not every large queue indicates a faulty client. A large file download can be legitimate when throughput is steady. Identify slow consumers via multiple signals:

- Pending bytes growing continuously.
- Low or zero write progress over an interval.
- Rising age of the oldest buffered message.
- Queue wait and response duration exceeding SLA.
- Slow TCP ACK progress, shrinking receive windows, or rising retransmissions in OS observations.
- Connection retaining more memory than allocated budget.

TCP ACKs reflect only TCP-layer progress; they do not prove the client application read or processed the data. When business confirmation that the client consumed a message is required, use application-layer acknowledgements. Relying solely on pending bytes can mistakenly disconnect clients steadily downloading large files. Combine queue size with progress rate and deadlines.

### 8.1. Deadlines and Idle Write Timeouts

Enforce:

- Overall deadline for the response/stream.
- Write-progress timeout: zero bytes written within the allowed window.
- Maximum pending age: messages cannot stay queued too long.
- Maximum connection lifetime or idle timeout per protocol.

Upon expiration, stop the producer, fail the response/stream, and close the connection if no safe continuation remains. For retryable request/response interactions, return an appropriate error status before headers/body commit; once partial response bytes are sent, you cannot replace that response with a new status on the same HTTP response.

### 8.2. Slow Client Policy

A policy can consist of:

1. Pause producer at the high watermark.
2. Wait for drainage to the low watermark within a deadline.
3. If no progress occurs, reject further messages or cancel the stream.
4. If the connection keeps holding excessive resources, close the connection.
5. Release queue bytes, buffers, and callbacks/promises after socket writes stop.

For long-lived streams, small heartbeats can be sent if allowed by protocol, though heartbeats do not prove the client consumes payloads. Track write progress on real data.

## 9. Fairness Across Clients

One slow client must not monopolize the global budget and starve other clients. Combine per-connection caps with global budgets; add per-tenant quotas and fair scheduling where needed.

Strategies:

- Round-robin across connections with pending data.
- Weighted fair queuing by tenant/traffic class.
- Bounding bytes flushed per connection per event-loop turn.
- Prioritizing small/interactive responses over bulk transfers if SLAs require.
- Limiting concurrent streams per client.

Never let one connection with a huge queue monopolize the event loop by flushing endlessly in one turn. Set a write quantum—such as maximum bytes or CPU time per turn—then yield to other connections.

## 10. Blocking I/O and Virtual Threads

Virtual threads can make a task-per-connection model scale more easily while waiting on I/O, yet do not eliminate outbound memory budgets. A virtual thread blocked writing to a slow client still pins:

- Request state and object graphs.
- Outgoing payloads.
- Buffers and resource leases.
- Authentication/tracing contexts.
- Connection/session state.

Spawning a virtual thread per response does not replace pending byte limits. If the client stops reading, the task can linger and pin heap. Apply timeouts, admission control, and buffer bounds just as in non-blocking I/O.

With blocking socket APIs, read timeouts like `SO_TIMEOUT` are not general write timeouts. Never assume setting a read timeout bounds `OutputStream.write()`. When tight write progress control is needed, consider non-blocking NIO or APIs/frameworks with explicit write timeout/backpressure semantics.

## 11. Closing Connections and Reclaiming Queues

When closing a connection:

1. Transition connection state to closing to reject new enqueues.
2. Stop producers and callbacks capable of creating further output.
3. Stop registering/listening for writable events.
4. Close the channel/socket per policy.
5. Clear the pending queue once no writes are running.
6. Release global/per-tenant byte reservations and buffer references exactly once.
7. Fail completion promises for unsent messages.
8. Record metrics for discarded bytes and close reason.

Never clear the queue before blocking producers from enqueueing new items. If producer and event loop run on different threads, serialize state transitions and cleanup to prevent leaked reservations or use-after-release.

For reference-counted buffers, release each reference per ownership contract. If a payload is shared across multiple connections, each connection holds its own reference and releases only its own; never free shared memory when the first connection closes.

## 12. Observability: Knowing Why Queues Grow

Monitor at minimum:

| Group | Metric |
|---|---|
| Per connection | Pending bytes, queued buffers/items, oldest item age |
| Global | Total pending bytes, budget utilization, rejected enqueues |
| Progress | Bytes written/sec, last successful write time, zero/partial write counts |
| Backpressure | High-watermark transitions, paused duration, resume count |
| Slow client | Connections exceeding write-progress timeout, connections closed |
| Memory | Heap/direct memory, outbound buffer bytes, allocation rate |
| Socket | Open sockets/FDs, send queue/kernel metrics if OS exposes |
| Framework | Writable channels, pending promises, TLS/compression buffers |
| Outcome | Bytes discarded, failed responses, client disconnect reasons |

Configure alerts on global budget utilization and trends, such as pending bytes climbing across multiple windows or many connections hitting write-progress timeouts. Never add IP or connection ID as metric labels because cardinality explodes; use sampled logs/traces for individual connections.

### 12.1. Diagnosing with the OS

On Linux, inspect sockets and queues with tools like:

~~~bash
ss -tin
ss -m
cat /proc/net/sockstat
~~~

These commands expose TCP state, retransmissions, send/receive queues, or socket memory depending on kernel and privileges. Interpret them alongside application pending bytes; the kernel send queue differs from the framework's queue.

On Windows, use TCP connection counters, Performance Monitor, and platform network diagnostic tools to view connection counts, send queues/throughput, and retransmissions. Always correlate with application metrics because the OS has no visibility into messages queued inside Java.

## 13. Workflow for Investigating Growing Outbound Queues

1. Measure global pending bytes, connections above high watermark, and queue age.
2. Classify workload: file downloads, event streams, API responses, WebSockets, or HTTP/2.
3. Check write progress, partial/zero writes, and socket/kernel send queues.
4. Identify which producers keep generating output while consumers lag.
5. Pause or throttle producers.
6. Verify per-connection, tenant, and global byte budgets are enforced on every enqueue path.
7. Close or cancel non-progressing connections per deadline.
8. Verify queue clear/release cannot race with writers or producers.
9. Inspect heap/direct memory and retained buffer counts.
10. Ramp load back up gradually and verify low-watermark resume works properly.

Do not simply increase socket send buffers, heap, or queue caps to mask the problem. If sustained producer rate exceeds client consumption rate, queues will keep growing until hitting whatever limit comes next.

## 14. Load Testing Slow Clients

A useful test should simulate slow-reading clients, temporary read pauses, and mid-stream disconnects.

Procedure:

1. Create multiple clients with varied read rates: normal, slow, pause/resume, and non-reading.
2. Send small, medium, and large responses.
3. Ramp connection count and producer rate in steps.
4. Measure pending bytes per connection and server-wide.
5. Verify high watermarks pause producers and low watermarks resume properly.
6. Hit per-connection caps and global caps; verify rejection policies.
7. Disconnect clients while queues hold data; verify buffers and reservations release.
8. Verify one slow client does not starve fast clients.
9. Monitor heap, direct memory, GC, sockets/FDs, and event-loop latency.
10. Verify pending bytes return to baseline after clients close or finish.

Test both large payloads and many small messages. Byte caps protect payload memory; item caps protect object overhead. If using TLS/compression, run tests with production settings to measure extra buffers too.

## 15. Common Mistakes

1. **Limiting only message count:** message sizes vary widely.
2. **Limiting only per connection:** aggregate connections push global memory past budget.
3. **Having no item cap:** millions of tiny buffers still create heavy object overhead.
4. **Decrementing pending on enqueue or write start:** decrement only when bytes are accepted by the socket or discarded.
5. **Assuming one write sends the whole buffer:** non-blocking writes can be partial or return 0.
6. **Ignoring queue cleanup on connection close:** global reservations and direct buffers leak.
7. **Building large payloads before admission checks:** heap is already consumed before queue rejection.
8. **Only increasing SO_SNDBUF:** does not bound application queues.
9. **Letting producers keep running at high watermark:** queues still grow despite watermarks.
10. **Using one global cap without per-client fairness:** one client can consume the whole budget.
11. **Closing clients solely on queue size:** can mistakenly kill steady large downloads.
12. **Using SO_TIMEOUT as a write timeout:** read timeout is not a general write deadline.
13. **Arbitrarily dropping bytes from a TCP stream:** corrupts framing and protocol.
14. **Believing virtual threads solve slow consumers:** tasks still hold payloads, buffers, and request state.
15. **Ignoring direct/framework/TLS buffers:** heap metrics alone omit part of the memory footprint.

## 16. Outbound Byte Limiting Checklist

- Measure pending bytes per connection and global process.
- Set per-connection, per-tenant, global byte budgets, and item caps.
- Run admission checks before allocating/serializing large payloads.
- Enforce high/low watermarks and producer backpressure.
- Handle partial writes and zero-byte writes properly.
- Decrement pending bytes only by bytes actually accepted by sockets or discarded.
- Enforce deadlines/write-progress timeouts for slow clients.
- Define clear hard-cap policies: pause, reject, semantic drop/coalesce, or close.
- Never arbitrarily drop bytes from a TCP stream.
- Clean up queues, buffers, and global reservations exactly once on close.
- Serialize enqueue/flush/close or protect with a safe state machine.
- Enforce fairness so one client cannot exhaust the entire budget.
- Monitor heap, direct memory, TLS/framework buffers, and socket metrics.
- Load test with slow clients, non-reading clients, and mid-stream disconnects.
- Verify pending bytes return to baseline after completion/close.

Bounding pending outbound bytes turns client speed into a controllable budget. When every connection has its own cap, the server enforces a global budget, producers pause at the high watermark, partial writes are accounted accurately, and non-progressing clients are handled by deadlines, one slow connection can never pin unbounded heap, buffers, and socket resources across the application.
