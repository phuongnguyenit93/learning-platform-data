# Partition-Level ExecutionContext in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain why **each partition has its own `StepExecution` and `ExecutionContext`**, while all partitions still belong to the same `JobExecution`.
- Distinguish `JobParameters`, `JobExecutionContext`, manager `StepExecutionContext`, and each worker's `StepExecutionContext`.
- Create a `Partitioner` that generates stable partition names together with non-overlapping `startId` / `endExclusive` boundaries.
- Use `@StepScope` and `#{stepExecutionContext[...]}` expressions to pass parameters to each partition's reader.
- Understand how `ItemStream` updates checkpoints, how `JobRepository` stores metadata, and how state is used on restart.
- Avoid sharing mutable state, losing checkpoints, changing mappings between runs, or using `ExecutionContext` as a business data store.
- Test local/remote partitioning, retry/restart, and scalability under large data workloads.

## 1. The Problem: Multiple Workers, Each Must Remember Its Own Slice

A job importing **12 million orders** in the **SPRING_BATCH_SCALING_OPERATIONS** module is running too slowly. The team splits the input into four ID ranges to use local partitioning, with the option to scale later to remote workers.

Suppose an immutable snapshot contains orders with `id` in the range 1 to 12,000,000. The manager assigns:

| Partition name | `startId` | `endExclusive` | Reader predicate |
| --- | ---: | ---: | --- |
| `partition000` | 1 | 3000001 | `id >= 1 AND id < 3000001` |
| `partition001` | 3000001 | 6000001 | `id >= 3000001 AND id < 6000001` |
| `partition002` | 6000001 | 9000001 | `id >= 6000001 AND id < 9000001` |
| `partition003` | 9000001 | 12000001 | `id >= 9000001 AND id < 12000001` |

Each worker must know **its own data boundaries** and never read into another worker's range. After committing several chunks, a worker may die; upon restart, it needs to know its **original boundaries** and **last persisted checkpoint position**.

Partition-level `ExecutionContext` is the mechanism Spring Batch uses to attach persistable parameters to each partition's `StepExecution`.

> **Key takeaway:** `ExecutionContext` is not a global map shared across all workers. In partitioning, each partition has its own context, managed by `JobRepository` alongside the metadata of its corresponding `StepExecution`.

## 2. Distinguishing Four Data Storage Locations

The name `ExecutionContext` easily leads learners to think all job state lives in one map. In reality, there are multiple levels.

| Storage Location | Scope | Example | Key Considerations |
| --- | --- | --- | --- |
| `JobParameters` | Identifies and configures a logical run | `snapshotId=orders-2026-11-25`, `businessDate` | Identifying parameters determine `JobInstance`; should remain immutable on restart |
| `JobExecution.getExecutionContext()` | One `JobExecution` | Flag indicating source prep step finished, info for downstream steps | Not a safe channel for many partitions to write to arbitrarily |
| Manager `StepExecutionContext` | `StepExecution` of the **manager step** | Manager coordination/control state depending on handler | Does not automatically equate to worker contexts |
| Worker `StepExecutionContext` | **One `StepExecution` per partition** | `startId`, `endExclusive`, cursor/checkpoint | Each partition is isolated in namespace and state |

The relationship can be visualized as:

~~~mermaid
flowchart TD
    J["JobInstance: snapshotId=orders-2026-11-25"] --> E["JobExecution"]
    E --> JC["JobExecutionContext"]
    E --> M["managerStep / StepExecution"]
    M --> MC["Manager StepExecutionContext"]
    M --> P0["workerStep:partition000 / StepExecution"]
    M --> P1["workerStep:partition001 / StepExecution"]
    M --> P2["workerStep:partition002 / StepExecution"]
    P0 --> C0["EC0: range 1–3000001, reader checkpoint"]
    P1 --> C1["EC1: range 3000001–6000001, reader checkpoint"]
    P2 --> C2["EC2: range 6000001–9000001, reader checkpoint"]
~~~

In practice, `JobExecution` and `StepExecution` structures are managed within the framework's metadata; the arrows represent orchestration relationships, not a rigid Java object parent–child hierarchy.

### Identical Key Names Across Partitions Are Fine

All four workers can use the key names `startId`, `endExclusive`, and checkpoint keys like `orderReader.read.count`, because **each worker has its own `ExecutionContext`**.

For example:

~~~text
workerStep:partition000:
  startId         = 1
  endExclusive    = 3000001
  orderReader.*   = worker 0's private checkpoint

workerStep:partition001:
  startId         = 3000001
  endExclusive    = 6000001
  orderReader.*   = worker 1's private checkpoint
~~~

You do not need to prefix `partition001` onto **every key** to distinguish between `StepExecution`s. However, **within the same context**, components share one keyspace: two different `ItemStream`s must not use the same checkpoint key name if they would overwrite each other's data.

## 3. How `Partitioner` Creates Initial Input Contexts

A Spring Batch `Partitioner` has a core contract:

~~~java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
~~~

Return value:

- **Map key**: partition name, e.g., `partition000`; the framework uses this name to name the worker `StepExecution`, typically in the form `workerStep:partition000`.
- **Map value**: input `ExecutionContext` for that partition, e.g., `startId=1`, `endExclusive=3000001`.
- **`gridSize`**: requested number of partitions as a hint/configuration parameter; it is **not** a guarantee of the number of running threads or processes.

Partition names must be distinct across the job's step executions and **stable across restart logic**. Each context must also describe a stable data range. You can name partitions by range or counter, but never generate new UUID names on each call to `partition()`.

### Brief Lifecycle

~~~mermaid
sequenceDiagram
    participant M as Manager Step
    participant P as Partitioner
    participant R as JobRepository
    participant W as Worker Step
    M->>P: partition(gridSize)
    P-->>M: Map partition name → ExecutionContext
    M->>R: Create / manage partition StepExecutions
    M->>W: Dispatch worker + corresponding context
    W->>W: @StepScope receives startId, endExclusive
    loop Chunks
      W->>W: Read → Process → Write
      W->>R: Persist state/checkpoint on commit
    end
    W-->>M: StepExecution result
    M->>R: Aggregate manager status
~~~

On **restart**, Spring Batch uses existing metadata and the splitter/partition handler mechanism to process only what needs to continue, rather than simply recreating every context from scratch. Therefore:

1. Do not write a `Partitioner` that generates random names or boundaries.
2. Do not assume every restart always calls `partition(gridSize)` again to recompute ranges and overwrite checkpoints.
3. If implementing `PartitionNameProvider`, the list of names it returns must **match the names** from `Partitioner`; on restart the framework may only query the name list without rebuilding full contexts.
4. Do not change `gridSize` or the splitting algorithm for an in-flight `JobInstance` needing restart without a compatibility policy and testing.

Do not confuse `Partitioner` providing **initial parameters** with `ItemStream` updating **in-progress checkpoints**. Both types of data reside in the worker's context, but they have different owners and lifecycles.

## 4. Example of a Stable ID-Range `Partitioner`

Below is an illustrative `Partitioner` for **Spring Batch 5.x, Java 17**, generating non-overlapping integer intervals following the **start-inclusive, end-exclusive** convention.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class RangePartitioner implements Partitioner {

    private final long firstInclusive;
    private final long endExclusive;

    public RangePartitioner(long firstInclusive, long endExclusive) {
        if (firstInclusive < 0 || endExclusive < firstInclusive) {
            throw new IllegalArgumentException("Invalid nonnegative range");
        }
        this.firstInclusive = firstInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = endExclusive - firstInclusive;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        if (total == 0) {
            return result;
        }

        // Do not create empty partitions when the number of IDs is smaller than gridSize.
        int count = (int) Math.min(total, (long) gridSize);
        long base = total / count;
        long remainder = total % count;
        long start = firstInclusive;

        for (int i = 0; i < count; i++) {
            long width = base + (i < remainder ? 1 : 0);
            long end = start + width;

            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", start);
            context.putLong("endExclusive", end);

            result.put(String.format("partition%03d", i), context);
            start = end;
        }

        if (start != endExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }

        return result;
    }
}
~~~

Example configuring four partitions:

~~~java
Partitioner partitioner = new RangePartitioner(1L, 12_000_001L);
Map<String, ExecutionContext> ranges = partitioner.partition(4);

// partition000: [1, 3_000_001)
// partition001: [3_000_001, 6_000_001)
// partition002: [6_000_001, 9_000_001)
// partition003: [9_000_001, 12_000_001)
~~~

