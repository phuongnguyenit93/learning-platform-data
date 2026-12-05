# Default TaskExecutorPartitionHandler in Spring Batch PartitionStep

## Lesson objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, our goal is to choose how to scale Spring Batch for large data workloads within the real limits of CPU, I/O, databases, and infrastructure: multi-threaded steps, parallel steps, partitioning, or distributed models. This lesson in the **PartitionStep** chapter answers a very specific question: **when does Spring Batch create a default `TaskExecutorPartitionHandler`, how does that handler execute partitions, and how do you run truly in parallel safely?**

After this lesson, you will be able to:

- Distinguish `PartitionStep`, `Partitioner`, `StepExecutionSplitter`, `PartitionHandler`, and the worker `Step`.
- Explain what "default" means: `TaskExecutorPartitionHandler` is the local implementation typically created by `PartitionStepBuilder` when a worker step is supplied without a custom handler; **default does not mean multi-threaded execution is already enabled**.
- Configure a bounded `TaskExecutor`, `gridSize`, and worker step using the Spring Batch 5.x Java DSL.
- Compare the builder-created handler against an explicitly registered `TaskExecutorPartitionHandler` bean and a handler sending requests to remote workers.
- Ensure independent data partitions, `StepExecution`-scoped thread-safe readers/writers, checkpoints, and idempotency.
- Measure throughput, detect bottlenecks, and test retry/restart before bringing partitioning into production.

> **Version:** Examples use Spring Batch **5.2.x**, Spring Framework 6.x, and compatible Java. If your project uses Spring Batch 6.x or an older version, check the exact builder signatures, XSD, and Javadoc for your version. The code snippets illustrate topology and core logic; imports, schemas, dependencies, and infrastructure configuration are supplied per real application.

## 1. What does "default" mean?

In Spring Batch, **partitioning** splits a worker step into multiple child `StepExecution` instances. Each execution has its own `ExecutionContext` to read one data slice. On the manager side, `PartitionHandler` receives the work determined by the splitter, executes or distributes it, and collects results.

**`TaskExecutorPartitionHandler` is the `PartitionHandler` implementation for local partitioning**: it uses a Spring `TaskExecutor` to run multiple executions of the same worker step inside the **same JVM**.

Two ideas must be kept separate:

1. **Default handler type:** When configuring a manager with `PartitionStepBuilder` using `partitioner(...)` and `step(workerStep)`, the builder can construct an appropriate `TaskExecutorPartitionHandler` without requiring you to declare a separate handler bean.
2. **Default concurrency level:** `TaskExecutorPartitionHandler` has a default synchronous task executor (typically `SyncTaskExecutor`). When no asynchronous executor is configured, work may **run sequentially on the same thread**. For multiple partitions to genuinely execute concurrently, you must supply an asynchronous executor with sufficient capacity.

Therefore, "default `TaskExecutorPartitionHandler`" **does not mean** "Spring Batch automatically detects CPUs and runs `N` partitions on `N` threads." You must explicitly choose the partition count, concurrent worker count, and resource limits.

### Local partitioning vs. remote partitioning

| Criterion | `TaskExecutorPartitionHandler` | `MessageChannelPartitionHandler` |
| --- | --- | --- |
| How work is dispatched | Invokes worker `Step` via `TaskExecutor` | Sends `StepExecutionRequest` over `MessageChannel` to workers |
| Scope | Same JVM as the manager | Can span multiple JVMs/hosts once transport is wired |
| Core requirements | Worker step bean, executor, partitioner | Request transport, worker deployment, shared metadata repository |
| Result collection | Collection of results from awaited tasks | Poll `JobRepository` or receive aggregated replies |
| Typical risks | Thread safety, connection pool/CPU saturation, restarts | Messaging, timeouts, redelivery, consistency, idempotency |
| When to use | Current host has enough resources and data splits cleanly | Need to scale workers across multiple processes or hosts |

`TaskExecutorPartitionHandler` **never ships work over the network on its own**; increasing `gridSize` in a local handler still uses only a single process's resources.

## 2. How do the components work together?

