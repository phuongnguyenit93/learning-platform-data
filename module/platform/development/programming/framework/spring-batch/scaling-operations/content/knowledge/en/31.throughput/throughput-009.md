# Queue Depth as a Bottleneck Indicator in Spring Batch: Measuring Backlog Properly, Isolating Causes, and Tuning Throughput

## 1. Lesson Objectives

In the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed architectures. To increase throughput while preserving thread safety, retries/restarts, and reliability, you must know **where work is waiting and why it has not completed**.

**Queue depth**—the number of work units waiting in a queue—is a useful indicator for spotting imbalances between work generation and consumption. Yet **queue depth alone does not prove consumers are the bottleneck**, does not directly measure business throughput, and in several Spring Batch setups there is **no separate queue between reader and processor at all**.

After this lesson, you will be able to:

- Locate precisely where queues sit: `TaskExecutor`, message brokers, client buffers, database pools, manager in-flight tracking, or external orchestrators.
- Distinguish **ready**, **unacked**, **in-flight**, **retry/delayed** queues, Kafka **consumer lag**, and business work-order backlogs.
- Combine queue depth with arrival rate, **committed completion rate**, oldest work age, latency, worker utilization, and retry rate.
- Apply backlog growth/drain, time-to-fill, time-to-drain, and Little's Law formulas within their valid scopes and units.
- Diagnose whether rising queue depth stems from slow processors, DB locks/pool starvation, missing consumers, bad broker routing, or **poison messages**.
- Understand measurement differences across multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking in Spring Batch 5.2.x.
- Expose `ThreadPoolTaskExecutor` queue depth via Micrometer and plot Prometheus charts without cardinality explosions.
- Design bounded queues/admission control, concurrency caps, retry/backoff, and idempotency to raise throughput **without sacrificing restartability**.
- Run load tests, crash/redelivery tests, and output completeness checks before changing production settings.

> **Illustrative versions:** Spring Batch **5.2.x**, Java 17+, Spring Framework 6, Spring Integration/Micrometer, and brokers like RabbitMQ or Kafka. Java/SQL snippets are reference building blocks requiring imports, beans, datasources, schemas, and test infrastructure. Do not assume application-defined metrics are built-in Spring Batch metrics.

## 2. What Questions Does Queue Depth Answer?

In a pipeline with genuinely independent producers and consumers:

```mermaid
flowchart LR
    I[("Input / work order")] --> P["Producer / manager"]
    P --> Q[("Bounded-capacity queue<br/>depth = waiting work")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    C1 --> D[("Business sink")]
    C2 --> D
    C3 --> D
    D --> A["Commit + acknowledgment"]
```

**Queue depth** tells you work is **queuing at a specific boundary**. It does not directly answer:

- Has this work already been read from the source?
- Are items sitting inside a worker without an ACK yet?
- Is the processor slower than the reader?
- How many **business keys** has the writer committed?
- How many times has an item been retried or redelivered?
- How long has the oldest item been waiting?
- Which `JobInstance`/`StepExecution` will resume on restart?

For instance, a broker reports **2,000 ready messages**. If each message is a `ChunkRequest` carrying 500 items, nominal queued work is roughly **1,000,000 item attempts**—not 2,000 business items. If 20% of messages are retries, unique items differ even further.

**Initial takeaway:** Queue depth is an **observable symptom**, not a complete diagnosis. Pinpointing the bottleneck requires pairing it with **rates, latencies, resource utilization, and committed outputs**.

## 3. Identify Which Queue You Are Measuring First

A Spring Batch system can contain queues across multiple layers:

```mermaid
flowchart TB
    S["Scheduler / REST admission"] --> W[("Work-order backlog")]
    W --> M["Batch manager / producer"]
    M --> E[("Local executor waiting queue")]
    M --> B[("Message broker ready queue")]
    B --> U[("Delivered / unacked / client prefetch")]
    E --> A["Active local worker"]
    U --> R["Active remote worker"]
    A --> P[("JDBC connection pool waiters")]
    R --> P
    P --> DB[("Database / API / object storage")]
    R -. "reply" .-> M
```

| Location | Typical Counted Unit | State Not Reflected |
| --- | --- | --- |
| **Work-order queue** | Unadmitted jobs or business requests | Chunks running inside a `JobExecution` |
| **`ThreadPoolTaskExecutor` queue** | `Runnable`/tasks waiting for a thread | Running tasks, or items/chunks inside each task |
| **Partition manager waiting work** | Partition/worker `StepExecution`s waiting for dispatch or execution | Actual item counts inside partitions |
| **Broker ready** | Messages ready for delivery | Messages already delivered but unacknowledged |
| **Broker unacked / client prefetch** | Delivered messages awaiting ACK | Successful commits whose reply/ACK is not yet recorded |
| **Manager in-flight chunks** | `ChunkRequest`s awaiting terminal outcome | Unique items committed inside chunks |
| **Kafka consumer lag** | Offset distance per partition/group | Exact incomplete business operations |
| **JDBC pool pending** | Threads/requests waiting for a DB connection | Ready messages still sitting in the broker |
| **DLQ / delayed retry** | Work routed to recovery paths | Usually absent from the initial ready queue |

A dashboard showing `queue_depth=500` without **unit** and **boundary** has little operational value. Be explicit, such as:

```text
batch.executor.queue.depth{pool="file-partitions"} = 4 tasks
rabbitmq.messages.ready{queue="chunk.requests"}   = 120 messages
batch.remote.inflight.chunks                       = 24 chunk requests
kafka.consumer.lag{topic="payments",partition="3"} = 10000 offsets
```

These metric names are **illustrative logical examples**; actual Prometheus series names depend on your exporter and registry. Do not claim they are framework defaults.

### Never Sum Overlapping Sets

If a broker reports `unacked=80`, of which 40 deliveries sit in client prefetch buffers, 30 are actively executing, and 10 await commit, **80 already includes those three subsets**. Summing `80+40+30+10=160` **double-counts**.

Model each work unit from admission to terminal completion using a **state machine** or correlation IDs to know which state it occupies. When reporting multiple consecutive queues, know where items can overlap and avoid double-counting.

## 4. Sequential Spring Batch Has No Automatic Reader → Processor Queue

In a **sequential** chunk-oriented step, reader and processor execute serially inside the same chunk loop:

```mermaid
sequenceDiagram
    participant S as Chunk step
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant D as DB
    S->>R: read()
    R-->>S: item 1
    S->>P: process(item 1)
    P-->>S: output 1
    S->>R: read()
    R-->>S: item 2
    S->>P: process(item 2)
    P-->>S: output 2
    S->>W: write(Chunk)
    W->>D: write + commit
```

The reader does not run independently dumping millions of items into a queue while the processor works on item #1. Thus:

```text
observed_read_rate ≈ observed_process_attempt_rate
```

is completely normal in a step without heavy filtering or retries. **Nearly equal rates do not prove both stages have equal capacity.** Even if the reader is blazingly fast while the processor takes 20 ms/item, the reader must wait for the processor before advancing to the next item.

Here, measure **`read()`, `process()`, `write(Chunk)`, commit, and I/O wait durations**. Never try to "increase queue depth" between reader and processor with an unbounded queue—that creates memory pressure and complicates checkpoint correctness.

### When Adding a `TaskExecutor` to a Chunk Step

A multi-threaded step lets **multiple chunks run on multiple threads**, yet does not turn reader, processor, and writer into three independent producer–queue–consumer stages. The `TaskExecutor` queue is a **task scheduling queue**, not an `ItemReader` input item queue.