This is an **ID-range approach**, which does not guarantee equal record counts or execution times per partition. IDs may be sparse, and records may carry vastly different payloads. If the source data is a snapshot with non-contiguous IDs, range partitioning can still work if queries and indexes fit.

### Crucial Boundary Rule

~~~sql
SELECT id, payload
FROM order_snapshot
WHERE snapshot_id = :snapshotId
  AND id >= :startId
  AND id < :endExclusive
ORDER BY id;
~~~

Using `BETWEEN :startId AND :endId` across two adjacent partitions when both endpoints are inclusive can cause boundary records to be read twice. The `[startId, endExclusive)` convention eliminates that ambiguity.

**Implementation note:** the bounds `1` and `12_000_001` are hardcoded strictly for illustration. In production, generate or look up boundaries from an **immutable snapshot/manifest** tied to the job's logical identity. Do not recompute `MAX(id)` from a live mutating source table on every restart and expect checkpoints to remain valid.

## 5. From `ExecutionContext` to Reader via `@StepScope`

Assume the source and destination have the following PostgreSQL schema:

~~~sql
CREATE TABLE order_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);

CREATE TABLE processed_order (
    snapshot_id VARCHAR(100) NOT NULL,
    id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, id)
);
~~~

Preconditions for the example:

- `snapshotId` is an identifying `JobParameter` supplied by the scheduler/caller.
- The `order_snapshot` table is a **closed snapshot**, unmodified throughout the run and any corresponding restarts.
- Both tables have indexes matching the `(snapshot_id, id)` predicate.
- Each partition's `ExecutionContext` contains `startId` and `endExclusive` from the manager.
- Each worker uses a reader scoped to its `StepExecution`, with no singleton cursor shared across partitions.

Illustrative reader bean using the Spring Batch 5.x API:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(String snapshotId, long id, String payload) {}

