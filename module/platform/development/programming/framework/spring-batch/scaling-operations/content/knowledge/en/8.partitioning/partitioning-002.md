# Identical Worker Steps Across Partitions in Spring Batch

## 1. The Problem: Why Can Many Partitions Share the Same Worker Step?

A Spring Batch Job needs to process 8 million orders. To shorten the processing time, the team splits the input into eight key ranges and lets multiple workers process them concurrently. Do you need to write eight different classes or eight different Step beans, each responsible for one data range?

**No.** With Spring Batch's partitioning model, we typically define **one worker Step with shared logic**, then create multiple **StepExecution** instances of that Step, each receiving its own **partition ExecutionContext**. As a result, all workers apply the same read–process–write algorithm while processing different slices of data.

This is a foundational principle in the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, or distributed processing according to actual resource capacity. Sharing the same worker Step avoids code duplication and simplifies operations; however, scaling properly also requires controlling **data boundaries, thread safety, checkpoint state, retry/restart, and reprocessing side effects**.

After this lesson, you will be able to:

- Distinguish **Step definition**, **StepExecution**, and **partition context**; explain why one Step can handle multiple partitions.
- Create a Partitioner that emits non-overlapping data ranges and passes parameters to workers via ExecutionContext.
- Configure a worker Step with a **@StepScope** reader, an appropriate processor, and a retry-safe writer.
- Connect the worker Step to a manager Step via TaskExecutorPartitionHandler and distinguish what changes when moving to remote partitioning.
- Measure throughput, reconcile data, handle restarts, and avoid confusing sharing one Step with sharing a single stateful reader.

## 2. The Model: One Step Definition, Multiple Executions

### 2.1. Three Concepts to Separate

| Concept | What Is It? | Example |
|---|---|---|
| **Worker Step definition** | Logic configuration of a Step: reader, processor, writer, chunk size, transaction | Worker Step named processOrdersStep |
| **Partition** | A logical unit of work with its own name and input | range-0002 processes IDs [200001, 300001) |
| **Worker StepExecution** | A single Step execution for one partition, tracked by JobRepository | processOrdersStep:range-0002, with its own readCount, writeCount, status, ExecutionContext |

The same Step definition can be used by the framework to create multiple StepExecutions. **StepExecutions do not share a single ExecutionContext**, even though they originate from one Step definition. Therefore, each worker must obtain its data from its execution context rather than hardcoding partition identifiers into the class.

Example:

~~~text
Step definition: processOrdersStep
    reader  = read orders in [minId, maxIdExclusive)
    processor = normalize order
    writer = write target data by business key

StepExecution processOrdersStep:range-0000
    minId = 1         maxIdExclusive = 100001

StepExecution processOrdersStep:range-0001
    minId = 100001    maxIdExclusive = 200001

StepExecution processOrdersStep:range-0002
    minId = 200001    maxIdExclusive = 300001
~~~

All three StepExecutions use the same logic. The only intentional difference is the **partition context values** and the execution progress of each slice. The reader and stateful components must have an appropriate lifecycle so state does not leak across executions.

### 2.2. Coordination Flow

~~~mermaid
flowchart TB
    J[Job] --> M[Manager Step]
    M --> P[Partitioner]
    P --> C1[ExecutionContext range-0000]
    P --> C2[ExecutionContext range-0001]
    P --> C3[ExecutionContext range-0002]
    C1 --> H[PartitionHandler]
    C2 --> H
    C3 --> H
    H --> W1[Worker StepExecution 0000]
    H --> W2[Worker StepExecution 0001]
    H --> W3[Worker StepExecution 0002]
    W1 --> L[Same processOrdersStep definition]
    W2 --> L
    W3 --> L
    W1 --> D[(Target data)]
    W2 --> D
    W3 --> D
    W1 -. status .-> R[(JobRepository)]
    W2 -. status .-> R
    W3 -. status .-> R
~~~

The conceptual flow consists of:

1. **Manager Step** requests work splitting.
2. **Partitioner** builds a map of partition name → ExecutionContext, such as minId and maxIdExclusive.
3. **PartitionHandler** orchestrates execution of the worker StepExecutions via a TaskExecutor (local) or a remote mechanism.
4. Each worker uses **the same Step configuration** but binds its own partition values when opening the reader/writer and executing chunks.
5. **JobRepository** persists the status of each StepExecution so the manager knows which slices finished, failed, or need restart.

Do not mistakenly think the manager clones a Java Step object into N objects and ships them across the network. **A Step is a job work definition**; in remote partitioning, worker processes need a compatible worker Step configuration and execute an assigned StepExecution according to the Spring Batch Integration contract.

## 3. What Can Be Shared, and What Must Be Separated?