If the reader holds mutable state, multiple chunk threads can hit the same `ItemReader` within a single `StepExecution`. `@StepScope` is **per `StepExecution`, not per thread**. Bounding the executor queue does not solve thread safety or out-of-order checkpoint commits.

## 5. Defining Arrival, Completion, and Backlog Consistently

Pick one clear boundary—for example, **a broker request queue** with **one chunk request** as the unit:

- `A(t)`: new requests **admitted** into the queue up to time `t`.
- `D(t)`: requests leaving the **ready queue** via delivery up to `t`.
- `C(t)`: requests with confirmed **terminal completion** up to `t`.
- `R(t)`: requests returned to ready via retry/redelivery up to `t`.
- `Q_ready(t)`: requests currently ready, undelivered.
- `I(t)`: requests currently in-flight/unacked per contract.

In a simple model without expirations or drops:

```text
Delta(Q_ready)
  ≈ new_admissions + requeues - deliveries

Delta(Q_outstanding)
  ≈ logical_new_work - terminal_completions

Q_outstanding can cover ready + in-flight + retry-delayed + other states
per an explicit partitioned state model without double-counting.
```

**Important calculation:** Subtracting `business commits` from `new_admissions` **does not directly equal changes in broker ready count** when in-flight work and retries exist. Apply `dQ/dt ≈ λ−μ` only to a backlog defined to encompass **all non-terminal work** with non-dropping, non-double-counting accounting.

### Rates Over the Same Window

```text
lambda_new = Delta(unique_work_admitted) / Delta(seconds)
mu_done    = Delta(unique_work_terminal) / Delta(seconds)

backlog_growth_rate ~= lambda_new - mu_done

Unit: unique work units/second
```

If one message holds 200 items, never subtract `messages/s` from `items/s`. Convert everything to the **same unit** or plot two separate charts.

### Do Not Treat Raw `StepExecution.readCount` as Arrival Rate

`StepExecution.readCount` is execution metadata. It is neither the number of messages sent nor the number of business items committed. With retries, rollbacks, filters, or writer UPSERTs, `readCount`/`writeCount` and business outcomes carry distinct semantics.

## 6. Calculating Backlog Growth and Drain Time

Suppose over a relatively steady window:

```text
lambda = 900 business items/s
mu     = 600 business items/s

Net backlog growth = 900 - 600 = 300 items/s
```

Starting with an initial backlog of 5,000 items:

```text
Q after 2 minutes ≈ 5,000 + 300 × 120
                  ≈ 41,000 items
```

With an outstanding budget of 50,000 items, time remaining until hitting the cap:

```text
T_to_capacity ≈ (50,000 - 5,000) / 300
              ≈ 150 seconds
```

After the event, arrivals drop to 300 items/s while consumers still complete 600 items/s:

```text
Net drain rate = 600 - 300 = 300 items/s
T_to_drain_from_41k ≈ 41,000 / 300
                    ≈ 136.7 seconds
```

If the source keeps emitting 900 items/s, **there is no finite drain time** in this model. Adding buffer space only delays exhaustion under overload; it adds zero consumer capacity.

**Model limitations:** These fluid approximations do not predict exact behavior under bursty arrivals, skewed service times, retry storms, error handling, or load-dependent quotas. When brokers bound queues, blocked/rejected producers alter observed `λ` once thresholds hit.

### Queue Size in Bytes

If 41,000 items average a 4 KiB payload:

```text
payload_bytes ≈ 41,000 × 4 KiB
              ≈ 160.2 MiB
```

That covers payload alone. Envelopes, metadata, replication, persistence, serialization, unacked deliveries, retry queues, and client prefetch consume additional RAM and disk. For queues holding `ChunkRequest`s, measure **chunk payload bytes**, not just chunk counts.

## 7. Little's Law: How Queue Depth Relates to Wait Time

In a **steady** system with zero lost work units and matching arrival/departure boundaries:

```text
L = lambda × W

L      = average work units inside the scope
lambda = steady-state completion throughput (units/s)
W      = average residence time in scope (seconds)
```

For **waiting queue alone**: `L_q = λ × W_q`. Including waiting plus active service/in-flight: `L_system = λ × W_system`. Never plug system-wide throughput into a queue-latency calculation if populations differ.

Example:

```text
Average queue depth (ready, same work units) = 4,000 items
Steady-state throughput                      =   800 items/s

Estimated average wait time = 4,000 / 800 = 5 seconds
```

**Never use Little's Law to infer p95/p99**: it relates averages, not tail distributions. Under continuous overload, `L` is non-stationary; dividing current queue depth by current throughput is only a rough heuristic, never a substitute for observed age/latency.

### Queue Age Reveals SLA Risk

A queue of depth 50 whose oldest message has waited 45 minutes can be far more dangerous than a queue of depth 10,000 from a 10-second-old burst. Dashboards must track **queue age** or **oldest unprocessed work age**:

- Age of the oldest ready message.
- Age of the longest-running in-flight request.
- Time from business work-order creation to terminal completion.
- p50/p95/p99 end-to-end wait + service time.
- Per-work-type deadlines and SLAs.

Remember that requeuing/redelivery can reset broker metadata timestamps, making **broker message age younger than business work age**. When SLAs matter, persist `firstSeenAt` or a canonical work-order creation timestamp durably.

## 8. Seven Common Patterns When Inspecting Queue Depth

| Observation | Likely Cause | Corroborating Evidence Needed |
| --- | --- | --- |
| **Depth climbing steadily**, workers busy | Arrivals exceed service capacity | Arrival/completion rates, CPU, process/write latency |
| **Depth high yet flat** | Equilibrium at large backlog; high queuing delay persists | Oldest age, p95 wait, SLA, steady-state duration |
| **Depth low and throughput low** | Producer blocked, workers idle, or in-flight cap reached | Producer/manager read times, dispatch waits, unacked count |
| **Ready low while unacked very high** | Prefetch delivered ahead; workers/DB busy or stuck | ACK/s, commit/s, active workers, prefetch |
| **Depth spikes in waves** | Scheduled bursts, chunk batches, autoscale, retry waves | Timeline, job triggers, broker redeliveries |
| **Depth climbs on a single partition/group** | Data skew, wedged consumer, hot key, routing | Per-partition lag, assignments, service times |
| **Depth drops yet business output stays flat** | Drops/TTL expiry, DLQ routing, premature ACKs, wrong queue | Committed keys, DLQ, TTL, ACK/offset metrics |

**Practical rule:** Queue depth alone answers only *whether work is queuing at this boundary*. To prove workers are the bottleneck, confirm workers are genuinely busy, backlog grows because **completion rate trails arrival rate**, and instrumentation/routing are intact.

### Does Queue Always Equal to 0 Mean a Healthy System?

Not necessarily. A queue stays empty if the producer emits only 20 items/s while workers handle 100/s—**or** if the producer is blocked on its source DB and fails to enqueue work. An empty queue while consumers block on a slow in-flight reply also fails to prove high throughput.

A sequential file-reading job with a slow processor can have **zero visible queues** and still breach its SLA.

## 9. `ThreadPoolTaskExecutor` Queue: What to Measure and How to Interpret It

A local partition manager often uses `ThreadPoolTaskExecutor` to run worker `StepExecution`s. Key executor attributes:

