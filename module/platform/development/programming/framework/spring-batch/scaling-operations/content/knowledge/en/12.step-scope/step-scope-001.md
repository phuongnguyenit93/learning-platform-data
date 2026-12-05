# Why is Step Scope Needed When Partitioning in Spring Batch?

## 1. Context: Multiple Partitions Running the Same Step Definition

When a job has to process millions of records, a common scaling approach is to split the data into independent **partitions** and have multiple workers process them concurrently. For example, an `orders` table has 10,000 orders; instead of a single reader scanning the entire table, we split it into four ID ranges:

| Partition | `minId` | `maxId` | Work |
|---|---:|---:|---|
| `range0` | 1 | 2,500 | Read and process IDs from 1 to 2,500 |
| `range1` | 2,501 | 5,000 | Read and process IDs from 2,501 to 5,000 |
| `range2` | 5,001 | 7,500 | Read and process IDs from 5,001 to 7,500 |
| `range3` | 7,501 | 10,000 | Read and process IDs from 7,501 to 10,000 |

The ranges here are for illustration only. In practice, ID ranges must reflect the actual data and be designed so that there are no overlaps and no gaps.

Spring Batch creates a **separate `StepExecution` for each partition**; each execution has its own `ExecutionContext`. These executions can share the same **worker Step definition** in the application configuration. These are two different concepts:

- **Step definition** describes how to read, process, write, and configure chunks and transactions.
- **Partition `StepExecution`** is a specific execution instance carrying its own partition name, status, counters, checkpoints, and context data.

Reusing a worker Step configuration **does not mean** workers should share the same stateful reader instance. For instance, if all four partitions use a single `JdbcCursorItemReader`, they risk sharing the same cursor or read state. Each partition also needs its exact `minId` and `maxId` bound at execution time.

That is precisely why `@StepScope` comes into play in partitioning.

## 2. What Does Step Scope Solve?

Spring Batch's `@StepScope` creates beans scoped to **a single `StepExecution`**. Spring provides a scoped proxy to the consumer of the bean; the actual target object is created when the corresponding execution is active.

For partitioning, that mechanism provides two essential benefits:

1. **Late binding:** the bean retrieves configuration from the current partition's `stepExecutionContext`, such as `minId`, `maxId`, or an input path, instead of trying to resolve those values at application startup.
2. **State isolation:** each `StepExecution` gets its own step-scoped target bean instance. A reader's cursor, counter, resources, or checkpoint state for partition A is not shared with partition B via the same target bean.

The following diagram illustrates this relationship:

```mermaid
flowchart TD
    M["Manager Step"] --> P["Partitioner creates ExecutionContext"]
    P --> A["StepExecution range0<br/>minId=1, maxId=2500"]
    P --> B["StepExecution range1<br/>minId=2501, maxId=5000"]
    P --> C["StepExecution range2<br/>minId=5001, maxId=7500"]
    P --> D["StepExecution range3<br/>minId=7501, maxId=10000"]
    A --> RA["@StepScope Reader A"]
    B --> RB["@StepScope Reader B"]
    C --> RC["@StepScope Reader C"]
    D --> RD["@StepScope Reader D"]
```

Inside the manager, a `Partitioner` sets up distinct inputs for each partition. When a worker executes, the scoped proxy resolves to the target object belonging to the current `StepExecution`. Therefore, a single bean declaration method can be configured once while producing multiple independent readers per partition.

**Important distinction:** `@StepScope` only guarantees bean scoping per `StepExecution`; it **does not automatically make every component thread-safe**, nor does it guarantee transactions, retries, restarts, or duplicate-free writes. Those properties must be designed and tested separately.

## 3. Commonly Confused Scopes and Contexts

