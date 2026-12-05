# Why Limit Emission Rate in Spring Batch?

In the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while still preserving correctness, retry/restart capability, and stable operations. When increasing the number of workers, partitions, or read throughput, an important question arises: **if the work-producing side is faster than the consuming side, where does the excess work go?**

**Limiting the emission rate** means proactively controlling the rate at which data, chunks, tasks, or messages are generated and handed off based on actual processing capacity. This is one way to implement backpressure: preventing the amount of pending work from growing without bound, avoiding resource exhaustion, and keeping the system recoverable when downstream slows down or fails.

## 1. Producer Faster Than Consumer: The Root Problem

Consider a batch job that reads data from a database and sends requests to an external service. The reader can fetch 120 items/second, while the total safe processing capacity of the workers and target service is only 80 items/second. If the producer keeps emitting 120 items/second, **40 items/second must sit somewhere**: in application memory, executor queues, a broker, waiting connections, or a downstream backlog.

```mermaid
flowchart LR
    P[Reader / Manager<br/>120 item/s] --> Q[Queue / in-flight work]
    Q --> C[Workers / Downstream<br/>80 item/s]
    Q -. Backlog grows .-> R[RAM, latency, timeout, retry]
    F[Emission rate limit] -. Throttles .-> P
    C -. Capacity signal .-> F
```

Over a short window, a buffer helps absorb a sudden burst. However, if the rate mismatch persists, a buffer only delays the failure.

Let:

- `λ` (*lambda*) be the average emission rate, in items/second.
- `μ` (*mu*) be the average effective consumption rate, in the same unit.
- `Q(t)` be the number of pending items at time `t`.

When `λ > μ` steadily and work is neither bounded nor shed, approximately:

```text
Backlog growth rate ≈ λ - μ
New backlog after t seconds ≈ max(0, Q(0) + (λ - μ) × t)
```

For example: `λ = 120 item/s`, `μ = 80 item/s`. After 10 minutes (`600 s`), the backlog grows by roughly `(120 - 80) × 600 = 24,000 items`. If each item holds an average 12 KiB payload, the backlog payload alone is approximately **281 MiB**, not counting object overhead, references, serialization, queue metadata, or logging data. If the buffer only holds 2,000 items, it fills up after about **50 seconds** starting from empty.

This is a model for understanding risk, not an exact forecast. Actual throughput fluctuates with chunking, transactions, garbage collection, network, retries, and service time; actual memory footprint is typically larger than the raw payload.

## 2. Why Can't You Just Increase Threads or Queue Size?

Increasing concurrency can increase throughput **if** there is still unutilized CPU, DB connections, I/O, or target service capacity. However, it does not create additional capacity at the bottleneck itself.

Suppose a database provides 16 connections and a job already uses nearly all of them. Increasing workers from 8 to 32 may leave the remaining 24 workers waiting for connections, increasing timeouts and lock contention. If the target API allows 100 requests/second, sending 500 requests/second typically increases `429 Too Many Requests` errors, triggering retries, rather than finishing the job faster.

| Without Limiting Emission Rate | Potential Consequences |
| --- | --- |
| Unbounded executor queue or buffer | RAM grows, heavy GC, potential `OutOfMemoryError` |
| Broker receives messages faster than consumption capacity | Queue lag, increased storage usage, and longer item wait times |
| Workers compete for a finite connection pool | Connection waits, timeouts, prolonged transactions |
| Sending API requests beyond quota or concurrency limit | `429`, `503`, open circuit breakers, retry-amplified load |
| Many requests/chunks processing concurrently | More items to reprocess on failure, harder-to-predict checkpoints and restarts |
| Batch job monopolizes shared resources | Impacts transactional workloads or other jobs, hurting resource fairness |
| Manager dispatches thousands of partitions at once | Coordination, metadata/DB, and broker overhead increases while workers remain finite |

A large queue can make throughput charts look steady for the first few minutes while hiding the true latency of pending work. For a batch job with a completion deadline, you must monitor both **end-to-end job duration** and **age of the oldest item in the queue**, not just the emission rate.

## 3. Distinguishing Backpressure, Rate Limiting, Concurrency Limiting, and Buffering

These concepts complement one another but address different aspects.