```mermaid
flowchart TD
    J["Job: orderJob"] --> M["Manager PartitionStep: ordersManager"]
    M --> S["StepExecutionSplitter"]
    S --> P["Partitioner: Map partitionName -> ExecutionContext"]
    P --> S
    S --> H["TaskExecutorPartitionHandler"]
    H --> E["TaskExecutor / thread pool"]
    E --> A["ordersWorker:partition-0"]
    E --> B["ordersWorker:partition-1"]
    E --> C["ordersWorker:partition-2"]
    A --> R[("JobRepository")]
    B --> R
    C --> R
    R --> M
```

Typical flow:

1. The job starts the manager `PartitionStep`.
2. `StepExecutionSplitter` obtains info from `Partitioner` and `JobRepository` to determine which child `StepExecution` instances need to run. For instance, each entry in the map is named `partition-0`, `partition-1`...
3. `TaskExecutorPartitionHandler` receives the work list, creates a task per `StepExecution`, and submits it to the `TaskExecutor`.
4. The executor runs worker tasks up to its allowed thread count. Each task invokes the same worker `Step` implementation with its respective `StepExecution`.
5. The worker reads/transforms/writes its partition's data, commits by chunk, and updates metadata.
6. The handler awaits task results; the manager aggregates partition statuses and determines the final status.

**Distinct roles:**

| Component | Question it answers | Example |
| --- | --- | --- |
| `Partitioner` | "Into which slices is the data split?" | `id BETWEEN fromId AND toId` |
| `StepExecutionSplitter` | "Which partitions must run in this execution/restart?" | `ordersWorker:partition-2` |
| `PartitionHandler` | "Where are workers run and how are results collected?" | Use thread pool in the current JVM |
| `TaskExecutor` | "How many tasks execute concurrently?" | Pool of at most 4 threads |
| Worker `Step` | "Which transactions/chunks process each slice?" | ID-range reader, idempotent writer |
| `JobRepository` | "Where are metadata, checkpoints, and state persisted?" | `BATCH_*` tables |

With the standard `SimpleStepExecutionSplitter`, child `StepExecution` names follow `workerStepName + ":" + partitionName`, e.g., `ordersWorker:partition-0`. Worker names, partition names, and `ExecutionContext` must stay stable across restarts.

## 3. Shorthand configuration: builder creates the default handler

Typical starting point for local partitioning:

```java
@Bean
Step ordersManagerStep(
        JobRepository jobRepository,
        Partitioner ordersPartitioner,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("ordersManager", jobRepository)
            .partitioner("ordersWorker", ordersPartitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
}
```

In Spring Batch 5.2.x, calling `step(workerStep)` along with partitioner settings allows `PartitionStepBuilder` to construct the required local `TaskExecutorPartitionHandler` at build time rather than forcing you to instantiate a handler manually.

Lines to understand accurately:

- `"ordersManager"` is the **manager step** name persisted in metadata.
- `partitioner("ordersWorker", ordersPartitioner)` supplies the **worker name** used to construct child `StepExecution` names and the data-splitting rule.
- `step(workerStep)` supplies the **worker step implementation** to the local handler.
- `gridSize(8)` is a **hint** for the number of partitions passed to the splitter/partitioner, not a guarantee of eight threads.
- `taskExecutor(executor)` provides the asynchronous execution mechanism; effective concurrency is determined by the executor and underlying resources.

Do not call `partitionHandler(...)` in the snippet above because the builder is creating the local handler itself. If you want to swap in a custom handler, use the explicit configuration shown later.

### What happens if `taskExecutor` is omitted?

Example intentionally omitting the executor:

```java
new StepBuilder("ordersManager", jobRepository)
        .partitioner("ordersWorker", ordersPartitioner)
        .step(workerStep)
        .gridSize(8)
        .build();
```

This is still a valid partitioning configuration for testing split logic correctness, yet **you must not assume eight partitions run simultaneously**. With Spring Batch 5.2.x's default local handler implementation, when no asynchronous executor is supplied, `SyncTaskExecutor` runs work directly on the calling thread. Effective parallelism can be **1**.

A `SimpleAsyncTaskExecutor` can create concurrency, but is not a safe default for large workloads because it does not manage a bounded pool like `ThreadPoolTaskExecutor`. In production, use a bounded executor and control queued work.

## 4. A fuller example: processing orders across 8 partitions

