# Lifecycle of TaskExecutor in Spring Batch Local Chunking

When configuring a `TaskExecutor` for a chunk-oriented Step, Spring Batch can process multiple chunks on different threads to increase throughput. Yet adding concurrency also introduces operational questions: who initializes and owns the executor, when are tasks accepted, how does the Step wait for workers to finish, what happens when the queue fills up, and what happens if the application stops mid-chunk?

This lesson belongs to the **Local Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on scaling large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed models. Here, the **lifecycle of TaskExecutor** is examined from bean creation, task submission, chunk execution, and load throttling through shutdown and restart; every decision must align with thread safety, transactions, job reliability, and real resource limits.

**After this lesson, you will be able to:**

- Distinguish the lifecycle of an executor from the lifecycles of `Job`, `Step`, `StepExecution`, and chunk transactions.
- Configure `ThreadPoolTaskExecutor` with bounded thread pool and queue settings that enable load monitoring.
- Understand submission/rejection errors, thread reuse, context propagation, and shutdown modes.
- Design stop/restart flows without confusing in-RAM queued work with committed checkpoints.
- Verify performance and correctness before deploying to production.

## 1. What Is `TaskExecutor` in Local Chunking?

`TaskExecutor` is Spring's abstraction for **executing a `Runnable` task**. It does not decide when chunks are read, when checkpoints are persisted, or how transactions commit; those responsibilities belong to Spring Batch's Step and transaction machinery.

In local chunking:

1. Spring Batch determines the chunk-processing work to execute.
2. `TaskExecutor` accepts the `Runnable` and schedules it onto a worker thread according to its implementation.
3. Inside the task, the framework runs read, process, and write according to chunk and transaction settings.
4. The Step collects execution status to determine success/failure before completing.
5. `JobRepository` persists execution metadata, while the executor itself holds threads and queues in JVM memory.

**Distinguish three places where an executor may be used:**

| Location | Role | Impact on completion |
| --- | --- | --- |
| Asynchronous `JobLauncher` | Runs the **entire Job** on another executor | Caller may regain control before the Job finishes; must monitor `JobExecution` |
| `StepBuilder.taskExecutor(...)` | Dispatches chunk work of a **multi-threaded Step** | Chunks can run on different threads; the Step manages completion |
| Manager Step in partitioning | Dispatches partition **worker StepExecutions** | Each partition runs its own Step/chunks; concurrency depends on partition handler and executor |

This lesson focuses on the second case. Pool ownership, overload, and shutdown principles also apply to local partitioning, though the **unit of work** there is a worker Step/partition rather than individual chunks by default.

## 2. Overall Lifecycle of a `TaskExecutor`

For a Spring-managed `ThreadPoolTaskExecutor` bean, its lifecycle breaks into six phases.

```mermaid
flowchart TD
    A["1. Container creates bean and applies configuration"] --> B["2. Initialize thread pool and queue"]
    B --> C["3. Step submits chunk task"]
    C --> D{"Does pool have capacity?"}
    D -- "Yes" --> E["Run immediately or place in bounded queue"]
    D -- "Full / shutting down" --> R["Reject task; notify submitter of failure"]
    E --> F["Worker executes read/process/write\nwith chunk transaction"]
    F --> G{"Task finished?"}
    G -- "More chunks" --> C
    G -- "All finished" --> H["Step updates final status"]
    H --> I["4. Pool can be reused for other Jobs/Steps"]
    I --> J["5. Application requests shutdown"]
    J --> K["6. Stop accepting work; drain or cancel tasks per policy;\nrelease pool resources"]
```

| Phase | Primary owner | What to verify |
| --- | --- | --- |
| Creation & config | Spring container / developer | Executor type, thread counts, queue size, thread names, rejection policy |
| Initialization | Executor bean lifecycle | Pool is ready before Step submits; never create a new pool per chunk |
| Task submission | Step / partition handler calling executor | If queue is full or pool is closed, task is not accepted |
| Task execution | Worker thread and Spring Batch | Transactions, listeners, scoped beans, and errors have proper context |
| Step completion | Step / `JobRepository` machinery | Never report success while required work remains unfinished |
| Shutdown | Spring container and operational runbook | Stop accepting jobs, request stop, wait within bounds, verify committed data |

