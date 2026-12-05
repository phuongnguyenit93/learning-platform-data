# Limiting In-Flight Chunks in Spring Batch: Backpressure to Scale Without Overload

When scaling Spring Batch from a sequential Step to 8–32 worker threads or to remote chunking, the first question is often: **"How many workers do we need to process faster?"** Yet if the manager generates chunks faster than writers and the database can commit, the number of pending chunks can grow continuously. The result is memory exhaustion, connection pool starvation, rising timeouts, large broker backlogs, and retries generating even more load.

The lesson **"Limiting In-Flight Chunks"**, in the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focuses on controlling **the number of chunks admitted into the pipeline that have not yet completed**, rather than merely enlarging the thread pool. This supports the module's overall goal: scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks; preserving thread safety and retry/restart semantics; and operating within real resource limits.

**Core conclusion:** *Limiting in-flight chunks bounds the amount of unfinished work, not just the number of running threads.* For it to work, the gate must be placed **before generating extra work that cannot fit in memory**, and slots must be released only according to an accurate completion definition.

After this lesson, you will be able to:

- Define and measure **in-flight chunks**, distinguishing them from active workers, queued tasks, and committed chunks.
- Estimate capacity using throughput, latency, RAM, DB pools, and pending request counts.
- Use a **bounded executor** and **semaphore-based admission control** with proper lifecycle handling, avoiding permit leaks.
- Understand `TaskExecutor` limits in multi-threaded Steps and changes around `throttleLimit` in Spring Batch 5.x.
- Apply backpressure to local partitioning, remote partitioning, and especially remote chunking request/reply flows.
- Handle overload, timeouts, broker redelivery, stop/restart, and job correctness.
- Write tests, metrics, dashboards, alerts, and runbooks for production operations.

## 1. What Is an In-Flight Chunk?

A *chunk* in Spring Batch is the unit of processing a group of items in a chunk-oriented Step: reading items, processing, writing, and completing the transaction per lifecycle. *In-flight* describes the state of **work that has been accepted into the pipeline but has not yet been confirmed complete under the contract**.

For example, a local system with 4 worker threads and 8 tasks in the queue:

```text
Accepted 12 chunk tasks
   ├── 4 chunks currently running
   └── 8 chunks waiting in queue
       = 12 unfinished chunks
```

Under the **accepted-but-not-completed** definition, all 12 are in-flight; not just the 4 currently running chunks.

With remote chunking:

```text
Manager has sent 20 ChunkRequests
  - 5 requests currently processed by workers
  - 7 requests sitting on the broker or prefetched by workers
  - 8 requests awaiting replies / in an uncertain state

Without valid completion replies or reconciliation:
  manager-side in-flight = 20
```

These numbers are illustrative, and the 3 buckets above may need finer breakdown depending on the broker contract. Ensure you **never double-count a request in two buckets** when summing totals.

### Definitions to Document in Operational Docs

There are at least three quantities:

| Quantity | Definition | What Is It Useful For Controlling? |
| --- | --- | --- |
| **Active chunk executions** | Chunks actively executing read/process/write or waiting on commit in workers | CPU, DB pool, concurrency |
| **Queued chunk tasks** | Chunks accepted into the executor/broker but not yet started | RAM, queue delay, backlog risk |
| **Outstanding/in-flight chunks** | Chunks admitted/dispatched that have not yet reached contractual completion | Bounding unfinished work |

A system can have **in-flight=100 while active=8**. Adding threads will not improve throughput if the database is already lock-bound. More importantly, **bounding local queues without bounding outstanding remote requests** can still flood the broker with too much work.

## 2. When Does a Chunk Begin and End Being In-Flight?

The right boundary depends on the architecture:

### Multi-Threaded Step in the Same JVM

- **Begins:** when a chunk task is **admitted** for submission to the executor, before entering the queue.
- **Ends:** when the task finishes normally or completes exceptionally after the framework handles the outcome per lifecycle; never release the permit while the task is still running.
- **Avoid:** using read item counts to close a slot, since the writer/commit may still be executing.

### Remote Chunking

- **Begins:** when the manager creates and admits a logical `ChunkRequest` for dispatch.
- **Ends:** when the manager confirms the corresponding outcome after receiving and processing a valid reply, or after a terminal failure/reconciliation procedure proves the request is no longer pending.
- **Avoid:** releasing the slot immediately when `send()` returns or when the broker ACKs the publish. Transport ACK does not mean the worker committed and the manager accepted the outcome.

### Remote Partitioning

The natural unit of work is usually a **worker `StepExecution`/partition**, not each individual chunk dispatched by the manager. Inside each worker, chunks are managed by the worker's local Step. You can bound both the number of executing partitions **and** per-worker chunks/connections, but never label every partition a chunk.

**Units are part of the operational API.** Naming a metric `batch_inflight_chunks` for remote partitioning while measuring worker `StepExecution`s causes confusion; use a separate `partition_inflight` metric.

## 3. Pipeline Diagram and Where to Place Backpressure

```mermaid
flowchart LR
    I["Input / Reader"] --> A{"Admission control\nslot free?"}
    A -- "No" --> WAIT["Bounded wait\nor reject/slow producer"]
    WAIT --> A
    A -- "Yes" --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> DB[("Writer DB / API")]
    W --> C["Completion / commit result"]
    C --> RELEASE["Release slot"]
    RELEASE --> A
```

Placing admission **after the manager has already read and buffered thousands of chunks in RAM** can be too late. The producer must be slowed **before continuing to materialize extra chunk payloads** with nowhere to store them.

A sound architecture typically combines **two layers of limits**:

1. **Concurrency limit:** protects truly active execution, e.g., at most 8 writer chunks hitting the database.
2. **Backlog/in-flight limit:** protects total accepted-but-unfinished chunks, e.g., at most 16 tasks comprising 8 running and 8 queued.

Independent bounds also apply to **items/bytes per chunk**, reader buffer sizes, HTTP connection pools, broker prefetch, and overall job concurrency.

## 4. Why Does Increasing Only the Thread Pool Cause Overload?

Suppose the writer takes an average of 500 ms to complete a chunk, worker concurrency=8, and the manager can generate chunks faster:

- Theoretical initial completion capacity ~ 16 chunks/s if all 8 workers stay busy at 0.5 s latency.
- The manager can generate 60 chunks/s.
- Without admission bounds, backlog grows by roughly ~ 44 chunks/s in this illustrative state.
- After 60 seconds, roughly 2,640 chunks can be pending, excluding retries and redeliveries.

These numbers only illustrate a steady interval; in reality, latency climbs as the DB overloads, so completion rate can even drop.

**Common symptoms:**

- Heap, allocation rate, and GC pressure rise.
- Task queues, broker lag, and unacknowledged messages grow.
- Queue wait p95/p99 climbs even while executor CPU stays below 100%.
- DB connection pool pending waits and lock waits increase.
- Transaction timeouts; retries generate extra requests that worsen infrastructure congestion.
- Stop/restart drags on because many in-flight items have uncertain outcomes.

Backpressure prevents *unbounded accumulation*, though it does not fix missing SQL indexes or non-idempotent writer side effects.

## 5. Little's Law and In-Flight Limits

In a steady-state system, **Little's Law** relates concurrency, throughput, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work units inside the system.
- \(\lambda\): average completion throughput (chunks/s).
- \(W\): average time a chunk spends inside the measured boundary (s).

For example, targeting 24 chunks/s with an average admit-to-completion latency of 0.5 s:

\[
L = 24 \times 0.5 = 12\text{ chunks}
\]

Roughly 12 outstanding chunks is a **starting point for benchmarking**. It is not a guarantee that setting limit=12 achieves 24 chunks/s: DB pools, chunk skew, transaction locks, and startup overhead can push throughput lower.

