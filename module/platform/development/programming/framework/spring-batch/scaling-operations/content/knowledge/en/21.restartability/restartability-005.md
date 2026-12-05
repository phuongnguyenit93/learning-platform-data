# ExecutionContext and Checkpointing in Spring Batch: Designing Safe Restarts

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, or distributed models is only useful when jobs can **recover accurately after failures**. This lesson in the **Restartability** chapter focuses on two foundational mechanisms: **`ExecutionContext`** and **checkpointing**.

After this lesson, you will be able to:

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, `JobParameters`, and both types of `ExecutionContext`.
- Explain precisely **when context is persisted** and the relationship between `ItemStream.open/update/close` and chunk commits.
- Design collision-free, compact, serializable checkpoint keys that stay stable across restarts.
- Configure stateful readers/writers using `saveState` and distinct reader names.
- Write a custom `ItemStreamReader`, understanding the failure window between item reading, output writing, and metadata commit.
- Use `ExecutionContextPromotionListener` to pass data between steps without mixing job and step scopes.
- Test restarting the same `JobInstance` after a failure following committed chunks; reconcile outputs by business key.
- Understand checkpoint limits under multi-threading, partitioning, remote chunking, and remote partitioning.

> **Version:** Examples target Spring Batch **5.2.x**, Spring Framework 6.x, and Java 17+. For Spring Batch 6.x or older versions, verify APIs and execution lifecycles against that version's docs. Code illustrates core mechanics; `DataSource`, transaction managers, schemas, and infrastructure beans must be supplied by your application.

## 1. Why Is "Just Restarting the Job" Not Enough?

Suppose a job imports 10 million payments in chunks of 500 records. After 8 million payments, the process stops due to an infrastructure failure. Restarting from the beginning without a checkpoint both wastes reprocessing time and risks duplicate writes or repeated side effects.

A reliable restart mechanism must answer **three independent questions**:

1. **Resume point:** Where should the reader start reading—after which chunk or from which unprocessed item set?
2. **Result correctness:** Should anything already committed to the target system be written again, and would rewriting cause duplicates?
3. **Run identity:** Are we resuming **the same JobInstance** or creating a completely new logical run?

`ExecutionContext` handles **recovery state**; `JobRepository` persists metadata so the framework can support restarts. Yet **checkpointing alone does not guarantee exactly-once for side effects** such as API calls, message publishing, or writes to databases outside the step's transaction.

```mermaid
flowchart LR
    I["JobInstance + identifying JobParameters"] --> E1["JobExecution #1: FAILED"]
    E1 --> S1["StepExecution #1"]
    S1 --> C[("StepExecutionContext: saved checkpoint")]
    I --> E2["JobExecution #2: restart"]
    C --> S2["StepExecution #2: loads state"]
    E2 --> S2
    S2 --> R["Reader resumes at appropriate position"]
    R --> W["Idempotent / transactional writer"]
```

**Keep in mind right from the start:** One `JobInstance` can have **multiple `JobExecution` runs** when restarted. `JobExecutionId` and `StepExecutionId` normally change across executions; identifying JobParameters are part of a `JobInstance`'s logical identity.

## 2. What Is `ExecutionContext`?

`ExecutionContext` is a **key/value** store managed by the framework and persisted via `JobRepository`. It is where readers, writers, or steps store **the minimal state needed to resume**: read item index, last sort key, filename, file offset, or snapshot ID.

Spring Batch provides two scopes:

| Criterion | `StepExecutionContext` | `JobExecutionContext` |
| --- | --- | --- |
| Bound to | One `StepExecution` | One `JobExecution` |
| Access | `stepExecution.getExecutionContext()` | `stepExecution.getJobExecution().getExecutionContext()` |
| Primary purpose | Progress checkpointing inside a step | Passing state/metadata between steps in a job |
| Typical persistence timing | At commit points of a chunk-oriented step | **Between step executions** / at step boundaries |
| Recovery behavior | Context from the previous execution is restored on restart of the same JobInstance per framework semantics | Job-scoped context from the previous execution is restored for continuation |
| Sharing scope | Streams/listeners within one StepExecution share the keyspace | Components belonging to the JobExecution can read/write the same keyspace |
| Concurrency warning | Not an atomic counter across multiple threads in the same StepExecution | Not a distributed cache/accumulator for parallel steps |

In code, these are **two different objects**:

```java
StepExecution stepExecution = /* injected by Spring Batch */;
ExecutionContext stepContext = stepExecution.getExecutionContext();
ExecutionContext jobContext =
        stepExecution.getJobExecution().getExecutionContext();

stepContext.putLong("reconcile.nextIndex", 2L);
jobContext.putString("sourceSnapshotId", "snapshot-2026-11-25");
```

The snippet above only shows how to access them. **Do not** mutate `JobExecutionContext` per item/chunk expecting the framework to persist it on every commit: job context is typically persisted **between steps**, whereas step context is tied to chunk checkpoints.

### Related Metadata Tables

