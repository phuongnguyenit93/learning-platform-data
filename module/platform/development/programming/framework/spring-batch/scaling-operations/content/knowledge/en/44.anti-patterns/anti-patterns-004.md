# Anti-pattern: Using an Unbounded Queue When Scaling Spring Batch

## 1. Why Is an Unbounded Queue an Anti-pattern?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data using **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed processing while guaranteeing thread safety, retry/restart reliability, and resource-aware operations. A common mistake is setting an **extremely large or effectively unbounded queue capacity** so the system keeps accepting tasks, hoping that avoiding rejections will make batch jobs finish faster.

An **unbounded queue** is a queue that allows enqueuing work without a practical limit before exhausting memory, storage, service quotas, or processing capacity. In Java, a queue may technically have a huge element cap, yet with finite heap it still behaves like an unbounded queue: the producer keeps adding tasks while the consumer falls behind.

The core problem: **a queue holds unprocessed work; a queue does not create new processing capacity**. When the submission rate persistently exceeds the completion rate, backlog grows. Eventually, operators hit OOMs, long GC pauses, timeouts, missed job deadlines, or end up processing stale work.

After this lesson, you will be able to:

- Identify effectively unbounded queues in `ThreadPoolTaskExecutor`, message brokers, and batch pipelines.
- Explain the **core threads → queue → max threads → rejection** order and why `maxPoolSize` never takes effect when the queue is too large.
- Measure backlog, queue wait, throughput, heap, JDBC contention, and drain time after load subsides.
- Design **bounded queues**, backpressure, concurrency limits, and overload policies suited to each architecture.
- Test data correctness and restartability when queues fill up, workers fail, or processes stop abruptly.

> **Terminology:** This lesson calls a queue *unbounded* when it can grow beyond the system's resource and latency budget, even if the data structure has a theoretical limit like `Integer.MAX_VALUE`. This is an anti-pattern about **load control**, not merely a single parameter value.

## 2. Distinguishing Queue Depth From Concurrency, Chunks, and Partitions

You cannot pick a queue capacity without knowing what the queue is counting.

| Concept | What Does It Count? | Operational Meaning |
|---|---|---|
| **Active threads** | Tasks currently executing on workers | Actual concurrent execution at the executor |
| **Executor queue depth** | Submitted `Runnable`/tasks not yet running | In-process backlog |
| **Queue capacity** | Tasks allowed to **wait**, excluding running tasks | Executor buffer limit |
| **Chunk size** | Target items processed per chunk/transaction | Commit, memory, and rollback scope |
| **Grid size** | Number of partitions split | How work is divided, not necessarily concurrent workers |
| **Broker queue depth / consumer lag** | Unconsumed/unacked messages or cursor lag, depending on broker | Durable/distributed backlog outside the process |
| **JDBC pool size** | Maximum connections the datasource grants the app | DB resource limit, independent of executor queues |

For example, **`queueCapacity = 1,000`** in `ThreadPoolTaskExecutor` does not mean 1,000 items are being processed, nor 1,000 threads. If each task represents a chunk, the corresponding item count also depends on when items are read and what data the task retains. A `Runnable` can be tiny or retain a large object graph.

## 3. How a Large Queue Masks `maxPoolSize`

Spring Framework's `ThreadPoolTaskExecutor` is typically backed by Java's **ThreadPoolExecutor**. With a `LinkedBlockingQueue` of positive capacity, the task submission sequence works roughly as follows:

1. If fewer than **corePoolSize** workers exist, spawn a worker to run the task.
2. Once core workers are full, try **placing the task into the queue**.
3. Only when the queue cannot accept the task, try growing workers up to **maxPoolSize**.
4. If both queue and pool are full, invoke the **RejectedExecutionHandler**.

~~~mermaid
flowchart TD
    A[New task] --> B{Workers < core?}
    B -->|Yes| C[Run on new core worker]
    B -->|No| D{Queue has space?}
    D -->|Yes| E[Task waits in queue]
    D -->|No| F{Workers < max?}
    F -->|Yes| G[Add worker]
    F -->|No| H[Overload / rejection policy]
~~~

**Consequence:** configuring `corePoolSize = 4`, `maxPoolSize = 32`, `queueCapacity = Integer.MAX_VALUE` may keep running with roughly **4 workers** while the queue still has room, even if CPU is idle and thousands of tasks are queued. Never look at `maxPoolSize = 32` and assume the batch runs 32 chunks concurrently.

