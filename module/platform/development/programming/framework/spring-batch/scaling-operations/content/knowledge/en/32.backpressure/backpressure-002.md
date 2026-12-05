# Bounded Queue for Workers in Spring Batch

When scaling Spring Batch with multi-threaded steps, parallel steps, local partitioning, or distributed workers, a common problem emerges: **the work-producing side is faster than the work-processing side**. If every new task is retained in memory, the queue can grow unboundedly, leading to heap pressure, GC, latency, timeouts, and even instability across the entire job. A **bounded queue** (a queue with a finite capacity) is a mechanism that keeps pending tasks within a controllable limit and forces the producing side to react when the system is full.

This lesson belongs to the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on scaling large data workloads according to CPU, I/O, database, and target system capacity. You will learn how to size queues, configure worker pools, choose overload behaviors, and ensure safe retries/restarts. This lesson is about **regulating the amount of work waiting for workers**, not merely picking a number for `queueCapacity`.

## 1. Why Do Workers Need a Bounded Queue?

Consider a job that splits data into many partitions. The manager creates tasks and submits them to an executor; workers take tasks to read, process, and write each slice of data.

- The manager can create 1,000 partitions in a very short time.
- The pool only has 8 running workers.
- Each partition must hold a reader, transaction, connections, and state until completion.
- If most tasks are placed into an unbounded queue, pending work grows faster than processing capacity, even without additional workers.

For example, a queue holding 100,000 task objects, each referencing contexts and other data structures, can consume considerable memory. More importantly, many tasks are **accepted** but cannot start yet: time spent waiting in the queue can exceed the caller's wait threshold or the job's operational window.

A bounded queue helps:

1. Limit the number of pending tasks inside a process.
2. Provide a clear signal when the system reaches its intake threshold.
3. Force the producing side to slow down, wait, or handle rejection in a controlled manner.
4. Separate **execution capacity** from **backlog accumulation capacity**.
5. Keep latency and memory footprint more predictable during bursts.

**Bounding the queue does not increase throughput by itself.** If the database can only handle 50 chunks/second, changing from a queue of 1,000 to a queue of 50 will not make the database write 100 chunks/second. This mechanism protects the system and makes overload observable.

## 2. Structure: Worker Pool, Queue, and Backpressure Signals

```mermaid
flowchart LR
    P["Work source / Manager"] --> G{"Capacity available?"}
    G -- "Yes" --> Q["Bounded queue\nQ waiting slots"]
    Q --> W["Worker pool\nC concurrent tasks"]
    W --> S["Database / API / Storage"]
    G -- "Full" --> B["Wait / slow down /\ncontrolled rejection"]
    B -. "When capacity frees" .-> G
    S -. "Actual processing rate" .-> W
```

Three quantities need to be kept distinct:

| Quantity | Meaning | Example |
| --- | --- | --- |
| `C` — concurrent workers | Number of executing tasks (upper bound) | 8 |
| `Q` — waiting queue capacity | Number of tasks accepted but **not yet started** | 24 |
| `I` — executing or waiting tasks | Approximately `I ≤ C + Q` in a fixed executor | Maximum 32 |

In a simple single-executor setup, the `C + Q` ceiling is only **a limit on what sits inside that executor**. You cannot treat it as a system-wide bound if backlog can still build up at a message broker, HTTP ingress, source connector, upstream services, or another executor's queue.

**Complete backpressure** means the signal propagates back to the source. When the queue is full, the producing side must stop/slow emission, wait for space, apply a recoverable rejection policy, or use a durable work store. Setting a small queue while continuing to generate tasks unchecked usually turns the issue into `RejectedExecutionException`.

### Distinguishing Types of "Full"

- **Queue full:** no room left for waiting work, though a worker may soon become free.
- **Workers busy:** all C workers are running; the queue is not necessarily full yet.
- **Database pool exhausted:** workers may be blocked waiting for connections rather than actually processing data.
- **Broker has backlog:** the JVM executor may hold only a few tasks, while millions of unprocessed messages sit in the broker.
- **High memory:** buffered or retained item/chunk data in readers, writers, or caches can also be a major source of RAM consumption, independent of the number of Runnables in the queue.

