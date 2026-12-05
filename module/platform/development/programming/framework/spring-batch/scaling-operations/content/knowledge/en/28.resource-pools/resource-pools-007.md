# Executor Queue Capacity in Spring Batch Scaling

## 1. Why Can an Executor Queue Slow Down or Overload a Batch?

A Spring Batch job processes millions of records and is designed to run in parallel. Operations raises `maxPoolSize` from 8 to 32, yet throughput barely moves while chunk wait times steadily climb. A very common hypothesis: **the executor has an overly large queue**, causing new tasks to be queued instead of triggering additional threads.

The opposite extreme is equally dangerous. If the queue is too small while task arrival exceeds processing rate, the executor starts **rejecting tasks**. In batch workloads, a rejection can fail the partition manager or step, prolong recovery, and if application code resends tasks uncontrollably, cause duplicate business effects.

**Executor queue capacity** is the number of tasks **allowed to wait inside the internal queue** of a thread pool, **excluding tasks currently executing**. It is both a resource bound and a **backpressure** decision: when downstream falls behind, how much extra work will the system accept into waiting state before pushing pressure back onto the sender?

This lesson belongs to the **Resource pool** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module goal is to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and suitable distributed processing models; measure bottlenecks, preserve thread safety, support retry/restart, operate jobs, and choose architectures based on real resources. Queue capacity directly impacts **throughput, latency, memory, connection pools, fairness, and failure behavior** across all of those models.

After this lesson, you will be able to:

1. Distinguish `corePoolSize`, `maxPoolSize`, `queueCapacity`, `activeCount`, `queueSize`, and rejection.
2. Explain accurately how `ThreadPoolTaskExecutor` selects `LinkedBlockingQueue` vs. `SynchronousQueue`.
3. Predict when a pool creates new threads, when it queues tasks, and when it rejects work.
4. Configure a dedicated executor for Spring Batch 5.2 and coordinate it with `gridSize`, JDBC connection pools, and downstream capacity.
5. Size queue capacity to absorb bursts without masking sustained bottlenecks.
6. Test overload, restarts, worker loss, and monitor the required metrics before raising concurrency.

> **Version scope:** primary examples use **Spring Framework 6.x**, **Spring Batch 5.2.x**, **Spring Boot 3.x**, and Java 17+. `ThreadPoolTaskExecutor` is a classic thread-pool executor. `SimpleAsyncTaskExecutor`/virtual threads and other custom executors have different semantics; do not blindly apply the queuing rules below to every `TaskExecutor` implementation.

## 2. Model: Running Tasks, Waiting Tasks, Rejected Tasks

Consider an executor continuously receiving `Runnable` tasks. At any point in time:

\[
N_{\mathrm{submitted}} =
N_{\mathrm{completed}} +
N_{\mathrm{running}} +
N_{\mathrm{queued}} +
N_{\mathrm{rejected}} +
N_{\mathrm{other}}
\]

This is an **accounting model**; `N_other` represents tasks canceled, transitioning states, or imprecisely observed due to races. Runtime metrics do not necessarily provide a single atomic snapshot of this identity.

For `ThreadPoolTaskExecutor` backed by `ThreadPoolExecutor`:

- **Running tasks:** currently occupying worker threads, effectively capped by `maxPoolSize`.
- **Queued tasks:** accepted but not yet picked up by a thread; capped by `queueCapacity` when using a bounded queue.
- **Rejected submissions:** at submission time, neither pool nor queue can accept another task, or the executor is shutting down. Reaction is governed by `RejectedExecutionHandler`.

### 2.1. Flow of a Task

```mermaid
flowchart TD
    A["Producer submits task"] --> B{"Pool running?"}
    B -->|"No"| R["Reject / rejection handler"]
    B -->|"Yes"| C{"Worker count < corePoolSize?"}
    C -->|"Yes"| D["Create new worker, run task"]
    C -->|"No"| E{"Can queue accept more?"}
    E -->|"Yes"| Q["Enqueue, wait for worker"]
    E -->|"No"| F{"Worker count < maxPoolSize?"}
    F -->|"Yes"| D
    F -->|"No"| R
    Q --> G["Idle worker takes task"]
    G --> H["Execute / complete"]
    D --> H
```

This flowchart depicts **standard `ThreadPoolExecutor.execute` rules**, omitting certain race, shutdown, and worker-replacement edge cases:

1. If current workers are below `corePoolSize`, the executor prioritizes creating a new worker.
2. Once core is reached, it **prefers placing tasks into the queue**.
3. **Only when enqueuing fails** does it attempt to spawn additional workers up to `maxPoolSize`.
4. When the queue is full and the pool is at max, tasks are rejected per policy.

This is the key point: `queueCapacity` **changes both latency and when the pool expands thread count**. It is not merely RAM reserved for tasks.

### 2.2. Distinguishing Executor Tasks from Data Chunks

In Spring Batch, one executor task can represent:

| Model | What One Executor Task Typically Represents | Do Not Confuse With |
| --- | --- | --- |
| Multi-threaded step | One tasklet/chunk iteration depending on step structure | A single individual item |
| Parallel flows/steps | One flow or execution branch handed to the task executor | Total row count of the flow |
| Local partitioning | One request to run a worker step for a partition | One chunk inside a worker step |
| Remote partitioning | May be manager dispatch work or internal worker-pool work | Broker request queue / remote broker capacity |
| Remote chunking | Workers may use a separate listener executor, while manager sends `ChunkRequest` via middleware | `queueCapacity` of the JMS/AMQP broker |

For instance, a single **local partition** might read 100,000 rows and execute thousands of DB transactions. A queue holding 20 partition tasks **does not mean** it holds only 20 records or 20 chunks.

## 3. What Does `ThreadPoolTaskExecutor`'s `queueCapacity` Actually Do?

Per the Spring Framework 6.x API:

```java
ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(4);
executor.setMaxPoolSize(8);
executor.setQueueCapacity(12);
executor.setKeepAliveSeconds(60);
executor.initialize();
```

`ThreadPoolTaskExecutor`'s default `queueCapacity` is **`Integer.MAX_VALUE`** if unconfigured. A **positive** value selects a `LinkedBlockingQueue` with the declared capacity; **0 or negative** selects a `SynchronousQueue` (use **0** when wanting this behavior to state intent clearly).

| `queueCapacity` | Queue Type | Notable Behavior | Appropriate When |
| --- | --- | --- | --- |
| `Integer.MAX_VALUE` (class direct default) | Practically unbounded `LinkedBlockingQueue` | Beyond core threads, tasks wait very long; max threads are rarely utilized unless the queue fills | Only if producers are tightly bounded elsewhere and memory/latency have been verified |
| Small positive number, e.g., `12` | Bounded `LinkedBlockingQueue` | Absorbs brief bursts, yet queue must fill before scaling from core to max | Batch with bounded backlog and explicit overload policy |
| `0` | `SynchronousQueue`, **stores zero waiting tasks** | Task must immediately hand off to an idle worker or spawn a thread up to max; otherwise rejected | When avoiding backlog inside the executor and upstream has admission/backpressure |

