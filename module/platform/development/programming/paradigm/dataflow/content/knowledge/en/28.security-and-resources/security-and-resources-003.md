# Bounding Queues, State, and In-Flight Data

## Lesson Objectives

In **Dataflow Programming**, each edge may hold records waiting for a consumer, each operator may retain state across multiple events, and each asynchronous operation may hold one or more in-flight records. Without explicit limits, a pipeline can grow its memory, disk, connection, and thread usage until a process or cluster becomes unstable.

A large queue only delays overload if the producer outpaces the consumer over the long term. A state store without a TTL or retention policy can grow with key count and runtime duration. A fan-out that spawns multiple concurrent futures or requests can multiply the number of in-flight records several-fold. This lesson shows how to design budgets for these three resource groups.

After this lesson, learners will be able to:

- Distinguish queue capacity, state size, and in-flight work.
- Set limits by item count and by byte size.
- Estimate backlog, time to queue saturation, and memory budgets.
- Apply Little's Law to relate throughput, latency, and work in progress.
- Bound concurrency, fan-out, batch size, and retry backlogs.
- Design backpressure, admission control, spill, and overflow policies.
- Manage keyed/window state via TTL, retention, compaction, and checkpointing.
- Avoid memory leaks caused by unbounded queues, long-lived references, or incomplete tasks.
- Test load, overload, cancellation, recovery, and resource cleanup.
- Monitor queue age, in-flight counts, state size, and resource saturation.

## 1. Three Data Groups That Must Be Bounded

A pipeline typically holds data in three places:

~~~mermaid
flowchart LR
    S["Source"] --> Q[("Queue / edge buffer")]
    Q --> O["Operator"]
    O --> I[("In-flight async work")]
    I --> X["External service"]
    O --> ST[("Operator state")]
    X --> D["Sink"]
~~~

| Group | Held data | Causes of growth |
|---|---|---|
| Queue/buffer | Records waiting for consumers | Producer faster than consumer, slow downstream |
| State | Aggregates, windows, caches, join state | Many keys, long windows, missing TTL |
| In-flight | Futures, requests, callbacks, payloads being processed | Excessive concurrency, long timeouts, hung tasks |

These groups may simultaneously hold references to the same payload. A 1 MB record can reside in a broker client buffer, an internal queue, a future closure, a retry queue, and a state cache all at once. Thus, multiplying payload size by queue depth does not represent total memory cost unless copies/references and overhead are accounted for.

### Distinguishing Item Count and Byte Capacity

A 10,000-record limit is insufficient if record sizes vary widely. 10,000 records of 1 KB differ vastly from 10,000 records of 2 MB.

A queue contract should specify:

- Capacity by item count.
- Capacity by estimated or actual bytes.
- Maximum size of a single record.
- Policy when thresholds are reached.
- Metrics for queue depth, byte usage, and oldest record age.

Byte limits protect memory and disk; item limits protect metadata, object overhead, and scheduling cost.

## 2. Calculating a Pipeline Memory Budget

Divide the memory budget per process/worker rather than relying on a single aggregate number.

For example, consider a worker with 2 GiB of available heap for the workload:

| Component | Illustrative budget |
|---|---:|
| Runtime, framework, and baseline objects | 400 MiB |
| Inter-stage queues | 500 MiB |
| In-flight requests/payloads | 300 MiB |
| Operator state/caches | 400 MiB |
| Serialization and temporary buffers | 150 MiB |
| Headroom for bursts/GC | 298 MiB |
| **Total** | **2 GiB** |

This is an illustrative budget, not a default configuration. Measure actual heap, direct memory, native memory, container limits, and overhead.

### Estimating Queue Memory

An initial estimate:

\[
M_{queue} \approx N \times (S_{payload} + S_{overhead})
\]

Where:

- `N` is the number of records currently in the queue.
- `S_payload` is the average or appropriate percentile payload size.
- `S_overhead` includes object headers, references, nodes/entries, metadata, and alignment.

For a queue holding 5,000 records with an average payload of 64 KiB and assumed overhead of 1 KiB:

\[
M_{queue} \approx 5,000 \times 65\,KiB \approx 317.4\,MiB
\]

If the queue holds byte arrays, wrappers, headers, and serialized copies, actual memory may be considerably higher. Verify with heap histograms, allocation profiling, and queue metrics.

