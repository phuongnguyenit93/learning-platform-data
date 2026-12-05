# Executor Queue Limits

When using **TaskExecutorPartitionHandler** to run multiple partitions of a Spring Batch job within the same JVM, a critical operational question arises: **what happens when the number of dispatched partitions exceeds the thread pool's capacity?** If the executor's queue is too large, the system accumulates large backlogs, masking bottlenecks and increasing memory pressure. If the queue limit is too small without submission-rate control, the manager can hit **task rejections** while some workers have already started processing.

This lesson belongs to the **TaskExecutorPartitionHandler** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs reliably, and choosing architectures matched to resources. The topic here is **setting intentional queue limits, understanding the relationship between partition count and thread count, handling saturation safely, and measuring backpressure effectiveness**.

**Key message:** `queueCapacity` controls **how many tasks wait inside the executor**, not how many partitions are created; it does not replace thread-pool bounds, and it is not a durable queue capable of recovering after a JVM crash.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `TaskExecutorPartitionHandler`, `Partitioner`, `gridSize`, `ThreadPoolTaskExecutor`, and `StepExecution`.
2. Distinguish `corePoolSize`, `maxPoolSize`, `queueCapacity`, the number of **created** partitions, **running** tasks, **queued** tasks, and **unaccepted** tasks.
3. Accurately predict thread-pool behavior with a positive queue, zero queue, and a very large default queue.
4. Configure Spring Batch 5.x/Java 17+ to run local partitioning within a finite resource budget.
5. Choose how to handle rejected tasks without silently dropping partitions or hiding errors.
6. Design backpressure for large workloads instead of growing the queue unboundedly.
7. Test saturation with `CountDownLatch`, handle failures/restarts, and monitor executor, `JobRepository`, and DB pool metrics.

**Running scenario:** a job processes one million records across 64 independent partitions. Due to DB and JVM resource limits, the system wants at most four active workers concurrently. The team proposes `corePoolSize=4`, `maxPoolSize=4`, `queueCapacity=8`. That configuration **does not automatically guarantee the manager can submit all 64 partitions in one burst without rejection**. You must understand partition dispatch admission and batching before deploying.

## 2. What Does TaskExecutorPartitionHandler Coordinate?

In **local partitioning**, a **manager step** uses a `Partitioner` to produce a `partitionName -> ExecutionContext` map. Each entry is represented by a worker `StepExecution`. **TaskExecutorPartitionHandler** uses a `TaskExecutor` to run the worker steps, then collects their execution results. Conceptually:

~~~mermaid
flowchart TD
    J["JobExecution"] --> M["Manager Step"]
    M --> P["Partitioner: return partition map"]
    P --> H["TaskExecutorPartitionHandler"]
    H --> E["ThreadPoolTaskExecutor"]
    E --> R["Running: up to pool capacity"]
    E --> Q["Queue: accepted tasks not yet running"]
    H -. "When executor runs out of capacity" .-> X["TaskRejectedException / rejection"]
    R --> W["Worker StepExecution / chunk transactions"]
    Q --> R
    W --> DB[("JobRepository and business DB")]
~~~

**Distinguish two execution layers:**

- **Partition task** is the unit the executor receives from the handler, usually representing the execution of **one worker `StepExecution`**.
- **Chunk** sits **inside** the worker step and may span multiple read, process, write, and commit cycles. The partition executor's `queueCapacity` is not "queued chunks" or "queued items."

In typical usage, a worker step processes multiple chunks on the thread assigned by the handler. If you also enable `taskExecutor` inside the worker step, the system has **two concurrency layers** that must be audited separately; never treat the manager-level queue limit as a cap on all application threads and transactions.

### A Dispatch Example

~~~text
Partitioner returns 16 entries:
  partition0 .. partition15

Executor:
  core = 4
  max  = 4
  queueCapacity = 12

While all workers are busy:
  4 tasks running
  12 tasks waiting
  0 tasks rejected in the 16-task burst
~~~

This is an **illustrative scenario with an executor dedicated exclusively to this job**, not a scheduling guarantee under all conditions. If the pool is shared with other tasks, already holds backlog, or `Partitioner` returns more than 16 entries, the budget changes.

## 3. Four Numbers Never to Confuse

| Parameter / Metric | Where It Lives | What It Governs | What It Does **Not** Govern |
| --- | --- | --- | --- |
| `gridSize` | Manager/handler, passed to `Partitioner` | Suggested split granularity, implementation-dependent | Does not strictly cap map entries if `Partitioner` ignores the hint |
| `corePoolSize` | `ThreadPoolTaskExecutor` | Core worker threads the pool tries to maintain per pool policy | Not the number of partitions existing in `JobRepository` |
| `maxPoolSize` | `ThreadPoolTaskExecutor` | Maximum thread count in the pool | Not total accepted tasks; the queue also holds tasks |
| `queueCapacity` | `ThreadPoolTaskExecutor` | Number of tasks that can **wait in the queue** | Not concurrent workers or a durable queue |