Suppose table `orders(id BIGINT PRIMARY KEY, ...)` needs IDs 1 through 800,000 processed. Workers read ID ranges and write to `processed_order(order_id PRIMARY KEY, processed_at)`. The snippets below illustrate a Spring Batch 5.2.x application backed by PostgreSQL.

### 4.1. Creating the `Partitioner`

```java
@Bean
Partitioner ordersPartitioner() {
    return gridSize -> {
        long firstId = 1L;
        long lastId = 800_000L; // Demo: production must freeze the input range.
        int requested = Math.max(gridSize, 1);
        long itemCount = lastId - firstId + 1;
        long width = (itemCount + requested - 1) / requested;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        for (int i = 0; i < requested; i++) {
            long fromId = firstId + i * width;
            if (fromId > lastId) {
                break;
            }

            long toId = Math.min(lastId, fromId + width - 1);
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", fromId);
            context.putLong("toId", toId);
            partitions.put("partition-" + i, context);
        }
        return partitions;
    };
}
```

At `gridSize=8`, each partition covers an ID range of at most 100,000:

| Partition | fromId | toId | StepExecution name |
| --- | ---: | ---: | --- |
| `partition-0` | 1 | 100,000 | `ordersWorker:partition-0` |
| `partition-1` | 100,001 | 200,000 | `ordersWorker:partition-1` |
| `partition-2` | 200,001 | 300,000 | `ordersWorker:partition-2` |
| ... | ... | ... | ... |
| `partition-7` | 700,001 | 800,000 | `ordersWorker:partition-7` |

**Notes:**

- `gridSize` is a hint; `Partitioner` decides the actual map and may return fewer or more parts than hinted.
- Splitting **ID range width** evenly does not guarantee equal row counts if IDs have many gaps or data distribution is skewed.
- `firstId` and `lastId` in the example are purely illustrative. In production, lock down the dataset/snapshot or watermark per logical processing run identifier and preserve the mapping across restarts.
- You can reduce the partition count when the dataset is empty. Production partitioning must explicitly specify how empty sets, duplicate keys, late inserts/updates, and special tenants are handled.

### 4.2. Partition-scoped reader

```java
@Bean("ordersReader")
@StepScope
JdbcPagingItemReader<Long> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<Long>()
            .name("ordersReader")
            .dataSource(dataSource)
            .selectClause("SELECT id")
            .fromClause("FROM orders")
            .whereClause("WHERE id BETWEEN :fromId AND :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", fromId, "toId", toId))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .build();
}
```

`@StepScope` ensures each child `StepExecution` receives its own reader instance and `fromId`/`toId` bounds. Using a shared singleton reader with mutable cursor or paging state lets workers race, read duplicates, or skip rows.

`ORDER BY id` in the reader guarantees read order **within one worker's range**; it does not force other partitions to commit in order. An index on `orders.id` and verification of actual query plans are required.

### 4.3. Idempotent writer

PostgreSQL example with unique key `processed_order(order_id)`:

```java
@Bean("ordersWriter")
JdbcBatchItemWriter<Long> ordersWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<Long>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_order (order_id, processed_at)
                VALUES (:orderId, CURRENT_TIMESTAMP)
                ON CONFLICT (order_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(
                id -> new MapSqlParameterSource("orderId", id))
            .assertUpdates(false)
            .build();
}
```

The purpose of `ON CONFLICT DO NOTHING` is so the same ID is not written twice when a worker is retried/restarted or already wrote successfully. `assertUpdates(false)` suits cases where the statement intentionally may update zero rows because the key already exists; if business rules require updating instead of skipping, replace it with an appropriate conditional upsert.

In practice, not every side effect (writing files, calling APIs, emitting events) shares a transaction with `JobRepository`. You need idempotency keys, transactional outboxes, or compensation strategies for non-database side effects.

### 4.4. Worker step and transactions

```java
@Bean("ordersWorkerStep")
Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("ordersReader") ItemReader<Long> ordersReader,
        @Qualifier("ordersWriter") ItemWriter<Long> ordersWriter) {

    return new StepBuilder("ordersWorker", jobRepository)
            .<Long, Long>chunk(500, transactionManager)
            .reader(ordersReader)
            .writer(ordersWriter)
            .build();
}
```

Each worker has its own `StepExecution`/`ExecutionContext`, committing in chunks of 500 records. `PlatformTransactionManager` is typically a shared bean, while transactions are managed per thread within the appropriate execution context.