### Maximum Record Size

A single huge record can consume most of the budget even at low queue depth. Define:

- Maximum allowed payload size.
- Decompressed size limit when receiving compressed data.
- Field count and nesting depth limits for JSON or object graphs.
- Batch size and records-per-message limits.
- Reject/quarantine policy for records exceeding limits.

Never decompress untrusted data into memory without bounding the post-decompression size.

## 3. Backlog and Time to Queue Saturation

When input rate exceeds output rate, backlog grows at the rate difference.

Suppose:

- Producer emits 15,000 records/second.
- Consumer processes 11,000 records/second.
- Remaining queue capacity is 80,000 records.

Backlog growth:

\[
15,000 - 11,000 = 4,000 \text{ records/second}
\]

Time until the queue fills if the rate differential persists:

\[
80,000 / 4,000 = 20 \text{ seconds}
\]

Large queues help absorb short bursts. If overload persists, you must slow down producers, increase consumer capacity, expand partitions, or spill to storage with its own budget.

### Queue Depth Does Not Tell the Full Latency Story

A queue with 100 records where each has waited 5 minutes can be more severe than a queue with 10,000 records that arrived within a few milliseconds. Track:

- Queue depth.
- Queue bytes.
- Oldest record age.
- Enqueue/dequeue rates.
- Producer blocked time.
- Consumer processing latency.
- Number of times the queue hits the high watermark.

### High/Low Watermarks

Two thresholds can be used:

- High watermark: begin pausing the producer or reducing demand.
- Low watermark: allow the producer to resume.

Using two distinct thresholds prevents rapid pause/resume oscillation around a single threshold.

## 4. Little's Law and In-Flight Work

In a stable system:

\[
L = \lambda W
\]

- `L`: average number of items in the system.
- `λ`: average throughput, in items/second.
- `W`: average time an item spends in the system, in seconds.

For example, if a stage handles 2,000 requests/second with an average latency of 0.15 seconds:

\[
L = 2,000 \times 0.15 = 300
\]

The stage needs roughly 300 in-flight requests on average to sustain that throughput. This is not a safe concurrency limit; add headroom, account for latency distributions, and respect dependency quotas.

### In-Flight Memory

If each request holds an average of 256 KiB of payload/response/context, 300 requests correspond to roughly 75 MiB of raw payloads. In practice, futures, callbacks, network buffers, and object graphs add further overhead.

### Concurrency Limits

Enforce semaphores/bulkheads or concurrent request caps. Do not let a source create millions of futures simply because an executor has an unbounded queue.

### Timeouts and Hung Tasks

A client-side timeout does not guarantee the remote operation has stopped. Enforce:

- An end-to-end deadline propagated across stages.
- Separate connection and response timeouts.
- Cancellation propagation where supported by libraries.
- A cap on incomplete operations.
- Resource/callback cleanup on timeout.
- Idempotency/reconciliation for side effects with unknown outcomes.

## 5. Admission Control and Backpressure

Admission control decides whether to accept additional work before building a backlog beyond budget.

| Mechanism | Behavior | Appropriate when |
|---|---|---|
| Demand propagation | Downstream requests more when ready | Reactive Streams |
| Bounded queue | Blocks or rejects when full | Producer can wait |
| Semaphore/bulkhead | Caps in-flight operations | External APIs, DB connections |
| Pause/resume source | Temporarily stops ingesting data | Broker/consumer supports flow control |
| Rate limit | Caps rate over time | API or tenant quotas |
| Spill to disk | Offloads backlog to storage | Storage budget and durability contract exist |
| Reject/DLQ | Rejects or hands off per policy | Unable to accept more or record is invalid |

### End-to-End Backpressure

~~~mermaid
flowchart LR
    S["Source"] --> Q1[("Bounded queue")]
    Q1 --> T["Transform"]
    T --> Q2[("Bounded queue")]
    Q2 --> X["Slow sink"]
    X -. "capacity signal" .-> Q2
    Q2 -. "pause / demand" .-> T
    T -. "pause / demand" .-> Q1
    Q1 -. "pause / demand" .-> S
~~~

Backpressure works only when signals propagate back to a point that can actually throttle input. If an intermediate stage pushes into an unbounded queue, pressure simply accumulates elsewhere.

### Is Dropping Backpressure?

