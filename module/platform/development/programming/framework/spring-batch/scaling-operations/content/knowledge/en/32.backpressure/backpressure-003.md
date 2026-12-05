# Producer Faster Than Consumer

## 1. The Problem: Data Arrives Faster Than It Can Be Processed

A Spring Batch pipeline ingests transactions from files or a database, transforms them, and writes them to a data warehouse. In a distributed environment, the **manager** can read and send chunks through a broker very quickly, while **workers** must call APIs, run business validations, and write to the database more slowly. Over time, the queue grows, broker memory or disk fills up, job completion misses its SLA, and retries overload the system even further.

This is the **producer faster than consumer** scenario: the rate of generating work exceeds the rate at which downstream components can process and successfully acknowledge it.

In the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the task is not merely to "add more workers," but also to **throttle work intake**, bound pending work, preserve data correctness, thread safety, retry/restart capability, and ensure the job operates within real resource limits.

> **Backpressure** is the ability to **propagate a signal or impose a limit back from a slower processing side to a faster work-producing side** so it stops generating work beyond sustainable capacity. Simply having a large queue or spawning more threads is not a complete backpressure solution.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **arrival rate**, **service rate**, **backlog**, **in-flight work**, and **latency**.
2. Estimate queue fill time, backlog drain time, and conditions under which a system can stabilize.
3. Choose among **concurrency limiting, bounded queues, rate limiting, pause/resume, retry with backoff**, and scaling consumers when headroom exists.
4. Apply these principles to Spring Batch **multi-threaded steps, parallel steps, partitioning, and remote chunking**.
5. Understand the boundaries of `ThreadPoolTaskExecutor`, Spring Integration `QueueChannel`, RabbitMQ `prefetch`, and Kafka consumers.
6. Verify the system under overload, shutdown/restart, and failure injection without losing, duplicating, or corrupting business data order.

## 2. Understanding Producer and Consumer Rates Properly

Suppose in 1 minute:

- The producer emits **1,200 chunk requests**.
- Consumers only complete, commit, and acknowledge **800 chunks**.
- Each chunk contains an average of 100 items.

Then:

```text
Arrival rate, λ = 1,200 chunks/minute
Service rate, μ =   800 chunks/minute

Delta Δ = λ - μ = 400 chunks/minute

Estimated item emission rate: 120,000 items/minute
Estimated item processing rate: 80,000 items/minute
```

If these rates hold and there is no mechanism to block or throttle the producer, **backlog grows by an average of 400 chunks/minute**. After 45 minutes, the waiting queue grows by approximately:

```text
400 chunks/minute × 45 minutes = 18,000 chunks
```

If the average payload is around **200 KB/chunk**, the pending payload volume is roughly **3.6 GB** in decimal units, **not counting** message headers, indexes, replicas, WAL, metadata, network buffers, and broker overhead.

**Note:** this is a simple average model, not a measurement of a specific RabbitMQ/Kafka cluster. For workloads with variable chunk sizes, 800 completed chunks/minute does not necessarily equal exactly 80,000 items/minute. You must measure both **chunks/s** and **items/s**.

### 2.1. When Will the Queue Fill Up?

If the queue only allows **500 pending chunks** and starts empty:

```text
Time to fill ≈ 500 / (1,200 - 800)
             = 1.25 minutes
```

In under two minutes, the producer will hit a state where the queue cannot accept more. The subsequent behavior must be **designed intentionally**: wait, delay/pause, controlled rejection, persist to durable storage, or fail explicitly. **Never silently drop chunks** just to keep backlog at zero.

### 2.2. When Will the Backlog Drain?

Suppose 18,000 chunks are already waiting:

| Scenario After Detecting Overload | Backlog Change Rate | Estimated Time |
| --- | ---: | ---: |
| Producer still 1,200, consumer 800 chunks/minute | **+400/minute** | Backlog never drains on its own |
| Stop producer, consumer still 800/minute | **−800/minute** | Roughly **22.5 minutes** |
| Throttle producer to 600, consumer still 800/minute | **−200/minute** | Roughly **90 minutes** |
| Scale consumer to 1,400, producer still 1,200/minute | **−200/minute** | Roughly **90 minutes**, if downstream holds up |

These calculations ignore rate fluctuations, message priority, warm-up time, and failures. **Scaling workers to 1,400 chunks/minute is only viable** if the database, APIs, and broker still have sufficient capacity.

### 2.3. What Conditions Does a Stable System Require?

In the long-run average, a queue with arrival rate `λ` and effective processing capacity `μ` can only stabilize when:

```text
λ < μ
```

This condition **is not enough by itself to guarantee good latency**. When `λ` is close to `μ`, random variance in processing times can cause queue depth and P95/P99 latency to spike sharply. You need **headroom**, rather than configuring right at a once-measured maximum rate.

By **Little's Law**, in a steady-state system:

```text
L = λ × W

L : average number of work items in the system
λ : average effective throughput through the system
W : average time a work item spends in the system
```

For example, if a steady pipeline completes 300 chunks/second and each chunk spends an average of 2 seconds in the pipeline, roughly **600 chunks** are in the system. Do not use Little's Law to claim an **unboundedly growing** queue is stable; you must separate **waiting** from **in-process** work.

## 3. Backlog, In-Flight, Throughput, and Latency Are Different

| Metric | Question Answered | Common Misinterpretation |
| --- | --- | --- |
| **Arrival rate** | How many new chunks/items are received per second? | Counting publish requests as actually committed items |
| **Completion/service rate** | How many chunks/items complete successfully per second? | Counting transport delivery/ACK as a business commit |
| **Queue depth** | How many messages are waiting in the broker/channel? | An empty queue means everything was processed successfully |
| **In-flight/unacked** | How many messages were delivered but not yet ACKed? | Zero unacked means the manager has recorded the reply |
| **Queue age** | How long has the oldest waiting message been queued? | Low queue depth always means low latency |
| **End-to-end latency** | From data intake to commit/publish completion? | Measuring only time inside `ItemProcessor` |
| **Retry/redelivery rate** | How much work is being repeated? | Thinking throughput increased when only the same messages are reprocessed |
| **Unique business output** | How many correct unique business records exist? | Assuming `writeCount` or broker ACKs guarantee exactly-once |

**Key nuance:** a consumer can **prefetch** many messages and hold them in memory, lowering queue depth even though no extra results have been committed. Therefore **queue depth + unacked + completion rate + oldest age** must be inspected together.

### 3.1. Signs the Producer Is Faster Than the Consumer