When a reader/writer needs to persist checkpoints, use an `ItemStream`-capable implementation and configure Spring Batch to open/close/save state. `JdbcPagingItemReader` supports saving state. Test restarting mid-partition, especially when the dataset changes during execution.

### 4.5. Bounded executor and manager

```java
@Bean("ordersPartitionExecutor")
TaskExecutor ordersPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("order-partition-");
    executor.initialize();
    return executor;
}

@Bean("ordersManagerStep")
Step ordersManagerStep(
        JobRepository jobRepository,
        Partitioner ordersPartitioner,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("ordersManager", jobRepository)
            .partitioner("ordersWorker", ordersPartitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
}

@Bean
Job ordersJob(JobRepository jobRepository,
              @Qualifier("ordersManagerStep") Step managerStep) {

    return new JobBuilder("ordersJob", jobRepository)
            .start(managerStep)
            .build();
}
```

This configuration can create **8 partitions** while allowing at most **4 worker tasks to run concurrently** because the executor has 4 threads. The remaining tasks wait their turn. This limit is intentional to avoid opening too many simultaneous connections or overloading the DB.

> **Illustrative nature:** The code snippets require imports, compatible `spring-batch-core` and `spring-batch-infrastructure` dependencies, `DataSource`, `JobRepository`, transaction manager, and the `orders`/`processed_order` table schemas. This illustrates configuration mechanics rather than a standalone single-file runnable app.

## 5. What if you want to register `TaskExecutorPartitionHandler` explicitly?

Sometimes you need a separate handler bean to configure per environment, control lifecycle, or make dependencies explicit. Create the handler and attach it to the manager:

```java
@Bean("ordersPartitionHandler")
TaskExecutorPartitionHandler ordersPartitionHandler(
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitionExecutor") TaskExecutor executor) {

    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(8);
    return handler;
}

@Bean("ordersManagerStep")
Step ordersManagerStep(
        JobRepository jobRepository,
        Partitioner ordersPartitioner,
        @Qualifier("ordersPartitionHandler") PartitionHandler handler) {

    return new StepBuilder("ordersManager", jobRepository)
            .partitioner("ordersWorker", ordersPartitioner)
            .partitionHandler(handler)
            .build();
}
```

`partitionHandler(handler)` is the **explicit registration** point. The handler bean owns the worker step, executor, and grid size. The two examples in Sections 4 and 5 are **alternatives**; do not register two `ordersManagerStep` beans with the same name simultaneously.

| Aspect | Builder-created handler | Explicitly declared handler |
| --- | --- | --- |
| Attaching to manager | `step(workerStep)` with `taskExecutor(...)`, `gridSize(...)` | `partitionHandler(handler)` |
| Where worker is configured | `PartitionStepBuilder.step(...)` | `handler.setStep(...)` |
| Where executor is configured | `PartitionStepBuilder.taskExecutor(...)` | `handler.setTaskExecutor(...)` |
| Where grid size is configured | `PartitionStepBuilder.gridSize(...)` | `handler.setGridSize(...)` |
| Standalone handler bean | Usually not needed | Yes |
| Preferred use | Standard local partitioning | Managing handler bean/config independently |

**Avoid mixing both styles:** When passing an explicit `partitionHandler(handler)`, do not assume additional `step(...)`, `gridSize(...)`, and `taskExecutor(...)` calls on the builder will mutate the supplied handler bean. Configure those properties directly on the handler and verify behavior for your Spring Batch version.

## 6. `gridSize`, thread pool, and effective concurrency

A common misconception: `gridSize = N` means `N` workers run in parallel. In reality, three distinct numbers exist:

- **Partition count:** number of `ExecutionContext` entries returned by `Partitioner`.
- **Executor concurrency:** maximum number of tasks that can run simultaneously.
- **Resource concurrency:** number of concurrent tasks the DB/API/CPU can sustain before throughput drops.

Example with 8 partitions and a 4-thread pool:

```text
Time            Thread 1       Thread 2       Thread 3       Thread 4
00:00           partition-0    partition-1    partition-2    partition-3
00:05           partition-4    partition-5    partition-6    partition-7
00:10           Finished       Finished       Finished       Finished
```