## 3. Sizing Queue Capacity Based on Real Capacity

Define the quantities in the same unit of work (task, chunk, or partition; **do not mix units**):

- `λ` (lambda): task arrival rate, tasks/second.
- `μ` (mu): completion rate of the entire worker pool, tasks/second.
- `C`: number of workers that can run concurrently.
- `S`: average processing time per task, seconds/task, measured when the system is not heavily congested.
- `Q`: number of waiting slots in the queue.

Simple approximation when tasks have comparable processing times:

\[
\mu \approx \frac{C}{S}
\]

If `λ < μ` over the long run, the system can keep up. If `λ > μ` persists, backlog will grow regardless of queue size. Without a way to throttle arrival rate, increasing `Q` only delays when the queue fills up.

Suppose 6 workers take an average of 0.2 seconds per task:

\[
\mu \approx \frac{6}{0.2} = 30 \text{ tasks/second}
\]

If the source steadily emits 36 tasks/second, the backlog grows by roughly 6 tasks/second. With a 60-slot queue, starting from empty and at a constant rate, the queue can fill up in roughly:

\[
T_{\text{full}} \approx \frac{60}{36 - 30}=10\text{ seconds}
\]

This is an **average estimate** to illustrate the overload mechanism; in practice, processing times vary, tasks differ in size, and GC, network, or locks cause the queue to fill earlier or later. In particular, once the system is already congested, `S` measured under normal conditions may no longer hold.

### Little's Law and Latency

In a **steady-state** system, on average:

\[
L = \lambda W
\]

Where `L` is the number of tasks in the system, `W` is the average time from acceptance to completion, and `λ` is the steady-state completion/arrival throughput. This formula helps size the **in-flight** budget and evaluate latency targets, but cannot be used to claim an overloaded system is stable.

For example, to accept up to 40 tasks/second with an average end-to-end budget of 0.5 seconds/task, the average number of tasks in the system is around 20. This is a **reference** figure, not a default rule to set queue capacity = 20: currently running tasks already occupy part of it, and p95/p99 wait times can be significantly higher than the average.

### Choosing `Q` Based on Bursts and SLO Requirements

A controlled starting point:

1. Measure sustainable maximum throughput `μ` under CPU, database, API, and pool limits.
2. Estimate burst rate `λ_burst` and expected burst duration `T`.
3. Backlog capacity needed to absorb a short burst is roughly `max(0, (λ_burst − μ) × T)` if the system starts with an empty queue.
4. Compare that backlog against your memory budget and **maximum wait time**. A large queue may retain work but force tasks to wait too long.
5. Set a backpressure/rejection policy when capacity is exceeded, test under realistic load, and adjust.

You can pick `Q` as just a small multiple of the worker count as a measurement baseline, then tune for bursts and business constraints. **There is no "queue = 10 × threads" ratio that fits every Spring Batch job.**

## 4. Configuring a Bounded Queue with ThreadPoolTaskExecutor

