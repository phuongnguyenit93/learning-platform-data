# ChunkProcessor for Local Workers

In Spring Batch, a **local worker** is a step execution that processes data directly inside the current application/JVM. A worker can run sequentially or concurrently with other workers, such as when using **local partitioning**. For chunk-oriented steps, the component responsible for processing and writing each chunk is **ChunkProcessor**. Understanding this boundary helps you scale large workloads while maintaining correctness, transactions, retries, and restarts.

This lesson belongs to the **Local Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed models; measuring bottlenecks, ensuring thread safety, retry/restart, job operations, and choosing architectures based on real resource constraints.

## 1. Objectives and Context

After this lesson, you should be able to:

- Distinguish **ChunkProcessor**, **ItemProcessor**, **ChunkProvider**, and **worker Step**.
- Explain the read → process → write → commit lifecycle within a local chunk.
- Configure a worker Step whose processor and writer are safe when multiple partitions run in the same JVM.
- Identify the impact of chunk size, partition count, and thread count on throughput, memory, and database connections.
- Design error handling, retry, skip, restart, and idempotent writes to prevent lost or duplicated data.
- Read execution metrics to decide whether to increase concurrency or move to a distributed model.

### Where Does Local Chunking Fit?

A chunk is a unit of processing and transaction, typically consisting of up to N items read before invoking the writer. **Local** indicates that the coordinating, processing, and writing components all reside in the same application; data does not need to be sent over a message broker to remote workers.

Two common scenarios arise:

1. **Standard chunk-oriented Step:** one worker Step reads and processes multiple chunks sequentially.
2. **Local partitioning:** a manager Step splits data into disjoint ranges; worker StepExecutions run on a local thread pool. **Each worker still performs chunk-based read → process → write**.

Do not equate local chunking with a multi-threaded Step. A multi-threaded Step can have multiple threads participating in a single step and sharing some components; local partitioning creates separate **StepExecutions**, each receiving the ExecutionContext of a single partition. Both require thread-safety verification, but their state and restart boundaries differ.

## 2. Exact Role of ChunkProcessor

In a chunk-oriented step, Spring Batch coordinates internal components to execute each chunk:

| Component | Responsibility | What to keep in mind |
| --- | --- | --- |
| **ItemReader\<I\>** | Returns one input item at a time, returning null at end of data | A reader may hold a cursor and restart state |
| **ChunkProvider\<I\>** | Collects items from the reader into a chunk | Tied to read count, read errors, and chunk size |
| **ChunkProcessor\<I\>** | Processes the whole chunk: transforms/filters items then invokes the writer | Orchestrates chunk processing; it is not a worker thread |
| **ItemProcessor\<I,O\>** | Transforms or validates **a single item**; may return null to filter | Business logic typically written by the application |
| **ItemWriter\<O\>** | Writes a chunk's output items | In Spring Batch 5.x, the write method accepts a Chunk |
| **TaskletStep / ChunkOrientedTasklet** | Executes chunk iterations within step transaction boundaries | Manages commits, rollbacks, and StepExecution updates |

**ChunkProcessor** here is a Spring Batch infrastructure interface, typically implemented by **SimpleChunkProcessor** for basic processing or **FaultTolerantChunkProcessor** when fault-tolerance mechanisms are configured. Applications normally **do not instantiate or invoke** these classes directly. Instead, you configure ItemProcessor, ItemWriter, and retry/skip policies through StepBuilder; Spring Batch wires the appropriate processing chain.

The word *Processor* in both names is easy to confuse:

- **ItemProcessor:** a business method executed per item, such as normalizing an order's amount.
- **ChunkProcessor:** a framework component that coordinates processing an **entire chunk**, filtering results, writing data, and updating related counters.

If ItemProcessor returns null, the item is **filtered** and not passed to the writer. This is valid business filtering, distinct from **skipping** an item due to an exception permitted by a fault-tolerance policy.

### Control Flow

