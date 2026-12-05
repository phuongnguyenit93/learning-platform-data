# PartitionHandler in Spring Batch Architecture

> **Chapter:** Partitioning
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models. This lesson explains the coordination role of `PartitionHandler`, how to choose between local and remote execution, and the requirements for thread safety, retry/restart, bottleneck measurement, and job operations.

## Learning Objectives

After this lesson, you will be able to:

1. Place `PartitionHandler` accurately among the **manager step**, **StepExecutionSplitter**, **Partitioner**, **worker step**, and **JobRepository**.
2. Separate the responsibility of **splitting data** from **distributing and executing partitions**.
3. Configure `TaskExecutorPartitionHandler` to run multiple worker `StepExecution`s within one JVM using Spring Batch 5.x.
4. Explain how switching to **remote partitioning** with `MessageChannelPartitionHandler` works and the additional requirements introduced by a message broker.
5. Identify concurrency limits, duplicate-execution risks, retry/restart behavior, partition health, and key metrics before choosing an architecture.

## 1. The Big Picture: Where Does PartitionHandler Fit?

In the partitioning model, a step is divided into multiple **worker StepExecution**s. Each worker processes a slice of the input set with its own `ExecutionContext` and execution status, enabling load distribution and per-slice checkpointing.

~~~mermaid
flowchart TB
    J["Job"] --> M["Manager / PartitionStep"]
    M --> S["StepExecutionSplitter"]
    S --> P["Partitioner<br/>Defines partition keys + ExecutionContext"]
    P --> S
    S --> R[("JobRepository<br/>StepExecution + ExecutionContext")]
    M --> H["PartitionHandler<br/>Dispatches and collects worker results"]
    S --> H
    H --> A["Worker StepExecution 0"]
    H --> B["Worker StepExecution 1"]
    H --> C["Worker StepExecution N"]
    A --> R
    B --> R
    C --> R
    H --> AG["Worker results"]
    AG --> M
~~~

This is a **logical** diagram and does not require all components to reside in the same JVM. Workers may run on local threads or across multiple processes/machines.

In this lifecycle:

1. The **manager step** (typically a `PartitionStep`) is launched by the job and needs to orchestrate the workers.
2. **StepExecutionSplitter** uses the partitioner together with persisted metadata to determine which worker `StepExecution`s must be run or rerun.
3. **Partitioner** describes the work slices as a `Map<String, ExecutionContext>`. Each key names a partition; each value holds the partition's source parameters, such as an ID range or file name.
4. **PartitionHandler** receives the request to execute workers from the manager/splitter. It decides **where to execute them, how to execute them, and how to collect the results**.
5. **Worker step** performs `read → process → write` over its assigned range. `JobRepository` stores executions, counters, contexts, and status for restarts.
6. The manager aggregates worker statuses to determine the outcome of the partitioning step.

At the interface level, `PartitionHandler` has a core method equivalent to:

~~~java
Collection<StepExecution> handle(
        StepExecutionSplitter stepExecutionSplitter,
        StepExecution managerStepExecution) throws Exception;
~~~

The handler receives the **splitter** rather than guessing data ranges on its own. The result is the collection of worker `StepExecution`s after execution/collection; the manager uses these results to determine the overall step status.

### Comparing Responsibilities

| Component | Question Answered | Primary Responsibility |
| --- | --- | --- |
| `Partitioner` | "Into which slices is the data divided?" | Generate partition names and `ExecutionContext` |
| `StepExecutionSplitter` | "Which work slices need worker executions, including on restart?" | Create/select worker `StepExecution`s from partitions and metadata |
| `PartitionHandler` | "Where are workers run and how do results return?" | Coordinate local or remote execution; return result collection |
| Worker `Step` | "What happens to a partition's data?" | Reader, processor, writer, chunk transactions, checkpoints |
| `JobRepository` | "What has run and what is its status?" | Store `JobExecution`/`StepExecution` metadata and context |
| `TaskExecutor` or message broker | "What is the concrete execution/transport mechanism?" | Provide threads or deliver messages; does not create partition logic itself |