**Do not equate `SynchronousQueue` with a "synchronous executor."** With `queueCapacity=0`, tasks still normally run **on dedicated worker threads**; the queue simply buffers nothing. It is a direct handoff, not `SyncTaskExecutor` running on the caller's thread.

### 3.1. Step-by-Step Task Submission Example

Suppose 24 tasks are submitted nearly simultaneously, each taking several seconds so none finish during submission. The pool uses:

```text
corePoolSize = 4
maxPoolSize  = 8
queueCapacity = 12
rejectionPolicy = AbortPolicy (default)
```

In an idealized model where no task completes between submissions:

| Task Group | Outcome |
| --- | --- |
| Tasks 1–4 | Created/run on four core workers |
| Tasks 5–16 | Placed in queue; queue reaches 12 |
| Tasks 17–20 | Queue full → scales workers from 4 to 8 |
| Tasks 21–24 | Queue still full, workers at max → **rejected** |

With `queueCapacity=0` and the same core/max, up to 8 tasks run; the next task rejects unless a worker frees up immediately. With `queueCapacity=Integer.MAX_VALUE`, the pool typically stays at 4 running threads with 20 tasks queued; `maxPoolSize=8` **is never used** because the queue never fills.

**Note:** this is a conceptual sequential trace. In reality, workers may complete/pull tasks mid-submission, so observed rejection thresholds depend on timing, arrival rate, and processing duration.

### 3.2. A Queue Is Backlog, Not Processing Capacity

A deep queue lets the producer submit faster **briefly**, yet does not make downstream process items any faster. If the DB handles only 100 transactions/second while the producer generates 250 transactions/second continuously, backlog grows by ~150 tasks/second until the queue fills, exhausts memory, or misses the job deadline.

Queue capacity handles **variance/bursts**, not **sustained overload**. Long-term fixes are slowing the producer, raising genuine downstream capacity if possible, reducing work per item, changing partitioning, or building controlled admission.

### 3.3. A Queue Consumes JVM Memory

`LinkedBlockingQueue` holds references to `Runnable` objects. Tasks may capture `StepExecution`, contexts, item lists, DTOs, request metadata, or large objects. Thus:

\[
M_{\mathrm{queued}} \approx N_{\mathrm{queued}} \times
M_{\mathrm{retained\ per\ task}}
\]

If 20,000 tasks are waiting and each retains roughly 120 KiB of live objects, retained memory can approach **2.3 GiB**, excluding queue nodes, overhead, worker stacks, libraries, and heap fragmentation. This is a **budget estimate**, not a substitute for heap profiling.

A huge default queue is not a memory safeguard. It can also lengthen GC cycles and retain stale references even after a job is canceled.

## 4. Related Parameters: Never Tune Queue Capacity in Isolation

| Parameter | Meaning | Impact on Queue |
| --- | --- | --- |
| `corePoolSize` | Baseline worker threads the pool maintains (unless core timeout is enabled) | Below core, prefers spawning threads over queuing |
| `maxPoolSize` | Thread ceiling in the pool | Only kicks in once enqueueing fails, for bounded queues |
| `queueCapacity` | Number of `Runnable`s allowed to wait in the queue | Governs wait time, memory, and thread-expansion threshold |
| `keepAliveSeconds` | Idle time for non-core threads before reclamation | Does not drain the queue; affects pool size after bursts |
| `allowCoreThreadTimeOut` | Whether idle core threads can time out | Can shrink the pool, affecting warmup latency |
| `RejectedExecutionHandler` | Behavior when tasks cannot be accepted | Decides fail-fast, caller execution, or dropping work |
| `threadNamePrefix` | Identifies threads in logs/traces | Separates Batch tasks from web/API executors |
| Shutdown policy | Stops accepting tasks and handles running/waiting work | May leave work requiring restart when process stops |

### 4.1. `maxPoolSize` Is Not an Automatic Thread Target

Setting `corePoolSize=4`, `maxPoolSize=32`, and `queueCapacity=100000` can leave only **4 workers** running even with thousands of backlogged tasks. `ThreadPoolExecutor` prefers the queue, so a large `maxPoolSize` **does not automatically raise throughput**.

If you want steady parallel execution, set `corePoolSize` near your benchmarked normal concurrency, set `maxPoolSize` as a short-term burst ceiling, and size `queueCapacity` to your latency/memory budget. Remember that **raising core never resolves** DB, API, or disk bottlenecks.

### 4.2. `queueCapacity=0` Is Not a Universal Default

`SynchronousQueue` accumulates no backlog, yet whenever no worker is idle, the executor immediately spawns threads up to `maxPoolSize`. If `maxPoolSize` is unbounded, bursts from thousands of partitions/requests can spawn massive thread counts at once, causing:

- Sharp increases in stack/context-switching cost, CPU, and heap.
- Connection pool contention, DB locks, and downstream rate-limit hits.
- `OutOfMemoryError` or inability to create native threads.
- Deadline/retry storms and worse throughput than sequential runs.

If setting `queueCapacity=0`, **always choose a sensible max thread cap**, enforce clear admission/backpressure, and load-test. Once max is reached, the system rejects early instead of hiding failures in a queue.

### 4.3. A Large Positive Bounded Queue Can Delay Pool Scaling

With core 4, max 12, and queue 100, the executor typically accepts 4 running tasks and then **100 waiting tasks** before spawning a fifth thread under continuous submission. A small queue (e.g., 8 or 16) lets the worker pool expand earlier, at the cost of higher rejection risk during upstream bursts.

There is no universal "queue size = 2 × maxPoolSize" formula. The right value depends on task duration, burst profile, downstream limits, acceptable wait time, and how many jobs share the pool.

### 4.4. Rejection Policies and Data Correctness

`ThreadPoolTaskExecutor` defaults to **abort/reject** behavior per the underlying executor configuration. Spring may wrap rejections as `TaskRejectedException`; raw Java executors throw `RejectedExecutionException`.

| Policy | Behavior | Assessment for Batch |
| --- | --- | --- |
| **AbortPolicy** | Throws an exception when queue + pool are full | **Sensible default:** fails fast so orchestrators know work was not accepted |
| **CallerRunsPolicy** | Runs the task directly on **the thread calling `execute()`** unless shut down | Can induce backpressure, yet alters execution context/latency; audit carefully with managers, schedulers, transactions, and listeners |
| **DiscardPolicy** | Silently drops the task | **Unsuitable** when Batch jobs require complete coverage |
| **DiscardOldestPolicy** | Drops the oldest queued task and retries the new one | **Dangerous:** drops queued partitions/chunks, breaking completeness |
| Custom handler | Emits metrics, blocks with timeout, rejects, or retries safely | Must honor executor/framework contracts without deadlocking |