In **ThreadPoolTaskExecutor**, the default `queueCapacity` across many Spring Framework versions is **`Integer.MAX_VALUE`**, which effectively acts as an unbounded queue. Always check the effective bean configuration and library version, since an application may use a different executor or apply throttling above task submission.

With `queueCapacity = 0`, the executor uses a direct handoff like **SynchronousQueue**, holding zero waiting tasks so the pool can scale to `maxPoolSize` sooner. That is also **not** a universal default: bursty submissions can hit `maxPoolSize` and trigger rejections very quickly.

### Concrete Example

An executor has `core = 4`, `max = 8`, and `queue = 16`. If 25 tasks arrive faster than they complete, theoretically the first 4 run on core workers, the next 16 wait in the queue, the next 4 grow the pool to 8, and the last task triggers the rejection policy. If the queue were changed to one million instead, the executor could stay at 4 workers for a long time while tasks pile up in the queue.

This is the mental model for `ThreadPoolExecutor` behavior; Spring Batch also has step/chunk coordination and framework-level concurrency throttling depending on the version and actual `TaskExecutor`. **Measure active workers and queued tasks on the exact executor in use**, rather than just reading a single config property.

## 4. When Backlog Grows: Math and Real-World Consequences

Let:

- **λ**: tasks submitted per second.
- **μ**: tasks sustainably completed by the executor per second.
- **Q(t)**: waiting tasks at time `t`.

If over a sustained interval **λ exceeds μ** without blocking the producer, backlog grows roughly as:

~~~text
Q(t + Δt) ≈ Q(t) + (λ - μ) × Δt
~~~

Suppose the manager submits **120 tasks/s** while workers only finish **90 tasks/s**. After 3 minutes, backlog grows by roughly **(120 - 90) × 180 = 5,400 tasks**. If each waiting task retains an average of 12 KiB of objects, just the live references and objects take around **63 MiB**, not counting queue nodes, intermediate objects, GC pressure, item buffers, logs, and business state.

In practice, retained memory per task varies widely. One task holds only a small callback; another retains an item list, request DTOs, byte arrays, or references to a large object graph. Use **heap dumps/JFR/GC metrics and retained heap** to measure rather than treating the multiplication example as an exact RAM forecast.

Once load returns to normal, the queue drains only when the consumer runs **faster** than incoming work:

~~~text
Drain time ≈ current backlog / (μ - λ_post_burst)
Condition: μ > λ_post_burst, relatively steady throughput
~~~

For example, if 900 tasks remain in backlog, processing capacity is 100 tasks/s, and the post-burst producer still submits 70 tasks/s, draining takes roughly **30 seconds** in this simplified model. If the producer continues at 110 tasks/s, the backlog will **never drain on its own**.

### Little's Law and "Hidden Latency"

In steady state, Little's Law gives the relation:

~~~text
Lq = λ_effective × Wq

Lq: average waiting tasks
λ_effective: task throughput through the queue in steady state
Wq: average wait time before a task starts executing
~~~

An average queue depth of 2,000 tasks at an effective throughput of 100 tasks/s corresponds to roughly **20 seconds of average wait time**, even if executing a single task takes only a few hundred milliseconds. When a job has a strict SLA before reporting hours, this wait time matters greatly.

**A queue does not eliminate overload:** it trades immediate rejection for latency, wasted RAM/disk, and the risk of failing much later.

## 5. Typical Consequences of an "Unbounded" Queue

| Consequence | Causal Chain | What Is Typically Observed |
|---|---|---|
| **OutOfMemoryError** | Queued tasks/objects grow with backlog | Post-GC heap usage rises, frequent GC, OOM or container `OOMKilled` |
| **Unbounded latency** | Tasks wait too long while producer assumes submission succeeded | p95/p99 queue wait spikes, job misses deadline |
| **`maxPoolSize` unused** | `LinkedBlockingQueue` absorbs tasks before scaling beyond core | Long queue, active threads stuck near core |
| **Stale work** | Tasks run after data, versions, or business conditions changed | Late results, must re-check validity and business cutoffs |
| **Slow shutdown** | Thousands of tasks waiting to drain during deploy/stop | Prolonged shutdown, long recovery time |
| **In-memory task loss** | Process crashes; executor queue is not durable | Queue lost; must rely on `JobRepository`/checkpoints/re-delivery |
| **Downstream stampede** | Backlog flushes all at once when DB/API recovers | JDBC pending connections, rate limits, retries, DB locks spike |
| **Masks operational errors** | Producer gets no saturation signal and keeps pumping work | High accepted input rate while completion rate stays flat |