- `BATCH_JOB_INSTANCE`: JobInstance identity.
- `BATCH_JOB_EXECUTION` and `BATCH_JOB_EXECUTION_PARAMS`: individual runs and parameters.
- `BATCH_STEP_EXECUTION`: StepExecution history, status, counts, timestamps.
- `BATCH_STEP_EXECUTION_CONTEXT`: step context state, keyed by `STEP_EXECUTION_ID`.
- `BATCH_JOB_EXECUTION_CONTEXT`: job context state, keyed by `JOB_EXECUTION_ID`.

A JobInstance restart creates new StepExecutions for steps that must rerun; the framework restores the relevant context from the prior execution. Never manually copy `BATCH_STEP_EXECUTION_CONTEXT` rows into a new execution and treat that as a valid restart.

## 3. When Is a Checkpoint Persisted?

A chunk-oriented step typically follows this cycle:

```mermaid
sequenceDiagram
    participant B as Batch Step
    participant R as ItemStreamReader
    participant P as Processor
    participant W as Writer
    participant C as ExecutionContext
    participant D as DB / JobRepository
    B->>R: open(context)
    loop Each chunk
        B->>D: Begin transaction
        B->>R: read() until commit interval / EOF
        B->>P: process(item)
        B->>W: write(Chunk)
        W->>D: Business writes
        B->>R: update(context)
        R->>C: Save current read position/key
        B->>D: Persist metadata/context then commit
        D-->>B: Commit succeeded
    end
    B->>R: close()
```

The diagram shows the **conceptual sequence**, not every internal callback. By Spring Batch 5.2 contract, `ItemStream.update(context)` is called **before commit** to place new state into `ExecutionContext`, and then the framework persists that state. If the transaction rolls back, the persisted checkpoint **must not be treated as having advanced** simply because in-memory reader fields changed.

Consistency is strongest when the business writer and JobRepository participate in the same appropriate transaction. If outputs and the repository live in **two separate transaction resources**, or involve out-of-DB side effects (APIs, queues, files), never assume they commit atomically.

### 500-Item Chunk Example

| Point in Time | In-Memory Reader | Committed Checkpoint | Committed Output |
| --- | --- | --- | --- |
| Before processing | 0 | 0 or absent | 0 |
| After chunk 1 succeeds | 500 | 500 | 500 |
| Chunk 2 read finished, writer not yet committed | 1,000 | **500** | 500 |
| Chunk 2 rolls back | May still be 1,000 in memory | **500** | 500 |
| Restart same JobInstance | Reinitialized from persisted context | **500** | 500 |
| After chunk 2 reruns and commits | 1,000 | 1,000 | 1,000 |

This table is a **simplified model** assuming immutable input, no filtering/skipping, and a shared writer transaction. Real `readCount`, filtering, retries, and metadata may differ; observe the exact reader's behavior. For stateful in-memory readers, a failure ends the step and restarting typically creates a fresh instance and calls `open()` with the persisted context.

### `ExecutionContext` Is Not a Business Transaction

`ExecutionContext.putLong(...)` only **mutates a value in the in-memory context**; it does not commit the DB or flush a message broker. The framework persists context according to lifecycle boundaries. If you update an arbitrary key between commits, that value may not be durable upon crash.

For non-transactional operations, a checkpoint may indicate "item X was read" while the target system may not yet have the corresponding side effect—or vice versa. Protect against this with **idempotency keys, transaction/outbox patterns, snapshots, and reconciliation**.

## 4. The `ItemStream` Contract: `open`, `update`, `close`

`ItemReader` defines only `read()`. When a reader or writer needs to persist restart state, it can implement `ItemStream`:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
            throws ItemStreamException;

    void update(ExecutionContext executionContext)
            throws ItemStreamException;

    void close() throws ItemStreamException;
}
```

Meaning:

- **`open(context)`:** Open resources/initialize state; if context contains a prior checkpoint, advance the reader to the resume position.
- **`update(context)`:** Write current state into context prior to commit/checkpoint; avoid storing huge business payloads.
- **`close()`:** Release cursors/files/connections or related resources when the step ends.

`ItemStreamReader<T>` combines `ItemReader<T>` with `ItemStream`; `ItemStreamWriter<T>` does the same for writers.

### Registering Streams Properly with the Step

If a reader/writer implements `ItemStream` and is attached **directly** to the step, Spring Batch usually registers its lifecycle automatically. For delegates nested inside a wrapper/composite **that does not expose `ItemStream`**, register delegate streams explicitly:

```java
return new StepBuilder("exportPayments", jobRepository)
        .<Payment, Payment>chunk(500, transactionManager)
        .reader(reader)
        .writer(compositeWriter)
        .stream(fileWriterA)  // Delegate file writer needing open/update/close
        .stream(fileWriterB)
        .build();