The table only simulates **every partition taking exactly 5 minutes**. In production with skew, threads are reused immediately as soon as a partition finishes and do not necessarily form two tidy waves. Partition names do not dictate start or completion order.

### Parameters to weigh

| Parameter | Controls | Risk when too high |
| --- | --- | --- |
| `gridSize` | Suggested number of work splits | High `StepExecution` overhead, tiny partitions, metadata/queue churn |
| `corePoolSize`, `maxPoolSize` | Number of active worker threads | CPU contention, too many simultaneous connections |
| `queueCapacity` | Tasks queued at the executor | Work piling up in RAM; long task wait times masking overload |
| `chunkSize` | Items per transaction | Larger rollbacks, longer locks, higher memory usage |
| JDBC pool size | Connections serving workers | DB saturation even if the pool still has room to grow |
| Remote consumer count | Actual workers outside the JVM | Not controlled by local `TaskExecutorPartitionHandler` |

With `ThreadPoolTaskExecutor`, thread scaling also depends on `corePoolSize`, `maxPoolSize`, and `queueCapacity`: if the queue still has space, the pool normally queues tasks after reaching core size before growing toward max. Never look solely at `maxPoolSize` to infer actual active threads.

### Measure instead of guessing

During benchmarks, record:

- End-to-end runtime of the job and manager step.
- Duration of each worker partition, read/write/skip/retry counts, and commit counts.
- Executor active threads, queue depth, and task wait times.
- CPU, GC, heap, active/pending database connections, lock waits, and p95/p99 query latency.
- Size and data balance of each partition.

Hypothetical example: a sequential job takes 40 minutes; 4 workers drop it to 13 minutes; raising to 8 workers only yields 12.5 minutes while the DB pool nears exhaustion and deadlocks rise. Here, adding concurrency brings tiny gains; prioritize indexes/SQL, partition balance, and transaction scope before adding threads.

**Rule of thumb:** Pick a `gridSize` large enough to absorb skew and keep the executor busy, while tuning **active thread count** around the scarcest contended resource. Having more partitions than threads can make sense; having too many tiny partitions usually inflates overhead.

## 7. Thread safety: one worker Step invoked many times

`TaskExecutorPartitionHandler` executes the same worker `Step` configuration across different `StepExecution` instances. This **does not automatically make every bean inside the Step thread-safe**.

Typical risks:

| Component | Risk | Mitigation |
| --- | --- | --- |
| Singleton `ItemReader` holding mutable cursor/index | Two workers mutate the same read position | `@StepScope` and isolated context per partition |
| `ItemWriter` with mutable buffer or shared file append | Interleaved records, data loss, or duplicate writes | Scoped/synchronized writer, separate per-partition output or staging |
| `ItemProcessor` holding unsynchronized mutable cache | Race conditions, flaky incorrect results | Stateless processor, immutable or thread-safe state |
| Manually shared `ExecutionContext` | Partitions read wrong bounds/checkpoints | One context per `StepExecution`; never share mutable maps |
| `DataSource`/transactions | Pool exhaustion, locks, deadlocks, long transactions | Connection budgeting, lock ordering, appropriate chunk/timeouts |
| External API client | Rate limits or non-idempotency | Concurrency caps, retry with backoff, and idempotency keys |

### Why is `@StepScope` helpful?

`@StepScope` instantiates the bean within the scope of a single `StepExecution`; expressions like `#{stepExecutionContext['fromId']}` resolve when the worker executes. Two partitions can thus share the same **bean definition** without sharing the same stateful reader instance.

Still, the annotation only isolates bean instances; it does not substitute for business-correctness guards when two partitions touch the same account, DB key, or output file. If two partitions have overlapping data, scoped readers will still process duplicates.

### Ordering is not guaranteed

A higher-ID partition can finish writing before a lower-ID partition. If a globally sorted output file is needed, workers should write to **separate/staging files**, followed by a merge step reading in sort-key order once the manager succeeds. If events must be applied in order per account, partition by business key and enforce sequencing; do not rely on partition names or thread pool order.

## 8. Retry, restart, and error management

### One partition fails while others have already committed

Suppose there are four workers:

| Partition | Status | Possible outcome |
| --- | --- | --- |
| `partition-0` | COMPLETED | Chunks committed; business data persists |
| `partition-1` | COMPLETED | Same |
| `partition-2` | FAILED | Some chunks committed before failure; failing chunk rolled back |
| `partition-3` | COMPLETED | May finish before or after the failing partition |