- `corePoolSize`: core worker threads.
- `maxPoolSize`: configured maximum threads.
- `queueCapacity`: capacity for waiting tasks.
- `activeCount`: tasks/threads actively executing at sample time.
- `poolSize`: current live threads.
- `queue.size()`: `Runnable` tasks waiting in the executor queue.
- `completedTaskCount`: tasks completed per the executor—**not committed business items**.

**Important `ThreadPoolExecutor` behavior:** With a bounded queue, the pool uses core threads first, then **enqueues** tasks; only when the queue rejects new tasks does it grow threads toward `maxPoolSize`. Setting `corePoolSize=2, maxPoolSize=16, queueCapacity=10000` can keep active workers stuck near 2 for a long time despite a huge backlog. Never assume "`maxPoolSize=16` means 16 threads are running."

```text
Example executor:
corePoolSize = 2
maxPoolSize  = 8
queueCapacity = 100

Under moderate load:
  active threads ≈ 2
  queue can grow
  pool may not expand toward 8 while the queue still has room.
```

### Distinguish Executor Queue from Business Backlog

A single queued task can represent:

- A partition of **3 million records**.
- A tiny callback processing one reply.
- A `Runnable` carrying zero data items.

Hence `queue.size()=20` **is not 20 items**, and 20 waiting partitions reveal little about remaining business volume when partition sizes vary.

For partitioning, monitor together:

```text
queued_partition_tasks
running_partition_tasks
completed_partition_count
estimated_remaining_records_per_partition
slowest_partition_elapsed_seconds
business_committed_items_per_second
```

If partitions are skewed, queued task counts drop to zero while one final partition with 90% of the data drags out the job.

## 10. Java Spring Batch 5.2: Configuring a Bounded Executor

Local partitioning example:

```java
@Bean("partitionExecutor")
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("payment-part-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setKeepAliveSeconds(60);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();
    return executor;
}
```

**Why `core = max` in the baseline?** Fixed concurrency simplifies benchmarking and sizing database pools. This is not an optimal configuration for every system. `queueCapacity=16` bounds waiting partition tasks, not the item counts inside each partition's input file or database range.

### Manager `PartitionStep`

```java
@Bean("paymentManager")
Step paymentManager(
        JobRepository repository,
        @Qualifier("paymentWorker") Step worker,
        @Qualifier("paymentPartitioner") Partitioner partitioner,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("paymentManager", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This assumes `paymentWorker` and `paymentPartitioner` are configured properly with isolated `ExecutionContext`s and immutable partition bounds.

**Do not misunderstand `gridSize`:**

- It is a hint/tuning parameter for the partition strategy/handler, **not a guarantee that exactly four tasks sit in the executor queue**.
- Custom partitioners may create more or fewer than `gridSize` partitions, and handlers have their own dispatch/await logic.
- Small queue capacities can reject tasks if dispatched partitions exceed capacity. Never treat rejection as successful completion.
- If another `JobInstance` shares the same executor in the JVM, queue/active metrics reflect **the sum across jobs** unless pools are isolated.

### Rejection Policies Must Preserve Correctness

With `AbortPolicy`, the executor rejects tasks once pool and queue fill. In Spring, callers receive `TaskRejectedException`. That is an **overload signal**, never a reason to drop tasks or mark partitions `COMPLETED`.

`CallerRunsPolicy` forces the thread calling `execute` to run the task when the queue is full, creating synchronous backpressure on the producer/manager. However, it can **block the manager thread indefinitely**, shift scheduling/timeout/transaction boundaries, and complicate shutdown; use it only after testing `PartitionHandler` lifecycles, deadlocks, and reentrancy.

Never replace Spring Batch's worker coordination with a custom queue unless you preserve `StepExecution` state and restart semantics.

## 11. Micrometer: Measuring Executor Queue Depth with a `Gauge`

Spring Batch 5.2 provides built-in timers for jobs/steps and `item.read`, `item.process`, and `chunk.write`, yet **no single queue-depth metric spans local executors, Kafka groups, and RabbitMQ queues**. Queue depth belongs to the resource owning the queue; use executor gauges or broker metric exporters.

### 11.1. A `MeterBinder` Monitoring the Executor

```java
@Bean
MeterBinder partitionExecutorMetrics(
        @Qualifier("partitionExecutor")
        ThreadPoolTaskExecutor executor) {

    return registry -> {
        Tags tags = Tags.of("pool", "payment-partitions");

        Gauge.builder("batch.executor.queue.depth", executor,
                        e -> e.getThreadPoolExecutor()
                                .getQueue().size())
                .tags(tags)
                .description("Tasks waiting in local executor queue")
                .register(registry);

        Gauge.builder("batch.executor.active", executor,
                        ThreadPoolTaskExecutor::getActiveCount)
                .tags(tags)
                .description("Active executor workers")
                .register(registry);

        Gauge.builder("batch.executor.pool.size", executor,
                        ThreadPoolTaskExecutor::getPoolSize)
                .tags(tags)
                .description("Current executor threads")
                .register(registry);

        Gauge.builder("batch.executor.queue.remaining", executor,
                        e -> e.getThreadPoolExecutor()
                                .getQueue().remainingCapacity())
                .tags(tags)
                .description("Remaining task slots in bounded queue")
                .register(registry);
    };
}
```

This assumes `partitionExecutor` has already been initialized via `initialize()` before gauges inspect the queue. If lifecycle order differs, read the queue only once the executor is ready. `getThreadPoolExecutor()` can throw if the pool is not initialized; test Spring context startup before deploying.

**Points to remember:**

- A `Gauge` reports **instantaneous current value**, not a monotonically increasing counter.
- `queue.depth` counts **waiting tasks**, not business items, chunks, or partitions.
- `active` and `pool.size` differ—do not use them interchangeably.
- `remainingCapacity` is meaningful only for queues enforcing a matching capacity cap; other queue implementations may differ.
- When an executor serves multiple jobs, metrics lack per-`JobExecution` breakdowns.
- Never register fresh meters per `JobExecution` with a `jobExecutionId` tag; use bounded tags like `pool` or `job.name` when job counts are small and pools are partitioned accordingly.

### 11.2. Built-In Spring Batch Timers

Reference Spring Batch 5.2 metrics include:

| Metric | Type | Interpretation |
| --- | --- | --- |
| `spring.batch.job` | Timer | `JobExecution` duration |
| `spring.batch.job.active` | Long-task timer | Currently active jobs |
| `spring.batch.step` | Timer | `StepExecution` duration |
| `spring.batch.step.active` | Long-task timer | Currently active steps |
| `spring.batch.item.read` | Timer | `read()` call duration |
| `spring.batch.item.process` | Timer | Item processing duration |
| `spring.batch.chunk.write` | Timer | Chunk writer duration |

These timers measure **service time**, not ready/unacked message counts. Micrometer exporters may rename characters or add suffixes when exporting to Prometheus, so verify your live endpoint rather than copying metric names blindly.

### 11.3. Business Completion Rate Needs Its Own Metric

Example tracking confirmed terminal work after commit or business reconciliation:

```java
public final class BusinessCompletionMetrics {

    private final Counter completed;
    private final Counter failed;

    public BusinessCompletionMetrics(MeterRegistry registry) {
        completed = registry.counter(
                "batch.business.completed", "pipeline", "payments");
        failed = registry.counter(
                "batch.business.failed", "pipeline", "payments");
    }

    public void onVerifiedCommittedBatch(long uniqueBusinessItems) {
        if (uniqueBusinessItems < 0) {
            throw new IllegalArgumentException("Negative count");
        }
        completed.increment(uniqueBusinessItems);
    }