**A `TaskExecutor` typically outlives a single Step:** multiple Job runs can share the same executor bean. Completing a Step **does not mean shutting down the pool**. Calling `shutdown()` after each Step on a shared executor bean can cause the next run to be rejected because the pool is already closed.

## 3. Task States Inside the Pool

When a chunk task is submitted to a `ThreadPoolExecutor`, it can be:

- **Running:** a worker thread has picked it up and is executing it.
- **Queued:** the `Runnable` was accepted by the executor and sits in the queue.
- **Rejected:** the pool is at capacity or shutting down, triggering the rejection policy.
- **Completed:** the task finished running, either succeeding or failing; Spring Batch must record the outcome.
- **Interrupted/canceled:** caused by shutdown/cancel mechanisms or environment failures; requires evaluating committed data and restartability.

**Never confuse a submitted task with a committed task.** A `Runnable` sitting in the queue exists only in RAM. A JVM crash wipes this queue; recovery depends on `JobRepository`, `ExecutionContext`, and reader/writer design—not on the executor's queue.

### `corePoolSize`, `maxPoolSize`, and `queueCapacity` Thresholds

`ThreadPoolTaskExecutor` builds on Java's thread pool mechanics. With a positive-capacity queue, once active workers reach `corePoolSize`, the executor typically **enqueues new tasks** before scaling threads above core. Only when the queue has no room left does it consider spawning additional workers up to `maxPoolSize`; if it cannot, it rejects the task.

Examples:

| Configuration | Interpretation |
| --- | --- |
| `core=4, max=4, queue=8` | Up to 4 concurrent tasks and 8 queued tasks in the executor |
| `core=4, max=16, queue=10_000` | Queue can grow huge while the pool stays around 4 threads |
| `core=8, max=8, queue=0` | No standard waiting queue; work must hand off directly to an idle worker |
| `core=8, max=8, queue=32` | Up to 8 running tasks and 32 queued tasks, excluding backlog elsewhere |

This is the simplified model of **a single executor**. If the application has multiple producers, pools, or a message broker, account for backlog outside the pool as well. Increasing queue size does not speed up the database or CPU; it merely absorbs bursts and increases wait time for queued tasks.

## 4. Configuring a Spring-Managed `ThreadPoolTaskExecutor`

Example for a Spring Batch 5.x / Spring Framework 6.x application with a fixed pool and bounded queue. When declared as a bean, the Spring container runs initialization and destruction callbacks automatically; there is no need to call `initialize()` manually in every Step.

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ChunkExecutorConfiguration {

    @Bean
    public ThreadPoolTaskExecutor chunkTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setThreadNamePrefix("batch-chunk-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);

        // Fail explicitly when out of capacity; never drop tasks silently.
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        // Illustrative shutdown setting: prefer completing accepted tasks.
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);

        return executor;
    }
}
```

**Configuration explanation:**

- `corePoolSize=4` and `maxPoolSize=4` cap this executor at 4 workers, avoiding surprising thread expansion only after the queue fills.
- `queueCapacity=8` bounds waiting `Runnable`s; it absorbs brief bursts, though if the producer stays faster than workers the queue will still fill.
- `AbortPolicy` rejects submissions explicitly. Through Spring's `TaskExecutor` layer, this may surface as `TaskRejectedException` depending on the API called. Never swallow this error.
- `setWaitForTasksToCompleteOnShutdown(true)` instructs the executor to prioritize finishing accepted tasks on shutdown; this can extend shutdown duration and requires coordinating with resources those tasks depend on.
- `setAwaitTerminationSeconds(60)` sets a bounded wait during bean destruction. **It is not a transaction timeout**, does not guarantee all tasks finish before the deadline, and does not automatically persist results into durable checkpoints.

Detailed lifecycle/shutdown behavior varies across Spring Framework versions; verify against your running version and **test real application shutdowns**. In production, proactively stop accepting new Jobs, ask running Jobs to stop/finish cleanly, and only then close dependencies such as datasources. Never treat executor settings alone as a guarantee that the whole job completes during shutdown.

### Who Should Create and Destroy the Pool?

Register the executor as a Spring container bean so Steps consume it via dependency injection. Avoid:

```java
// Anti-pattern: creating an executor per chunk execution and leaking its lifecycle.
public void processChunk() {
    var executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.initialize();
    executor.execute(() -> doSomething());
    // No waiting, shutdown, or JobRepository tracking...
}
```

This pattern leaks threads and spawns tasks outside Spring Batch's orchestration. For chunk processing, let the Step submit and track work via `.taskExecutor(...)`. For any custom application-submitted task, build explicit completion, error, and restart handling.

## 5. Attaching the Executor to a Chunk-Oriented Step

Step configuration example using Spring Batch 5.x APIs:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawOrder> safeReader,
        ItemProcessor<RawOrder, NormalizedOrder> processor,
        ItemWriter<NormalizedOrder> safeWriter,
        ThreadPoolTaskExecutor chunkTaskExecutor) {

    return new StepBuilder("importOrdersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(200, transactionManager)
            .reader(safeReader)
            .processor(processor)
            .writer(safeWriter)
            .taskExecutor(chunkTaskExecutor)
            .build();
}
```