- Queue depth, message age, or consumer lag climbs continuously.
- Thread pool active threads stay near max, executor queue fills up, or tasks are rejected.
- Time in queue increases, while CPU may sit idle because consumers are blocked on DB/APIs.
- Pending DB connections, lock waits, IOPS, or network saturate their limits.
- Timeouts and retries climb, generating extra work that **produces no new business value**.
- Memory/GC pressure rises from buffered payloads or queued executor tasks.
- Job stays `STARTED` too long, missing chunk replies or showing straggler partitions.
- Broker disk watermarks/quotas alert; a DLQ or retry queue balloons.

**Do not jump to "not enough CPU"** when throughput stalls. If consumers are waiting on external API 429s or database locks, adding threads can make performance worse.

## 4. How Does Backpressure Propagate Upstream?

An ideal processing chain:

```mermaid
flowchart LR
    S["Data source"] --> R["Spring Batch Reader"]
    R --> P["Producer / manager"]
    P --> Q[("Bounded queue / broker")]
    Q --> W["Workers / consumers"]
    W --> D[("DB / API / sink")]
    D -.->|"Latency and quota"| W
    W -.->|"Acceptable processing slots"| Q
    Q -.->|"Capacity / pause / retry-later"| P
    P -.->|"Slow reading or scheduling cadence"| R
```

**True backpressure requires feedback connected back upstream.** If workers are capped at four threads while the manager still publishes without limit to a broker, the system merely **moves where the backlog accumulates** from the JVM to the broker; it has not stopped incoming work from exceeding consumption capacity.

### 4.1. Four Mechanisms Typically Combined

1. **Bounded concurrency:** limit the number of workers/steps/chunks running simultaneously.
2. **Bounded buffering:** limit waiting tasks/messages; define deterministic behavior when full.
3. **Rate/admission control:** slow producer cadence or only admit work batches when budget remains.
4. **Capacity/recovery management:** scale consumers when headroom exists, cap retries, and coordinate safe restarts.

In real workloads, a single mechanism is usually **insufficient**. For instance, worker concurrency=8 keeps CPU steady, yet an unbounded broker queue still grows when the source emits 20,000 events/s while the sink commits only 10,000 events/s.

### 4.2. Buffering Is Not Backpressure

A queue can be very useful for absorbing **short bursts**. Yet with sustained `λ > μ`, any finite queue eventually fills.

- **Larger buffers** tolerate longer bursts but increase wait times and storage costs.
- **Backpressure** makes upstream change behavior before the entire system exhausts resources.
- **Scaling consumers** increases `μ` if real downstream capacity exists.
- **Dropping** is valid only if the business tolerates data loss under an explicit contract; for critical financial/ETL batches this is usually unacceptable.
- **DLQs** isolate errors/poison messages; they are not normal overflow bins when consumers are slow.

## 5. Choosing a Policy When Downstream Hits Its Limit

| Policy | Suitable When | Watch Out For |
| --- | --- | --- |
| **Block/wait with timeout** | Synchronous upstream that can wait without deadlocking | Waiting threads tie up resources and may time out |
| **Pause source/consumer intake** | Kafka polling, ingestion schedules, pause-capable schedulers | Do not let leases/heartbeats/offsets expire |
| **Rate limit producer** | Emission source is controllable and downstream quota is known | Measure completion rate; avoid throttling on a single metric |
| **Bounded executor queue** | Tasks within the same JVM | Full queue triggers rejection; never silently drop tasks |
| **Quota-bounded broker buffering** | Need temporary burst absorption and durability | Retention/disk, replicas, message age, and restarts |
| **Scale workers** | Workers are CPU-bound and DB/APIs have headroom | More workers can make DB/API contention worse |
| **Reduce chunk size** | Long transactions or excessive per-chunk memory | Increases commit/messaging overhead; throughput may drop |
| **Moderately increase chunk size** | Commit overhead dominates and sink supports batching | Increases transaction memory, rollback cost, and side effects |
| **Retry + backoff** | Recoverable transient errors | Retry storms if multiple layers retry simultaneously |
| **Controlled fail/stop** | Source cannot pause and downstream overload persists | Must preserve checkpoints and a restart/reconciliation plan |

**Failing explicitly is safer than accepting work and losing data.** For instance, if a source pushes fire-and-forget without keeping original records, returning an error when the queue is full can still lose messages unless the producer handles failures. Define the **intake, confirmation, retry, and ownership protocol** end to end.

## 6. Backpressure Across Spring Batch Execution Models

### 6.1. Sequential Chunk-Oriented Step

A standard chunk-oriented step reads, processes, and writes a chunk transactionally before moving to the next chunk. Its production and consumption rates are coupled to a degree, so there is no unbounded async queue **unless the application introduces one**.

However, a processor firing thousands of HTTP requests without awaiting results, or a writer enqueuing onto an unbounded executor, **can still turn a sequential step into a fast producer**. Spring Batch's `writeCount` does not guarantee background requests have completed.

### 6.2. Multi-Threaded Step

A multi-threaded step processes multiple chunks concurrently. Risks:

- Stateful `ItemReader`/`ItemWriter` accessed concurrently if not thread-safe.
- Reader produces items/chunks faster than writer/DB commits.
- Executor queue piles up tasks on the heap.
- Transaction/checkpoint/ordering semantics can vary across Spring Batch versions.

**Version note:** `throttleLimit(...)` in Spring Batch 5.x was **deprecated since 5.0**; the documentation recommends custom `RepeatOperations` backed by a bounded-queue `TaskExecutor` via `stepOperations(...)` when replacing the default repeat template's throttling mechanism. Do not use `throttleLimit` as a durable new solution or assume it remains intact in Spring Batch 6.x.

When a problem can be split into non-overlapping data slices, a **partitioned step** with step-scoped readers per partition usually gives cleaner checkpointing and ownership than sharing one stateful reader across a multi-threaded step. Even so, partitioning can still build backlog at the manager/handler.

### 6.3. Parallel Steps

When multiple flows/steps run in parallel, each step can drive load onto the same database, API, or broker. Two flows with separate `4 + 4` pools can create **8 concurrent tasks** against the same resource; you cannot inspect a single flow's pool and assume the job-wide concurrency is 4.

Here, backpressure includes capping total resources, measuring the critical path, and avoiding nested executors/flows that cause oversubscription. A slow flow does not necessarily need more threads if it is waiting on DB connections.

### 6.4. Partitioning