| Concept | Scope | Usage in Partitioning |
|---|---|---|
| Singleton Spring bean (default) | One instance in the application context | Suitable for **stateless** components or components safe to share; unsuitable for stateful cursor readers shared across partitions |
| `@StepScope` | One target object per `StepExecution` | Best suited for readers, tasklets, processors, or writers that need partition-specific parameters or state |
| `@JobScope` | One object per `JobExecution` | Can read job-level values, but **does not isolate individual partitions**; care is also needed when configuring job-scoped beans in multi-threaded processing |
| `jobParameters` | Input parameter set of the `JobExecution` | Partitions typically see the same values, such as the business date |
| `jobExecutionContext` | Shared context of a `JobExecution` | Used for job-level data, not as a place to store per-partition parameters |
| `stepExecutionContext` | Context of **a single** `StepExecution` | Holds `minId`/`maxId` keys, file names, or shards corresponding to the partition |

Examples of SpEL syntax when declaring a `@StepScope` bean:

```java
@Value("#{stepExecutionContext['minId']}") Long minId
@Value("#{stepExecutionContext['maxId']}") Long maxId
@Value("#{jobParameters['businessDate']}") String businessDate
@Value("#{jobExecutionContext['tenant']}") String tenant
```

`businessDate` and `tenant` may be identical across partitions; `minId` and `maxId` are retrieved from the current `StepExecution` and can therefore differ.

A common mistake is using `@JobScope` for a reader across multiple partitions under the assumption that each worker is a separate job. In reality, they are multiple `StepExecution` instances belonging to the same `JobExecution`. Consequently, `@JobScope` cannot replace `@StepScope`.

## 4. Complete Example: Partitioning by ID Range

The example below illustrates **local partitioning**, using the Spring Batch 5.x API and Java 17. A manager splits the ID range; four workers can run on different threads. Each reader uses its own JDBC cursor, bounded by the `minId` and `maxId` received by its partition.

Assume the data table has the following schema:

```sql
CREATE TABLE orders (
    id        BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
```

In this example, we update the `processed` flag by ID. This is an **idempotent (safely repeatable)** write effect: updating an ID to `true` multiple times still yields the same final state. This write pattern is suitable for demonstrating restarts and retries; operations such as disbursing funds, sending emails, or calling APIs must have additional deduplication mechanisms.

### 4.1. Partitioner Creating Data for Each StepExecution

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderPartitionConfiguration {

    record Order(long id) {}

    @Bean
    Partitioner orderPartitioner() {
        return gridSize -> {
            // Hardcoded for clarity. Production needs to determine the ID range
            // from a stable dataset across runs and restarts.
            long firstId = 1L;
            long lastId = 10_000L;

            int partitionsRequested = Math.max(gridSize, 1);
            long total = lastId - firstId + 1;
            long size = (total + partitionsRequested - 1)
                    / partitionsRequested;

            Map<String, ExecutionContext> result = new LinkedHashMap<>();
            int partitionNumber = 0;

            for (long from = firstId; from <= lastId; from += size) {
                long to = Math.min(from + size - 1, lastId);

                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", from);
                context.putLong("maxId", to);

                result.put("range" + partitionNumber++, context);
            }
            return result;
        };
    }
}
```

Each entry in `Map<String, ExecutionContext>` provides a **partition name** and an **isolated context**. With `gridSize = 4`, the example generates four ranges as shown in the table at the beginning. Here `gridSize` is a hint for the number of partitions requested by the manager; the actual number of partitions still depends on the `Partitioner` logic.

Points to note regarding scope:

- `Partitioner` can be a singleton if it holds no mutable state across invocations.
- Do not store `minId`/`maxId` in a mutable field of the `Partitioner` or a singleton bean for workers to read concurrently.
- Only put small, serializable, and necessary values into `ExecutionContext`; do not place connections, cursors, streams, or large objects inside it.

### 4.2. Reader Fetching the Exact ID Range Using @StepScope

Add the following bean to the **same configuration class** above:

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

// Placed in OrderPartitionConfiguration
@Bean
@StepScope
JdbcCursorItemReader<Order> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    return new JdbcCursorItemReaderBuilder<Order>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id
                   FROM orders
                  WHERE id BETWEEN ? AND ?
                  ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxId);
            })
            .rowMapper((rs, rowNum) -> new Order(rs.getLong("id")))
            .saveState(true)
            .build();
}
```