`RawOrder`, `NormalizedOrder`, reader, processor, and writer are application-supplied domain types and beans; the example does not assume arbitrary readers are concurrency-safe. The names `safeReader` and `safeWriter` represent **design requirements** to prove via code review and testing. When multiple threads share one `StepExecution`, many cursor/offset readers do not support concurrent `read()` calls or guarantee checkpoints matching commit order.

**Step configuration does not create a single transaction across the entire Job.** `chunk(200, transactionManager)` manages transactions **per chunk**; each chunk can execute on a different worker thread and commit/roll back independently. Verify that the transaction manager manages the datasource used by the writer.

Some legacy concurrency controls on Steps (such as `throttleLimit`) are deprecated in modern Spring Batch releases. When tuning, check your version's APIs and measure actual concurrency; never assume `maxPoolSize`, `queueCapacity`, or partitioning's `gridSize` automatically caps every orchestration mechanism.

## 6. Timeline from Job Launch to Chunk Commit

Trace a single execution:

1. The application creates and initializes the `chunkTaskExecutor` bean at startup.
2. The Job launches; Spring Batch creates or retrieves `JobExecution` and `StepExecution` metadata.
3. The Step starts, prepares readers/writers/listeners, and dispatches chunk tasks through the executor.
4. The pool decides whether each task runs immediately, waits in the queue, or gets rejected.
5. An assigned worker executes the chunk: a transaction starts on that executing thread using the Step's transaction manager.
6. In a normal chunk transaction, the framework calls `read()`, `process()`, and `write()`, then performs commit and checkpoint steps.
7. If the chunk succeeds, the transaction commits; on error, the chunk rolls back, retries, or skips per policy.
8. The Step aggregates results. Once properly completed, the Job updates its status; the pool remains available for other Jobs.

```mermaid
sequenceDiagram
    participant J as Job / Step
    participant E as ThreadPoolTaskExecutor
    participant W as Worker thread
    participant TX as TransactionManager
    participant DB as Database
    J->>E: execute(chunkTask)
    alt Capacity available
        E->>W: Run Runnable
        W->>TX: Begin chunk transaction
        W->>DB: read / process / write
        alt Chunk succeeds
            W->>TX: Commit
        else Chunk fails
            W->>TX: Rollback / retry per policy
        end
        W-->>J: Completion / error
        J->>J: Update Step status
    else Queue full or pool closed
        E-->>J: Submission rejected
        J->>J: Handle error; never report false success
    end
```

**`TaskExecutor` does not carry transactions from the calling thread.** Spring's imperative transactions are thread-bound. If a caller opens a transaction and submits a task to another thread, that transaction does not move to the worker. Spring Batch starts the chunk transaction on the **worker thread**; a `@Transactional(REQUIRED)` service invoked via Spring proxy inside the chunk can join that transaction if the manager and resource match.