The manager aggregates results, and the job may fail due to `partition-2`. **There is no distributed transaction automatically rolling back data already committed by other partitions.**

When restarting the exact `JobInstance`, Spring Batch relies on `JobRepository` and `ExecutionContext` to locate remaining work. This is helpful, yet does not guarantee exactly-once semantics for API or file side effects. Writers must enforce idempotency keys or an equivalent safeguard so reruns do not duplicate results.

### Conditions for safe restart

1. **Keep worker names stable:** e.g., `ordersWorker`; the splitter generates `ordersWorker:partition-N`.
2. **Keep partition keys and ranges stable:** `partition-0` must represent the same ID range when restarting the same logical run.
3. **Preserve input snapshot/watermark:** prevent pagination shifts from inserts/updates between runs.
4. **Persist checkpoints:** use `ItemStream` readers/writers when restarts must resume from committed chunks.
5. **Enforce idempotency:** use unique keys/upserts or idempotency keys for external side effects.
6. **Pass the exact identifying JobParameters:** changing identifying parameters creates a new `JobInstance` instead of restarting the failed instance.
7. **Check worker state before rerunning:** a manager-side timeout does not always mean all workers have stopped; avoid two runs overwriting the same data.

Changing `gridSize`, data-splitting strategy, or partition names between a failure and restart can break metadata correlation with prior work. Such changes require a compatibility plan and verification on production-like data.

### Limitations of the default handler

`TaskExecutorPartitionHandler` waits for local tasks to complete and returns results to the manager. By itself, it does not:

- define item/chunk retries;
- dynamically rebalance partitions based on runtime duration;
- redistribute tasks from a crashed JVM to another JVM;
- execute distributed transactions across partitions;
- guarantee exactly-once external side effects;
- recreate input data at the same snapshot after restart.

Those responsibilities belong to the worker step, data design, repository, and operational architecture.

## 9. Common configuration mistakes

| Symptom | Likely cause | Check/fix |
| --- | --- | --- |
| 8 partitions exist, yet run sequentially | No async `TaskExecutor` configured; using `SyncTaskExecutor` | Add a bounded `ThreadPoolTaskExecutor`, measure active threads |
| Job fails to build or handler lacks worker | Missing `step(workerStep)` in shorthand config | Supply worker step or explicit handler with `setStep` |
| Workers read overlapping ID ranges | Mutable singleton reader, missing `@StepScope` | Scoped reader + bounds from `StepExecutionContext` |
| Only one partition takes unusually long | Data skew, hot keys, or poor query plan | Measure row counts and durations per partition; split more evenly |
| Adding threads slows execution down | DB pool/CPU/API already saturated | Profile contention, reduce concurrency, or fix bottleneck |
| Rerun produces duplicate data | Non-idempotent side effects, shifting input | Unique constraints, fixed snapshot, checkpoint/restart tests |
| Every partition writes to the same CSV | Interleaved appends, unsynchronized rollbacks | Separate files or staging table, then ordered merge |
| Need workers on other containers | Local handler runs only in a single JVM | Switch to remote partitioning with messaging transport |
| Attached explicit handler while keeping shorthand settings | Ambiguous config or unexpected handler behavior | Pick one handler registration style per version |
| Job logs show unexpected partition names | Worker name and `partitioner(workerStepName,...)` mismatch | Align runtime name and partition keys |

### Metadata for diagnostics

Query the `StepExecution` rows of a single run:

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

With the names in the example, you will see `ordersManager` and `ordersWorker:partition-0` through `ordersWorker:partition-7`. On restart, the history of **one `JobInstance`** can span multiple `JobExecution` rows; query across `JobInstance`/`JobExecution` metadata to evaluate the full picture rather than inspecting only one execution ID.

## 10. Pre-production verification checklist

A meaningful test suite should verify both **correctness** and **scalability**.

### Correctness and restart