A `Partitioner` can produce **1,000 ExecutionContexts**. `gridSize(4)` is a **hint**, not a hard enforcement on every implementation to emit only four partitions; `TaskExecutorPartitionHandler` can dispatch many StepExecutions to the executor. If the pool/queue is small, submissions can be rejected; if the queue is large, backlog piles up inside the JVM.

Solutions:

- Balance and **group small inputs into sensible batches** before dispatching.
- Choose partition counts based on workload, metadata cost, and recovery granularity.
- Use a bounded executor/dispatcher; handle `TaskRejectedException` consistently.
- Do not launch multiple parallel JobInstances merely to bypass a pool ceiling.
- Keep **partition identity + manifest immutable** across restarts; do not recompute groupings just because backlog changed.

### 6.5. Remote Chunking

In **remote chunking**, the manager reads items, builds chunk requests, and sends them over middleware; workers process/write and send replies. If the manager reads/emits faster than workers commit, broker backlog and **in-flight chunks** can grow.

```mermaid
flowchart TB
    M["Manager reader + request producer"] --> Q[("Request broker queue")]
    Q --> W["N workers: processor + writer"]
    W --> DB[("Database / API")]
    W --> RP[("Reply queue")]
    RP --> M
    DB -.->|"Slow / quota / errors"| W
    W -.->|"Consumer + prefetch limits"| Q
    Q -.->|"Backlog / admission signal"| M
```

**Do not misunderstand:** low consumer prefetch limits unACKed deliveries at the worker, **it does not stop the manager from publishing**. The manager can still bloat broker queues without rate control, an in-flight chunk window, a batch scheduler, or upstream throttling.

**Important correctness note:** broker publisher confirms acknowledge broker intake under the configured mechanism—**they do not confirm that a worker has committed to the DB**. The manager may conclude outcomes only via the actual chunk reply / StepExecution protocol used by the integration setup.

## 7. ThreadPoolTaskExecutor: Bounding Workers and Queue

In Spring Batch 5.x, `ThreadPoolTaskExecutor` can bound the number of partition worker tasks **within a single JVM**:

```java
@Configuration
class BoundedPartitionConfiguration {

    @Bean("boundedPartitionExecutor")
    ThreadPoolTaskExecutor boundedPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("batch-partition-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(12);
        return executor;
    }

    @Bean("partitionManagerStep")
    Step partitionManagerStep(
            JobRepository jobRepository,
            @Qualifier("workerStep") Step workerStep,
            @Qualifier("workPartitioner") Partitioner partitioner,
            @Qualifier("boundedPartitionExecutor") TaskExecutor executor) {

        return new StepBuilder("partitionManagerStep", jobRepository)
                .partitioner(workerStep.getName(), partitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }
}
```

This is a **local partitioning** example, not auto-configured remote chunking. The `workerStep` and `workPartitioner` beans must be provided by the application. With such an executor:

- **Core/max pool = 4:** at most four worker threads execute pool tasks.
- **Queue capacity = 12:** additional tasks can wait in the internal queue.
- **Total submitted work** can include running plus waiting tasks; do not interpret "16" as throughput or as a cluster-wide limit.
- **`gridSize(4)` does not necessarily equal the partition count** produced by the partitioner.
- If 100 partition tasks are submitted too quickly, the executor may **reject** once capacity is exhausted.

### 7.1. Understanding Core/Max/Queue Accurately

With `ThreadPoolTaskExecutor` configured with a positive queue capacity, the thread pool typically:

1. Creates threads up to `corePoolSize` as needed.
2. Once core is reached, prefers enqueueing new tasks into the queue.
3. Scales from core toward max only when the queue cannot accept more tasks.
4. When both thread capacity and queue are full, invokes the rejection policy.

Thus, with `core=2, max=16, queue=1.000`, the pool can stay running near **two threads for a long time** while the queue still has space. Setting a high max does not mean the executor immediately scales to 16 as soon as backlog appears. For predictable concurrency, start with **core=max** and benchmark.

You can use `queueCapacity(0)` for direct handoff, though exact behavior, rejections, and thread counts depend on configuration; never copy-paste blindly across workloads.

### 7.2. Rejections Must Be Designed Deliberately

A `TaskRejectedException` does not mean a message has been saved somewhere retryable. Never use a rejection handler that silently discards tasks in critical batch jobs.

| Policy | Operational Behavior | Caution |
| --- | --- | --- |
| Abort/reject | Throws error to submitter when pool is full | Requires controlled fail/retry handling |
| Caller runs | Submitting thread may execute the task itself | Can break the "only four workers process" assumption and cause deadlocks if misused |
| Wait/block with timeout | Producer waits for a slot | Must guard transactions, pool starvation, and stop behavior |
| Bounded admission coordinator | Dispatches only when capacity exists | More complex design, but enforces explicit bounds |
| Discard | Drops task | **Unsuitable** without a replayable source and full audit trail |

**Particularly dangerous example:** the manager holds a DB transaction/lock while waiting for a worker task, while the worker waits on the same resource held by the manager. Adding a blocking queue can cause deadlock; examine transaction and dependency boundaries rather than sprinkling `Semaphore.acquire()` in arbitrary callbacks.

### 7.3. Worker Steps Must Not Share State Incorrectly

```java
@Bean("workReader")
@StepScope
JdbcPagingItemReader<WorkRow> workReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['rangeStart']}") Long from,
        @Value("#{stepExecutionContext['rangeEnd']}") Long to) {

    return new JdbcPagingItemReaderBuilder<WorkRow>()
            .name("workReader")
            .dataSource(dataSource)
            .selectClause("SELECT work_id, payload")
            .fromClause("FROM frozen_work")
            .whereClause(
                    "WHERE work_id >= :from AND work_id < :to")
            .parameterValues(Map.of("from", from, "to", to))
            .sortKeys(Map.of("work_id", Order.ASCENDING))
            .rowMapper((rs, i) -> new WorkRow(
                    rs.getLong("work_id"),
                    rs.getString("payload")))
            .pageSize(200)
            .saveState(true)
            .build();
}
```

`WorkRow` is an application-defined domain record. This is a **reader template** for Spring Batch 5.x, omitting the full `Step`, `Job`, writer, and schema. Input `frozen_work` must be **frozen per JobInstance**, or include `snapshotId` and corresponding version/ranges. If the source mutates, paging checkpoints can drift even with a step-scoped reader.

**`@StepScope` creates a reader per StepExecution**; it does not automatically make singleton processors/writers thread-safe, nor does it create a separate reader per thread if multi-threaded chunks are also used inside that worker step.