@Configuration
class PartitionReaderConfiguration {

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> partitionOrderReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {

        if (snapshotId == null || startId == null || endExclusive == null
                || startId >= endExclusive) {
            throw new IllegalArgumentException("Missing partition context");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("partitionOrderReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, payload
                    FROM order_snapshot
                    WHERE snapshot_id = ?
                      AND id >= ?
                      AND id < ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startId);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        snapshotId,
                        rs.getLong("id"),
                        rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

### Reading Late-Binding Expressions Accurately

- `#{jobParameters['snapshotId']}` retrieves the shared value identifying the snapshot.
- `#{stepExecutionContext['startId']}` retrieves the lower bound **exclusively for the current partition**.
- `#{stepExecutionContext['endExclusive']}` retrieves the corresponding upper bound.
- `@StepScope` defers reader instantiation until a valid `StepExecution` exists; because partitions have separate step executions, they get separate reader instances.
- `.name("partitionOrderReader")` sets the `ItemStream` checkpoint namespace inside each context.
- `.saveState(true)` enables the reader to update restart state when the `ItemStream` is properly managed by Spring Batch.

Never declare a **singleton** bean and attempt to inject `@Value("#{stepExecutionContext['startId']}")` at application startup: no worker context exists yet. Also never open a reader manually on an arbitrary thread outside the step lifecycle while expecting scope and transactions to exist.

### `@StepScope` Is Not `@ThreadScope`

In **local partitioning**, each partition has its own `StepExecution`, so step scope properly isolates the reader. However, if you run **multiple threads inside the same `StepExecution`**, a `@StepScope` bean can still be shared by all those threads. It does not magically turn a mutable cursor into a thread-safe component.

## 6. Organizing Manager Step and Worker Step

A Spring Batch 5.x local partitioning configuration can use `StepBuilder`, `TaskExecutor`, and `gridSize`:

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class PartitionJobConfiguration {

    @Bean
    Partitioner orderPartitioner() {
        // Illustrative bounds; in production obtain from a stable snapshot manifest.
        return new RangePartitioner(1L, 12_000_001L);
    }

    @Bean("partitionExecutor")
    ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-part-");
        executor.initialize();
        return executor;
    }

    @Bean
    ItemWriter<OrderRow> orderWriter(JdbcTemplate jdbc) {
        // Stateless: safe across multiple workers when dependencies are thread-safe.
        return chunk -> {
            for (OrderRow row : chunk) {
                jdbc.update("""
                    INSERT INTO processed_order(snapshot_id, id, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT (snapshot_id, id) DO UPDATE
                    SET payload = EXCLUDED.payload
                    """, row.snapshotId(), row.id(), row.payload());
            }
        };
    }

    @Bean
    Step workerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<OrderRow> partitionOrderReader,
            ItemWriter<OrderRow> orderWriter) {

        return new StepBuilder("workerStep", repository)
                .<OrderRow, OrderRow>chunk(200, transactionManager)
                .reader(partitionOrderReader)
                .writer(orderWriter)
                .build();
    }

    @Bean
    Step managerStep(
            JobRepository repository,
            @Qualifier("workerStep") Step workerStep,
            @Qualifier("orderPartitioner") Partitioner partitioner,
            @Qualifier("partitionExecutor") TaskExecutor executor) {

        return new StepBuilder("managerStep", repository)
                .partitioner("workerStep", partitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Job orderImportJob(
            JobRepository repository,
            @Qualifier("managerStep") Step managerStep) {

        return new JobBuilder("orderImportJob", repository)
                .start(managerStep)
                .build();
    }
}
~~~

The snippet assumes both configuration classes are in the same application and Spring Boot has already configured `DataSource`, `JdbcTemplate`, `JobRepository`, and `PlatformTransactionManager`. `OrderRow` is the record from section 5. `snapshotId` must be passed via identifying `JobParameters` at launch time.

In a production setup, verify dependency injection if multiple beans exist of type `Step`, `ItemWriter`, or `Partitioner`; add `@Qualifier` accordingly when needed.

### Does Creating N Partitions Guarantee N Concurrent Threads?

**Not necessarily.** `gridSize(4)` requests four partitions in the example, while `TaskExecutor` here allows up to four worker threads; if a smaller pool is used, partitions queue up. In remote partitioning, concurrency also depends on pod/worker slots, the broker, and the handler.

Each worker `StepExecution` has its own chunk transactions; chunks already committed in partition A are not rolled back merely because partition B fails. That is why writers must remain idempotent and metadata must be sufficient for restart.

### What About an Empty Snapshot?

A `Partitioner` implementation returning an empty map when there are no IDs to process may need verification against the `PartitionHandler`/step transition behavior of your Spring Batch version. In production, establish an explicit policy: either **skip the partitioning step** after an empty-input check step, or use a no-op partition with a tested contract. Never assume an empty map works seamlessly with every handler.

## 7. `ExecutionContext` Combines “Static Parameters” and “Dynamic Checkpoints”

Inside a partition's context, separate two groups by **update ownership**:

| Group | Example Keys | Who Sets / Updates | Meaning |
| --- | --- | --- | --- |
| Initial boundaries | `startId`, `endExclusive` | `Partitioner` on initial assignment | Data range the partition is allowed to read |
| Data identity | `snapshotId`, `fileKey` (if not in JobParameters) | Manager/partitioner from manifest | Fixes the input dataset |
| Reader state | Internal keys scoped by `ItemStream` name | Reader inside `update(ExecutionContext)` | Most recent read position/checkpoint |
| Writer state (if applicable) | Writer's internal `ItemStream` keys | Writer | Writer recovery state |
| Small custom state | `lastProcessedBusinessKey`, auxiliary counters | Managed component/lifecycle | Use when needed, never as a substitute for DB output |
| Large business results | Millions of records/payloads | **Do not put in context** | Write to DB/object store; context holds reference IDs only |

Do not mutate `startId` between chunks, because the reader treats it as the **fixed lower bound** of the entire partition. If a checkpoint is needed, let the reader write its **own** key instead of turning `startId` into a “last processed cursor” when components expect `startId` to remain constant.

### When Is Metadata Saved?

Spring Batch documentation distinguishes:

- `StepExecutionContext` is typically updated **at step/chunk commit boundaries**, following the `ItemStream` lifecycle and `JobRepository`.
- `JobExecutionContext` is persisted at orchestration points **between steps**, not as a per-chunk checkpoint store during a running step.
- If the business DB and JobRepository use **two separate transaction managers/datasources**, never assume checkpoints and business writes commit in a single physical transaction.

Therefore, do not call `jobExecution.getExecutionContext().put(...)` in every chunk expecting the value to commit atomically with the chunk data. The proper pattern is keeping reader/writer state in **step context** and business data in a properly managed persistent store.

### Example of a Component Saving Small Custom State

If each worker needs to track its own watermark:

~~~java
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStream;

public final class WorkerWatermark implements ItemStream {

    private static final String KEY = "workerWatermark.lastId";
    private long lastId = -1L;

    @Override
    public void open(ExecutionContext context) {
        if (context.containsKey(KEY)) {
            lastId = context.getLong(KEY);
        }
    }

    @Override
    public void update(ExecutionContext context) {
        context.putLong(KEY, lastId);
    }

    @Override
    public void close() {
        // Release resources if this component holds any.
    }

    public void markProcessed(long id) {
        lastId = Math.max(lastId, id);
    }

    public long lastSeenId() {
        return lastId;
    }
}
~~~

**Important:** this snippet only illustrates the `ItemStream` contract; it **cannot automatically replace a reader's checkpoint**. If used in a real step, register its lifecycle properly (e.g., `.stream(...)` if not auto-detected) and update state only in alignment with **committed results**. If `markProcessed` is called before the writer commits and state persists outside the same transaction, the watermark could advance past actually written data, causing restarts to skip records.

Thus, when `JdbcCursorItemReader` already provides framework-supported checkpointing, do not bolt on a custom watermark to skip records unless its semantics are formally proven.

## 8. Persistence: `JobRepository` and Metadata Tables

With a standard JDBC `JobRepository`, Spring Batch stores execution records and contexts in metadata tables. In the typical Spring Batch 5.x schema:

- `BATCH_JOB_INSTANCE` and `BATCH_JOB_EXECUTION` store job entities.
- `BATCH_STEP_EXECUTION` stores step name, status, timestamps, read/write/commit/rollback counts, and the link to the job execution.
- `BATCH_STEP_EXECUTION_CONTEXT` stores contexts tied to each `STEP_EXECUTION_ID`.
- `BATCH_JOB_EXECUTION_CONTEXT` stores job-execution-level context.

You can inspect worker metadata for a job execution with a query (bind syntax `:jobExecutionId` depends on your DB client):

~~~sql
SELECT
    s.STEP_EXECUTION_ID,
    s.JOB_EXECUTION_ID,
    s.STEP_NAME,
    s.STATUS,
    s.READ_COUNT,
    s.WRITE_COUNT,
    s.COMMIT_COUNT,
    s.ROLLBACK_COUNT,
    c.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION s
JOIN BATCH_STEP_EXECUTION_CONTEXT c
  ON c.STEP_EXECUTION_ID = s.STEP_EXECUTION_ID
WHERE s.JOB_EXECUTION_ID = :jobExecutionId
  AND s.STEP_NAME LIKE 'workerStep:%'
ORDER BY s.STEP_NAME;
~~~

The results distinguish `workerStep:partition000` from `workerStep:partition001`, confirming each step execution has its own context. For different schema versions or custom repositories, verify actual table/column names.

**Warning:** the `SHORT_CONTEXT` column can be a truncated/serialized representation rather than a guaranteed stable JSON format for SQL parsing. Never write business logic relying on parsing `SHORT_CONTEXT` strings. For programmatic inspection with a defined contract, prefer `JobExplorer`/`JobRepository` APIs and proper instrumentation.

In addition, never store secrets/tokens or sensitive data in `ExecutionContext` and dump them into logs/monitoring; metadata can be retained long-term and backed up.

## 9. Restart Scenarios: Which Partitions Keep State?

Suppose the initial run had four partitions:

| Partition | Outcome Before Failure | Key Context Contents | On Restart of Same `JobInstance` |
| --- | --- | --- | --- |
| `partition000` | `COMPLETED` | Boundaries and final checkpoint | Normally does not re-run under default restart policy |
| `partition001` | `COMPLETED` | Boundaries and final checkpoint | Normally skipped |
| `partition002` | `FAILED` after 120 chunks | Boundaries and reader state from last commit | Considered for re-execution/resume from checkpoint |
| `partition003` | Worker killed during chunk 51 | Boundaries and checkpoint prior to uncommitted chunk | Must verify old worker is dead, recover metadata, and restart |

Launching a new job with a different identifying `run.id` is **not** restarting the same `JobInstance`. It can create an entire new set of partitions without reusing old checkpoints. When recovery is intended, keep identifying `JobParameters` unchanged and use a valid restart path.

### State Lifecycle on Restart

1. The job is requested to restart with the same logical identity.
2. The framework inspects job/step statuses in `JobRepository`.
3. For partitions needing re-execution, persisted metadata/contexts are used to restore partition details and `ItemStream` state according to the handler/splitter mechanism.
4. Workers instantiate step-scoped components for the newly created or prepared `StepExecution` and open their readers using the corresponding context.
5. Uncommitted chunks may be **reprocessed**; previously committed chunks are not rolled back globally across the job.
6. Only once all workers reach appropriate statuses does the manager complete or allow flow transitions as configured.

Never deduce an exact “resumed at line N” purely from `readCount`: reader checkpoints follow their own rules, and filters/skips/retries cause read, processed, and written counts to diverge.

### Dangerous Crash Case

If a worker commits to the business DB and then fails while updating its checkpoint (especially when the metadata DB and business DB do not share a transaction), a restart can replay some items. This is why writers must be **idempotent** by business key and systems need output reconciliation rather than relying solely on checkpoints.

A `StepExecution` may remain `STARTED` after a crash even though the process is dead. Before editing metadata or restarting, verify the old worker is no longer writing—especially in remote partitioning with network timeouts. **Never manually delete from `BATCH_*` tables** to “unblock” a job.

## 10. Common Partition Context Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Sharing one `ExecutionContext` object across all partitions | Overwrites boundaries/state keys; wrong processing ranges | Instantiate `new ExecutionContext()` for **each** map entry |
| Two partitions share a range or use inclusive bounds on both ends | Duplicate reads, duplicate writes, or DB locks | Use `[start, end)` bounds and test coverage/disjointness |
| Same partition name generated with a different range on restart | Checkpoint points to the wrong dataset | Keep names and mappings immutable per `JobInstance` |
| Using `System.currentTimeMillis()` in partition names | Fails to match old metadata; breaks restart semantics | Use deterministic names by business key/range |
| Saving checkpoints to `JobExecutionContext` every chunk | Metadata not persisted at expected checkpoint cadence; races | Use `StepExecutionContext` |
| Singleton reader holding a mutable cursor across partitions | Race conditions / out-of-order reads | Use `@StepScope` reader per worker `StepExecution` |
| One `ItemStream` writes a key colliding with another stream in the same context | State gets overwritten | Namespace stream names and checkpoint keys distinctly |
| Putting full item payloads/huge lists into context | Bloated metadata DB, slow serialization, higher memory/IO | Store only primitives, IDs, offsets, or snapshot paths |
| Storing non-serializable/incompatible custom objects | Save/restore failures across serializers/versions | Use simple types or compatible serializers and test restarts |
| Changing `gridSize` between attempts without a strategy | Mappings and names may shift | Keep splitting strategy stable; test restarts per policy |
| Assuming `@StepScope` equals thread isolation | Reader can still be shared in multi-threaded steps | Distinguish `StepExecution` from threads |
| Relaunching job with a new identifying timestamp | Creates a new instance; ignores old checkpoints | Keep identifying parameters unchanged to restart |
| Assuming metadata status guarantees exact output | External side effects or re-deliveries can still occur | Idempotent writers + reconciliation |

**Do not use `ExecutionContext` as a real-time synchronization channel between workers.** Each partition has its own context; to exchange business data across workers, use durable storage and an ordered aggregation step after the manager.

## 11. Scope of Changes When Moving to Remote Partitioning

In **local partitioning**, manager and workers run in the same JVM, yet workers already have separate `StepExecution`s/contexts. When moving to **remote partitioning**, workers run in separate JVMs:

- The manager dispatches **partition/StepExecution identifiers or range metadata** over the messaging protocol.
- Workers receive/look up their state via Spring Batch Integration infrastructure and the configured repository.
- `@StepScope` on workers still binds to that partition's `StepExecutionContext`.
- Never send Spring beans, JDBC `Connection`s, thread-local transactions, or cursor objects across the network.
- Contexts must use data types that persist/deserialize cleanly with compatible serializers between manager and workers.
- `JobRepository` is a shared resource in deployments where workers look up/update `StepExecution`s by ID; metadata access permissions and schema versions must be controlled.
- If a worker finishes but its reply or ACK is lost, the manager may think the partition is incomplete. Verify metadata and writer idempotency before re-dispatching.
- Timeout/lease expiration **does not prove the old worker stopped writing**; when exclusivity is required, use ownership/fencing or a safe takeover policy.

~~~mermaid
flowchart LR
    M["Manager / Partitioner"] --> Q["Broker: partition ID / StepExecutionRequest"]
    Q --> W1["Worker JVM A"]
    Q --> W2["Worker JVM B"]
    W1 --> R["Metadata repository / StepExecution context"]
    W2 --> R
    W1 --> D["Business DB / snapshot"]
    W2 --> D
    W1 -. "Reply/status" .-> M
    W2 -. "Reply/status" .-> M
~~~

**Remote chunking is not remote partitioning.** In remote chunking, the manager typically owns the reader and sends **item chunks** to workers; do not blindly apply the “each worker has a reader + partition `ExecutionContext`” assumption of remote partitioning.

## 12. Data Verification: A Correct Context Doesn't Guarantee Correct Results

Two layers of verification are required:

1. **Assignment verification:** every record belongs to exactly one partition, boundaries do not overlap, and names are stable.
2. **Execution verification:** committed output covers all business keys, no missing/duplicate records occur on retry, and results carry the right version/payload.

To verify assignment, you can use a test range table:

~~~sql
WITH partition_ranges(partition_name, start_id, end_exclusive) AS (
    VALUES
      ('partition000', 1::BIGINT, 3000001::BIGINT),
      ('partition001', 3000001::BIGINT, 6000001::BIGINT),
      ('partition002', 6000001::BIGINT, 9000001::BIGINT),
      ('partition003', 9000001::BIGINT, 12000001::BIGINT)
),
assignments AS (
    SELECT s.id, COUNT(r.partition_name) AS assigned_count
    FROM order_snapshot s
    LEFT JOIN partition_ranges r
      ON s.id >= r.start_id
     AND s.id < r.end_exclusive
    WHERE s.snapshot_id = :snapshotId
    GROUP BY s.id
)
SELECT
    COUNT(*) FILTER (WHERE assigned_count = 0) AS missing_rows,
    COUNT(*) FILTER (WHERE assigned_count > 1) AS duplicate_assignments
FROM assignments;
~~~

Both columns are expected to be **0**. The query assumes `id` is unique within the snapshot (guaranteed by the primary key). For massive datasets, test on representative snapshots and reconcile strategically to avoid scanning the entire source on every check; however, before production launch, obtain full proof of the partitioning logic.

Reconcile results after the job completes:

~~~sql
SELECT id
FROM order_snapshot
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT id
FROM processed_order
WHERE snapshot_id = :snapshotId;
~~~

Returning **0 rows** means no IDs are missing at the target under this condition; to detect extra outputs, reverse the two sides of `EXCEPT`. To verify payload correctness, join on `(snapshot_id, id)` and compare contents. If business rules filter or transform rows, adjust the invariant accordingly rather than asserting raw 1:1 input equality.

## 13. Context and Partition Performance

`ExecutionContext` exists to support restarts, not as a cache for massive data processing. As partition and chunk counts grow:

- Each partition has its own `StepExecution` and context, increasing metadata record counts.
- `ItemStream` readers/writers can update state at every commit point; tiny chunks generate frequent metadata updates.
- Contexts containing large objects slow down serialization/deserialization and repository I/O, putting pressure on transactions/DB.
- Unstable partition names and state complicate restarts, forcing workers to re-read large amounts of data.
- If partitions are too small, dispatch overhead, step creation, and context management can outweigh CPU parallelism gains.
- If partitions are too large or skewed, the slowest worker drags out the entire job even after all other workers finish.

### Chunk Size Trade-Off Example

Suppose a worker processes 1,000,000 items:

| Chunk Size | Ideal Commit Count | Implications |
| --- | ---: | --- |
| 100 | Roughly 10,000 | More frequent checkpoints, higher overhead |
| 500 | Roughly 2,000 | Lower overhead, larger chunk rollback |
| 2,000 | Roughly 500 | Fewer commits, larger transactions/payloads |

These are **simple estimates** assuming every item processes/commits uniformly without retries or skips; actual `commitCount` may vary. What matters is evaluating **job duration**, **resources**, and **restartability** together.

Increasing `gridSize` from 4 to 40 does not mean 40 real CPU workers will run: executors, brokers, process counts, DB connections, and API quotas constrain concurrency. `gridSize` should be chosen alongside data distribution and metadata/restart policies.

## 14. Required Test Suite Before Going to Production

1. **Unit test `Partitioner`:** on ranges of 0, 1, 2, 10, and 1,000 values; verify zero gaps or overlaps, unique keys, and sensible partition counts.
2. **Boundary tests:** an ID at `endExclusive` belongs strictly to the next partition; sparse IDs and empty snapshots follow policy.
3. **Late binding:** create multiple partitions with distinct `startId` values and verify each reader only reads its assigned range.
4. **Namespaces:** two `ItemStream` readers in one `StepExecution` never overwrite each other's checkpoint keys.
5. **Crash after several commits:** worker A completes, worker B fails; restart with the same identifying parameters and verify B's context restores properly.
6. **Crash between DB write and metadata update:** when using two datasources/transactions, verify upserts prevent duplicates and reconciliation confirms complete output.
7. **Mutating snapshot:** intentionally insert/delete records after a checkpoint in staging to demonstrate why immutable snapshots are required.
8. **Changing names/ranges/gridSize:** attempt altering the partitioning scheme before restarting; require mismatch detection or reuse of persisted mapping.
9. **Parallel workers:** run all four workers against the same DB, verifying isolated reader states, transactions, and zero missing/duplicate outputs.
10. **Remote redelivery:** worker commits then drops reply; re-dispatch partition and verify business key idempotency and no conflicting concurrent writes.
11. **Serialization:** upgrade worker/serializer versions against legacy contexts containing persisted keys/types; verify backward compatibility.
12. **Resource testing:** measure `JobRepository` latency, JDBC connections, CPU, GC, throughput, and skew as partition counts scale up.

For every test, verify both metadata **and** business output. A job reporting `COMPLETED` with missing IDs fails acceptance.

## 15. Self-Check Exercise

A snapshot has 11 IDs: `1, 2, 4, 5, 7, 8, 9, 11, 12, 14, 15`. The manager creates three partitions:

~~~text
partition000: startId=1,  endExclusive=6
partition001: startId=6,  endExclusive=11
partition002: startId=11, endExclusive=16
~~~

On the first run:

- `partition000` reached `COMPLETED`.
- `partition001` committed chunks containing 7 and 8, then failed while processing 9.
- `partition002` reached `COMPLETED`.

**Questions:**

1. Which partition does `id=11` belong to? Can it be read twice if the predicate uses `id < endExclusive`?
2. Can two partitions both use the key `startId` in their contexts without overwriting each other?
3. On restart, which step/partition normally needs to be reprocessed?
4. If on restart the manager changes `partition001` to `[6, 13)` while keeping the same name, what can go wrong?
5. If the writer runs `UPDATE total = total + :amount` and a chunk is re-run after a failure, is idempotency guaranteed?
6. When moving from local to remote partitioning, can you send the `JdbcCursorItemReader` object itself over the broker for a worker to resume using?

**Suggested Answers:**

- (1) `id=11` belongs to `partition002`; the exclusive upper bound prevents overlap.
- (2) Yes, because each worker `StepExecution` has its own separate context.
- (3) `partition001` is incomplete and can resume from its checkpoint if metadata is valid; completed partitions are normally skipped.
- (4) The old context/checkpoint may no longer correspond to the new data slice, causing missing/duplicate items or restart failures.
- (5) No; you need an operation-keyed ledger, partial aggregate/merge, or a proven duplicate-safe write mechanism.
- (6) No; send persistable identifiers/context, and let the worker instantiate its reader in step scope.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, partition names, `PartitionNameProvider`, `StepScope`, and local/remote partitioning.
- [Spring Batch 5.2 Reference – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): 5.x partitioning APIs and behavior.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch Reference – Common Batch Patterns](https://docs.spring.io/spring-batch/reference/common-patterns.html): distinguishing step/job context and passing state between steps.
- [Spring Batch Reference – Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): step transitions and status handling.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): `ItemStream`, reader state, and checkpointing.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence and transaction management.

## Remember

**In partitioning, each partition is managed by a `StepExecution` with its own `ExecutionContext`.** `Partitioner` supplies names and initial range parameters; `@StepScope` delivers the worker's context to the reader; `ItemStream` updates checkpoints to support restart. Never treat context as real-time shared memory across workers, never arbitrarily change names/ranges/snapshots between runs, and never mistake metadata for verified business output. To scale Spring Batch safely, validate data boundaries, transactions, idempotency, checkpoint persistence timing, recovery behavior, and resource limits against real workloads.