## 7. Thread Reuse, `ThreadLocal`, Scope, and Listeners

Pool worker threads are **reused** across many tasks and `JobExecution`s. Therefore, thread-bound data must never be treated as item or Step state:

- Custom `ThreadLocal`s in processors must be cleaned up with `try/finally`; forgetting `remove()` lets subsequent tasks see prior tenant or request data.
- Spring manages transaction context and step context via framework lifecycle hooks; never copy `TransactionSynchronizationManager` or `ConnectionHolder` across threads manually.
- `MDC`/tracing contexts may need a `TaskDecorator` to preserve correlation IDs across threads; tracing propagation is **distinct from** transaction propagation.
- `@StepScope` scopes beans to **`StepExecution`**, not worker threads. A multi-threaded Step has **one `StepExecution`**, so multiple threads can still share the same step-scoped reader or processor.
- With local partitioning, each partition has its own `StepExecution`, making `@StepScope` a clean fit for per-partition readers and settings.

### Illustrative `ThreadLocal` Cleanup Example

```java
private static final ThreadLocal<String> TENANT_CONTEXT =
        new ThreadLocal<>();

public void runForTenant(String tenantId, Runnable task) {
    TENANT_CONTEXT.set(tenantId);
    try {
        task.run();
    } finally {
        TENANT_CONTEXT.remove(); // Prevent context leaks on reused threads.
    }
}
```

This only illustrates cleaning up an application-managed `ThreadLocal`. In Spring Batch, pass partition metadata via `ExecutionContext` and proper bean scoping instead of ad-hoc `ThreadLocal`s. Never use the pattern above to recreate transaction contexts manually.

### Listeners Can Run Concurrently

When a Step executes chunks on multiple threads, `ItemReadListener`, `ItemProcessListener`, `ItemWriteListener`, and `ChunkListener` callbacks must be safe for overlapping invocations. A singleton listener incrementing a `long count` field via `count++` can lose updates. Use thread-safe counters/metrics for **observation**, keeping in mind that observed callback counts do not equal committed items because retries and rollbacks re-run callbacks.

## 8. When the Queue Is Full or Task Submission Fails

A bounded queue needs an overload policy. When no threads are available and the queue is full, the executor can reject tasks.

| Policy | Effect | Batch implications |
| --- | --- | --- |
| `AbortPolicy` | Throws an explicit exception on rejection | Notifies the Step/coordinator that the task was not accepted; verify fail/restart handling |
| `CallerRunsPolicy` | Runs the task on the caller thread while not shut down | Can slow the producer, but switches execution thread, stalls the caller, and alters context assumptions |
| `DiscardPolicy` | Drops the task silently | Unacceptable for mandatory chunks/partitions |
| `DiscardOldestPolicy` | Evicts the oldest queued task to admit the new one | Risks silent data loss and corrupted state; unsuitable |
| Custom admission control | Producer waits or throttles when slots are full | Needs timeouts/cancellation and must avoid deadlocking waiting workers |

**Never use silent discard for mandatory Batch work.** Never treat `TaskRejectedException` as "completed" or ignore it and mark the Step successful. When a Step bursts submissions, test the exact rejection path of your version and configuration; accepted work, unaccepted work, and `JobRepository` status must stay consistent.

`CallerRunsPolicy` can provide backpressure, but do not enable it blindly. For example, if the caller holds a resource/transaction or runs a coordination callback needed by tasks to finish, executing the task on the caller alters ordering, latency, and observed context. In local chunking, first clarify executor limits, Step contracts, and overload tests.

### Small Queue Math

Suppose a 4-thread pool where each chunk takes 0.2 seconds on average (including read/process/write and commit), giving an ideal processing capacity near:

\[
\mu \approx \frac{4}{0.2}=20\ \text{chunks/second}
\]

If the submitter produces 30 chunks/second continuously, backlog grows by roughly 10 chunks/second. An 8-slot queue can fill up in roughly **0.8 seconds** from empty if no other throttling slows submission.