Spring Framework provides `ThreadPoolTaskExecutor`, backed by Java's `ThreadPoolExecutor`. The example below is intended for Spring Batch running local partitioning or tasks on a dedicated pool.

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorConfiguration {

    @Bean
    public ThreadPoolTaskExecutor batchWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-worker-");

        // When all 4 workers are busy and 8 tasks are waiting:
        // reject further submissions so the caller handles it explicitly.
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.initialize();
        return executor;
    }
}
```

This configuration allows at most **4 running tasks + 8 waiting tasks** in the executor; the next task when no intake capacity remains is rejected. Spring may translate the rejection exception into `TaskRejectedException` at the `TaskExecutor` layer, so the caller must handle it according to the actual API contract.

**Why use `corePoolSize == maxPoolSize` in this example?** With `ThreadPoolExecutor` and a positive queue capacity, once core threads are busy, the executor typically **enqueues new tasks first**, scaling threads beyond core only after the queue is full. If you configure `corePoolSize=4`, `maxPoolSize=16`, `queueCapacity=10_000`, the system can build a long queue while most of the max threads have not even been created. A fixed pool makes limits clearer for operators.

Also note:

- `queueCapacity > 0` typically uses a bounded-capacity queue; `queueCapacity = 0` uses direct handoff without storing waiting tasks, suitable for some workloads but prone to rejections under large bursts.
- `queueCapacity` bounds **waiting tasks**, not the total number of items a task/partition reads and holds in RAM.
- Thread pools need proper lifecycle/shutdown handling so jobs do not leak or spawn unbounded threads. Inside a Spring container, this bean's lifecycle is managed.
- Thread count must also account for connection pools, transactions, CPU, I/O, and target system limits.

### Which Policy to Choose When the Queue Is Full?

| Policy | Behavior | Suitable When | Risks |
| --- | --- | --- | --- |
| `AbortPolicy` | Throws an exception rejecting the task | The system must detect overload and let the orchestration layer decide retry/fail | If the caller does not handle it, the job fails; **never swallow the error** |
| `CallerRunsPolicy` | Rejected task runs directly on the calling thread if the executor has not shut down | Slowing down the caller is acceptable and running on the caller thread is semantically valid | Blocks manager/request thread; not guaranteed to accept if executor is shutting down |
| Wait for capacity via semaphore/admission control | Caps in-flight count; caller waits for a slot | Producer is separate from workers and has a timeout/cancel budget | If called from inside the same worker pool or with cyclic dependencies, can deadlock |
| Reject with upstream signal | Return 429/503, pause consumer, retry with backoff | Protocol allows the source to slow down or safely replay | Requires idempotency, retry budget, and not shifting unbounded backlog elsewhere |
| `DiscardPolicy` or `DiscardOldestPolicy` | Silently drops new or oldest task | Almost **never suitable** for batches requiring complete data | Silent loss of items/partitions without the system knowing |

In Spring Batch, a task often represents an entire **chunk or partition with business state**. Losing or swallowing a task is a data-integrity risk, so prefer **failing explicitly, blocking new intake in a controlled manner, or retrying via a reliable mechanism**.

`CallerRunsPolicy` can create natural backpressure because the manager itself has to execute work when the pool is full, but **do not enable it blindly**: test it against transactions, StepScope, lifecycle, wait times, and error paths; tasks may run on a different thread than originally assumed.

## 5. Admission Control: Bounding Both Waiting and Running Tasks

A queue of capacity 8 bounds the executor's waiting slots, but cannot throttle a producer that keeps another 100,000 tasks in a list outside the queue. When burst protection is needed at the task-generation site, a **semaphore** can act as an admission-permit counter covering both queued and running tasks.

Example of a dispatcher for a producer running on a different thread from the worker pool:

```java
import java.util.Objects;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;

public final class BoundedDispatcher {
    private final Executor executor;
    private final Semaphore slots;