Saying "an unbounded queue always causes a memory leak" is imprecise: backlog may simply be **accumulation from sustained load above capacity**, distinct from a leak where objects are never freed even after work finishes. Still, retained-heap symptoms can look similar; measure both **queue depth and task completion rate**.

## 6. Pinpointing Where the Queue Causes Harm

### 6.1. Multi-Threaded Step

In a multi-threaded step, a `TaskExecutor` accepts chunk processing tasks. If its queue is unbounded, submitting work faster than it completes can build an internal backlog. Actual submission rates and waiting tasks depend on the `Step` mechanics of your Spring Batch version.

What to measure: active pool threads, queued tasks, chunk duration, item throughput, read/write/commit/rollback counts, heap, and JDBC connection wait time.

### 6.2. Parallel Steps

A `Flow` can run multiple steps in parallel. Flow/step coordination executors and step-level executors can **coexist**. When multiple pools exist, the combined retained task memory, concurrent workers, and DB connections across **all pools** represent the real load.

Do not use large queues to compensate for launching too many concurrent jobs or flows. Enforce admission control at the scheduler/launcher and budget capacity per job.

### 6.3. Local Partitioning

The manager creates multiple `StepExecution` instances for partitions and dispatches them to `TaskExecutorPartitionHandler`. **`gridSize`** defines how work is split, not necessarily how many partitions run simultaneously. A long queue leaves partitions waiting; if the manager or process crashes, restarts must still rely on persisted metadata and committed state, not on an intact executor queue.

In particular, a partition covering an overly wide data range causes **skew**: one worker runs for a long time while others sit idle, keeping total job runtime poor. Increasing queue capacity cannot fix data skew or partition sizing.

### 6.4. Remote Partitioning and Remote Chunking

In RabbitMQ/Kafka/JMS topologies, **multiple queue layers** can exist: manager executor, request broker, consumer prefetch/in-flight buffers, worker executor, and reply channel. Bounding one queue **does not automatically** bound the others.

| Layer | What Is Being Bounded? | How to Control It |
|---|---|---|
| Manager/Scheduler | Number of jobs or partitions created/submitted | Admission limit, prevent duplicate launches, per-job quotas |
| Request broker | Number of messages/backlog stored and routed | Quotas, max length/retention, TTL, controlled overflow handling per broker |
| Consumer | Received but unacked messages | Prefetch, consumer concurrency, ack policy |
| Worker executor | Running and queued tasks | Core/max, bounded queue, rejection/backpressure |
| DB/API | Truly concurrent transactions and requests | Pools, rate limits, timeouts, backoff, DB tuning |

Kafka typically manages backlog on logs and consumer lag per partition/offset; RabbitMQ tracks queue depth and unacked messages. Never equate semantics across brokers, especially **message retention and delivery guarantees**.

In **remote chunking**, request messages can carry business items. Broker retention and logs may store sensitive data; quotas/TTL/DLQ must align with data protection policies. In **remote partitioning**, requests mostly coordinate `StepExecution`s, yet backlog still affects deadlines and recovery.

## 7. Anti-pattern in Code and Configuration

Here is an example **you should not ship directly to production** if you expect the system to self-limit:

~~~java
@Bean
ThreadPoolTaskExecutor unsafeExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(Integer.MAX_VALUE);
    executor.setThreadNamePrefix("batch-unsafe-");
    return executor;
}
~~~

Problems with this configuration:

1. The pool may stay stuck near four core threads because the massive queue almost never fills up to trigger scaling toward 32 workers.
2. Accepted backlog has no meaningful bound on wait time or RAM.
3. No clear overload behavior is defined at a resource-safe threshold, turning overload into GC/OOM issues or missed deadlines.
4. The configuration provides no evidence that the downstream database/API could handle higher concurrency even if the queue were later tightened.

**Using `LinkedBlockingQueue` is not inherently wrong.** The issue is **an unbudgeted, unobserved capacity**; a finite queue with monitoring and a sound overload policy is a standard engineering tool.

## 8. Replacing With a Bounded Queue and Overload Policy