## 8. Spring Integration QueueChannel: Bounded Buffering

Spring Integration `QueueChannel` is a queue-backed message channel. You can create an internal queue with finite capacity:

```java
@Bean("boundedHandoffChannel")
PollableChannel boundedHandoffChannel() {
    return new QueueChannel(64);
}
```

**Important warnings:**

- `QueueChannel` defaults to **in-memory**, not a durable broker. A JVM crash can lose unprocessed messages.
- Capacity 64 bounds **messages waiting in this channel**, not messages in another broker queue or across all channels.
- When full, `send(message, timeout)` may wait and then fail; the application must check the return value/exception per policy.
- A bounded internal queue **creates backpressure only** if the sender actually waits or handles the queue-full signal; if code ignores `false` and keeps reading the source, data can still be lost.
- Do not insert this queue into a remote chunking pipeline just to "stop errors" if it alters ACK, transaction, reply, or ordering semantics; test the entire protocol.

### 8.1. Illustrating Full-Channel Handling

```java
// This is an application-level synchronous message handoff example,
// not Spring Batch remote chunking's internal implementation.
boolean accepted = boundedChannel.send(message, 2_000L);

if (!accepted) {
    // Signal a bounded retry/backoff mechanism,
    // or return an upstream pause signal if the contract allows.
    throw new IllegalStateException("Bounded handoff channel is full");
}
```

Simply throwing an exception **is not enough** if upstream already ACKed/deleted the source record earlier; ensure the source remains replayable, or persist the message into a durable store before confirming intake. If consumers take too long to process, the producer can time out within its overall budget and fail the job cleanly.

### 8.2. DirectChannel and ExecutorChannel

| Channel | General Behavior | Backpressure Implications |
| --- | --- | --- |
| `DirectChannel` | Invokes handler synchronously on the sending thread in typical usage | Slow handler slows upstream, but can tie up the sending thread |
| `ExecutorChannel` | Hands off handler to a TaskExecutor | Needs a bounded executor; rejections must propagate back properly |
| `QueueChannel` | Buffers until consumer/poller receives | Needs finite capacity, send timeout, and persistence if required |
| Broker queue | Inter-process/inter-node buffer | Needs quotas, retention, consumer capacity, producer admission, and failure handling |

Do not infer from a channel name alone that a configuration **automatically guarantees at-least-once/exactly-once**. Inspect the acknowledgments, transactions, polling endpoints, and adapters actually used by Spring Integration.

## 9. RabbitMQ: Prefetch Bounds the Consumer, Not the Producer

RabbitMQ provides **consumer prefetch** (QoS) to limit unACKed deliveries. With `prefetch=2` and four consumers, unACKed deliveries held by those consumers typically have an upper bound around **8** under RabbitMQ's per-consumer semantics, assuming no other limits or mid-run changes.

This keeps workers from loading thousands of messages into RAM before processing them. **However, the broker queue can still accept more messages from the producer**; prefetch **is not a manager-side rate limit**.

### 9.1. Example Spring AMQP Container with Small Prefetch

```java
@Bean("boundedChunkListenerFactory")
SimpleRabbitListenerContainerFactory boundedChunkListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(4);
    factory.setMaxConcurrentConsumers(4);
    factory.setPrefetchCount(2);
    return factory;
}
```

This is a **standard Spring AMQP listener container factory**, **not automatically applied to Spring Batch Integration's worker inbound adapter**. If your remote chunking app uses Spring Integration `Amqp.inboundAdapter(...)` or another listener container, you must configure **the actual container in use**.

Coordinate these together:

- **Manual/AUTO ack matching the listener contract**; never ACK prematurely before the worker commits or fulfills its protocol reply obligation.
- Bounded worker concurrency and DB connection pool.
- Broker queue length/bytes/retention and disk alarms.
- Retry/backoff, poison message isolation, and a properly structured DLQ topology.
- Publisher confirms/returns when the manager dispatches requests.
- Correlation and reply timeouts so the manager does not wait indefinitely.

**`prefetch=0` in AMQP typically means unlimited**, not "stop delivering messages." RabbitMQ also has per-consumer QoS semantics and additional limits depending on queue type/version. Measure actual delivery counts and unacked counts on the broker.

### 9.2. Publisher Confirms Are Not Worker Completion

```text
Manager publishes chunk 123
    -> Broker confirms publish
    -> Chunk sits in request queue
    -> Worker receives and processes
    -> Worker COMMITS DB
    -> Worker sends reply
    -> Manager receives reply and aggregates

Confirm at step 2 does NOT prove step COMMIT has occurred.
```

If the producer marks work "done" immediately on publisher confirm, backlog at the worker layer is hidden. Measure **completion rate at the consumer/sink** and chunks still missing replies.

### 9.3. A DLQ Does Not Cure Overload

A full queue or message exceeding TTL can be rejected/dead-lettered depending on broker policy. For batch data requiring completeness, **TTL expiration dropping messages can cause lost work** unless a replay runbook or durable source exists.

DLQs are meant for isolating malformed/poison messages or failures that exhausted their retry budget, **not as a substitute for capacity planning**. Replaying a DLQ in bulk while consumers remain congested can trigger a **retry storm** and duplicate side effects.

## 10. Kafka: Consumer Lag, Pause/Resume, and Polling Limits

In Kafka, backlog usually shows up as **consumer lag** (the gap between log offsets and committed/processed offsets), rather than a RabbitMQ queue with per-delivery ACK/NACK.

Key distinctions:

- `max.poll.records` controls the **maximum records returned in a single `poll()`**, **not** a direct cap on total in-flight HTTP calls or pipeline size.
- `pause()/resume()` lets a consumer temporarily stop fetching specific partitions; implementations must continue polling per heartbeat/rebalance contracts without blocking indefinitely.
- `max.poll.interval.ms` and group configs determine when a consumer is considered stalled; an overly slow listener can trigger rebalances/redeliveries.
- Kafka retains log data within its retention window, yet **retention is not infinite**; ever-growing consumer lag can age out old data before it is read.
- Committing offsets **before sink commit** risks data loss; committing offsets **after sink commit** can replay after a crash, requiring idempotency.

With Spring Kafka/Spring Integration, configure **your system's actual listener container and acknowledgment mode** rather than assuming a `@KafkaListener` sample configures remote chunking. When downstream slows down, bound in-app tasks, use controlled pause/resume or retry topics, and monitor lag age alongside source retention.

## 11. In-Flight Chunk Window and Connection Budget