When the application builds the worker Step definition, Spring can inject a **proxy** of `orderReader` without initializing the actual cursor yet. When partition `range2` runs, it supplies `minId = 5001` and `maxId = 7500`; only then is the target reader for that partition created with the two matching parameters.

Returning the concrete type `JdbcCursorItemReader<Order>` from the `@Bean` method helps Spring Batch see the required reader interfaces, including the `ItemStream` lifecycle for opening, updating checkpoints, and closing resources. A stateful reader needs a dedicated target instance per `StepExecution`.

If you omit `@StepScope` while still injecting `stepExecutionContext` when creating a singleton, the application typically lacks an active step context to evaluate the expression, or the reader ends up designed to share data across the wrong partitions.

### 4.3. Writer and Worker Step

The example writer is stateless and updates status by primary key. A singleton writer can be used if its entire mechanism is safe for reuse across workers; the driver, connection pool, and transaction manager must be properly configured.

```java
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

// Placed in OrderPartitionConfiguration
@Bean
JdbcBatchItemWriter<Order> orderWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<Order>()
            .dataSource(dataSource)
            .sql("UPDATE orders SET processed = true WHERE id = ?")
            .itemPreparedStatementSetter(
                    (order, ps) -> ps.setLong(1, order.id()))
            .assertUpdates(true)
            .build();
}

@Bean
Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<Order> orderReader,
        JdbcBatchItemWriter<Order> orderWriter) {

    return new StepBuilder("workerStep", jobRepository)
            .<Order, Order>chunk(100, transactionManager)
            .reader(orderReader)
            .writer(orderWriter)
            .build();
}
```

The `workerStep` method receives the reader proxy. The worker step can be used by multiple `StepExecution` instances, and whenever each partition needs to read, the proxy routes to the target reader belonging to that specific partition's step context.

Note: `saveState(true)` allows the reader to write its state to `ExecutionContext` at checkpoints. For a restart to be meaningful, the input query must have a deterministic order and must not change in a way that shifts the cursor position. In the example, the query reads **by ID range without filtering `processed = false`**; if it filtered by a flag modified by the writer, combining that with a read-count checkpoint could cause records to be skipped upon restart.

### 4.4. Manager Step Distributing Partitions

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