A practical choice is setting a **bounded** queue, sizing threads based on CPU/JDBC capacity, and picking a full-queue policy. Example for **Spring Batch 5.x** and corresponding Spring Framework:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class BoundedBatchExecutorConfig {

    @Bean("boundedBatchExecutor")
    ThreadPoolTaskExecutor boundedBatchExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
        return executor;
    }

    @Bean
    Step importStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<String> threadSafeReader,
            ItemProcessor<String, String> processor,
            ItemWriter<String> threadSafeWriter,
            @Qualifier("boundedBatchExecutor")
            ThreadPoolTaskExecutor executor) {
        return new StepBuilder("importStep", jobRepository)
            .<String, String>chunk(200, transactionManager)
            .reader(threadSafeReader)
            .processor(processor)
            .writer(threadSafeWriter)
            .taskExecutor(executor)
            .build();
    }
}
~~~

The numbers **4/8/16/200** are only initial experimental values, **not recommended defaults for every workload**. Before applying:

- Readers and writers must be thread-safe when one `StepExecution` is handled by multiple threads; do not assume **`@StepScope`** automatically creates per-thread readers.
- `JobRepository`, datasource, DB, and APIs must sustain the actual concurrent transactions/requests.
- Some Spring Batch generations throttle concurrency at the `Step` level outside the executor. Check your version's API and **measure** real active workers.
- In Java, `CallerRunsPolicy` makes the **submitting thread run the task itself** when the pool/queue is full and the executor has not shut down, slowing down the producer. Verify its semantics with Step/chunk scheduling, transactions, and shutdown on your exact version.

If you pick **AbortPolicy**, overload raises a rejection exception, which in a Spring Batch `Step` can cause `FAILED`. Choose it only when the system has proper error handling, alerting, and retry/restart mechanics; **never** swallow exceptions or silently drop tasks just to keep a job status `COMPLETED`.

## 9. A Bounded Queue Does Not Replace Admission Control

Even with a bounded worker executor queue, the system can still overload if the scheduler keeps spawning jobs or a broker accumulates messages without limit.

Control layers must work together:

| Layer | Decision Required | Example Policy |
|---|---|---|
| **Job admission** | May another job of this type start? | Limit active jobs per tenant/workload, prevent duplicate `JobInstance` |
| **Partition scheduling** | How many partitions are active? | Cap concurrent `StepExecution`s based on DB/CPU |
| **Executor** | How many tasks wait before backpressure? | Monitored bounded queue and overload policy |
| **Broker** | What is the max stored backlog? | Retention/quota/max-length and tested overflow path |
| **Consumer** | How many in-flight messages? | Appropriate prefetch and ack policy |
| **Downstream** | How many transactions/requests run concurrently? | JDBC pool, API rate limiter, timeouts, backoff |

A message broker may block publishing, return an error, drop messages, route to a DLQ, or apply another overflow behavior when full. **Never set a limit and assume zero data loss by default**. For batches requiring accuracy, explicitly test overflow mechanics, publisher confirms, retries, deduplication, and replay. Know exactly which tasks Spring Batch has recorded in `JobRepository` and which exist only at the broker layer.

### Why `CallerRuns` Is Insufficient in Distributed Models

`CallerRuns` slows down **one local producer thread** when one executor fills up. Another manager replica, another scheduler, or another broker consumer can still inject work. Across multiple JVMs/replicas, you need workload-wide admission control or observable distributed quotas rather than trusting a local queue to protect the cluster.

## 10. Sizing Capacity From Bursts and Wait Budgets

There is no single formula for all workloads. You can pick a test range using two complementary perspectives.

**Burst buffer:** if the producer temporarily spikes to `λ_burst` tasks/s while workers sustain `μ` tasks/s for duration `T`, backlog can grow by:

~~~text
Q_burst ≈ max(0, (λ_burst - μ) × T)
~~~

**Wait-time budget:** in a stable system with effective throughput `λ_effective`, Little's Law suggests:

~~~text
Q_wait_budget ≈ λ_effective × Wq_max
~~~

Both estimates expose conflicts: if an expected burst needs a 1,000-task buffer, yet the SLA only permits waiting a few seconds, **you cannot satisfy both using a queue alone**. You must throttle the producer, add real processing capacity, or renegotiate the SLO. Do not treat `Q_wait_budget` as a hard p99 guarantee; variable task durations, skew, and queueing can push tail latency higher.

Next, measure **retained heap per queued task** and set a memory budget:

~~~text
Q_memory_budget ≈ RAM budgeted for queue / average retained bytes per task
~~~

