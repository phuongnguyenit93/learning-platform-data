# Designing Controlled Application Shutdown and Bounded Write Timeouts

An application persisting data to files must handle two simultaneous demands: write requests need bounded wait times so threads are not blocked indefinitely, and when the application shuts down, accepted writes must follow a recoverable sequence. Simply calling `close()` in a shutdown hook can stop the application with data still sitting in the queue; simply putting a timeout on the write API can leave callers timing out while the transaction is still being written and committed.

A proper design distinguishes request admission, journal append, forcing data, publishing commit metadata, and returning the caller ACK. It also defines an explicit shutdown protocol: stop accepting new writes, wait for in-flight writes, drain the queue, force data, publish checkpoints/manifests, close channels, and finally release locks.

This article presents the shutdown lifecycle, bounded queues and backpressure, admission and commit timeouts, indeterminate write outcomes when callers time out, Java implementation patterns, file I/O timeout limitations, and crash/restart testing. The goal is to uphold the durability contract while allowing the application to stop within a bounded window.

## 1. Why Is a Shutdown Protocol Needed?

A file store often uses a writer thread receiving requests from multiple application threads. The writer batches items, appends records, writes commit markers, forces the channel, and returns ACKs. If the application halts right after the last request is enqueued, buffered items may remain unwritten. If another thread closes the `FileChannel` while the writer is mid-write, behavior depends on I/O state and provider; it does not substitute for draining.

A shutdown protocol must ensure:

- No new write requests are accepted after quiesce begins.
- Already accepted requests reach a clear outcome: committed, guaranteed unprocessed, or indeterminate (`outcome unknown`) requiring lookup/idempotent retry.
- Channels are not closed out from under a writer finishing an active batch.
- Data and commit metadata are forced according to the durability contract.
- Manifests/`CURRENT` pointers reference only complete, verified files.
- Old readers and writer locks follow their defined lifecycles.
- Shutdown has a deadline; upon expiration, the application explicitly reports unfinished work.

`close()` is only a resource operation. Shutdown is a coordination protocol spanning multiple components and states.

## 2. Lifecycle of a File-Backed Application

A straightforward state machine:

| State | Meaning | Write behavior |
|---|---|---|
| `STARTING` | Open storage, recover journal, acquire locks, verify manifest. | Reject requests. |
| `RUNNING` | Storage is ready. | Accept writes per queue capacity. |
| `QUIESCING` | Beginning shutdown; closing admission. | Reject new writes. |
| `DRAINING` | Processing already accepted requests. | Accept no more; finish current queue. |
| `FLUSHING` | Forcing journals/data and final commit metadata. | Accept no more. |
| `PUBLISHING` | Publishing required checkpoints/manifests. | Accept no more. |
| `CLOSING` | Closing channels, file handles, and resources. | Accept no more. |
| `STOPPED` | Cleanly stopped. | Reject writes. |
| `STOP_INCOMPLETE` | Deadline expired or error prevented clean completion. | Recovery required on restart. |

Shutdown flow:

~~~text
RUNNING
   |
   v
QUIESCING -- reject new writes
   |
   v
DRAINING -- finish accepted requests
   |
   v
FLUSHING -- force journal/data
   |
   v
PUBLISHING -- checkpoint/manifest commit
   |
   v
CLOSING -- close channels, release locks
   |
   v
STOPPED
~~~

If any phase exceeds the deadline or fails, state transitions to `STOP_INCOMPLETE`. The application must never report `STOPPED` simply because a shutdown hook finished running.

### 2.1. Quiesce Before Draining

Quiescing means stopping the arrival of new work. Ordering matters:

1. Mark the service as no longer accepting write requests.
2. Stop intake from HTTP/RPC/message consumers or schedulers.
3. Stop spawning new background jobs.
4. Wait for requests already past admission to finish enqueueing or be rejected.
5. Only then drain the queue.

If you drain before closing admission, a request can be enqueued right after the worker sees an empty queue and exits—a race condition that loses requests the API already marked accepted.

### 2.2. Distinguishing In-Flight Requests from Queued Requests

At shutdown time, track:

- Requests waiting in the queue.
- Requests pulled by the writer but not yet forced.
- Transactions forced but not yet ACKed.
- Callers waiting on results.
- Requests rejected due to quiesce or a full queue.

An empty queue does not prove draining is complete: the writer may still be processing a batch outside the queue.

## 3. Defining Write Timeouts Precisely

The term “write timeout” often conflates several distinct waits. Separate them:

| Timeout | Starts / ends | When expired |
|---|---|---|
| Admission timeout | Waiting to acquire enqueue rights and queue space. | Request was not accepted; caller may retry as a new request if no side effect occurred. |
| Queue wait timeout | Time spent sitting in queue before writer pulls it. | Can signal slowness/stalls; never drop the item without a cancellation protocol. |
| Commit wait timeout | Caller waiting for ACK after request was accepted. | Outcome may be unknown; request can still commit after timeout. |
| Shutdown deadline | From start of quiesce until service stops. | Report `STOP_INCOMPLETE`; never claim data was forced unless confirmed. |
| I/O operation timeout | Time bound on `write`/`force` syscalls. | Java `FileChannel` provides no portable timeout for `force()`. |

Never lump every timeout into a single number without defining semantics. Callers must know whether a request was accepted and whether a timeout means “definitely uncommitted” or “result not yet received”.

### 3.1. Admission Timeout

The admission timeout bounds how long a request waits to enter the bounded queue. When the queue is full, the system can:

- Wait until space opens within the deadline.
- Fail fast with `OVERLOADED`.
- Apply load-shedding policies by request class.

If the admission timeout expires before enqueueing succeeds, the writer never accepted the request. The API can return `WriteNotAccepted` or HTTP 429/503 depending on protocol.

### 3.2. Commit Wait Timeout

Once enqueued successfully, the request has been accepted. Even if the caller times out waiting for the ACK, the writer may still:

1. Pull the request from the queue.
2. Append the record and commit marker.
3. Force the channel.
4. Complete the future.

The caller timed out, yet the transaction committed. Therefore, timeouts after admission must be reported as `OUTCOME_UNKNOWN` unless storage proves the request never started or rolled back.

Never call `Future.cancel(true)` and assume the write was cancelled. Interruption does not guarantee aborting an in-progress filesystem operation or rolling back written bytes.

### 3.3. Retries Must Use a Stable Transaction ID

When a caller receives `OUTCOME_UNKNOWN`, it queries by transaction ID or retries with the same ID. Storage must persist the transaction ID inside the commit record and reconstruct the lookup table on restart.

~~~text
Caller submits tx-501
        |
        v
Queue accepts tx-501
        |
        v
Caller reaches commit-wait timeout
        |
        +----> Return OUTCOME_UNKNOWN
        |
        v
Writer may still commit tx-501
        |
        v
Caller queries/retries tx-501
        |
        +---- committed --> return original result
        |
        +---- absent and safely not committed --> execute once
~~~

If a retry generates a new transaction ID, a transaction that committed despite a lost ACK may execute a second time. The idempotency key is part of the write API, not an optional client convenience.

## 4. Use Monotonic Deadlines Instead of Wall-Clock Time

Internal timeouts should rely on `System.nanoTime()`, not `Instant.now()` or `System.currentTimeMillis()`, to calculate remaining time. Wall-clock time can jump due to NTP adjustments, manual edits, or timezone shifts.

Deadline pattern:

~~~java
long deadline = System.nanoTime() + timeout.toNanos();

static long remainingNanos(long deadline) {
    return Math.max(0L, deadline - System.nanoTime());
}
~~~

For practical timeouts shorter than roughly half the `long` `nanoTime` range, deadline subtraction works safely across wraparound. Validate against negative/invalid timeouts and handle `Duration.toNanos()` potentially throwing `ArithmeticException` on huge durations.

Pass the same absolute deadline across admission, draining, and closing. Starting a fresh full timeout at every stage can make total shutdown exceed the orchestrator's grace period.

### 4.1. Timeouts Do Not Bound Every Syscall

Application deadlines can bound waiting on queues, locks, or futures. They do not turn `FileChannel.write()` or `FileChannel.force()` into timed I/O. A thread can block inside the filesystem/provider longer than expected.

Therefore, document clearly:

- Which deadlines are enforced in Java.
- Which operations can only check deadlines before and after syscalls.
- Who kills/restarts the process if I/O hangs.
- How recovery determines commit status after restart.

## 5. Bounded Queues and Backpressure

Unbounded queues allow producers to keep enqueueing while disk lags. Memory grows until GC pressure or `OutOfMemoryError` crashes the application. A bounded queue creates an explicit backpressure point.

### 5.1. Sizing Capacity by Bytes and Latency

Counting requests alone is insufficient when payload sizes vary widely. You may need bounds on:

- Request count.
- Total queued payload bytes.
- Maximum single-write size.
- In-flight batch count.

Size capacity from memory budgets and acceptable queue latency. For example, a 1,000-request queue is tiny at 1 KB per request but massive at 8 MB per request.

### 5.2. Queue-Full Policies

| Policy | When appropriate | Risk |
|---|---|---|
| Bounded wait | Callers can tolerate brief delays. | Holds request threads during slow disk periods. |
| Fast rejection | API latency must stay predictable. | Callers must handle retry/backoff. |
| Shed low-priority work | Requests can be classified. | Must never discard already accepted transactions. |
| Separate queues | Workloads have distinct priority classes. | Risk of starvation without quotas. |

Never drop a request after returning `accepted` unless the API explicitly defines cancellation/rollback. Rejecting before admission when the queue is full provides the clearest semantics.

### 5.3. Avoiding Retry Storms

When disk slows down, every caller retrying immediately amplifies queue pressure. Use exponential backoff with jitter, cap retries, and keep transaction IDs stable. When receiving `OUTCOME_UNKNOWN`, clients should query the transaction before re-submitting.

## 6. The Writer Thread and the ACK Point

For an append-only file, a single writer thread simplifies ordering and batching. Producers submit requests carrying a transaction ID and a future; the writer serializes records, appends commit markers, forces per batch policy, and only then completes futures.

A batch cycle:

1. Pull a group of accepted requests.
2. Encode each request into a frame with length, transaction ID, payload, and checksum/commit metadata.
3. Append all frames in order.
4. Force the channel per durability contract.
5. Complete request futures in the batch only after `force` succeeds.

If `force` fails or the worker stops mid-batch, the outcome of requests whose writes started becomes indeterminate. Recovery must scan frames and commit markers to reconstruct state per the transaction protocol.

### 6.1. Batching Trades Off Latency and Throughput

Larger batches reduce `force` frequency, yet increase wait time for the first request and increase the number of indeterminate transactions if a crash occurs mid-batch. Smaller batches lower latency at the cost of higher sync I/O overhead. Choose based on:

- Target p95/p99 write latency.
- Durability requirements.
- Requests per second.
- Record sizes.
- Cost of `force` on the target filesystem/device.

Flush a batch whenever any threshold trips: record count, total bytes, or maximum batch wait time. Never leave a batch waiting indefinitely just to accumulate more items.

### 6.2. Force Before ACK

If the API promises “ACK means durable”, the writer completes futures only after `channel.force(...)` succeeds and commit markers fall within the forced region. For file metadata or new files, handle directory entries/manifests per the durability protocol.

If the API guarantees only “enqueued” or “written to page cache”, name the ACK accordingly—such as `ACCEPTED` or `BUFFERED`. Never call it `COMMITTED`.

## 7. Java: Bounded Admission and Commit Wait Timeout

This Java 17 example illustrates admission and ACK waiting. `PendingWrite`, the bounded queue, the writer loop, and frame encoding belong to the storage service implementation.

~~~java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.locks.ReentrantLock;

record PendingWrite(
        String transactionId,
        byte[] payload,
        CompletableFuture<Void> committed) {}

final class WriteOutcomeUnknownException extends IOException {
    private final String transactionId;

    WriteOutcomeUnknownException(String transactionId, Throwable cause) {
        super("Commit result is unknown for transaction " + transactionId, cause);
        this.transactionId = transactionId;
    }

    String transactionId() {
        return transactionId;
    }
}

final class WriteAdmission {
    private final ArrayBlockingQueue<PendingWrite> queue =
            new ArrayBlockingQueue<>(512);
    private final ReentrantLock admissionLock = new ReentrantLock();
    private volatile boolean accepting = true;