For remote chunking, a design can define an **in-flight chunk window**: the manager sends more requests only when verified capacity remains, and each reply/timeout reconciles to release or transition work state.

```text
1. Maintain an in-flight budget (e.g., 16 chunk requests).
2. Require an available slot before emitting a new request.
3. Attach sequence/correlation belonging to a valid JobExecution.
4. On receiving a valid reply, update state/progress per protocol.
5. Reuse the slot only after the protocol confirms completion.
6. On timeout/worker crash, keep status UNKNOWN until safe
   reconciliation or retry; never assume SUCCESS.
```

**This is a design pattern**, not a `Semaphore` you can drop into every `RemoteChunkingManagerStepBuilder`. When the manager JVM crashes, in-memory slot state disappears; production designs therefore require durable metadata or recovery from persisted requests/replies/`JobRepository`, never relying on a single in-memory JVM counter as the sole source of truth.

### 11.1. Estimating Worker Throughput

Suppose eight independent workers each take an average of **400 ms** to process and commit one chunk:

```text
Ideal capacity ≈ 8 workers / 0.4 seconds/chunk
               = 20 chunks/second
```

This is an **estimated upper bound without contention**, not a guarantee. If all workers share a four-connection DB pool or an API capped at ten requests/s, effective capacity can be much lower.

One way to budget:

```text
safeInputRate <= min(
    measuredWorkerCompletionRate,
    measuredDatabaseWriteCapacity / itemsPerChunk,
    externalApiQuota / callsPerChunk,
    configuredTransportBudget
)
```

Units must be converted consistently; `itemsPerChunk` can vary, one item may issue multiple API calls, and worker latency distributions are often skewed. Set limits from **measured commit throughput under peak conditions**, rather than using thread counts as the sole proxy.

### 11.2. Do Not Scale Workers Past Sink Capacity

| Resource | Budget to Watch | When Exceeded |
| --- | --- | --- |
| Database connections | active/pending/max, reserving headroom for JobRepository | Pool waits, timeouts, lock contention |
| Database write throughput | commits/s, bytes/s, index costs | CPU/IOPS spikes, WAL pressure, deadlocks |
| HTTP downstream | concurrency/QPS/quota, P95 latency | 429s, timeouts, and retry storms |
| Broker | publish ingress, disk, queue age, consumer ACKs | Backlog or disk watermarks |
| JVM | threads, heap/GC, queued Runnables | Latency, OOM, rejections |
| Worker pods | CPU/memory/network, replicas | OOMKilled/throttling |
| JobRepository | StepExecution updates/checkpoint rate | Metadata contention, slow restarts |

If workers are CPU-bound, adding nodes can help. If the database is already at 100% write capacity, adding workers usually just **shifts backlog into connection pools and retry queues**.

## 12. Retries Under Overload: Backfiring When Unbounded

A transient error can trigger an amplification cascade:

```text
Source 1,000 requests/s
    -> workers hit DB timeout
    -> listener retries 3 times
    -> broker redelivers 4 times
    -> app retries API call 2 times per attempt

Total downstream attempts can far exceed 1,000/s,
depending on how retry layers actually nest.
```

Do not use a simple multiplication formula to assert exact attempt counts for every implementation; build a per-layer budget table and measure actual **attempts/s**. During overload, immediate retries can **lower completion rate** and accelerate backlog growth.

### 12.1. Sensible Retry Principles

1. Classify **transient** (`HTTP 503`, network timeout, failover) vs. **permanent** (bad schema, invalid input) errors.
2. Use **bounded attempts** with exponential backoff and jitter where appropriate.
3. Cap the **combined** retry budget across Spring Batch fault tolerance, listener adapters, and broker redelivery.
4. For `HTTP 429`, honor `Retry-After` and downstream quotas.
5. When multiple workers fail together, use a circuit breaker/admission control so upstream **stops pouring work indefinitely**.
6. Once budget is exhausted, **fail/stop observably** and quarantine if needed; never mask errors with a success ACK.
7. Any retry after a commit whose reply was lost must go through business idempotency/reconciliation.

### 12.2. Poison Messages Differ from Overload

- **Poison message:** fails permanently every time it is processed, e.g., cannot be deserialized.
- **Overload:** valid message, but the system temporarily lacks capacity.

Sending all overload traffic to a DLQ without a recovery policy turns the DLQ into an informal backlog store. Conversely, retrying poison messages infinitely creates a receive–fail–requeue loop that starves workers. Maintain two distinct policies.

## 13. Backpressure Must Pair with Checkpoints and Restarts

In Spring Batch, `ExecutionContext` and `JobRepository` support restarts, but do not automatically make every request/side effect **end-to-end exactly-once**.

Suppose a worker finishes writing to the DB and loses connection before sending its reply. The manager does not know the commit succeeded and resends the chunk; if the writer runs an `INSERT` without a business unique key, rows are duplicated. **Backpressure can limit in-flight work**, but it does not eliminate the post-commit uncertainty window.

### 13.1. Business Keys and Idempotency

PostgreSQL example:

```sql
CREATE TABLE normalized_invoice (
    business_batch_id TEXT NOT NULL,
    invoice_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (business_batch_id, invoice_id)
);

INSERT INTO normalized_invoice (
    business_batch_id, invoice_id, source_version, amount
)
VALUES (
    :batchId, :invoiceId, :sourceVersion, :amount
)
ON CONFLICT (business_batch_id, invoice_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE normalized_invoice.source_version < EXCLUDED.source_version;
```

Replaying the same version does not overwrite the existing row. However, `source_version` must have a reliable business ordering; if a payload arrives with the same version but different data, reconcile or fail explicitly. A writer with only a DB UPSERT still **does not protect** emails, payment APIs, or published events, so external side effects need dedicated idempotency keys or an outbox.

### 13.2. Bounded Queues on Restart

Common traps:

| Scenario | Why Is It Dangerous? | Policy |
| --- | --- | --- |
| Manager restarts while requests remain in broker | May republish the same chunks | Correlation, dedup, reconciliation |
| Worker ACKs before DB commit then crashes | Messages can be lost despite inaccurate job metadata | Align transaction/ack boundaries |
| Worker commits DB but reply is lost | Manager may retry | Idempotent sink; never assume SUCCESS |
| In-memory QueueChannel holds messages when JVM dies | Messages can be lost | Durable transport/source or persistence |
| JobInstance restarts but `manifestId` changed | Partitions/checkpoints mismatch | Keep identifying params and snapshot immutable |
| Executor rejects task and app ignores it | Partition/chunk never executes | Propagate failure; retry/stop per contract |
| Broker TTL expires backlog | Input set becomes incomplete | Retention/re-drive policy, alerts |
| Multiple JobInstances process the same source | Duplicate load and contention | Admission control/unique ownership |