    public void onTerminalFailure() {
        failed.increment();
    }
}
```

**Warning:** The method name `onVerifiedCommittedBatch` is a strict contract: **never** call it directly after `ItemWriter.write` while the DB transaction can still roll back. Commit confirmation must come from an appropriate post-commit lifecycle callback or, more durably, from business sink/outbox audits. In-JVM counters are not exactly-once across crashes and restarts; for authoritative KPIs, query database/inbox business keys.

## 12. Prometheus: Reading Queue Depth Alongside Rates and Utilization

Suppose the exporter emits the **application-defined** series below; verify exact names at `/actuator/prometheus` or your exporter config.

```promql
# Gauge: tasks waiting in a specific executor queue
batch_executor_queue_depth{pool="payment-partitions"}

# Active workers and pool size
batch_executor_active{pool="payment-partitions"}
batch_executor_pool_size{pool="payment-partitions"}

# Work admission rate over a 5-minute window
sum(rate(batch_work_admitted_total[5m]))

# Unique business completion rate
sum(rate(batch_business_completed_total[5m]))

# Gap between admission and completion
sum(rate(batch_work_admitted_total[5m]))
-
sum(rate(batch_business_completed_total[5m]))
```

You may subtract the last two counters only when both count **the exact same logical work unit** across the same boundary, exclude retries from new admissions, and measure verified terminal completions. Never use `sum(rate(...))` to mix `messages/s` with `records/s`.

### Queue Gauge Trend

```promql
# Linear growth/decline trend of queue depth over 5 minutes
deriv(batch_executor_queue_depth{pool="payment-partitions"}[5m])
```

`deriv` over a gauge estimates slope in **approximate tasks/s**, not exact arrivals minus completions when tasks vary in size. For bursty/sawtooth queues, pair it with raw depth charts, active thread counts, task acceptance/rejection counters, and oldest age.

### Estimating Time to Full

You can use observed growth slope as a **rough estimate**:

```text
capacity = 16 waiting tasks
current_depth = 12
observed_positive_slope = 0.5 task/s

time_to_full ≈ (16 - 12) / 0.5 = 8 seconds
```

Do not alert purely on linear forecasts when queues exhibit bursts/sawtooth patterns or `CallerRunsPolicy`; alert on **sustained queue utilization + rejections + oldest wait + committed throughput**.

### Cardinality to Avoid

Never attach dynamic `paymentId`, `JobExecutionId`, `traceId`, `requestCorrelationId`, or `runKey` labels to time series. Stick to:

```text
pool
job_name
step_name
worker_role
queue_name
outcome
error_family
```

Put per-run/partition details in structured logs, traces, `JobRepository`, and audit tables. If per-partition metrics are needed, bound partition counts and retention so you do not spawn millions of time series.

## 13. RabbitMQ: `ready` and `unacked` Are Two Different States

RabbitMQ separates messages into:

- **Ready**: waiting to be delivered to a consumer.
- **Unacknowledged**: delivered to a consumer, awaiting acknowledgment per policy.

`messages_ready` **excludes** `messages_unacknowledged`. Management UIs and exporters may display totals across states, yet **some APIs' "queue length" counts ready messages only**. Always verify the exact field name and source.

```text
Case A: ready = 10,000, unacked = 50
  -> broker holds many undelivered messages.

Case B: ready = 50, unacked = 10,000
  -> many delivered, yet unacked; inspect prefetch/workers/DB.

Case C: ready = 0, unacked = 0
  -> this queue is empty at snapshot time; DOES NOT prove the whole job succeeded.
```

### Prefetch "Moves" Backlog Rather Than Eliminating It

With an overly large consumer prefetch, the broker pushes many messages into worker/client buffers, making `ready` plummet. When workers slow down, `unacked` climbs and memory pressure shifts onto clients.

Hypothetical configuration:

```text
4 consumers × 100 prefetch deliveries
≈ up to 400 outstanding deliveries from this QoS
```

Actual limits depend on real adapter settings, connections/channels, and prefetch semantics. **Unacked does not mean committed, nor does it mean actively executing.**

### Queue Max-Length Does Not Guard Every State

RabbitMQ supports queue length limits by messages or bytes, with semantics varying by queue type and delayed/retry policies. For instance, length limits may apply primarily to ready messages while excluding unacked deliveries. Therefore, **max-length does not replace prefetch and concurrency limits**.

If a queue overflow policy drops or dead-letters messages, **never count those business operations as completed**. Track drop/DLQ counters and reconcile committed keys.

## 14. Kafka Lag Is Not Equivalent to RabbitMQ Queue Depth

Kafka organizes records into **topic partitions** inside append-only logs. Consumer groups track per-partition offsets. Lag typically measures the gap between log-end offset and committed/observed consumer offset per partition.

```text
Lag on partition p, simplified:
  lag_p = end_offset_p - committed_offset_p

Total group lag ≈ SUM(lag_p)
```

**Important distinctions:**

- Records already polled yet **not offset-committed** still contribute to lag depending on the metric.
- Committing offsets before the DB transaction and crashing can lose processing.
- Committing the DB and crashing before committing offsets can replay processing.
- Adding consumers beyond useful topic partitions yields no extra parallelism.
- A single hot partition can bottleneck SLAs even with plenty of consumers.
- Rebalances, poll intervals, or consumer pauses can spike lag even when worker CPU is idle.

Never equate directly:

```text
RabbitMQ ready messages = 2000
Kafka consumer lag       = 2000
```

as identical conditions. They have **different delivery, retention, and ACK semantics**. Measure **per-partition lag**, log-end offsets, committed offsets, process/poll latency, retries, and committed business rates.

### Evaluating Retention Risk

In Kafka, prolonged lag can push consumers close to record retention limits. Track **time lag**, producer/consumer rates, and retention windows—not offset lag alone. A tiny message and a huge JSON message also carry very different service costs.

## 15. Remote Chunking: Pair Queue Depth with Manager In-Flight Tracking

In **remote chunking**, the manager owns the reader, builds `ChunkRequest`s, and dispatches them to workers. Workers process/write and send `ChunkResponse`s. Broker queue depth captures only part of the flow:

```mermaid
flowchart LR
    R["Manager ItemReader"] --> D["Request dispatch"]
    D --> Q[("Broker ready queue")]
    Q --> U["Worker receive / unacked"]
    U --> P["Process + write + commit"]
    P --> A["Reply / correlation"]
    A --> M["Manager step completion tracking"]
    P --> DB[("Business sink")]
```

If a worker finishes a chunk yet loses its reply, the manager still considers that request pending. **`Queue ready = 0`** does not prove the manager received terminal confirmation. Conversely, a manager capping unresolved replies will **throttle dispatch**, keeping `ready` low even while processor/DB is the bottleneck.

### Required Metric Set

| Boundary | Metrics to Capture |
| --- | --- |
| Manager read | Items/s, read latency, source I/O |
| Dispatch | Chunk requests/s, payload bytes, publish latency, rejections |
| Manager in-flight | Unconfirmed chunk requests, oldest request age |
| Broker | Ready, unacked, retry/delayed, redeliveries, queue age |
| Worker | Process attempts, active workers, write/commit duration |
| Business sink | Unique committed items/s, duplicate/upsert conflicts, checksums |
| Reply | Reply latency, timeouts, late/duplicate replies |
| `JobRepository` | `StepExecution` status, commit/rollback counts, checkpoints |

**Do not measure in-flight work solely by ready messages.** When the manager caps pending chunk requests, backlog shifts back to the **unread source**. That is **healthy backpressure** as long as upstream remains durable and reader checkpoints stay accurate.

## 16. Remote Partitioning: Queues Hold `StepExecution` Requests, Not Items

In **remote partitioning**, the manager dispatches worker **`StepExecution` requests**, and each worker independently reads an input slice via its `ExecutionContext`. Broker queue depth counts **partition requests**, not individual `payment` records.

```text
Queue depth = 4 partition requests