    void append(String transactionId, byte[] payload, Duration timeout)
            throws IOException, InterruptedException, TimeoutException {
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be non-negative");
        }
        long deadline = System.nanoTime() + timeout.toNanos();
        CompletableFuture<Void> committed = new CompletableFuture<>();
        PendingWrite request = new PendingWrite(
                transactionId, payload.clone(), committed);

        long remaining = Math.max(0L, deadline - System.nanoTime());
        if (!admissionLock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            throw new TimeoutException("Timed out before write admission");
        }

        try {
            if (!accepting) {
                throw new IOException("Storage is quiescing; write not accepted");
            }
            remaining = Math.max(0L, deadline - System.nanoTime());
            if (!queue.offer(request, remaining, TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("Write queue is full; write not accepted");
            }
        } finally {
            admissionLock.unlock();
        }

        try {
            remaining = Math.max(0L, deadline - System.nanoTime());
            committed.get(remaining, TimeUnit.NANOSECONDS);
        } catch (TimeoutException timeoutAfterAdmission) {
            throw new WriteOutcomeUnknownException(
                    transactionId, timeoutAfterAdmission);
        } catch (InterruptedException interruptedAfterAdmission) {
            Thread.currentThread().interrupt();
            throw new WriteOutcomeUnknownException(
                    transactionId, interruptedAfterAdmission);
        } catch (ExecutionException writeFailure) {
            Throwable cause = writeFailure.getCause();
            if (cause instanceof IOException ioException) {
                throw ioException;
            }
            throw new IOException("Writer failed", cause);
        }
    }