**Rejection does not mean "the task failed inside a worker."** Often the task **never started**. In Spring Batch, ensure the framework sees submission failures so step/job statuses update accurately; never swallow exceptions and report success.

Use `CallerRunsPolicy` only when you understand which thread submits tasks. If the producer is a manager step or JMS listener, running long work directly on that thread can block dispatching, delay ACKs, or break `ThreadLocal`/transaction assumptions. It is not a default replacement for framework-coordinated backpressure.

### 4.5. A Bounded Queue Alone Does Not Create Durable Upstream Backpressure

A bounded queue makes overload **visible** via rejections or caller-runs behavior. For complete backpressure, the task-producing layer needs a contract:

- **Bounded waiting** or pausing creation of further partitions/requests when hitting thresholds.
- **Propagating failures** to `JobExecution`/schedulers for safe retries/restarts.
- **Never silently dropping tasks** and never building an unbounded retry queue outside the executor.
- Tying admission to `JobRepository`/message brokers when recovery is needed.

If gating producers with a semaphore before submission, permits must bound **both running and queued tasks**, release exactly once on completion/cancellation/rejection, and never hold critical locks/transactions while waiting. A poorly written semaphore can deadlock even when the queue has bounded capacity.

## 5. Where Does Spring Batch 5.2 Use `TaskExecutor`?

### 5.1. Multi-Threaded Step

In a multi-threaded step, `StepBuilder.taskExecutor(...)` executes chunk/tasklet iterations across multiple threads. Keep in mind:

- Stateful `ItemReader`s are typically **not thread-safe**. `JdbcCursorItemReader`, `FlatFileItemReader`, and checkpoints require explicit concurrency verification.
- `ItemProcessor`/`ItemWriter` must not share unsynchronized mutable state across chunks.
- `JobRepository`, DB pools, and writer transactions can bottleneck regardless of executor thread count.
- In Spring Batch **5.2**, `throttleLimit(int)` on the multi-threaded step builder has been **deprecated since 5.0**; documentation points to custom `RepeatOperations` paired with a bounded-queue executor when replacing legacy throttling.

**Setting `queueCapacity` alone does not guarantee in-flight chunks equal `maxPoolSize`.** Multi-threaded steps also involve repeat/throttle coordination; effective limits must be measured on your exact version/config rather than inferred solely from the executor bean.

Simplified wiring example:

```java
@Bean
public Step concurrentImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("importReader") ItemReader<InputRow> reader,
        @Qualifier("importWriter") ItemWriter<InputRow> writer,
        @Qualifier("batchChunkExecutor") TaskExecutor executor) {

    return new StepBuilder("concurrentImportStep", jobRepository)
            .<InputRow, InputRow>chunk(100, transactionManager)
            .reader(reader)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
```

This is a **wiring example**, assuming `InputRow`, thread-safe reader/writer beans, and a dedicated executor exist. Do not conclude from this that `@StepScope` automatically makes a shared reader safe for multi-threaded access; `@StepScope` creates instances per **`StepExecution`**, not per thread within the same `StepExecution`.

### 5.2. Parallel Steps/Flows

In parallel flows, the executor may receive each **flow** as a task. One flow can contain multiple steps with varying transactions and durations. Here, queue capacity bounds **waiting flows**, not directly chunks or DB connections used inside a flow.

If a 30-minute flow holds a worker while short flows queue behind it, you can experience **head-of-line blocking**: higher-priority tasks wait behind long earlier tasks in a FIFO queue.

### 5.3. Local Partitioning

`TaskExecutorPartitionHandler` executes worker steps in the same JVM using an executor. One partition typically maps to **one worker `StepExecution`**, with an `ExecutionContext` describing its data range.

`gridSize` is an input to partitioning/dispatching, typically hinting partition count; **it does not equal `queueCapacity`**. If the partitioner actually returns 32 partitions while the executor accepts only 16 tasks at peak, subsequent submissions may be rejected.

Each partition also runs readers, writers, and transactions internally, so parallel partitions directly impact connection pools and downstream. Setting `gridSize=32` does not make the executor run 32 threads; with core 4, max 8, queue 12, most partitions wait.

### 5.4. Remote Partitioning and Remote Chunking

In remote partitioning, the manager sends `StepExecution`/requests via middleware; worker processes have their own thread pools/containers. In remote chunking, the manager sends `ChunkRequest`s to a broker and worker consumers receive chunks. Separate the capacity layers:

| Layer | Buffer / Concurrency | Who Controls It? |
| --- | --- | --- |
| Manager JVM executor | Runnable queue, core/max threads | Manager's `ThreadPoolTaskExecutor` |
| JMS/AMQP broker | Persistent request/reply backlog, prefetch/credit/unacked | Broker + listener/consumer config |
| Worker JVM executor | Tasks waiting inside worker process | Worker executor/container |
| Business DB | Connections, lock waits, transaction throughput | Connection pool / DB |
| `JobRepository` | Metadata transactions/locks/connections | Batch infrastructure DB |

**`ThreadPoolTaskExecutor`'s `queueCapacity` is not the JMS queue depth.** Raising it does not safely let the broker hold more messages and does not fix lost replies or correlation mismatches. Conversely, high broker prefetch can make workers hold many unstarted requests even while executor queues look nearly empty.

### 5.5. `throttleLimit` and `gridSize` Do Not Mean the Same Thing

| Property | Context | Role |
| --- | --- | --- |
| `taskExecutor.corePoolSize` | Thread pool | Baseline threads before queuing |
| `taskExecutor.maxPoolSize` | Thread pool | Pool thread ceiling |
| `taskExecutor.queueCapacity` | Thread pool | Tasks **waiting inside the JVM** |
| `throttleLimit` (deprecated in 5.2 multi-threaded step) | Repeat/chunk step | Legacy concurrent chunk dispatch cap |
| `gridSize` | Partitioning manager/handler | Partition slicing/dispatch hint |
| Broker consumer concurrency | JMS/AMQP worker | Deliveries processed concurrently at listeners |
| DB connection pool `maximumPoolSize` | JDBC | Connection ceiling, **not** thread count |

When debugging performance, measure **which limit is actually hitting its ceiling first** rather than raising every property at once and hoping throughput climbs.

## 6. Practice: Configuring an Executor for Local Partitioning

Suppose a batch processes 160,000 orders split into 16 partitions to utilize up to 8 worker threads in the same JVM. We want:

- No more than 8 threads for the partition task group.
- No more than 8 tasks waiting in the executor.
- When backlog hits the ceiling, **fail fast** instead of dropping work or spawning unbounded threads.
- Isolate the Batch pool from executors serving web requests or `@Async`.
- Easy observability for active threads, queue depth, and rejected submissions.

### 6.1. Dedicated `ThreadPoolTaskExecutor` Bean