~~~mermaid
flowchart TD
    A["Manager Step (if partitioning)"] --> B["Partitioner creates ExecutionContext"]
    B --> C["Worker StepExecution on thread pool"]
    C --> D["TaskletStep / ChunkOrientedTasklet"]
    D --> E["Start chunk transaction"]
    E --> F["ChunkProvider reads Chunk<I>"]
    F --> G["ChunkProcessor processes Chunk<I>"]
    G --> H["ItemProcessor applied to each item"]
    H --> I["ItemWriter writes Chunk<O>"]
    I --> J["Commit; update StepExecution"]
    J --> K{"More data?"}
    K -->|Yes| E
    K -->|No| L["Worker finishes"]
~~~

The diagram illustrates the **conceptual workflow**. When errors occur, a chunk may roll back, retry, or skip depending on configuration; not every invocation proceeds straight to commit.

## 3. Lifecycle of a Chunk Inside a Worker

Suppose chunk size = **200**, a partition has 1,000 valid records, and no errors occur:

1. The worker opens the reader resource and fetches up to 200 records for the first chunk.
2. ChunkProcessor calls ItemProcessor for each record. Filtered records are omitted from the output.
3. ItemWriter receives the output chunk and performs the write, typically using batch SQL.
4. On success, the transaction commits and reader/step state is saved per restart configuration.
5. The worker continues until the reader signals end of data; finally, the step is marked complete.

In this ideal case there are around **5 chunk-write transactions**, though the actual commit count may differ due to the final chunk, metadata, rollbacks, or error policies.

~~~text
Worker partition-0
  chunk 1: read 200 -> process 200 -> write <= 200 -> COMMIT
  chunk 2: read 200 -> process 200 -> write <= 200 -> COMMIT
  ...
  chunk 5: read 200 -> process 200 -> write <= 200 -> COMMIT
~~~

The transaction wraps the **chunk unit**. If the writer fails after 200 items have been processed, the resource transaction can roll back the entire chunk's writes; the framework may re-execute processing or writing according to the configured policy. Therefore, **ItemProcessor should avoid non-transactional side effects** such as sending emails directly or calling APIs that create transactions without an idempotency key.

Counters to distinguish:

| StepExecution Counter | Usage meaning |
| --- | --- |
| readCount | Number of items successfully read |
| filterCount | Number of items filtered by ItemProcessor returning null |
| writeCount | Number of successfully written items recorded by Spring Batch |
| readSkipCount, processSkipCount, writeSkipCount | Number of items skipped due to errors at each stage |
| commitCount, rollbackCount | Number of recorded commits and rollbacks |

Do not judge job quality solely by readCount. If readCount is high while writeCount is very low, inspect filter/skip counts, business logic, and rollbacks.

## 4. Practical Example: Processing Orders with Local Workers

**Problem:** There are 400,000 inbound orders in PostgreSQL whose net totals must be normalized and written to a results table. We split the ID range into 4 partitions and use up to 4 threads within the same JVM; each worker reads and writes chunks of 200 items.

Assumptions:

- The inbound table has primary key **id** and column **total**; the result table has unique key **order_id**.
- Source data for the run is immutable or fixed by a snapshot/cutoff. ID ranges must remain stable across restarts.
- Computation results are deterministic for a given input record.
- Spring Batch **5.x**, Java 17+, compatible Spring Framework/Spring Boot. Imports are omitted to focus on design.

### 4.1. Input and Output Schema

~~~sql
CREATE TABLE inbound_order (
    id BIGINT PRIMARY KEY,
    total NUMERIC(18, 2)
);

CREATE TABLE order_result (
    order_id BIGINT PRIMARY KEY,
    net_total NUMERIC(18, 2) NOT NULL
);
~~~

The primary key on the result table enables **idempotent** writes via PostgreSQL UPSERT. This is a crucial safeguard if a chunk has to re-run after a rollback or if the job is restarted.

### 4.2. Per-Partition Data Range Reader

Each worker receives an ExecutionContext containing **minId** (inclusive) and **maxIdExclusive** (exclusive). The reader is declared with **@StepScope** so each StepExecution gets an instance and parameters matching its own data slice.

~~~java
record OrderRow(long id, BigDecimal total) {}
record OrderResult(long orderId, BigDecimal netTotal) {}