```

If you forget to register them, delegates never receive `open/update/close`, causing file writers or readers to lose checkpoints on restart. Conversely, avoid needlessly double-registering the same stream; check how your version's composite/wrapper manages lifecycles.

## 5. Example Custom Checkpointing Reader

To make the mechanism crystal clear, let's create a simple reader over a **fixed ID list**. This reader is for learning/testing: it loads the entire list into RAM and is unsuitable for tens of millions of IDs. For large datasets, use JDBC paging/cursor readers or streaming restartable readers.

### 5.1. Reader Structure

```java
public final class CheckpointingIdReader
        implements ItemStreamReader<Long> {

    private static final String STATE_KEY = "checkpointingIdReader.nextIndex";

    private final List<Long> immutableIds;
    private int nextIndex;

    public CheckpointingIdReader(List<Long> ids) {
        this.immutableIds = List.copyOf(ids);
    }

    @Override
    public void open(ExecutionContext context) {
        int saved = context.getInt(STATE_KEY, 0);
        if (saved < 0 || saved > immutableIds.size()) {
            throw new ItemStreamException(
                    "Invalid checkpoint: " + saved);
        }
        nextIndex = saved;
    }

    @Override
    public Long read() {
        return nextIndex < immutableIds.size()
                ? immutableIds.get(nextIndex++)
                : null;
    }

    @Override
    public void update(ExecutionContext context) {
        context.putInt(STATE_KEY, nextIndex);
    }

    @Override
    public void close() {
        // No file/cursor to release in this example.
    }
}
```

This illustrative implementation has the following properties:

1. The reader starts at `nextIndex=0` if no checkpoint exists.
2. After reading N items, `nextIndex=N`; `update` writes N to `ExecutionContext`.
3. When the job restarts on the same JobInstance, `open` receives the previous context and resumes from the persisted index.
4. The `ids` list must have the **exact same order and contents** on restart. If the list changes, index N no longer points to the same item.
5. `STATE_KEY` must **not collide** with other streams sharing the StepExecutionContext.

This reader is **not thread-safe**: `nextIndex++` mutates unprotected state. Use it only in sequential steps or isolated per StepExecution via partitioning. `@StepScope` does not make it safe for multiple chunk threads inside the **same StepExecution**.

### 5.2. Building the Reader from a Locked ID Snapshot

```java
@Bean("idReader")
@StepScope
CheckpointingIdReader idReader(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    List<Long> ids = jdbc.queryForList("""
        SELECT payment_id
        FROM payment_snapshot
        WHERE snapshot_id = ?
        ORDER BY payment_id
        """, Long.class, snapshotId);

    return new CheckpointingIdReader(ids);
}
```

`snapshotId` is an identifying JobParameter pointing to an ordered **immutable** ID set. For tests, you can seed IDs `[10, 20, 30, 40, 50, 60]`.

**Caveat:** This bean initialization reads all IDs at once so it costs `O(N)` RAM; production should use `JdbcPagingItemReader` or streaming with proper checkpoints. Data can also mutate between initial reader creation and restart without a physical snapshot or versioning policy; merely naming a parameter `snapshotId` does not guarantee an actual snapshot.

### 5.3. Step and Idempotent Writer

A simple output model:

```java
public record ProcessedPayment(String runKey, long paymentId) {}