**Never manually alter `status` in `BATCH_*`, fabricate success replies, or blindly replay an entire DLQ** just to empty a queue. Inspect actual state in `JobRepository` and the sink before restarting.

### 13.3. New Data Arriving While Backlog Is Large

If the producer keeps reading a live database and generating more partitions based on a moving `MAX(id)`, a long-running JobInstance may never finish. Instead:

- Lock a **manifest/snapshot** for the current JobInstance.
- Route new data to the **next batch** or a CDC event log with separate offsets.
- Keep bounds, file versions, partition IDs, and ordering stable across restarts.
- Track **freshness lag** in addition to single-job runtime: backlog for upcoming batches can still grow even while the current job runs correctly.

## 14. When to Throttle the Producer vs. Scale Consumers?

To decide, analyze the bottleneck across the **entire data path**:

| Observation | Likely Cause | Priority Action |
| --- | --- | --- |
| Worker CPU near 100%, DB/API idle | CPU-bound transform | Add CPU/workers, optimize processor |
| Worker CPU low, DB pool pending high | Database-bound | Reduce concurrency, optimize SQL/pool/DB |
| External API returns 429 | Rate limit exceeded | Throttle upstream, obey quota/backoff |
| Broker queue grows, active workers low | Misconfigured consumer / too few replicas | Check listener, connections, ACLs, scale appropriately |
| Worker queue grows while broker queue stays low | Overly large prefetch/executor buffering | Lower prefetch/queue, measure in-flight |
| JobRepository slow, many tiny partitions | Metadata/dispatch overhead | Coalesce partitions, tune job granularity |
| One 100 GB partition drags on after others finish | Data skew/straggler | Split along valid range/record boundaries |
| Good throughput but high queue age from old backlog | Bursts/long recovery tail | Increase headroom, compute drain time, prioritize backlog sensibly |
| High retry rate during DB failover | Retry storm | Circuit breaker/bounded retry, wait for recovery |

**Do not drive control decisions by CPU alone.** An API-bound worker may use little CPU while saturating connection slots or external quotas. In distributed deployments, a local four-thread pool **does not cap cluster-wide concurrency at four requests** across multiple pods.

### 14.1. Adaptive Throttling Can Help, But Is Not Free

A controller can adjust producer pace using **queue age, completion rate, error rate, latency, and quota**:

```text
If oldestAge rises and completionRate < arrivalRate:
    reduce admission rate or pause new batches
If completionRate recovers, retries are low, and sink has headroom:
    increase admission rate in small steps
If 429/503, DB pending, or broker disk alarms trigger:
    tighten admission, apply backoff/circuit breaker
```

**This is policy pseudocode**, not a built-in PID/AIMD controller provided by Spring Batch for every middleware. Controllers must have min/max bounds and hysteresis/cooldown to avoid continuous "ramp-up/ramp-down" oscillation. When multiple producers self-adjust concurrently, coordinate quotas rather than letting local optimization exceed system-wide ceilings.

## 15. Observing and Alerting on Backpressure

### 15.1. Minimum Metrics

| Suggested Metric | Meaning | Signal |
| --- | --- | --- |
| `producer_chunks_per_second` | Rate manager/gateway emits chunks | Sustained excess over completion rate |
| `consumer_committed_chunks_per_second` | Chunks successfully processed/committed | Abnormal drop |
| `queue_depth` | Waiting backlog | Unbounded growth |
| `oldest_message_age_seconds` | Delay of oldest waiting message | Approaching/breaching SLA |
| `consumer_unacked_messages` | Deliveries not yet ACKed | Rising or stuck high |
| `inflight_chunk_requests` | Manager requests awaiting replies per protocol | Hitting window cap |
| `executor_active_threads` | Work running in JVM pool | Always saturated yet low throughput |
| `executor_queue_depth` | Tasks waiting in JVM | Risk of rejection/OOM |
| `executor_rejected_tasks_total` | Rejected tasks | Investigate lost work/overload |
| `db_pool_pending_connections` | Waiting for DB connection | DB bottleneck |
| `downstream_429_503_total` | Throttled or failing upstream/downstream | Retry storm |
| `retries_and_redeliveries_total` | Repeated work across layers | Phantom throughput |
| `job_execution_duration_seconds` | Job runtime | Risk of missing schedule window |
| `reconciliation_mismatch_total` | Business output discrepancy | **Correctness bug**, top priority |

Metric names are **illustrative suggestions**, not guaranteed defaults across Spring Batch/Micrometer/RabbitMQ. Attach appropriate `jobName`/stage/group tags, while avoiding high-cardinality per-ID tags on time series. Keep granular IDs in access-controlled logs/traces.

### 15.2. Alerts Should Account for Trends and Age

Do not alert only on `queue_depth > 1_000`; also alert when:

- Queue depth rises for 10–15 minutes **and** completion rate stays below arrival rate.
- Oldest message age exceeds the maximum safe window before the job deadline.
- DB pending connections, lock waits, and API 429s rise together.
- Retry rate crosses threshold while unique output stops advancing.
- Manager in-flight chunk count stays high without replies progressing.
- Broker nears disk quota or retention may expire messages before backlog drains.
- Job execution remains `STARTED` past SLA with no active worker progress.
- Any mismatch between input snapshot and unique sink rows.

**Queue depth can look artificially low** when large prefetch pulls messages into worker memory. Alerts must therefore examine unacked counts, queue age, and end-to-end commit progress together.

## 16. Testing When Producer Is Intentionally Faster Than Consumer

A backpressure design must be proven with **overload tests**, not just balanced-data runs.

### 16.1. P0 Test: Sustained Overload

**Arrange:** immutable source snapshot; producer emits 1,200 chunks/minute, consumer capacity capped at roughly 800 chunks/minute; queue has a defined threshold.

**Act:** run long enough for backlog to hit the threshold, then stop/throttle the producer.

**Assert:**

1. Queue enforces a real bound or broker quota/retention is monitored.
2. Upstream receives and handles block/retry/pause/rejection signals.
3. No messages/tasks are silently dropped.
4. Memory, threads, disk, and DB connections stay within budget.
5. After throttling the producer, backlog drains at the measured completion rate.
6. After draining/restarting, **unique business outputs** match expected counts.
7. No `TaskRejectedException` is caught and reported as `SUCCESS`.