Dropping is an overflow policy, not a guarantee of producer regulation. Use it only when record loss is acceptable to the business. If every event must be preserved, choose pause, block, durable queues, or reject-with-retry.

### Fairness Across Tenants

A single tenant emitting heavy volume can exhaust shared queues or concurrency. Consider:

- Per-tenant queues or quotas.
- Weighted fair scheduling.
- Per-tenant rate limits.
- Maximum in-flight operations per tenant.
- Payload and batch size limits.

Do not use tenant IDs as metric labels if cardinality is unbounded; use top-N or tier/group aggregation instead.

## 6. Bounding Fan-Out, Batches, and Retries

### Fan-Out Multiplier

~~~mermaid
flowchart TD
    E["One input event"] --> A["Inventory request"]
    E --> B["Pricing request"]
    E --> C["Fraud request"]
    E --> D["Notification request"]
~~~

One event generates four requests; with 5,000 concurrent events, 20,000 requests may be in-flight. Calculate concurrency across branches and stages, not solely from input event counts.

### Batch Size

Large batches reduce per-record overhead but increase batch memory, time spent waiting to fill a batch, retry size on partial failures, and serialization/network costs. Bound max records, max bytes, and max wait time per batch.

### Retry Backlog

Retries can amplify load right when a dependency is overloaded. Enforce:

- Retry budgets per operation/tenant.
- Exponential backoff and jitter.
- Maximum retry age.
- Separate retry queues or delayed delivery.
- Dead-lettering once budget is exhausted.
- Caps on queued retries and in-flight retries.

Do not hold unbounded retries in memory. Retry queues need dedicated capacity and retention; expired records must follow an observable policy.

### Circuit Breakers and Bulkheads

Circuit breakers temporarily block requests when a dependency fails repeatedly. Bulkheads isolate resource pools per operation group so failures in one group do not starve the shared pool. Both complement timeouts and retries rather than replacing them.

## 7. Managing Operator State

Stateful operators may retain data across many records:

- Per-key counters/accumulators.
- Window aggregates.
- Stream join buffers.
- Deduplication stores.
- Lookup caches.
- Session state.

### State Growth

State grows with distinct key count, state size per key, active open windows, allowed lateness, TTL/retention, and key churn rate.

For example, if each key retains 2 KiB of state and 2 million keys are active:

\[
2,000,000 \times 2\,KiB \approx 3.8\,GiB
\]

This excludes indexing, serialization, checkpoint overhead, and compaction. State budgets must track both key count and byte size.

### TTL and Retention

TTL limits how long state is kept after its last update or according to runtime semantics. Clarify:

- Does TTL start at creation time or last access/update?
- Is cleanup eager or lazy?
- Is expired state deleted immediately or only during compaction?
- Can late events resurrect expired state?
- Does TTL affect correctness or deduplication windows?

A TTL that is too short can drop state needed for late events or replays. A TTL that is too long bloats state and checkpoints.

### Window State

Long windows or large allowed lateness keep many windows alive simultaneously. Define window type (tumbling/sliding/session), window size/slide, watermark strategy, allowed lateness, triggers, and cleanup policies.

### Join State

Stream joins buffer records from one side while waiting for matching records from the other. Enforce bounded time ranges, watermarks, TTLs, and maximum state sizes. Without matches or under skewed stream rates, join buffers can grow indefinitely.

## 8. Checkpoints, Snapshots, and Spill Storage

Checkpoints protect state against process/worker failures, but checkpointing itself consumes CPU for snapshotting/serialization, temporary memory, disk/network bandwidth, storage capacity, and alignment time.

### Checkpoint Budget

Monitor:

- State bytes before and after checkpointing.
- Checkpoint duration and size.
- Upload throughput.
- Failed/expired checkpoints.
- Restore duration.
- Number of retained checkpoints.

Checkpointing too frequently increases overhead; checkpointing too infrequently increases replay work and recovery time. Choose intervals based on RPO/RTO and observed load.

### Spill to Disk

Spilling frees heap by writing temporary data to disk, though disk capacity is not infinite:

- Set quotas for spill directories.
- Monitor disk utilization and I/O latency.
- Clean up on success, cancellation, and failure.
- Guard against full disks.
- Distinguish temporary spill from durable queues.

If spill is temporary, a crash can lose it and require recomputation. If used as durable handoff, define explicit commit, recovery, and retention semantics.