    public BoundedDispatcher(Executor executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be > 0");
        }
        this.executor = Objects.requireNonNull(executor);
        this.slots = new Semaphore(maxInFlight, true);
    }

    // Producer waits for an available slot instead of creating unbounded backlog.
    public void submit(Runnable work) throws InterruptedException {
        Objects.requireNonNull(work);
        slots.acquire();

        boolean accepted = false;
        try {
            executor.execute(() -> {
                try {
                    work.run();
                } finally {
                    slots.release();
                }
            });
            accepted = true;
        } finally {
            // Executor rejected: release the slot before propagating the error.
            if (!accepted) {
                slots.release();
            }
        }
    }
}
```

Used with `poolSize=4`, `queueCapacity=8`, and `maxInFlight=12`, this blocks the producer at **4 running + 8 queued**. `Semaphore.acquire()` **blocks** the producer thread; when a worker finishes, `release()` allows a new task to be accepted. This illustrates **synchronous backpressure at the submission boundary**.

Important limitations:

- **Do not call `submit()` from a worker of the same pool** when the worker needs a subtask to complete; if all workers wait for slots, deadlock can occur.
- You must support timeouts/cancellation and interrupt handling per operational requirements; this example uses `acquire()` only to illustrate the cap.
- The physical queue itself must still be bounded. If multiple producers have other paths to submit work to the same executor, the semaphore does not cover those paths.
- A semaphore is not a JobRepository, persists no durable state, and **does not replace** Spring Batch restart/retry.

For a "never wait indefinitely" requirement, replace `acquire()` with `tryAcquire(timeout, unit)` and report overload explicitly. Once a task has been accepted but fails during execution, handle completion/errors separately; the semaphore only guards the execution budget.

## 6. Applying to Spring Batch Local Partitioning

In local partitioning, the manager Step creates a set of `ExecutionContext` entries via a `Partitioner` and dispatches worker Steps to a `TaskExecutor`. Java example in Spring Batch 5.x configuration style:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public Step partitionManagerStep(
        JobRepository jobRepository,
        Step partitionWorkerStep,
        Partitioner workPartitioner,
        ThreadPoolTaskExecutor batchWorkerExecutor) {

    return new StepBuilder("partitionManagerStep", jobRepository)
            .partitioner(partitionWorkerStep.getName(), workPartitioner)
            .step(partitionWorkerStep)
            .gridSize(4)
            .taskExecutor(batchWorkerExecutor)
            .build();
}
```

This configuration assumes `partitionWorkerStep` and `workPartitioner` beans are already defined. The worker Step's reader, processor, and writer must be scoped appropriately for each partition; stateful readers should typically be `@StepScope` beans so each StepExecution gets its own instance and checkpoint.

**Important note about `gridSize`:** this is a hint for the number of partitions passed to the `Partitioner` and orchestration layer, **not a guarantee that outstanding tasks or threads will never exceed 4**. A custom `Partitioner` can return more partitions than `gridSize`. `TaskExecutorPartitionHandler` may submit multiple partitions to the executor; if the number of tasks exceeds active threads plus queue capacity, the rejection policy will trigger. Therefore:

1. Know exactly **how many partitions** the Partitioner produces on each run.
2. Distinguish **logical partition count** from **concurrent worker threads** and **queue capacity**.
3. For large partition counts, design a verified batching/throttled-submission mechanism or an appropriate work-distribution pattern instead of assuming the pool manages infinite partitions on its own.
4. Test a saturated pool once to verify that submission failure fails the manager Step cleanly and restarts safely.

If the `Partitioner` honors `gridSize(4)` by creating 4 partitions, an executor with 4 workers / 8 queue slots easily handles the initial submission. However, 400 partitions with the same configuration will **not automatically** drain across 4 threads without proper orchestration or admission control.

### For Multi-Threaded Steps

A multi-threaded step can submit chunk work concurrently. A bounded executor prevents queued Runnables from growing excessively, but does not replace **thread-safe readers/writers**, state/checkpoint control, per-chunk transactions, and retry correctness. Internal buffering inside readers, drivers, HTTP clients, or writers must also be measured.

In modern Spring Batch versions, step concurrency-limiting APIs may change and some older throttle settings have been deprecated. Always base decisions on the **exact version in use**, TaskExecutor/step configuration, and actual measurements; do not assume `throttleLimit` is sufficient admission control for every architecture.

### For Parallel Steps

Each Step can own its own executor or share one. If they share an 8-thread pool, total concurrency across the Steps is bounded by that pool; if three independent 8-thread pools are used, total concurrency can reach 24 threads competing for the same DB/API. **Resource budgets must be calculated across the whole job**, not per individual Step.

## 7. Remote Partitioning and Remote Chunking: Queues Exist at Multiple Layers

When workers run across multiple JVMs/hosts, bounding a single executor is no longer enough. You need to inspect the entire path:

```mermaid
flowchart LR
    M["Manager / Producer"] --> B["Broker: queue, topic,\nretention/backlog"]
    B --> C["Consumer: prefetch,\nconcurrency"]
    C --> E["Worker executor:\nactive + bounded queue"]
    E --> DB["DB / API"]
    DB --> ACK["Commit results\n& confirm message"]
    ACK -. "ack / credits" .-> B
    B -. "consumer lag / flow control" .-> M
```