This is only a fixed-rate load model, **not an exact prediction** of Spring Batch's scheduling: actual chunk submission rate depends on the reader, concurrency throttling, framework behavior, and resources. The practical takeaway is clear: when input continuously outpaces processing throughput, **a queue only delays overload**, it does not fix the bottleneck.

## 9. Shutdown: Options and Limitations

Shutting down an executor is more than calling one method. For running Batch jobs, keep state consistent across accepting new Jobs, submitting new chunks, running chunks, commits/checkpoints, and closing datasources.

### 9.1. Two Common Shutdown Behaviors

**Prefer finishing accepted tasks (`waitForTasksToCompleteOnShutdown=true`):** the executor attempts to finish running and queued tasks. This helps avoid interrupting active work mid-flight. However, if shutdown begins while the Step is still trying to submit more chunks, new tasks may be rejected; accepted tasks may also depend on datasources, brokers, or services that the container is already tearing down. Coordinate **stop intake → stop/wait for Job → shut down pools and dependencies** via a runbook.

**Allow canceling/interrupting unfinished work (`waitForTasksToCompleteOnShutdown=false` or early-stop options per version):** the executor can drop waiting tasks and interrupt active tasks per policy. Only interruptible blocking APIs respond promptly to interrupts; DB queries, HTTP calls, or filesystem operations may need separate timeouts. Recovery then relies on transaction rollbacks and restart logic to reprocess uncommitted work.

No option guarantees a "100% clean JVM exit." When the OS kills a process or a pod is force-terminated, Java shutdown hooks are not guaranteed to run. **Recovery must work independently of graceful shutdown.**

### 9.2. Difference Between `awaitTermination` and Job Completion

`awaitTerminationSeconds` configures how long the executor infrastructure **waits for the worker pool to terminate** during shutdown. It does **not** mean:

- the whole `JobExecution` has transitioned to `COMPLETED`;
- every out-of-transaction side effect was confirmed;
- all remote worker statuses were aggregated;
- the queue and checkpoints are durably synchronized;
- once the timeout expires, Spring Batch automatically recovers everything in place.

If the wait expires while workers are still running, container shutdown can still proceed per your framework version's lifecycle. Define database/network timeouts, application termination grace periods, and post-crash restart procedures.

### 9.3. Recommended Shutdown Flow

```mermaid
flowchart TD
    A["Receive maintenance / shutdown signal"] --> B["Stop accepting new Jobs or tasks"]
    B --> C["Request stop via Batch API if needed"]
    C --> D["Monitor running Jobs/Steps and active chunks"]
    D --> E{"Stopped or completed within budget?"}
    E -- "Yes" --> F["Shut down executor and dependencies per lifecycle"]
    E -- "No" --> G["Record state, accept forced termination risk"]
    G --> F
    F --> H["On next startup: inspect JobRepository\nand restart with reconciliation"]
```

In applications with `JobOperator`, you can request a running `JobExecution` to stop via supported APIs. Stop requests are typically **cooperative**: a Step may wait until a chunk/checkpoint boundary to respond, and a task blocked on DB/API I/O may not stop instantaneously.

**Never call `shutdown()` directly on a shared pool while Jobs are actively generating chunks** without handling rejection paths and Job states. Always follow an operational procedure with state tracking and verification.

## 10. Retry, Rollback, Restart: `TaskExecutor` Lifecycle Does Not Replace `JobRepository`

The core distinction:

| Component | What it holds | Survives JVM crash? |
| --- | --- | --- |
| Executor queue | Waiting `Runnable`s in RAM | **No** |
| Worker thread | Stack, `ThreadLocal`, active transaction | **No** |
| `JobRepository` | `JobExecution`/`StepExecution` metadata, status, and persisted `ExecutionContext` | **Yes**, when backed by durable storage and properly configured |
| Target database | Committed data | **Yes**, per DB durability |
| External API/broker | Side effects/acks per external contract | Possibly; not rolled back by local transactions |
| Reader checkpoint | Progress position/key durably persisted via framework | Recoverable if reader and input remain stable |

### Case 1 — Job Killed While Tasks Are Queued

A task sits in the executor queue without running yet. When the process is killed, the queue vanishes. If Batch state allows restart and the reader/partitioner can reconstruct remaining work, the next run resumes from persisted data/checkpoints. Never use the queue as the source of truth for progress.