```java
package example.batch.scaling;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class PartitionExecutorConfig {

    @Bean(name = "partitionExecutor")
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setThreadNamePrefix("batch-partition-");
        pool.setCorePoolSize(4);
        pool.setMaxPoolSize(8);
        pool.setQueueCapacity(8);
        pool.setKeepAliveSeconds(60);
        pool.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        pool.setWaitForTasksToCompleteOnShutdown(true);
        pool.setAwaitTerminationSeconds(90);
        // When returned as a @Bean, Spring invokes lifecycle initialization.
        // For manually created instances outside Spring: call initialize().
        return pool;
    }
}
```

**Note:** `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(90)` enable **more controlled shutdown**, not a guarantee that a 30-minute partition finishes within 90 seconds. If the process is killed or the node is lost, unfinished in-JVM tasks are still lost; `JobRepository`/checkpoints and idempotent writers remain the foundation for recovery.

With core 4, max 8, queue 8, and a fast producer submitting while workers are busy, the executor can hold **up to 16 accepted tasks concurrently** (8 running, 8 waiting). This is **the executor's own limit**, not a guarantee the job has exactly 16 partitions or that the broker/DB can handle 16 logical operations.

Because queuing happens before scaling threads past core, a burst of 16 submissions may follow 4 running → 8 queued → 4 new threads running. If you want 8 active threads right away, consider `corePoolSize=8` with `maxPoolSize=8`, evaluating the impact on DB pools and CPU.

### 6.2. Wiring the Executor into `PartitionStep`

Suppose you have a `Partitioner` and a worker step named `partitionWorkerStep`, both configured in the same application:

```java
package example.batch.scaling;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;

@Configuration
public class PartitionManagerConfig {

    @Bean
    public Step partitionManagerStep(
            JobRepository jobRepository,
            Partitioner orderRangePartitioner,
            @Qualifier("partitionWorkerStep") Step workerStep,
            @Qualifier("partitionExecutor") TaskExecutor executor) {

        return new StepBuilder("partitionManagerStep", jobRepository)
                .partitioner("partitionWorkerStep", orderRangePartitioner)
                .step(workerStep)
                .gridSize(16)
                .taskExecutor(executor)
                .build();
    }
}
```

`gridSize(16)` is a partitioning input; if the `Partitioner` returns 16 entries, 16 worker step tasks may be submitted. **Never assume `gridSize=16` forces every `Partitioner` implementation to produce exactly 16 partitions**: the returned map may differ due to empty data ranges, balancing strategies, or business logic.

If the application configures `TaskExecutorPartitionHandler` directly, specify the same executor, worker step, and gridSize on the handler; **do not configure two conflicting partition handlers** on the same manager step. Equivalent example:

```java
@Bean
public TaskExecutorPartitionHandler partitionHandler(
        @Qualifier("partitionExecutor") TaskExecutor executor,
        @Qualifier("partitionWorkerStep") Step workerStep) {
    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setTaskExecutor(executor);
    handler.setStep(workerStep);
    handler.setGridSize(16);
    return handler;
}
```

The handler's import is `org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler`. When using this handler bean, the manager step uses `.partitioner(...).partitionHandler(partitionHandler).build()` instead of `.step(...).gridSize(...).taskExecutor(...)`.

### 6.3. Example `Partitioner` Generating an Immutable Plan

To make the exercise self-contained, here is a partitioner splitting the ID domain `[1,160001)` into contiguous intervals:

```java
package example.batch.scaling;

import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderPartitionPlanConfig {

    @Bean
    public Partitioner orderRangePartitioner() {
        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be > 0");
            }

            long start = 1L;
            long endExclusive = 160_001L;
            long total = endExclusive - start;
            int count = (int) Math.min(total, gridSize);
            long base = total / count;
            long remainder = total % count;

            Map<String, ExecutionContext> parts = new LinkedHashMap<>();
            long cursor = start;
            for (int i = 0; i < count; i++) {
                long size = base + (i < remainder ? 1 : 0);
                long next = cursor + size;
                ExecutionContext context = new ExecutionContext();
                context.putLong("startInclusive", cursor);
                context.putLong("endExclusive", next);
                context.putString("snapshotId", "orders-demo-v1");
                parts.put(String.format("partition%04d", i), context);
                cursor = next;
            }
            if (cursor != endExclusive) {
                throw new IllegalStateException("Partition coverage mismatch");
            }
            return parts;
        };
    }
}
```

This is a **simulated data plan for learning queue capacity**. In production, ID bounds and `snapshotId` must come from a **real manifest/snapshot** locked for the `JobInstance`, not hardcoded to fake stability. Worker readers/writers must obey their partition's `startInclusive/endExclusive`; never scan extra data when queues go idle.

With `gridSize=16`, the partitioner returns 16 scopes, each spanning 10,000 IDs. **ID count does not equal record count** if the database has sparse IDs or multiple tenants. One partition task can run far longer than another due to skew, causing sharp variance in queue latency.

### 6.4. Deliberately Choosing Queue Size and Grid Size

| Parameter | Test Value | Question to Answer |
| --- | ---: | --- |
| Emitted partitions | 16 | Is there enough work to fully utilize 8 workers? |
| Core threads | 4 | Do we want fewer threads during normal load? |
| Max threads | 8 | Can DB/CPU sustain 8 concurrent partitions? |
| Queue capacity | 8 | Is holding up to 8 waiting partitions in the JVM acceptable? |
| Worker DB connection pool | 10–12 (example) | How many connections does each concurrent partition need? |
| `JobRepository` pool | Per metadata write latency | Can it update multiple `StepExecution`s concurrently? |
| Rejection handler | Abort/fail fast | Who handles submit failures and drives retry/restart? |

If the same executor also serves another job, **all 16 tasks of one job might not fit**. Capacity belongs to the shared pool with no per-job reservation. Hence large batches need dedicated pools per workload group or a fair admission controller.

**Do not raise `gridSize` just to "fill the queue"** without weighing real partition counts, DB transactions, and metadata load. If you want 100 partitions yet only 8 concurrent, you may need a coordination/bounded-submission layer that pauses when the pool is full instead of submitting all 100 at once and getting rejections.

### 6.5. Spring Boot Properties Do Not Auto-Configure Every Executor

When letting **Spring Boot auto-configure the task execution pool**, you can use properties (on Boot 3.x when auto-configured `ThreadPoolTaskExecutor` is active):

```yaml
spring:
  task:
    execution:
      pool:
        core-size: 4
        max-size: 8
        queue-capacity: 8
        keep-alive: 60s
```

However, **`spring.task.execution.pool.queue-capacity` does not automatically configure the custom `partitionExecutor` bean defined in Section 6.1**. When creating a custom `TaskExecutor` and passing it directly to `StepBuilder`, configure that exact bean in code or via dedicated `@ConfigurationProperties`.

Do not confuse **class defaults of `ThreadPoolTaskExecutor`** (core 1, nearly unbounded queue) with **Spring Boot auto-configured pool defaults** (which may differ, e.g., core 8 in Boot 3.4). And when enabling **virtual threads** on Spring Boot/Java 21+, Boot may select `SimpleAsyncTaskExecutor`, making traditional pool/queue properties **ineffective**.