| Technique | What Is Controlled | Example in Spring Batch | Limitation |
| --- | --- | --- | --- |
| **Backpressure** | Producer slows down/pauses when downstream cannot accept more | Stop fetching new chunks when active chunks reach a threshold | Effective only if the signal can propagate back to where work is generated |
| **Rate limiting** | Number of requests/items emitted in a time window | Maximum 80 API requests/second | Does not bound concurrent requests if latency spikes sharply |
| **Concurrency limiting** | Number of tasks/requests simultaneously in-flight | Maximum 8 workers calling the API concurrently | Not equivalent to 8 requests/second; actual rate still depends on latency |
| **Bounded buffering** | Amount of work waiting in RAM/queue | Executor queue holds at most 16 tasks | Once full, still requires a block, reject, or offload policy |
| **Load shedding** | Rejecting/dropping work beyond capacity | Rejecting new job triggers when the system is overloaded | Work may only be dropped if business rules allow it; batch data usually cannot be arbitrarily discarded |
| **Retry with backoff** | Retry rate upon transient errors | Retry API after `429`, waiting per `Retry-After` | Does not replace admission control when normal load already exceeds capacity |

**Backpressure** is a control relationship between the receiving side and the producing side. **Rate limiting** is a quantitative mechanism that can help enforce that control, even without direct feedback from the consumer. In blocking chunk-oriented Spring Batch, backpressure is typically achieved via **bounding in-flight tasks, bounded buffers, controlled polling, and API throttling**; do not assume a Reactive Streams-style `request(n)` mechanism is present simply because Spring Framework is used.

## 4. Backpressure Must Propagate to Where Work Is Generated

Consider the pipeline:

```text
Database reader -> chunk -> local executor -> message broker -> worker -> API/DB
```

If you only throttle at the worker, the local executor may keep creating tasks or the broker may keep accepting messages. If you bound an in-memory queue but dump everything into an unbounded broker queue when full, the backlog merely **moves to another place**. To control the entire system, you need to know the limits at every boundary:

1. **Source:** can the reader or scheduler pause emission, reduce batch size, or only schedule more work when capacity is available?
2. **Transport boundary:** what queue bounds, timeouts, flow control, quotas, or rejection policies apply to channels, executors, and brokers?
3. **Consumer:** what are the worker's maximum threads, commit capacity, connection pool size, and downstream quota?
4. **Control loop:** are full/slow signals used to block the producer, slow down polling, space out dispatches, or fail the job in a restartable state?

In distributed systems, downstream does not always report capacity directly to the manager. In that case, you can use *permits*, in-flight request count, queue depth, completion rate, latency, or `429` responses as signals. A fixed limit is usually the starting point; dynamic adjustment should have upper/lower bounds and avoid oscillating continuously on noise.

```mermaid
flowchart TD
    A[Producer wants to emit item/chunk] --> B{Remaining capacity<br/>in-flight + queue?}
    B -- Yes --> C[Accept, dispatch work]
    C --> D[Consumer processes and commits]
    D --> E[Release permit]
    E --> A
    B -- No --> F[Bounded wait / reduce poll]
    F --> G{Timeout or job cancelled?}
    G -- No --> B
    G -- Yes --> H[Controlled failure or report error]
```

In batch processing, you must distinguish **bounded waiting** from **losing items**. When a buffer is full, if an item has already been marked as processed by the reader but is not accepted into the pipeline, checkpoints and transactions can become inconsistent. Decisions to wait, reject, or retry must be placed at boundaries aligned with the step's transaction and restart mechanics.

## 5. Case 1: Multi-Threaded Step

A multi-threaded step uses a `TaskExecutor` to allow multiple chunks to be processed concurrently. Adding threads only helps when the reader, processor, and writer are thread-safe and downstream has sufficient capacity. In Spring Batch 5.x, `StepBuilder.throttleLimit(int)` was marked **deprecated since 5.0** and should not be used as the basis for new designs. The 5.x documentation recommends using custom `RepeatOperations` paired with a bounded-queue `TaskExecutor` when replacing the throttle mechanism; because APIs change across versions, always verify against the Spring Batch version in use.

Example configuration of **a bounded thread pool** in Spring Framework:

```java
@Bean
public ThreadPoolTaskExecutor batchTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("batch-chunk-");
    executor.initialize();
    return executor;
}
```

At any given time, this pool runs at most 4 tasks and its queue holds up to 16 tasks. **This is an executor resource bound, not yet a complete backpressure design.** When the queue is full, behavior depends on the rejection handler and how the caller handles errors. You must not assume a full queue automatically slows down the reader safely.

Example of wiring the executor into a chunk step (illustrative syntax for Spring Batch 5.x):

