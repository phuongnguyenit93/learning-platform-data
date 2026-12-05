# Responsibilities of Partitioner in Spring Batch

In a Spring Batch job that processes large volumes of data, a **worker step** can read, process, and write an independent slice of data. **`Partitioner` is the component that determines which slice each worker step must process**. It turns a logical set of work into multiple partitions described by values in `ExecutionContext`.

A key distinction to make right from the start: `Partitioner` **splits the work**, whereas `PartitionHandler` **orchestrates the execution** of partitions. Thread count, worker host, transactions, retries, and record processing belong to other Spring Batch components. A good partitioning design starts with correct and recoverable data boundaries, and only then optimizes concurrency.

## 1. Where Does Partitioner Fit in the Processing Flow?

In the *partitioned step* model, a coordinating step (often called a *manager step*) creates multiple `StepExecution` instances of the same worker step. Each `StepExecution` has its own `ExecutionContext` so the worker knows its data range.

```mermaid
flowchart TD
    A[Job starts] --> B[Manager / PartitionStep]
    B --> C[Partitioner: splits processing range]
    C --> D[Map of partition name → ExecutionContext]
    D --> E[StepExecutionSplitter creates StepExecution]
    E --> F[PartitionHandler orchestrates]
    F --> G1[Worker step: partition-000]
    F --> G2[Worker step: partition-001]
    F --> G3[Worker step: partition-002]
    G1 --> H[Manager aggregates status]
    G2 --> H
    G3 --> H
```

Spring Batch defines the core interface as follows:

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

Interpret the result of `partition(gridSize)` along three dimensions:

| Component | Meaning | Example |
| --- | --- | --- |
| `gridSize` | Requested partition scale; **not** the guaranteed number of threads that will run | `3` |
| `Map` key | Stable name distinguishing each partition; used by Spring Batch to identify worker `StepExecution` instances | `partition-001` |
| `ExecutionContext` | Small set of parameters describing the partition's slice of work, stored alongside execution metadata | `fromId=5`, `toId=7` |

For example, a set of orders with IDs from 1 to 10 is split into three slices:

```text
partition-000 -> {fromId: 1, toId: 4}
partition-001 -> {fromId: 5, toId: 7}
partition-002 -> {fromId: 8, toId: 10}
```

The worker uses the `fromId`/`toId` pair to read `WHERE id BETWEEN :fromId AND :toId`. The ranges do not overlap and cover the entire ID domain from 1 to 10. **Missing IDs** (for example, ID 6 does not exist) do not cause duplicate data; they only mean the actual amount of work may differ across partitions.

## 2. True Responsibilities of Partitioner

### 2.1. Define Clear, Non-Overlapping Work Ranges

The most important responsibility is to produce data subsets that workers can process independently. A valid split must satisfy the following conditions:

1. **Coverage:** every record within the job's scope is assigned to a partition, unless business requirements explicitly exclude it.
2. **Disjointness:** a single record must not belong to two partitions at the same time. For data that must be written exactly once, this prevents two workers from writing the same entity.
3. **Expressible via read criteria:** the worker can express the range as an SQL query, file position, business key, or equivalent criterion.
4. **Execution-order independence:** whether partition A finishes before or after B does not invalidate the result. If partitions update a shared aggregate, an appropriate synchronization/aggregation mechanism must exist.

Common splitting strategies:

| Strategy | `ExecutionContext` typically contains | When suitable | What to verify |
| --- | --- | --- | --- |
| Primary key range | `fromId`, `toId` | Tables with stable IDs, indexed queries | Sparse IDs, skewed data distribution, rows inserted/deleted while the job runs |
| Hash key | `remainder`, `modulus` | Need to distribute keys relatively evenly | Keep `modulus` unchanged on restart; consistent hash/modulo expression |
| File list | `inputFile` or path/URI | Multiple files that can be processed independently | Files remain unchanged during run/restart; imbalance between large and small files |
| Business partition | `tenantId`, `region` | Data boundaries exist by tenant/region | A single tenant being too large; cross-partition dependencies or shared data |
| Time range | `fromTime`, `toTime` | Events with deterministic timestamps and a fixed scope | Use half-open intervals to avoid boundary duplicates; late-arriving events |