Partition A: 500 records
Partition B: 2,000,000 records
Partition C: 100 records
Partition D: 800,000 records
```

A queue depth of 4 reveals little about true remaining workload. After C finishes and A and D proceed, massive partition B becomes the bottleneck. Track:

- Per-partition `readCount`, `writeCount`, and elapsed duration.
- Planned estimated remaining records/bytes.
- Key distribution/hot keys and DB query latency.
- Active worker count, task queues, and statuses.
- Time-to-completion of the slowest partition.

**Never alter partition names/bounds mid-restart** to split B when the old `JobInstance` holds checkpoints; use a verified migration/reprocessing plan instead. Stable partition names and snapshots let Spring Batch know which workers are `COMPLETED` and which are `FAILED`.

## 17. Parallel Steps and Multi-Threaded Steps: Depth Lives in Different Places

| Model | Observable Queue / Buffer | Meaning |
| --- | --- | --- |
| **Sequential chunk step** | Usually no queue between read/process | Measure stage latencies rather than expecting queue depth |
| **Multi-threaded step** | `TaskExecutor` waiting tasks/chunks | Queue grows as chunk tasks wait for threads; does not imply a separate reader stage |
| **Parallel flows** | Executor tasks per flow | Queue reflects scheduling pressure; flows differ in workload |
| **Local partitioning** | Partition tasks awaiting executor | Task count differs from item count; track per-partition weights |
| **Remote partitioning** | Broker requests + worker `StepExecution`s | One request may represent millions of records |
| **Remote chunking** | Broker `ChunkRequest`s, unacked, manager in-flight | Separate dispatch, commit, and reply stages |
| **Custom async staging** | True bounded queue between producer/consumer | `λ−μ` applies when unit and boundary match |

Systems often have **multiple queues in series**. Growth in the first queue alone does not prove its direct consumer is slow; a downstream DB pool can stall every worker. Draw the **queue topology** and place latency/active metrics at each service boundary.

## 18. When Depth Climbs: Distinguish Worker Shortage from Database Bottlenecks

Suppose broker `ready` climbs and active workers sit near 100%. You still do not know whether the bottleneck is CPU, API, or DB. Inspect:

### Case A — CPU-Bound Processor

```text
Broker ready                climbing
Worker CPU                  90-100%
Process latency p95         high
DB pool pending             low
Writer commit latency       low
Business committed/s        trailing arrival/s
```

**Try:** Profile algorithms, cut serialization/allocations, and add workers up to genuinely available CPU cores. Adding threads past CPU quotas only increases context switches and GC.

### Case B — DB Pool or Lock Contention

```text
Broker ready                climbing
Worker CPU                  low to moderate
DB pool pending             high
Transaction/commit p95      high
DB lock waits               high
Worker active               near max, mostly waiting
```

**Try:** Lower concurrency, tune JDBC batching/chunk size, check indexes and query plans, partition hot rows, and shorten transaction hold times. Adding workers can make backlog **grow faster** by intensifying DB contention.

### Case C — Missing Consumers or Broken Routing

```text
Broker ready                climbing
Consumer count              0 or very low active
Worker CPU                  idle
Business committed/s        near 0
```

**Try:** Check listener containers, subscriptions, routing keys, auth/ACLs, broker health, and deployment/scheduler state. Raising `maxPoolSize` in code does nothing if consumers never receive messages.

### Case D — Poison Messages and Retry Storms

```text
Broker ready/retry queue    oscillating wildly
Attempts/s                  high
Business committed/s        low
Redelivery/DLQ              climbing
Same business key           reappearing repeatedly
```

**Try:** Classify transient vs. permanent errors, cap attempts, apply exponential backoff + jitter, route to quarantine/DLQ, and inspect payloads/error sources. Never use `skip(Exception.class)` to mask database errors.

### Case E — Skew or Straggler in Final Partition

```text
Broker queue                nearly empty
Most partitions             COMPLETED
One worker partition        running far longer
Job duration                stretched out
```

**Try:** Measure per-partition input/bytes and elapsed times, improve partition planning for **new runs or proper migrations**, optimize queries, and avoid mutating mappings when restarting a `FAILED` `JobInstance`.

## 19. High Queue Depth Is Not Necessarily a Bug If SLAs Still Hold

A batch system can intentionally process in **windows**: ingesting 10 million items overnight in minutes and draining them over 2 hours. High early queue depth is normal provided:

- Scheduled work orders anticipate planned backlogs.
- Broker/queue capacity and retention are sized upfront.
- Time-to-drain retains headroom inside the SLA.
- Oldest age and committed output progress steadily.
- Failure/restart recovery can complete before the deadline.
- Operators know when to throttle intake.

Conversely, for a 30-second near-real-time SLA, a queue depth of a few hundred may be critical. **Anchor queue-depth thresholds to arrival patterns, capacity, and SLAs—never apply one number to every job.**

### Alert on Risk Rather Than Raw Depth Alone

Illustrative alert policy:

| Alert | Trigger Condition | Action |
| --- | --- | --- |
| Queue growth warning | Positive growth slope for 10 consecutive min | Inspect producer/consumer rates and worker/DB health |
| Oldest work warning | Age exceeds 50% of SLA | Escalate investigation, throttle admission |
| Near capacity | Queue depth + bytes hit 80% of budget | Engage backpressure / slow scheduling |
| Rejection critical | Executor/task rejections > 0 continuously | Verify no tasks lost, check capacity and restarts |
| Completion stall | Committed/s ≈ 0 while outstanding > 0 | Inspect workers, DB, and poison items |
| Retry storm | Attempt / unique-completion ratio spikes | Engage backoff / DLQ / quarantine |
| Unknown in-flight | Rising timeouts / late replies | Reconcile before replaying |
| SLA breach | Oldest unprocessed work age > deadline | Execute runbook |

These thresholds are **examples**, not recommended defaults. For queues with brief bursts, require multiple windows and alert durations rather than paging on every spike.

## 20. Bounded Queues and Admission Control

A bounded queue protects memory and cost **only when overflow behavior is explicitly defined**. When full, choose one of four options:

1. **Block producers** until capacity opens (if upstream tolerates waiting).
2. **Reject cleanly** and keep work in durable source storage for later retry.
3. **Defer** via a work-order table or durable scheduler without stuffing saturated pools.
4. **Shed low-priority work** only when business contracts explicitly allow dropping with auditing—never falsely marking completed.

**Never silently drop** financial data or chunks already counted as dispatched. If a full queue falsely reports publish success, managers may checkpoint right past unprocessed items.

### Bounded `TaskExecutor`s Do Not Make Message Queues Durable

`ThreadPoolTaskExecutor` holds waiting `Runnable`s in RAM. If the process dies, queued tasks vanish. In local partitioning, **`JobRepository` `StepExecution` metadata and the partition plan** must identify and recover incomplete work; the executor queue is not a durable ledger.

In remote chunking, durable brokers and manager checkpoints/correlation are separate pieces. Reconcile work ownership **before and after acknowledgment** rather than trusting queue length.

### Example Admission Guard

```java
public final class PartitionAdmission {