**Use matching measurement boundaries:** if \(W\) measures only writer execution time while \(L\) includes queued chunks, the formula is misapplied. To size total in-flight, measure **admit → terminal completion** latency including queue delay.

### Considering p95/p99

Little's Law applies to **averages** under steady state. You can use p95 latency as a signal to set a conservative cap against spikes, but **do not plug p95 into \(W\) and claim the equation remains exact**. Measure p50/p95/p99 to inspect tail latency and queueing.

## 6. Bounding In-Flight by Memory and Chunk Size

Not all chunks are equal in size. If each chunk holds 200 items averaging 2 KiB/item in RAM, estimated payload is 400 KiB/chunk:

\[
M_{\text{payload}} \approx N_{\text{inflight}}
\times \text{chunkSize} \times \text{avgItemBytes}
\]

With \(N=16\):

\[
M_{\text{payload}} \approx 16 \times 200 \times 2\,\mathrm{KiB}
\approx 6.25\,\mathrm{MiB}
\]

**This covers only the hypothetical raw payload**; it omits object headers, collections, serializer copies, JDBC buffers, reader prefetch, HTTP requests, retry state, thread stacks, broker client buffers, and GC overhead. For large Java object graphs, actual footprint can be considerably higher.

### Uneven Chunk Sizes

If 1% of chunks carry massive payloads, bounding solely by **chunk count** is insufficient. You can add:

- `maxItemsPerChunk` or a byte-size cap when building requests.
- Admission using **weighted permits / byte budgets** instead of 1 permit per chunk.
- Bounding total in-flight bytes at the manager and prefetched bytes at workers.
- Streaming/manifest pointers for large payloads instead of serializing huge object graphs into `ExecutionContext`.
- Checking worst-case/percentiles, not just averages.

**A small chunk count does not guarantee low memory.** A single chunk loading a 2 GiB file into RAM can still cause an OOM.

## 7. Limits Must Work Together

| Resource Layer | Common Setting | If Only This Layer Is Bounded |
| --- | --- | --- |
| Worker concurrency | Executor core/max pool size | Queue can still grow |
| Executor queue | Finite `queueCapacity` | Producer keeps submitting until full, then gets rejected |
| Outstanding chunk tasks | Semaphore/window before submit | Creates backpressure toward the producer |
| Chunk size | `chunk(n)` | Shrinks items per chunk, does not bound outstanding chunks |
| JDBC connection pool | `maximumPoolSize` | Workers may block long and hold RAM |
| Broker prefetch | Consumer prefetch/receive batch size | Manager can still publish unboundedly |
| Broker queue retention | TTL/size policies | Does not replace producer-side admission |
| Remote request window | Manager caps uncompleted requests | Needs ack/reply tracking and timeout recovery |
| Job/partition concurrency | Active `StepExecution` count | Does not bound chunks/task queues inside workers |
| Global cluster capacity | Shared quota/admission | Independent per-JVM limiters can sum past DB budget |

**Mental rule:** end-to-end capacity is bounded by the **narrowest bottleneck**. For example, with 16 chunk workers but a DB pool allocating only 6 connections to that job, adding workers mainly leaves threads waiting for connections and raises tail latency.

## 8. Bounded Queue Does Not Equal Safe Bounded In-Flight

A `ThreadPoolTaskExecutor` with `corePoolSize=8`, `maxPoolSize=8`, `queueCapacity=8` holds at most roughly 16 accepted tasks in the executor at once. What happens when task #17 is submitted?

- With **AbortPolicy**, the executor rejects the task; errors must be handled properly.
- With **CallerRunsPolicy**, the submitting thread executes the task itself; this creates feedback but **changes the execution thread and producer latency**.
- With **Discard/DiscardOldest** policies, tasks can vanish silently — **unacceptable** for batch jobs requiring correctness.
- With an **unbounded submission buffer before the executor**, the executor queue no longer controls total outstanding work.

**Separate two goals:** bounding executor resources and ensuring no work is dropped. In Spring Batch, never turn queue overflow into "skip the chunk" unless that is an explicitly defined and proven business policy.

## 9. Local Solution: Gating Before Submit with a Semaphore

A `Semaphore` can cap accepted-but-unfinished chunk tasks within **a single JVM**. Idea:

1. Producer acquires 1 permit **before submitting**.
2. If no permits remain, it **waits** per policy; the producer stops pumping tasks into the queue.
3. When the task finishes normally or exceptionally, **release** exactly once.
4. If the executor rejects the submission, release the acquired permit.
5. Export outstanding metric = capacity − availablePermits.

```mermaid
sequenceDiagram
    participant P as Chunk submitter
    participant S as Semaphore
    participant Q as Bounded executor
    participant W as Worker
    P->>S: acquire()
    alt Permit available
        S-->>P: Permit granted
        P->>Q: execute(chunk task)
        Q->>W: Run task
        W->>W: Read/process/write/commit lifecycle
        W->>S: release exactly once (finally)
    else No permit left
        S-->>P: Block or reject per policy
        Note over P: No unbounded backlog created
    end
```

### Key Constraints

- Place the limiter **right where the framework submits tasks**, not merely in front of a log or listener.
- Never call `acquire()` after reading thousands of chunks into a collection.
- Avoid blocking inside a DB transaction holding locks/connections while waiting on the very workers that need those resources.
- One extra `release()` breaks the bound. One missing release stalls the pipeline.
- If an executor policy drops tasks without throwing, the task's `finally` **never runs**, so silent discard must be forbidden.
- When shutdown cancels queued tasks without running them, dedicated cleanup/cancellation handling is needed; a demo wrapper does not replace a full lifecycle manager.

## 10. Java: TaskExecutor Limiting Outstanding Tasks

The example below uses Spring `TaskExecutor` and a semaphore. It wraps **tasks received by the executor**, not arbitrary external off-JVM requests by default. It illustrates local multi-threaded Steps or `TaskExecutorPartitionHandler` when submissions actually flow through this executor.

```java
package example.batch.backpressure;

import java.util.Objects;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.TaskRejectedException;

public final class PermitBoundTaskExecutor implements TaskExecutor {
    private final TaskExecutor delegate;
    private final Semaphore permits;
    private final int capacity;

    public PermitBoundTaskExecutor(
            TaskExecutor delegate, int maxOutstandingTasks) {

        if (maxOutstandingTasks <= 0) {
            throw new IllegalArgumentException(
                    "maxOutstandingTasks must be positive");
        }
        this.delegate = Objects.requireNonNull(delegate);
        this.capacity = maxOutstandingTasks;
        this.permits = new Semaphore(maxOutstandingTasks, true);
    }

    @Override
    public void execute(Runnable task) {
        Objects.requireNonNull(task);

        try {
            permits.acquire();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new TaskRejectedException(
                    "Interrupted waiting for batch capacity",
                    interrupted);
        }

        // Guard against double release, even when execute() runs inline
        // and an exception from the task propagates back to the submitter.
        AtomicBoolean released = new AtomicBoolean(false);

        Runnable wrapped = () -> {
            try {
                task.run();
            } finally {
                releaseOnce(released);
            }
        };

        try {
            delegate.execute(wrapped);
        } catch (RuntimeException | Error failure) {
            // If delegate rejects task before running: return permit.
            // If delegate runs inline and propagates error:
            // AtomicBoolean prevents a second release.
            releaseOnce(released);
            throw failure;
        }
    }

    private void releaseOnce(AtomicBoolean released) {
        if (released.compareAndSet(false, true)) {
            permits.release();
        }
    }

    public int capacity() {
        return capacity;
    }

    public int outstandingTasks() {
        return capacity - permits.availablePermits();
    }
}
```

### Four Things This Example Solves