```java
@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> reader,
        ItemProcessor<InputRow, OutputRow> processor,
        ItemWriter<OutputRow> writer,
        @Qualifier("batchTaskExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("importStep", jobRepository)
            .<InputRow, OutputRow>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

The `reader`, `processor`, `writer`, repository, and transaction manager beans must be implemented separately; Java imports are omitted to focus on configuration. You should verify the **throttle/scheduling semantics of your exact Spring Batch version**, concurrent read/write safety, and how exceptions propagate from the executor back to the step. Configuring a pool alone does not guarantee that batch components are thread-safe or restart-safe.

### What to Do When the Executor Is Full?

| Policy | Effect | Operational Considerations |
| --- | --- | --- |
| Block before submitting (*bounded admission*) | Producer waits until a permit/slot is free | Usually suitable when paired with timeouts, interrupt/cancel handling, and proper checkpoints |
| Controlled rejection | Step receives an error, can fail and restart per procedure | Must never swallow exceptions causing the job to report success while dropping items |
| `CallerRunsPolicy` | Submitting thread executes the task, potentially throttling the producer | Must verify interactions with Spring Batch thread/transaction context; never set as default without testing |
| Large/unbounded queue | Fewer immediate rejections, but backlog grows | Easily hides bottlenecks, increases RAM and latency |

The key point is **bounding the number of in-flight chunks**, which often must be smaller than the capacity of shared resources such as a connection pool. With a chunk size of 100, 20 in-flight chunks can represent roughly 2,000 uncommitted items; this is a significant amount to consider if a failure forces reprocessing.

## 6. Case 2: Calling an External API from Processor/Writer

Suppose each `ItemProcessor` calls a validation service. The service allows at most 50 requests/second and 10 concurrent requests. These two limits **are not the same**:

- A token-bucket or sliding-window rate limiter keeps emission within quota, such as 50 requests/second.
- A semaphore/bulkhead caps the maximum number of requests simultaneously waiting for a response at 10.
- Timeouts, retry backoff, and circuit breakers handle slow or unhealthy service conditions.

Example of **limiting concurrency only**, not requests/second:

```java
public final class LimitedValidationGateway {
    private final Semaphore permits = new Semaphore(10, true);
    private final ValidationClient client;

    public LimitedValidationGateway(ValidationClient client) {
        this.client = client;
    }