Reserve RAM for the JVM baseline, active chunks, JDBC buffers, caches, GC, and other jobs. If one host runs multiple executors, sum the retained bytes across **all queues**.

Finally, choose a trial capacity that **stays within both the memory and wait-time budgets**, backed by explicit guardrails and an overload policy. The right value might be 0, 8, 16, 64, or another workload-specific number; there is no reason to use `Integer.MAX_VALUE` just to avoid sizing it.

## 11. Observing to Catch Unbounded Queue Growth

Plot these metrics on the same timeline:

| Group | Metrics | What You Want to Know |
|---|---|---|
| Executor | `activeCount`, `poolSize`, `maxPoolSize` | Are multiple workers actually running? |
| Queue | `depth`, `capacity`, `remainingCapacity` | Is backlog climbing steadily, hitting limits, or draining? |
| Latency | submit-to-start p50/p95/p99, task execution duration | Is delay from waiting or from execution? |
| Batch | `readCount`, `writeCount`, `commitCount`, `rollbackCount`, skip/filter counts | Is business execution completing accurately? |
| Runtime | heap used/old-gen, GC pauses, CPU, thread count | Is the queue retaining objects or are workers CPU-starved? |
| Data/backend | JDBC active/pending, DB locks/IO, API 429/5xx | Is the bottleneck downstream? |
| Remote | broker queue depth, consumer lag, unacked/prefetch, DLQ | Is the broker accumulating work or are workers slow? |
| Reliability | retry count, restart count, rejected tasks, lost/duplicate records | Is overload corrupting data? |

With a Spring-initialized `ThreadPoolTaskExecutor`, you can read a runtime snapshot:

~~~java
ThreadPoolExecutor pool = batchExecutor.getThreadPoolExecutor();
int running = pool.getActiveCount();
int waiting = pool.getQueue().size();
int availableQueueSlots = pool.getQueue().remainingCapacity();
long finishedTasks = pool.getCompletedTaskCount();
~~~

This is **observation** code, assuming `batchExecutor` is an active `ThreadPoolTaskExecutor` bean. To capture **queue wait duration** or tasks executed via `CallerRuns`, you usually need instrumentation around task submission/execution. `completedTaskCount` does not equate to committed chunks or successfully written items.

Diagnostic patterns:

1. **Queue grows, active ≈ core, CPU idle:** check queue-before-max rules, Step throttling, and producer scheduling; raising `maxPoolSize` alone may have zero effect.
2. **Queue grows, active ≈ max, high JDBC pending:** downstream may be saturated; enlarging pools/queues should not be your first reaction.
3. **Queue grows and post-GC heap rises:** estimate retained bytes, distinguish legitimate backlog from object leaks, and trigger guardrails.
4. **Queue is 0 yet throughput is low:** not enough work is being submitted, reader/DB is stalled, or producer is blocked; a small queue is not necessarily a bug.
5. **Queue spikes briefly then drains quickly:** this can be a normal burst if queue wait, RAM, and deadlines stay within budget.

## 12. Illustrative Results Table: Bigger Queues Are Not Faster

Suppose a job imports the same dataset with chunk size 200, executor core 4/max 8, and a constant JDBC pool. The numbers below are **hypothetical for learning purposes**, not an official Spring Batch benchmark:

| Queue Capacity | Throughput (items/s) | p95 Queue Wait | Peak Queue Depth | Post-GC Heap | Overload Signaled |
|---:|---:|---:|---:|---:|---|
| 0 | 3,150 | 4 ms | 0 | 420 MiB | Multiple times during bursts |
| 8 | 3,680 | 70 ms | 8 | 445 MiB | A few times |
| 16 | 3,730 | 130 ms | 16 | 470 MiB | Very rarely |
| 64 | 3,540 | 650 ms | 64 | 570 MiB | None |
| Very large | 3,100 | 4,800 ms | 3,200 | 1,450 MiB | No clear overload signal |

Do not conclude `queue = 16` is optimal without defined SLO targets and repeated trials. Still, the table shows that a **very large** queue can log fewer rejections while throughput, latency, and heap are all worse.

If fewer tasks are rejected while p99 wait climbs to minutes and the batch misses its deadline, "zero rejections" is **not** a measure of success.

## 13. Testing the Anti-pattern and Alternatives

### 13.1. Preparation