1. **Blocks the producer** once `maxOutstandingTasks` tasks are unfinished.
2. **Never exceeds the permit budget** due to double-releasing on synchronous exception paths.
3. **Releases the permit when a task ends exceptionally** via `finally`.
4. **Releases the permit when the executor rejects** an unexecuted submission.

### Four Limitations of This Example

1. It is an **in-memory limiter for a single JVM**, not a global distributed semaphore.
2. If the executor uses a **silent discard** policy or shutdown cancels queued tasks without running `wrapped`, permits can leak permanently. Production code must block admission during shutdown and explicitly reconcile dropped/cancelled tasks.
3. If `task.run()` hangs indefinitely, the permit is held indefinitely; timeouts, cancellation, health checks, and recovery policies are required. Never release a permit early while the task continues executing.
4. `outstandingTasks()` measures only tasks passing through this wrapper, excluding buffers/queues at other layers. To cap **logical chunks**, confirm each task maps to one chunk unit in your actual integration.

**Never use a `static Semaphore` pretending to enforce a "global budget" across multiple JVMs.** Other processes cannot see that counter.

## 11. Configuring an Executor with Bounded Queue and Explicit Policy

`ThreadPoolTaskExecutor` needs a finite queue; keep `corePoolSize=maxPoolSize` for an easy-to-reason-about concurrency model.

```java
package example.batch.backpressure;

import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ChunkExecutorConfiguration {

    @Bean(name = "physicalChunkExecutor")
    public ThreadPoolTaskExecutor physicalChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }

    @Bean(name = "boundedChunkExecutor")
    public TaskExecutor boundedChunkExecutor(
            @Qualifier("physicalChunkExecutor")
            ThreadPoolTaskExecutor physical) {

        // 8 running + 8 queued at most through this wrapper.
        return new PermitBoundTaskExecutor(physical, 16);
    }
}
```

**Mechanism:** with at most 16 accepted tasks and each task releasing its permit on completion, submitters must wait. The executor's queue also accepts at most 8 waiting tasks.

**Do not assume 8 chunks will always run simultaneously.** A Spring Batch Step may impose **Step-level throttling**, or transaction managers and I/O resources may constrain concurrency further. Always **measure actual active concurrency on your exact version and config**.

### Why Use AbortPolicy?

`AbortPolicy` surfaces an explicit error if executor limits are exceeded or the executor has shut down. With the synchronous wrapper set to 16 permits / 16 slots, steady operation makes the producer wait before queue overflow; during shutdown or races, rejections can still happen. The key is that failures are **surfaced**, never silently dropping chunks.

### Why Not Default to CallerRunsPolicy?

`CallerRunsPolicy` can provide backpressure in simple pipelines, yet in Batch it can run chunk tasks on the **submitting/coordinating thread**. That can affect Step context, transactions, listener assumptions, and manager latency. Use it only after testing the exact contract; never assume it preserves correctness automatically.

## 12. Wiring TaskExecutor into a Multi-Threaded Chunk Step