// Placed in OrderPartitionConfiguration
@Bean
TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step managerStep(
        JobRepository jobRepository,
        Partitioner orderPartitioner,
        Step workerStep,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner("workerStep", orderPartitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
}
```

Then a standard `Job` runs `managerStep`. The snippets are split by responsibility for readability; when assembling them into an application, place the `@Bean` methods inside the configuration class, add the corresponding imports, and configure `DataSource`, `JobRepository`, `PlatformTransactionManager`, and Spring Batch metadata tables.

In a Spring Boot application, use the Spring Batch auto-configuration mechanism appropriate for the version in use. There is no need to add `@EnableBatchProcessing` solely to use `@StepScope` in a Boot configuration that already registers the scopes automatically.

**Key takeaway from the example:** all four partitions reference the `workerStep` definition, while `@StepScope` ensures each partition gets an independent `JdbcCursorItemReader` and each reader receives the exact ID range.

## 5. What Happens Along the Execution Lifecycle

The execution flow can be understood in the following order:

1. **Application startup:** Spring registers the manager Step definition, worker Step definition, and the scoped proxy for the reader. No partition-specific `minId`/`maxId` exists yet.
2. **Job starts:** the manager invokes `Partitioner`, receives pairs of partition names and `ExecutionContext`, and creates/prepares a `StepExecution` for each partition.
3. **Worker is triggered:** the current `StepExecution` is bound to the worker's execution environment; Spring Batch exposes the step context so scope expressions can access it.
4. **Target object is created:** the first time the worker uses the reader proxy, `@StepScope` instantiates the target reader for that partition and resolves `stepExecutionContext['minId']`/`['maxId']`.
5. **Reading and checkpointing:** each worker processes chunks within its own transaction; `ItemStream` information and `StepExecution` state are persisted through `JobRepository` according to the step policy.
6. **Completion:** each partition ends with a completed or failed status; the manager aggregates the results, and step-scoped resources are cleaned up according to the step lifecycle.

Because these are distinct `StepExecution` instances, one partition failing does not mean already completed partitions must be re-executed on restart. However, exact restart behavior also depends on job configuration, partition handler, metadata state, and the stability of the partitioned data.

## 6. Does @StepScope Equal Thread Safety?

**No.** You must distinguish between two concurrency models that are frequently confused:

| Model | Which `StepExecution` do threads / workers use? | Role of `@StepScope` |
|---|---|---|
| **Partitioned Step** (local or remote) | Each partition has its own `StepExecution` | A step-scoped reader gets a separate instance per partition; suitable for isolating cursors, resources, and partition parameters |
| **Multi-threaded Step** (a single Step configured with a `TaskExecutor` to process chunks) | Multiple threads execute **a single `StepExecution`** | Threads still belong to **the same step scope**, so they can share the same step-scoped reader; `@StepScope` **does not** make a reader thread-safe |
| **Parallel Steps** via a split flow | Each Step in the flow has its own `StepExecution` | Step-scoped beans are isolated between executions that require state, though shared external resources must still be checked |

In local partitioning, workers may run on different threads, but `StepScope` isolates by **`StepExecution`**, not arbitrarily by thread. This distinction helps in selecting the right architecture.

Aspects to evaluate beyond scope include:

- **Reader/processor/writer:** components with buffers, cursors, file handles, accumulators, counters, or mutable caches should be instantiated separately if their state pertains to a single partition. For stateless writers, sharing can be appropriate.
- **External resources:** two separate readers can still contend on the same table, row locks, output file, or external service. Ensure data ranges do not overlap and avoid concurrent writes to the same unsupported destination.
- **Connections and transactions:** the effective worker count must be balanced against the connection pool, I/O bandwidth, CPU, database locking behavior, and target service limits. Increasing `gridSize` does not guarantee a proportional increase in throughput.
- **Side effects:** calling payment APIs, sending emails, or publishing messages can repeat during retries/restarts. You need idempotency keys, outboxes, unique constraints, or a re-runnable output design.

## 7. Retries, Restarts, and Stable Partition Design

`@StepScope` helps each partition receive its own parameters at runtime, but reliable large-scale data processing requires meeting the following additional conditions.

### Non-overlapping Data Boundaries

If splitting by ID, use mutually exclusive ranges that fully cover the target dataset. Use `BETWEEN minId AND maxId` for each closed range; the next range must start at `maxId + 1`. For sparsely distributed data, equal-width ID ranges can cause skewed workloads; consider splitting by row count, hash buckets, dates, or appropriate shards.

If splitting by file, place a **distinct file name** into each `ExecutionContext` and use a `@StepScope` reader that resolves its resource from that key. Never let multiple partitions move the same file pointer.

### Stability on Restart

The `Partitioner` should produce stable partition names and ranges for the same job instance, or use a mechanism to persist a snapshot/input boundaries. Arbitrarily recomputing partitions from `MAX(id)` or current row counts can create new ranges, new names, or overlaps after a failed run. A completed partition needs to be consistently identified via `StepExecution` metadata; restart configuration must account for both completed and failed partitions.

`ItemStream` checkpoints rely on reader state. Therefore, do not alter the result set or traversal order based on write progress if the reader will resume from its previous position. Clearly define data update logic, read ordering, transactions, isolation levels, and new data arriving while the job runs.

### Retries and Idempotency

Suppose the writer has called an external system, but the chunk rolls back in the database. On retry, the external side effect may occur a second time. `@StepScope` does not prevent this. Sound designs typically employ one or more mechanisms:

- Unique keys per business operation, upserts, or deterministic key-based writes.
- Idempotency keys when invoking external services.
- Transactional outbox to decouple data writes from event emission.
- Explicit retry/skip policies for transient errors and data errors; log the partition ID for traceability.

Do not arbitrarily disable `saveState` just to avoid restart errors; determine whether saving checkpoints suits the reader type and the stability of the data source.

## 8. When Should @StepScope Be Used?

| Component | Should `@StepScope` be used? | Reason |
|---|---|---|
| `FlatFileItemReader` reading file name from `stepExecutionContext` | **Yes** | Each partition opens its own file and maintains its own read position |
| `JdbcCursorItemReader` reading ID bounds from context | **Yes** | Requires late binding and an isolated cursor |
| `ItemProcessor` holding partition-specific state | **Yes, or redesign as stateless** | Avoids shared mutable state |
| `ItemWriter` holding per-partition buffers or output resources | **Usually yes** | Needs dedicated resources and checkpoints |
| Stateless, thread-safe `ItemWriter` using a standard connection pool | **Not required** | Can be a singleton if safe |
| `Partitioner` computing ranges and returning a `Map` | **Usually no** | Runs on the manager; can be stateless |
| `Tasklet` receiving partition-specific parameters from context | **Yes** | Uses late binding for the proper execution |
| Pure function utilities or immutable mappers | **Not required** | No partition-dependent state |

A valid alternative is to let a component receive `StepExecution` via a listener or access the context during execution; this approach may be needed for certain algorithms. `@StepScope` is usually more concise and maintainable when the main goal is **passing parameters to beans** and isolating resources.

## 9. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Cannot resolve `stepExecutionContext` at startup | Bean created as singleton, or scope not registered | Use `@StepScope` and configure Batch according to your version |
| All partitions read the same ID range | Accidentally reading `jobParameters`/shared field; not passing separate `minId`/`maxId` | Check the `ExecutionContext` created by `Partitioner` and the reader's SpEL expressions |
| `Scope 'step' is not active` | Accessing a step-scoped target bean outside an active `StepExecution` | Access through the worker step when the job runs; in tests, use an appropriate step-scope test environment |
| Duplicate reads or corrupted cursor | Stateful reader is shared, partitions overlap, or read source is unstable | Isolate the reader with `@StepScope`, verify data ranges and query ordering |
| Restart skips records | Dataset/query changed after checkpoint, or partitions were recomputed differently | Stabilize input and partition names; re-evaluate checkpoints, transactions, and idempotency |
| Workers stall, throughput does not scale | Too many partitions for the DB pool, table locks, I/O, or target API | Measure read/write/commit times, DB pool, lock waits; reduce concurrency or tune partitioning |
| `@StepScope` bean still hits race conditions in a multi-threaded step | Multiple threads belong to the same `StepExecution` | Use a thread-safe reader, appropriate synchronization, or consider partitioning |

During operations, monitor `readCount`, `writeCount`, `commitCount`, `rollbackCount`, per-partition duration, and the error status of each `StepExecution` in Spring Batch metadata. Including the partition name in logs helps detect overloaded partitions or skewed data splits.

## 10. Checklist for Validating a Partition Design

Before increasing `gridSize` or moving to distributed processing, verify the following:

1. Does every partition have a stable name and an `ExecutionContext` containing its own independent data source/range?
2. Are stateful readers or writers isolated per `StepExecution`? Are the remaining singletons genuinely safe under concurrent execution?
3. Are values in `stepExecutionContext` resolved **only when the step runs** via `@StepScope` or an equivalent mechanism?
4. Are input, traversal order, and checkpoints guaranteed to be consistent on restart?
5. Can writes and side effects be retried or re-run without causing business errors?
6. Is the worker count well-matched to the connection pool, I/O limits, lock contention, and actual resources?
7. Have you tested running all partitions, intentionally failing one partition and restarting, and comparing results against sequential execution?

**Remember:** In partitioning, `StepExecution` is the unit of data and lifecycle isolation. `@StepScope` binds `ExecutionContext` values to the **bean instance dedicated to that execution**. This allows a single worker Step definition to process multiple partitions concurrently without forcing stateful readers to share the same cursor or parameters. To scale a system safely, you must combine this with proper partitioning, resource control, stable checkpoints, retry/restart handling, and idempotency.