Plus two operational observations:

- **Active count:** threads executing tasks at the sampling instant; fluctuates as workers finish.
- **Queue size:** tasks accepted but not yet picked up by a thread, excluding currently running tasks.

If a `Partitioner` creates 64 entries, the pool has four threads, and the queue holds eight tasks, **the remaining 52 partitions do not magically sit inside that queue**. They may still sit in pre-submission orchestration logic, or if the handler tries to submit all of them immediately, rejections can occur. Never assume the executor automatically batches and holds 64 partitions just because the queue has 8 slots.

## 4. How ThreadPoolExecutor Actually Uses the Queue

Spring Framework's `ThreadPoolTaskExecutor` wraps Java's thread pool mechanism. When **`queueCapacity > 0`**, it typically uses a bounded `LinkedBlockingQueue`. When **`queueCapacity = 0`**, it uses a direct-handoff queue like `SynchronousQueue`, meaning **no waiting tasks are stored in a queue**. Normal thread creation behavior is:

1. If existing threads are fewer than `corePoolSize`, the pool spawns a new core thread for the incoming task.
2. Once core is reached, the pool **queues tasks first** if room remains.
3. Only when the queue is full does the pool spawn extra threads beyond core, up to `maxPoolSize`.
4. Once both queue and max pool are full, subsequent tasks hit the **`RejectedExecutionHandler`**.

### Example 1: A Large Queue Makes maxPoolSize Largely Ineffective

~~~text
corePoolSize   = 2
maxPoolSize    = 8
queueCapacity  = 1000
Partitions     = 100

Suppose workers run long enough not to finish while manager submits:
  2 tasks running
  98 tasks queued
  Pool never needs to expand to 8 threads
~~~

A config with `maxPoolSize=8` looks like it grants eight parallel workers, yet with a large queue, **only two core workers may actually be working**. This is one of the most common reasons raising `maxPoolSize` fails to improve throughput.

### Example 2: Bounded Queue Causes Extra Threads When Queue Fills

~~~text
corePoolSize  = 2
maxPoolSize   = 6
queueCapacity = 10

While tasks have not yet finished:
  Tasks 1-2   -> 2 core threads
  Tasks 3-12  -> 10 queued tasks
  Tasks 13-16 -> 4 extra threads spawned, total 6 threads
  Task 17     -> rejection
~~~

At saturation with no workers finishing yet, this pool accepts at most **6 running tasks + 10 waiting tasks = 16 tasks**. The formula `maxPoolSize + queueCapacity` is an **illustrative bound on outstanding tasks held by the executor at saturation**, not a fixed rule for every run: workers may finish and pick up new tasks even while the manager is still submitting.

### Example 3: queueCapacity Equal to 0

~~~text
corePoolSize  = 2
maxPoolSize   = 6
queueCapacity = 0

Tasks are handed off directly to threads:
  Up to 6 tasks run concurrently (once pool scales to max)
  Zero slots to hold waiting tasks in a queue
  Next task when all threads are busy -> rejection
~~~

Zero queue can work well with an **externally controlled admission strategy**, but easily triggers task rejections if the handler submits a burst of partitions without waiting for free workers.

### Check Default Values Carefully Too

`ThreadPoolTaskExecutor` often defaults to `corePoolSize=1`, a huge `maxPoolSize`, and a huge `queueCapacity`. Because the queue buffers tasks before threads scale past core, an under-configured pool can run almost **single-threaded** while piling up waiting tasks. **Always configure core, max, and queue explicitly for batch jobs** and verify behavior against your exact Spring Framework version.

## 5. Why Bound the Queue?

Long queues do not equal high throughput. They mostly **shift wait time and resource pressure inside the JVM**.

| Risk | Queue Too Large | Queue Too Small Without Backpressure |
| --- | --- | --- |
| Wait time | Partitions wait long; job duration becomes hard to predict | Tasks risk rejection before running |
| Memory | Many `Runnable`/`Future`/context objects retained, increasing heap and GC pressure | Few tasks accumulate inside the executor |
| Bottleneck visibility | Easily hides slow workers or saturated DB pools | Saturation surfaces immediately, though it must be handled deliberately |
| Stopping the job | Many already-scheduled tasks must be drained or canceled cleanly | Task rejections must be handled properly by the manager |
| Restart | Queue is transient memory, **not** durable storage | Still relies on `JobRepository`, not automatic queue retry |