For timestamps, prefer the convention `timestamp >= fromTime AND timestamp < toTime`; adjacent intervals will not both contain a record sitting right on the boundary. For IDs, you can use a closed interval `BETWEEN fromId AND toId` provided the previous partition's `toId` is strictly less than the next partition's `fromId`.

### 2.2. Provide Minimal Parameters So Workers Read Their Own Slice

`Partitioner` returns `ExecutionContext`; **do not load all the data and attach the record list to the context**. `ExecutionContext` is metadata that Spring Batch may persist in `JobRepository`; stuffing thousands of large objects, JDBC connections, or open streams into it inflates storage overhead and causes recovery issues.

Store small, serializable values that support reproducibility: start/end IDs, shard ID, file URI, checkpoint/snapshot ID. The worker reads actual data from the source after receiving these parameters. Never put passwords, tokens, or connection resources in `ExecutionContext`.

### 2.3. Name Partitions Stably to Support Restart

Each partition's name becomes part of the worker `StepExecution` identifier. When a job fails and is restarted, Spring Batch relies on the persisted metadata to identify which parts have already completed and which need to run again. Therefore:

- Choose names that are **unique within a split** and **reproducible** for the same `JobInstance`, such as `partition-000`, `partition-001`.
- Keep the splitting logic and any parameters affecting boundaries fixed throughout the job's lifecycle. Arbitrarily changing `gridSize`, filters, or the ID domain on restart can produce a different partition list than the initial run.
- Do not use `UUID.randomUUID()`, the current time, or random iteration order to name partitions.
- If generating the partition list is expensive, consider investigating `PartitionNameProvider` to supply names on the restart path; the names must match those originally created by `Partitioner` exactly. This is an advanced optimization, not a substitute for stable partition design.

**Note:** accurate restart also depends on readers, writers, checkpoints, transactions, and source data state. A `Partitioner` with stable names alone does not guarantee that external side effects happen exactly once.

### 2.4. Split Work Appropriately with Reasonable Overhead

`gridSize` is a hint/target partition count passed by the manager to `partition(int gridSize)`. The actual number of entries in the `Map` is decided by the `Partitioner` code. **The number of partitions is not the same as the number of concurrent workers:** `PartitionHandler`, thread pool, connection pool, CPU, database, and external system limits determine the achievable concurrency.

For example, creating 32 partitions with a thread pool of only 4 threads typically results in at most about 4 workers executing concurrently; the remaining partitions wait to be scheduled. If one partition contains 70% of the data, even after all other workers finish, that final worker can still drag out the entire job. Therefore, you must measure and tune partition size/distribution rather than merely increasing `gridSize`.

## 3. Example: Splitting an ID Range for an Orders Table

Suppose `orders` has non-negative, stable `id` values. The job needs to process a defined ID domain from `firstId` to `lastId`. The class below splits the ID range into at most `gridSize` contiguous intervals; the intervals differ by at most one ID value.

```java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderIdPartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public OrderIdPartitioner(long firstId, long lastId) {
        // Example assumes a non-negative ID range; prevents overflow in the final addition.
        if (firstId < 0 || lastId < firstId || lastId == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid ID range");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long span = lastId - firstId + 1;
        int count = (int) Math.min((long) gridSize, span);
        long baseSize = span / count;
        long extra = span % count;
        long from = firstId;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            long size = baseSize + (i < extra ? 1 : 0);
            long to = from + size - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);
            partitions.put(String.format(Locale.ROOT, "partition-%03d", i), context);

            from = to + 1;
        }
        return partitions;
    }
}
```

With `new OrderIdPartitioner(1, 10).partition(3)`, the resulting intervals are `[1, 4]`, `[5, 7]`, and `[8, 10]` as shown at the beginning of this article. `LinkedHashMap` makes the order easy to inspect in logs/debugging; **do not rely on this order to guarantee execution order**.