| Component | Shareable? | Reason and Limits |
|---|---|---|
| Worker Step definition | **Yes** | Same business logic, same worker Step name, same transaction rules |
| Stateless ItemProcessor | **Usually yes** | Provided it has no mutable state and no dependencies that cause data races |
| DataSource/pool | **Yes, with limits** | The pool is designed to be shared, but has a max connection cap across the Job |
| Immutable SQL configuration and mappers | **Yes** | Not mutated per partition |
| Partition ExecutionContext | **No** | Each StepExecution has its own range/checkpoint |
| JdbcCursorItemReader with cursor/position | **Do not share stateful instance** | Cursor and read position belong to a single processing run |
| ItemWriter with stateful buffer | **Not by default** | Must separate instances, synchronize, or prove thread safety |
| Active transaction/connection | **Do not share arbitrarily** | Belongs to the appropriate transaction/thread scope |
| Progress counters, checkpoints | **Separate** | Cannot use a single static variable to track progress of multiple partitions |
| Temporary output files | **Separate or coordinated** | Prevent multiple workers from interleaving writes and overwriting on retry |

**Key rule:** "An identical worker Step" means **reusing configuration and algorithm**. It does not mean "all StepExecutions mutate the same stateful object."

A safe configuration typically uses a singleton **Step bean**, a singleton **stateless processor**, and **Step-scoped** readers/writers if they hold per-StepExecution state. Even when using @StepScope, if a single worker Step itself uses a TaskExecutor to process multiple chunks concurrently, the reader/writer instances must still be verified for thread safety within that StepExecution.

## 4. Designing Partitions So the Worker Step Can Be Reused

### 4.1. Choosing a Fixed Input Contract

For an orders table with a long primary key, for example, split the key domain into half-open segments:

~~~text
Partition A: [1,      100001)
Partition B: [100001, 200001)
Partition C: [200001, 300001)
~~~

Shared query for every worker:

~~~sql
SELECT id, amount_cents, source_version
FROM orders
WHERE id >= :minId
  AND id < :maxIdExclusive
ORDER BY id ASC;
~~~

The half-open condition **[minId, maxIdExclusive)** prevents overlap at the boundary. A record with ID 100001 belongs only to B, not A. Appropriate database indexing/partitioning is required so range scans do not become a bottleneck.

A shared configuration does not mean every source uses ID ranges. For files, the contract may be a file URI; for tenants, a tenantId; for distributed tables, a shardKey or bucket. What matters is that **every partition supplies data under the same parameter schema**, for example:

~~~text
range-0000 -> {minId=1, maxIdExclusive=100001, snapshot=...}
range-0001 -> {minId=100001, maxIdExclusive=200001, snapshot=...}
range-0002 -> {minId=200001, maxIdExclusive=300001, snapshot=...}
~~~

### 4.2. Example Partitioner Producing Uniform Contexts

The illustrative code below follows Spring Batch 5 style. It takes a data range **[fromInclusive, toExclusive)** locked in for the JobInstance and splits it into roughly equal segments. Each partition has **the same two keys** and a stable name.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderRangePartitioner implements Partitioner {
    private final long fromInclusive;
    private final long toExclusive;

    public OrderRangePartitioner(long fromInclusive, long toExclusive) {
        if (fromInclusive >= toExclusive) {
            throw new IllegalArgumentException("Invalid or empty range");
        }
        this.fromInclusive = fromInclusive;
        this.toExclusive = toExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = Math.subtractExact(toExclusive, fromInclusive);
        int partitions = (int) Math.min(total, (long) gridSize);
        long basicSize = total / partitions;
        long remainder = total % partitions;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long start = fromInclusive;

        for (int index = 0; index < partitions; index++) {
            long size = basicSize + (index < remainder ? 1 : 0);
            long end = Math.addExact(start, size);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxIdExclusive", end);
            result.put(String.format("range-%04d", index), context);

            start = end;
        }
        return result;
    }
}
~~~

Suppose fromInclusive=1, toExclusive=1_000_001, and gridSize=4; the result is four segments, each spanning 250,000 ID values. The ID space may have gaps, so **ID count does not equal row count or workload**; inspect actual distribution to avoid skewed partitions.

**Usage limits and conditions:**

- Both bounds must be determined from JobParameters/snapshots or durable configuration tied to the JobInstance. If each restart re-queries MAX(id) and re-splits, already-completed StepExecutions may no longer match the dataset.
- Partition names and range calculation must remain stable across restarts of the same JobInstance.
- Math.subtractExact and Math.addExact actively fail on long overflow; the system must select an appropriate key domain.
- For an empty dataset, the design must explicitly create zero partitions or complete the Step with no data; the code above intentionally rejects empty ranges to illustrate partitioning a non-empty domain.
- gridSize is a **partition-count hint** to the Partitioner, not a promise of how many workers run concurrently.

### 4.3. Each Partition Context Should Not Contain the Entire Dataset