However, **a bounded queue alone is not complete backpressure**. If the task producer (the handler) cannot wait when the queue fills, the executor simply throws a rejection error. True backpressure means **the coordinator throttles submission rate, blocks for capacity, or dispatches in batches with an explicit retry protocol**.

## 6. GridSize, Partition Count, and Queue Size: Choose Consistently

Let:

- `P`: actual number of partitions returned by `Partitioner`.
- `W`: concurrent workers budgeted for resources, typically `corePoolSize=maxPoolSize` when enforcing a hard cap.
- `Q`: maximum waiting tasks in the executor.
- `A`: outstanding tasks the executor can accept in one burst while all workers are occupied, roughly `W + Q`.

For **a single burst submitting all `P` tasks before any completes**, on a job-dedicated pool:

~~~text
To accept all P tasks immediately:
  need capacity for P outstanding tasks
  when corePoolSize = maxPoolSize = W:
      Q >= max(0, P - W)

Example P=16, W=4:
  Q >= 12 to avoid rejection in the worst case.
~~~

This is a **simple budgeting formula for moderate partition counts**, not advice to always scale queue size with `P`. If `P=100000`, raising the queue to 99,996 is poor operational design. Switch to **bounded submission, partition grouping, or another orchestration pattern**.

### When corePoolSize Differs from maxPoolSize

With a positive queue, tasks normally enqueue after core is filled; threads only grow toward max once the queue is full. Thus **when** the queue fills affects how many workers actually activate. If you want predictable concurrency and hard caps for batch jobs, setting `corePoolSize=maxPoolSize=W` is easier to operate. If you want an elastic pool, measure the exact queue interplay and thread expansion policy.

### When Multiple Jobs Share One Pool

The formula `P <= W+Q` is **insufficient** if the pool already holds tasks from another job. You need:

- dedicated executors per workload/SLA or a shared admission layer;
- an aggregate budget across competing jobs;
- matching limits on connection pools, transactions, and API quotas;
- testing when **two jobs run concurrently**, not just in isolation.

## 7. Spring Batch 5.x Configuration with a Bounded Queue

Example for Java 17+, Spring Batch 5.x, Spring Boot 3.x. Assumes `JobRepository`, `PlatformTransactionManager`, `workerStep`, and `Partitioner` are configured appropriately. Here, the `Partitioner` is designed to return **at most 16 partitions**, while the executor has four fixed threads and a queue of 12.

~~~java
@Bean
ThreadPoolTaskExecutor partitionTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("partition-worker-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(12);

    // Reject explicitly rather than dropping partitions silently.
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());

    // Graceful shutdown must coordinate with JobRepository/lifecycle.
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(60);
    executor.initialize();
    return executor;
}

@Bean
Step managerStep(
        JobRepository jobRepository,
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("rangePartitioner") Partitioner partitioner,
        @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
}
~~~

With this builder, Spring Batch wires local partitioning using `TaskExecutorPartitionHandler` underneath. **Important condition:** `gridSize(16)` is only a parameter passed to the `Partitioner`/coordinator, not an automatic hard cap on returned entries. If `rangePartitioner` creates 64 entries despite receiving `gridSize=16`, the manager may submit beyond the 16-task budget and hit rejections.

`setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(60)` only signal intent to wait during application context shutdown; they are **not** distributed transactions or guarantees that every worker commits before a hard kill. Choose wait timeouts based on job characteristics and operational SLAs.

### A Partitioner Solely Illustrating Task Count

~~~java
final class DemonstrationPartitioner implements Partitioner {
    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < gridSize; i++) {
            ExecutionContext context = new ExecutionContext();
            context.putInt("bucket", i);
            context.putInt("bucketCount", gridSize);
            result.put("partition" + i, context);
        }
        return result;
    }
}
~~~

The `Partitioner` above **only generates metadata**. A real worker must read `bucket` and `bucketCount` to filter non-overlapping slices against an immutable source and an idempotent writer; if workers ignore those two values, every partition will process the entire dataset. Never treat map generation as proof of correct workload splitting.

## 8. When Partition Count Is Large: Do Not Grow the Queue Indefinitely

Suppose there are 10,000 partitions (e.g., 10,000 small files), yet the DB only sustains 8 workers. Setting a queue of 9,992 lets the handler dump the whole batch without adding any concurrent workers; partitions still serialize behind those 8 threads. Holding huge numbers of `StepExecution` metadata rows, `Future`s, and management objects simultaneously adds non-trivial coordination cost.

There are three design directions:

### 8.1. Reduce Partition Count by Grouping Work

Replace 10,000 single-file partitions with roughly 100 file groups, each holding a stable, non-overlapping set of files. Workers use `MultiResourceItemReader` or a group manifest. This cuts metadata and scheduling overhead, though you must watch load balance and checkpointing when a group contains multiple files.