- [ ] Run first with `gridSize=1` and with multiple partitions; output ID sets must match with zero gaps or duplicates.
- [ ] Verify all `fromId..toId` ranges are non-overlapping; properly handle empty datasets, gapped IDs, and first/last boundaries.
- [ ] Fail one partition after a few commits, restart the same `JobInstance`; verify checkpoints and idempotency.
- [ ] Intentionally finish a higher-ID partition first; business results must not depend on completion order.
- [ ] Test two concurrent jobs; each job has a distinct run key/snapshot and does not overwrite the other's data.
- [ ] Verify reader/writer/processor do not improperly share mutable state with multiple threads active.
- [ ] Simulate heavy load or DB connection exhaustion; ensure bounded timeouts/retries, clear job failure reporting, and no infinite hangs.

### Performance and operations

- [ ] Measure a single-thread baseline and end-to-end duration before increasing partition count.
- [ ] Measure executor active/queued tasks, CPU, memory/GC, DB connection pool, and p95/p99 query latency.
- [ ] Log partition count, per-partition size, step duration, item counts, and skew levels.
- [ ] Step up concurrency incrementally, stopping when throughput plateaus or error rates/latency climb clearly.
- [ ] Validate concurrent multi-job schedules and total resource budgets, not just a single job in isolation.
- [ ] Add dashboards/alerts for `FAILED` partitions, stalled partitions, SLA breaches, and sudden rollback/skip spikes.
- [ ] If deploying across multiple JVMs, confirm remote handlers and brokers are genuinely in use; never mistake a local thread pool for distributed execution.

## 11. When to choose the default handler?

| Requirement | Suitable option | Reason |
| --- | --- | --- |
| One worker step with cleanly split data; current host has capacity | **Default `TaskExecutorPartitionHandler` via builder** | Simple local config, dedicated `StepExecution` per partition |
| Need to manage handler bean directly or vary config per profile | **Explicitly declared `TaskExecutorPartitionHandler`** | Clear lifecycle and explicit place for executor/grid size |
| Single step processing independent items without context splits | **Multi-threaded step** if components are thread-safe | Less partition metadata, though checkpoint/thread safety must be managed |
| Multiple distinct business stages can run in parallel | **Parallel steps** with split flows | Parallelizes different logical steps |
| Need to scale across multiple JVMs/machines | **Remote partitioning** | Local task executor does not distribute work to other hosts |
| Input cannot be partitioned and manager reads chunks | **Remote chunking** may fit | Different from remote partitioning; watch manager read bottleneck |
| DB is already the bottleneck | **Optimize SQL/DB or reduce concurrency** | Adding threads usually raises contention without raising throughput |

### Self-check questions

**1. With `gridSize(8)` and a 2-thread executor, how many partitions run at once?** Typically at most about **2 concurrently active worker tasks**; `Partitioner` may generate 8 work units while the rest wait.

**2. If `taskExecutor(...)` is omitted, are 8 threads still guaranteed?** **No.** The default local handler in Spring Batch 5.2.x can run synchronously via `SyncTaskExecutor`.

**3. If you want to use a separately created handler bean, where is it attached to the manager?** `.partitionHandler(handler)` on `PartitionStepBuilder`, while `setStep`, `setTaskExecutor`, and `setGridSize` live on the handler bean.

**4. Does `@StepScope` alone guarantee partitions never process the same record?** **No.** Scoping isolates instances, while `Partitioner` and source data must guarantee non-overlapping ranges.

**5. Can the default `TaskExecutorPartitionHandler` run workers on another machine?** **No.** That requires remote partitioning such as `MessageChannelPartitionHandler`, a broker/transport, and a suitable `JobRepository`.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `PartitionStep`, `PartitionHandler`, `TaskExecutorPartitionHandler`, `gridSize`, and local/remote partitioning.
- [Spring Batch 5.2.x API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): setters and task execution mechanics.
- [Spring Batch 5.2.x API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `partitioner`, `step`, `partitionHandler`, `gridSize`, `taskExecutor`.
- [Spring Batch 5.2.x API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): partition `StepExecution` naming and restart behavior.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): comparing local vs. remote partitioning.

**Key takeaway:** `TaskExecutorPartitionHandler` is the **local** handler conveniently supplied by `PartitionStepBuilder` once a worker step is registered. "Default" refers to the **orchestration mechanism**, not a guarantee of concurrent execution. Actual concurrency depends on `TaskExecutor` and resources, while correctness and restartability depend on the partitioner, workers, transactions, checkpoints, and idempotency.