## 7. Sizing Queue Capacity Using Throughput, Bursts, and Latency

There is no magic number. Measure:

- `λ(t)` (*arrival rate*): tasks submitted per second.
- `μ(t)` (*service rate*): tasks completed per second at the chosen thread/downstream config.
- `L_q`: average waiting tasks.
- `W_q`: time a task waits before starting.
- `S_p`: size/retained memory per task.
- `T_{\mathrm{deadline}}`: acceptable elapsed time from task creation to completion.

### 7.1. Queues Grow When Arrival Rate Exceeds Service Rate

Estimating backlog growth during a burst window:

\[
\Delta Q \approx
\max\left(0,\ \int_{t_0}^{t_1}
[\lambda(t)-\mu(t)]\,dt\right)
\]

If the producer submits **18 tasks/second** while the pool + DB complete only **12 tasks/second**, over **10 seconds** backlog can grow by roughly:

\[
(18-12)\times 10 = 60\ \text{tasks}
\]

A queue capacity of 32 in this steady configuration **will fill before the burst ends** unless arrival slows or concurrency rises. That is not necessarily a bug: it can be intentional to **surface overload early** instead of buffering hundreds of tasks with no SLA.

In practice, `μ` may rise as the executor spawns threads up to max, then drop as DB lock/connection contention climbs. This formula is only an **initial sizing model**; measure real `queueSize` and completion rates in load tests.

### 7.2. Little's Law Applies Only Under Steady State

By Little's Law:

\[
L_q \approx \lambda_{\mathrm{throughput}}\times W_q
\]

In a steady system, if throughput is roughly **10 tasks/second** and average queue depth is **30 tasks**, average queue wait time is roughly:

\[
W_q \approx 30/10 = 3\ \text{seconds}
\]

If the wait SLA is under 1 second, such a long queue **cannot be saved simply by giving it more capacity**. You must slow the producer, add real service capacity, or redesign priorities/partitioning.

**Do not treat Little's Law as a promise during unstable overload**, because an endlessly growing queue has no equilibrium for averages.

### 7.3. Computing the Memory Budget

Suppose each waiting task retains roughly 300 KiB of data/references, with queue capacity 500:

\[
M_q \approx 500 \times 300\ \mathrm{KiB}
\approx 146.5\ \mathrm{MiB}
\]

Also reserve headroom for:

- Queue nodes/`Runnable` wrappers, trace context, `StepExecution` objects.
- Heap for readers/processors/writers, transaction buffers, caches, framework internals.
- Thread stacks and native memory, GC overhead, off-heap or direct buffers.
- Item data referenced by tasks; a tiny *reference* can anchor a huge **retained object graph**.

Measure retained heap in load tests whenever tasks capture items. Never pick capacity simply because `500 × pointer size` looks tiny.

### 7.4. Large Queues Impact Deadlines and Fairness

A task submitted behind 100 queued tasks may wait a very long time before even starting. Failure modes include:

- **Head-of-line blocking:** long partitions hold threads while short partitions wait behind them.
- **Stale work:** by the time a task dequeues, the `JobInstance`/manifest may already be stopped or on a new epoch.
- **Deadline expiration:** work misses its SLA while sitting in the queue, not during processing.
- **Tenant unfairness:** large jobs/tenants hog the queue, starving small jobs.

Mitigations include dedicated pools per workload/SLA, higher-level weighted/fair admission, balanced partitioning, timeout/cancellation checks when tasks start, and refusing work if `JobExecution` is already stopped. **A FIFO queue does not guarantee fairness across jobs or tenants.**

## 8. Coordinating the Executor with DB Pools and Infrastructure Limits

A Batch job usually consumes **multiple resource pools** simultaneously:

```mermaid
flowchart LR
    S["Manager / Step dispatch"] --> E["TaskExecutor: core/max + queue"]
    E --> W["Worker tasks"]
    W --> C["HikariCP: DB connections"]
    W --> HTTP["HTTP client pool / rate limit"]
    W --> DB[("Business database")]
    C --> DB
    W --> R[("JobRepository database")]
    E -. "Reject / backpressure" .-> S
```

If an executor allows 32 concurrent worker tasks while HikariCP has only 8 connections, at most around 8 tasks **actually perform DB operations simultaneously** when each needs a continuous connection. Remaining workers occupy threads waiting for connections, keeping `activeCount` high while the queue fills. Enlarging the queue will not make the database faster.

### 8.1. Summing Total Concurrency Across Multiple JVMs

Suppose 5 worker JVMs each configure `maxPoolSize=8`:

\[
\text{Max worker threads}
= 5 \times 8 = 40
\]

If each task can hold one business DB connection, peak concurrency can approach **40 connections** from this group alone—excluding the manager, `JobRepository`, dashboards, and other apps. A DB with `max_connections=50` does not grant all 50 to Batch; subtract capacity for admin, replication, and other services.

If each task can hold **two connections simultaneously** (e.g., business DB and repository DB in the same code path), budget **each pool** based on real dependencies. Never apply "threads always equal DB connections" rigidly: a task may need no DB, multiple connections, or release connections mid-step.

### 8.2. A Much Smaller `queueCapacity` Does Not Lower DB Contention

Suppose 40 threads are all waiting to borrow a connection from an 8-connection pool: even with `queueCapacity=0`, you still have 40 **active yet blocked threads**. The queue only regulates tasks waiting before hitting threads; **it does not directly cap threads already holding or waiting on another resource**.

To protect the DB, combine:

- Choosing `corePoolSize/maxPoolSize` aligned with **DB endurance**.
- Aligning HikariCP `maximumPoolSize`, `connectionTimeout`, and DB `max_connections`.
- Optimizing transaction durations, indexes, locks, and batch updates.
- Bounding calls to external APIs/queues under separate quotas/rate limits.
- Keeping the metadata repository from saturating under excessive `StepExecution` updates.

### 8.3. Too Many Tiny Partitions Turn Metadata into the Bottleneck

A partition step creates and updates `StepExecution`/`ExecutionContext` rows. Spawning tens of thousands of tiny partitions can make metadata, transaction, and scheduling overhead outweigh business processing. Queue capacity merely shifts that cost into wait time; it never eliminates it.

Pick partition granularity so **each task carries enough work to amortize overhead**, yet not so huge that recovery leaves a few massive partitions. Measure partitions/s, DB metadata lock waits, p95 task duration, and skew to tune grids/partitioners.

### 8.4. Never Let Multiple Workloads Fight Over One Uncontrolled Executor

If `@Async`, small jobs, large jobs, and partition workers share one executor, one job can fill the entire queue and trigger rejections for other jobs. Where latency/fairness requirements differ, create **dedicated named executors** and bind them explicitly with `@Qualifier`.

Do not create dozens of pools whose combined max threads exceed CPU/DB ceilings. Dedicated pools exist for **explicit budget allocation**, not infinite resource multiplication.

## 9. Observing Queue Capacity in Production