Grouping by tenant, region, primary key range, or aggregate byte size is often smarter than creating one partition per tiny item. **Group ordering and membership must stay immutable across restarts**.

### 8.2. Batched Dispatch with Stateful Orchestration

An orchestration layer can submit at most `K` partitions, wait for completion, and submit the next batch. However, **never arbitrarily change partition names or boundaries on restart**; completed-batch state must be persisted durably and tied to the corresponding `JobInstance`.

If you implement a custom batched-admission `PartitionHandler`, clearly define: how task errors are recorded, when the manager waits/exits, how shutdown/interruption is handled, and never report `COMPLETED` while unverified partitions remain.

### 8.3. Limit "In-Flight" Tasks with a Semaphore

You can wrap a `TaskExecutor` in an **admission gate**. Before the underlying executor accepts a task, a permit must be acquired; when the task finishes, the permit is released. Rather than cramming all 10,000 tasks into a queue, the coordinating thread pauses once in-flight tasks hit the threshold.

This is an **advanced pattern requiring thorough testing with `TaskExecutorPartitionHandler`**, not a feature automatically enabled by `queueCapacity`. It changes the submitting thread's behavior: **that thread may block inside `execute()`**, so ensure it holds no transactions or locks that could deadlock.

~~~java
final class AdmissionLimitedTaskExecutor implements TaskExecutor {
    private final TaskExecutor delegate;
    private final Semaphore permits;

    AdmissionLimitedTaskExecutor(TaskExecutor delegate, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.delegate = delegate;
        this.permits = new Semaphore(maxInFlight, true);
    }

    @Override
    public void execute(Runnable task) {
        try {
            permits.acquire(); // Wait for a slot; may be interrupted.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new TaskRejectedException(
                    "Interrupted while waiting for partition admission", ex);
        }

        // Ensure release happens exactly once, even if delegate runs inline.
        AtomicBoolean released = new AtomicBoolean(false);
        try {
            delegate.execute(() -> {
                try {
                    task.run();
                } finally {
                    releaseOnce(released);
                }
            });
        } catch (RuntimeException ex) {
            releaseOnce(released); // If delegate rejects before running.
            throw ex;
        }
    }

    private void releaseOnce(AtomicBoolean released) {
        if (released.compareAndSet(false, true)) {
            permits.release();
        }
    }
}
~~~

With a **dedicated executor** of `core=max=4`, `queueCapacity=4`, and `maxInFlight=4`, only four tasks are submitted until one finishes. A finishing worker may release its permit slightly before its pool thread returns to idle; the 4-slot queue absorbs that brief handoff window. Do not treat this formula as safe for a pool shared by other producers; design a **system-wide** budget instead.

**Limitations of this example:**

- No wait timeout on permit acquisition aside from interruption. Production systems may use `tryAcquire(timeout)`, cancellation policies, and wait-time metrics.
- If the wrapper is shared across jobs, permits form a **shared** pool without per-tenant fairness guarantees.
- If worker code hangs indefinitely, its permit is never returned until the task ends or is canceled; add business-level timeouts and health checks.
- `TaskExecutorPartitionHandler` must be integration-tested with the wrapper to verify orchestration and restarts inside the real app environment, not just unit-testing the wrapper alone.
- All data sources, `StepExecution` records, and writers must tolerate worker retries/restarts; a semaphore only bounds concurrency and **does not** provide exactly-once business effects.

## 9. RejectedExecutionHandler: Which Policy to Choose?

When an executor reaches its limits, JDK `ThreadPoolExecutor` invokes a **`RejectedExecutionHandler`**. Common policies:

| Policy | Saturation Behavior | Assessment for `TaskExecutorPartitionHandler` |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` (Spring may wrap as `TaskRejectedException`) | **Preferred default without explicit admission**: explicit error, never drops tasks silently |
| `CallerRunsPolicy` | Runs the task on the thread calling `execute()` if the pool is still active | Throttles the submitter, but runs a worker on the **manager thread**; must audit context and deadlocks |
| `DiscardPolicy` | Silently drops the rejected task without throwing | **Unsuitable**: partitions can vanish or result-collection logic can hang |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries the new one | **Unsuitable**: can discard work the manager believes was already submitted |

### Why CallerRunsPolicy Is Not Always a Safe Answer

When saturated, `CallerRunsPolicy` runs the worker step **directly on the submitting thread**. That:

- alters the thread model, stack, and how long the manager blocks inside `execute`;
- can move DB operations, MDC, security contexts, and transactions onto an unexpected thread;
- can cause deadlocks if the coordinating thread holds locks or resources needed by the worker;
- causes pool thread metrics to under-report active workers because one task runs outside the pool.

It is **not wrong in every application**, yet must be proactively tested for correctness, thread context, shutdown, and performance. Never slap on `CallerRunsPolicy` merely to suppress `TaskRejectedException` in production.

**Especially avoid `DiscardPolicy`/`DiscardOldestPolicy`.** A task wrapping a worker `StepExecution` may already be awaited by the coordinator; silently dropping the `Runnable` can drop data or leave the manager hanging forever for a completion signal.

## 10. When a Task Is Rejected, What Happens to Already-Processed Data?

A rejected task is an **admission failure**, not "the whole job did nothing." Prior to the rejection, some partitions may have:

- started and committed multiple chunks;
- finished and persisted `StepExecution COMPLETED`;
- been mid-transaction with uncertain commit/rollback state;
- sat queued without starting.

With default settings, executor exceptions usually propagate toward the handler/manager depending on the call site; the job may fail or abort coordination. **Never infer individual worker states solely from the manager's exception.** Inspect `JobRepository` metadata, worker logs, and target data.

~~~text
T0: 16 partitions planned
T1: 4 workers running; 8 tasks queued
T2: manager submits partition13; pool rejects due to saturation
T3: some chunks from running workers may have committed
T4: investigate, stop/drain workers per runbook, inspect JobRepository
T5: fix admission root cause; restart the same JobInstance
T6: reconcile business keys and values upon completion
~~~

**Remember:** the executor's queue lives in JVM heap memory, **not a durable work queue**. `JobRepository` keeps batch metadata to support restarts by `StepExecution` status, yet which tasks remained in memory inside the queue at crash time **cannot be recovered by reading the queue**.

### Restart Rules After Saturation

1. Never manually edit `JobRepository` to mark partitions `COMPLETED`.
2. Ensure prior workers actually stopped or lost write permissions before re-dispatching the same partitions.
3. Keep partition names, boundaries, identifying `JobParameters`, and input snapshots consistent.
4. Tune executor/admission settings to prevent repeated rejections; factor in the real DB pool worker cap.
5. Use idempotent writers or dedup/compensation mechanisms to guard against replayed chunks.
6. Reconcile real target data by business key, not just `BatchStatus.COMPLETED`.

If the job uses remote partitioning, additional failure modes appear such as lost ACKs, dead workers, and redelivery. The `ThreadPoolTaskExecutor` queue in **local** `TaskExecutorPartitionHandler` does not replace a message broker queue and cannot model distributed failures.

## 11. Size Concurrency by Real Resources, Not Queue Size

In large-data jobs, effective concurrency is usually constrained by **DB connection pools, locks, I/O, CPU, or API quotas** long before the task queue becomes the limit.

For example, if the DB pool has 12 connections, other app traffic routinely needs 4 connections, and each worker may need up to two connections simultaneously depending on reader/writer/transaction setup, you cannot blindly set `maxPoolSize=12` for 12 workers without risking connection starvation. **Measure connections consumed per worker** and reserve capacity for `JobRepository`, non-batch traffic, and metadata transactions.

| Resource | Overload Symptom | How to Adjust |
| --- | --- | --- |
| CPU | CPU saturated; context switching/GC spikes | Reduce active workers or optimize processor logic |
| DB connection pool | Hikari active near max, threads waiting, timeouts | Reduce workers or raise pool size if DB genuinely supports it |
| DB locks/indexes | Lock waits/deadlocks, rising commit latency | Partition to avoid row contention; optimize transactions/SQL |
| Disk/network | IOPS saturated, rising read latency | Reduce workers, stage sensibly, favor sequential I/O |
| External API | HTTP 429s, timeouts, rate limits | Enforce per-tenant concurrency/quotas or circuit breakers |
| `JobRepository` | Metadata write contention, slow execution queries | Eliminate overly tiny partitions; scale metadata storage |

Queue bounds should **expose** saturation early and enforce clean admission, not act as a direct throttle on active database transactions. Active transaction concurrency is driven primarily by **active worker count and reader/writer design**.

## 12. Observing Pool, Queue, and Partition State

In Spring Framework, `ThreadPoolTaskExecutor` exposes measurements such as **`activeCount`**, **`poolSize`**, and **`queueSize`**. You can integrate Micrometer/Actuator or custom metrics to monitor them:

~~~java
@Component
class PartitionPoolMetrics {
    private final ThreadPoolTaskExecutor executor;

    PartitionPoolMetrics(
            @Qualifier("partitionTaskExecutor")
            ThreadPoolTaskExecutor executor) {
        this.executor = executor;
    }

    Map<String, Integer> snapshot() {
        return Map.of(
                "activeThreads", executor.getActiveCount(),
                "poolThreads", executor.getPoolSize(),
                "queuedTasks", executor.getQueueSize());
    }
}
~~~

This is a metric-sampling snippet, **not a complete dashboard model**. Choose appropriate metric names/tags and avoid attaching high-cardinality tenant IDs to every time series without a cost plan.

| Metric / Signal | Operational Meaning | Required Alert |
| --- | --- | --- |
| `activeThreads` | Tasks executing in pool at a point in time | Stuck near max for long periods while throughput drops |
| `queuedTasks` | Tasks accepted but not yet running | Queue climbs steadily or nears capacity |
| `poolThreads` | Total threads allocated by pool | Fails to scale above core despite long queue due to high `queueCapacity` |
| Rejected task count | Admission failure | **Any unexpected rejection** requires investigation |
| Partition start delay | Time from dispatch to processing start | Rising p95/p99 indicates queue starvation |
| `StepExecution` status | Which partitions are `COMPLETED`/`FAILED`/`STARTED` | Hung workers or excessive retries |
| Read/write/commit/rollback | Per-partition progress and outcomes | Mismatched counts or abnormal rollbacks |
| DB active/waiting connections | Downstream capacity | Pool exhausted even before queue fills |
| Memory/GC/CPU | Can the JVM sustain current tasks/workers? | Growing heap, stop-the-world GC, CPU saturation |

**Telemetry note:** executors do not provide a single built-in "total rejected" counter across all versions. Wrap `RejectedExecutionHandler` or add instrumentation to increment a counter before throwing. Never rely on `getQueueSize()` alone to gauge total job backlog, because unsubmitted partitions and persisted `JobRepository` states are not reflected there.

### Relationship Between States

~~~text
Snapshot of all partitions
  = completed + running + queued in executor
    + unsubmitted + failed/retrying + other states

Categorization must never double-count a partition across buckets.
Queue size is only one small slice of the full picture.
~~~

Track both **time spent submitting by the manager** and **time spent waiting in the queue** if an admission gate is used. A queue size constantly at 0 is not automatically healthy: the manager might be blocked on a semaphore, or workers might be stalled on CPU/DB.

## 13. Unit Testing: A Saturated Queue Must Signal Clearly

Do not test saturation with `Thread.sleep` and timing guesses. Use `CountDownLatch` to hold workers busy, then submit additional tasks.

JUnit 5, assuming JUnit assertions and Java concurrency imports:

~~~java
@Test
void boundedQueueRejectsWhenAllSlotsAreOccupied() throws Exception {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(1);
    executor.setThreadNamePrefix("queue-test-");
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();

    CountDownLatch started = new CountDownLatch(2);
    CountDownLatch release = new CountDownLatch(1);

    Runnable blockingWorker = () -> {
        started.countDown();
        try {
            if (!release.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test release timed out");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    };

    try {
        executor.execute(blockingWorker);
        executor.execute(blockingWorker);

        // Ensure both workers occupy the entire thread pool.
        assertTrue(started.await(10, TimeUnit.SECONDS));

        executor.execute(() -> { /* third task sits in the queue */ });
        assertEquals(1, executor.getQueueSize());

        // Fourth task is rejected, never silently dropped.
        assertThrows(TaskRejectedException.class,
                () -> executor.execute(() -> {}));
    } finally {
        release.countDown();
        executor.shutdown();
    }
}
~~~

**What this test proves:** with two busy workers and one queued task, a fourth submission is rejected by the bounded queue and `AbortPolicy`. It does not prove `JobRepository` restartability or measure throughput.

Depending on Spring version, exceptions from `ThreadPoolTaskExecutor.execute` are wrapped as `TaskRejectedException`; testing `java.util.concurrent.ThreadPoolExecutor` directly typically raises `RejectedExecutionException`. Assert the exception type at **the API your application actually calls**, rather than catching `Exception` and assuming success.

### Negative Test to Catch Misunderstood maxPoolSize

Configure `core=2`, `max=8`, `queueCapacity=100`, and submit 20 latch-blocked workers. Verify active threads at the synchronization point reach only 2 while the queue is not yet full. This test catches the mistaken assumption that `maxPoolSize=8` always runs eight active threads.

## 14. Integration Testing with TaskExecutorPartitionHandler

After unit-testing the executor, run a **real job** with `JobRepository`, `Partitioner`, and the worker step:

1. Prepare a snapshot with 16 non-overlapping data slices with known item totals and expected checksums/values.
2. Have `Partitioner` return 16 entries. Configure `core=max=4`, `queueCapacity=12`, `gridSize=16`.
3. Use a worker probe/latch to confirm at most four concurrent workers, no unexpected 17th task, and queue depth never exceeding 12.
4. Release the latch, wait for `JobExecution` to finish, and verify every worker `StepExecution` is `COMPLETED` with exact business output totals.
5. Test `queueCapacity=2` **without backpressure** while holding workers busy; verify saturation surfaces as an error rather than silently dropping partitions.
6. Test an admission gate or batched dispatch; verify zero rejections, zero deadlocks, and all partitions processed.
7. Simulate a worker failure after several committed chunks; restart the same `JobInstance` and verify zero duplicate writes.

### Probe Counting Concurrent Workers

~~~java
final class WorkerConcurrencyProbe {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    void enter() {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
    }

    void exit() {
        active.decrementAndGet();
    }

    int peakActive() {
        return peak.get();
    }
}
~~~

In worker tests, always pair `enter()`/`exit()` in `try/finally` so exceptions never skew counters. Use latches or barriers to force overlap—**never** infer concurrency purely from total elapsed runtime. This probe counts workers entering the instrumented section, not active transactions or DB connections.

### What Should Tests Assert?

| Dimension | Assertion |
| --- | --- |
| Dispatch | Created partition count, `StepExecution` count, per-partition status |
| Concurrency | `peakActive <= 4`; with suitable workload and latch, prove `peakActive == 4` |
| Queue | `queueSize <= 12`; zero rejections on normal runs |
| Data | Final business keys/values match snapshot, zero duplicates or omissions |
| Intentional failure | Step/job reflects error; never reports `COMPLETED` with unexecuted partitions |
| Restart | Partition mapping and snapshot preserved; replay never duplicates side effects |

Never treat "observed `queueSize` was 0" as proof the queue never filled. When needed, track queue **high-water marks** and rejection counters via instrumentation across the full job lifecycle.

## 15. Performance Testing and Capacity Planning

An experiment matrix for a **64-partition** workload:

| Scenario | Core / Max | Queue | Admission | Observation |
| --- | --- | --- | --- | --- |
| A: sequential | 1 / 1 | 63 | Accept all | Duration baseline, DB load |
| B: four workers | 4 / 4 | 60 | Accept all | Throughput and connection wait |
| C: small queue, no gate | 4 / 4 | 8 | None | Rejections if workers cannot drain fast enough |
| D: small queue, with gate | 4 / 4 | 4 | Max in-flight 4 | Avoids large backlog; measure manager wait time |
| E: eight workers | 8 / 8 | 56 | Accept all | CPU, DB locks, GC, throughput |

The large queue values in A/B/E are **strictly to benchmark the simple accept-all-64-partitions baseline**. They are not recommended defaults when `P` reaches tens of thousands. Keep snapshots, processor/writer logic, transactions, hardware, and external load as constant as possible across runs.

### Calculating Throughput and Wait Time

Track:

- `itemsPerSecond = valid processed items / execution duration` per business definition.
- `partitionQueueWait = workerStartTime - submitAcceptedTime` if instrumentation has sufficient precision.
- `partitionDuration` per `StepExecution`; focus on **the slowest partition**.
- Time the manager spends blocked on admission, task rejection counts, and active permits.
- Total job duration including **partition preparation, scheduling, worker processing, aggregation**, and reconciliation.

**Example:** four workers each process one partition steadily in 2 minutes; for 64 roughly even partitions, ideal worker time is ~32 minutes plus overhead. Raising the queue from 8 to 60 **never shrinks** that ideal 32 minutes if worker count stays unchanged. Conversely, scaling to eight workers can cut runtime if CPU/DB/I/O have headroom, or slow down if the DB pool saturates.

## 16. Production Runbook Checklist When the Queue Fills

When `TaskRejectedException` appears or the queue hits capacity, do not immediately raise the queue size. Follow this workflow:

1. **Determine scope:** identify which `JobExecution`/manager `StepExecution` failed, how many entries `Partitioner` returned, and whether the executor is dedicated or shared.
2. **Capture point-in-time metrics:** `core/max/queueCapacity`, active count, queue size, running worker durations, and co-running jobs.
3. **Separate submission rate from processing rate:** did the manager burst everything at once or use admission control? Are workers stalled on CPU, DB, disk, API, or locks?
4. **Inspect accepted tasks:** check which `StepExecution` rows are running/committed vs. unstarted; never assume nothing ran.
5. **Stabilize the system:** adjust concurrency/backpressure or group partitions; never mutate mappings of a `JobInstance` mid-restart.
6. **Recover safely:** wait for/stop workers per runbook, restart via `JobRepository` and idempotent writers, reconcile data.
7. **Prevent recurrence:** alert on queue high-water marks, rejections, queue wait, throughput, and downstream saturation.

Never edit Spring Batch metadata tables to "skip past" an unexecuted partition. If admission errors happen alongside DB errors, diagnose the root cause; enlarging the queue may just delay the next outage.

## 17. Common Configuration Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Set `max=16` yet only 2 workers run | `core=2` with large queue prevents scaling past core | Consider `core=max` for target concurrency; measure active threads |
| `TaskRejectedException` when `P` is large | Small queue; handler submits faster than workers free slots | Lower `P`, add admission gate, batch handler, or size budget properly |
| Job slow yet `queueSize` near 0 | Coordinator thread blocked on gate, or workers lack work | Measure admission wait/`StepExecution`, not queue alone |
| Heap climbs steadily with tens of thousands of partitions | Accumulated queue/metadata/futures; `Partitioner` too fine-grained | Group partitions; limit in-flight tasks |
| Tasks vanish without errors | `DiscardPolicy` used or handler swallows exceptions | Remove silent-discard; inspect `JobRepository` and reconcile |
| Workers execute on the manager thread | `CallerRunsPolicy` triggered | Audit thread context, locks, tracing; adopt explicit admission |
| Job rejected tasks yet target data exists | Other partitions committed before rejection | Use restart/idempotency and reconciliation; never wipe blindly |
| Raising queue does not raise throughput | Workers or DB are the bottleneck | Optimize the bottleneck instead of enlarging the queue |
| DB pool exhausted when adding workers | `W` chosen by CPU cores while ignoring connections/transactions | Measure active connections and reserve headroom for `JobRepository` |
| Unable to recover after JVM crash | Assumed executor queue was a durable queue | Rely on `JobRepository`, immutable mappings, checkpoints, and idempotent writers |
| Queue fills only when multiple jobs overlap | Shared `TaskExecutor` lacks a system-wide budget | Dedicated executors or shared admission/quotas |

## 18. Practice Lab and Completion Criteria

**Practice lab:** create a job with 32 non-overlapping partitions, each reading from a stable snapshot and writing results by unique business key. Use local `TaskExecutorPartitionHandler` on a `ThreadPoolTaskExecutor`.

Execute step by step:

1. **Queue control test:** build a pool with `core=max=2`, `queueCapacity=1`; block two tasks with a latch and prove the fourth submission fails with an explicit exception.
2. **Baseline job:** run 32 partitions with a four-thread pool and queue 28; measure active workers, queue high-water mark, total duration, and waiting DB connections.
3. **Reproduce rejection:** drop queue to 4 while holding workers with a latch; verify the manager never reports success while partitions remain unexecuted.
4. **Add admission control:** cap concurrent submissions with a permit wrapper or batched handler; verify zero rejections and zero deadlocks.
5. **CallerRunsPolicy negative test:** enable this policy in a test environment, log thread names, and confirm workers can execute outside the pool.
6. **Failure/restart:** throw a worker error after a few committed chunks, restart the same `JobInstance`, and confirm `StepExecution` rows and final data are accurate.
7. **Performance:** test four and eight workers on the same dataset, observing throughput, queue wait, DB pool, GC, CPU, and slowest partition duration.

### Pre-Deployment Checklist

- [ ] `Partitioner` returns a known/measured entry count; `gridSize` is not mistaken for an executor cap.
- [ ] `corePoolSize`, `maxPoolSize`, `queueCapacity`, and rejection handler are explicitly configured.
- [ ] A strategy handles large partition counts: grouping, bounded admission, or stateful batching.
- [ ] `DiscardPolicy`/`DiscardOldestPolicy` are never used to hide saturation.
- [ ] `CallerRunsPolicy` (if chosen) has been tested for manager-thread execution, transaction/context propagation, shutdown, and deadlocks.
- [ ] Workers, readers, writers, DB pool, and `JobRepository` are bounded to real capacity.
- [ ] Snapshots, partition names, identifying `JobParameters`, and checkpoints stay stable on restart.
- [ ] Writers are idempotent and non-transactional side effects carry deduplication keys.
- [ ] Metrics cover active threads, queue depth, rejections, admission wait, `StepExecution`, and downstream saturation.
- [ ] Saturation unit tests, job integration tests, worker failures, restarts, and data reconciliations pass.

**Key takeaway:** `queueCapacity` is **the threshold for tasks waiting inside the executor**, not "how many partitions can safely be processed" and not an automatic backpressure mechanism. With `TaskExecutorPartitionHandler`, align **actual partition count, thread caps, bounded queues, explicit rejection policies, and controlled admission**. Data correctness still rests on `StepExecution`, stable snapshots, transactions, and replay-safe writers; performance must be confirmed by CPU/DB/I/O metrics rather than merely resizing the queue.