Each layer must have independent bounds:

| Layer | Limits Typically Checked | Operational Question |
| --- | --- | --- |
| Manager/producer | Task emission rate, batch submission, uncompleted request count | Does it stop emitting when workers are insufficient? |
| Broker | Backlog, quota, storage, retention, flow control | How long can backlog grow before disk/quota runs out? |
| Consumer | Concurrency, prefetch/max poll, unacked message count | Does each consumer hold too many messages in RAM? |
| Worker JVM | Pool size, bounded queue, heap, GC | Is the executor filling up; how long do tasks wait? |
| Data source/sink | Connection pool, queries/locks, rate limits, timeouts | Does adding workers push load past capacity? |

**Remote partitioning:** the manager dispatches partition metadata to workers, and workers execute the corresponding Step. Limit the number of in-flight partitions at the orchestration/messaging layer and account for disconnected workers, redelivered messages, timeouts, and JobRepository-based retries/restarts.

**Remote chunking:** the manager reads/splits chunks and sends them to workers. If the manager keeps pushing chunks faster than workers process them, broker backlog grows even if each worker pool has a bounded queue. You then need to bound uncompleted chunks, tune consumer prefetch, acknowledgement mechanics, and reader/producer speed. This depends on the messaging framework used; **do not assume** the broker or Spring Batch automatically enforces end-to-end backpressure from the target DB back to the `ItemReader`.

In *at-least-once* message delivery models, the same task can be redelivered after an error. A bounded queue does not create an exactly-once guarantee. Writers still need idempotency/business keys and output reconciliation.

## 8. When to "Wait" vs. When to "Reject"?

The right policy depends on the workload type.

**Internal batch jobs that can wait:** a single producer, durable input data already persisted, no strict request timeout. You can cap in-flight work and block the producer for a monitorable duration, provided no deadlock is possible.

**On-demand API-triggered batches:** if users continuously submit new jobs, an oversized queue creates a long line of "accepted" jobs that haven't started. You can enforce a quota on running/pending jobs, return an overload error with retry guidance, or persist requests in a durable store with explicit status and dispatch according to capacity. Define the acceptance contract before returning success.

**Broker consumers:** bound prefetch/unacked counts, pause/resume, or reduce consumer concurrency when downstream slows down. If you ack before committing work, errors can lose processing; if you do not ack, configure timeouts/retries/dead-letter handling matching business semantics.

**Partition schedulers:** if a task is rejected, the failure must become trackable state via the JobRepository/manager. Do not assume a Runnable rejected by an executor will be cleanly retried by Spring Batch.

In all cases, **never swallow rejection errors, never silently drop tasks, and never return "success" when a durable unit of work has not actually been accepted**.

## 9. Thread Safety, Retry/Restart, and Transaction Boundaries

A bounded queue limits work in memory, but does not manage data correctness. When introducing one to a Spring Batch job, verify:

- **Thread safety:** each worker has properly isolated reader/writer/processor state. Stateful readers typically need separate instances per StepExecution; never share cursors or ExecutionContexts arbitrarily.
- **Transactions:** chunk commits must preserve atomicity within the configured transaction scope. Writer execution time does not always include database commit time or out-of-transaction external I/O.
- **Retry:** a failed chunk may be reprocessed. Submitted task count and committed item count are two different metrics.
- **Restart:** the job must know which partitions/chunks have committed via JobRepository/checkpoints; a Runnable still sitting in an in-memory queue when the JVM stops is **not** proof of completion.
- **Idempotency:** target writes must tolerate retries, message redelivery, and failures occurring after sending a side effect but before writing the checkpoint.
- **Shutdown:** configure shutdown wait times to match chunk/partition durations; once elapsed, the system must terminate cleanly per lifecycle and restart from persisted state.