A good ExecutionContext normally holds only small, serializable metadata: minId/maxId, tenantId, file name, snapshot watermark, or a key to look up configuration. Do not stuff millions of items or non-serializable objects into ExecutionContext. A large context bloats the metadata database, slows checkpoints, and complicates restarts.

Instead of:

~~~text
context.put("allOrders", List<OrderRow> of 250,000 elements)  // Not suitable
~~~

Store the boundaries:

~~~text
context.putLong("minId", 1)
context.putLong("maxIdExclusive", 250001)
~~~

Each worker reads data from the source itself based on its assigned boundaries.

## 5. Identical Reader Logic, Different Data via @StepScope

### 5.1. The Problem with a Stateful Singleton Reader

Suppose all workers share a singleton JdbcCursorItemReader and swap its SQL/range using a mutable instance field whenever a new partition starts. In local partitioning, multiple StepExecutions can operate on the same cursor simultaneously, causing them to read the wrong range, skip records, read duplicates, or crash because the reader is not thread-safe.

Replace it with a **@StepScope** reader bean: Spring creates one reader instance per StepExecution, while reusing the same factory method definition.

### 5.2. Context-Driven Reader Example

The following Java snippet assumes the orders table has columns id, amount_cents, and source_version; the example uses familiar Spring Batch 5 APIs:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

public record OrderRow(long id, long amountCents, long sourceVersion) {}

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> orderReader(
        DataSource sourceDataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxIdExclusive) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
        .name("partitionOrderReader")
        .dataSource(sourceDataSource)
        .sql("""
            SELECT id, amount_cents, source_version
            FROM orders
            WHERE id >= ? AND id < ?
            ORDER BY id ASC
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, minId);
            ps.setLong(2, maxIdExclusive);
        })
        .rowMapper((rs, rowNum) -> new OrderRow(
            rs.getLong("id"),
            rs.getLong("amount_cents"),
            rs.getLong("source_version")))
        .fetchSize(500)
        .saveState(true)
        .build();
}
~~~

Two StepExecutions use **the same orderReader method** yet see different values:

| Worker StepExecution | minId | maxIdExclusive | Executed SQL Predicate |
|---|---:|---:|---|
| processOrdersStep:range-0000 | 1 | 250001 | id >= 1 AND id < 250001 |
| processOrdersStep:range-0001 | 250001 | 500001 | id >= 250001 AND id < 500001 |

Here the conditions use bound PreparedStatement parameters rather than string concatenation. **@StepScope** enables late binding of expressions to stepExecutionContext when the StepExecution starts. The bean factory returns the concrete type JdbcCursorItemReader so the framework can detect the required ItemStream contracts in the configuration.

**saveState(true)** allows the reader to use the ItemStream mechanism to persist and restore its read position; it is not a mechanism that creates a data snapshot on its own. If the orders source changes order or has rows inserted/deleted within the range after a restart, the reader may observe a different dataset. Lock in snapshots, immutable worksets, watermarks, and ORDER BY stability according to business requirements.

### 5.3. When Is @StepScope Not Enough?

- A stateful reader used inside **a multi-threaded worker Step**: a single StepScope bean can still be accessed by multiple threads of the same StepExecution; you must verify thread safety or avoid that configuration.
- Readers keeping connections/cursors open for a long time while many partitions run concurrently: can exhaust the connection pool.
- SQL with ORDER BY on a non-unique sort key: if using paging/restart, you need a deterministic tie-breaker key.
- Reader relying on a mutable cache from another Job: partition context is right, but the source dataset may be wrong.

With standard cursor-based readers, a simple starting design is **one thread per partition**, running multiple partitions in parallel.

## 6. Processor and Writer: Same Algorithm, Properly Isolated State

### 6.1. Pure Processors Can Be Shared

Example of a processor whose output is determined solely from its input:

~~~java
import org.springframework.batch.item.ItemProcessor;

public record PreparedOrder(
        long orderId,
        long amountCents,
        long sourceVersion) {}

public final class OrderProcessor
        implements ItemProcessor<OrderRow, PreparedOrder> {

    @Override
    public PreparedOrder process(OrderRow input) {
        if (input.amountCents() < 0) {
            throw new IllegalArgumentException(
                "Negative amount for order " + input.id());
        }
        return new PreparedOrder(
            input.id(),
            input.amountCents(),
            input.sourceVersion());
    }
}
~~~

If it holds no mutable state and its dependencies are also safe, a single OrderProcessor bean can be shared. **Do not** place fields like currentPartitionTotal, lastId, or unsynchronized counters on a singleton instance and mutate them on every process call.

If the logic requires a partition parameter—for example, tenantId affecting transformation—create a @StepScope processor or pass immutable metadata through the appropriate context. Do not mutate singleton fields when a new StepExecution starts.

### 6.2. Writer with Shared Logic, Handling Retries via Idempotency

Example writer writing to a target PostgreSQL table by business key order_id:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
public JdbcBatchItemWriter<PreparedOrder> orderWriter(
        DataSource targetDataSource) {

    return new JdbcBatchItemWriterBuilder<PreparedOrder>()
        .dataSource(targetDataSource)
        .sql("""
            INSERT INTO target_orders (order_id, amount_cents, source_version)
            VALUES (:orderId, :amountCents, :sourceVersion)
            ON CONFLICT (order_id)
            DO UPDATE SET
                amount_cents = EXCLUDED.amount_cents,
                source_version = EXCLUDED.source_version
            WHERE target_orders.source_version <= EXCLUDED.source_version
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("orderId", item.orderId())
                .addValue("amountCents", item.amountCents())
                .addValue("sourceVersion", item.sourceVersion()))
        .assertUpdates(false)
        .build();
}
~~~