    boolean stopAdmissionUntil(long deadline) throws InterruptedException {
        long remaining = Math.max(0L, deadline - System.nanoTime());
        if (!admissionLock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        try {
            accepting = false;
            return true;
        } finally {
            admissionLock.unlock();
        }
    }
}
~~~

`admissionLock` closes the race between enqueueing and quiescing: once `stopAdmissionUntil` sets `accepting=false`, no further request can enter the queue. `queue.offer` uses a timeout so shutdown only waits for an in-progress admission up to a bounded limit.

This example caps element count at 512 without capping total payload bytes, and clones the payload prior to admission succeeding. In production, enforce a max payload size and reserve byte budget before copying/enqueueing; release the reservation when the writer pulls the item or when admission fails. Bounding only item count still lets a few huge payloads exhaust the heap.

If `append` throws `TimeoutException` before entering the queue, the request was not accepted. If it throws `WriteOutcomeUnknownException`, the request entered the queue and may still commit; the caller must query or retry using the same transaction ID. This sample deliberately does not cancel the future when the caller times out.

The example shares one end-to-end deadline across admission and ACK wait. If the API needs two independent budgets, compute `admissionDeadline` and `commitDeadline` separately and report which timeout expired. Never silently grant a brand-new full timeout after the request enters the queue.

In a complete implementation, the writer loop completes futures after `force` succeeds. Upon an I/O failure, the worker must distinguish unstarted requests from partially appended ones; started requests without commit confirmation must fail with outcome unknown, whereas requests guaranteed still in the queue untouched by the worker can fail as not processed.

## 8. Draining the Queue and Stopping the Writer Within a Deadline

Once admission closes, the writer keeps pulling requests until the queue is empty and no batch remains in flight. Only the writer thread touches or closes the channel.

Loop pattern:

~~~java
boolean writerHealthy = true;
try {
    while (accepting || !queue.isEmpty()) {
        PendingWrite first = queue.poll(100, TimeUnit.MILLISECONDS);
        if (first == null) {
            continue;
        }

        List<PendingWrite> batch = new ArrayList<>();
        batch.add(first);
        queue.drainTo(batch, MAX_BATCH_SIZE - 1);

        try {
            for (PendingWrite request : batch) {
                appendFrame(channel, request.transactionId(), request.payload());
            }
            channel.force(true);

            // ACK only after the batch has been forced.
            for (PendingWrite request : batch) {
                request.committed().complete(null);
            }
        } catch (IOException failure) {
            for (PendingWrite request : batch) {
                request.committed().completeExceptionally(
                        new WriteOutcomeUnknownException(
                                request.transactionId(), failure));
            }
            stopWorkerAndFailUnstartedRequests(failure);
            writerHealthy = false;
            break;
        }
    }

    if (writerHealthy) {
        channel.force(true);
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    stopWorkerAndFailUnstartedRequests(interrupted);
} finally {
    channel.close();
}
~~~

This is pseudocode for the writer loop: `appendFrame`, `stopWorkerAndFailUnstartedRequests`, and error handling must match the real journal format. The failure helper must close admission, fail queued requests guaranteed untouched by the worker, and report the active batch as outcome unknown. If `queue.poll` is interrupted, the worker must restore the interrupt flag and fail remaining futures as guaranteed unprocessed so callers never hang forever. In production code, `accepting` must be read/updated under `admissionLock` coordination; a timed `poll` lets the worker detect when the queue has drained. If the worker dies unexpectedly, all remaining futures must complete exceptionally so callers do not wait indefinitely.

### 8.1. Shutdown Coordinator

The coordinator closes admission, waits for the worker to exit, and checks the deadline:

~~~java
boolean shutdownWriter(Duration timeout) throws InterruptedException {
    long deadline = System.nanoTime() + timeout.toNanos();

    if (!writeAdmission.stopAdmissionUntil(deadline)) {
        return false;
    }

    long remaining = Math.max(0L, deadline - System.nanoTime());
    if (remaining > 0L) {
        long millis = TimeUnit.NANOSECONDS.toMillis(remaining);
        int nanos = (int) (remaining - TimeUnit.MILLISECONDS.toNanos(millis));
        writerThread.join(millis, nanos);
    }

    return !writerThread.isAlive();
}
~~~

This assumes `writerThread` owns the channel and handles its own final `force` and `close` after draining. If the method returns `false`, the writer did not exit before the deadline; the caller must record `STOP_INCOMPLETE`. Never close the channel from the coordinator to force the writer to stop, as that interrupts I/O mid-flight and leaves batch outcomes indeterminate.

## 9. Complete Application Shutdown Sequence

An application typically combines an HTTP server, message consumers, schedulers, background jobs, and a file store. Shut them down in reverse dependency order:

1. Mark the instance as draining so load balancers stop routing new requests.
2. Stop consuming new messages; commit/ACK broker offsets per application semantics.
3. Stop schedulers and prevent new background jobs.
4. Close write admission in application services.
5. Wait for in-flight requests to finish or hit request deadlines.
6. Drain the writer queue and complete batches.
7. Force journals/data per durability contract.
8. Write required checkpoints/manifests and publish commit metadata.
9. Close file channels, directory watchers, and other resources.
10. Release writer locks once no writer interacts with storage.
11. Mark `STOPPED` and allow the process to exit.

Subsystem order depends on architecture. For example, message consumers must stop polling before closing write admission; ACKing the broker before committing to file risks losing messages. Committing to file before ACKing the broker can redeliver messages, which idempotency keys handle.

### 9.1. Release the Lock Last

The writer lock protects storage from other processes. Never release the lock while the worker can still append or publish manifests. Releasing the lock prematurely lets a second process open storage and write concurrently with the first.

Hold the lock until after forcing, publishing, and closing channels. On restart, the new process acquires the lock and runs recovery before accepting writes.

### 9.2. Shutdown May Be Invoked Multiple Times

Frameworks, signal handlers, and shutdown hooks may all trigger shutdown. `shutdownGracefully` must be idempotent:

- The first call transitions `RUNNING` to `QUIESCING`.
- Subsequent calls join and await the same completion future.
- Never enqueue duplicate sentinels or run multiple final publishes.
- Never force or close the same channel from multiple threads.

Use one shutdown coordinator or a single `CompletableFuture` representing the shutdown outcome. The final state must reflect whether shutdown succeeded or ended incomplete, not merely that stop was requested.

## 10. Shutdown Hooks: Last Line of Defense, Not the Primary Protocol

Java shutdown hooks can be registered via `Runtime.getRuntime().addShutdownHook`. The JVM invokes hooks during shutdown, though execution order across hooks is unspecified and hooks may run concurrently.

A shutdown hook should:

- Call the same idempotent shutdown coordinator.
- Enforce a short, finite deadline.
- Never depend on another hook having run first.
- Avoid spawning new threads for cleanup work.
- Never wait indefinitely on network calls or unbounded locks.
- Never call `System.exit()` inside a hook.
- Log clearly if shutdown ends incomplete.

Example:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        boolean stopped = application.shutdownGracefully(
                Duration.ofSeconds(20));
        if (!stopped) {
            System.err.println(
                    "Shutdown deadline expired; recovery is required");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        System.err.println("Shutdown interrupted; recovery is required");
    }
}, "application-shutdown"));
~~~