Run on an isolated staging/test cluster with a fixed production-representative dataset and output reconciliation. Record JDK, Spring Batch version, replica count, CPU/RAM quotas, chunk size, pools, grid size, broker, DB, and runtime. Ensure tests do not disrupt other services sharing the database or broker.

### 13.2. Test Matrix

| Phase | Action | What to Observe |
|---|---|---|
| Baseline | Steady load below system capacity | Throughput, queue wait, heap, active workers |
| Ramp | Increase submission rate or job/partition count | Point where queue begins sustained growth |
| Spike | Send short burst then drop load | Peak queue depth and drain duration |
| Soak | Sustain high valid load across multiple cycles | Post-GC heap, queue drift, connection leaks |
| Downstream slowdown | Deliberately slow test DB/API with timeouts | How queue grows and whether backpressure engages |
| Overload | Push load past limits within guardrails | Clear rejections/failures, bounded timeouts and retries |
| Recovery | Restore downstream, restart failed job | Reconcile output, queue returns to baseline |

**Vary only queue capacity in a single test series**, holding core/max, dataset, CPU, and DB quotas fixed. Run separate series later to vary max workers, chunk size, or JDBC pool. Changing everything at once makes root-cause analysis impossible.

**Guardrails:** abort tests automatically if heap/GC crosses safety thresholds, DB/pool pending stalls persist, queue grows uncontrollably, or errors impact other users. Set max duration, retry caps, input caps, and a rollback plan; never intentionally OOM production just to prove an anti-pattern.

### 13.3. PASS/FAIL Criteria

Example criteria for a test environment with clear SLOs:

- At target load, throughput and completion time meet the deadline.
- p95/p99 queue wait stays within chosen limits and backlog drains before the cutoff.
- Zero OOMs, long GC stalls, or monotonically growing retained heap.
- Under overload, the system **responds per the expected policy** instead of silently dropping items or causing retry storms.
- Under controlled worker/broker/DB failures, restarts process the exact `JobInstance` and reconciliation shows no lost or duplicate data.

In stress tests intentionally exceeding capacity, **controlled rejections per policy can be a passing result**; the goal is proving overload is bounded, observable, and recoverable.

## 14. Retries, Restarts, and Correctness When the Queue Is Full

A bounded queue can cause task submissions to slow down or be rejected. Treat this as a **valid operational state**, not an exception to swallow.

- **Classified retries:** retry only transient errors with backoff/jitter and max attempts to avoid piling extra load onto an already saturated DB/broker.
- **`JobRepository`:** use persisted metadata to determine which executions/partitions were recorded; an in-RAM queue is **not** the source of truth for progress.
- **Restart the right `JobInstance`:** never invent new `JobParameters` just to bypass `JobExecutionAlreadyRunning` or `FAILED`; inspect persisted status, checkpoints, and whether old workers are still alive.
- **Idempotent writers:** when messages/chunks are redelivered or partitions re-run after failure, prevent duplicate side effects. Use business keys, `UPSERT`, or deduplication suited to your system.
- **Broker confirmation:** invoking publish in application code does not guarantee durable storage by the broker. Check transport-level confirms/acks/replies, and handle the race where business DB commits before a reply is lost.
- **Shutdown/drain:** before rolling deployments, measure in-flight work and queue backlog; avoid killing workers en masse without a replay/restart plan. With an in-RAM queue, queued tasks vanish when the JVM dies.

**Especially dangerous:** automatic **`DiscardPolicy`/`DiscardOldestPolicy`** can silently drop tasks. In a batch job requiring correctness, they should only ever be considered if the application has airtight compensation and verification semantics; by default, never use them to mask overload.

## 15. Common Wrong Fixes

| Wrong Fix | Why It Misses the Root Cause | Replace With |
|---|---|---|
| Raise queue from 1,000 to 100,000 | Only permits a larger backlog, raising latency and memory | Compute backlog budget, throttle producer |
| Raise `maxPoolSize` while keeping a huge queue | Workers may still stay stuck near core | Measure real pool/queue and test a bounded queue |
| Keep adding workers when DB is locked or pool exhausted | Creates more waiting transactions and retries | Reduce concurrency, measure DB locks/acquisition time |
| Set `queue = 0` with no overload handling | Easily triggers heavy rejections on bursts | Choose policy, admission limit, and test |
| Swallow `RejectedExecutionException` | Risks losing work while the job reports success | Fail visibly in a controlled way, define retry/restart owner |
| Use `DiscardPolicy` to keep the system "quiet" | Can drop unreconciled tasks | Preserve data integrity and alert on overload |
| Measure only `COMPLETED` job count | Hides growing queue wait, GC, and backlog | Track throughput, p95/p99, depth, heap, and retries |
| Treat a broker queue as infinite storage | Fills disk/quotas, long retention, messy replays | Retention/overflow policies, DLQ, and backpressure |
| Equate executor queue slots with items in a chunk | Misjudges RAM and concurrency | Measure retained bytes and actual submissions/chunks |