**This is an illustrative example, not a complete exactly-once design.** The target table must have a unique constraint on order_id. You need clear rules for handling two different payloads with the same source_version; to guard against corrupted data, check a checksum or version/sequence and raise a conflict. assertUpdates(false) tolerates rows not being updated due to the WHERE clause; this may fit when ignoring stale source data, but requires reconciliation so errors are not masked.

If source, target, and JobRepository are not in a single shared transaction, a situation can occur where **the target has committed but the checkpoint was not saved**. On restart, the worker may re-read the same items. Idempotency at the target and reconciliation are practical requirements to prevent duplicated results.

If an ItemWriter holds buffers, stream state, or dedicated file handles, make the writer Step-scoped or guarantee a separate lifecycle per StepExecution. Never let multiple partitions write to the same temporary file or shared data region without synchronization.

## 7. Configuring One Worker Step for All Partitions

A Step with a shared pipeline can be configured as follows:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step processOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> orderReader,
        ItemProcessor<OrderRow, PreparedOrder> orderProcessor,
        ItemWriter<PreparedOrder> orderWriter) {

    return new StepBuilder("processOrdersStep", jobRepository)
        .<OrderRow, PreparedOrder>chunk(500, transactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .build();
}
~~~

This is **one** Step definition in Spring configuration. At runtime, the framework creates one StepExecution per assigned partition. In this example:

- The reader is **@StepScope**, so each StepExecution uses its own cursor/position.
- The pure processor can be a singleton.
- The sample JDBC writer holds no partition position in fields; partition boundaries are enforced by the reader. If a writer has mutable state, verify thread safety or change its lifecycle.
- The transaction manager should manage the exact resource used by the writer; with multiple datasources, specifically design and verify transaction boundaries.
- A chunk size of 500 is an experimental baseline that must be benchmarked against rollback, memory, and connection costs.

**Do not attach a TaskExecutor directly to processOrdersStep in this example.** Concurrency sits at the **partition** level, allowing each StepExecution to use a stateful reader sequentially. Combining multiple concurrent partitions with a multi-threaded step inside each partition significantly changes total concurrency and thread-safety requirements.

### 7.1. What Must Not Be Attached to the Shared Worker Step

Anti-example:

~~~java
public class BadReader {
    private static long currentMinId;
    private static long currentMaxId;
    private static long currentCursorPosition;
}
~~~

Updating these three static variables when another partition starts will mix up data ranges. Do not use ThreadLocal as a substitute for durable checkpoints because thread pools reuse threads and workers may restart in a different process.

Similarly, do not create eight Step beans with hardcoded SQL per range just to run eight partitions. When data distribution skews and the partition count needs to change, that approach incurs high maintenance costs and invites unintended logic drift.

## 8. Connecting the Manager Step to the Worker Step with TaskExecutorPartitionHandler

In **local partitioning**, worker StepExecutions run on threads within the same JVM. A Spring Batch 5 reference configuration:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.PartitionHandler;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.core.task.TaskExecutor;

@Bean("partitionExecutor")
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("order-partition-");
    executor.initialize();
    return executor;
}