### Case 2 — Worker Wrote to DB but Checkpoint Is Uncertain

If target data commits while checkpoint metadata is not updated atomically due to separate resources/transaction managers or a crash on the commit boundary, a record can enter an "already written, will be reprocessed" state. Writers should be **idempotent** via unique constraints, business keys, or proper upserts; value reconciliation is also required.

### Case 3 — Retry Within the Same `JobExecution`

A processor/writer error can cause a chunk to roll back, retry, and re-invoke callbacks. The chunk transaction wraps participating resources; HTTP calls, file writes, or events sent directly by the processor do not roll back automatically. Avoid non-idempotent side effects in the processor.

### Case 4 — Restarting a Multi-Threaded Step

When multiple chunks in the same `StepExecution` execute concurrently, read order and commit order can diverge. Stateful readers, even with `read()` synchronized, **do not automatically guarantee restartability**. Test real crashes or switch to partitioning over deterministic data ranges with dedicated `@StepScope` readers if strong restart guarantees are needed.

**Important:** Restart safety depends on `ItemReader`/`ItemWriter` implementations, `ExecutionContext` persistence, transactions, and source data stability. `TaskExecutor` only schedules work; it does not satisfy these requirements for you.

## 11. Distinguishing Executors for Multi-Threaded Steps vs. Partitioning

Two configurations look similar on the surface but have distinct task lifecycles.

### Multi-Threaded Step

```java
new StepBuilder("multiThreadedStep", jobRepository)
        .<Input, Output>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(chunkTaskExecutor)
        .build();
```

One `StepExecution` can run multiple chunk tasks concurrently. Reader, processor, writer, and listeners on the Step must tolerate parallel calls. Each chunk runs its own transaction on its executing thread.

### Local Partitioning

```java
new StepBuilder("partitionManagerStep", jobRepository)
        .partitioner(workerStep.getName(), partitioner)
        .step(workerStep)
        .gridSize(8)
        .taskExecutor(partitionExecutor)
        .build();
```

The snippet assumes `workerStep` and `partitioner` are already declared. The manager creates worker `StepExecution`s/partitions; the executor schedules those worker Steps. `@StepScope` beans such as readers can have separate instances per partition, and each worker manages its own chunk transactions. `gridSize` is a hint to the partitioner/handler, **not a hard cap** on task count if a custom `Partitioner` emits more slices.

If a worker Step inside a partition also enables multi-threaded chunking, the system gets **two layers of concurrency**. For example, 8 concurrent partitions each processing up to 4 chunks can produce up to ~32 concurrent chunks unless bounded elsewhere. Factor total combined concurrency into DB pools, lock contention, memory, and broker/API quotas.

### Remote Workers

In remote partitioning or remote chunking, worker processes have their own executors and queues; the manager JVM's queue does not bound broker backlog. Shutting down a manager does not guarantee remote workers have stopped. You need ack/status protocols, idempotency, redelivery handling, and distributed recovery procedures.

## 12. Metrics and Logs Needed at Each Phase

You cannot operate a thread pool using `BatchStatus` alone. Essential metrics:

| Metric | Explanation |
| --- | --- |
| `activeCount` | Currently executing threads; checks for saturation |
| `poolSize` / `maxPoolSize` | Current pool size and configured ceiling |
| `queueSize` / `queueCapacity` | Waiting tasks and queue utilization |
| `completedTaskCount` | `Runnable`s completed by executor, **not committed items** |
| `taskQueueWaitMs` p95/p99 | Time from submission to execution start; detects backlog |
| `taskDurationMs` p95/p99 | `Runnable` runtime including chunk/transaction work |
| `rejectedTasks` | Rejected submissions count; requires alerting |
| `readCount`, `writeCount`, `filterCount` | Step progress as tracked by Spring Batch |
| `commitCount`, `rollbackCount`, `skipCount` | Error and transaction signals |
| `dbPoolPending`, DB lock wait, CPU, GC | Resource bottlenecks outside the executor |
| `stepWallTime`, items/s, data reconciliation | End-to-end efficiency and correctness |