### 9.1. Metrics That Must Be Monitored

`ThreadPoolTaskExecutor` exposes these methods:

```java
int core = pool.getCorePoolSize();
int max = pool.getMaxPoolSize();
int current = pool.getPoolSize();
int active = pool.getActiveCount();
int queueSize = pool.getQueueSize();
int capacity = pool.getQueueCapacity();
```

Metrics that matter more than a **standalone `queueSize`**:

| Metric | Purpose | Signal |
| --- | --- | --- |
| `queueSize` | Number of waiting tasks | Rising steadily → producer faster than service |
| `queueSize/queueCapacity` | Queue utilization for positive bounded capacity | Sustained near 100% → need backpressure or real capacity |
| `activeCount/poolSize` | Utilization of existing workers | Active near max while throughput is low → likely blocked on DB/API |
| `poolSize` vs. `corePoolSize/maxPoolSize` | Shows whether the pool scales when the queue fills | Large max yet pool stuck at core → queue too deep or insufficient backlog |
| **Task queue wait p95/p99** | Time from submit to start | SLA burned before processing even begins |
| **Task execution duration p95/p99** | Task runtime | Partition skew, slow DB, or retries |
| **Rejected submissions/s** | Genuine overload or executor shutdown | Must surface a signal to scheduler/step |
| **Completed tasks/s** | Pool service capacity | Does not equal unique items/s |
| JDBC pool active/pending/timeout | Downstream bottleneck | Threads waiting on DB even with ample executor capacity |
| `JobRepository` transaction latency | Is metadata the bottleneck? | Many partitions, frequent checkpoints |
| Business unique commits/s | True business throughput | High attempts yet low unique commits due to replays |

`getQueueSize()` and `getActiveCount()` are **point-in-time snapshots** subject to races; never use them to compute committed item counts. With `queueCapacity=0`, queue size is typically 0 because nothing buffers, yet the executor can still be **saturated/rejecting**; watch active/max and rejections.

### 9.2. Micrometer Gauge Example

Spring Boot can automatically expose Micrometer/Actuator metrics for executors depending on bean naming and binding. To register explicitly named gauges, declare:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorMetricsConfig {

    @Bean
    public Object registerPartitionExecutorMetrics(
            MeterRegistry registry,
            @Qualifier("partitionExecutor") ThreadPoolTaskExecutor pool) {

        Gauge.builder("batch.partition.executor.queue.size",
                        pool, ThreadPoolTaskExecutor::getQueueSize)
                .register(registry);

        Gauge.builder("batch.partition.executor.active",
                        pool, ThreadPoolTaskExecutor::getActiveCount)
                .register(registry);

        Gauge.builder("batch.partition.executor.pool.size",
                        pool, ThreadPoolTaskExecutor::getPoolSize)
                .register(registry);

        return new Object(); // Bean exists solely to run registration once.
    }
}
```

This is an **illustrative gauge addition** assuming Micrometer is present; unnecessary if Actuator binders already collect what you need. Avoid duplicate meter/tag registrations across context refreshes. Rejected tasks need a **dedicated counter or supporting meter binder**, as `getQueueSize()` does not report rejections.

### 9.3. Counting Rejections Without Swallowing Errors

Replace the executor bean's policy with a handler that still **throws an exception**:

```java
import java.util.concurrent.RejectedExecutionException;
import io.micrometer.core.instrument.Counter;

Counter rejects = Counter.builder("batch.partition.executor.rejected")
        .description("Tasks rejected by the partition executor")
        .register(meterRegistry);

pool.setRejectedExecutionHandler((task, executor) -> {
    rejects.increment();
    throw new RejectedExecutionException(
            "Partition executor capacity exhausted");
});
```

This is a **bean-configuration snippet**, assuming `pool` and `meterRegistry` are injected; not a standalone Java file. At Spring's `TaskExecutor` layer, the exception may surface as `TaskRejectedException`. Allow the exception to propagate to the task caller/Step—never log it and pretend the task was accepted.

### 9.4. Alert on Sustained Duration, Not Single Spikes

A full queue for 100 ms at job startup **may be a valid burst**; a queue at 90–100% for 10 minutes alongside rising p99 latency and pegged active/max demands intervention. Alert patterns:

- Queue utilization persistently high across multiple windows.
- Unexpected `rejected tasks/s > 0` under controlled workloads.
- Task wait p95/p99 exceeding budget.
- Job throughput/unique commits/s dropping while pool active stays high.
- DB connection pending/timeouts or lock waits climbing simultaneously.

Never autoscale workers based solely on `queueSize`. If the DB is the bottleneck, autoscaling can worsen the outage.

## 10. Testing Behavior When the Pool Fills

A simple unit test can **hold worker tasks with a `CountDownLatch`**, then submit additional tasks to observe queuing and rejection. No database or full job run is required to verify `ThreadPoolExecutor` mechanics.

### 10.1. JUnit Test: Bounded Queue + AbortPolicy

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.junit.jupiter.api.Assertions.*;

class PartitionExecutorCapacityTest {

    @Test
    void rejectsFifthTaskWhenThreeRunningAndOneQueued() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(2);
        pool.setMaxPoolSize(3);
        pool.setQueueCapacity(1);
        pool.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        pool.initialize();

        CountDownLatch release = new CountDownLatch(1);
        Runnable blockingTask = () -> {
            try {
                release.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            pool.execute(blockingTask); // running #1
            pool.execute(blockingTask); // running #2
            pool.execute(blockingTask); // queued #1
            pool.execute(blockingTask); // running #3 (pool grows)

            assertEquals(1, pool.getQueueSize());
            assertThrows(TaskRejectedException.class,
                    () -> pool.execute(blockingTask));
        } finally {
            release.countDown();
            pool.shutdown();
        }
    }
}
```

In this test, `release.await()` prevents workers from completing, verifying the sequence 2 running → 1 queued → 3 running → rejected. This demonstrates **pool mechanics**, not a guarantee that a Spring Batch `PartitionStep` will always submit exactly four tasks before any worker finishes.

### 10.2. Additional Test Cases

| Test Case | Condition | Expected Outcome |
| --- | --- | --- |
| `queueCapacity=0` | Core 2, max 3, hold three running tasks | Fourth task rejected; `queueSize` equals 0 |
| Nearly unbounded queue | Core 2, max 10, submit 100 slow tasks | Pool typically keeps 2 threads running while remaining tasks wait |
| Brief burst | Queue absorbs burst, downstream recovers quickly | Queue rises then returns to 0; p95 queue wait within budget |
| Sustained overload | Arrival rate exceeds service rate for minutes | Queue fills, observable rejection/backpressure; no OOM |
| Shared pool | Two jobs submit many tasks concurrently | Fair admission policy enforced; no silent task drops |
| DB pool smaller than worker threads | Many tasks wait on JDBC connections | Pool active high, JDBC pending climbs; enlarging queue does not help |
| Submit after shutdown | Executor already shut down | Tasks rejected instead of accepted and lost |
| Worker crash/restart | Kill JVM while tasks remain queued | Metadata/dispatcher recovers work; writer idempotent |
| Partition skew | One very long partition and many short partitions | Measure p99 wait, not just average throughput |