This is strictly a safety net. Applications should use explicit lifecycle callbacks so orchestration begins quiescing early, such as upon receiving `SIGTERM` or container termination notices. Shutdown hooks do not run on power loss, `Runtime.halt`, `kill -9`, or JVM crashes.

## 11. Timeout Limitations of FileChannel and Filesystems

`FileChannel.write()` and `FileChannel.force()` are synchronous operations. The APIs accept no timeout parameters. Thread interrupts or `Future.cancel(true)` are not guaranteed to abort syscalls blocked on a filesystem or storage device.

### 11.1. What Can Be Bounded?

You can bound:

- Acquiring admission locks with `tryLock(timeout, unit)`.
- Waiting for queue space with `offer(timeout, unit)`.
- Waiting on commit futures with `get(timeout, unit)`.
- Waiting on worker shutdown with `join(timeout)`.
- Remote backup/KMS calls if the client supports timeouts.

You can check deadlines before and after, but cannot guarantee portable hard timeouts on:

- A `FileChannel.force()` call.
- A blocked synchronous filesystem write.
- A filesystem/provider retrying underlying device errors.
- An unresponsive storage device or network filesystem.

### 11.2. Never Assume a Thread Timeout Stops Underlying I/O

This pattern does not guarantee I/O halts after 2 seconds:

~~~java
Future<?> force = executor.submit(() -> channel.force(true));
force.get(2, TimeUnit.SECONDS);
~~~

`get` can time out while the underlying task keeps running. `cancel(true)` only requests an interrupt; it does not guarantee the filesystem syscall stopped or stopped mutating data. Never launch repeated `force` tasks after every timeout, as they can pile up on storage and make matters worse.

### 11.3. When Hard Shutdown Deadlines Are Mandatory

If operations dictate the process must exit within a hard deadline:

- Design durability and recovery so the process can be killed at any instant.
- Use an external supervisor or container orchestrator that sends a graceful signal and kills the process after the grace period.
- Persist transaction IDs so callers can query outcomes after restart.
- Implement recovery scans and idempotent replay.
- Monitor `force` latency and unresponsive devices.

Alternatively, isolate storage writes into a dedicated process/service. Applications submit requests with IDs and deadlines over IPC/RPC; the writer service manages durability and recovery. Client-side deadlines still do not mean the writer cancelled the request.

## 12. Graceful Shutdown vs. Crash Recovery

Graceful shutdown is the optimal path when the process has time. Crash recovery is the mandatory path when it does not.

| Aspect | Graceful shutdown | Crash recovery |
|---|---|---|
| Write admission | Closed before draining. | Closed by default at startup. |
| In-memory queue | Drained and committed. | Lost; reconstructed from durable journal/transaction metadata. |
| In-flight batch | Completed and forced if deadline allows. | Scan frames/commit markers; discard uncommitted tail. |
| Checkpoint | Write final checkpoint after durable output. | Use last valid checkpoint and verify source identity. |
| Manifest | Publish if output is complete. | Select existing valid manifest/commit point. |
| Temporary files | Cleaned up after verification. | Classify orphans; never treat temp as current. |
| Lock | Released after writer stops. | New process acquires a new lock and runs recovery. |

Never skip recovery simply because graceful shutdown exists. A process can be killed immediately after receiving a stop signal.

## 13. Timeouts Across Application Layers

Propagate deadlines from request boundaries down to storage while giving each layer clear semantics.

### 13.1. HTTP/RPC Requests

APIs can accept:

- Request deadline.
- Transaction ID / idempotency key.
- Payload size limits.
- Priority/class if applicable.