@Bean("paymentProcessor")
@StepScope
ItemProcessor<Long, ProcessedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return id -> new ProcessedPayment(runKey, id);
}
```

PostgreSQL writer with unique key `(run_key, payment_id)`:

```sql
CREATE TABLE processed_payment (
    run_key      varchar(100) NOT NULL,
    payment_id   bigint NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<ProcessedPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ProcessedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_payment (run_key, payment_id)
                VALUES (:runKey, :paymentId)
                ON CONFLICT (run_key, payment_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId()))
            .assertUpdates(false)
            .build();
}
```

In the step:

```java
@Bean("processPaymentsStep")
Step processPaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("idReader")
        ItemStreamReader<Long> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<Long, ProcessedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<ProcessedPayment> writer) {

    return new StepBuilder("processPayments", jobRepository)
            .<Long, ProcessedPayment>chunk(2, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("paymentCheckpointJob")
Job paymentCheckpointJob(
        JobRepository jobRepository,
        @Qualifier("processPaymentsStep") Step step) {

    return new JobBuilder("paymentCheckpointJob", jobRepository)
            .start(step)
            .build();
}
```

Do not call `taskExecutor(...)` in this sample: the reader has a mutable cursor and relies on a **single checkpoint sequence**. The writer uses `ON CONFLICT DO NOTHING` to handle items re-read after rollback/restart. That policy suits a demo, while production must inspect payloads/versions if business logic allows existing IDs with updated values.

### 5.4. Tracing 6 IDs Across Commits

With `chunk(2)` and a stable list:

| Chunk | IDs Read | Checkpoint After Commit | Output After Commit |
| --- | --- | ---: | --- |
| 1 | 10, 20 | 2 | 10, 20 |
| 2 | 30, 40 | 4 | 10, 20, 30, 40 |
| 3 | 50, 60 | 6 | 10, 20, 30, 40, 50, 60 |

If the writer fails on chunk 2 **before commit**, the persisted checkpoint stays 2 and committed output remains 10, 20. When restarting the exact JobInstance, `open` receives `nextIndex=2` and reads 30, 40 again.

On some failure paths, items might be processed in memory or an external sink outside the DB transaction. Writers must be idempotent and tested across separate failure windows.

## 6. Using `JdbcPagingItemReader` in Production

You do not need to write a custom reader just to persist a cursor: Spring Batch provides built-in `ItemStream` implementations supporting `ExecutionContext`.

Example reading from a PostgreSQL snapshot:

```java
@Bean("snapshotReader")
@StepScope
JdbcPagingItemReader<Payment> snapshotReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcPagingItemReaderBuilder<Payment>()
            .name("snapshotPaymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT payment_id, amount, currency")
            .fromClause("FROM payment_snapshot")
            .whereClause("WHERE snapshot_id = :snapshotId")
            .parameterValues(Map.of("snapshotId", snapshotId))
            .sortKeys(Map.of("payment_id", Order.ASCENDING))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> new Payment(
                    rs.getLong("payment_id"),
                    rs.getBigDecimal("amount"),
                    rs.getString("currency")))
            .saveState(true)
            .build();
}
```

`Payment` is an application-defined DTO, e.g., `record Payment(long id, BigDecimal amount, String currency) {}`. When integrating into a project, provide the record, imports, and matching schema.

**Critical requirements:**

- `name("snapshotPaymentReader")` namespaces the reader's checkpoint keys. Keep this name **stable** across restarts.
- `saveState(true)` (builder default) persists progress; changing it to `false` means the reader **does not save this state** for checkpoint-based recovery.
- `sortKeys` must be **unique**, well-indexed, and stable across the snapshot. Paging readers can use the last sort key to seek the next page on restart; if keys are non-unique, records risk being lost or skipped.
- `snapshotId` must genuinely select an immutable dataset or follow strict versioning rules.
- `pageSize` and `chunkSize` do not have to be equal for correctness, though aligning them appropriately can improve I/O and cut overhead.
- Changing sort keys, reader name, filters, schema, or snapshot rules on a failed job can render old checkpoints **invalid**. Version jobs and plan migrations/reprocesses.

### When to Use `saveState(false)`?

Some patterns rely not on "read up to position N" but on **durable business status**, such as a processing table with `status = 'PENDING'` where the writer transitions items to `DONE` via safe transactions/locks. In that pattern, you can re-read from the start of unprocessed items after a crash without saving reader offsets, making `saveState(false)` appropriate.

```java
new JdbcPagingItemReaderBuilder<Payment>()
        .name("paymentReader")
        .dataSource(dataSource)
        // Configure query/sort/row mapper appropriately...
        .saveState(false)
        .build();
```

**Never set `saveState(false)` just to "fix a checkpoint error."** Without durable status markers and deduplication in the writer, restarts will re-read processed items or drop items unexpectedly.

Some readers like `JdbcPagingItemReader` carry explicit notes for concurrent usage: documentation advises disabling state when used by multi-threaded clients, **which sacrifices checkpoint-based restarts on that reader's state**. Choosing concurrency requires an alternative restart design.

## 7. What Should `ExecutionContext` Store?

A good checkpoint is **small, meaningful, stable, and serializable**:

| Should Store | Why |
| --- | --- |
| Read position/offset or last committed key | Helps the reader resume |
| `snapshotId` or stable watermark | Identifies the exact dataset |
| Filename, shard/partition bounds | Restores the exact slice of work |
| Essential schema/algorithm versions | Prevents misusing checkpoints with incompatible code |
| Durable staging resource ID | Traces committed side effects |
| Minimal technical metadata for resume | Lowers serialization risk and metadata overhead |

Things you **should not store**:

- Entire item lists of millions of records or huge object graphs.
- `DataSource`, `Connection`, sockets, streams, or open file handles.
- Complex Spring beans/proxies, lambdas/closures, or serializer-incompatible objects.
- Shared mutable `HashMap`/`List` instances modified across worker threads.
- Unprotected sensitive secrets/tokens violating data policy.
- "Committed monetary total" derived purely from an in-memory processor counter.

Spring Batch requires non-transient context values to be **serializable** by the configured serializer. Changing classes/versions or serializers without a migration plan can make old contexts unreadable and block job restarts.

### Naming Keys Without Collisions

One `StepExecution` has only one context, and every stream in the step shares **the same keyspace**. Two readers/writers both using `"current.count"` will overwrite each other.

Prefer namespaced keys:

```text
snapshotReader.read.count
snapshotReader.start.after
invoiceWriter.lastCommittedSequence
reconciliation.schemaVersion
paymentPartition.fromId
paymentPartition.toId
```

These names are **illustrative examples**, not guarantees of internal key names used by every Spring Batch reader. Avoid relying on internal keys not guaranteed across versions unless necessary.

**Specifically:** Changing `ItemStream.name` between restarts can cause a reader to miss old keys, start over from the beginning, or report an invalid state. Treat step names, stream names, and checkpoint keys as part of your compatibility contract.

## 8. Passing Data Between Steps with `ExecutionContextPromotionListener`

Step context serves checkpointing. If **step B needs data computed by step A**, do not read in-memory objects directly from step A or assume step context automatically carries over to B. Instead, promote selected keys from step context to job context after step A completes.

For example, step A writes `sourceSnapshotId` into **StepExecutionContext** at start, and a listener promotes this key once step A finishes:

```java
@Bean
StepExecutionListener snapshotKeyListener() {
    return new StepExecutionListener() {
        @Override
        public void beforeStep(StepExecution stepExecution) {
            String snapshotId = stepExecution
                    .getJobExecution()
                    .getJobParameters()
                    .getString("snapshotId");

            stepExecution.getExecutionContext()
                    .putString("sourceSnapshotId", snapshotId);
        }
    };
}