@Bean
public TaskExecutorPartitionHandler partitionHandler(
        @Qualifier("processOrdersStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(8);
    return handler;
}

@Bean
public Step managerStep(
        JobRepository jobRepository,
        Partitioner orderRangePartitioner,
        PartitionHandler partitionHandler) {

    return new StepBuilder("managerStep", jobRepository)
        .partitioner("processOrdersStep", orderRangePartitioner)
        .partitionHandler(partitionHandler)
        .build();
}
~~~

These snippets illustrate **bean relationships** and omit the full Job, datasources, partitioner bean, and exception policies. In applications with multiple beans of the same type, specify qualifiers or bean names explicitly. APIs and imports should be verified against your project's Spring Batch/JDK/Spring Boot versions.

**Notes on execution capacity and limits:**

- The Partitioner is asked to create 8 partitions in this example. The executor has 4 concurrent threads, so the number of concurrently running StepExecutions is normally at most 4, depending on pool state and other workloads.
- TaskExecutorPartitionHandler uses the same worker Step definition to run StepExecutions across multiple threads.
- Queue capacity 16 is the executor's internal queue limit, not partition size, commit interval, or connection pool size.
- One worker may open both a reader connection and a writer connection; actual connection usage also depends on datasource, transactions, and reader/writer behavior.
- If the Partitioner creates too many small partitions, JobRepository and scheduling overhead can grow. Increasing gridSize does not guarantee higher throughput.

### 8.1. When Moving to Remote Partitioning

**The worker Step logic remains the same**, while the execution location changes:

~~~text
Local:
  Manager JVM -> TaskExecutorPartitionHandler
                 -> processOrdersStep on multiple threads

Remote:
  Manager JVM -> remote PartitionHandler / middleware
                 -> Worker JVM A -> processOrdersStep
                 -> Worker JVM B -> processOrdersStep
                 -> Worker JVM C -> processOrdersStep
~~~

In remote partitioning, the manager needs a mechanism to dispatch partition processing requests; worker processes must provide a Step with the matching name/contract and be configured to receive StepExecution/ExecutionContext per the chosen Spring Batch Integration mechanism. **You cannot simply swap TaskExecutorPartitionHandler for a broker and consider remote configuration complete.** You need message contracts, request/response handling, JobRepository access, ack/redelivery, timeouts, security, correlation, version compatibility, and dead-worker detection.

Having identical logic enables consistent deployment and scaling, but you must evaluate the **shared JobRepository**, source/target reachability, network partitions, and behavior when the same request is redelivered.

## 9. Separating Worker Step Design from Partition Design

| Question | Belongs to Partitioner/Manager | Belongs to Worker Step |
|---|---|---|
| Which key splits the data? | Choose key, range, and partition names | Receive range/key and use it to filter |
| How many partitions? | Set gridSize and splitting strategy | Never alter partition count on its own |
| Which tasks run first? | Coordinate dependencies between Steps or partitions | Follow in-Step processing order when business rules require |
| How is each item transformed? | Should not contain core transformation logic | Reader, processor, writer |
| How far has one partition progressed? | Monitor StepExecution/aggregated status | Checkpoint and counters of that StepExecution |
| What happens when a worker fails? | Determine restart/relaunch policy and status | Rollback/retry handling, recoverability, and safe target writes |
| How to speed up? | Increase partitions/concurrency when headroom exists | Optimize SQL, chunking, processor, writer, and resource limits |

Splitting work is the manager/Partitioner's responsibility; processing assigned work belongs to the worker Step. If a worker scans the entire table itself and splits randomly by its own threads, the partition design is effectively defeated: every worker reads duplicate data or contends on the same write locks.

## 10. Thread Safety and Consistency When Multiple StepExecutions Run Concurrently

### 10.1. One Step Definition Does Not Guarantee Thread-Safe Beans

In local partitioning, the same Step bean can coordinate multiple StepExecutions. Stateless singleton dependencies are generally safe; dependencies with cursors, buffers, shared counters, or file handles need separate instances or proper synchronization.

Faulty example:

~~~java
@Component
class SharedCounterProcessor implements ItemProcessor<OrderRow, OrderRow> {
    private long processed;

    @Override
    public OrderRow process(OrderRow row) {
        processed++; // Data race and holds progress that cannot be restarted.
        return row;
    }
}
~~~

If you need statistics, use concurrency-safe StepExecution counters/metrics, or aggregate durable results after all partitions complete. Do not treat a JVM-wide AtomicLong as a checkpoint because it does not distinguish partitions and is lost when the JVM dies.

### 10.2. Exactly One Data Range per Partition

Necessary condition:

~~~text
P0: [1, 250001)
P1: [250001, 500001)
P2: [500001, 750001)
P3: [750001, 1000001)
~~~

Disjointness proof:

~~~text
P0.maxIdExclusive == P1.minId
P1.maxIdExclusive == P2.minId
P2.maxIdExclusive == P3.minId

Every valid ID falls into exactly one interval.
~~~

However, if the table has rows inserted or updated during processing, an ID key can fall within a fixed range while its content changes between reads. When business logic requires a consistent input set, use snapshots, batch watermarks, immutable data, or an equivalent mechanism. Do not infer data consistency from non-overlapping ID ranges alone.

### 10.3. Shared Resources Still Have Bottlenecks

Running the same worker Step 16 times concurrently can open 16 reader cursors, 16 writer transactions, and heavy logging/metadata activity simultaneously. If the database can only sustain 8 concurrent write transactions efficiently, adding more workers can cause:

- Active connections hitting max, increasing pending requests.
- Increased lock waits and deadlocks, especially when partitions write to the same hot tables/indexes.
- Rising p95 commit latency even while application CPU is not saturated.
- Retry storms when multiple partitions time out together.
- JobRepository overload from too many partitions or checkpoints.

Measure **job-wide throughput** and **per-partition latency/error rates**. Do not pick worker counts solely because the machine has many CPU cores.

## 11. Retry and Restart: Each Partition Has Its Own State

### 11.1. Why Separate StepExecutions Are Mandatory

Suppose four partitions ran:

| Partition | Status | Read | Write | Assumption |
|---|---|---:|---:|---|
| range-0000 | COMPLETED | 250,000 | 250,000 | Completed |
| range-0001 | COMPLETED | 250,000 | 250,000 | Completed |
| range-0002 | FAILED | 142,500 | 142,000 | Failed while writing |
| range-0003 | COMPLETED | 250,000 | 250,000 | Completed |

*The table shows illustrative data; read/write counts may differ due to filtering/skipping, and counters must be interpreted alongside commits/rollbacks.*

If the Job restarts with the same configuration and stable partition set, the goal is **not to needlessly redo already-completed slices**, while recovering unfinished slices from the state stored in JobRepository. Exact behavior depends on status, non-restartable step settings, reader/writer checkpoints, commits, and manager behavior. Another worker can re-execute partition range-0002 without needing the old in-RAM cache/cursor.

### 11.2. Persist Durable State Only in the Right Places

| State | Appropriate Location | Mistake to Avoid |
|---|---|---|
| minId/maxIdExclusive, snapshot token | Partition ExecutionContext, persisted by JobRepository | Re-reading new min/max on restart |
| Reader position, ItemStream checkpoint | Step ExecutionContext per checkpoint policy | Keeping only a currentIndex field in a singleton |
| Step status and commit/rollback counts | StepExecution/JobRepository | Treating the latest log line as the source of truth |
| Written data | Durable database/file/object store | Leaving unpublished results in unrecoverable local temp storage |
| Executed side effects | Unique key/idempotency record/outbox or reconciliation mechanism | Allowing APIs to be called again without identification |

Distinguish **retrying an item/chunk** inside a Step from **restarting a Job/Step** after a failure. Both can cause an item to be processed multiple times. When the target database and JobRepository live on two separate transaction resources, **there is no automatic guarantee that output writes and checkpoints commit together**. Idempotency and reconciliation keep results accurate across replays.

### 11.3. Failure Windows to Design For

~~~text
Scenario A:
  worker reads chunk -> processes -> fails before commit
  -> transaction rolls back -> replays chunk from checkpoint.

Scenario B:
  worker writes successfully to target database
  -> process dies before JobRepository saves checkpoint
  -> partition restarts and re-reads some records
  -> writer must recognize already-applied records and avoid duplicates.

Scenario C:
  broker redelivers partition while old worker is still executing
  -> two attempts may touch the data concurrently
  -> appropriate ownership/fencing and idempotency mechanisms are required.
~~~

Scenario B is not solved by @StepScope alone; Scenario C is not solved by sharing the same worker Step name alone. The issue lies in the **end-to-end contract** across orchestration, transactions, broker, and target system.

### 11.4. Changing gridSize on Restart

Scaling workers from 4 to 8 does not require regenerating eight different partitions. If you change **how partition names and boundaries are generated** mid-flight, already-COMPLETED StepExecutions may no longer map cleanly to the new data layout; risk of duplicate reads or skipped records rises.

Separate two decisions:

- **Partition layout:** the set of logical work units with stable identifiers for the JobInstance.
- **Executor concurrency:** how many partitions are allowed to run concurrently at a given time.

You can tune concurrency within the limits supported by the orchestration mechanism without arbitrarily altering partition boundaries of a JobInstance needing restart. When repartitioning is unavoidable, use a clear migration/checkpoint/reconciliation procedure.

## 12. Why Is Sharing One Worker Step Not a Multi-Threaded Step?

Two easily confused models with different semantics:

~~~text
A. Partitioning:
    StepExecution P0 -> reader P0 -> processor -> writer
    StepExecution P1 -> reader P1 -> processor -> writer
    StepExecution P2 -> reader P2 -> processor -> writer

B. Multi-threaded step:
    One StepExecution
       Thread T1 -> process chunk X
       Thread T2 -> process chunk Y
       Thread T3 -> process chunk Z
~~~

In A, each partition has its own ExecutionContext and StepExecution, running concurrently across workers/threads. In B, threads work together inside **a single StepExecution**; every shared stateful component inside the Step must be carefully evaluated for thread safety, and chunk ordering can vary.

Partitioning itself does not need a TaskExecutor inside each worker Step. Combining both introduces two concurrency tiers: **active partitions × concurrency inside each worker**. That is a distinct architectural decision requiring benchmarks and restart/ordering verification.

## 13. Verification Example: 1 Million Orders, 4 Partitions, 2 Worker Threads

### 13.1. Setup

- Data snapshot with IDs from 1 to 1,000,000.
- Partitioner generates four segments: [1,250001), [250001,500001), [500001,750001), [750001,1000001).
- Reader uses ORDER BY id and @StepScope; chunk size 500.
- Writer uses unique key order_id and writes idempotently per business rules.
- ThreadPoolTaskExecutor allows at most 2 partitions to run concurrently.

Expected execution:

~~~text
Time ----->

Thread 1: range-0000 ======= DONE    range-0002 ===== DONE
Thread 2: range-0001 ========== DONE range-0003 ======= DONE

processOrdersStep:range-0000 -> read and write IDs 1..250000
processOrdersStep:range-0001 -> read and write IDs 250001..500000
processOrdersStep:range-0002 -> read and write IDs 500001..750000
processOrdersStep:range-0003 -> read and write IDs 750001..1000000
~~~

The diagram illustrates one possible schedule, **not a guarantee of actual scheduling order**. range-0002 may run before range-0003 or vice versa; results must be schedule-independent when data and writer are designed properly.

### 13.2. Measuring Results

Suppose the same workload is measured repeatedly and produces illustrative numbers:

| Concurrency | Job Duration | Write Throughput | App CPU | p95 write | Notes |
|---:|---:|---:|---:|---:|---|
| 1 | 40 min | ~417 item/s | 40% | 180 ms | Baseline |
| 2 | 24 min | ~694 item/s | 65% | 210 ms | Beneficial |
| 4 | 18 min | ~926 item/s | 80% | 350 ms | Target starting to bottleneck |
| 8 | 19 min | ~877 item/s | 82% | 590 ms | Over-scaled |

*The numbers above only illustrate how to measure, not a Spring Batch performance benchmark.*

Increasing concurrency from 4 to 8 makes wall-clock time **worse** and increases write latency. Inspect connection pools, SQL batching, lock waits, commit latency, and database I/O before adding more workers.

### 13.3. Data Reconciliation

After the Job finishes, do not only check status COMPLETED:

~~~sql
-- Example checking the count of records belonging to the locked input set.
SELECT COUNT(*) AS written
FROM target_orders
WHERE order_id BETWEEN 1 AND 1000000;

-- Check for duplicate keys if the target system lacks a unique key:
SELECT order_id, COUNT(*) AS copies
FROM target_orders
WHERE order_id BETWEEN 1 AND 1000000
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

In production, reconcile against **the locked source dataset**, rather than assuming every ID in the range exists or is eligible to be written. Also check checksums, total amounts, versions, and filter/skip rules to catch missing data even when counts match.

## 14. Common Mistakes When Reusing a Worker Step

| Mistake | Consequence | Remedy |
|---|---|---|
| Writing a separate worker Step per range | Code duplication, hard to change partition count, diverging logic | One Step template + ExecutionContext |
| Sharing a singleton cursor reader across StepExecutions | Mixed-up cursors, dropped or duplicated items | @StepScope reader per StepExecution |
| Passing min/max via static variables | State contention and wrong partitions | Late binding from stepExecutionContext |
| Missing ORDER BY with a position-checkpointed reader | Restart may read a different set of items | Stable sort key, snapshot/cutoff |
| Using JobScope for per-partition state | Bean may be shared within the same Job | StepScope for StepExecution state |
| Forgetting to filter data by partition | Multiple workers all read the entire source | Enforce reader predicate/contract |
| Multiple workers writing the same temp file | Interleaved writes/overwrites on retry | Per-partition files, merge afterward |
| Increasing gridSize without enough pool/database capacity | Queuing, lock waits, and timeouts rise | Measure both Job and pool/DB |
| Changing partition names/ranges on restart | Skipped/duplicated work | Keep layout stable and reconcile |
| Assuming StepScope alone handles all retries | Duplicates after target commit | Idempotent writer, transactions, and dedupe |
| Treating remote partitioning as sending a Step bean over messages | Workers lack a compatible Step definition | Deploy worker Step on worker JVMs per Integration contract |
| Ignoring one failed partition because others are COMPLETED | Job output is missing data | Track per-partition status, restart failed slices |

## 15. Hands-On Exercise: Building One Identical Worker Step for Multiple Partitions

**Context:** The system imports orders by ID from a source database to a target PostgreSQL database. One Job must process data in a fixed window, run up to 4 partitions concurrently, and recover cleanly if a worker dies mid-run.

**Implementation steps:**

1. Fix the input: fromId, toExclusive, and appropriate snapshot/record version. Do not fetch new bounds on restart.
2. Write OrderRangePartitioner returning a map of partition names and the two keys minId/maxIdExclusive.
3. Write a @StepScope orderReader bean, bound from stepExecutionContext, querying the range with ORDER BY.
4. Write OrderProcessor with no mutable state; clearly specify filter or data-error cases.
5. Write a writer with a unique key and idempotency strategy; define target and JobRepository transaction boundaries.
6. Assemble a single processOrdersStep with an initial chunk size of 500; avoid adding a TaskExecutor inside the worker Step.
7. Create managerStep and TaskExecutorPartitionHandler; start with concurrency=2 and compare 1/2/4 workers.
8. Measure duration, throughput, read/write/filter/skip/rollback counts, p95 chunk latency, DB waits, pool pending count, and per-partition skew.
9. Kill the process after part of the data has committed, run a restart, and reconcile records.
10. Change the worker count while keeping the JobInstance's partition layout unchanged; verify results are schedule-independent.

### 15.1. Mandatory Test Cases

| Test Case | Stimulus | PASS Criteria |
|---|---|---|
| Non-overlapping ranges | Four contiguous ranges | Every input ID belongs to at most one partition; zero overlapping ranges |
| Shared Step | Four partitions creating StepExecutions | Same worker Step configuration, each partition receives its own context |
| Independent reads | Slow down one reader | Other readers do not have their cursor/range altered |
| Safe replay writes | Re-run an already-committed chunk | No duplicates created or invalid result mutations |
| Restart | Kill one worker mid-Job | Unfinished slice is recovered, completed slices are not misprocessed |
| Load skew | One range holds most records | Metrics show a straggler; plan exists to re-split on an appropriate run |
| Database limit | Increase concurrency 2 → 4 → 8 | Detect throughput saturation point, never assume more is always faster |
| Worker count change | Increase executor threads on a stable layout | Business output stays identical |
| Changing input | Insert orders between two runs | Snapshot/watermark policy detects or prevents drift |
| Remote version mismatch | Worker code differs from manager | Rejected/controlled per deployment policy, no corrupted writes |

### 15.2. Sample Result Report

~~~text
Job            : ordersImport
Worker Step    : processOrdersStep
Partitioning   : 8 ranges, stable names, [minId, maxIdExclusive)
Concurrency    : 4 max concurrent StepExecutions
Input snapshot : snapshot-2026-11-26
Duration       : 21m30s
Read / Write   : 1,000,000 / 1,000,000
Filter / Skip  : 0 / 0
Failed parts   : 0
DB write p95   : 230ms
Restart test   : PASS (killed after commit, zero-duplicate replay)
Reconciliation : COUNT + checksum + version = PASS
Bottleneck     : writer/transaction log when concurrency > 4
~~~

These are illustrative sample figures; replace them with actual measured results and concrete definitions of snapshot, throughput, and checksum.

## 16. Operations Checklist and Key Takeaways

- [ ] Every partition uses **the same worker Step definition**, with input differences residing in ExecutionContext.
- [ ] Stable partition naming rules and non-overlapping data ranges are in place.
- [ ] Stateful readers/writers are instantiated per **StepExecution**, typically via @StepScope or an equivalent mechanism.
- [ ] Singleton processors contain no mutable state affecting other partitions' results.
- [ ] Queries have appropriate partition predicates, sort keys, and snapshot policies.
- [ ] Each StepExecution has independent checkpoints/statuses in JobRepository.
- [ ] Idempotency is verified when side effects and checkpoints do not share a transaction.
- [ ] Concurrency is clearly defined at both the partition level and the worker Step level.
- [ ] Database, connection pool, CPU, heap, and broker limits are budgeted before adding workers.
- [ ] Per-partition metrics, StepExecution-correlated logs, and restart/failover runbooks are in place.
- [ ] Data reconciliation and crash tests before/after commit have been executed.
- [ ] When using remote partitioning, workers have compatible worker Step configurations and versions.

**Conclusion:** An "identical" worker Step across partitions means **reusing the same Step algorithm and configuration across multiple StepExecutions**, not arbitrarily sharing a single stateful reader/writer instance. The Partitioner decides the work slices, ExecutionContext carries inputs, StepScope isolates stateful dependencies, and JobRepository tracks independent progress. This design scales flexibly across local or remote partitioning while preserving thread safety, retry/restart, and correctness when workers run in parallel.

**References to consult during implementation:** Spring Batch Reference Documentation on Scaling and Parallel Processing, Partitioning, JobRepository, StepExecution, ExecutionContext, StepScope, and ItemStream; Spring Batch Integration documentation on remote partitioning; Spring Boot/Spring Framework documentation on bean scopes, TaskExecutor, and transactions; database documentation on isolation, SQL batching, UPSERT, and unique constraints. Verify exact API names, imports, and behavior against your project's actual Spring Batch version.