@Bean
@StepScope
JdbcCursorItemReader<OrderRow> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxIdExclusive) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, total
                 FROM inbound_order
                 WHERE id >= ? AND id < ?
                 ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxIdExclusive);
            })
            .rowMapper((rs, rowNum) ->
                    new OrderRow(rs.getLong("id"),
                                 rs.getBigDecimal("total")))
            .saveState(true)
            .build();
}
~~~

A half-open boundary **[minId, maxIdExclusive)** prevents adjacent partitions from reading overlapping records. ORDER BY id ensures a deterministic read order, which is required for stateful readers. Using a cursor also means each worker may hold an open DB connection; account for this when sizing the connection pool.

### 4.3. Business ItemProcessor and Writer

The processor below holds no mutable shared state. Negative or missing totals are treated as invalid and throw an exception to illustrate **controlled skipping**. The writer uses UPSERT so the same orderId always yields at most one result row.

~~~java
static final class BadOrderException extends RuntimeException {
    BadOrderException(long orderId) {
        super("Invalid total for order " + orderId);
    }
}

@Bean
ItemProcessor<OrderRow, OrderResult> orderProcessor() {
    return order -> {
        if (order.total() == null || order.total().signum() < 0) {
            throw new BadOrderException(order.id());
        }
        BigDecimal net = order.total().setScale(2, RoundingMode.HALF_UP);
        return new OrderResult(order.id(), net);
    };
}

@Bean
JdbcBatchItemWriter<OrderResult> orderWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OrderResult>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO order_result (order_id, net_total)
                 VALUES (:orderId, :netTotal)
                 ON CONFLICT (order_id)
                 DO UPDATE SET net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("orderId", item.orderId())
                            .addValue("netTotal", item.netTotal()))
            .build();
}
~~~

If business rules call for **valid filtering** (such as dropping canceled orders), ItemProcessor can return null; filterCount increases accordingly. Conversely, if data is **invalid** and you want to track and cap bad records, throw an exception with a skip policy as shown.

### 4.4. Configuring the Worker Step with Chunk and Fault Tolerance

~~~java
@Bean
Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> orderReader,
        ItemProcessor<OrderRow, OrderResult> orderProcessor,
        JdbcBatchItemWriter<OrderResult> orderWriter) {

    return new StepBuilder("workerStep", jobRepository)
            .<OrderRow, OrderResult>chunk(200, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .skip(BadOrderException.class)
            .skipLimit(100)
            .build();
}
~~~

Here, **chunk(200, transactionManager)** sets the commit interval; **faultTolerant()** enables the framework's retry/skip pipeline. The ChunkProcessor inside the worker applies the configured ItemProcessor and ItemWriter. Application code never needs to call ChunkProcessor directly.

The policy above is an example that must be tuned to real data:

- **retryLimit(3):** intended for transient errors such as DB connections or resource contention. Never retry indefinitely.
- **skipLimit(100):** skips only up to an acceptable cap of bad items; exceeding the threshold fails the step for operator intervention.
- Deterministic data errors should be explicitly classified. Avoid skipping every Exception, as that masks programming bugs, schema errors, or severe infrastructure failures.

### 4.5. Partitioner and Manager Step Running in the Same JVM

The partitioner splits the example's fixed ID range into four roughly equal regions. Each region gets its own ExecutionContext. The manager distributes worker StepExecutions across a ThreadPoolTaskExecutor; each worker executes its own ChunkProvider and ChunkProcessor.

~~~java
@Bean
Partitioner orderPartitioner() {
    return gridSize -> {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        long from = 1L;
        long endExclusive = 400_001L; // Demo: snapshot with IDs from 1 to 400000
        long width = Math.max(
                1L, (endExclusive - from + gridSize - 1) / gridSize);

        for (int index = 0; from < endExclusive; index++) {
            long to = Math.min(endExclusive, from + width);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", from);
            context.putLong("maxIdExclusive", to);
            partitions.put("partition" + index, context);
            from = to;
        }
        return partitions;
    };
}

@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(4);
    executor.setThreadNamePrefix("local-worker-");
    executor.initialize();
    return executor;
}