## 9. Resource Ownership and Cleanup

| Resource | Typical owner | Cleanup |
|---|---|---|
| Executor/thread pool | Application/runtime | Shutdown and await termination |
| DB connection | Connection pool | Return connection in `finally`/try-with-resources |
| HTTP response/body | Request handler/client | Consume or close body |
| Queue entry | Producer/consumer stage | Remove/ack after settling |
| Timer/scheduled task | Operator/job | Cancel on stop/rebalance |
| State handle | State backend/operator | Close snapshot/iterator/handle |
| Temporary file | Stage/job | Delete on completion/cancellation/failure |
| Trace/log scope | Callback/thread | Close/restore in `finally` |

### Cancellation Cleanup

Cancelling a future does not guarantee that external operations stop. Cleanup must:

- Cancel timers and requests if supported by the client.
- Close streams/response bodies.
- Release permits/semaphores exactly once.
- Clear references to large payloads.
- Return unsettled records for retry/replay.
- Never ACK when durable outcomes remain uncertain.

### Avoiding Reference Retention

Long-lived callbacks can capture closures containing payloads, request contexts, or large objects. Verify that listeners/subscriptions are unregistered, futures release closures, caches enforce max sizes/TTLs, static collections do not accumulate events, and retry metadata does not retain unnecessary large payloads.

## 10. Java 17: Bounding In-Flight Requests with Semaphore

The following example caps the maximum concurrent calls to a dependency. The permit is released in `finally` even if the request fails.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedRemoteStage {
    private final Semaphore permits;
    private final Executor executor;

    BoundedRemoteStage(int maxInFlight, Executor executor) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
        this.executor = executor;
    }

    CompletableFuture<String> call(String eventId) {
        return CompletableFuture.supplyAsync(() -> {
            boolean acquired = false;
            try {
                acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
                if (!acquired) {
                    throw new IllegalStateException("Remote stage is saturated");
                }
                return invokeRemote(eventId);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting", error);
            } finally {
                if (acquired) {
                    permits.release();
                }
            }
        }, executor);
    }

    private String invokeRemote(String eventId) {
        return "accepted:" + eventId;
    }
}
~~~

`Semaphore` bounds the operation body once a permit is acquired. However, calling `call()` millions of times can still create millions of `CompletableFuture`s queued in the executor queue. Therefore, pair semaphores with bounded executor queues or pre-submission admission control.

Do not hold a permit merely waiting on a remote operation that can hang indefinitely. Use client timeouts/deadlines and ensure permits are released when the operation genuinely completes or cancellation frees resources per contract.

## 11. Java 17: Bounded ThreadPoolExecutor

An executor with a bounded queue caps waiting tasks. When the queue fills, rejection policies must be handled as part of flow control.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(() -> processRecord(record));
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    // Pause source, retry admission, or route per overload policy.
    recordAdmissionRejection(rejected);
}
~~~

`AbortPolicy` fails submissions explicitly when the queue is full. `CallerRunsPolicy` can exert backpressure by running tasks on the caller thread, though care is required if the caller is an event loop or latency-sensitive thread. Never use `DiscardPolicy` if records must not be lost.

On shutdown, stop accepting new tasks, drain or cancel queued tasks per policy, and await worker termination within a deadline.

## 12. Java 17: Testing Queue and Concurrency Budgets