The code above intentionally defines clear applicability bounds: the ID domain must have valid bounds without exceeding `long` limits; for an empty table, the planning step should handle it separately rather than passing a dummy ID range. When IDs are sparse or data is unevenly distributed, intervals of nearly equal width **are not guaranteed to have nearly equal row counts or processing costs**. A production system may use row-count statistics, key quantiles, or a fixed work list to split more evenly.

### How Does the Worker Retrieve Its Range?

The worker's reader can receive parameters using a `stepExecutionContext` expression. Illustrative example using Spring Batch Java configuration (other imports/step configurations are omitted):

```java
@Bean
@StepScope
public JdbcCursorItemReader<Order> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<Order>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("SELECT id, amount FROM orders "
                    + "WHERE id BETWEEN ? AND ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) ->
                    new Order(rs.getLong("id"), rs.getBigDecimal("amount")))
            .build();
}
```

`Order` in the example is an application data type with a constructor taking `(long id, BigDecimal amount)`. `@StepScope` ensures each worker `StepExecution` gets its own reader instance and reads from its own `ExecutionContext`. Never share a single stateful reader instance across multiple threads because read-position/checkpoint updates can collide. When processing from other sources, the same principle applies to streams, sessions, processing state, or non-thread-safe writers.

In the manager configuration, you can wire `partitioner("workerStep", orderIdPartitioner)`, `.step(workerStep)`, `.gridSize(3)`, and an appropriate `TaskExecutor`. `TaskExecutorPartitionHandler` is commonly used for parallel execution within the same process; in a *remote partitioning* model, an appropriate `PartitionHandler` dispatches slices to remote workers. Regardless of the choice, the `fromId`/`toId` contexts are still supplied by `Partitioner`.

## 4. What Is Partitioner NOT Responsible For?

| Task | Primarily Responsible Component | Role of Partitioner |
| --- | --- | --- |
| Reading individual records, processing, writing data | `ItemReader`, `ItemProcessor`, `ItemWriter` in the worker step | Only supplies the range or parameters so the reader knows what to read |
| Spawning threads, distributing workers, remote execution | `PartitionHandler`, `TaskExecutor`, messaging infrastructure | Only defines logical slices of work; creates no threads and sends no messages |
| Commit/rollback and chunk policy | Transaction manager and worker step | Designs independent data slices to reduce contention |
| Retry, skip, and failure state | Step fault-tolerance policy, `JobRepository`, and restart mechanism | Stable names/contexts help identify slices on restart |
| Preventing duplicate writes to target DB/API | Transactions, unique keys, idempotency keys, upsert, or outbox | Avoids overlapping input sets, but does not guarantee exactly-once side effects |
| Collecting metrics and alerts | Batch metadata, logging, monitoring/observability | Names partitions clearly for easy traceability |

This explains why a `Partitioner` that splits ID ranges correctly can still run slowly or cause duplicate writes: the bottleneck may lie in the database, writer, connection pool, or restart handling rather than the splitting algorithm.

## 5. Retry, Restart, and Data Changing During Execution

Suppose three partitions were created in a run:

```text
partition-000 [1..4]   COMPLETED
partition-001 [5..7]   FAILED
partition-002 [8..10]  COMPLETED
```

When the job is **restarted with the same `JobInstance`**, Spring Batch uses the persisted `StepExecution` metadata to decide which incomplete parts to re-run according to the step's restart rules. To make this model reliable:

- Keep **the same partition names and the same ranges** across restarts. The best inputs are snapshots, a job work-item ID table, or boundaries persisted in job parameters.
- Distinguish **retry within a worker step** (such as retrying a transient connection error) from **job restart** after failure. The two mechanisms have different impacts on read state and side effects.
- Design writers to be **idempotent**. For example, `INSERT ... ON CONFLICT ...`/`MERGE` where appropriate or unique keys on business IDs prevent re-runs from duplicating results. For external non-transactional APIs, use an idempotency key or an appropriate compensation mechanism.
- Persist reader state/checkpoints properly according to the step lifecycle. Never mark a partition complete merely because `partition()` returned successfully.