@Bean
Step managerStep(JobRepository jobRepository,
                 Step workerStep,
                 Partitioner orderPartitioner,
                 ThreadPoolTaskExecutor partitionExecutor) {
    return new StepBuilder("managerStep", jobRepository)
            .partitioner(workerStep.getName(), orderPartitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
}

@Bean
Job orderJob(JobRepository jobRepository, Step managerStep) {
    return new JobBuilder("orderJob", jobRepository)
            .start(managerStep)
            .build();
}
~~~

The example intentionally uses static ID bounds for clarity. **In production systems**, capture the data boundary at job creation time (from job parameters or a durable snapshot/cutoff) and preserve the exact boundaries across restarts. Never recompute ranges against a mutating source table, as a restarted partition could then read a shifted slice.

With 400,000 valid items, a chunk size of 200 yields roughly **2,000 chunks** across the job; four balanced partitions handle about **500 chunks/partition**. This is an idealized estimate and does not replace measured commit and write counts.

## 5. Thread Safety and State Boundaries

Local partitioning runs independent StepExecutions, yet singleton beans can still be shared within the same ApplicationContext. Thus **creating multiple partitions does not automatically make every component thread-safe**.

| Component | Safe configuration | Risk when shared |
| --- | --- | --- |
| Reader with cursor and read position | @StepScope, reading min/max from ExecutionContext | Mixed read positions, skipped or duplicate reads |
| ItemProcessor | Stateless, using only local variables; or state isolated by StepScope | Race conditions on counters, caches, or mutable lists |
| ItemWriter | Writer supporting concurrent use and independent writes; use keys/upsert as needed | Race conditions, lost updates, duplicate results |
| ExecutionContext | One context owned by each StepExecution; store small serializable values | Shared state overwrites or storing non-durable objects |
| DataSource / HTTP client | Bounded pool, timeouts, and wait-time metrics | Connection exhaustion, long queues, slowing down the entire app |

In particular, **@StepScope scopes a bean instance per StepExecution**; it does not make a non-thread-safe library thread-safe if an instance is still shared across scopes. Avoid placing a mutable List, Map, SimpleDateFormat, or unsynchronized counter inside a singleton processor where all workers mutate it.

If you use a multi-threaded Step instead of partitioning, inspect the reader and writer even more carefully: threads may share the same step reader. Some readers can be wrapped with synchronization, though that can introduce a new bottleneck; synchronizing the read method does not solve all restart or ordering requirements.

## 6. Retry, Rollback, Skip, and Restart

### 6.1. Bounded Retries

Retry fits **transient** failures likely to clear on their own (e.g., transient DB errors). When a chunk rolls back and retries, processing may execute again. Therefore:

- Processors should be **deterministic** and avoid non-rollbackable side effects.
- Writers should execute inside a transaction and enforce **idempotency** or uniqueness constraints.
- Measure **retry counts, rollbacks, and backoff duration** alongside DB load; excessive retries can worsen congestion.

### 6.2. Skip Is Not Filter

**Filter** is an intended business outcome where ItemProcessor returns null. **Skip** bypasses a failing item according to a declared policy. Skips need clear thresholds and reasons so operators can reconcile input data against output results.

Example: 10,000 items read, 200 validly filtered, 3 process skips, 0 write skips; expected written items = 9,797 assuming no other edge cases. In operations, reconcile by business keys rather than relying solely on counter arithmetic.

### 6.3. Restart Does Not Mean Exactly-Once Across All Systems

Spring Batch persists **JobExecution / StepExecution / ExecutionContext** metadata in JobRepository. When a worker fails, restarting the job can resume incomplete partitions based on saved state and the reader's restart capability. However:

- Reader state is reliable only when source data and query ordering are stable.
- An operation outside the DB transaction (HTTP request, email delivery, external file export) may have succeeded even if the chunk rolled back.
- A worker/process crash at a boundary can require re-running a chunk; outputs must tolerate safe re-writes.
- Partition names and split ranges must stay stable. Changing partitioning strategy between restarts can break alignment with persisted metadata.

With the PostgreSQL UPSERT writer in the example, re-running the same orderId yields the same net_total. If business rules strictly prohibit duplicate outbound events, consider the **outbox pattern** or idempotency keys rather than expecting a DB transaction to cover external systems.

## 7. Choosing Chunk Size and Concurrency by Measurement

Three related parameters that do not substitute for each other:

| Parameter | Controls | Trade-off |
| --- | --- | --- |
| **chunk size** | Items per transaction/write batch | Larger chunks reduce commit overhead but increase memory usage and rollback cost |
| **gridSize** | Suggested number of partitions | More partitions can improve load balance but add overhead and metadata |
| **pool size** | Actual concurrent workers running | Increases concurrency while consuming more CPU, connections, I/O, and locks |

Start from a single-threaded baseline and scale up within resource limits. For example, on an 8-core host with a DB connection pool of 10 and other application traffic, 8 or 10 workers is not automatically optimal: 4 workers may outperform 8 if the DB is the bottleneck.

A simple measurement workflow:

1. Run with **1 worker** and chunk size 100 or 200; record items/sec, CPU, heap, GC, query/commit times, connection wait, and lock wait.
2. Keep chunk size fixed and test **2 then 4 workers** on an equivalent dataset; compare total throughput and per-partition durations.
3. Keep the best concurrency level and test chunk sizes **100, 200, 500**; watch commit counts, peak heap, rollback time, and writer performance.
4. Check partition distribution. If one partition takes 40 minutes while three others finish in 5 minutes, the bottleneck may be **data skew**—rebalance ranges before adding threads.
5. Lock in settings using measured metrics while leaving headroom for the connection pool, DB, and shared application workloads.

Minimum metrics to observe include **read/write/skip/rollback per partition**, throughput (items/sec), duration, CPU, heap/GC, pool active/idle/waiting counts, and SQL latency. Total writeCount alone does not reveal which worker is slowest.

## 8. Common Failure Modes

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| More workers make the job slower | Insufficient DB pool, lock contention, CPU saturation, or I/O bottleneck | Lower concurrency, inspect SQL/indexes, scale pool carefully |
| Records processed twice across partitions | Overlapping ID ranges or partitioner changes on restart | Use [from, to) boundaries, unique keys, and deterministic partitioning |
| Missing or duplicated results after restart | Mutating source, unstable read order, writer with side effects | Durable snapshot/cutoff, ORDER BY unique key, idempotency |
| Occasional cursor or reader state errors | Stateful reader shared across threads | One reader per StepExecution via @StepScope; audit multi-threaded Step |
| High readCount, low writeCount | Heavy filtering, skips, or rollbacks | Check per-partition counts and exception logs |
| Sharp memory/GC growth | Oversized chunks, processor retaining objects, unbounded queues | Shrink chunk/queue sizes, avoid holding full datasets in memory |

## 9. Verification Exercise

Using the order design from Section 4, run four measurable tests:

1. **Partitioning:** load IDs 1, 2, 100000, 100001, 200000, 200001, and 400000. Verify each ID is read by exactly one partition and no boundary record is missed.
2. **Filter/skip:** load an order with a negative total. Confirm processSkipCount increments per the BadOrderException policy, the record is not written, and the job continues only while within skipLimit.
3. **Retry/restart:** force one worker to fail transiently during writing, then restart the job. Confirm each order_id still has a single row and completed partitions are not unnecessarily reprocessed.
4. **Performance:** compare 1, 2, and 4 workers at chunk size 200; record job duration, items/sec, counters, and DB utilization. Pick concurrency based on actual bottlenecks.

**Acceptance criteria:** output data matches the exact expected key set and values; retry/restart creates no duplicates; skip/filter counters reconcile; throughput improves when resources allow without collapsing under DB contention.

## 10. When to Use a Different Architecture?

- Use a **single-threaded chunk-oriented Step** for moderate data volumes, fast I/O, or simple operational needs.
- Use **local partitioning** when inputs split into independent ranges, per-slice restart/metrics are helpful, and one JVM has sufficient CPU/RAM/DB connections.
- Consider **parallel steps** when business branches are independent at the step level, rather than splitting a single step's record set.
- Consider **remote partitioning/remote chunking** when one JVM lacks resources or workers must run across multiple machines; factor in network transport, message reliability, and distributed worker monitoring.

**Takeaway:** ChunkProcessor is one link in a worker's chunk pipeline; effective scaling comes from clean data partitioning, thread-safe business components, reliable transactions/restarts, and resource measurements. Raising thread counts or chunk sizes without satisfying those prerequisites can slow the job down or corrupt data.