### 10.3. Spring Batch Integration Tests Must Reconcile Outputs

For a 16-partition local partitioning job, test these configurations:

| Scenario | Core | Max | Queue | Hypothesis to Measure |
| --- | ---: | ---: | ---: | --- |
| A — Large queue | 4 | 8 | 1,000 | Pool struggles to scale past core; high queue latency |
| B — Moderate queue | 4 | 8 | 8 | Workers scale to 8 when queue fills; accepts up to ~16 instant tasks |
| C — Direct handoff | 4 | 8 | 0 | Scales threads immediately; rejects once capacity fills |
| D — High core | 8 | 8 | 8 | 8 workers immediately ready for tasks; max backlog 8 |

In every scenario, record `poolSize`, `activeCount`, `queueSize`, rejections, total job duration, DB pool pending, unique records written, and metadata states. Every run must use **the same input/snapshot**, matching DB workload profiles, and comparable conditions; otherwise comparisons are invalid.

**A job failing due to rejection is a meaningful test result**, not an excuse to wipe status metadata and blindly rerun. Identify which tasks were accepted, which were rejected, and which transactions committed, then use proper restart mechanisms with idempotent writers.

## 11. Shutdown, Cancellation, and Restart: Internal Queues Are Not Durable

A `ThreadPoolTaskExecutor` holds waiting tasks **in JVM RAM**. It is not equivalent to a durable broker queue, `JobRepository` checkpoint, or task ledger.

```text
Manager/partition executor:

  RUNNING: partition0001, partition0002, ...
  WAITING: partition0009, partition0010, ...

JVM crash:
  Both RUNNING and WAITING in the pool are lost from RAM.
  Only persisted metadata, input manifests, DB commits, and
  durable message brokers (if any) remain to determine recovery.
```

### 11.1. "Accepted" Is Not "Completed"

A successful return from `execute(runnable)` only means the task **was accepted for execution** under the executor's contract. It may still wait, get canceled on shutdown, die mid-transaction, or finish before metadata updates.

In partitioning, `StepExecution` and `ExecutionContext` states are managed by Spring Batch. In remote chunking, request/reply semantics live in the broker. Never increment an `acceptedCount` variable on `execute()` and treat it as `WRITE_COUNT`.

### 11.2. Graceful Shutdown Only Shrinks the Failure Window

When receiving a shutdown signal, the application can:

1. **Stop creating new tasks** and reject new submissions.
2. Give running/queued tasks a bounded window to finish, if policy supports it.
3. Wait for JDBC transactions to close and message ACKs/replies to flush per each component's boundaries.
4. Persist `StepExecution`/context if execution reaches a safe checkpoint.
5. If the deadline expires or the process is killed, use **restart/reconciliation**—never assume every task completed.

`setWaitForTasksToCompleteOnShutdown(true)` does not turn a JVM queue into durable storage. `setAwaitTerminationSeconds(...)` sets a wait budget; if the orchestrator kills the process sooner, tasks can still be cut off mid-flight.

### 11.3. Never Enlarge Queue Size to "Prevent Losing Tasks"

A 10,000-task queue holds work longer and **increases the amount of unstarted work lost on a JVM crash**. When tasks must survive crashes, rely on:

- `JobRepository` + partition plans/`StepExecution` and proper restart workflows;
- Persistent broker queues when using remote messaging;
- Business operation ledgers/manifests for reconciliation;
- Idempotent writers to stay safe if committed tasks re-execute.

Queue capacity exists to **regulate memory and execution pressure**, not to provide durability.

### 11.4. Stopping a Job While Tasks Remain Queued

When `JobOperator.stop(...)` or a stop signal is issued, not every `Runnable` sitting inside the executor queue automatically knows to halt immediately. A waiting task may still be picked up by a worker after the stop request, depending on framework/lifecycle timing.

For sensitive operations, verify `StepExecution`/execution state, deadlines, or run epochs at task start and before side effects. Note that a single "is job still running" check **does not replace fencing** if an older owner can still write after leadership transfer.

## 12. Diagnostic Table for Abnormal Throughput or Latency

| Symptom | Likely Hypothesis | Investigation and Action |
| --- | --- | --- |
| `maxPoolSize=32` yet `poolSize=4`, long queue | Large queue prevents scaling past core | Inspect queue capacity; raise core or choose bounded queue after benchmarking |
| Queue stays 0 while rejections climb | `queueCapacity=0` or shutdown; max threads full | Check `activeCount/max`, policy, submission rate |
| Queue permanently full, very few active threads | Tasks stuck submitting/context or executor shutting down, missing workers | Thread dumps, status, rejection/error handlers, deadlocks |
| Pool `active=8/8` yet low DB throughput | Tasks waiting on connections/locks/APIs | Hikari pending, DB lock waits, transaction duration |
| Queue grows nonstop after raising worker count | Downstream more overloaded than before | Lower concurrency, measure useful throughput / lock contention |
| Partition manager fails when submitting many partitions | Queue + max too small for burst, or shared pool | Bounded dispatch/admission, dedicated pool, fail fast and restart |
| `TaskRejectedException` appears only late in job | Queue fills when workers stall or leak resources | Measure task duration/skew, leaks/deadlocks, saturation |
| Zero rejections yet JVM OOMs | Unbounded queue or tasks holding large object graphs | Bounded capacity + heap profiling + admission |
| Restart produces duplicate writes | Chunks/partitions committed before crash while metadata lagged | Idempotency and reconciliation instead of enlarging queues |
| Job `COMPLETED` yet missing data | Drops/`DiscardPolicy`, early ACKs, wrong reader scope, or bug | Forbid silent discards; verify manifest/ledger and failure propagation |
| Small tenant waits excessively | Shared FIFO queue monopolized by big workloads | Dedicated pools/fair admission, per-tenant quotas |
| Long shutdown yet work still lost | Tasks waited too long, deadline kill, or repository failed to update | Optimize stop/drain, checkpoints, and recovery |
| CPU rises without throughput gain | Too many threads, context switching, or DB bottleneck | Lower core/max, inspect flame graphs, pool/DB metrics |
| Spring Boot property changed yet batch pool unchanged | Step uses a custom bean, not the auto-configured executor | Verify which `@Qualifier` bean is actually injected |

### 12.1. Ordered Investigation Procedure

1. Identify **which exact executor bean the Step/Handler actually uses**: bean name, qualifier, implementation class, Spring version.
2. Read `corePoolSize/maxPoolSize/queueCapacity` and `RejectedExecutionHandler` of that exact bean.
3. Collect active/pool/queue/rejected counts + task wait/execution latencies simultaneously.
4. Cross-check against Spring Batch `gridSize` or repeat throttling, worker process count, and consumer concurrency.
5. Measure downstream: JDBC pools, DB locks, `JobRepository`, API rate limits, disk/network.
6. Separate **acceptances/rejections**, **attempts**, **business commits**, and restart state.
7. Run A/B benchmarks with fixed inputs before changing concurrency/capacity.