If a request times out before admission, report clearly that it was not accepted. If it times out after admission, return pending/unknown along with the transaction ID so the caller can query status.

### 13.2. Message Consumers

With message brokers, never ACK a message before the file store commits when zero data loss is required. If commit succeeds but broker ACK fails, redelivery occurs; transaction IDs prevent double application. Broker visibility timeouts/leases should exceed or renew during processing, yet never substitute for file store durability.

### 13.3. Background Jobs

Long-running jobs need checkpoints and cancellation tokens. Cancellation should stop pulling new batches, finish or roll back the active batch per protocol, force a checkpoint, and transition to `PAUSED` or `CANCELLED`. Never interrupt threads arbitrarily mid-record append.

## 14. Monitoring Shutdown and Write Latency

Useful metrics:

| Metric | Type | Purpose |
|---|---|---|
| `storage_write_queue_depth` | Gauge | Queued request count. |
| `storage_write_queue_bytes` | Gauge | Queued payload bytes. |
| `storage_write_admission_timeout_total` | Counter | Requests rejected due to admission timeout. |
| `storage_write_commit_wait_timeout_total` | Counter | Caller timeouts after admission. |
| `storage_write_outcome_unknown_total` | Counter | Outcomes requiring lookup/idempotent retry. |
| `storage_write_commit_duration_seconds` | Histogram | Latency from admission to durable ACK. |
| `storage_force_duration_seconds` | Histogram | Force latency. |
| `storage_shutdown_duration_seconds` | Histogram | Shutdown duration per phase. |
| `storage_shutdown_incomplete_total` | Counter | Shutdowns hitting deadlines or errors. |
| `storage_uncommitted_requests` | Gauge | Accepted requests awaiting durable ACK. |
| `storage_last_durable_sequence` | Gauge | Latest forced/committed watermark. |

Never attach transaction IDs or file paths as metric labels because cardinality grows unboundedly. Record those values in structured logs or traces.

### 14.1. Alert on Impact

- Queue depth/bytes persistently near capacity.
- Rising admission timeouts.
- Rising commit wait timeouts or outcome-unknown counts.
- `force` p99 exceeding latency budget.
- Uncommitted request count failing to drain.
- Recurring `STOP_INCOMPLETE` shutdowns.
- Stalled `last_durable_sequence`.
- Shutdown drain duration approaching the termination grace period.

A single `STOP_INCOMPLETE` can be a stronger signal than a generic “process stopped” log. Track the root cause and the last completed stage.

## 15. Testing Shutdown and Timeouts

Tests must verify both caller-visible responses and post-restart disk state.

| Scenario | What to verify |
|---|---|
| Queue has space | Request accepted and ACKed after `force`. |
| Queue full | Admission timeout/rejection triggers before acceptance. |
| Caller times out after admission | Outcome unknown; writer can still commit. |
| Retry with same transaction ID | Returns previous result or commits at most once. |
| Shutdown with empty queue | Writer forces/closes and stops within deadline. |
| Shutdown with queued items | Admission closes first; queue drains completely. |
| Request races with quiesce | Request is either accepted before quiesce and drained, or rejected; never slips between. |
| Shutdown mid-batch | Batch commits completely or recovery classifies transaction cleanly. |
| Slow `force` | Coordinator reports incomplete; never pretends I/O was cancelled. |
| Shutdown called twice | Shares one completion result; no double close or publish. |
| Shutdown hook executes | Hook invokes coordinator with bounded deadline, never hangs. |
| `SIGKILL`/process halt | Startup recovery handles lost queue and journal tail. |
| Lock release | Second process writes only after old writer stopped. |
| Worker I/O failure | Futures complete exceptionally; callers never hang forever. |

### 15.1. Failpoints Around Shutdown

Insert failpoints:

- After closing admission.
- After draining the queue but before `force`.
- After `force` but before manifest/checkpoint publish.
- After publish but before final ACK.
- After closing channel but before releasing lock.
- After releasing lock but before process exit.

Start a fresh process, acquire the lock, run recovery, and inspect committed watermarks, transaction IDs, and manifest references. For power-loss tests, use environments simulating cache loss; `Runtime.halt()` tests only process crashes.