Example reading metrics from an initialized `ThreadPoolTaskExecutor` bean:

```java
int active = executor.getActiveCount();
int poolSize = executor.getPoolSize();

var queue = executor.getThreadPoolExecutor().getQueue();
int queued = queue.size();
int remaining = queue.remainingCapacity();

long completed = executor.getThreadPoolExecutor()
        .getCompletedTaskCount();
```

Here `executor` is an already container-initialized bean, not a newly instantiated uninitialized object. Some metrics can be exported via Micrometer/Actuator depending on binders and version setup; verify exact meter names in your application.

**Never treat `queueSize = 0` as proof the Job is healthy:** if the producer is heavily throttled or the DB is slow, the queue can stay empty while the Step crawls. Conversely, a brief burst hitting queue capacity is not automatically an incident if latency and SLOs remain met.

Logs should include at least `jobExecutionId`, `stepExecutionId`, worker pool name, thread name, chunk/retry/rollback outcomes, and shutdown milestones; keep metric tags low-cardinality and avoid tagging timers with individual item IDs.

## 13. Benchmarking Lifecycle and Controlled Concurrency

A meaningful benchmark covers:

1. **Sequential baseline:** same dataset and chunk size; measure wall-clock time, throughput, DB waits, and total outputs.
2. **Enable 2 or 4 workers:** keep dataset and logic fixed; measure CPU, queue wait, active count, and p95 write/commit latency.
3. **Step up concurrency incrementally:** locate where throughput plateaus rather than jumping straight to max CPU cores or connections.
4. **Stress submission load:** deliberately fill the queue and verify rejection or admission policies produce valid Batch states.
5. **Inject DB errors and timeouts:** slow chunks down to observe shutdown/queue behavior; measure `JobRepository` and lock pressure.
6. **Test mid-run shutdown:** stop accepting new Jobs, request stop, and monitor active/queued tasks and termination duration.
7. **Test ungraceful crashes:** kill processes/workers at various points, restart, and reconcile data.
8. **Full workload reconciliation:** verify missing/duplicate items, checksums, business totals, and partition/Step statuses.

Evaluate speed using **Job/Step wall-clock duration** and actual completed items. Summed callback time across threads can exceed wall-clock time due to overlap. Higher throughput with corrupted outputs or duplicate writes on restart is not an acceptable optimization.

### Example Decision Driven by Metrics

Suppose a sequential Step takes 18 minutes for 1.8 million items. With a 4-thread pool, time drops to 7 minutes; with 8 threads, time drops only to 6.8 minutes while `dbPoolPending` spikes and p99 commit latency jumps severalfold. This suggests hitting a database/lock limit; optimize SQL, transactions, partition keys, or pool sizing within safe limits before adding more threads.

Also inspect queue wait: if 4 threads stay 100% active and the queue builds up while DB and CPU still have headroom, raising concurrency may help; if the DB is already saturated, a deeper queue mainly inflates latency.

## 14. Production Incidents and Appropriate Responses

| Symptom | Possible cause | Action |
| --- | --- | --- |
| First run succeeds, later run throws `TaskRejectedException` | Pool was shut down after prior Step or app is shutting down | Check pool ownership, bean lifecycle, and shutdown path |
| Tasks rejected while Job is busy | Queue/pool full; submission rate exceeds capacity | Throttle submission, add admission control, check downstream resources |
| JVM hangs on shutdown | Workers blocked on I/O or draining a huge queue | Capture thread dumps, set DB/API timeouts, tune wait/termination settings |
| Job reports success while async tasks still run | Fire-and-forget work outside Step or missing completion wait | Move tasks under Batch management; track `Future`/StepCompletion |
| Missing or duplicated items on restart | Reader state/checkpoint incompatible with concurrency | Audit reader/partitioning; test mid-chunk errors and idempotency |
| Cross-tenant leakage between chunks | Uncleaned `ThreadLocal` or mutable singleton | Use proper context propagation, clean `ThreadLocal`, audit bean scopes |
| Changing queue size leaves job just as slow | Bottleneck is DB/API/CPU, not the queue | Find the saturated resource and fix the root bottleneck |
| Multiple concurrent Jobs crawl | Shared executor/DB pool not budgeted across jobs | Set application-wide concurrency quotas |
| Task completes yet DB write is not durable | Out-of-transaction write or mismatched commit/checkpoint boundary | Align managers/resources; test rollbacks and reconcile |