    private final Semaphore permits;

    public PartitionAdmission(int maxActiveJobs) {
        if (maxActiveJobs <= 0) {
            throw new IllegalArgumentException("Invalid capacity");
        }
        this.permits = new Semaphore(maxActiveJobs, true);
    }

    public boolean tryAdmit(Duration wait)
            throws InterruptedException {

        long millis = Math.max(0, wait.toMillis());
        return permits.tryAcquire(millis, TimeUnit.MILLISECONDS);
    }

    public void onConfirmedTerminal() {
        permits.release();
    }
}
```

**This is a process-local guard example**, not a production coordinator. `onConfirmedTerminal` must run only after a matching acquisition and be guarded against **double release**, crashes/restarts, and duplicate callbacks; production implementations tie permits to durable IDs and state machines. **Never** use this class to replace `JobRepository` or broker acknowledgment protocols.

## 21. ACKs, Transactions, and Restarts: Queue Depth Does Not Prove Exactly-Once

Suppose a chunk contains 500 payments:

1. Manager sends `ChunkRequest`.
2. Worker receives it and runs processor/writer.
3. Worker commits data to the business DB.
4. Worker ACKs the message or sends `ChunkResponse`.
5. Manager records completion/checkpoint.

These steps **do not share a distributed transaction by default**. Failure windows exist:

| Failure | Queue/Metadata May Show | Business Sink May Contain | Recovery |
| --- | --- | --- | --- |
| Worker dies before commit | Ready/unacked shifts on redelivery | No output from failed chunk | Retry per policy |
| Worker commits, then dies before ACK | Reappears in unacked/ready on redelivery | Output **already exists** | Business-key idempotency |
| ACK before commit, then crash | Queue drops, ACK succeeded | Output may be **missing** | Never ACK early; durable ownership |
| Worker reply lost after commit | Manager in-flight / timeout | Likely committed fully | Correlation and reconciliation |
| Manager dies while workers run | `JobRepository` still `STARTED` | Workers still writing | Drain/fence before restart |
| DLQ/TTL catches poison item | Main ready queue drops | Business item incomplete | Quarantine policy, alert, never fake `COMPLETED` |

### Idempotent Writer for Business Keys

PostgreSQL example:

```sql
CREATE TABLE normalized_payment (
    run_key       varchar(160) NOT NULL,
    payment_id    bigint NOT NULL,
    rule_version  varchar(40) NOT NULL,
    payload_hash  varchar(64) NOT NULL,
    net_amount    numeric(20,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id, rule_version)
);
```

```sql
INSERT INTO normalized_payment
    (run_key, payment_id, rule_version, payload_hash, net_amount)
VALUES
    (:runKey, :paymentId, :ruleVersion, :payloadHash, :netAmount)
ON CONFLICT (run_key, payment_id, rule_version) DO NOTHING;
```

Keys use a **stable business run identity** across `JobExecution`s. Never use `JobExecutionId`, delivery tags, or random HTTP request IDs as the sole idempotency key.

`DO NOTHING` blocks duplicate rows yet can **mask payload mismatches**. If the same key arrives with a different `net_amount` or hash, enforce conflict detection/auditing rather than silently accepting it. For external APIs, pair idempotency keys with status lookups or compensation.

### Never Boost Throughput by ACKing Early

ACKing as soon as a task enters an in-memory queue makes `unacked` look low, yet crashes lose items. A pretty dashboard is worthless if business outputs lose data.

## 22. Building a Minimal Bottleneck Dashboard

A useful observation table:

| Layer | Metric | Question Answered |
| --- | --- | --- |
| Producer | New work admissions/s | How much new logical work enters? |
| Executor | Queue waiting tasks | How many tasks wait for threads? |
| Executor | Active threads / pool size | Is the pool saturated? |
| Broker | Ready, unacked, redeliveries | Is work waiting for delivery or already delivered? |
| Remote manager | In-flight chunks, oldest reply age | Waiting on worker completion / correlation? |
| Worker | Process attempts/s, CPU, p95 latency | Slow due to compute or waiting? |
| DB | Connection pending, lock waits, commit p95 | Is the sink the bottleneck? |
| Business | Unique committed keys/s | How much useful work actually completed? |
| Data quality | Skip/filter/error/DLQ counts | Is work being skipped or stuck? |
| SLA | Oldest work age, end-to-end p95 | Are deadlines approaching? |
| Recovery | Failed/unknown `StepExecution`s, replays | Is restart state clean? |

**Align charts on the same time axis** and distinguish units. For example, if queues climb 30 seconds after DB connection pending waits spike, blaming the DB has solid evidence compared to inspecting a queue chart alone.

### Do Not Hide Skew Behind Aggregates

In Kafka or partitioned steps, total lag/depth can look fine while one shard/tenant stalls badly. Inspect percentiles and top-N per partition/queue while keeping high-cardinality business IDs off long-lived time series.

## 23. Numerical Diagnostic Exercise

Suppose work splits into 200-item chunks. Monitoring reports:

```text
Manager chunk request rate      = 18 chunks/s
Worker terminal chunk rate      = 12 chunks/s
Broker messages ready           = 300
Broker messages unacked         = 48
Worker processes                = 6
Business committed item rate    = 2,300 items/s
Worker error/retry rate         = 3 chunks/s
```

**Step 1 — Normalize units:**

```text
Nominal request items/s = 18 × 200 = 3,600 items/s
Nominal terminal items/s = 12 × 200 = 2,400 items/s
Business committed/s measured = 2,300 items/s
```

Do not conclude 100 items/s "vanished": partial chunks, filters, skips, retries, or differing measurement boundaries explain the gap.

**Step 2 — Check queue growth:**

```text
Assuming 18 requests/s are true new admissions
and 12 terminal/s are unique logical completions:

outstanding growth ≈ 6 chunk requests/s
                   ≈ 1,200 nominal items/s