A chunk-oriented Step in Spring Batch 5.x can configure a `TaskExecutor`:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step parallelImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawOrder> reader,
        ItemProcessor<RawOrder, NormalizedOrder> processor,
        ItemWriter<NormalizedOrder> writer,
        @Qualifier("boundedChunkExecutor") TaskExecutor chunkExecutor) {

    return new StepBuilder("parallelImportStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(chunkExecutor)
            .build();
}
```

`RawOrder`, `NormalizedOrder`, reader, processor, and writer are application components—not a standalone runnable project. **The essential detail is wiring the bounded executor here.**

### Crucial: Thread Safety and Restartability

Attaching a `TaskExecutor` does not make stateful `ItemReader`s thread-safe:

- Multiple chunk threads may share **one `StepExecution` and `StepExecutionContext`**.
- `JdbcCursorItemReader`, `FlatFileItemReader`, or custom cursor-based readers may not support concurrent reads.
- `@StepScope` scopes beans per **StepExecution**, not per thread; it does not hand a separate reader to each chunk thread.
- `synchronized read()` prevents read races, yet **does not guarantee commit ordering**.
- If chunk B commits before chunk A, a single-cursor checkpoint can skip item A after a crash/restart.

Therefore, before using a multi-threaded chunk Step for workloads requiring strict restartability, verify **reader/writer concurrency contracts**, and consider **partitioning with dedicated worker StepExecutions/readers** whenever independent checkpointing is needed.

## 13. Spring Batch 5.x: Do Not Rely Solely on throttleLimit

In older guides, you may see:

```java
// Historical API; throttleLimit is deprecated in Spring Batch 5.
.taskExecutor(taskExecutor)
.throttleLimit(8)
```

In Spring Batch 5.x, `throttleLimit` is deprecated and the framework documentation points to **custom `RepeatOperations`/`stepOperations`** when replacing the default throttle mechanism. Therefore:

- Do not treat `throttleLimit(8)` as a long-term backpressure strategy.
- Do not assume `TaskExecutor.maxPoolSize=8` guarantees the Step runs 8 chunks concurrently.
- **Executor outstanding-task limits** and **Step-managed repeat/submit limits** can coexist.
- If you need concurrency beyond current internal defaults, study and configure `RepeatOperations` for your **pinned version** and load-test its behavior.
- If you do not need to exceed internal defaults, a permit wrapper + bounded queue enforces admission right at the executor; still measure in practice.

**Never write custom `RepeatOperations` by tweaking a few callbacks without understanding restart and exception propagation.** This is core Step infrastructure directly affecting commit/retry/rollback; write dedicated integration tests before production rollout.

## 14. When Is a Bounded Executor Still Not Enough?

Suppose the manager reader pre-loads 10,000 chunks into a `List<Chunk<?>>` before submitting each chunk to a semaphore-guarded executor. The executor indeed has only 16 outstanding tasks, **yet 9,984 chunks already sit in RAM**.

```text
Anti-pattern:
  List<Chunk> allChunks = readEverythingFirst();
  for (Chunk chunk : allChunks) {
      boundedExecutor.execute(() -> write(chunk));
  }

Memory still grows proportionally to the entire input.
```

Defenses:

- Ensure admission happens **before materializing** unmanaged payloads.
- Keep producers/readers demand-driven; avoid unbounded prefetching.
- Apply bounded queues to middleware/adapter buffers upstream of the executor as well.
- Separate lightweight chunk metadata from heavy payloads where architecture permits.
- In remote chunking, **stop reading/building new `ChunkRequest`s** when the request window is full.

When a wrapper only gates tasks at the Step engine, inspect the **reader/framework execution path** to verify whether chunk materialization occurs before or inside the task, rather than assuming you can block anywhere.

## 15. Stop, Failure, and Shutdown: How Should Slots Be Closed?

`finally { permits.release(); }` releases a slot when the task **returns control**, not when the Job reports `COMPLETED`. For local tasks, that is the wrapper's natural boundary. Yet three tricky cases arise:

| Situation | Slot | Correct Action |
| --- | --- | --- |
| Task succeeds | Released exactly once | Continue admitting new chunks |
| Task throws exception | Released in `finally`; framework handles failure | Never swallow exception |
| Executor rejects submission | Released and exception propagated | Never silently drop task |
| Running task is interrupted | Released **when the task actually finishes** | Never release just because interrupt was sent |
| Queued task removed by `shutdownNow()` | Wrapper `run()` never executes → unreleased | Shutdown controller must reconcile queued tasks |
| JVM crash | In-memory permits vanish with process | `JobRepository`/transactions govern restart; never infer committed output from RAM |
| Task deadlocks/hangs | Permit held until outcome resolves | Bounded timeouts/health checks/cancellation; never force-release while task may still write |

Never call `permits.release()` from a timer simply because a task ran past 30 seconds if the task **is still writing to the DB**. Releasing the permit early lets the producer admit parallel work alongside the old task, breaking the cap and risking duplicate processing.

## 16. Local Partitioning: Bounding Worker Step Executions

In local partitioning, the manager splits one Step into multiple worker `StepExecution`s, each with its own `ExecutionContext`. `TaskExecutorPartitionHandler` can use a `TaskExecutor` to run worker Steps, so a bounded `TaskExecutor` helps bound **outstanding worker-step tasks**.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner creates logical ranges"]
    P --> Q["Bounded TaskExecutor\nmax outstanding worker tasks"]
    Q --> W1["workerStep:range-000"]
    Q --> W2["workerStep:range-001"]
    Q --> W3["workerStep:range-002"]
    W1 --> DB[("Output DB")]
    W2 --> DB
    W3 --> DB
    W1 --> REPO[("JobRepository contexts")]
    W2 --> REPO
    W3 --> REPO
```

**The limited unit here is a worker `StepExecution`**, not necessarily each chunk. Each worker Step can commit hundreds of chunks over its lifetime. If the worker Step itself uses multi-threaded chunks, multiple concurrency layers need separate bounds.

### GridSize and Concurrency Differ

`gridSize` typically influences how many partitions the `Partitioner` is hinted to create / the handler manages; **it is not a promise of concurrent threads**. For example:

- `gridSize=64`: may produce 64 logical partitions.
- 8-thread executor pool: at most 8 worker `StepExecution`s execute concurrently.
- Contexts for 64 partitions still create `JobRepository` metadata overhead.
- Each worker having chunk size 200 does not mean the manager holds 64×200 items in RAM.

Keep **partition name → logical input range/bucket** stable across restarts. Never change hash bucket counts merely to tweak concurrency if `COMPLETED` partitions must still be recognized.

## 17. Remote Partitioning: Bound by Worker Capacity and Broker

In remote partitioning, the manager sends `StepExecutionRequest`s and worker JVMs run worker `StepExecution`s. Backpressure must consider:

- **Active/dispatched worker `StepExecution` count**.
- **Actual processing capacity** of the worker cluster.
- Broker queue depth/prefetch and consumer concurrency.
- Worker DB connection pools, CPU, and memory.
- Timeout/redelivery policies and `StepExecution` results in `JobRepository`.

If the manager dispatches 500 partitions while the cluster has only 10 worker slots, hundreds of requests pile up in the broker. If the broker has adequate disk and retention, some backlog may be acceptable by design, yet you must set thresholds and a way to throttle the producer; do not assume message count automatically equals concurrency.

**Each `StepExecution` has a durable identity and state.** An in-memory semaphore in the manager only throttles dispatch while the manager lives; restarts must rely on `JobRepository`/broker/dedup protocols to tell which partitions finished, never old permits.

## 18. Remote Chunking: Why Bound Outstanding Requests?

In typical remote chunking:

1. Manager reads items and builds `ChunkRequest`s.
2. Requests are published to the broker.
3. Workers receive chunks, run processor/writer, and commit inside worker transactions.
4. Workers send `ChunkResponse`s.
5. Manager processes responses and advances/records progress per Step protocol.

```mermaid
sequenceDiagram
    participant M as Manager Reader
    participant G as In-flight window
    participant Q as Request broker
    participant W as Worker
    participant D as Worker DB
    participant R as Reply broker
    M->>G: acquire logical request slot
    G-->>M: granted (if available)
    M->>Q: Publish ChunkRequest with identity/correlation
    Q->>W: Deliver request
    W->>D: Process/write/commit
    W->>R: Send ChunkResponse
    R->>M: Reply
    M->>M: Correlate + accept terminal outcome
    M->>G: release slot after valid terminal outcome
```

### Why Not Release on Publish?

A successful `send()` only proves middleware **accepted transmission/receipt** per protocol, not that a worker processed it. Releasing the slot immediately lets the manager publish unbounded requests faster than the cluster can process them.

### Why Not Release on Every Timeout?

If a worker already committed but the reply was lost, request state is **uncertain**. Releasing the permit and treating the request as lost can make the manager forget an unrecorded chunk; publishing another request can cause inconsistent skips/restarts.

On timeout, transition the request to **UNKNOWN/RECONCILE/RETRY** per protocol; release the slot only after a clear outcome decision or idempotent reassignment, never just because a timer expired.

## 19. Managing a Remote In-Flight Window as a State Machine

A conceptual model has these states:

```mermaid
stateDiagram-v2
    [*] --> ADMITTED
    ADMITTED --> SENT: Publish accepted
    ADMITTED --> FAILED: Definitely unsent
    SENT --> REPLIED: Matching reply received
    SENT --> UNKNOWN: Reply timeout / worker lost
    UNKNOWN --> SENT: Retry/recover per protocol
    UNKNOWN --> RECONCILED: Query business state / durable ledger
    REPLIED --> COMPLETED: Outcome confirmed
    REPLIED --> FAILED: Terminal failure
    RECONCILED --> COMPLETED: Outcome confirmed
    RECONCILED --> FAILED: Failure outcome confirmed
    COMPLETED --> [*]
    FAILED --> [*]
```

**Definition of terminal failure:** the request is no longer executing / has no unknown outstanding side effects or has an explicit recovery plan; not merely a network timeout.

For a request in `UNKNOWN`, determine:

- Might it have already committed to the DB?
- Might the broker redeliver it?
- Which worker was handling the request?
- Did the manager receive the reply without persisting its checkpoint yet?
- Does a unique business operation key exist for deduplication?

**Never implement a durable state machine solely with a `ConcurrentHashMap`.** An in-memory map vanishes on manager crash; `JobRepository`, broker state, a work table/outbox, and restart procedures form the real recovery foundation.

## 20. Request Identity, Reply Correlation, and Idempotency

A logical remote chunk request needs identifiers so the manager can correlate replies and handle duplicates:

| Field | Purpose | Notes |
| --- | --- | --- |
| JobInstance / business batch identity | Ties work to a logical snapshot | Not to be confused with auth tokens |
| JobExecution / StepExecution ID | Ties request to the active execution | Can change on restart; insufficient as business dedupe key |
| Request sequence / correlation ID | Matches reply to request | Not automatically a unique business operation across restarts |
| Input snapshot ID | Prevents applying requests against mutated inputs | Must be immutable or versioned |
| Business operation ID / item IDs | Deduplicates outputs and side effects | Must not change simply on message redelivery |
| Reply status / worker diagnostics | Distinguishes terminal vs. transient outcomes | Must not carry credentials or sensitive payloads |

A request can be delivered **at-least-once**. If a worker commits to the DB and crashes before ACK/reply, the broker/manager may resend it. Hence in-flight limits **do not replace idempotent writers**.

### Guarding Against Duplicate Replies

When a reply arrives:

1. Verify correlation against a known request.
2. Verify the reply matches the right execution/protocol version.
3. Transition request state from pending to terminal **only once**.
4. Release the slot only once; duplicate replies must never inflate capacity.
5. If a reply arrives after timeout/reassignment, rely on durable state and reconciliation; never release a slot belonging to an unrelated new request.

**A duplicate reply must never grant the semaphore an extra permit.** This bug is especially dangerous when managers use async callbacks.

## 21. Broker Prefetch Is Not a Manager In-Flight Limit

Brokers offer settings like AMQP prefetch, Kafka consumer batch/poll limits, or request batch sizes; these cap how many messages **consumers pull/hold**, not necessarily **manager publishes**.

Example:

```text
Manager publishes 1,000 ChunkRequests
Broker prefetch=5
With 10 consumers => roughly 50 messages may be held by consumers at once
The remaining 950 messages can still sit in broker backlog
```

This is a simplified illustration of broker prefetch mechanics; exact semantics depend on middleware type, ack mode, consumer concurrency, and framework adapters.

**Three independent limits:**

- **Producer window:** manager may dispatch at most N logical chunks lacking terminal replies.
- **Broker buffering/prefetch:** requests held by the broker/consumers.
- **Worker concurrency:** requests actively processed/written/committed.

If worker concurrency=10 while manager window=1, throughput can be severely throttled. If manager window=10,000 while worker capacity=10, backlog/memory/timeout risks spike. Balance all layers.

## 22. Timeouts, Retries, and Backpressure Can Form a Vicious Cycle

Suppose the DB slows down:

```mermaid
flowchart LR
    S["DB latency rises"] --> T["Chunk completion slows"]
    T --> F["In-flight slots fill up"]
    F --> Q["Manager/broker backlog"]
    Q --> TIME["Timeouts increase"]
    TIME --> RETRY["Retry/redelivery"]
    RETRY --> S
```

Proper backpressure must **slow the producer**, rather than letting timeouts spawn unbounded extra requests:

- Set timeouts appropriate for p95/p99 **including queue delay**, not just business processing time.
- Enforce finite retry budgets, backoff/jitter, and error classification.
- Do not immediately retry a chunk that may still be executing on another worker.
- Maintain request identity and business idempotency.
- Bound queue length and in-flight windows.
- Alert on saturation/queue age **before** the whole system times out.

**Blindly raising timeouts** can mask an oversized manager window; blindly lowering timeouts can trigger more duplicate attempts. Evaluate concurrency, DB pools, and end-to-end latency together.

## 23. How Do Retry Count and In-Flight Count Relate?

One logical chunk may undergo multiple processing attempts. To operate an in-flight window accurately, distinguish:

- **Logical in-flight chunks**: logical work units not yet terminal.
- **Physical in-flight attempts**: execution/request attempts running or awaiting certain outcome.
- **Retry events**: how many times retry logic re-attempted.
- **Broker redeliveries**: how many times middleware redelivered a request.

```text
Chunk business operation K
  Attempt 1 -> worker commits, but reply is lost
  Attempt 2 -> broker redelivers, writer deduplicates

Pending logical chunks: 1 (until outcome is confirmed)
Physical attempts occurred: 2
Desired business effects: 1
```

**Do not blindly compute `sentChunks - receivedReplies`** if replies can be duplicated, late, or mismatched. Maintain request state/dedup and compute gauges over **unique logical request identities**.

Every attempt metric must specify its unit: Batch step retries, HTTP client retries, DB transaction retries, or broker redeliveries. Worker failures can trigger nested retries; raising `retryLimit` can worsen saturation.

## 24. Transactions: Slot Completion and Business Commit Are Not the Same

In Spring Batch, chunk transactions normally bind DML when writer and transaction manager share the same resource. Yet real architectures vary:

| Model | Commit Boundary | In-Flight Risk |
| --- | --- | --- |
| Local chunk, writer/repository in same DB transaction | DML + metadata commit atomically | Exceptional task termination must release slot while failing Step cleanly |
| `JobRepository` on DB-A, writer on DB-B | Two independent local transactions | Output commits while checkpoint fails to persist |
| Remote chunking | Manager reader/context, worker DB transaction, and broker reply are separate | Publish/ack/reply are not atomic with worker commit |
| External REST/email writer | Side effect outside Spring Batch transaction | Retries duplicate side effects |
| Transactional outbox | DB state + outbox event in one DB transaction | Publisher can duplicate sends after crash |

**Slot release is an orchestration action**, not proof that data committed across every resource. In remote chunking, the manager needs a confirmed terminal outcome per protocol; for local tasks, the wrapper releases on task exit and the Step handles failures downstream.

### Illustrative Idempotent Writer

```sql
CREATE TABLE processed_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    normalized_amount numeric(18, 2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- PostgreSQL: idempotent example for current state
-- when the same business operation must produce the same amount.
INSERT INTO processed_orders
    (batch_id, order_id, normalized_amount)
VALUES
    (:batchId, :orderId, :amount)
ON CONFLICT (batch_id, order_id)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;
```

For additive ledgers, event streaming, financial accounts, or transaction-creating APIs, enforce operation IDs/dedup and business invariants; never assume every UPSERT prevents double side effects.

## 25. Backpressure and Restart: What Gets Persisted?

`ExecutionContext` stores **checkpoints and job/step metadata**, not in-memory semaphore permits as exact recoverable state.

```text
Before crash:
  In-flight local tasks = 12
  Some chunks committed
  Some tasks running / queued

After restart:
  Fresh Semaphore initialized
  JobRepository used to determine checkpoint
  Input snapshot + writer idempotency enable safe reprocessing
```

**Never put `Semaphore`, `Executor`, `Thread`, or lists of all in-flight payloads into `ExecutionContext`.** They do not represent cross-JVM recoverable resources and can bloat metadata or break serialization.

For remote chunking needing durable tracking of sent/non-terminal requests, use `JobRepository`/protocol state, broker state, or a durable request ledger depending on your framework/middleware. A fresh semaphore **must never be treated as proof that old requests finished**.

### Input Snapshots and Reader Checkpoints

If a producer blocks after the reader already advanced far ahead, you must determine what committed upon crash. In a multi-threaded Step, out-of-order chunk commits can make a single cursor unsafe. In remote chunking, manager reader state ties to request/reply outcomes and corresponding transactions; verify fault tolerance/restart semantics on your exact integration version.

Backpressure is **load control**, not a checkpointing algorithm. Both must be designed and tested independently.

## 26. Sizing Initial Limits Around the Bottleneck

Example workload:

- `chunkSize=250` items.
- One chunk averages 0.4 seconds to process and commit, excluding queue delay.
- DB supports at most roughly 8 concurrent writer transactions steadily under current load.
- Memory analysis shows at most 16 outstanding chunk payloads fit comfortably.
- Target throughput is 15 chunks/s (roughly 3,750 items/s if every item is written).

From target throughput and average latency:

\[
L_{\text{needed}} \approx 15 \times 0.4 = 6
\]

Start testing with worker concurrency 6–8, outstanding window 8–16, and a small queue instead of unbounded. Then load-test:

| Trial Config | Active Worker Cap | Outstanding Window | What to Check |
| --- | ---: | ---: | --- |
| A | 4 | 8 | Are throughput and queue wait low? |
| B | 6 | 12 | Does it hit target chunks/s? |
| C | 8 | 16 | Do DB locks/connection waits climb? |
| D | 12 | 24 | Does it breach DB/memory budgets? (do not deploy blindly) |

**Do not treat 16 from this example as a Spring Batch default.** Base decisions on p95/p99 latency, RAM, DB pools/locks, broker behavior, co-resident jobs sharing resources, and SLOs.

### Interpreting Results

- Throughput rises and DB latency stays stable: scaling well.
- Throughput plateaus while p99 latency/rollbacks rise: hit the bottleneck.
- In-flight stays full while active stays low: blocked in queue/scheduler or downstream dependency.
- Active stays full, queue near 0, CPU/DB spare: consider raising concurrency cautiously.
- Queue age climbs continuously: admission/window does not reflect real drain speed or consumers are stuck.

## 27. Metrics Required to Measure Backpressure

| Metric | Type / Unit | Meaning |
| --- | --- | --- |
| `batch_chunk_inflight` | Gauge, chunks | Outstanding tasks/requests per contract |
| `batch_chunk_active` | Gauge, chunks | Currently executing chunk tasks |
| `batch_chunk_queued` | Gauge, tasks | Waiting in executor |
| `batch_chunk_admission_wait` | Timer, seconds | Producer blocked awaiting permits |
| `batch_chunk_queue_wait` | Timer, seconds | Submit → execution start |
| `batch_chunk_completion_latency` | Timer, seconds | Admit → terminal completion |
| `batch_chunk_completed_total` | Counter, chunks | Terminal chunk success/failure breakdown |
| `batch_chunk_rejected_total` | Counter, tasks | Executor rejections/closed |
| `batch_chunk_timeout_total` | Counter, requests | Wait timed out—**does not prove worker failed to commit** |
| `batch_remote_request_unknown` | Gauge, requests | Unverified outcome state |
| `batch_broker_redelivery_total` | Counter, messages | Broker message redeliveries |
| `batch_chunk_retries_total` | Counter, attempts | Must specify layer and instrumentation point |
| `batch_job_repository_update_latency` | Timer, seconds | Metadata bottleneck |
| DB pool active/pending, lock waits | Gauge/Timer | Writer bottleneck |
| Committed items/s | Rate | Real production output, not submitted task count |

These are **illustrative application-defined metric names**, not built-in names guaranteed by Spring Batch/Micrometer.

### Which Metrics Reveal Leaks?

- `inFlight` never drops even with active=0, queue=0, and no running workers.
- `admissionWait` p99 climbs continuously.
- `rejectedTotal` spikes on shutdown or capacity mismatches.
- Remote `unknownRequests` linger without reconciliation progress.

Still, active=0, queue=0, in-flight>0 can represent **remote requests legitimately awaiting replies**, not automatically a permit leak. Inspect the proper state model.

## 28. Micrometer: Measuring Admission Wait and Outstanding Work

Example decorator measuring permit wait duration; the wrapper from section 10 should be extended to call instrumentation **at acquire/release time**, rather than polling variables asynchronously to update gauges.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

// Integration pseudocode inside PermitBoundTaskExecutor:
Timer admissionWait = Timer.builder("batch.chunk.admission.wait")
        .description("Time spent waiting for a slot")
        .tag("step", "parallelImportStep")
        .register(meterRegistry);

// Register gauge on an executor instance with clear lifecycle:
Gauge.builder("batch.chunk.inflight", boundedExecutor,
                e -> e.outstandingTasks())
        .tag("step", "parallelImportStep")
        .register(meterRegistry);

// When adding timer to execute(): time acquire() directly.
// Never call acquire() twice just to measure!
long started = System.nanoTime();
// semaphore.acquire() at the single acquire point in implementation
admissionWait.record(
        System.nanoTime() - started,
        java.util.concurrent.TimeUnit.NANOSECONDS);
```

This is an **integration pattern**, not a standalone runnable class: `meterRegistry`, `boundedExecutor`, and the semaphore belong to application components. In production code, place `record(...)` directly around the wrapper's `acquire()` call and manage meter lifecycles when Steps/Jobs are recreated.

### Choosing Tags

Prefer low-cardinality tags like `job_name`, `logical_step_name`, `resource_pool`, `result`. Avoid creating a separate time series per:

- `JobExecutionId` or `StepExecutionId`.
- Item ID, chunk ID, correlation ID.
- Partition name when there are thousands of partitions.
- Exception message or SQL text.
- Credentials, access tokens, tenant secrets.

Granular IDs belong in **access-controlled structured logs/traces** for targeted debugging, not as labels on every time series.

## 29. Observing Queues and Consumers

With `ThreadPoolTaskExecutor`, you can inspect active threads and queue size via APIs/underlying executor matching your framework version, while keeping these distinct:

- `activeCount`: actively executing worker threads.
- `queueSize`: waiting tasks.
- wrapper `outstandingTasks`: admitted tasks not yet completed.
- `JobRepository`: Step metrics such as `commitCount`, `rollbackCount`, `readCount`, `writeCount`.
- `inFlightRemote`: requests awaiting terminal reply/reconciliation.

**Never use `StepExecution.readCount` as the in-flight item count.** Readers can read ahead of commits, items get filtered/skipped/retried, and metadata updates can lag behind RAM state.

### Three-Layer Dashboard

| Layer | Panels to Show | Purpose |
| --- | --- | --- |
| Producer/manager | In-flight window, admission wait, send rate | Are we producing too fast? |
| Broker/executor | Queue depth/oldest age, active workers, rejections | Where is backlog sitting? |
| Consumer/DB | Commit latency, DB pool wait, throughput, failures/retries | Where is the real bottleneck? |

When increasing concurrency, measure **committed throughput** and correctness—never use published message counts as a proxy for success.

## 30. Illustrative PromQL for Dashboards

Assuming the application exports metrics matching the example names above:

```promql
# Average in-flight per logical Step.
avg by (step) (batch_chunk_inflight)
```

```promql
# Terminal chunk success rate (names/tags depend on app).
sum by (step) (
  rate(batch_chunk_completed_total{result="success"}[5m])
)
```

```promql
# p95 admission wait latency if exported as a histogram.
histogram_quantile(
  0.95,
  sum by (le, step) (
    rate(batch_chunk_admission_wait_seconds_bucket[5m])
  )
)
```

```promql
# Broker redeliveries/s.
sum by (queue) (
  rate(batch_broker_redelivery_total[5m])
)
```

**Verify exact metric names and suffixes against your live exporter.** A Micrometer `Timer` named `batch.chunk.admission.wait` may map to `batch_chunk_admission_wait_seconds...` when Prometheus is configured accordingly; **never assume histogram buckets are enabled by default**. Do not build a "missing data" alert and infer zero queueing.

### Trend-Based Analysis

- In-flight stays pinned at cap and admission wait rises: backpressure is working; inspect downstream.
- Throughput still rises and commit latency stays steady: you may cautiously test a larger window within memory budget.
- Throughput drops while retries/rollbacks rise: lower concurrency / tune DB.
- Broker queue age and redeliveries rise: request/reply path or workers are congested.
- In-flight refuses to drop despite idle workers: investigate leaks, cancellations, or remote `UNKNOWN` requests.

## 31. Controlled Load Testing

Benchmarks should use identical input snapshots and reset/reconcile output DBs:

1. **Baseline:** sequential Step with fixed chunk size; measure throughput and commit latency.
2. **Enable bounded executor:** 2/4/8 workers, published window and queue bounds.
3. **Raise producer pressure:** feed enough input so the queue genuinely hits its cap.
4. **Simulate slow DB:** delay writer/transactions in test env; verify queue does not grow unbounded.
5. **Simulate exceptions:** fail writer and trigger rollback; verify permits are released.
6. **Simulate executor rejection:** shutdown or capacity mismatch; verify zero dropped tasks and Step reports failure.
7. **Simulate stops:** graceful shutdown then forced crash; verify `JobRepository`/restart behavior.
8. **Remote fault injection:** worker commits while manager misses reply; broker redelivery.
9. **Reconcile outputs:** verify business key sets and values, not just `COMPLETED`.
10. **Compare against SLOs:** p95/p99 latency, real throughput, queue age, RAM/GC, DB locks, and retry cost.

**Do not measure only a single run on an otherwise idle system.** When co-resident jobs share the DB pool, performance can shift markedly; backpressure must reflect combined resource load.

## 32. Unit Test: Never Exceed Concurrent Execution Limit

JUnit example verifying tasks through the executor wrapper using a real `ThreadPoolTaskExecutor` and `AtomicInteger` to observe max active threads. This test does not replace checking outstanding queues in integration tests.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class PermitBoundTaskExecutorTest {

    @Test
    void limitsExecutionConcurrencyAndCompletesAllTasks()
            throws Exception {

        ThreadPoolTaskExecutor physical =
                new ThreadPoolTaskExecutor();
        physical.setCorePoolSize(3);
        physical.setMaxPoolSize(3);
        physical.setQueueCapacity(3);
        physical.initialize();

        try {
            PermitBoundTaskExecutor bounded =
                    new PermitBoundTaskExecutor(physical, 6);

            AtomicInteger active = new AtomicInteger();
            AtomicInteger peak = new AtomicInteger();
            CountDownLatch completed = new CountDownLatch(40);

            for (int i = 0; i < 40; i++) {
                bounded.execute(() -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);
                    try {
                        Thread.sleep(5);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    } finally {
                        active.decrementAndGet();
                        completed.countDown();
                    }
                });
            }

            assertTrue(completed.await(20, TimeUnit.SECONDS));
            assertTrue(peak.get() <= 3);
            assertEquals(0, bounded.outstandingTasks());
        } finally {
            physical.shutdown();
        }
    }
}
```

**What this test verifies:** at most 3 concurrent worker tasks and 0 outstanding tasks in the wrapper at the end. With window=6 and executor queue cap=3, the 40 tasks are submitted incrementally rather than piling up in the queue simultaneously.

**What this test does not verify:** holding exactly 6 outstanding at all times, `shutdownNow` dropping queued tasks, transaction/reader thread safety, Step restarts, or remote request lifecycles. Test those separately.

### Testing Exceptions and Permit Release

```java
@Test
void releasesPermitAfterFailedTask() throws Exception {
    ThreadPoolTaskExecutor physical = new ThreadPoolTaskExecutor();
    physical.setCorePoolSize(1);
    physical.setMaxPoolSize(1);
    physical.setQueueCapacity(1);
    physical.initialize();

    try {
        var bounded = new PermitBoundTaskExecutor(physical, 2);
        var observed = new CountDownLatch(1);

        bounded.execute(() -> {
            try {
                throw new IllegalStateException("synthetic task failure");
            } finally {
                observed.countDown();
            }
        });

        assertTrue(observed.await(5, TimeUnit.SECONDS));
        // Do not race release in wrapped finally: poll under a bounded
        // deadline in the actual integration test, or use test hooks.
    } finally {
        physical.shutdown();
    }
}
```

This is an illustrative **failure-path test skeleton**, reusing imports/`@Test` from the class above. To assert the permit was released, await a signal placed after `wrapped`'s `finally` or poll with a bounded timeout; **a `CountDownLatch` inside the task can open before the wrapper releases the permit**, so never assert `outstandingTasks()==0` immediately after that latch without proper synchronization.

## 33. Integration Test: Mid-Chunk Failure and Restart

A proper Spring Batch test requires a durable `JobRepository` and writer transactions matching production.

### Scenario

```text
Input:            1,000 orders with business keys
Chunk size:       100
Executor:         4 running + 4 queued
Admission window: 8
DB output:        processed_orders with PK(batchId, orderId)

Run #1:
  2 chunks commit
  next chunk gets an injected writer exception
  Step ends FAILED or per fault-tolerant policy

Verify:
  outstanding returns to 0 once all tasks finish
  zero tasks silently discarded
  JobRepository stores Step state per lifecycle
  committed outputs contain expected business keys

Run #2:
  Restart same JobInstance / identifying JobParameters
  Reader checkpoint and transaction semantics behave correctly
  Completes and reconciles all 1,000 keys with zero duplicate effects
```

**Caution with multi-threaded Steps:** never assume "2 chunks committed" means "IDs 1..200 committed" when chunks can finish out of order. To test positional checkpoints cleanly, use a sequential Step or partitioned worker Steps with isolated ranges. If using a multi-threaded Step, actively test out-of-order commits and prove data correctness by business keys.

### Reconciliation SQL

```sql
-- Use when each input requires exactly one output in the same batch/snapshot.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders p
  ON p.batch_id = s.batch_id
 AND p.order_id = s.id
WHERE s.batch_id = :batchId
  AND p.order_id IS NULL;

-- Detect outputs not belonging to the input set.
SELECT p.order_id
FROM processed_orders p
LEFT JOIN staging_orders s
  ON s.batch_id = p.batch_id
 AND s.id = p.order_id
WHERE p.batch_id = :batchId
  AND s.id IS NULL;

-- Output row count and total amount.
SELECT COUNT(*) AS output_count,
       SUM(normalized_amount) AS amount_sum
FROM processed_orders
WHERE batch_id = :batchId;
```

If processors filter/skip or one input produces multiple outputs, adapt queries to the business contract. Unique constraints prevent duplicate keys, yet **do not guarantee the stored amounts or versions are right**.

## 34. Fault Injection for Remote Request Windows

| Fault | How to Simulate | What Must Be Verified |
| --- | --- | --- |
| Slow worker | Delay processor/writer | Manager stops dispatching once N requests are pending |
| Full broker queue | Cap queue/storage in test | Producer gets feedback, never builds unbounded backlog |
| Late reply | Delay reply | Slot remains held appropriately; timeout follows policy |
| Lost reply | Drop reply after DB commit | Request enters UNKNOWN/reconcile, not assumed uncommitted |
| Duplicate reply | Send two replies with same correlation | Slot released **once** |
| Broker redelivery | Deliver same request twice | Worker is idempotent; logical outstanding does not drift |
| Manager crash | Kill while N requests are pending | Restart reads proper state/metadata; never relies on RAM permits |
| Worker crash before commit | Kill process mid-transaction | Rollback/retry per contract |
| Worker crash after commit | Kill before ack/reply | Duplicate attempt does not double business effects |
| Poison chunk | Always throws | Retry budget and DLQ/failure policy apply; slot not held forever |
| Scale 1 → 20 workers | Raise consumer concurrency | DB pool capacity is not breached |
| Change chunk size | 100 → 1000 | Memory budget/transaction latency still pass |
| API 429/503 | Mock downstream throttling | Backoff/jitter lowers pressure, avoiding retry storm |

**PASS criteria:** not just "queue stayed ≤ N." Confirm **zero lost chunks, zero double-committed side effects, accurate `StepExecution`/`JobRepository` state, and verified data after restart**.

## 35. Common Misconceptions About In-Flight Limits

| Misconception | Reality |
| --- | --- |
| "8 threads means in-flight=8" | Also includes queued tasks and remote outstanding requests |
| "`queueCapacity=8` alone gives end-to-end backpressure" | Upstream buffers may sit before the queue/broker |
| "Broker `prefetch=8` limits manager publishes to 8" | Prefetch mainly governs consumer deliveries |
| "In-flight limits replace checkpoints" | Capacity bounds differ from restart correctness |
| "Release permit when `send()` finishes" | Worker may not have started or committed yet |
| "Timeout means the worker rolled back" | Worker may have committed while the reply was lost |
| "Having a semaphore prevents duplicates" | Redeliveries/retries still reprocess work |
| "`CallerRunsPolicy` is always safe for Spring Batch" | Changes execution thread and can break assumptions |
| "`DiscardPolicy` just drops excess chunks and the job stays fine" | Silent data loss |
| "Larger chunk size always reduces pressure" | Memory and transaction locks can rise |
| "Higher concurrency always increases throughput" | DB pool/lock contention can become the bottleneck |
| "Releasing permits on a timer fixes hung tasks" | The old task may still be writing to the DB |
| "An in-memory semaphore is a global cluster limiter" | Each JVM maintains separate state |
| "`GridSize` is the number of concurrent chunks" | Partition count is not chunk concurrency |
| "Spring Batch 5 should still use `throttleLimit` as before" | API is deprecated; evaluate custom `RepeatOperations`/version |
| "`readCount` is the in-flight item count" | Reader/commit/retry have different lifecycles |
| "Job `COMPLETED` means no data was lost" | Requires business reconciliation |

## 36. Runbook When Backlog Grows or Pipeline Stalls

1. **Identify the measured unit:** local chunk tasks, worker partitions, or remote `ChunkRequest`s? Calling different things "in-flight" leads to wrong actions.
2. **Check Job/Step status and `JobRepository`:** `JobInstance`, `JobExecution`, `StepExecution`, commits/rollbacks, restart attempts.
3. **Check three numbers:** outstanding, active, queued; add queue age and admission wait.
4. **Inspect the executor:** pool size, `queueCapacity`, rejection handler, shutdown state, any silent discards?
5. **Inspect the DB:** active/pending connections, slow SQL, lock waits, transaction duration, deadlocks/timeouts.
6. **Inspect remote state:** broker lag/prefetch, request/reply correlation, `UNKNOWN` requests, DLQ/redeliveries, and worker health.
7. **Inspect permit releases:** exceptional task completions? rejected submissions? queued tasks cancelled at shutdown? duplicate replies?
8. **Do not immediately raise the window** if downstream is failing; you may need to throttle the producer/concurrency.
9. **Stop new backlog generation** via admission/throttling or proper stop coordination; avoid cancelling tasks by editing metadata.
10. **Reconcile uncertain work:** chunks that committed DB while the manager missed replies require dedupe/reconciliation.
11. **Test recovery in a representative environment**, keeping input snapshots and partition mappings stable.
12. **Controlled restart**, verifying throughput, latency, queue age, and business outputs post-recovery.

### Two Opposite Failure Signatures

**A. Window always full, active also full, DB pool pending high:** backend overloaded. Prioritize SQL/index tuning, reducing concurrency, reviewing chunk size, and adding backoff.

**B. Window always full while active is low, queue is small, DB is healthy:** possible permit leak, `UNKNOWN` messages stuck forever, blocked producer/scheduler, or an upstream bottleneck. Trace state transitions/logs by request identity and task completion.

These are clues for triage, not final diagnoses before inspecting the whole pipeline.

## 37. Production Checklist: Limiting In-Flight Chunks

- [ ] Clearly defined whether one in-flight unit is a local chunk, remote chunk, or worker `StepExecution`.
- [ ] Bounded both active concurrency and accepted-but-not-completed backlog.
- [ ] Admission occurs **before** creating large unmanaged buffers/payloads.
- [ ] Executor `corePoolSize`/`maxPoolSize`/`queueCapacity` are finite and load-tested.
- [ ] Silent discard policies are never used for batch workloads needing correctness.
- [ ] If `CallerRunsPolicy` is used, thread/transaction/scope assumptions are tested.
- [ ] Semaphore acquire/release executes exactly once and handles executor rejections.
- [ ] Shutdown/cancellation strategy exists for unstarted queued tasks.
- [ ] Hung tasks do not trigger forced permit releases while still writing.
- [ ] Checked Spring Batch 5.x `throttleLimit` deprecation and actual Step-level concurrency behavior.
- [ ] Worst-case chunk size/item bytes and heap/GC stay within memory budgets.
- [ ] DB connection pool, max in-flight writes, and transaction locks match concurrency.
- [ ] Readers/writers/processors are thread-safe for the chosen Step model.
- [ ] Multi-threaded Steps preserve checkpoint/restart contracts under out-of-order commits.
- [ ] Local partitioning bounds **worker `StepExecution`s** and preserves stable partition mappings.
- [ ] Remote partitioning bounds dispatch to worker capacity and broker backlog.
- [ ] Remote chunking enforces a **manager outstanding request window** and reply correlation.
- [ ] Remote slots are never released solely on publish ACK or unverified timeouts.
- [ ] Duplicate replies/redeliveries neither double-release permits nor duplicate business effects.
- [ ] Retry budgets, backoff, and handling for `UNKNOWN`/poison messages exist.
- [ ] In-memory limiters are not treated as durable state across manager/JVM crashes.
- [ ] `JobRepository` and output transaction topology have been verified.
- [ ] Writers are idempotent or backed by dedup/outbox/compensation mechanisms.
- [ ] Metrics cover outstanding, active, queued, admission wait, and completion latency.
- [ ] Alerts cover queue saturation, timeout/unknown backlogs, DB pool pressure, and retries.
- [ ] Metric tags have low cardinality; granular IDs live in access-controlled logs/traces.
- [ ] Benchmarked across varying window sizes/concurrency and degraded downstream load.
- [ ] Tested executor rejections, shutdown, worker crashes, manager crashes, and lost/duplicate replies.
- [ ] Reconciled outputs by business keys/values after restarts and before publishing.

## 38. Exercises and Self-Check Questions

1. Distinguish active chunks, queued chunk tasks, and outstanding/in-flight chunks.
2. An executor has 6 running threads and 10 queued tasks, with none completed yet. Under the accepted-but-not-completed definition, how many are in-flight?
3. Why does `ThreadPoolTaskExecutor.queueCapacity(10)` not automatically cap how many requests a manager can publish to a broker?
4. Using Little's Law: target 25 chunks/s, average admit-to-complete latency 0.4 s. Roughly how many outstanding chunks on average?
5. Why can't you plug p95 latency into Little's Law instead of average latency and claim the result is exact?
6. A chunk holds 500 items × 4 KiB/item with window=20. Roughly how large is the raw payload, and what other overhead must be added?
7. `CallerRunsPolicy` can induce backpressure, yet what risks arise when the producer is a Batch Step coordinating thread?
8. Why is `DiscardOldestPolicy` dangerous for an ETL pipeline requiring zero lost items?
9. Explain why `Semaphore.release()` must execute **exactly once** when a task finishes or is rejected.
10. With `shutdownNow`, can a queued task skip its `finally` block? How do you handle that?
11. If a task hangs and hasn't finished, should you force-release its permit simply because a 30-second timeout elapsed?
12. Why should Spring Batch 5.x designs not rely solely on `throttleLimit`?
13. Given `gridSize=64` and 8 worker threads, how do partition count and concurrency differ?
14. A Step has 10 partitions, each worker running 100 chunks. Does a manager limiter on worker `StepExecution` directly cap all 1,000 chunks?
15. In remote chunking, why should a permit be released only after a valid terminal outcome rather than when `send()` returns?
16. A worker committed to the DB, yet its reply was lost. What state is the request in, and what should the manager do?
17. Why is broker prefetch not a manager outstanding-request limit?
18. Why can't an in-memory semaphore restore remote request state after a manager crash?
19. Distinguish physical retry attempts from logical in-flight chunks when a request is redelivered twice.
20. Design a test producing duplicate replies and proving zero double-released permits.
21. Design a fault-injection test killing a worker right after commit but before reply, then proving zero duplicate business outputs.
22. Which metrics reveal a DB bottleneck, permit leaks, and over-buffering?
23. Why doesn't limiting in-flight chunks automatically fix reader checkpoint bugs when multi-threaded chunks commit out of order?
24. When raising the window from 8 to 32 yields no extra throughput while p99 latency and rollbacks climb, what decision should you make?
25. Propose an initial in-flight threshold based on target throughput, RAM, and DB pool, plus how to validate it with load testing.

## Conclusion

**Limiting in-flight chunks is a backpressure mechanism at the work-intake boundary, not merely a thread count or queue size.** In local Spring Batch, a bounded `TaskExecutor` combined with admission control keeps outstanding tasks from growing unchecked. In partitioning, bounds should track worker `StepExecution`s. In remote chunking, the manager must govern **the request window from dispatch to terminal outcome**, while handling late replies, timeouts, redeliveries, and uncertain results.

Backpressure keeps the system from **overloading itself**, yet does not guarantee **restartability or exactly-once business effects** on its own. To scale safely, combine **capacity limits, bounded memory, transactions/idempotency, fault injection, `JobRepository` checkpoints, and output reconciliation**. Choose thresholds from end-to-end measurements and real resources rather than raising concurrency until jobs start failing.