@Bean
ExecutionContextPromotionListener snapshotPromotionListener() {
    ExecutionContextPromotionListener listener =
            new ExecutionContextPromotionListener();
    listener.setKeys(new String[]{"sourceSnapshotId"});
    return listener;
}
```

Register them on **step A**'s builder:

```java
return new StepBuilder("prepareSnapshot", jobRepository)
        .<Input, Output>chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener(snapshotKeyListener)
        .listener(snapshotPromotionListener)
        .build();
```

In step B, inject from **JobExecutionContext**:

```java
@Bean
@StepScope
ItemReader<SummaryInput> summaryReader(
        @Value("#{jobExecutionContext['sourceSnapshotId']}")
        String sourceSnapshotId) {

    // Initialize reader from the promoted snapshot.
    return buildSummaryReader(sourceSnapshotId);
}
```

`buildSummaryReader` is an application-provided factory method; the snippet demonstrates late binding, not a built-in Spring Batch method.

**Notes:**

- By default, the listener promotes on `ExitStatus` **COMPLETED**, not every termination status. Status patterns can be configured if business logic requires.
- Job context is normally persisted **between steps**, so never use it to hold checkpoints for a running step.
- The listener passes **small, well-defined values**; do not turn job context into an atomic accumulator for two parallel flows.
- To pass large aggregate results, persist them in a DB/staging table keyed by `runKey` and promote only the dataset ID.

## 9. Restart After Failure: What Exactly Does the Framework Do?

Suppose `paymentCheckpointJob` runs with:

```java
JobParameters params = new JobParametersBuilder()
        .addString("runKey", "settlement-2026-11-25-v1", true)
        .addString("snapshotId", "snapshot-2026-11-25", true)
        .toJobParameters();
```

A failing run:

1. `JobExecution #1` creates `StepExecution #1` for step `processPayments`.
2. Reader reads chunk 1, writer commits, context persists `nextIndex=2`.
3. Reader reads chunk 2; writer throws an exception, chunk rolls back, step and job end as `FAILED`.
4. Operator inspects the root cause, business sink, and metadata status.
5. Launch/restart **the same JobInstance** with **unchanged** identifying JobParameters.
6. `JobExecution #2` gets `StepExecution #2`; restart context is restored from the previous run.
7. Reader `open` receives `nextIndex=2` and re-reads IDs 30, 40; idempotent writer protects against unexpected item replay.
8. Job finishes; operations reconciles committed IDs by run key.

**Do not** invent a new identifying `run.id` just to bypass `FAILED`; doing so creates a new JobInstance and discards the old checkpoint. If a JobInstance is already `COMPLETED`, the framework by default refuses to relaunch the same identifying params as a new run.

### `allowStartIfComplete`, `startLimit`, and Restartability

- A step that was `COMPLETED` in a prior run is normally **skipped** on restart; `allowStartIfComplete(true)` lets it run again as configured.
- `startLimit(n)` caps how many times a step may start; exceeding it throws an error.
- Jobs/steps can be configured as non-restartable; merely having an `ExecutionContext` does not make every job restartable.
- For steps with non-idempotent side effects, consider disabling restarts or adding verification/remediation steps before allowing reruns.

These are **step/job-level policies**, distinct from whether a reader persists its cursor.

## 10. Testing Checkpoints with JUnit and Spring Batch Test

### 10.1. Unit Test: Simulating the `open/read/update/open` Cycle

You can test a custom reader **without a JobRepository** to verify position-saving logic:

```java
@Test
void customReaderRestoresCheckpoint() throws Exception {
    List<Long> ids = List.of(10L, 20L, 30L, 40L);

    CheckpointingIdReader first = new CheckpointingIdReader(ids);
    ExecutionContext context = new ExecutionContext();

    first.open(context);
    assertEquals(10L, first.read());
    assertEquals(20L, first.read());
    first.update(context);
    first.close();

    CheckpointingIdReader restarted = new CheckpointingIdReader(ids);
    restarted.open(context);

    assertEquals(30L, restarted.read());
    assertEquals(40L, restarted.read());
    assertNull(restarted.read());
    restarted.close();
}
```

This test proves `update` and `open` interpret the same key, **not** that the framework properly persists context/transactions; use the integration test below for that.

### 10.2. Integration Test: Fail on the Second Chunk Then Restart