### Short Runbook When Stuck During Shutdown

1. Record Job/Step name, `JobExecutionId`, active/queued task counts, thread dump, and shutdown signal timestamp.
2. Check whether workers are blocked on DB pool acquisition, queries/locks, HTTP calls, file I/O, or each other.
3. Stop new submissions; confirm whether the Job was asked to stop or failed, and avoid blind retries while DB state is unknown.
4. Allow workers to finish within the shutdown budget if valid; if force-killing is unavoidable, preserve metadata and prevent new side effects.
5. After restart, inspect `JobRepository` and committed data, resume via the appropriate Spring Batch restart mechanism, and reconcile.

## 15. Production Checklist: `TaskExecutor` Lifecycle

- [ ] Executor is a bean with clear ownership and lifecycle; never create a pool per chunk.
- [ ] Distinguished executors for `JobLauncher`, chunk Steps, and partition managers.
- [ ] Exact thread counts, queue capacity, rejection policy, and total app-wide concurrency are documented.
- [ ] Silent discard policies are never used for mandatory chunks/partitions.
- [ ] Task accepted ≠ task finished ≠ transaction committed; metrics cover each stage.
- [ ] Full-queue and pool-shutdown rejections are handled and reported explicitly.
- [ ] Reader/processor/writer/listeners safely support the real concurrency model.
- [ ] `@StepScope` is not confused with thread scope; `ThreadLocal` never leaks stale data.
- [ ] Chunk transactions open on the worker thread using the matching transaction manager/resource.
- [ ] Processors avoid non-idempotent out-of-transaction side effects; writers tolerate retries/restarts.
- [ ] Runbook covers draining intake, cooperative Batch stop, pool shutdown, and forced-kill recovery.
- [ ] Shutdown timeouts align with DB/API timeouts and container/pod termination grace periods.
- [ ] Tested shutdown with queued tasks, blocked tasks, and mid-commit Steps.
- [ ] `JobRepository`/checkpoints can recover uncommitted work after crashes.
- [ ] Measured active/queued counts, rejections, queue wait, throughput, CPU, GC, DB pool/locks, and output reconciliation.
- [ ] Configuration verified on the exact Spring Batch / Spring Framework versions deployed.

## 16. Questions and Applied Exercises

1. Why does finishing a Step not mean you should call `shutdown()` on a shared `ThreadPoolTaskExecutor`?
2. With `core=4, max=16, queueCapacity=10_000`, why can the queue grow very long while only around 4 workers run?
3. With 4 workers and an 8-task queue that is full, if `AbortPolicy` is used, what must happen on the Step side when a new task is rejected?
4. What is the difference between a `Runnable` waiting in an executor queue and a checkpoint persisted in `JobRepository`?
5. Why does `setAwaitTerminationSeconds(60)` not mean "the entire Job is guaranteed to finish within 60 seconds"?
6. In a multi-threaded Step with `@StepScope` on the reader, do worker threads get separate readers? Why or why not?
7. If a processor stores a tenant in `ThreadLocal` without clearing it, what bug can thread-pool thread reuse cause?
8. When using local partitioning with `gridSize(8)`, 8 workers, and a custom `Partitioner` creating 100 partitions, which limits must you control?
9. A job is killed after the DB commits but before the checkpoint finishes. How should the writer and restart procedure be designed?
10. Propose a test proving that shutting down mid-job neither loses nor duplicates data even when tasks remain queued.

**Takeaway:** `TaskExecutor` governs **how tasks are accepted, queued, executed, and stopped**. Spring Batch governs **Step progress, chunk transactions, and checkpoints**; both lifecycles must be coordinated. To scale throughput safely, treat the executor as a managed application resource, measure real limits, handle rejections explicitly, and validate stop/restart behavior against final output data.