For example, a partition submitted by the manager but not yet started may remain in a different state from completed partitions; when the JVM crashes, let Spring Batch's recovery mechanics and job configuration handle it based on persisted state. Never treat a queued task as already processed.

## 10. Observing the Actual Bottleneck

Minimum worker-pool metrics:

| Metric | Meaning |
| --- | --- |
| `active_threads` | Number of running workers; whether they saturate over time |
| `pool_size / max_pool_size` | Actual pool size and configured ceiling |
| `queue_size / queue_capacity` | Pending tasks and queue fill percentage |
| `queue_wait_ms` (p50, p95, p99) | Time from acceptance to task start; directly reflects backlog |
| `task_duration_ms` (p50, p95, p99) | Execution duration after a worker starts |
| `rejected_submissions` | Number of tasks rejected due to exhausted intake capacity |
| `completed_tasks_per_second` | Actual worker throughput |
| `retry / rollback / error_count` | Failures that may increase per-task duration |
| `cpu / gc / db_pool_wait / db_locks / api_latency` | Underlying cause slowing down workers |

Several gauges can be read from `ThreadPoolTaskExecutor`:

```java
int active = executor.getActiveCount();
int currentPoolSize = executor.getPoolSize();
int queued = executor.getThreadPoolExecutor().getQueue().size();
int availableQueueSlots =
        executor.getThreadPoolExecutor().getQueue().remainingCapacity();
```

This snippet requires `executor` to be the live `ThreadPoolTaskExecutor` bean instance. You can use Micrometer to export gauges and timers from the executor or Spring Boot Actuator when properly configured; exact metric names depend on version, binders, and naming conventions.

**Don't look at queue size alone:** an empty queue with 100% CPU and slow output may mean the producer was throttled successfully; a full queue with low CPU may mean workers are waiting on the DB or API. Correlate multiple metrics over the same time window.

Alert on **how long** the queue stays full, p95 queue wait, rejection rate, source lag, and resource saturation. A queue briefly hitting 100% for a few milliseconds during a burst does not mean the job is broken; a persistently full queue with sustained rejections requires action.

When metrics carry tags, use low-cardinality labels such as `job_type`, `step`, `worker_pool`, and `status`. Do not put individual item, partition, or JobExecution IDs into every time series; keep high-cardinality details in logs or traces.

## 11. Tuning by Measurement, Not Guesswork

Recommended benchmark workflow:

1. **Lock down the workload:** item/partition count, payload size, processor complexity, current DB volume, and upstream/downstream limits.
2. **Baseline:** start with a small pool and bounded queue; measure wall-clock time, throughput, p95 queue wait, heap/GC, rejected tasks, and errors.
3. **Vary concurrency alone:** increase workers from 2 to 4 to 8 on equivalent data while keeping queue size fixed or controlled; find where throughput stops climbing.
4. **Vary queue size alone:** e.g., `Q=4`, `Q=16`, `Q=64`; observe how burst absorption, p95 wait, memory, and rejections change.
5. **Throttle the source:** if `λ > μ` persists, slow down task generation or increase real processing capacity; do not enlarge the queue to hide congestion.
6. **Test failures:** induce slow DB responses, connection pool exhaustion, task exceptions, and mid-chunk worker shutdowns; verify zero lost/duplicate data after restart.
7. **Evaluate end-to-end:** compare total completion time, valid output record counts, throughput, resource footprint, and recoverability. Choose a configuration stable under production conditions.

### Worked Example

A worker pool has 4 threads, each task taking 0.25 seconds on average, so processing capacity is roughly **16 tasks/second**. A source emits a burst of **24 tasks/second for 10 seconds**.

- Deficit during the burst: `24 − 16 = 8 tasks/second`.
- Expected backlog after 10 seconds without throttling: `8 × 10 = 80 tasks`.
- With `Q=32` starting from an empty queue, the queue is expected to fill in about **4 seconds**.
- Increasing the queue to 80 could absorb this burst under simplified assumptions, but increases wait time and memory; it solves nothing if the burst lasts longer or repeats continuously.