A tricky scenario: when the job starts, `max(id) = 10_000`; while the job is running, the table continues to receive inserts, updates, or deletes on orders. If you only use `id BETWEEN ...` without fixing the target dataset, two runs/restarts can observe different record sets. `created_at <= T` is only a filter condition; by itself it **does not create an immutable snapshot** if older data can still be modified/deleted or arrives late.

Depending on consistency requirements, use one of the following approaches: lock the target key list into a staging table tagged with `run_id`; read from an immutable data source; or design snapshots/data versioning supported by the source. Choose the specific approach based on change tolerance and system cost. Do not expect `Partitioner` to solve source-data consistency on its own.

## 6. Choosing the Partition Count Based on Real Resources

Suppose a job processes 8 million records, each worker concurrently holds one JDBC connection, and all write to the same database. Increasing from 4 to 16 partitions may distribute data better, but if the database or connection pool can only sustain 4–6 heavy concurrent queries, total runtime might **not decrease**; lock waits, I/O, and connection wait times may even rise.

A controlled load-testing procedure:

1. Measure a single-worker baseline: throughput (records/sec), CPU, query/commit time, I/O, memory, and target system latency.
2. Choose `gridSize` large enough to avoid overly huge partitions; configure the handler's thread count to match CPU, JDBC pool, and target service limits.
3. Benchmark with 2, 4, and 8 concurrent workers on a dataset with a realistic distribution; record overall throughput and **the duration of the slowest partition**.
4. Inspect empty partition ratio, record-count skew, connection wait time, lock/deadlock errors, retry counts, and metadata volume.
5. Stop increasing concurrency when throughput no longer improves or cost/stability degrades. If one partition stands out as much slower than the rest, consider re-splitting based on data statistics instead of just adding threads.

**Do not confuse Spring Batch scaling architectures:**

| Model | Unit of Parallelism | Key Difference |
| --- | --- | --- |
| Multi-threaded step | Multiple chunks/threads within a single step | Stateful components require very careful thread-safety review |
| Parallel steps | Independent steps within a job | Suitable for distinct business flows with no dependencies between them |
| Local partitioning | Multiple `StepExecution` instances of the same worker step in one JVM | `Partitioner` splits the work; local handler executes partitions |
| Remote partitioning | Multiple `StepExecution` instances across remote worker processes/hosts | Still splits work using `Partitioner`; requires remote orchestration infrastructure |
| Remote chunking | Manager reads data and sends individual chunks to workers for processing | Distributes *chunks*; does not use `Partitioner` to split data ranges like partitioning |

If data can be split independently but a single JVM lacks CPU/RAM, remote partitioning is a natural scaling path. If the reader is a centralized bottleneck and the data source cannot be split effectively, reconsider the model or optimize queries before adding more workers.

## 7. Self-Checking a Partitioner Design

Before deploying to production, prove with examples or small unit tests that the splitting algorithm satisfies the necessary properties:

- **Coverage:** with ID range `1..10` and `gridSize=3`, the output must cover every ID from 1 to 10 and no ID may appear twice.
- **Boundaries:** test when the number of IDs is smaller than `gridSize`, when IDs have gaps, when a partition turns out empty in practice, and at allowed boundary values.
- **Reproducibility:** the same input and `gridSize` yield the exact same names and contexts, even after an application restart.
- **Independence:** two workers do not share dangerous stateful readers/writers and do not overwrite the same output resource.
- **Recovery:** intentionally fail one worker, restart the same `JobInstance`, and compare the result against a single-threaded run; no lost or duplicated data.
- **Operations:** log `jobExecutionId`, `stepExecutionId`, partition name, data range, read/write counts, duration, retries, and errors so abnormal partitions can be tracked down.

> **Remember:** `Partitioner` is responsible for producing a **correct, independent, reproducible, and reasonably balanced work map**. A correct map is a necessary condition; safe parallel execution and restarts must also be guaranteed by workers, the metadata repository, execution infrastructure, and target data systems.