**Key point:** `PartitionHandler` does not make data splitting correct by itself. If `Partitioner` produces overlapping ID ranges, the handler can still dispatch two workers to read the same record.

## 2. Two Main Execution Approaches

Spring Batch supports multiple ways to run workers depending on available resources. The primary difference lies in the handler implementation.

| Criterion | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Typical handler | `TaskExecutorPartitionHandler` | `MessageChannelPartitionHandler` in Spring Batch Integration |
| Where workers run | Threads within the same JVM | Separate worker JVMs/containers/machines |
| Distribution mechanism | `TaskExecutor` | Message channels/broker and request receivers |
| Metadata | Application's `JobRepository` | Manager and workers need consistent metadata access, usually a shared `JobRepository` |
| Deployment cost | Lower, minimal infrastructure | Higher: broker, workers, connectivity, timeouts, monitoring |
| Common bottlenecks | CPU, heap, DB pool, and I/O of a single JVM | Broker capacity, worker count, total DB pool, network, message reliability |
| When suitable | One machine still has spare resources and data splits cleanly | One machine is the bottleneck or workers must span multiple machines |

**Partitioning vs. remote chunking:** In **remote partitioning**, each worker runs a **step** and independently reads/processes/writes its assigned data range. In **remote chunking**, the manager typically reads and sends **item chunks** to workers for processing/writing. Your choice of handler and topology must match the model; the two approaches differ in transaction, transport, and restart strategies.

## 3. Local: How Does TaskExecutorPartitionHandler Work?

`TaskExecutorPartitionHandler` is the built-in handler for running worker steps via a `TaskExecutor` inside the same JVM. Each partition gets its own `StepExecution`, even though workers reuse the same `Step` definition in Spring configuration.

~~~mermaid
flowchart LR
    M["PartitionStep<br/>manager"] --> H["TaskExecutorPartitionHandler"]
    H --> E["ThreadPoolTaskExecutor"]
    E --> W1["Thread A<br/>worker step: partition-0"]
    E --> W2["Thread B<br/>worker step: partition-1"]
    E --> W3["Thread C<br/>worker step: partition-2"]
    W1 --> D[("Target database")]
    W2 --> D
    W3 --> D
~~~

If 12 partitions are configured while the thread pool only allows 4 concurrent workers, the remaining partitions must wait for a thread. `gridSize` is a work-splitting hint passed through the handler/splitter; **never equate** it with CPU core count or the number of concurrently executing threads.

### 3.1. Manager Step Configuration Example

Spring Batch 5.x example, assuming `ordersWorkerStep` is a separate chunk step and ID splitting is already fixed for a JobInstance.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class OrdersPartitionConfiguration {

    @Bean
    Partitioner ordersPartitioner() {
        return gridSize -> {
            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

            // Example: ID set 1..100000 split into 4 fixed ranges.
            // In production, load from a persistent partition plan.
            for (int i = 0; i < 4; i++) {
                long min = 1L + 25_000L * i;
                long maxExclusive = min + 25_000L;

                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", min);
                context.putLong("maxIdExclusive", maxExclusive);

                String partitionName = String.format("range-%04d", i);
                if (partitions.putIfAbsent(partitionName, context) != null) {
                    throw new IllegalStateException(
                            "Duplicate partition: " + partitionName);
                }
            }
            return partitions;
        };
    }

    @Bean
    ThreadPoolTaskExecutor ordersPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("orders-part-");
        executor.initialize();
        return executor;
    }

    @Bean
    TaskExecutorPartitionHandler ordersPartitionHandler(
            @Qualifier("ordersWorkerStep") Step workerStep,
            ThreadPoolTaskExecutor ordersPartitionExecutor) {

        TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
        handler.setStep(workerStep);
        handler.setTaskExecutor(ordersPartitionExecutor);
        handler.setGridSize(4);
        return handler;
    }

    @Bean
    Step ordersManagerStep(
            JobRepository jobRepository,
            Partitioner ordersPartitioner,
            TaskExecutorPartitionHandler ordersPartitionHandler) {

        return new StepBuilder("ordersManagerStep", jobRepository)
                .partitioner("ordersWorkerStep", ordersPartitioner)
                .partitionHandler(ordersPartitionHandler)
                .build();
    }
}
~~~