If the SLA cannot tolerate long task waits, slow down the source or increase **actual downstream capacity** before enlarging the queue. If the writer is waiting on database locks, increasing from 4 to 16 threads may backfire; optimize locks/queries and transactions first.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Unbounded queue because "threads are already bounded" | Backlog grows until RAM/GC pressure or unacceptable latency hits | Use a bounded queue and submission throttling |
| Small `corePoolSize`, large `maxPoolSize`, huge queue | Executor queues tasks before expanding the pool | Understand `ThreadPoolExecutor` behavior; benchmark a fixed pool or tune properly |
| Treating `gridSize` as Spring Batch's concurrent task cap | Custom Partitioner can create more tasks and trigger rejections | Control submitted partition count and real executor capacity |
| Enabling `CallerRunsPolicy` without measuring | Manager thread stays blocked; ordering/transaction behavior differs from assumptions | Test execution path, timeouts, and restart behavior |
| Using `DiscardPolicy` to "avoid errors" | Silently drops work, losing data | Never use for required work; surface errors explicitly |
| Bounded JVM queue while broker prefetch is overly large | Many messages still sit in consumer memory | Tune prefetch, acks, concurrency, and end-to-end flow control |
| Queue fills up and only `Q` is increased when DB is saturated | Extends wait times without increasing throughput | Measure DB lock/connection waits; cap concurrency or optimize writes |
| Assuming submitted means committed | Task may still be waiting or fail after acceptance | Track durable Step/Job state and enforce idempotency |
| Not measuring queue wait and rejections | Hard to distinguish waiting delays from processing delays | Add meters for waiting, running, and outcomes |
| Blocking admission from inside the worker pool itself | Can deadlock when workers wait for subtask slots | Place admission at a producer outside the pool or use an explicit scheduler |

## 13. Implementation Checklist

Before applying a bounded queue to a large workload, confirm:

- [ ] Clearly defined whether **one task** is a chunk, partition, or another unit; the unit is consistent across all measurements.
- [ ] Worker count (`C`) and queue capacity (`Q`) are bounded; heap is estimated for both tasks and the items/chunks inside them.
- [ ] Every task-generation path goes through admission control or respects downstream intake limits.
- [ ] Overload behavior is defined: bounded wait, upstream signal, or recoverable failure.
- [ ] Silent discard is never used for mandatory data.
- [ ] Measured queue wait, running time, throughput, rejections, CPU, DB wait, and job status.
- [ ] Readers/writers, checkpoints, and transactions are safe for multi-worker execution.
- [ ] Retry/restart tested when the pool is full or the JVM stops mid-chunk/mid-partition.
- [ ] Business outputs reconciled for counts, uniqueness, and data correctness.
- [ ] Configuration benchmarked under realistic load without exceeding DB/API/broker limits.

## 14. Self-Check Questions and Exercises

1. Why can 8 workers paired with an unbounded queue still cause a batch job to run out of memory?
2. A pool has `corePoolSize=4`, `maxPoolSize=12`, and `queueCapacity=10_000`. Why might the executor stay running around 4 threads even when the queue grows very long?
3. A pool processes 30 tasks/second while the source emits 45 tasks/second for 8 seconds. Roughly how many tasks does the backlog grow by? With a queue of 60, when must backpressure signals be emitted?
4. Compare `AbortPolicy` and `CallerRunsPolicy` for the manager thread in local partitioning. Which case requires special testing?
5. A consumer has a bounded worker queue yet prefetches 10,000 messages from the broker. Why does the system still risk holding a large backlog in RAM?
6. A worker pushes data to an API that times out after succeeding. Which mechanisms protect correctness when the chunk is retried and the message is redelivered?
7. When the queue is empty yet the batch job is still slow, which metrics will you collect to distinguish CPU saturation, database locks, and a throttled producer?

**Key takeaway:** A bounded queue is **a finite-capacity work-intake boundary**. It enables backpressure when paired with a controlled waiting, throttling, or rejection policy. Size it based on throughput, bursts, latency, and real resources; preserve retry/restart, thread safety, and correctness when scaling Spring Batch.