A test can verify that an executor rejects tasks beyond capacity using `CountDownLatch` to hold workers busy:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedExecutorTest {
    @Test
    void rejectsWhenWorkerAndQueueAreFull() throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.AbortPolicy()
        );
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));
            executor.execute(() -> {});

            assertThrows(
                RejectedExecutionException.class,
                () -> executor.execute(() -> {})
            );
        } finally {
            release.countDown();
            executor.shutdown();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
~~~

The test holds the worker busy, fills the one-slot queue, and verifies that the next task is rejected. This verifies executor admission behavior; integration/load tests are still needed to confirm the source actually pauses or retries upon rejection.

## 13. Resource Isolation and Fairness

A pipeline sharing one executor or connection pool can let one stage or tenant starve all others.

### Per-Stage Bulkheads

- Separate pools for CPU-bound vs. blocking I/O work.
- Cap concurrent requests per dependency.
- Avoid sharing one unbounded queue across all stages.
- Set deadlines so tasks do not hold slots indefinitely.
- Track rejections and queue age per stage.

### Per-Tenant Fairness

When a single tenant produces a heavy burst:

- Cap queued bytes/records per tenant.
- Enforce per-tenant rate limits.
- Use weighted fair queues if fairness is required.
- Cap in-flight operations per tenant.
- Ensure one tenant cannot exhaust the entire connection pool.

### Graph-Wide Resource Budget

| Stage | Max queue records/bytes | Max in-flight | State budget | Overload policy |
|---|---:|---:|---:|---|
| Source | 2,000 / 64 MiB | 500 | 0 | Pause/poll slower |
| Transform | 5,000 / 128 MiB | 200 | 0 | Bounded queue |
| Join | 10,000 / 256 MiB | 100 | 1 GiB | TTL + spill |
| External sink | 1,000 / 32 MiB | 50 | 0 | Reject/retry/backoff |

These are illustrative numbers showing how to lay out a budget. Real capacities must reflect payload sizes, throughput, latency, heap/container limits, and dependency quotas.

## 14. Protecting Resources Against Untrusted Data

Resource exhaustion can stem from bugs, traffic bursts, or intentionally expensive inputs.

### Input Limits

- Maximum message size.
- Maximum decompressed size.
- Maximum collection length.
- Maximum nesting depth.
- Maximum string length.
- Schema validation before building large object graphs.

### Computation Limits

- Per-event and end-to-end workflow deadlines.
- Maximum fan-out count.
- Maximum join candidates per key.
- Maximum regex/parse complexity when accepting untrusted expressions.
- CPU quotas or dedicated worker pools for heavy work.

### State and Cache Limits

- Maximum entries/bytes.
- TTL and eviction policies.
- Per-tenant quotas.
- Maximum key cardinality.
- Limits on cache misses/concurrent refreshes.

### External Resource Limits

- Connection pool sizes.
- Concurrent HTTP requests.
- File descriptor and temporary file quotas.
- Database query timeouts.
- Broker producer buffers and pending publish counts.

Do not rely on heap limits as the sole defense. Once heap is exhausted, the process may crash before handling overload gracefully.

## 15. Testing Overload and Resource Lifecycles

### Load Tests

- Ramp input rates in steps.
- Measure throughput, latency, queue depth, and oldest age.
- Identify where queues begin growing continuously.
- Verify when admission control engages.
- Check latency/errors after load subsides.

### Soak Tests

Run steady workloads over extended periods to catch unbounded state growth, missing cache eviction, retained listeners/subscriptions, leaked pool connections, undeleted temp files, and lingering retry records.

### Fault/Overload Tests

- Make the sink slower than the source.
- Disconnect the broker.
- Slow down the state backend.
- Increase record sizes.
- Introduce hot keys.
- Exhaust disk spill quotas.
- Saturate the executor queue.
- Cancel workflows while tasks are in-flight.

### Recovery Tests

After overload ends:

- Do queues drain back to normal levels?
- Does the retry backlog clear?
- Do state and checkpoints recover cleanly?
- Do executors and connection pools restore full capacity?
- Were any records dropped outside policy?
- Did replay introduce duplicate side effects?

## 16. Resource Metrics and Alerting

| Metric | Detects |
|---|---|
| `queue_depth` | Backlog by item count |
| `queue_bytes` | Memory/storage pressure by bytes |
| `oldest_record_age` | Records waiting too long |
| `enqueue_rate / dequeue_rate` | Producer-consumer imbalance |
| `in_flight` | Currently active operations |
| `executor_active_threads` | Worker utilization |
| `executor_queue_remaining` | Remaining queue capacity |
| `executor_rejected_total` | Admission rejections |
| `state_size_bytes` | State growth |
| `active_keys` | Cardinality/state key growth |
| `checkpoint_bytes / duration` | Snapshot overhead |
| `spill_bytes / disk_free` | Disk pressure |
| `connection_pool_pending` | Connection wait contention |
| `retry_queue_depth` | Retry backlog |
| `cancellation_total` | Cancelled work |

### Trend-Based Alerting

Do not alert only when queues hit 100%. Watch for queue utilization staying above thresholds over time, oldest record age approaching SLAs, enqueue rates persistently exceeding dequeue rates, monotonic state growth across checkpoints, rising executor rejections, free disk dropping below safety margins, or in-flight work exceeding budgets.

### Cardinality

Never attach `eventId`, `customerId`, or `requestId` as metric labels. Use bounded dimensions such as `stage`, `result`, `dependency_class`, and `tenant_tier`; specific IDs belong in access-controlled traces and logs.

## 17. Common Resource Management Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded queues | Heap grows until OOM | Bounded queues and admission control |
| Bounding only record count | Large records still exhaust memory | Bound bytes and max record size |
| Spawning unbounded futures | Tasks/closures retain payloads | Bounded executors and semaphores |
| Unbounded fan-out | Requests multiply by branch factor | Max fan-out and concurrency budgets |
| Infinite retries | Backlog and dependency load spike | Retry budgets, deadlines, DLQs |
| State without TTL | State/checkpoints grow forever | TTL, retention, cleanup |
| Joins without time bounds | Buffers hold unmatched records forever | Watermarks, time bounds, eviction |
| Spill without quotas | Disk fills up | Disk budgets and cleanup |
| Failing to release permits | Concurrency drains to zero | `try`/`finally` and lifecycle tests |
| Cancelling while retaining references | Memory never freed | Unregister/clear closures and resources |
| Sharing one pool across all stages | One stage stalls the entire graph | Bulkheads and pool isolation |
| Tracking only queue depth | Misses queue age and byte pressure | Track byte and age metrics |

## 18. Practice Exercises

### Exercise 1 — Queue Memory Budget

A queue holds 8,000 records with an average payload of 48 KiB and 2 KiB overhead. Estimate raw memory usage. List factors that could make actual memory higher.

### Exercise 2 — Queue Saturation

A source emits 18,000 records/second, the sink processes 12,000 records/second, and the queue has 90,000 records of remaining capacity. Calculate time until saturation and propose an admission policy.

### Exercise 3 — Little's Law

A stage handles 3,000 events/second at an average latency of 80 ms. Estimate average in-flight count. Propose how to pick a concurrency limit with headroom.

### Exercise 4 — Fan-Out

Each event triggers 6 requests. The source ingests 2,000 events/second. Calculate peak request rate before retries. Propose bulkheads per dependency.

### Exercise 5 — State Growth

A keyed operator stores 3 KiB/key across 1.5 million active keys. Estimate raw state size and propose TTL/eviction/partitioning strategies.

### Exercise 6 — Retry Backlog

A dependency fails for 3 minutes and 30,000 events are queued for retry. Design a retry budget, delayed queue, jitter, and DLQ to prevent a retry storm on recovery.

### Exercise 7 — Executor Saturation

An executor has 4 workers and a 100-task queue. Describe how to test submitting the 105th task and what policy should apply to the source.

### Exercise 8 — Resource Leak

A flow is cancelled yet memory does not drop. List references, subscriptions, futures, timers, response bodies, and temporary resources to inspect.

### Checklist for Bounding Queues, State, and In-Flight Data

- Does every queue enforce both record count and byte limits?
- Are maximum record and decompressed sizes configured?
- Does the memory budget account for object overhead, copies, and temporary buffers?
- Are enqueue/dequeue rates, queue age, and high/low watermarks monitored?
- Do producers receive backpressure or admission rejections?
- Is in-flight work bounded per stage and per dependency?
- Do fan-out, batching, and retries enforce max size, concurrency, and age?
- Does state have budgets for keys, bytes, windows, and TTLs?
- Do joins have time bounds, watermarks, and eviction policies?
- Do checkpoints and spill have storage quotas, retention, and cleanup?
- Do cancellations and timeouts release permits, connections, timers, and references?
- Do resource pools enforce bulkheads/fairness across tenants and stages?
- Do untrusted inputs enforce size and computation limits?
- Do load, soak, and fault tests verify recovery and zero unintended data loss?
- Do metrics and alerts track queue bytes, oldest age, state size, and rejections?

Resource bounds in dataflow must span the entire lifecycle of data: from when a source ingests a record, through queues, operator state, and asynchronous requests, until a sink commits or a failure path handles it. Bounded queues, admission control, concurrency limits, state TTLs, and cleanup must work together. When budgets are measured in records, bytes, time, and in-flight operations, pipelines can absorb controlled bursts, respond predictably under overload, and recover without losing data.
