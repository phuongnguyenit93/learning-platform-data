# Registering a handler for partitioning in Spring Batch

## Lesson objectives

In the **PartitionStep** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we explore how to scale Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson focuses on an essential architectural step: **registering a `PartitionHandler` on the manager `PartitionStep`** so child `StepExecution` instances are actually dispatched to workers.

After this lesson, you will be able to:

- Distinguish the responsibilities of `Partitioner`, `StepExecutionSplitter`, `PartitionHandler`, worker `Step`, and `PartitionStep`.
- Register `TaskExecutorPartitionHandler` explicitly via `partitionHandler(handler)`, or let the builder construct a handler via `step(...)` and `taskExecutor(...)`.
- Identify where `MessageChannelPartitionHandler` fits when deploying remote partitioning.
- Consistently configure `gridSize`, thread pool, worker name, `JobRepository`, transactions, and reader/writer scope.
- Design retry/restart, error handling, monitoring, and configuration verification for production operations.

> **Version scope:** Java examples follow the typical configuration style of **Spring Batch 5.2.x**. Spring Batch 6.x introduces API changes and compatibility requirements; check the Javadoc/changelog for your project's exact version. The examples below illustrate registration and orchestration, while DataSource, schema, and business classes are implemented by the actual application.

## 1. Why is `PartitionHandler` needed?

Suppose a job must reconcile 8 million orders. We split the data into 8 non-overlapping ID ranges. `Partitioner` can produce all eight `ExecutionContext` entries, yet **splitting data does not mean workers are running**. The manager needs a component that decides *where to send child `StepExecution` instances and how to await their results*.

That component is `PartitionHandler`.

```mermaid
flowchart TD
    J["Job: ordersJob"] --> M["Manager: ordersManager"]
    M --> S["StepExecutionSplitter"]
    S --> P["Partitioner: creates ExecutionContext per region"]
    P --> S
    S --> H{"PartitionHandler"}
    H -->|Local: TaskExecutorPartitionHandler| L["Thread pool in same JVM"]
    H -->|Remote: MessageChannelPartitionHandler| Q["Request channel / broker"]
    L --> W["Worker Step: ordersWorker"]
    Q --> R["Worker process 1..N"]
    R --> W2["Worker Step: ordersWorker"]
    W --> Repo[("JobRepository")]
    W2 --> Repo
    Repo --> M
```

Primary roles of the components:

| Component | Responsibility |
| --- | --- |
| `PartitionStep` | Manager-side step coordinating partitions, aggregating status, and deciding success/failure. |
| `Partitioner` | Returns `Map<String, ExecutionContext>`; each entry holds a data slice and partition name. |
| `StepExecutionSplitter` | Uses metadata and the partitioner to determine which child `StepExecution` instances must run, including on restart. |
| **`PartitionHandler`** | Receives work from the splitter, executes or sends it to workers, and collects results for the manager to aggregate. |
| Worker `Step` | Reads, processes, and writes one partition's data with its corresponding transaction and `ExecutionContext`. |
| `JobRepository` | Persists `JobExecution`, `StepExecution`, checkpoints, and metadata supporting restart. |

At the API level, `PartitionHandler` is an abstraction with one core method:

```java
Collection<StepExecution> handle(
        StepExecutionSplitter splitter,
        StepExecution managerStepExecution) throws Exception;
```

The manager calls the handler during the partition step lifecycle. The handler interacts with the splitter to obtain the step executions to process and returns the result collection. **You generally do not call `handle(...)` directly in business code**; instead, you attach the handler to the manager's builder.

### Registering a handler vs. registering a worker

- **Registering a handler:** tells the manager *which dispatch mechanism to use*.
- **Registering the worker `Step`:** supplies the implementation that executes a single partition.
- **Registering the `Partitioner`:** defines *how the data is split*.

Omitting any of the three, or naming them inconsistently, can cause job assembly to fail, workers to never receive work, or workers to process the wrong data range.

## 2. Two ways to declare local partitioning

In local partitioning, the manager and workers run in the same JVM. The typical handler is **`TaskExecutorPartitionHandler`**. Two options are widely used:

| Approach | Where the handler is configured | Best fit |
| --- | --- | --- |
| **Explicit** | Declare a `TaskExecutorPartitionHandler` bean, then call `partitionHandler(handler)` on the manager builder. | Need explicit bean/lifecycle control, reuse operational configuration, monitor the bean separately, or swap handlers per environment. |
| **Builder shorthand** | Call `step(workerStep)`, `gridSize(...)`, and `taskExecutor(...)` on `PartitionStepBuilder`; the builder creates the corresponding `TaskExecutorPartitionHandler`. | Simple local partitioning with minimal config and clear worker/executor wiring. |

**Pick one of the two approaches for a given manager.** If you provide `partitionHandler(handler)`, configure `Step`, executor, and `gridSize` directly on that handler bean; avoid supplying a custom handler while also expecting the builder to construct another handler. In remote partitioning, the message-sending handler usually must be registered explicitly or via dedicated Spring Batch Integration builders.

## 3. Example A — explicitly registering `TaskExecutorPartitionHandler`

Problem: given table `orders(id, ...)`, each partition processes an ID range and writes to `processed_order`. The example names the worker `ordersWorker` and the manager `ordersManager`.

### 3.1. Creating partitions with non-overlapping ranges

```java
@Bean
Partitioner ordersPartitioner() {
    return gridSize -> {
        long firstId = 1L;
        long lastId = 800_000L; // Illustration; production fixes snapshot/job input.
        int numberOfPartitions = Math.max(1, gridSize);
        long width = (lastId - firstId + numberOfPartitions)
                / numberOfPartitions;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (int i = 0; i < numberOfPartitions; i++) {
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

With `gridSize = 8`, we get eight slices, each covering up to 100,000 IDs. The keys `partition-0`, `partition-1`... are **partition** names, not handler bean names. The default `StepExecutionSplitter` combines the worker step name with each partition name to produce names such as `ordersWorker:partition-0`.

ID counts do not equal actual record counts if IDs have gaps. For skewed data, you can partition by histogram, tenant, shard, or a metric closer to actual processing cost.

### 3.2. Creating the worker step and `StepExecution`-scoped reader

```java
@Bean("ordersWorkerStep")
Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("ordersReader") ItemReader<Long> reader,
        @Qualifier("ordersWriter") ItemWriter<Long> writer) {

    return new StepBuilder("ordersWorker", jobRepository)
            .<Long, Long>chunk(500, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}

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

Because `ordersReader` maintains paging state, we use **`@StepScope`** so each child `StepExecution` gets its own reader instance and ID bounds. Child steps run in the same JVM but must never share a mutable cursor of an un-thread-safe singleton reader.

The business writer needs proper transactions, unique constraints, and idempotency. For instance, with PostgreSQL, `processed_order(order_id PRIMARY KEY)` can write via `INSERT ... ON CONFLICT DO NOTHING`; if using `JdbcBatchItemWriter`, pay attention to `assertUpdates` when SQL intentionally allows 0 updated rows for existing records.

> The code above only defines the worker step and reader. The writer, business schema, `DataSource`, and transaction manager must be provided by the application. A writer that "works" without idempotency can create duplicate effects during retry or restart.

### 3.3. Configuring a bounded executor

```java
@Bean("ordersPartitionExecutor")
TaskExecutor ordersPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-partition-");
    executor.initialize();
    return executor;
}
```

Here `gridSize` arranges 8 partitions, yet the executor allows at most **4 worker tasks** to run concurrently. The remaining four partitions can wait in the queue; this is expected behavior. Do not infer that `gridSize=8` runs 8 threads.

### 3.4. Declaring the handler bean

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
```

The three most important settings here are:

- **`setStep(workerStep)`:** the worker `Step` actually executed by the handler.
- **`setTaskExecutor(executor)`:** where worker `StepExecution` tasks are submitted to the thread pool.
- **`setGridSize(8)`:** hint for the number of partitions passed to the splitter/partitioner for a run; not the guaranteed number of concurrent workers.

The `TaskExecutorPartitionHandler` bean belongs to the **manager**, not the worker `Step`. When instantiated by the Spring container, standard Spring bean lifecycle callbacks apply; you do not call `handle(...)` manually to kick off partitions.

### 3.5. Attaching the handler to the manager `PartitionStep`

```java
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

@Bean
Job ordersJob(
        JobRepository jobRepository,
        @Qualifier("ordersManagerStep") Step manager) {

    return new JobBuilder("ordersJob", jobRepository)
            .start(manager)
            .build();
}
```

**The exact registration call is `.partitionHandler(handler)`** on `PartitionStepBuilder`. Then `.build()` creates the manager step passed to `Job`.

Identifiers that must stay consistent:

```text
manager Step runtime name         ordersManager
worker Step runtime name          ordersWorker
partitioner(workerStepName, ...)  ordersWorker
handler.setStep(...)              ordersWorker Step
partition key                      partition-0
worker StepExecution name          ordersWorker:partition-0
```

The bean name `ordersWorkerStep` is the lookup name in Spring IoC. The runtime name `ordersWorker` is what gets used to name child `StepExecution` instances in this example.

### 3.6. What happens when the job runs

1. `ordersJob` starts `ordersManager`.
2. `PartitionStep` uses the splitter with the partitioner to resolve child `StepExecution` instances; metadata is saved in `JobRepository`.
3. The manager invokes the registered handler. `TaskExecutorPartitionHandler` submits the `StepExecution` instances to the executor.
4. Each worker `Step` runs with its own `ExecutionContext`, reads its ID range, and commits by chunk.
5. The handler returns the result collection to the manager once all required tasks finish.
6. The manager aggregates status: if any partition fails, the overall manager step result cannot be considered successful simply because other partitions completed.

Partitions may complete **out of name order**, and a thread pool provides no global ordering.

## 4. Example B — letting the builder create the local handler

If you do not need a separate handler bean, configuration can be shorter:

```java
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
```

In Spring Batch 5.2.x, this builder branch constructs the corresponding `TaskExecutorPartitionHandler` to run workers. Snippets A and B are **two alternatives**; do not register two `ordersManagerStep` beans simultaneously in the same application.

| Concern | Separate handler bean | Shorthand configuration |
| --- | --- | --- |
| Handler object | Bean declared by you | Created by builder |
| Where worker is set | `handler.setStep(workerStep)` | `.step(workerStep)` |
| Where executor is set | `handler.setTaskExecutor(executor)` | `.taskExecutor(executor)` |
| Where grid size is set | `handler.setGridSize(8)` | `.gridSize(8)` |
| Attaching to manager | `.partitionHandler(handler)` | Builder attaches created handler |
| Extensibility | Can swap `PartitionHandler` implementation | Ideal for common local partitioning |

**What to avoid:** Configuring an explicit handler bean while still calling `.step(...)`, `.taskExecutor(...)`, and `.gridSize(...)` expecting them to mutate the internals of the provided handler. When supplying an explicit handler, treat the handler bean as the place to configure its runtime settings, and verify builder behavior against your exact Spring Batch version.

## 5. Registration in XML configuration

In applications using the Spring Batch XML namespace, the handler can be declared inline inside `<partition>`:

```xml
<job id="ordersJob">
    <step id="ordersManager">
        <partition step="ordersWorker"
                   partitioner="ordersPartitioner">
            <handler grid-size="8"
                     task-executor="ordersPartitionExecutor"/>
        </partition>
    </step>
</job>
```

The inline `handler` here is the standard way to configure local partitioning. `ordersWorker`, `ordersPartitioner`, and `ordersPartitionExecutor` must be declared in the Spring context with a version-compatible namespace/schema.

If you want to **register the handler as a separate bean**, you can configure:

```xml
<bean id="ordersPartitionHandler"
      class="org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler">
    <property name="step" ref="ordersWorker"/>
    <property name="taskExecutor" ref="ordersPartitionExecutor"/>
    <property name="gridSize" value="8"/>
</bean>

<job id="ordersJob">
    <step id="ordersManager">
        <partition step="ordersWorker"
                   partitioner="ordersPartitioner">
            <handler ref="ordersPartitionHandler"/>
        </partition>
    </step>
</job>
```

The `<handler ref="..."/>` tag points to a bean implementing `PartitionHandler`; `<partition step="...">` specifies the worker step name. Element names and declarations depend on the XSD version, so never mix a legacy Spring Batch snippet with newer Java APIs without checking compatibility.

**Declaring a bean in the context does not automatically wire it into the manager.** In Java you must still pass it via `.partitionHandler(handler)`; in XML you must have `<handler ref="..."/>` (or an inline handler) placed properly inside `<partition>`.

## 6. Remote partitioning: swapping the handler when workers run in other processes

`TaskExecutorPartitionHandler` only uses an executor within **a single JVM**. When the manager must send `StepExecution` tasks to workers in other containers or hosts, implement remote partitioning via Spring Batch Integration, typically using **`MessageChannelPartitionHandler`**.

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant H as MessageChannelPartitionHandler
    participant Q as Broker/Queue
    participant W as Remote worker
    participant R as Shared JobRepository
    M->>H: Invoke registered handler
    H->>Q: StepExecutionRequest
    Q->>W: Deliver request
    W->>R: Look up StepExecution and ExecutionContext
    W->>W: Run ordersWorker
    W->>R: Commit and update status
    H->>R: Poll status (one mode)
    R-->>H: Completed StepExecutions
    H-->>M: Aggregate results
```

Two common mechanisms exist for receiving results from workers:

- **Polling `JobRepository`:** the manager queries child `StepExecution` status after sending requests; no separate business reply channel is needed.
- **Reply via messaging:** workers send replies and an aggregator combines results for the manager. This requires correlation, sequence metadata, receive timeouts, and policies for missing or late replies.

### Example message-based handler declaration with polling

This is a **manager-side** configuration pattern for Spring Batch Integration 5.2.x:

```java
@Bean("remoteOrdersPartitionHandler")
MessageChannelPartitionHandler remoteOrdersPartitionHandler(
        @Qualifier("partitionRequests") MessageChannel requests,
        JobExplorer jobExplorer) {

    MessagingTemplate template = new MessagingTemplate();
    template.setDefaultChannel(requests);
    template.setSendTimeout(10_000L);

    MessageChannelPartitionHandler handler =
            new MessageChannelPartitionHandler();

    handler.setStepName("ordersWorker");
    handler.setGridSize(8);
    handler.setMessagingOperations(template);
    handler.setJobExplorer(jobExplorer);
    handler.setPollInterval(2_000L);
    handler.setTimeout(1_800_000L);
    return handler;
}

@Bean("ordersManagerStep")
Step remoteOrdersManagerStep(
        JobRepository jobRepository,
        Partitioner ordersPartitioner,
        @Qualifier("remoteOrdersPartitionHandler") PartitionHandler handler) {

    return new StepBuilder("ordersManager", jobRepository)
            .partitioner("ordersWorker", ordersPartitioner)
            .partitionHandler(handler)
            .build();
}
```

`partitionRequests` is an in-process Spring Integration channel. To dispatch work to another JVM, **you must connect the channel to an outbound adapter targeting a broker** and configure an inbound adapter on the worker; defining a `DirectChannel` in two separate JVMs does not automatically send messages over the network. Workers must register a `StepExecutionRequestHandler`/appropriate worker integration config, define `ordersWorker`, and access **the same `JobRepository`** to retrieve `StepExecution`.

The pattern above uses **polling**; if switching to a reply channel, you must configure the reply path and corresponding aggregator rather than merely adding an arbitrary channel. `setTimeout` must accommodate the longest partition with headroom; a manager-side timeout does not necessarily stop running workers.

When using Spring Batch Integration, specialized builders are also available (such as `RemotePartitioningManagerStepBuilderFactory` in 5.x) to construct manager/workers and wire them automatically. **Do not manually attach `.partitionHandler(...)` onto a specialized manager builder if that API already manages the handler itself.** Choose one configuration path for your version and check Javadoc.

## 7. Conditions for a handler to work correctly

### 7.1. Worker names must be consistent

```text
new StepBuilder("ordersWorker", ...)
.partitioner("ordersWorker", partitioner)
handler.setStep(workerStep)             // local
handler.setStepName("ordersWorker")      // remote
```

In local partitioning, the splitter's worker name and the actual `Step` name should match. In remote partitioning, the worker name must also match the step resolved by the worker process. Otherwise, requests may reach a worker yet fail to identify which step to run.

### 7.2. One `StepExecution` per partition

Each partition receives its own `ExecutionContext` (such as `fromId/toId`). `@StepScope` helps provide stateful readers per `StepExecution`. Never share a single cursor, mutable iterator, or un-thread-safe writer buffer across concurrently running partitions.

### 7.3. Data must be isolated or synchronized

Two partitions writing to the same set of rows can contend on locks, commit out of order, or cause lost updates. Partition by non-overlapping keys, or use optimistic locking, idempotency keys, and proper transactions. If global ordering of an output file is required, have each partition write separately and perform a sorted merge after the manager succeeds.

### 7.4. The handler does not replace worker transactions/retries

The handler is responsible for **coordination**. Checkpoints, skips, retries, and commits are handled at the worker step/chunk level; side-effect correctness depends on the writer and transactions. Replacing `TaskExecutorPartitionHandler` with `MessageChannelPartitionHandler` does not automatically provide business-level exactly-once semantics.

### 7.5. Work splitting must be stable across restarts

For the same `JobInstance` and restart target, keep worker names, partition names, data bounds, snapshots, and splitting logic stable. Changing `gridSize` or the partitioner algorithm between a failed run and its restart can shift data ranges, even if some partition names stay identical.

## 8. When one partition fails, what does the handler return?

Example with four partitions:

| Partition | Outcome | Impact on manager |
| --- | --- | --- |
| `partition-0` | COMPLETED | Data written successfully; normally does not need to re-run on standard restart |
| `partition-1` | COMPLETED | Same as above; writer still needs duplicate protection |
| `partition-2` | FAILED | Manager must reflect failure; partition can be reconsidered on restart |
| `partition-3` | COMPLETED | May have completed after another partition raised an error |

`PartitionHandler` collects execution results (or recorded metadata results) for `PartitionStep` to aggregate. **There is no global transaction rolling back already-committed partitions** just because one partition fails. Depending on failure mode and flow configuration, other workers may continue until they finish.

Procedure when failures occur:

1. Identify which `JobExecution` and child `StepExecution` failed via `JobRepository`.
2. Inspect the worker error: invalid data, DB deadlock, connection exhaustion, broker timeout, or reader/handler misconfiguration.
3. Verify committed side effects of succeeded partitions and the failed slice.
4. Fix the root cause and restart **the same `JobInstance`** when continuing a run; do not attach new identifying `JobParameters` merely to bypass a failed state.
5. Verify total record counts, unique keys, checkpoints, and final job status before publishing downstream.

**Idempotency is required regardless of how the handler is registered:** if a worker finishes processing yet the message/reply is lost, the manager may fail to observe the outcome in time, and redelivery can create duplicate effects unless the writer is protected.

## 9. Measuring throughput to choose the handler and `gridSize`

Proper handler registration is only a necessary condition. A suitable handler must fit the actual resource limits of the job.

Suppose 8 partitions run on a 4-thread executor. If each partition takes roughly 5 minutes and load is balanced, two waves of work can finish in about 10 minutes **excluding overhead and resource contention**. Increasing the pool to 8 threads is not guaranteed to drop runtime to 5 minutes if the DB is already saturated or partitions are unbalanced.

| Symptom | Possible bottleneck | Inspection/tuning direction |
| --- | --- | --- |
| Long executor queue, low CPU | Too few threads or workers waiting on I/O | Measure active/queued tasks, pool, and I/O; increase with bounds |
| 100% CPU, rising GC | Processor logic or object allocation | Profile CPU/GC; optimize processing before adding partitions |
| Rising DB pool pending waits | Undersized connection pool or overloaded DB | Measure active/pending connections and query latency; reduce concurrency |
| Last partition runs abnormally long | Data skew / uneven partitioning | Re-partition by actual volume; avoid oversized slices |
| High metadata DB load | Too many steps/commits or aggressive polling | Tune `gridSize`, chunk size, and poll interval |
| Growing message queue lag (remote) | Broker, consumers, acks, or DB slowdown | Measure queue depth, consumer throughput, and redeliveries |
| Restart reads/writes duplicates | Unstable partition mapping or writer | Pin snapshot, protect data keys, and inspect checkpoints |

### Metrics to record

- Total duration of the job, manager step, and each worker partition.
- `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount`.
- Counts of `COMPLETED/FAILED/STARTED` partitions, slowest partition, and processing-time distribution.
- Pool active/queued threads, CPU, heap/GC, DB pool active/pending connections, DB query p95/p99.
- For remote: queue depth, message redeliveries, consumer rate, poll interval, and timeouts.

**Tuning principle:** Raising `gridSize` first increases the number of work units, not raw processing capacity. Active worker count and DB/API capacity determine throughput. Benchmark under realistic load rather than timing a single small partition.

## 10. Common mistakes when registering a handler

| Error | Symptom | Fix |
| --- | --- | --- |
| Created handler bean without attaching to manager | Job does not dispatch through the intended handler | Use `.partitionHandler(handler)` or `<handler ref="..."/>` in the right place |
| Missing `handler.setStep(...)` in local setup | Handler does not know which worker step to run | Pass the matching worker `Step` bean |
| Remote `setStepName(...)` does not match worker | Worker cannot find the step from incoming request | Align manager, splitter, handler, and worker deployment names |
| Using default `SyncTaskExecutor` while expecting parallelism | Partitions run sequentially one by one | Supply an async executor with an appropriately sized, measured thread pool |
| Singleton reader with mutable state | Duplicate reads, missed rows, concurrency errors | Use `@StepScope`, dedicated reader per partition, or enforce thread safety |
| Increasing `gridSize` past DB/API capacity | Pool exhaustion, locks, timeouts, lower throughput | Cap concurrency and optimize the real bottleneck |
| Changing partition names or bounds on restart | Completed work is not recognized properly | Keep mappings stable per `JobInstance` |
| Remote missing transport adapters | Messages stay inside one `ApplicationContext` | Connect channels to a broker and configure worker inbound adapters |
| Manager times out prematurely | Manager reports failure while workers still run | Size timeout to workload and reconcile metadata |
| Non-idempotent writer | Redelivery/restart produces duplicate data | Use unique constraints, upserts, or idempotency keys |

## 11. Pre-production verification

A meaningful verification suite should cover:

1. **Configuration:** Context has exactly one manager step using the intended handler; `workerStepName` matches the worker name; `PartitionHandler` bean is wired into the builder.
2. **Data coverage:** Partitions 0..N read exact `ExecutionContext` ranges with no overlaps or gaps; test non-contiguous IDs and an empty dataset as well.
3. **Concurrency:** Run with a single-thread executor and a multi-thread executor; confirm active partition count respects bounds and business results stay identical.
4. **Restart:** Fail one worker after committing a few chunks, then restart the same `JobInstance`; verify completed partitions cause no duplicate effects.
5. **Ordering:** Intentionally let a higher-ID partition finish first; confirm results do not depend on completion order.
6. **Resource budget:** Run realistic load tracking CPU, DB pool, lock waits, GC, and throughput; avoid benchmarking a single job in isolation if production runs multiple jobs concurrently.
7. **Remote (if applicable):** Kill a worker or interrupt the broker; verify timeouts, redelivery, metadata, idempotency, and recovery.
8. **Observability:** Query `BATCH_STEP_EXECUTION` by `JOB_EXECUTION_ID` to distinguish the manager and workers; check counts and statuses.

Sample verification query:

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

With 8 partitions, expect one `ordersManager` and names `ordersWorker:partition-0` through `ordersWorker:partition-7` in a normal run. On restart, `JobExecution` scope may differ; for the complete history of a `JobInstance`, join metadata across `JobInstance`/`JobExecution`/`StepExecution` tables.

## 12. Which registration approach should you choose?

| Scenario | Recommendation |
| --- | --- |
| Starting local partitioning with workers in the same JVM | Use builder shorthand with `.step(workerStep).taskExecutor(executor).gridSize(n)` |
| Need a separate handler bean to manage, control config, or swap implementations | Create `TaskExecutorPartitionHandler` and pass via `.partitionHandler(handler)` |
| Using Spring Batch XML namespace | Use `<handler grid-size="..." task-executor="..."/>` or reference a bean via `ref` |
| Workers run across multiple JVMs/machines | Use `MessageChannelPartitionHandler` / remote partitioning builders and messaging infrastructure |
| Single step has independent items without needing partitions | Consider a multi-threaded step; verify thread safety |
| Distinct business steps can run concurrently | Consider parallel steps with `Flow.split(TaskExecutor)` |
| DB/API is already saturated | Optimize SQL, concurrency, indexes, and pools before increasing partitions |

**Key takeaway:** `Partitioner` decides **how work is split**; `PartitionHandler` decides **where work is sent and how results are collected**; `PartitionStep` is the manager combining both. Registering a handler with `.partitionHandler(handler)` (or builder shorthand) only works reliably when worker names, data ranges, transactions, resources, and restart strategy are aligned as well.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `PartitionStep`, `PartitionHandler`, `TaskExecutorPartitionHandler`, and XML/Java examples.
- [Spring Batch 5.2.x API — PartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/PartitionHandler.html): interface coordinating child `StepExecution` instances.
- [Spring Batch 5.2.x API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `partitionHandler(...)`, `step(...)`, `gridSize(...)`, `taskExecutor(...)`.
- [Spring Batch 5.2.x API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): `setStep(...)`, `setTaskExecutor(...)`, `setGridSize(...)`.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote partitioning and messaging between manager and workers.