With input `[10,20,30,40,50,60]`, `chunk(2)`, and a writer failing **once before delegating writes** for the chunk containing ID 30:

```java
public final class FailOnceWriter implements ItemWriter<ProcessedPayment> {
    private final ItemWriter<ProcessedPayment> delegate;
    private final AtomicBoolean failOnce;

    public FailOnceWriter(
            ItemWriter<ProcessedPayment> delegate,
            AtomicBoolean failOnce) {
        this.delegate = delegate;
        this.failOnce = failOnce;
    }

    @Override
    public void write(Chunk<? extends ProcessedPayment> items)
            throws Exception {
        boolean has30 = items.getItems().stream()
                .anyMatch(p -> p.paymentId() == 30L);
        if (has30 && failOnce.compareAndSet(true, false)) {
            throw new IllegalStateException("Injected failure");
        }
        delegate.write(items);
    }
}
```

In a test profile, inject the decorator in place of the step's writer while keeping **the same `AtomicBoolean` across both launches** so the second run does not throw again. Never include a fail-once decorator in production.

Assertion skeleton using `@SpringBatchTest`, `JobLauncherTestUtils`, and a dedicated test metadata database:

```java
JobParameters params = new JobParametersBuilder()
        .addString("runKey", "test-run", true)
        .addString("snapshotId", "test-snapshot", true)
        .toJobParameters();

JobExecution first = jobLauncherTestUtils.launchJob(params);
assertEquals(BatchStatus.FAILED, first.getStatus());

Long firstCount = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM processed_payment WHERE run_key = ?",
        Long.class, "test-run");
assertEquals(2L, firstCount);

JobExecution second = jobLauncherTestUtils.launchJob(params);
assertEquals(BatchStatus.COMPLETED, second.getStatus());

Long secondCount = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM processed_payment WHERE run_key = ?",
        Long.class, "test-run");
assertEquals(6L, secondCount);
```

This is an **integration test skeleton**, not a complete test class: it needs `@SpringBatchTest`, a DB/PostgreSQL fixture or Testcontainers, `jobLauncherTestUtils` and `jdbcTemplate` beans, the writer decorator wired into the step, and cleanup between tests. Expect **2 rows** after the failure because the fault was injected right before writing chunk 2; injecting at a different commit boundary changes the post-failure row count.

### 10.3. Asserting Checkpoint Metadata

In an integration test, you can inspect `StepExecution`:

```java
StepExecution step = first.getStepExecutions().iterator().next();
ExecutionContext ec = step.getExecutionContext();

assertEquals(
        2,
        ec.getInt("checkpointingIdReader.nextIndex"));
```

This assertion matches the **specific `CheckpointingIdReader` implementation in Section 5**. For `JdbcPagingItemReader`, avoid writing tests coupled to private/non-public-contract keys unless clearly justified. Note that an in-memory `StepExecution` context value after failure does not automatically prove it **was persisted**; query JobRepository and run an actual restart for stronger proof.

### 10.4. Additional Scenarios to Cover

| Scenario | What to Verify |
| --- | --- |
| Failure before chunk 1 commits | Restart re-reads from start with zero duplicate side effects |
| Failure after chunk N commits | Persisted context matches committed output |
| Genuine process crash | Context is restored from DB, not merely lingering in RAM |
| Writer performs out-of-transaction side effects | Idempotency keys/outbox prevent replay duplication |
| Source mutates before restart | Snapshot stays stable or mismatch is detected instead of silently dropping items |
| Reader name/key changes | Does not misread checkpoints; requires migration or new JobInstance |
| `saveState(false)` without process indicator | Test catches re-reads/duplicates or lost state |
| Multi-threaded step with shared cursor | Check for races and out-of-order commits |
| Partitioning | Each child StepExecution has its own checkpoint and stable partition names |
| Job context promotion | Keys appear only after step completion per policy, without cross-job leakage |
| Metadata serializer/schema version upgrade | Old JobInstances still restart or have a documented resolution plan |

## 11. Concurrency Changes How Checkpoints Work

### 11.1. Multi-Threaded Step: One StepExecution, Multiple Chunk Threads

Adding `taskExecutor(...)` to a chunk-oriented step allows multiple chunks to run concurrently, yet they normally belong to **a single `StepExecution`**.

```mermaid
flowchart TD
    S["Single StepExecution"] --> T["TaskExecutor: multiple chunks"]
    T --> A["Chunk A reads IDs 1..500"]
    T --> B["Chunk B reads IDs 501..1000"]
    A --> C1["Commit A may be slow"]
    B --> C2["Commit B may be fast"]
    C2 --> Q["Linear offset checkpoint?"]
    C1 --> Q
    Q --> R["Must redesign to prevent gaps/duplicates"]
```

A single `nextIndex` cursor cannot accurately represent **a non-contiguous set of committed items**. `@StepScope` is bound to `StepExecution` and **does not** give each chunk thread its own reader. Adding `synchronized` to `read()` reduces races but **does not automatically make restarts safe** when chunks finish out of order.