### 15.2. Verifying Deadlines

Timing tests should not assert exact millisecond precision due to scheduler and filesystem jitter. Verify:

- Admission wait does not exceed timeout plus a reasonable tolerance.
- Shutdown coordinator returns incomplete when the worker fails to exit before the deadline.
- No extra timeout budgets are granted per phase.
- The worker can continue draining after a caller's commit wait timeout.
- No unbounded background retry threads leak on timeout.

## 16. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Calling only `close()` in shutdown hook | Queue and batches may remain undrained/unforced. | Quiesce, drain, force, publish, close. |
| Draining before closing admission | New requests enter after worker sees empty queue. | Close admission first, then drain. |
| Unbounded queue | Memory grows when disk lags. | Bounded queue with backpressure. |
| Single timeout for all stages | Caller cannot tell if request was accepted. | Separate admission timeout and commit wait timeout. |
| Treating timeout as cancelled write | Transaction can still commit post-timeout. | Outcome unknown and idempotency keys. |
| Calling `Future.cancel(true)` and trusting I/O stopped | Filesystem syscall may still be running. | Design recovery and external process deadlines. |
| ACKing before `force` yet calling it durable | Crash can lose ACKed writes. | ACK after commit/force per contract. |
| Closing channel from shutdown thread | Can cut across an active writer. | Writer thread owns and closes its channel. |
| Releasing lock before writer stops | Another process can write concurrently. | Release lock after close. |
| Relying on shutdown hooks for all cleanup | Hooks may not run and order is unguaranteed. | Lifecycle coordinator; hooks are safety nets only. |
| Using wall-clock time for timeouts | Clock jumps skew deadlines. | `System.nanoTime()`. |
| Reporting `STOPPED` when grace period expires | Masks unforced data. | `STOP_INCOMPLETE` and recovery on restart. |

## 17. Design Checklist

- [ ] Explicit state machine: `STARTING`/`RUNNING`/`QUIESCING`/`DRAINING`/`FLUSHING`/`PUBLISHING`/`CLOSING`/`STOPPED`.
- [ ] Write admission closes before draining the queue.
- [ ] Bounded queue caps request count and payload bytes where needed.
- [ ] Explicit backpressure/rejection policy when queue is full.
- [ ] Admission timeout separated from commit wait timeout.
- [ ] Post-admission timeouts report `OUTCOME_UNKNOWN` when commit status is unclear.
- [ ] Every write carries a stable transaction ID and supports idempotent retries.
- [ ] Writer ACKs after commit marker and `force` per durability contract.
- [ ] Checkpoints/manifests publish in proper write order.
- [ ] Monotonic deadlines shared across shutdown phases.
- [ ] No claims of portable hard timeouts on `FileChannel.force()`.
- [ ] Interrupts/`Future.cancel` never treated as I/O rollback.
- [ ] Writer thread owns the channel and closes it after draining.
- [ ] Shutdown coordinator enforces a deadline and reports `STOP_INCOMPLETE`.
- [ ] Locks released only after the writer has stopped.
- [ ] Shutdown hooks are short, idempotent, and strictly safety nets.
- [ ] External supervisor configured for hard termination if needed.
- [ ] Startup recovery handles crashes mid-batch, mid-force, and mid-publish.
- [ ] Metrics cover queues, timeouts, force latency, and shutdown phases.
- [ ] Tests cover full queue, post-admission timeout, retries, shutdown races, and crashes.

## Conclusion

Safe application shutdown requires an ordered protocol: quiesce admission, drain accepted requests, force data, publish metadata, close channels, and release locks. Write timeouts must separate admission timeout from commit wait timeout. Before admission, a timeout means the request was never accepted; after admission, a timeout may mean only that the caller missed its ACK while the transaction can still commit.

Use bounded queues for backpressure, transaction IDs for idempotent retries, and monotonic deadlines to coordinate shutdown stages. `FileChannel.force()` has no portable timeout; interrupts do not guarantee aborting I/O. When shutdown exceeds the grace period, report `STOP_INCOMPLETE` and rely on restart recovery rather than claiming data was flushed. Shutdown hooks are only a final safety net; the lifecycle coordinator and crash recovery provide operational reliability.