### 16.2. P0 Test: Crash Between Commit and Reply

**Arrange:** a request/chunk with an easily reconcilable business ID; inject a fault hook or network proxy on the reply path.

**Act:** allow the worker to **commit the DB successfully**, then drop the reply or kill the worker before the manager receives it. Trigger redelivery/restart per policy.

**Assert:** sink has only **one business effect**, manager does not hang indefinitely, correlation works, job reaches a valid state or fails explicitly; no manual metadata edits. Throwing an exception **inside the writer transaction** usually triggers a rollback, **which is not equivalent to testing a post-commit lost reply**.

### 16.3. P0 Test: Full Queue Without Unbounded Producer Blocking

- Set a small queue capacity and make consumers sleep via a test hook.
- Submit past the slot limit; measure `send(timeout)`/task rejections.
- Verify timeout/retry policies apply cleanly without losing source data.
- Once workers recover, all valid work units complete or the job fails explicitly.
- Test both graceful stop and hard kill while backlog remains in the in-memory channel/broker.

### 16.4. P1 Test: Retry Amplification and Broker Outage

- API returns 429/503 over an extended window: retries stay bounded and backoff genuinely reduces attempts/s.
- Broker restart: publisher confirms, durable queues, reply routing, and correlation lose no work.
- Worker kill after ACK but before side effect: exposes flawed ACK contracts if present.
- Poison message: quarantined/DLQed without entering a requeue loop.
- Rolling deploy: never let two worker generations process the same logical partition unless fenced.
- DB connection pool shrunk from 16 to 4: system throttles admission instead of timing out indefinitely.
- Create 1,000 partitions with a four-worker executor and queue 12: rejections are observed, not swallowed.
- Scale workers from 4 to 32 when DB is already saturated: demonstrate throughput does not necessarily rise.

### 16.5. Repeatable Test Plan

```mermaid
flowchart TB
    A["Seed immutable manifest + expected records"] --> B["Run baseline producer <= consumer"]
    B --> C["Increase arrival rate / slow sink"]
    C --> D["Measure depth, age, inflight, commit rate"]
    D --> E{"Capacity threshold?"}
    E -->|Yes| F["Verify pause/block/reject policy"]
    E -->|No| G["Continue observed load"]
    F --> H["Inject worker/broker/DB failure"]
    G --> H
    H --> I["Drain or quiesce old workers"]
    I --> J["Restart same JobInstance if needed"]
    J --> K["Reconcile unique outputs + metadata"]
    K --> L["PASS only if capacity and correctness hold"]
```

Do not mark PASS merely because `BatchStatus.COMPLETED` is reached if the queue still holds unprocessed messages, business totals are off, or side effects duplicated. Keep **JobRepository and source snapshots** intact across failure/restart instead of wiping the DB and rerunning from scratch.

## 17. Case Study: Remote Chunking Ingesting 8 Million Orders

An enterprise ingests **8 million orders** nightly. The manager reads the source database and emits chunks of **200 items** over RabbitMQ. Four workers each call a normalization API and write to the warehouse.

**Baseline**: the manager generates 1,200 chunk requests/minute, while four workers commit only 800 chunks/minute. After 45 minutes, backlog grows by roughly 18,000 requests—multiple gigabytes of payload. DBAs notice pending connections climbing, and the API provider starts returning 429s. Operations proposes "adding 20 more workers."

### 17.1. Controlled Approach

1. **Measure the true choke point:** manager published chunks/s, worker committed chunks/s, API P95/429s, DB pool, and broker queue age. API quota turns out to be the real bottleneck.
2. **Throttle intake:** manager/admission controller stops emitting unbounded requests; scheduling the next batch waits for budget.
3. **Bound worker concurrency:** initially keep four workers with small RabbitMQ `prefetch`; avoid pulling tens of thousands of requests into each worker's RAM.
4. **Bound queue/backlog:** configure broker quotas/disk alerts and retention instead of relying on unbounded queues; handle publisher errors rather than discarding.
5. **Bounded retries:** honor 429s and backoff; prevent Spring Batch processor, listener, and broker retries from amplifying one another.
6. **Improve sink efficiency:** if the API supports batch requests or the warehouse supports bulk writes, raise service rate before adding replicas.
7. **Preserve correctness:** chunk/request correlation, business-key UPSERT writer, immutable manifest snapshot, and post-commit crash tests.
8. **Re-measure:** scale workers 4 → 6 only when API quota and DB have headroom; if throughput does not rise, revert to the smaller bound.
9. **Drain backlog safely:** never replay DLQs or restart multiple JobInstances simultaneously; watch message age.
10. **End-of-job reconciliation:** unique order IDs match expected counts after skips/filters, monetary totals reconcile, and zero duplicate notifications/payments occur.

### 17.2. Success Indicators

| Before Throttling | After Proper Design |
| --- | --- |
| Queue grows unbounded | Backlog is bounded with a drain path |
| Publisher watches publish rate only | Tracks committed completion rate |
| Immediate retry on 429 | Backoff, rate budget, and recovery as API opens |
| Huge prefetch to "go faster" | Prefetch sized to worker capacity |
| Adding workers regardless of DB/API | Scaling guided by measured bottlenecks |
| Job completed is treated as enough | Reconciles business IDs, totals, and effects |
| Restarting with a new `run.id` | Restarting the same JobInstance and snapshot |
| Unmonitored queue/DLQ | Alerts on depth, age, unacked, missing replies |

There is no universal "standard" worker/queue size across companies. Values like 4/12/64 or prefetch 2 in this lesson are **illustrative baselines to measure and tune**, not universal Spring Batch defaults.

## 18. Common Misconceptions