When a stateful reader like `JdbcPagingItemReader` runs multi-threaded with `saveState(false)` as documented, you lose checkpoints based on that reader's state. You need another strategy: transactional process indicators, recoverable claim/lease mechanisms, immutable inputs + idempotent writers, or switching to partitioning.

### 11.2. Local Partitioning: Separate StepExecution per Partition

In partitioning, the manager creates child worker `StepExecution` instances; each partition has its own `ExecutionContext` and checkpoint:

```text
managerStep
  worker:partition-0  ctx{fromId=1,      toId=100000, readerPosition=...}
  worker:partition-1  ctx{fromId=100001, toId=200000, readerPosition=...}
  worker:partition-2  ctx{fromId=200001, toId=300000, readerPosition=...}
```

Here, worker step names and partition names must remain **stable across restarts**. Changing the `partitioner`, grid size, key mappings, or partition bounds after failure can apply an old checkpoint to a different data slice.

A `@StepScope` reader per partition gets its own instance per `StepExecution` and never shares a mutable cursor across partitions. This makes checkpoint reasoning far simpler than a shared cursor in a multi-threaded step, though it still does not waive the need for idempotency.

### 11.3. Remote Partitioning: Added Metadata and Request Transport

Remote partitioning workers execute partition `StepExecution` instances across multiple JVMs. A shared JobRepository/consistent metadata configuration lets workers read contexts and write status. On restart, the manager re-identifies remaining partitions; **partition names, snapshots, and mappings must not change**.

A manager timeout does not guarantee the worker stopped. Before restarting, check old/in-flight workers and business sink state to prevent two executions from writing to the same slice concurrently.

### 11.4. Remote Chunking: Checkpoint on Manager, Side Effects on Workers

In **remote chunking**, the manager owns the reader and sends chunks over middleware to workers. The manager's checkpoint **does not commit atomically** with broker delivery, worker DB commits, and replies. A worker may write successfully yet lose its reply; the manager may redeliver the chunk on restart.

Never use the manager checkpoint as absolute proof that **worker side effects committed exactly once**. You need:

- Per-business-item idempotency on workers.
- Request/reply correlation, timeouts, and late-reply handling.
- Stable input snapshots and run keys.
- Tests for "worker commits then crashes before reply."
- Post-job reconciliation of committed business keys.

## 12. Common Anti-Patterns

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Storing checkpoints in singleton fields | Concurrent jobs mix positions; crashes wipe RAM | Properly scoped `StepExecutionContext` + `ItemStream` |
| Using `JobExecutionContext` as a per-chunk checkpoint | Mid-step failure loses unpersisted state | Store in `StepExecutionContext` via streams |
| Two streams sharing key `count` | Checkpoint values overwrite each other | Distinct, stable keys/names |
| Renaming `ItemStream.name` on restart | Reader misses old keys and may restart from zero | Keep names stable; plan version migrations |
| Putting non-serializable objects in context | Persist/deserialize fails; job cannot restart | Small serializable values with compatible serializer |
| Storing lists of millions of items in context | Metadata bloats, slow commits, recovery risk | Store IDs/offsets/watermarks and re-read from source |
| `saveState(false)` without durable business status | Restarts re-read or skip items | Keep state or use a proper process indicator |
| Non-idempotent writer | Retries/restarts cause duplicate side effects | Unique keys, upserts, inbox/outbox |
| Changing sort keys or snapshots | Checkpoint position loses meaning | Keep inputs/logic stable |
| Recording "committed total" via processor counter | Counter increments even when chunks roll back | Derive from committed DB/metadata per semantics |
| Sharing cursor state across multi-threaded chunks | Races, out-of-order checkpoints | Audit readers or switch to partitioning |
| Copying context rows directly between JobExecutions | Broken metadata, corruption risk | Use standard restart APIs/JobRepository |
| Resetting JobParameters with a new run ID to "restart" | Creates a new JobInstance, loses checkpoint | Keep identifying params |
| Marking a Step COMPLETED despite errors | Skips unprocessed work | Verify true state and run business reconciliation |

## 13. Operations and Reconciliation

### Querying StepExecution Status

```sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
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

### Inspecting Context Tables

```sql
SELECT sec.STEP_EXECUTION_ID,
       se.STEP_NAME,
       sec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION_CONTEXT sec
JOIN BATCH_STEP_EXECUTION se
  ON se.STEP_EXECUTION_ID = sec.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY sec.STEP_EXECUTION_ID;
```

`SHORT_CONTEXT` is only a **partial representation**; depending on schema, serializer, and state length, full data may reside in another column. Never parse/edit this string with ad-hoc SQL to "patch a checkpoint"; use framework APIs or pre-designed recovery workflows.

### Reconciling Business Keys

```sql
SELECT s.payment_id
FROM payment_snapshot s
LEFT JOIN processed_payment p
  ON p.payment_id = s.payment_id
 AND p.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND p.payment_id IS NULL