```

Broker `ready` growth may differ from 6/s if deliveries/unacked and requeues shift simultaneously. Measure actual slope from the queue gauge and in-flight states.

**Step 3 — Trace root cause:**

- What are worker CPU, p95 process latency, and DB commit latency?
- Why are 3 chunks/s retrying?
- How are the 48 unacked messages distributed across the six workers?
- Does the manager have pending replies or timeouts?
- Did committed/s drop after scaling workers?
- Did chunks write outputs yet suffer late replies?

**Step 4 — Pick action:** If DB commit p95 and pending connections are high, cut worker concurrency and optimize the writer first; if CPU is saturated while the DB has headroom, adding workers/cores makes sense. If most failures are poison records, apply backoff + quarantine instead of scaling blindly.

## 24. Testing Queue Depth with Java/JUnit: Executor Observability

A test using latches to hold active tasks steady and verify queue saturation and rejection:

```java
@Test
void boundedExecutorQueueShowsWaitingTasks() throws Exception {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(1);
    executor.setMaxPoolSize(1);
    executor.setQueueCapacity(2);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();

    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    CountDownLatch completed = new CountDownLatch(3);

    try {
        executor.execute(() -> {
            started.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                completed.countDown();
            }
        });

        assertTrue(started.await(2, TimeUnit.SECONDS));

        executor.execute(completed::countDown);
        executor.execute(completed::countDown);

        assertEquals(1, executor.getActiveCount());
        assertEquals(2,
                executor.getThreadPoolExecutor().getQueue().size());

        assertThrows(TaskRejectedException.class,
                () -> executor.execute(() -> {}));

    } finally {
        release.countDown();
        assertTrue(completed.await(5, TimeUnit.SECONDS));
        executor.shutdown();
    }
}
```

This test proves `queue depth = 2` means **two waiting tasks**, regardless of how many business items they hold. In CI, tune timeouts/assertions appropriately and design cleanup carefully if assertions fail before latches release. Verify `TaskRejectedException` behavior on your exact Spring Framework version.

**Never** use this unit test as proof that local partitioning restarts cleanly—it includes no `JobRepository`, `StepExecution`, or output DB.

## 25. Testing Rate and Trend Calculations

A helper taking **counters at two snapshots** and returning rate, assuming cumulative counters for the same logical work unit:

```java
public record QueueWindow(
        long admittedStart,
        long admittedEnd,
        long terminalStart,
        long terminalEnd,
        Duration elapsed) {

    public double backlogGrowthPerSecond() {
        double seconds = elapsed.toNanos() / 1_000_000_000.0;

        if (seconds <= 0) {
            throw new IllegalArgumentException(
                    "Positive elapsed time required");
        }

        long newWork = admittedEnd - admittedStart;
        long completedWork = terminalEnd - terminalStart;

        if (newWork < 0 || completedWork < 0) {
            throw new IllegalArgumentException(
                    "Counter reset or invalid window");
        }

        return (newWork - completedWork) / seconds;
    }
}
```

JUnit:

```java
@Test
void positiveBacklogGrowthMeansNewWorkOutpacesTerminal() {
    QueueWindow window = new QueueWindow(
            1_000, 1_900,
            500, 1_100,
            Duration.ofSeconds(1));

    assertEquals(300.0,
            window.backlogGrowthPerSecond(), 0.0001);
}
```

Here arrivals grew by 900 and terminal completions grew by 600 in one second, yielding +300 work/s. When metrics come from **in-JVM counters that reset on restart**, this helper intentionally rejects negative deltas; Prometheus `rate()` handles resets per its rules. Never subtract cumulative counters across different scopes or processes.

### Testing Low Ready with High In-Flight

```java
@Test
void lowReadyDoesNotMeanNoOutstandingWork() {
    long ready = 5;
    long unacked = 250;
    long delayedRetry = 30;

    // Assume these three states are disjoint sets
    // in this test model; do not double-count client prefetch.
    long outstanding = ready + unacked + delayedRetry;

    assertEquals(285L, outstanding);
    assertTrue(ready < outstanding);
}
```

This is a **model/accounting test**, not a broker integration test. In production, verify your broker metrics truly partition these states cleanly.

## 26. Fault-Injection Tests to Prove Correctness Under High Backlog

| Scenario | Fault / Load Injected | What Must Be Verified |
| --- | --- | --- |
| Fast producer, slow consumer | Fake writer blocking on a latch | Queue fills to limit; backpressure engages |
| Full executor pool | `core=max=1`, queue 2 | Rejections never silently drop partitions/work |
| DB connection starvation | Shrink pool in test | Active workers climb while commits/s stay flat |
| Writer fails before commit | Throw inside chunk | Clean rollback and retry/restart from checkpoint |
| Worker commits then crashes before ACK | Real broker + test DB | Redelivery produces zero duplicate business output |
| Manager loses reply | Drop reply after worker commit | In-flight/timeouts reflect uncertain state |
| Poison item | Item always throws | Bounded retries, DLQ/quarantine, zero worker starvation |
| Queue TTL/overflow | Test tight retention/capacity | Zero silent loss of mandatory work |
| Kafka skew | One partition holds heavy volume | Per-partition lag/age not masked by totals |
| Remote partition restart | One worker `FAILED`, others `COMPLETED` | Stable partition names/contexts; only incomplete work reruns per policy |
| Autoscaling | Scale 2 → 4 → 8 workers | Committed throughput rises, DB unchoked, queue age falls |
| Metrics reset/restart | Restart exporter/process | Rates never report absurd negative values |

### What Integration Tests Need

Use `@SpringBatchTest` with realistic test databases and brokers (e.g., Testcontainers), an immutable snapshot, and `JobRepository` metadata preserved across attempts. When testing restarts:

1. Launch a `JobInstance` with fixed identifying `JobParameters`.
2. Let some workers/chunks commit, then fail mid-run.
3. Inspect queue and `StepExecution` states before restarting.
4. Confirm old workers/processes stopped before launching the next attempt.
5. Restart **the same `JobInstance`**, without adding a fresh `run.id`.
6. Reconcile `expected business keys = committed unique business keys` plus payloads/versions.
7. Verify pending items, DLQs, and late replies resolved per policy.

**Never wipe `JobRepository` between attempts in a restart test**: doing so starts a brand-new job rather than testing checkpoint recovery.

## 27. Benchmark Before Scaling Workers

Run a benchmark matrix **over the same snapshot and business output contract**:

| Run | Workers | Executor Queue Capacity | Chunk Size | Metrics to Capture |
| --- | ---: | ---: | ---: | --- |
| B0 | 1 | 4 | 200 | Baseline committed/s, queue age, DB p95 |
| B1 | 2 | 8 | 200 | Worker utilization and throughput |
| B2 | 4 | 16 | 200 | Queue slope, DB pending connections |
| B3 | 8 | 16 | 200 | Lock contention, retries, throughput |
| B4 | 4 | 16 | 500 | Chunk batching vs. rollback cost |
| B5 | 4 | Broker prefetch tuned | 200 | Ready vs. unacked, late replies |
| B6 | 4 partition workers | Stable partition plan | 200 | Skew and time-to-completion |

**This table is an experiment plan**, not recommended production values. Hold input snapshot, indexes, writer, error policy, hardware, and quotas fixed across runs.

### Hypothetical Results Table

| Workers | Ready Peak | Active Workers | DB p95 Commit | Committed items/s | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 30,000 | 1 | 40 ms | 400 | Baseline |
| 2 | 18,000 | 2 | 55 ms | 760 | Solid scaling |
| 4 | 7,500 | 4 | 90 ms | 1,300 | Headroom remains |
| 8 | 3,000 | 8 | 480 ms | 1,250 | Rising DB contention |
| 16 | 300 | 16 | 1,200 ms | 900 | Low ready, terrible throughput |

These are **illustrative figures**. 16 workers shows the lowest ready count yet is the worst choice because committed business throughput plunged and DB commit latency exploded. Pick only configurations that **PASS correctness/restart tests**—never optimize for lowest queue depth alone.

## 28. Runbook When Queue Depth Spikes Abnormally

1. **Scope the incident:** job/step, manager/worker, queue name, consumer group, tenant/`runKey`, snapshot, SLA, and onset time.
2. **Verify metric units:** tasks, messages, chunks, partitions, items, or offsets? Any metric resets, exporter failures, or sampling skew?
3. **Map the flow boundaries:** where does work pass through executor queues, broker ready/unacked, client buffers, in-flight tracking, retry/DLQ, and DB pools?
4. **Measure in the same window:** arrivals/s, terminal commits/s, queue depth trend, oldest work age, active workers, and retries/redeliveries.
5. **Check producers:** scheduled burst or duplicate scheduling bug? Unexpected new `JobInstance`s?
6. **Check workers:** CPU, GC, thread dumps, read/process/write p95, task rejections, queue waits, API quotas.
7. **Check downstreams:** JDBC pool pending waits, lock waits, slow queries/indexes, transaction times, and `JobRepository` overhead.
8. **Check the broker:** RabbitMQ ready/unacked/prefetch; Kafka per-partition lag/offset policies; routing/subscriptions/rebalances.
9. **Classify root cause:** true worker shortage, blocked source, poison/retry storm, transport issue, data skew, or downstream bottleneck.
10. **Relieve pressure safely:** pause schedulers/admission or lower concurrency if DB is choked; retain work durably at the source, never drop.
11. **Resolve in-flight items:** reconcile workers that committed before reply/ACK arrived; never assume a timeout meant nothing happened.
12. **Apply scaling fixes:** add workers only when resources have headroom; tune chunks, batching, indexes, prefetch, backpressure, and retries with verification.
13. **Restart properly:** for `FAILED`/`STOPPED`, reuse the same `JobInstance`/identifying params; confirm old workers stopped and `StepExecution` contexts match.
14. **Reconcile business data:** expected vs. committed keys, payload mismatches, duplicates, skips/DLQs, and once-per-contract downstream publishing.
15. **Track drain duration:** confirm depth, oldest age, and committed throughput improve sustainably, not just for one minute.
16. **Write postmortem:** bottleneck, guardrails, peak queue time, SLA impact, time-to-recovery, and new fault-injection tests.

### What NOT to Do When Queue Depth Is High

- Do not raise queue capacity indefinitely as a substitute for service capacity.
- Do not raise `maxPoolSize` without checking `corePoolSize`/queue behavior and DB pools.
- Do not put all errors into tight retry loops.
- Do not ACK messages before work is durably protected.
- Do not mint a fresh identifying `run.id` to "retry" a `FAILED` `JobInstance`.
- Do not edit `BATCH_JOB_EXECUTION.STATUS` directly to force overlapping launches.
- Do not declare zero missing or duplicate records based solely on `queue depth = 0`.
- Do not purge DLQs or quarantine queues without explicit business approval.

## 29. Checklist Before Using Queue Depth for Scaling Decisions

- [ ] Every queue metric specifies **location, unit, scope, and owner**.
- [ ] Separated ready/unacked/in-flight/delayed/DLQ states or Kafka committed-offset lag.
- [ ] Avoided double-counting client prefetch alongside broker unacked counts.
- [ ] Arrival and completion counters count the same logical work unit in the same window.
- [ ] Tracked **committed unique business items/s**, not just attempts/`readCount`/`writeCount`.
- [ ] Tracked queue depth trends and **oldest unprocessed work age**.
- [ ] Monitored active workers, pool sizes, queue capacities, and task rejections.
- [ ] Understood `ThreadPoolExecutor` core → queue → max scaling behavior.
- [ ] Added read/process/write/commit timers and downstream DB pool/lock metrics.
- [ ] Recognized when sequential chunk steps have no async queue to measure.
- [ ] For local partitioning, tracked queued tasks and estimated workload **per partition**.
- [ ] For remote chunking, measured manager in-flight, broker state, worker commits, and late replies.
- [ ] For remote partitioning, avoided treating partition requests directly as item counts.
- [ ] For RabbitMQ, monitored both ready and unacked counts alongside prefetch.
- [ ] For Kafka, monitored per-partition/group lag, rebalances, and offset commit policies.
- [ ] Enforced bounded buffers and clear admission/backpressure without silently dropping business work.
- [ ] Configured bounded retries, backoff, DLQs, and auditing.
- [ ] Verified idempotent writers so duplicate/late deliveries cause zero duplicate business effects.
- [ ] Kept `JobRepository`, snapshots, and partition names stable for restarting the same `JobInstance`.
- [ ] Tested crashes across commit/ACK/reply boundaries with zero dropped items.
- [ ] Benchmarked worker/queue sizes on identical inputs, pairing throughput **with correctness**.
- [ ] Alerted on SLA/age/growth rather than a single static queue-depth number.
- [ ] Prepared runbooks for draining, fencing/reconciliation, and production restarts.

## 30. Self-Check Questions

**1. Does rising queue depth prove consumers lack CPU?** No. Workers may be waiting on DB connections, API quotas, retrying failing items, or suffering routing/ACK issues; inspect active workers, latencies, and committed throughput.

**2. Why is low `ready` combined with high `unacked` not proof of a healthy system?** Because the broker may have pushed messages into consumer prefetch buffers or workers may be stalled waiting to commit; business completion has not occurred yet.

**3. In a sequential chunk step, what is the queue depth between reader and processor?** Typically no such queue exists by default. Reader and processor run in the same processing loop; measure stage latencies and transactions instead.

**4. Does `ThreadPoolTaskExecutor.queue.size()=10` mean 10 payment items are waiting?** No. It means 10 executor tasks, each potentially representing a partition or callback with vastly different business workloads.

**5. Why can `maxPoolSize=16` still keep active threads near 2 despite a huge queue?** Because `ThreadPoolExecutor` uses core threads first and enqueues tasks; it grows past core toward max only when the queue cannot accept more tasks.

**6. Queue depth grows at 300 items/s with 45,000 items of remaining capacity. How long until full at constant rates?** About 150 seconds under a fluid model with matching units.

**7. Can Little's Law compute p99 latency from queue depth?** No. `L = λW` relates steady-state averages; p99 requires observing the actual wait/age distribution.

**8. Does a remote partitioning queue depth of 5 mean only 5 payments are waiting?** No. Those could be five `StepExecution` requests, each covering millions of payments.

**9. Why does a broker queue hitting 0 after ACKs not prove outputs committed accurately?** ACKs can happen prematurely, or workers may commit before replies/metadata register; reconcile the business sink directly.

**10. When is adding consumers the right move?** When workers are truly the limit, work parallelizes cleanly, downstreams retain headroom, and benchmarks prove committed throughput rises without breaking retries, restarts, or idempotency.

**11. If a timeout occurs after worker commit yet before reply, can replays happen?** Yes. Enforce correlation and business-key idempotency; a timeout does not prove the side effect never happened.

**12. Why cannot one queue-depth threshold fit every job?** Because item sizes, SLAs, arrival bursts, service-time distributions, retention limits, and capacities differ; derive thresholds from each business workload.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, remote chunking, partitioning, and `TaskExecutorPartitionHandler`.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): built-in Spring Batch and Micrometer metrics.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): reader, processor, writer, and chunk transactions.
- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): restarts, checkpoints, and step state.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): thread pools, `ThreadPoolTaskExecutor`, and scheduling.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): measuring current values and gauge lifecycles.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counters and rates over time.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate` for counters, `deriv` for gauges.
- [RabbitMQ — Queues and Message States](https://www.rabbitmq.com/docs/queues): ready vs. unacked and queue-length semantics.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding unacknowledged deliveries.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): message/byte limits and overflow semantics.
- [Apache Kafka — Monitoring](https://kafka.apache.org/documentation/#monitoring): consumer lag, poll/commit, and metrics.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): poll intervals, offsets, and consumer behavior.

**Takeaway:** **Queue depth indicates backlog at one boundary—not direct proof of the bottleneck or data correctness.** Measure **arrival rates, business completion rates, queue/oldest age, active workers, DB/API latencies, and retries/redeliveries** within the same scope; identify whether the queue holds **tasks, messages, chunks, partitions, or items**. In Spring Batch, distinguish local executors, remote chunking, and remote partitioning so metrics sit at the right layer. Optimization succeeds when **committed business throughput rises, backlogs/SLAs improve, and retry/restart semantics remain intact**—not merely when queued message counts fall.