| Claim | Why It Is Wrong |
| --- | --- |
| "Having a queue means we have backpressure." | A queue only buffers; you need capacity bounds and producer throttling signals. |
| "Unbounded queues are safe because work gets processed later." | Sustained `λ > μ` grows backlog until resource limits break. |
| "Increasing queue capacity increases throughput." | Larger queues usually raise wait time without increasing sink capacity. |
| "Producer publish succeeded means consumer finished writing." | Broker confirms are not business DB commits or replies. |
| "Prefetch 2 limits the manager to sending two chunks." | Prefetch only caps unACKed deliveries on the consumer side. |
| "Prefetch 0 means read zero messages." | In AMQP it typically means unlimited prefetch. |
| "ThreadPoolTaskExecutor max=32 always runs 32 threads." | Core/max/queue rules govern when extra threads spawn. |
| "`gridSize(4)` forces a partitioner to return only four contexts." | GridSize is a hint; custom partitioners can return any count. |
| "`throttleLimit` is always the modern Spring Batch API." | Deprecated since 5.0; check your version/`RepeatOperations`. |
| "Catching `TaskRejectedException` and logging a warning is enough." | Work units can be lost if not tracked and retried properly. |
| "Using CallerRunsPolicy always keeps max concurrency at four." | The submitting thread can run extra work or get blocked. |
| "DLQ is a normal overload queue." | DLQs are for failure isolation and require runbooks and correctness checks. |
| "More retries mean faster recovery." | Retry storms can crush remaining consumer capacity. |
| "`@StepScope` makes every reader/writer thread-safe." | It scopes to StepExecution; it does not protect shared mutable state. |
| "Empty queue means no work is in progress." | Many messages may still be unacked/in-flight at workers. |
| "Job `COMPLETED` proves there are no duplicates." | You must reconcile unique business records and external effects. |
| "Restarting from a new JobInstance is safer for clearing backlog." | It can replay the entire dataset and duplicate side effects. |
| "Adding workers always shrinks the queue." | If DB/API is the bottleneck, extra workers increase contention. |
| "Backpressure and idempotency are the same thing." | One throttles rate; the other preserves correctness on replay. |

## 19. Self-Check Questions

**Question 1.** A producer emits 1,200 chunks/minute, consumers complete 800 chunks/minute, and initial backlog is 0. After 30 minutes, how many chunks has the backlog grown if rates remain constant?

*Hint:* `(1,200 − 800) × 30 = 12,000 chunks`.

**Question 2.** A broker queue holds 6,000 messages, consumers complete 300 messages/minute, and the producer keeps emitting 400 messages/minute. How long until the queue empties?

*Hint:* It never empties on its own; backlog keeps growing by `100 messages/minute`. You must throttle the producer or raise **actual completion rate** above 400.

**Question 3.** Why does RabbitMQ `prefetch=1` not guarantee a remote chunking manager stops sending work?

*Hint:* Prefetch only bounds unACKed deliveries per consumer; the manager can still keep publishing to the broker queue.

**Question 4.** A pool with `core=2, max=16, queue=1000` currently has 200 queued tasks. Why might you see only two threads running?

*Hint:* `ThreadPoolExecutor` typically prefers queueing once core threads are busy; it spawns more threads only when the queue cannot accept new tasks.

**Question 5.** A worker commits to the DB and loses its reply; the manager retries the chunk. Since backpressure is enabled, are duplicate writes prevented?

*Hint:* No. Backpressure bounds in-flight load; you still need idempotency and correlation/reconciliation.

**Question 6.** A `QueueChannel(64)` is full and `send(..., timeout)` returns `false`. What needs to happen?

*Hint:* The producer must observe the failure, avoid ACKing/deleting input, or apply a durable replay/stop policy; never silently discard the message.

**Question 7.** When the source generates 10,000 events/s while the sink can commit only 7,000 events/s, will raising `gridSize` from 4 to 64 definitely fix it?

*Hint:* No. If the sink is already at quota, adding partitions just adds contention; measure the bottleneck, apply rate limiting, and scale real capacity.

## 20. Production Readiness Checklist

- [ ] Arrival rate and committed completion rate are measured in matching units.
- [ ] Headroom, backlog age, RTO/freshness SLA, and overload criteria are defined.
- [ ] Queue depth, unacked/inflight, end-to-end latency, and unique business output are tracked distinctly.
- [ ] Every queue/channel/task pool has explicit capacity/budget and full-queue behavior.
- [ ] The producer actually receives pause/block/reject signals or admission throttling.
- [ ] Inputs are never ACKed/deleted before durable handoff/commit per protocol.
- [ ] `ThreadPoolTaskExecutor` has appropriate core/max/queue settings, and rejections never discard silently.
- [ ] Deprecated `throttleLimit` is not relied upon as the sole strategy.
- [ ] Partitioners create sensible partition counts; `gridSize` is not mistaken for a hard limit.
- [ ] Combined concurrency across multiple jobs/pods/flows is measured and capped within DB/API quotas.
- [ ] `@StepScope` readers and shared processors/writers are verified for thread safety.
- [ ] For remote chunking, manager in-flight window, request/reply correlation, and timeouts are properly designed.
- [ ] RabbitMQ prefetch and listener containers target the real processing endpoints, not just demo beans.
- [ ] Kafka consumer lag, pause/resume, offset commits, and retention are verified if used.
- [ ] Retries are bounded with backoff, with no multi-layer retry storm.
- [ ] DLQ/DLT is used for error isolation, not as a substitute for backpressure or durable inputs.
- [ ] `JobRepository`, snapshot/manifest, and business idempotency support restarts.
- [ ] Tested full queues, DB/API throttling, broker outages, and post-commit/pre-reply crashes.
- [ ] Metrics and alerts cover queue age, inflight, retries, rejections, and resource saturation.
- [ ] Workloads benchmarked across multiple producer/consumer rates and worker counts.
- [ ] Runbook exists for pausing sources, draining backlogs, quiescing old workers, restarting, and reconciling.
- [ ] PASS is never declared solely because queues are empty or JobExecution completed without reconciling outputs.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, partitioning, and remote chunking.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): thread/TaskExecutor limits and deprecated `throttleLimit` notes.
- [Spring Batch API — AbstractTaskletStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/AbstractTaskletStepBuilder.html): `taskExecutor`, `throttleLimit`, and `stepOperations`.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): manager/worker, request/reply, and chunk transport.
- [Spring Integration — Configuring Message Channels](https://docs.spring.io/spring-integration/reference/channel/configuration.html): `QueueChannel` capacity, in-memory default, and persistent store options.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): core/max pool, queue capacity, and task rejection.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, publisher confirms, and consumer prefetch.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer prefetch semantics.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and message failures.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): `max.poll.records`, offsets, and consumer liveness.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restart.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): paging readers and writers.

**Key takeaway:** When **the producer is faster than the consumer**, a queue only delays hitting the limit—it creates no extra throughput. Effective backpressure must **bound in-flight work, keep buffers finite, propagate overload signals upstream, improve true bottleneck capacity, retry with backoff, and preserve Spring Batch semantics**. Measure completion rate, backlog age, drain capability, and unique outputs after restart; that is the real proof a pipeline can scale sustainably.