ORDER BY s.payment_id;
```

If every snapshot item requires an output row, this query must return 0 rows after the job is `COMPLETED`. If valid filtering/skipping exists, include the exact business-contract predicates. **Never substitute `writeCount` for reconciling actual ID sets.**

### Metrics to Monitor

- JobInstanceId/JobExecutionId/StepExecutionId and restart statuses.
- Commit/rollback counts, read/write/skip/filter counts.
- Post-failure recovery time, replayed item counts, and duplicate rates blocked by unique constraints.
- Serialized ExecutionContext size and `JobRepository` update latency.
- CPU, heap/GC, JDBC pool, lock waits, and transaction durations.
- For partitioning: FAILED/COMPLETED partition counts, slowest partition, skew, and per-partition checkpoints.
- For remote models: in-flight requests, broker redeliveries, reply timeouts/late replies, and business row counts.

Too-frequent checkpoints or bloated metadata raise commit costs; too-sparse checkpoints increase replay work after failures. Tuning chunk size balances throughput, rollback cost, metadata I/O, and restart requirements.

## 14. Production Checklist

- [ ] Inputs are anchored with snapshots/watermarks/JobParameters stable across restarts.
- [ ] Stateful readers/writers implement `ItemStream` or use properly restartable implementations.
- [ ] `open/update/close` lifecycle is invoked by the framework; delegate streams are registered when not auto-detected.
- [ ] `Step` names, `ItemStream.name`, and context keys are stable and collision-free across restarts.
- [ ] Step context is used for checkpoints; job context is reserved for job-scoped data and inter-step handoffs.
- [ ] Context is compact, serializable, and free of live resources or uncontrolled secrets.
- [ ] `saveState` is chosen intentionally; if `false`, an alternative recovery mechanism is tested.
- [ ] Business sink uses transactions and idempotency suitable for re-read/reprocessed items.
- [ ] Identifying JobParameters stay unchanged when restarting the same JobInstance.
- [ ] Tests cover failures before commit, after multiple committed chunks, process crashes, restarts, and business key reconciliation.
- [ ] Tests cover input changes, reader renames, and serializer/version upgrades before deployment.
- [ ] If multi-threaded, never assume a linear cursor/checkpoint captures out-of-order chunk commits.
- [ ] If partitioned, partition mappings/bounds/worker names stay stable; workers read isolated contexts.
- [ ] If remote, manage in-flight/timeouts/late replies alongside sink transactions/idempotency.
- [ ] Runbooks inspect metadata, real process states, and rollback/restart paths without direct SQL edits on JobRepository.

## Self-Check Questions

**1. Are `StepExecutionContext` and `JobExecutionContext` the same object?** No. They have different scopes, lifecycles, and persistence timings.

**2. Does `ItemStream.update(context)` mean the business DB has already committed?** Not yet. It writes state into the context **before commit**; the checkpoint becomes durable only when the associated transaction/metadata persists successfully.

**3. If `saveState(false)` is set, can a job still restart?** Yes, if an **alternative design** (process indicator, idempotent writer, snapshot) accurately identifies unprocessed work. However, that reader no longer checkpoints its internal state.

**4. Does `@StepScope` make a reader safe in a multi-threaded chunk step?** Not automatically. The scope binds to `StepExecution`, which is not equivalent to giving each chunk thread its own reader.

**5. When should step context be promoted to job context?** When one step produces small data needed by a **subsequent step**, typically after step `COMPLETED` and per defined policy. Never use promotion as an atomic reducer across parallel branches.

**6. Why do we still need an idempotent writer if checkpointing is enabled?** Because retries/replays or out-of-transaction side effects can occur; checkpoints and business commits are not always atomic, especially in distributed models.

## References

- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html): JobInstance/JobExecution/StepExecution, StepExecutionContext, and JobExecutionContext.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close` lifecycle and pre-commit checkpointing.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): start limits, allowStartIfComplete, and restart policies.
- [Spring Batch 5.2 — Preventing State Persistence](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/process-indicator.html): `saveState(false)` and process indicators.
- [Spring Batch 5.2 — Common Batch Patterns](https://docs.spring.io/spring-batch/reference/5.2/common-patterns.html): passing data between steps with `ExecutionContextPromotionListener`.
- [Spring Batch 5.2 — The Delegate Pattern and Registering with the Step](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/delegate-pattern-registering.html): registering `ItemStream` delegates.
- [Spring Batch 5.2 — Database Readers and Writers](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/database.html): `JdbcPagingItemReader`, sort keys, and paging.
- [Spring Batch 5.2 API — ExecutionContext](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/ExecutionContext.html): key/value API, state mutation, and serialization.

**Key takeaway:** **`ExecutionContext` records how to resume, while transactions and idempotency determine whether results are correct**. In Spring Batch, `StepExecutionContext` and `ItemStream.update` form the foundation of chunk checkpointing; `JobExecutionContext` primarily supports passing data between steps. To restart safely under heavy workloads, keep input snapshots and names/keys stable, persist contexts at proper boundaries, protect business sinks against replay, and test both failures and restarts—especially when moving to multi-threaded, partitioned, or remote execution.