Never "fix" a full queue by bumping capacity from 1,000 to 1,000,000 tasks when downstream throughput has not changed. That only delays overload detection and inflates the heap footprint.

## 13. Anti-Patterns to Avoid

### 13.1. Unbounded Queue with a Huge `maxPoolSize`

`core=4, max=100, queue=Integer.MAX_VALUE` **will almost never run 100 threads**; most backlog sits in the queue past core. If the job is slow, raising max further has zero effect while the queue remains unfilled.

### 13.2. `queueCapacity=0` with Unbounded Max Threads

`SynchronousQueue` makes the pool expand quickly, yet bursts can spawn massive thread counts, choking the DB or exhausting native memory. Set an explicit max ceiling and upstream admission control.

### 13.3. Swallowing `TaskRejectedException` So "the Job Won't Fail"

Catching and swallowing exceptions at the manager can leave partitions **never executed** while the job proceeds. Use `AbortPolicy`, fail visibly to support restarts, or build an admission controller proven never to drop work.

### 13.4. Using `DiscardPolicy` for Completeness-Critical Batch Work

A partition can be silently dropped with zero error at the producer. `JobRepository`/ledgers cannot prove coverage if the framework thinks everything was submitted. Never use **silent discard** policies for batch jobs requiring completeness.

### 13.5. Confusing `gridSize` with `maxPoolSize`

`gridSize=64` is a partitioning/dispatch level, not a guarantee of 64 threads. If the worker pool caps at 8, many partitions wait; if the queue is small, submitting many partitions triggers rejections. Separate **partition count, parallelism, and backlog**.

### 13.6. Measuring Only the Queue and Ignoring Connection Pools

A short queue can coexist with 40 threads **blocked on JDBC** and zero throughput. Monitor connection pending, lock waits, and unique commits/s too.

### 13.7. Using One Shared Pool for Every Kind of Work

HTTP requests/`@Async`/parallel flows and long batch jobs have vastly different runtimes. One shared queue invites unfairness and starves critical tasks. Separate pools sensibly while maintaining a **total resource budget**.

### 13.8. Changing Queue Capacity at Runtime Like `maxPoolSize`

In `ThreadPoolTaskExecutor`, core/max/keep-alive have runtime adjustment hooks. `queueCapacity` is used to **construct the queue structure when the executor initializes**; merely calling `setQueueCapacity(...)` later does not resize a live `LinkedBlockingQueue`. Changing capacity or queue types requires a proper **lifecycle/reconfiguration plan**; never swap queues mid-flight with active tasks.

### 13.9. Treating Queued Tasks as Durably Checkpointed

When the JVM dies, tasks sitting in an in-memory queue vanish. A successful `execute()` return never replaces `StepExecution`, `ExecutionContext`, broker persistence, or operation ledgers.

### 13.10. Raising Concurrency Amid Deadlocks or Skew

If multiple workers update the same hot key, adding threads worsens lock contention. If one partition is huge, enlarging queues never fixes skew. Adjust partition keys, data layout, indexing, transaction size, and downstream capacity.

## 14. Operational Checklist for Executor Queue Capacity

- [ ] Identified the exact implementation in use: `ThreadPoolTaskExecutor`, custom executor, `SimpleAsyncTaskExecutor`, or virtual threads.
- [ ] Provided a **dedicated executor** for Batch workloads when isolation/fairness is needed, rather than relying only on a global pool.
- [ ] Set `corePoolSize` from benchmarked normal concurrency rather than keeping core tiny behind a massive queue.
- [ ] Set `maxPoolSize` as a realistic ceiling per CPU/DB/API, never unbounded with `queueCapacity=0`.
- [ ] Chose a bounded `queueCapacity` aligned with bursts, queue wait SLA, and memory budget.
- [ ] Understood the **core → queue → max → rejection** ordering in `ThreadPoolExecutor`.
- [ ] Rejection handler never silently drops tasks; every rejection has clear metrics, logs, and error propagation.
- [ ] If using `CallerRunsPolicy`, tested execution context, latency, and deadlock behavior on caller threads.
- [ ] Distinguished `gridSize`, legacy `throttleLimit`, and executor queue size rather than treating them as the same limit.
- [ ] Audited readers/processors/writers in multi-threaded steps for thread safety and restart correctness.
- [ ] Worker partitions never expand their own `ExecutionContext`/ranges when idle.
- [ ] Total threads across all JVMs align with HikariCP/DB/downstream budgets.
- [ ] Collecting `poolSize`, `activeCount`, `queueSize`, queue latency, rejections, and unique business throughput.
- [ ] Tested short bursts, sustained overload, slow DBs, partition skew, and concurrent job submissions.
- [ ] Defined stop/graceful shutdown policies without treating RAM queues as durable task storage.
- [ ] `JobRepository`/brokers/idempotent writers protect replay/restart after crashes.
- [ ] Measured p95/p99 task wait and execution durations when varying queue size, not just average throughput.
- [ ] Saturation runbook pinpoints the root cause before raising concurrency or queue capacity.

## 15. Summary

**Executor `queueCapacity` is not "the number of tasks running in parallel."** It is the number of tasks allowed to **wait** inside a thread pool. With `ThreadPoolTaskExecutor`, once `corePoolSize` is reached, the executor normally prefers queuing; **only when the queue refuses further items** does it scale workers up to `maxPoolSize`. An oversized queue renders max pool ineffective and piles backlog onto the heap; an undersized queue triggers rejections without admission/backpressure.

When using Spring Batch 5.2, separate the **task executor** queue from partitioning `gridSize`, legacy multi-threaded step throttling, JMS/AMQP broker queues, and JDBC connection pools. Size capacity using **task arrival/service rates, memory, queue latency, and downstream limits**; monitor rejections and verify safe task restarts. **Sustainable throughput comes not from piling up waiting work**, but from bounded orchestration paired with genuinely sufficient downstream capacity.

### Official References

- [Spring Framework 6.2 — ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html) — `setQueueCapacity`, queue types, core/max, pool/queue metrics.
- [Java SE — ThreadPoolExecutor API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — core → queue → max → rejection order and policies.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, parallel steps, local/remote partitioning.
- [Spring Batch 5.2 — AbstractTaskletStepBuilder API](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/core/step/builder/AbstractTaskletStepBuilder.html) — `taskExecutor`, `stepOperations`, and `throttleLimit` deprecation.
- [Spring Batch 5.2 — TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html).
- [Spring Boot 3.4 — Task Execution and Scheduling](https://docs.spring.io/spring-boot/3.4/reference/features/task-execution-and-scheduling.html) — auto-configured executors, `spring.task.execution.pool.queue-capacity`, and virtual threads.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — task execution and scheduling abstractions.