**What to note in the code:**

- `ordersPartitioner` creates four partitions with fixed names and **non-overlapping** half-open intervals `[minId, maxIdExclusive)`.
- `ordersPartitionHandler` is responsible for **running** workers via the executor, not regenerating ranges.
- The worker is configured and passed via `ordersWorkerStep`. This is the reused step definition; each worker execution still has its own context.
- `setGridSize(4)` and a 4-thread pool are illustrative choices; increasing `gridSize` does not automatically expand thread pool limits.
- The example hardcodes partition bounds for learning clarity. With real data, read/snapshot the source set and fix the plan via job parameters or persistent metadata so ranges do not shift on restart.

### 3.2. Worker Reading Its Range from ExecutionContext

A worker's reader should select only records belonging to its owned partition. For a JDBC source by ID, the reader can be configured like this:

~~~java
@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersWorkerReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersWorkerReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :min AND id < :max")
            .parameterValues(Map.of("min", minId, "max", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) ->
                    new OrderRow(
                        rs.getLong("id"),
                        rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

Here `OrderRow` is a business record/POJO, while `DataSource`, `StepScope`, `Value`, `JdbcPagingItemReader`, `JdbcPagingItemReaderBuilder`, and `Order` are imported from Java/Spring accordingly. The example assumes `orders.id` is a **unique, stable** sort column and that the database connection supports the SQL above.

`@StepScope` instantiates one reader per **worker StepExecution**, preventing cursor sharing across partitions. Each worker has its own checkpoint in `ExecutionContext`. However, it does not replace thread-safety verification for shared writers or singletons. If a worker step attaches an internal `TaskExecutor` to process multiple chunks in parallel, threads within the same worker still share the step-scoped reader and must be evaluated separately.

## 4. Remote: MessageChannelPartitionHandler in the Architecture

When a single JVM lacks sufficient CPU/RAM/I/O or needs to scale across multiple machines, you can run **remote partitioning** via Spring Batch Integration. `MessageChannelPartitionHandler` is the manager-side handler that sends worker execution requests onto a message channel and receives/collects results according to the configured integration strategy.

~~~mermaid
sequenceDiagram
    participant M as Manager / PartitionStep
    participant H as MessageChannelPartitionHandler
    participant Q as Broker / request channel
    participant W as Remote worker
    participant R as JobRepository
    M->>H: handle(splitter, managerExecution)
    H->>R: Prepare/fetch worker StepExecutions
    H->>Q: StepExecutionRequest
    Q->>W: Deliver request
    W->>R: Fetch metadata + ExecutionContext
    W->>W: Run worker Step (read/process/write)
    W->>R: Update status/counters/checkpoint
    W-->>H: Reply or completion signal per config
    H-->>M: Return worker StepExecutions
~~~

Simplified diagram: exact details of sending replies, polling the repository, timeouts, and delivery guarantees depend on the Spring Batch Integration and message transport configuration in use.

### Required Components

- **Manager** contains the `Partitioner`, splitter, `MessageChannelPartitionHandler`, and outbound request channel.
- **Message transport** carries requests identified by job/step execution. A broker via Spring Integration adapters or an appropriate transport can be used.
- **Worker** has a request receiver (typically `StepExecutionRequestHandler`), a worker `Step` definition matching the name requested by the manager, and metadata access to load the `StepExecution` and `ExecutionContext`.
- **JobRepository/JobExplorer** consistent between manager and workers; in distributed deployments, a shared metadata backend is typically needed.
- **Reply channel/strategy** so the manager knows when workers succeed or fail. Configure timeouts, infrastructure error handling, and monitoring for stuck requests.

**PartitionHandler is not a message broker:** the handler creates/emits requests and collects results, whereas message durability, delivery retries, visibility timeouts, acknowledgements, ordering, and dead-letter queues are responsibilities of the accompanying transport/worker configuration.

### Practical Flow Example

Suppose there are three worker machines, each handling at most two partitions concurrently. The manager creates 12 partitions with fixed IDs `range-0000` through `range-0011`. It sends the corresponding requests over the request channel; workers pick them up and run within capacity. If a worker disconnects after writing successfully but before sending its reply, the request may be redelivered or the manager may treat the outcome as unknown.

Therefore, you need:

1. Workers with stable **partition identity** and repository status to distinguish completed from incomplete runs.
2. Writers with target-side **idempotency**, especially when making HTTP calls, emitting events, or writing to systems outside the transaction.
3. Message timeouts/retries paired with metadata checks to prevent two workers from mutating the same resource without concurrency protection.
4. Capacity planning based on **total active workers**, not just manager thread count.

Remote partitioning expands resource scalability, but also introduces network, broker, container, and distributed scheduling failure points. Adopt this model only when measurements show the benefits outweigh operational overhead.

## 5. PartitionHandler and Retry/Restart

Multi-worker systems commonly encounter several scenarios:

| Incident | What Can Happen | Mitigation |
| --- | --- | --- |
| Worker fails before chunk commit | Uncommitted chunk rolls back; StepExecution fails | Retry/restart per step policy and checkpoint |
| Worker commits but manager has not received result | Manager may temporarily see unknown state or time out | Reconcile metadata and real state; avoid blind manual replay |
| Manager stops while workers are still running | Some workers may finish while others do not | Rely on JobRepository to recover and select remaining slices |
| Broker redelivers request | Risk of the same partition being requested again | Proper dedup/claiming, prevent concurrent overlap, idempotent writer |
| Partition plan changes on restart | Old partition names point to different data | Keep key → input mapping stable per JobInstance |
| Partition A succeeds, partition B fails | A's commits do not automatically roll back because B failed | Restart B when appropriate; reconcile job-wide results |

In partitioning, **partition name**, **ExecutionContext**, and **StepExecution status** must align consistently. `StepExecutionSplitter` uses metadata to decide which worker executions must run in an execution pass; `PartitionHandler` coordinates the selected work slices. A restart may create new `StepExecution`s for slices needing rerun, yet the **partition key and data range** must continue representing the exact same logical work.

### A Severe Failure Example

On the first run, key `part-0` represents IDs `[1, 1001)` and succeeds; `part-1` represents IDs `[1001, 2001)` and fails. On restart, the partitioner changes its split so `part-1` becomes `[501, 1501)`. When the worker re-executes based on `part-1` history, it may reprocess part of `part-0`'s work while missing older records.

Therefore, **never generate partition keys using fresh UUIDs/timestamps on each run** and never silently shift data boundaries under the same key within the same JobInstance. If re-splitting is required, design a new job plan with explicit replay/dedup rules.

### Idempotency Must Live Where It Applies Across Workers

Putting `synchronized` on a method in the manager or one worker JVM only locks threads inside that process; it does not prevent duplicate writes across machines. For databases, a unique constraint or shared ledger table in the same transaction as business mutations is usually appropriate. For APIs, use a stable idempotency key and confirm server support. For messaging, consider outbox/inbox and deduplication by event ID.

## 6. Grid Size, Thread Pool, and Backpressure

Three quantities are often confused:

1. **Logical partition count:** total number of divided work units, e.g., 40 ranges.
2. **Actual concurrency:** number of workers/chunks truly executing simultaneously, e.g., 8 threads or 8 remote slots.
3. **Chunk size:** maximum items batched per write/commit transaction, e.g., 500 items—not the partition count.

~~~text
40 partitions
  ├─ local executor: at most 8 concurrent workers
  │    └─ each worker: chunk size 500
  └─ or remote workers: 5 machines × 2 worker slots = 10 concurrent slots
~~~

These are design-limit examples, not rigid formulas imposed by Spring Batch. In practice, executors have queues, brokers have prefetch, databases have connection pools, and workers wait on I/O, so effective concurrency varies over time.

| Symptom | Common Cause | How to Measure and Tune |
| --- | --- | --- |
| Adding partitions leaves throughput flat | DB/source I/O or writer is saturated | Measure CPU, I/O, DB locks/pool, read/write latency |
| Partitions finish unevenly | Skewed data distribution or varying query plans | Per-partition read/write counts and durations |
| Frequent rollbacks/deadlocks | Multiple workers contending on write locks | Lower concurrency, partition write regions, tune indexes/transactions |
| Thread pool queue grows long | Partitions exceed worker slots | Inspect queue latency and capacity |
| Manager/workers wait on broker | Message backlog, timeouts, broker limits | Lag, acks, retries, DLQ, bandwidth, consumer count |
| Memory usage spikes | Too many buffered chunks/partitions | Cap queue depth, chunk size, and in-RAM data regions |

**Measure bottlenecks before scaling:** compare throughput in items/sec, p95 read/process/write latency, connection wait time, rollback counts, and total job completion time. Adding workers can degrade performance if the DB pool is small or lock contention rises.

## 7. Relationship with Thread Safety

Local partitioning helps avoid sharing reader state: each worker `StepExecution` gets its own `ExecutionContext` and `@StepScope` reader. Even so, never assume every bean inside a worker is automatically thread-safe:

- **Reader:** If `@StepScope`, it normally has one instance per worker StepExecution. If the worker also multi-threads chunks internally, reader sharing within the worker must still be evaluated.
- **Processor:** A stateful singleton with mutable fields used across workers causes race conditions. Prefer stateless or step-scoped state.
- **Writer:** Sharing a database does not make concurrent writes inherently safe. Ensure thread safety in the implementation and idempotency/transactions at the target.
- **External clients:** HTTP clients, message producers, and connection pools require proper concurrency, timeout, and retry settings.
- **StepExecution/ExecutionContext:** Never use a shared mutable map in a singleton as "partition state"; each worker uses the framework-managed context.

A `TaskExecutorPartitionHandler` can run 8 workers concurrently while every reader actually scans the entire table if partition predicates are omitted; in that case, adding threads only multiplies duplicate work.

## 8. Observing PartitionHandler in Operations

Monitor at both the **manager** and **worker** levels:

| Scope | Key Metrics/Fields | Questions to Answer |
| --- | --- | --- |
| Manager step | JobExecutionId, StepExecutionId, status, total duration | Has the partitioned work finished? |
| Partition | Partition key, range/file ID, worker StepExecutionId, status | Which partitions are running, done, failed, or pending retry? |
| Throughput | `readCount`, `writeCount`, Δitems/s per partition | Are any partitions slow or stuck? |
| Errors | `readSkipCount`, `processSkipCount`, `writeSkipCount`, `rollbackCount` | At which stage are failures occurring? |
| Local resources | Executor active threads, queue length, CPU, heap/GC | Has the JVM exhausted processing capacity? |
| Remote resources | Message lag, pending requests, timeouts, retries, worker health | Is the broker or a worker host bottlenecked? |
| Database | Connection pool, lock waits, deadlocks, query latency | Did adding partitions trigger DB contention? |
| Business outcome | Unique business keys, duplicates/no-ops, checksums/totals | Is output complete and accurate after retry/restart? |

**Do not treat `writeCount` as sole proof of newly inserted rows:** a writer using `INSERT ... ON CONFLICT DO NOTHING` can accept items successfully without inserting new rows. Also, after a job restart, multiple `StepExecution`s may exist for the same logical partition; dashboards must distinguish **items processed across runs** from **unique business outcomes at the target**.

When collecting time-series metrics, watch cardinality: partition ID/StepExecutionId are valuable in logs or metadata queries, but attaching them as labels on every long-lived metric can explode series counts. Aggregate metrics by job/worker pool and use traces/logs to investigate individual partitions.

## 9. Choosing a Handler Based on Resources and Requirements

| Evaluation Criterion | Decision Direction |
| --- | --- |
| Can data be split into non-overlapping ranges/files/shards? | If not, redesign the source partitioning first before choosing a handler |
| Does one JVM have enough CPU/RAM/I/O and easy source/target access? | Try `TaskExecutorPartitionHandler` first because operations are simpler |
| Does worker demand exceed one machine and require horizontal scale? | Consider `MessageChannelPartitionHandler`/remote partitioning |
| Is the target database already saturated? | Adding remote workers usually won't fix the bottleneck; optimize DB and connection counts |
| Must restart after a single partition failure be exact? | Keep partition key → input stable, worker checkpoints, and idempotent writers |
| Is the input continuously changing? | Lock a watermark/snapshot/manifest before splitting work |
| Are there side effects outside the transaction? | Design idempotency keys, outbox/inbox, or confirmation/dedup mechanisms |
| Can you operate a broker, multiple workers, and alerting? | If not, deploy locally and benchmark first |

**Decision example:** A system imports 10 million records nightly. The sequential baseline takes 5 hours; CPU processing accounts for 75% of time, and the DB has headroom. Trying local partitioning with 4 workers is a sensible first step. Only if single-JVM CPU saturates while the DB still has capacity should you consider remote partitioning. If DB write latency and lock waits are the bottleneck, adding workers/machines can slow the job down. Confirm via benchmarks on an equivalent dataset.

## 10. Testing a Partitioning Design

### Scenarios to Reproduce

| Test | Expectation |
| --- | --- |
| Calling `Partitioner.partition(4)` twice with the same plan | Identical partition keys and ranges |
| Ranges right at boundaries | Zero duplicate or skipped items between intervals |
| 4 partitions, executor max 2 threads | Work is scheduled finitely; complete output |
| One worker throws and rolls back mid-chunk | Worker StepExecution reports failure accurately; uncommitted chunk is not marked done |
| Restart after one partition fails | Succeeded partitions are not rerun against policy; failed slice recovers from the right context |
| Remote worker dies after DB commit but before reply | Timeout/reconciliation and idempotent writer prevent double side effects |
| Same event received by two partitions | Target unique business key/ledger blocks duplicates while logging the overlap bug |
| Scaling 2 → 4 → 8 workers | Throughput scales per measurements; no excessive lock waits or rollbacks |
| Input mutates mid-run | Snapshot/cutoff/manifest stays consistent per business definition |

Reconcile outputs using **input and output business ID sets**, not merely `readCount`/`writeCount` totals. For monetary events, also verify monetary sums, exactly-once processed event counts, and final transaction states.

### Self-Check Question

A job has a manager step using `TaskExecutorPartitionHandler` and `gridSize = 8`. Eight partitions have distinct names, yet all workers share a singleton reader executing `SELECT * FROM orders`. The job produces duplicate records at the target. The engineering team proposes switching to `MessageChannelPartitionHandler` to run across four machines. Will switching the handler fix the data bug?

**Answer guidance:** No. The handler orchestrates where execution happens; **it does not fix the read predicate itself**. You must instantiate the reader per worker `StepExecution` and use `ExecutionContext` to restrict each partition to non-overlapping inputs. At the same time, the writer must be idempotent if retries, restarts, or message redeliveries can occur. Only after correctness is verified should you decide whether to stay local or move remote based on throughput, CPU/I/O/DB metrics, and operational cost.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning model and scaling strategies.
- [Spring Batch API — PartitionHandler](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/PartitionHandler.html): coordination contract for worker `StepExecution`s.
- [Spring Batch API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): handler executing workers via `TaskExecutor`.
- [Spring Batch Integration — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): manager/worker architecture with messaging.
- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): binding `stepExecutionContext` for per-partition readers.

> **Takeaway:** `Partitioner` decides **how to split the work**, `StepExecutionSplitter` determines **which worker executions need to run**, and `PartitionHandler` is responsible for **where they run, how they are dispatched, and how results are collected**. To scale safely, always verify data boundaries, checkpoint/restart behavior, thread safety, idempotency, and real resource limits.