    public ValidationResult validate(InputRow item)
            throws InterruptedException {

        if (!permits.tryAcquire(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Validation service is overloaded");
        }

        try {
            return client.validate(item);
        } finally {
            permits.release();
        }
    }
}
```

`ValidationClient` and the record/item types represent application domain types; this illustrates a dedicated component. Use `tryAcquire` with a timeout so it does not wait indefinitely; when no slot is available, the exception should be handled by the job's fault/retry policy. If `InterruptedException` occurs in real processing threads, respect job stop requests and restore the interrupt flag when catching the exception at the calling layer (`Thread.currentThread().interrupt()`).

**Note:** A `Semaphore` inside a single JVM only limits within that JVM. If you run 5 worker JVMs and each JVM has 10 permits, the cluster as a whole can generate **50** concurrent requests. For a cluster-wide quota, you need explicit per-worker quota allocation or a reliable distributed rate/concurrency limiting mechanism. Furthermore, permits that bound *in-flight* execution do not enforce a requests-per-second limit on their own.

Avoid placing uncontrolled `Thread.sleep` calls after every item to fake backpressure: it holds onto resources, coordinates poorly with retries, and does not adapt to actual throughput. If a delay is used to respect a quota, it must have timeouts, cancellation support, and be placed at the dispatch point before side effects. Avoid holding a DB transaction open across the wait if transaction boundaries can be redesigned.

## 7. Case 3: Remote Chunking, Partitioning, and Brokers

In **remote chunking**, the manager reads and sends chunks as messages; workers consume and process them. If the manager reads/sends faster than total worker capacity, backlog grows in the broker. Enabling more partitions or scaling the producer will not improve actual processing speed once workers/DB/APIs hit their ceiling.

In **remote partitioning**, the manager sends requests for workers to execute individual partitions. Each request does not carry all items of the partition, but an excessive number of partitions still puts pressure on the broker, `JobRepository`, connection pool, scheduling, checkpoint progress, and state aggregation.

| Control Knob | Effect | What Must Be Checked |
| --- | --- | --- |
| `gridSize` / partition count | Changes the number of work slices the manager plans to emit | Does not equal the actual number of executing workers; overly small partitions add overhead |
| Worker concurrency | Limits the number of concurrently processing consumers | Align with DB/API capacity and transaction size |
| Broker prefetch / consumer credits | Limits messages pre-delivered to a consumer | Differs across JMS, RabbitMQ, and Kafka; check ack/commit behavior |
| Broker queue quota / flow control | Prevents unbounded message accumulation | Will the producer block, timeout, or be rejected? Can it retry without losing work? |
| Message batching/chunk size | Changes items per message and round-trip overhead | Larger chunks increase processing/rollback time and in-flight data volume |
| Poll interval/`maxMessagesPerPoll` (if using a poller) | Slows down message fetching or source polling cadence | Distinguish polling from message-driven listeners and check exact configuration |

Example: 4 workers, each sustainably processing 25 chunks/second. If the manager pushes 180 chunks/second, the broker backlog grows by roughly 80 chunks/second. Increasing worker prefetch does not change the 100 chunks/second total capacity. A sensible fix is to throttle the manager down to around 90–100 chunks/second, or add workers if the DB/downstream still has headroom and the broker is properly configured.

**A broker is not a substitute for flow control.** Even when messages are persisted, disk capacity and latency remain finite. Moreover, broker redelivery can cause a chunk to be processed again, so writers and side effects must be idempotent or managed with appropriate transactions/checkpoints. "Accepted by the broker" does not mean "successfully committed at the destination."

## 8. Retry Storm: When Errors Make Load Worse

If a system sends 100 requests/second to an API that can only handle 80 requests/second, 20 requests/second are rejected. If every failure is immediately retried 3 times, the actual request rate climbs even higher than 100, causing more failures. This is **retry amplification**: attempting to recover work while inadvertently increasing load on the congested component.

One strategy is:

1. Enforce rate and concurrency limits **right before** the downstream call.
2. Classify errors: business errors should not be retried endlessly; `429`, timeouts/`503` can be retried when appropriate.
3. Honor `Retry-After` if provided by the target system; otherwise use exponential backoff with jitter, capping retry attempts and total retry duration.
4. Keep **concurrent** retries within the resource budget; do not let retries bypass admission control.
5. When failures persist, reduce new emissions, pause, or fail the step in a restartable state; do not create a tight, continuous retry loop.

Illustrative backoff schedule (not a Spring Batch default): `1s`, `2s`, `4s`, `8s` with jitter and a maximum attempt cap. Choose actual policies based on quota, SLA, and the API's fault tolerance. Retries can replay side effects after a rollback or network error: backpressure **does not guarantee exactly-once by itself**. Outputs still require idempotency keys, unique constraints, an outbox, or appropriate transactions.

In Spring Batch, fault tolerance (`retry`, `skip`, restart) lives in the step/chunk lifecycle. If items have already been read before downstream accepts them, you must test full-queue, timeout, rollback, and restart scenarios to prove no items are lost or duplicated. Do not assume "the queue has retries" is enough to preserve data integrity.

## 9. Estimating Initial Limits Through Measurement

The most important metric is not CPU on a dashboard, but **the sustained capacity of the slowest segment**. You can follow this sequence:

1. Run a baseline at low concurrency with no backlog buildup; measure **successfully committed** items/chunks per second.
2. Locate the bottleneck: DB connection waits, locks, API quota, latency, CPU, GC, I/O, broker publish/consume, or repository checkpoints.
3. Test 2, 4, and 8 workers on equivalent data and conditions. Once throughput stops rising while errors/latency climb, you have reached or passed the efficient zone.
4. Choose an emission rate with headroom below safe consumption capacity, especially when downstream capacity fluctuates.
5. Configure **backlog limits**, **permit wait timeouts**, queue-age alerts, and a recovery policy when the system falls behind.

A useful principle in steady state is **Little's Law**:

```text
L = λ_effective × W

L: average work in the system (in-flight + waiting)
λ_effective: average completion throughput (work/second)
W: average time spent in the system (seconds)
```

For example, to sustain a throughput of 80 items/second with an average time from acceptance to completion of 0.5 seconds, the average number of items in the system is around `L = 80 × 0.5 = 40`. This is an estimate for budgeting in-flight work, **not a rigid formula for choosing queue capacity**; bursts, latency distributions, and tail wait times still require testing. If the system is unstable (`λ > μ` persistently), do not apply Little's Law as if the backlog could stabilize.

### Distinguishing Produced, Accepted, and Completed Metrics

| Metric | What It Shows | How to Read It When Backpressure Works |
| --- | --- | --- |
| `produced/s` | Items/chunks/messages emitted by the producer | May drop intentionally when downstream is full |
| `accepted/s` | Items accepted by a channel/broker | Does not confirm processing/commit completion |
| `completed/s` or committed/s | Successfully completed work | Measure of effective capacity |
| `queue_depth` | Number of pending work items | Continuous upward trend signals imbalance |
| `oldest_message_age` / queue wait p95 | How long work waits before processing | Warns of latency hidden by large buffers |
| `in_flight`, pool active, pool queue | Processing resources currently in use | Helps evaluate permits, concurrency, and queue bounds |
| DB pool wait/lock, API p95/p99 | Pressure at the bottleneck | Can degrade even while application CPU remains low |
| Retry, 429, 503, timeout, rollback | Amplified pressure and failures | Sharp spikes usually mean emission must drop or downstream must be checked |
| Job duration, checkpoint/restart | SLA and end-to-end job recoverability | Evaluates trade-offs among throughput, stability, and correctness |

A properly functioning backpressure system may show `produced/s` dropping while downstream is slow, while `completed/s` stays steadier and queues remain stable. That is **intended behavior**, not a producer performance bug.

## 10. When Should You Not Try to Maintain Maximum Emission Rate?

Suppose a batch job importing 1 million records must run alongside an online transactional system. The job could emit 250 items/second if it consumes 30 DB connections, but the online service would suffer increased latency. Capping the job at 150 items/second and at most 8 connections may make the job run longer, while preserving overall SLAs and reducing timeout/retry probability. Sound scaling architecture accounts for **total actual resources**, not just the batch job's standalone runtime.

In addition, emitting too quickly can take away stop-control: hundreds of thousands of enqueued messages continue waiting in the broker even after the manager stops. With backpressure and bounded backlogs, the volume of "emitted but not yet completed" work becomes predictable, making operations, deployments, and restarts safer.

### Self-Check Scenario

A job has 6 workers. Each worker handles 15 chunks/second when the API is stable. The manager emits 150 chunks/second, and the broker allows unbounded storage. After 5 minutes, worker capacity remains unchanged.

**Question:** If the broker has accepted all messages, is the system healthy? Would changing `gridSize` to 32 help? Where should adjustments be made?

**Analysis:** Total capacity is `6 × 15 = 90 chunks/second`, leaving a gap of `150 - 90 = 60 chunks/second`. Without other changes, the backlog grows by roughly `60 × 300 = 18,000 chunks`. The broker accepting messages only indicates data is being buffered; wait times and storage costs are rising. Increasing the partition count will not make the API or workers faster. You must measure the true bottleneck, cap emission near safe capacity, bound in-flight/buffer counts, and add workers only if the API, DB, and broker still have spare capacity.

## 11. Implementation and Verification Checklist

- [ ] Identified specifically which reader, manager, scheduler, or adapter is the **producer** and who the **consumer** is.
- [ ] Measured **successfully committed** throughput, not confused with sent messages or read items.
- [ ] Determined the capacity of the DB pool, API quota, broker, workers, and repository under high load.
- [ ] Set clear bounds for concurrency, backlog, and emission rate where needed; queues do not grow unbounded.
- [ ] Verified block/timeout/reject behavior when the buffer is full alongside transactions and restarts.
- [ ] Not relying on deprecated `.throttleLimit(...)` for new Spring Batch designs.
- [ ] Retries use backoff, attempt caps, respect quotas, and avoid retry storms.
- [ ] Verified idempotency, with no lost or duplicated items after rollback, worker crash, and restart.
- [ ] Added metrics and alerts for queue age, queue depth, in-flight, pool wait, 429/503, p95/p99, and job duration.
- [ ] Tested across multiple load and concurrency levels; has a safe throttle-down/fail strategy if downstream degrades.

**Key takeaway:** Limiting the emission rate protects both the stability and correctness of a batch job. Scaling a system is not about generating work as fast as possible, but about matching work intake to **sustainable completion throughput**, with finite buffers, clear resource boundaries, and verified retry/restart behavior.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, remote chunking, partitioning, and resource bounds when scaling.
- [Spring Batch 5.2 — `AbstractTaskletStepBuilder` API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/AbstractTaskletStepBuilder.html): deprecated `throttleLimit` and guidance on using custom `RepeatOperations` with a bounded `TaskExecutor`.
- [Spring Integration — Message Endpoints](https://docs.spring.io/spring-integration/reference/endpoint.html): pollers, message polling cadence, and message flow configuration.
- [Spring Framework — `ThreadPoolTaskExecutor`](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): configuring thread pools, worker counts, and queues.