## 16. Practice Exercise

**Scenario:** A 5-million-record import system has a manager and 10 workers. An executor on the manager sets `corePoolSize = 4`, `maxPoolSize = 24`, `queueCapacity = Integer.MAX_VALUE`. During batch hours, the dashboard shows a queue depth of 9,000 tasks, active threads stuck around 4, steadily rising heap, and some spare database headroom.

Complete the following:

1. Explain why the executor has not scaled to `maxPoolSize` despite the long queue. Verify the hypothesis using runtime metrics and Spring Batch's coordination behavior.
2. Compute backlog growth if the producer submits 180 tasks/s and consumers finish 120 tasks/s for 2 minutes.
3. If after the burst the producer drops to 90 tasks/s while consumers stay at 120 tasks/s, estimate the time to drain the accumulated backlog.
4. Propose a test matrix with `queueCapacity = 0, 8, 16, 64` plus a larger control setting while keeping worker count and downstream quotas constant.
5. List the metrics and safety guardrails required before running the experiment. Explain how to distinguish retained heap from queued tasks versus a memory leak in the reader/writer.
6. Design an overload policy across manager/worker and broker specifying who retries, how zero task/job loss is guaranteed, and retry limits.
7. Simulate a worker crashing after business data commits but before the manager receives the reply; describe how to reconcile and restart without duplicate writes.

**Calculation hint:** backlog grows by 60 × 120 = **7,200 tasks**. When the producer drops to 90 while consumers still complete 120 tasks/s, draining just those 7,200 newly accumulated tasks takes roughly **240 seconds** at a net drain rate of 30 tasks/s, assuming assumptions hold.

### Self-Check Questions

- Why is a queue with capacity `Integer.MAX_VALUE` still not infinite memory?
- When can a finite queue perform better than adding more workers?
- Why do p99 queue wait and drain time matter for batch SLAs?
- If JDBC pending connections rise alongside queue depth, which metrics should you inspect before increasing queue capacity?
- Does `CallerRunsPolicy` replace system-wide admission control?
- What happens to queued `Runnable`s when a process crashes? Why do checkpoints and idempotency determine recoverability?

## 17. Pre-Deployment Checklist for New Configurations

- [ ] Identify the **exact executor** and broker/consumer queues used by the job.
- [ ] Measure active workers, queue depth, queue wait, task completions, heap/GC, and JDBC pending on the same timeline.
- [ ] Prove steady-state arrival rate `λ` is below capacity `μ` at the target concurrency level.
- [ ] Size queue capacity according to **burst, wait-time, and RAM** budgets.
- [ ] Define a clear overload policy; test rejection/`CallerRuns`, timeouts, shutdown, and bounded retries.
- [ ] Never use discard policies that drop tasks or audit trails.
- [ ] Verify thread safety of readers/writers, checkpoints, and actual concurrency limits.
- [ ] For distributed setups, configure producer admission, broker quota/retention, consumer prefetch, and worker concurrency.
- [ ] Run spike, soak, downstream-slowdown, and recovery tests under representative load.
- [ ] Ensure `JobRepository`, message ack/reply, and writer idempotency guarantee accurate restarts and reconciliation.
- [ ] Set alerts on sustained queue depth growth, queue wait exceeding SLO, rising heap, JDBC timeouts, and broker DLQ growth.

## 18. Key Takeaways

**Using an unbounded queue is an anti-pattern because it lets the system accept work beyond its processing capacity and resource budget.** With `ThreadPoolTaskExecutor`, an oversized queue can also leave `maxPoolSize` unused for long stretches. The right solution is to **measure submission/completion rates, set a bounded queue aligned with burst and latency budgets, control concurrency across the full pipeline, and design observable backpressure**. In Spring Batch, every overload decision must work together with `JobRepository`, checkpoints, retry/restart semantics, and idempotency so high speed never comes at the cost of corrupted data or lost work.
