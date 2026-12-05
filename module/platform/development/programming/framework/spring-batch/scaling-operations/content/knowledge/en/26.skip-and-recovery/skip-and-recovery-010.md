# Recovering Failed Partitions in Spring Batch: State, Checkpoints, and Idempotency

## Learning Objectives

In the **Skip and Recovery** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we must learn not only how to skip faulty items, but also how to **recover failed work when a job runs in parallel or distributed mode**. In *partitioning*, a manager splits a dataset across multiple worker `StepExecution` instances. If one worker fails while other workers have already committed successfully, restarting must handle this **uneven** completion state.

After this lesson, you will be able to:

- Distinguish **FAILED partition**, **skipped item**, **retried item**, **chunk rollback**, and **`JobInstance` restart**.
- Explain the roles of the manager `PartitionStep`, worker `StepExecution`, `Partitioner`, `PartitionHandler`, and `JobRepository`.
- Identify which partitions are normally skipped on rerun, which must rerun in a valid restart, and conditions that prevent the framework from automatically resuming.
- Design partition names, data ranges, and `ExecutionContext` that remain **stable across `JobExecution` runs**.
- Use snapshots, checkpoints, and idempotent writers to recover without missing or duplicating data.
- Build a Spring Batch 5.2.x local partitioning example, then identify what must be added for remote partitioning.
- Test a worker failing after committing several chunks, restarting the same `JobInstance`, reconciling outputs, and inspecting metadata.
- Operate safely during manager timeouts, lingering in-flight workers, ambiguous `STARTED` states, or repeatedly failing partitions.

> **Version:** Examples use Java 17+, Spring Batch **5.2.x**, Spring Framework 6.x, and PostgreSQL. Snippets describe a reference setup requiring imports, infrastructure beans, migrations, and test fixtures when assembled into a project. `ON CONFLICT` SQL uses PostgreSQL syntax. Do not mix 5.2 APIs with Spring Batch 6.x APIs without verifying breaking changes.

## 1. How Does a Failed Partition Differ from a Normal Step Failure?

A sequential chunk step has only one `StepExecution` processing input at a time. With partitioning, a manager step assigns multiple data ranges to worker steps:

```mermaid
flowchart TB
    J["JobInstance: settlementJob<br/>runKey=snapshot-2026-11-25-v1"] --> M["Manager: paymentManager"]
    M --> P0["paymentWorker:part-000<br/>[0, 10) — COMPLETED"]
    M --> P1["paymentWorker:part-001<br/>[10, 20) — COMPLETED"]
    M --> P2["paymentWorker:part-002<br/>[20, 30) — FAILED"]
    M --> P3["paymentWorker:part-003<br/>[30, 40) — COMPLETED"]
    P0 --> O[("Business sink")]
    P1 --> O
    P2 --> O
    P3 --> O
```

Intervals `[startId, endId)` are lower-bound inclusive and upper-bound exclusive. Each partition has a **unique and stable** name within a logical run, such as `part-000`. In local partitioning, workers run in the same JVM yet hold **separate `StepExecution` instances**; in remote partitioning, workers may run on other hosts while still needing corresponding metadata.

When `part-002` becomes `FAILED`, data from other partitions does **not** automatically roll back. One worker's transaction does not span all workers; chunks already committed by `part-000`, `part-001`, and `part-003` may remain in the target system.

**Recovery goal:** confirm completed partitions, resume or rerun only the failed work, and guarantee the **final set of business items is complete, duplicate-free, and on the right version**.

### Distinguishing Three Scopes

| Scope | Example | What Is It Used For? |
| --- | --- | --- |
| **`JobInstance`** | `settlementJob` + identifying `runKey/snapshotId` | Logical unit of work to complete across attempts |
| **Manager `StepExecution`** | `paymentManager` | Orchestrates partitions, awaits/collects results, aggregates status |
| **Worker `StepExecution`** | `paymentWorker:part-002` | Executes chunks on one data slice with its own counts and checkpoints |

**There is no separate `JobInstance` per partition** in a standard `PartitionStep` architecture. If an application launches an independent Job per shard, that is a different architecture requiring restart coordination at each shard's `JobInstance` level.

## 2. How Spring Batch Handles Partition Restart

In Spring Batch, `Partitioner` produces a `partitionName → ExecutionContext` map; `PartitionHandler` determines how worker `StepExecution` instances execute. The manager uses `JobRepository` to track worker history, statuses, and restartability.

Conceptual diagram:

```mermaid
sequenceDiagram
    participant O as JobLauncher / JobOperator
    participant JR as JobRepository
    participant M as Manager PartitionStep
    participant P as Partitioner / Splitter
    participant W as Worker Steps
    O->>JR: Launch JobExecution #1
    JR-->>M: Start manager StepExecution
    M->>P: Generate partition names and ExecutionContext
    P->>JR: Prepare worker StepExecutions
    M->>W: Dispatch partitions
    W-->>JR: Update status, context per chunk
    W-->>M: One partition FAILED, others COMPLETED
    M-->>JR: Manager/JobExecution FAILED
    Note over O,JR: Investigate and perform valid restart
    O->>JR: Create JobExecution #2 of same JobInstance
    JR-->>M: Resume manager step
    M->>P: Determine workers to rerun via metadata
    P->>JR: Create/restore appropriate StepExecutions
    M->>W: Rerun incomplete slices per policy
    W-->>JR: Persist new statuses
    M-->>JR: Manager/JobExecution COMPLETED
```

Implementation details depend on the splitter, partition handler, step name, and restart policy. **Do not describe recovery as always re-dispatching every partition** or merely checking an in-memory boolean flag.

### Partition Status Before Restart

| Prior Worker `BatchStatus` | Typical Handling | What Must Be Verified |
| --- | --- | --- |
| **`COMPLETED`** | Normally **not re-executed** when restarting the same `JobInstance`, under default policy | Partition names unchanged; real outputs committed |
| **`FAILED`** | May create a new `StepExecution`, restore context, and resume | Valid reader/checkpoint, unchanged input, idempotent writer |
| **`STOPPED`** | May be resumed if the `JobInstance` is eligible | Stop completed; no old worker still writing to DB |
| **`ABANDONED`** | Usually **skipped** per step restart semantics | Use only when the business accepts omitting it |
| **`UNKNOWN`** | Never automatically equate to `FAILED` | Must investigate metadata and side-effect consistency |
| **`STARTING/STARTED/STOPPING`** | Unsafe to blindly launch an overlapping execution | Check old workers, brokers, and in-flight transactions |

A `COMPLETED` worker skipped by the framework on restart **does not mean** all its data is guaranteed accurate: if it triggered off-transaction side effects or inputs changed, business reconciliation is still required.

**Prerequisite:** The `JobInstance` must be eligible for restart. A prior `FAILED`/`STOPPED` execution will not allow rerunning if the job is configured with `restartable(false)`, exceeded `startLimit`, has corrupted metadata, or the old run is actually still active.

## 3. Skip, Retry, Rollback, and Partition Restart Are Four Distinct Mechanisms

In the **Skip and Recovery** chapter, distinguish mechanisms at each layer:

| Mechanism | Layer Affected | Trigger | Expected Outcome |
| --- | --- | --- | --- |
| **Filter** | Processor item | `process(item)` returns `null` | Output not written; `filterCount` increments per framework semantics |
| **Skip** | Reader/processor/writer in fault-tolerant mode | Configured skippable exception within limit | Faulty item intentionally omitted; step can still reach `COMPLETED` |
| **Retry** | Transient error handling in step | Configured retryable exception | Re-attempts operation; may trigger rollback/replay |
| **Rollback** | Chunk transaction | Exception or rollback policy | DB writes in that transaction are reverted |
| **Restart** | `JobInstance`/`StepExecution` | Prior `JobExecution` `FAILED`/`STOPPED` and restartable | Creates new `JobExecution`; incomplete workers may rerun |
| **Broker redelivery** | Remote transport | Consumer crash, ack timeout, reconnect | Message redelivered; does not automatically create a `JobExecution` |

A `skipLimit(5)` on a **worker step** does not mean the partitioned job has a strict global skip cap of 5 items. Each worker has its own **`StepExecution` and execution policy**; understand configuration semantics and verify aggregated skips against business rules.

Fault-tolerance example:

```java
new StepBuilder("paymentWorker", jobRepository)
        .<Payment, NormalizedPayment>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidPaymentException.class)
        .skipLimit(2)
        .build();
```

`InvalidPaymentException` is an **application-defined** exception. `TransientDataAccessException` is from Spring DAO; pick specific exceptions matching your driver and business logic rather than retrying all `Exception` types. This snippet only extends **fault-tolerance policy**—it does not create a quarantine step or repair source data on its own.

### When Should an Item Be Skipped?

For example, 1 payment has an invalid currency, and business policy permits routing it to a quarantine table. The worker may skip per policy, provided it **persists durable evidence** of the skipped item and decides whether the job may be published. If that item must appear in output, skipping to reach `COMPLETED` hides data loss.

### When Must an Entire Partition Fail?

For example, prolonged DB disconnect, schema mismatch, or inability to identify the active snapshot. These are not isolated bad items: failing the worker to preserve state, investigating, and then restarting is far sounder than arbitrary skipping.

**Rule:** Skip is for faulty data **covered by a business policy**, retry is for **potentially recoverable transient faults**, and restart is for **incomplete units of work**. Never use any of the three to mask system errors.

## 4. Partition Identity Must Stay Stable Across Restarts

Spring Batch needs to distinguish accurately which partitions completed within the same `JobInstance`. That identity relies on **step/partition name**, not an arbitrary index in a regenerated list.

Example:

```text
paymentWorker:part-000 -> [0, 10)
paymentWorker:part-001 -> [10, 20)
paymentWorker:part-002 -> [20, 30)
paymentWorker:part-003 -> [30, 40)
```

If on restart you alter the algorithm and produce:

```text
paymentWorker:part-000 -> [0, 20)
paymentWorker:part-001 -> [20, 40)
```

then the prior `part-000 COMPLETED` status can be applied to a **different data range**, causing missing items. Changing `gridSize`, reordering ranges, or using a version-dependent hash introduces the same hazard.

### Never Bind Partition Names to Parameters That Change Across Attempts

**Avoid:**

```java
String name = "part-" + UUID.randomUUID();
String name = "part-" + System.currentTimeMillis();
String name = "part-" + jobExecutionId; // ID changes on restart.
```

**Prefer** a deterministic ID from the plan:

```java
String name = String.format(Locale.ROOT, "part-%03d", partitionNo);
```

`partitionNo` comes from a **frozen partition plan**. Identifying `JobInstance` parameters such as `runKey` and `snapshotId` must also stay constant; adding a timestamp or new `run.id` just to "make the job run again" creates a new `JobInstance` and discards old worker checkpoints.

### Partition Names Do Not Replace Business Data Protection

Even when the framework skips a `COMPLETED` partition, a distributed system may still have an old worker delivering late side effects. The writer still needs business keys / unique constraints and an explicit replay-handling policy.

## 5. Input Snapshots and Partition Boundaries

A partition can be described as:

```text
runKey       = settlement-2026-11-25-v1
snapshotId   = snapshot-2026-11-25-v1
partition    = part-002
startId      = 20       inclusive
endId        = 30       exclusive
```

The worker reads only:

```sql
SELECT payment_id, gross_amount
FROM payment_snapshot
WHERE snapshot_id = :snapshotId
  AND payment_id >= :startId
  AND payment_id < :endId
ORDER BY payment_id ASC;
```

With non-overlapping intervals, each input item belongs to at most one worker. Yet to prove **full snapshot coverage**, you must also verify intervals leave no gaps, the snapshot never mutates, and queries filter tenant/date/version accurately.

### Sample PostgreSQL SQL Schema

```sql
CREATE TABLE payment_snapshot (
    snapshot_id   varchar(100) NOT NULL,
    payment_id    bigint NOT NULL,
    gross_amount  numeric(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, payment_id)
);

CREATE TABLE payment_result (
    run_key      varchar(160) NOT NULL,
    payment_id   bigint NOT NULL,
    net_amount   numeric(18, 2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

The composite primary key on the source supports `snapshot_id` equality, range scans, and `ORDER BY payment_id`. The writer enforces unique key `(run_key,payment_id)` to prevent duplicate rows for the same item in a run.

Sample data has 40 payment IDs `0..39`, each with positive `gross_amount`. This snapshot is treated as **immutable for the life of the `JobInstance`**. If a live source continues executing `INSERT`/`UPDATE`/`DELETE` while the job runs, merely attaching a `snapshotId` label **does not create a physical snapshot**.

### Partition Plan Table

```sql
CREATE TABLE payment_partition_plan (
    run_key        varchar(160) NOT NULL,
    partition_no   integer NOT NULL,
    start_id       bigint NOT NULL,
    end_id         bigint NOT NULL,
    PRIMARY KEY (run_key, partition_no),
    CHECK (start_id < end_id)
);
```

Populated once per run:

```sql
INSERT INTO payment_partition_plan
    (run_key, partition_no, start_id, end_id)
VALUES
    ('settlement-2026-11-25-v1', 0,  0, 10),
    ('settlement-2026-11-25-v1', 1, 10, 20),
    ('settlement-2026-11-25-v1', 2, 20, 30),
    ('settlement-2026-11-25-v1', 3, 30, 40);
```

This table is an **application design**, not auto-created by Spring Batch. The per-row constraint checks only `start_id < end_id` and **does not guarantee ranges are non-overlapping or gap-free**; validate before launch and reconcile afterward.

### Checking Overlaps Between Ranges

```sql
WITH ordered AS (
    SELECT partition_no, start_id, end_id,
           LAG(end_id) OVER (ORDER BY start_id, partition_no) AS previous_end
    FROM payment_partition_plan
    WHERE run_key = :runKey
)
SELECT *
FROM ordered
WHERE previous_end IS NOT NULL
  AND start_id < previous_end;
```

The result must be **empty**. To check for gaps, change the comparison to `start_id > previous_end`; note that an ID-space gap is a business error only if snapshot input items actually fall inside that gap.

## 6. Java `Partitioner` Reading a Frozen Plan

### 6.1. `Partitioner` and `ExecutionContext`

```java
public record PaymentRange(int number, long startId, long endId) {}

public final class FrozenPlanPartitioner implements Partitioner {

    private final JdbcTemplate jdbc;
    private final String runKey;

    public FrozenPlanPartitioner(JdbcTemplate jdbc, String runKey) {
        this.jdbc = jdbc;
        this.runKey = runKey;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<PaymentRange> ranges = jdbc.query("""
                SELECT partition_no, start_id, end_id
                FROM payment_partition_plan
                WHERE run_key = ?
                ORDER BY partition_no
                """,
                (rs, rowNum) -> new PaymentRange(
                        rs.getInt("partition_no"),
                        rs.getLong("start_id"),
                        rs.getLong("end_id")),
                runKey);

        if (ranges.isEmpty()) {
            throw new IllegalStateException(
                    "Missing partition plan for runKey=" + runKey);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (PaymentRange range : ranges) {
            if (range.startId() >= range.endId()) {
                throw new IllegalStateException(
                        "Invalid bounds for partition " + range.number());
            }

            String name = String.format(
                    Locale.ROOT, "part-%03d", range.number());

            ExecutionContext ec = new ExecutionContext();
            ec.putLong("startId", range.startId());
            ec.putLong("endId", range.endId());

            if (result.put(name, ec) != null) {
                throw new IllegalStateException("Duplicate name " + name);
            }
        }

        return result;
    }
}
```

`gridSize` is not used here to **recompute** ranges, because the frozen plan is the source of truth for a `JobInstance`. `gridSize` still acts as a planning hint in other partitioners; with this plan-reading approach, the **actual partition count** is determined by the plan rows.

`Partitioner` only constructs contexts; it does not start business transactions or decide which partitions rerun. The framework splitter/handler combines these contexts with `JobRepository` history, worker names, and restart policy.

### 6.2. Late Binding `runKey` on the Manager

```java
@Bean("paymentPartitioner")
@StepScope
Partitioner paymentPartitioner(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['runKey']}") String runKey) {

    return new FrozenPlanPartitioner(jdbc, runKey);
}
```

Place this bean in a `@Configuration` class. `runKey` comes from locked `JobParameters`; never store `currentRunKey` in a mutable singleton shared across jobs.

**Scope:** `@StepScope` on the manager does not instantiate an independent partitioner per worker. Workers receive each partition's `ExecutionContext` rather than recomputing the plan.

## 7. Worker Reader/Writer Must Truly Support Restart

### 7.1. DTOs and Reader Bounded by Partition

```java
public record RawPayment(long paymentId, BigDecimal grossAmount) {}

public record NormalizedPayment(
        String runKey,
        long paymentId,
        BigDecimal netAmount) {}
```

`JdbcPagingItemReader` reads a worker's input:

```java
@Bean("partitionReader")
@StepScope
JdbcPagingItemReader<RawPayment> partitionReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    return new JdbcPagingItemReaderBuilder<RawPayment>()
            .name("partitionReader")
            .dataSource(dataSource)
            .selectClause("SELECT payment_id, gross_amount")
            .fromClause("FROM payment_snapshot")
            .whereClause("""
                    WHERE snapshot_id = :snapshotId
                      AND payment_id >= :startId
                      AND payment_id < :endId
                    """)
            .parameterValues(Map.of(
                    "snapshotId", snapshotId,
                    "startId", startId,
                    "endId", endId))
            .sortKeys(Map.of("payment_id", Order.ASCENDING))
            .pageSize(100)
            .rowMapper((rs, n) -> new RawPayment(
                    rs.getLong("payment_id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

**Correct for partitioning:** each worker `StepExecution` has its own `ExecutionContext`, and the `@StepScope` reader binds to that context. Even though readers share the name `partitionReader`, worker states stay isolated across distinct `StepExecution` instances.

- `payment_id` is a **unique sort key within the snapshot**, keeping paging stable.
- `pageSize(100)` is not `chunkSize`; tune after benchmarking.
- `saveState(true)` lets the reader persist checkpoints. Never switch it to `false` without an alternative recovery mechanism.
- Do not attach a `TaskExecutor` inside this worker chunk step unless the reader has been audited for thread safety.
- If bounds or snapshot data change between restarts, checkpoints read from the prior `StepExecution` may become invalid.

### 7.2. Stateless Processor and Idempotent Writer

```java
@Bean("paymentProcessor")
@StepScope
ItemProcessor<RawPayment, NormalizedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    BigDecimal factor = new BigDecimal("0.98");

    return p -> new NormalizedPayment(
            runKey,
            p.paymentId(),
            p.grossAmount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

In this example, `factor` is immutable and the processor holds no mutable counters/state. PostgreSQL writer:

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<NormalizedPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedPayment>()
            .dataSource(dataSource)
            .sql("""
                    INSERT INTO payment_result
                        (run_key, payment_id, net_amount)
                    VALUES (:runKey, :paymentId, :netAmount)
                    ON CONFLICT (run_key, payment_id) DO NOTHING
                    """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId())
                            .addValue("netAmount", item.netAmount()))
            .assertUpdates(false)
            .build();
}
```

`ON CONFLICT DO NOTHING` + unique key implements a **first write wins** policy, fitting the sample when input is immutable; `assertUpdates(false)` allows a re-written item to affect 0 rows without failing.

**Important limitation:** If the same `runKey/paymentId` appears with a different `netAmount`, `DO NOTHING` can **mask a mismatch**. Production should compare checksums/versions or reject unexpected conflicts with auditing and a separate reprocess workflow.

A unique constraint prevents **duplicate rows**; it does not by itself prove the reader covered all inputs, that a worker did not call an external API twice, or that only one message was sent to a broker.

## 8. Spring Batch 5.2 Local Partitioning Configuration

### 8.1. Worker Chunk Step

```java
@Bean("paymentWorker")
Step paymentWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("partitionReader")
        ItemStreamReader<RawPayment> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<RawPayment, NormalizedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<NormalizedPayment> writer) {

    return new StepBuilder("paymentWorker", jobRepository)
            .<RawPayment, NormalizedPayment>chunk(3, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`chunk(3)` is chosen to easily simulate a worker committing several items and then failing in a later chunk. In production, commit intervals are determined by CPU/I/O/transaction benchmarks.

### 8.2. `TaskExecutor` and Manager Step

```java
@Bean("partitionTaskExecutor")
ThreadPoolTaskExecutor partitionTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("partition-worker-");
    executor.initialize();
    return executor;
}

@Bean("paymentManager")
Step paymentManager(
        JobRepository jobRepository,
        @Qualifier("paymentWorker") Step worker,
        @Qualifier("paymentPartitioner") Partitioner partitioner,
        @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

    return new StepBuilder("paymentManager", jobRepository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}

@Bean("paymentJob")
Job paymentJob(
        JobRepository jobRepository,
        @Qualifier("paymentManager") Step manager) {

    return new JobBuilder("paymentJob", jobRepository)
            .start(manager)
            .build();
}
```

This is **local partitioning**: `TaskExecutorPartitionHandler` executes worker steps on a thread pool with no broker required. Dedicated worker `StepExecution` instances persist per-partition statuses and checkpoints.

**Do not confuse:**

- `gridSize(4)` is a partitioning hint, not a guarantee that exactly four threads are active at every moment.
- A `ThreadPoolTaskExecutor` on the **manager partition handler** differs from attaching a `taskExecutor` to a **worker chunk step**. Each worker here still processes one chunk at a time.
- `@StepScope` on a reader does not make it thread-safe if you attempt to run multiple chunks concurrently **within the same worker `StepExecution`**.
- DB connection sizing must account for workers, `JobRepository`, writers, and other concurrent jobs.

## 9. How Does a Failure and Restart Play Out?

With 40 input IDs `0..39` and ranges `[0,10)`, `[10,20)`, `[20,30)`, `[30,40)`:

1. Manager creates four worker `StepExecution` instances with stable names.
2. Each worker reads/writes chunks in its assigned range.
3. Simulate worker `part-002` committing chunk `[20,21,22]`, then the writer throwing an error **before writing** chunk `[23,24,25]`.
4. Worker `part-002` becomes `FAILED` and the manager/job normally becomes `FAILED` once coordination finishes per policy.
5. Workers that reached `COMPLETED` retain their committed output. Worker `part-002` may have partially committed.
6. After verifying all old workers have stopped, invoke restart for the **same `JobInstance`**.
7. The framework uses worker `StepExecution` history and partition names to avoid rerunning completed slices under default policy, resuming incomplete workers.
8. The failed reader restores its checkpoint prior to the failed chunk; the idempotent writer tolerates replayed items.
9. Run output reconciliation: expect all **40 business keys** and zero extra keys.

```mermaid
flowchart TD
    S["Execution #1"] --> A["part-000 COMPLETED"]
    S --> B["part-001 COMPLETED"]
    S --> C["part-002 FAILED after one committed chunk"]
    S --> D["part-003 COMPLETED"]
    C --> J["JobExecution #1 FAILED"]
    J --> R["Investigate, drain in-flight, restart same JobInstance"]
    R --> N["Execution #2"]
    N --> X["part-002 resumes from appropriate checkpoint"]
    A -. "Not arbitrarily reprocessed" .-> N
    B -. "Not arbitrarily reprocessed" .-> N
    D -. "Not arbitrarily reprocessed" .-> N
    X --> Q["Reconcile 40 committed keys"]
```

**Note on completion order:** When running 4 workers in parallel, you cannot assume `part-000`, `part-001`, and `part-003` always reach `COMPLETED` before the manager reacts to `part-002 FAILED`. Actual states depend on worker timing, executor scheduling, and the handler. If a test requires an exact set of states, coordinate execution with latches/barriers or a synchronous executor in the test.

### Why Not "Delete the FAILED Partition's Data and Rerun"?

If a worker committed the first chunk and failed on a later chunk, deleting all rows in that partition's range can destroy data while an old worker is still in flight. If downstream is reading outputs, deleting and rewriting also creates observable gaps. Safe recovery normally relies on **checkpoints + idempotent writers**, whereas delete-and-reprocess must be a separate workflow with locks, versioning, and explicit transactions/audits.

## 10. Per-Worker Checkpoints: Commit Points Are What Matter

`ItemStream` provides `open(ExecutionContext)`, `update(ExecutionContext)`, and `close()`. `JdbcPagingItemReader` stores its position for restart recovery; the framework persists `StepExecutionContext` at checkpoint/commit boundaries.

For `part-002` with `chunk(3)`:

| Point in Time | Input Read | Committed Data in Partition | Conceptual Durable Checkpoint |
| --- | --- | --- | --- |
| Start | None | None | Start of range 20 |
| First chunk succeeds | 20, 21, 22 | 20, 21, 22 | After 22 |
| Next chunk processing | 23, 24, 25 | Still only 20–22 | Still after 22 |
| Writer throws before commit | 23–25 may be read in memory | Still only 20–22 | Still after 22 |
| Restart | Reader restores persisted context | Keeps old output | Resumes at appropriate item |
| Complete | 20–29 | All 10 keys | End of range |

This table is a **simplified model**. Exact checkpoint keys for `JdbcPagingItemReader` depend on the version and how the reader handles pages; never manually edit context entries by an undocumented internal key name.

### Three Types of State to Distinguish

| State | Where Stored | Affected on Restart? |
| --- | --- | --- |
| **In-memory reader cursor** | Worker's reader object | Lost when worker/JVM dies; reconstructed |
| **Persisted `StepExecutionContext`** | `JobRepository` | Restorable into the corresponding new `StepExecution` |
| **Committed business output** | `payment_result` or target sink | Exists independently of worker status and must be reconciled |

If the writer and `JobRepository` participate in separate transactions/resources, or off-DB side effects exist, **never assume checkpoints and outputs commit atomically**. This is why idempotency remains mandatory.

## 11. When Workers Time Out or Die: Especially in Remote Partitioning

Local partitioning controls a thread pool within one JVM relatively directly. By contrast, **remote partitioning** dispatches `StepExecution` work to workers in other machines/processes via messaging. The manager receives requests/replies/statuses per transport and framework design.

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant Q as Broker
    participant W as Worker JVM
    participant D as Business DB
    participant JR as JobRepository
    M->>Q: Dispatch worker partition-002
    Q->>W: Deliver StepExecution
    W->>D: Chunk 1 COMMIT
    W->>JR: Save worker checkpoint/status
    W->>D: Begin chunk 2
    Note over W,Q: Connection lost or manager timeout
    M-->>M: Unsure whether worker is still running
    W->>D: May still COMMIT or roll back
    Note over M,JR: Do not launch overlapping restart until state is resolved
```

**Manager timeout does not mean the worker stopped.** If an operator restarts the job while the old worker is still writing the same `runKey/paymentId`, two attempts can process one item concurrently. Unique constraints prevent duplicate rows, yet do not automatically stop duplicate API side effects, lock contention, or wrong-version overwrites.

### Distributed Boundary Failure Matrix

| Incident | Visible Metadata | Possible Business Data State | Safe Recovery |
| --- | --- | --- | --- |
| Worker fails before chunk commit | Worker `FAILED` or missed reply | Failed chunk rolled back if transaction sound | Investigate and retry/restart per policy |
| Worker commits chunk then crashes before final status update | Status may under-report progress | Partial output already committed | Per-item dedupe, read persisted checkpoint, and reconcile |
| Manager crashes while workers still run | Manager `JobExecution` may remain `STARTED` | Workers keep writing | Drain/stop workers, confirm states before restart |
| Broker redelivers request | Possible two deliveries of same partition | Risk of repeated or overlapping execution | Correlation, consumer policy, idempotency, ownership fencing |
| Reply lost or delayed | Manager timeout/`FAILED` or unknown | Worker may be `COMPLETED` | Check `JobRepository` and sink, handle late replies |
| Worker status `UNKNOWN` | Cannot conclude commit succeeded | May or may not have committed | Quarantine/investigate; never force `FAILED` blindly |
| Worker `COMPLETED` yet downstream publish fails | Worker `COMPLETED`, Job `FAILED` | Output may already be ready | Restart publish step per policy; never blindly replay workers |

**Remote partitioning vs. remote chunking:**

- **Remote partitioning:** workers run **worker `StepExecution` instances**, typically sharing/accessing the corresponding `JobRepository` with their own checkpoints.
- **Remote chunking:** **the manager holds the reader** and sends `ChunkRequest` messages; workers process chunks/replies without a per-chunk `StepExecution` on the worker by default.

Do not use `MessageChannelPartitionHandler` as a drop-in replacement for a remote chunk manager writer; the two architectures have different recovery semantics.

## 12. `JobRepository`, `StepExecution` Status, and Restart Commands

A `JobInstance` is identified by **job name + identifying `JobParameters`**. Example:

```java
JobParameters params = new JobParametersBuilder()
        .addString("runKey", "settlement-2026-11-25-v1", true)
        .addString("snapshotId", "snapshot-2026-11-25-v1", true)
        .toJobParameters();
```

When a job is `FAILED` yet eligible for restart, relaunch with the **same identifying parameters**:

```java
JobExecution restartAttempt =
        jobLauncher.run(paymentJob, params);
```

Or use `JobOperator` with the **failed `JobExecution` ID**, not the `JobInstance` ID:

```java
Long nextExecutionId =
        jobOperator.restart(failedJobExecutionId);
```

Both must be invoked within proper framework lifecycle and preconditions. `restart(...)` targets the **existing `JobInstance`**, whereas `startNextInstance(...)` or adding a new identifying `run.id` can create a **new `JobInstance`**, ignoring `FAILED` worker checkpoints.

### State After a Process Crash

`JobRepository` may still show `STARTED` if the JVM was killed before updating status. Never manually run:

```sql
-- DO NOT "unlock" a job like this:
UPDATE BATCH_JOB_EXECUTION SET STATUS = 'FAILED'
WHERE JOB_EXECUTION_ID = :id;
```

Instead, verify managers/workers have stopped, check in-flight brokers and transactions, resolve metadata recovery via supported framework/operational APIs, and only then restart safely.

### `allowStartIfComplete` and `startLimit`

- `allowStartIfComplete(false)` (default) prevents rerunning `COMPLETED` worker steps during normal restarts. If `true`, a worker may be allowed to rerun per policy/flow; protect outputs accordingly.
- `startLimit(n)` caps how many times a step may be **started** within the same `JobInstance`; distinct from item/chunk-level `retryLimit(n)`.
- Never tweak these settings merely to hide a repeatedly failing partition without fixing the root cause.

Note when combining splitters/partition managers: manager and workers have separate `StepExecution` instances; evaluate policies on the right step and verify actual 5.2 behavior.

## 13. SQL for Investigating Failed Partitions

### 13.1. View All `JobExecution` Runs of the Same `JobInstance`

```sql
SELECT ji.JOB_INSTANCE_ID,
       ji.JOB_NAME,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.EXIT_CODE,
       je.START_TIME,
       je.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID;
```

In a valid restart, `JobExecution` attempts have **different IDs** yet share the same `JOB_INSTANCE_ID`. A new `JobExecution` does not automatically mean a new `JobInstance`.

### 13.2. List Worker `StepExecution` Records

```sql
SELECT se.JOB_EXECUTION_ID,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       se.EXIT_CODE,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.FILTER_COUNT,
       se.READ_SKIP_COUNT,
       se.PROCESS_SKIP_COUNT,
       se.WRITE_SKIP_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.START_TIME,
       se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'paymentWorker:%'
ORDER BY se.STEP_NAME, se.STEP_EXECUTION_ID;
```

`LIKE 'paymentWorker:%'` matches the partition worker naming pattern in this example. Step names vary by system—verify actual names before filtering in SQL.

**Never blindly sum `READ_COUNT`/`WRITE_COUNT` across all attempts to infer unique items.** Workers can re-read/re-write the same items after rollbacks/restarts; `ON CONFLICT DO NOTHING` can count items passed to the writer even when 0 rows are inserted.

### 13.3. Inspect Per-Worker Checkpoint State

```sql
SELECT se.JOB_EXECUTION_ID,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       ec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ec
  ON ec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME LIKE 'paymentWorker:%'
ORDER BY se.STEP_NAME;
```

`SHORT_CONTEXT` may be truncated and depends on serializer/schema; never parse and manually edit it to force checkpoints. Reader names, sort keys, and state versions must remain compatible across restarts.

### 13.4. Summarize Partition Statuses

```sql
SELECT se.STEP_NAME,
       se.STATUS,
       COUNT(*) AS executions
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'paymentWorker:%'
GROUP BY se.STEP_NAME, se.STATUS
ORDER BY se.STEP_NAME, se.STATUS;
```

This table shows **status history**, not the final status of each partition. To find the latest state, query the newest `StepExecution` **per partition name** using a window function or `JobExplorer`, distinguishing older from newer executions.

### 13.5. Find the Latest Failed Partitions

```sql
WITH ranked AS (
    SELECT se.STEP_NAME,
           se.STATUS,
           se.EXIT_CODE,
           se.STEP_EXECUTION_ID,
           se.JOB_EXECUTION_ID,
           ROW_NUMBER() OVER (
               PARTITION BY se.STEP_NAME
               ORDER BY se.STEP_EXECUTION_ID DESC
           ) AS rn
    FROM BATCH_STEP_EXECUTION se
    JOIN BATCH_JOB_EXECUTION je
      ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
      AND se.STEP_NAME LIKE 'paymentWorker:%'
)
SELECT STEP_NAME, STATUS, EXIT_CODE,
       STEP_EXECUTION_ID, JOB_EXECUTION_ID
FROM ranked
WHERE rn = 1
ORDER BY STEP_NAME;
```

`STEP_EXECUTION_ID` increases according to the repository's ID generator in typical setups; if your infrastructure has custom import/migration behavior, verify ordering via `JOB_EXECUTION_ID` and timestamps. Never conclude "the worker stopped" solely from a `FAILED` row when a remote process could still be writing.

## 14. Reconciling Business Output After Restart

`COMPLETED` status is an important operational requirement, yet **it does not self-prove** every payment has accurate output. With 40 source items and 40 expected outputs:

### 14.1. Missing Valid Inputs

```sql
SELECT s.payment_id
FROM payment_snapshot s
LEFT JOIN payment_result r
  ON r.payment_id = s.payment_id
 AND r.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND r.payment_id IS NULL
ORDER BY s.payment_id;
```

The result must be **0 rows** when all inputs are valid with no filters/skips. If valid skips occurred, the query must exclude items quarantined under business policy.

### 14.2. Outputs Not in the Snapshot

```sql
SELECT r.payment_id
FROM payment_result r
LEFT JOIN payment_snapshot s
  ON s.payment_id = r.payment_id
 AND s.snapshot_id = :snapshotId
WHERE r.run_key = :runKey
  AND s.payment_id IS NULL;
```

This result must also be empty under a simple business contract.

### 14.3. Counts by Partition Plan

```sql
SELECT p.partition_no,
       p.start_id,
       p.end_id,
       COUNT(r.payment_id) AS committed_items
FROM payment_partition_plan p
LEFT JOIN payment_result r
  ON r.run_key = p.run_key
 AND r.payment_id >= p.start_id
 AND r.payment_id < p.end_id
WHERE p.run_key = :runKey
GROUP BY p.partition_no, p.start_id, p.end_id
ORDER BY p.partition_no;
```

With sample data `0..39`, expect **10 rows** per partition after job completion. However, if ranges overlap, one output can be counted in multiple partitions. Therefore **validate a disjoint plan before trusting range counts**.

### 14.4. Counts Do Not Replace Value Reconciliation

If the writer receives the same ID with a different amount and `ON CONFLICT DO NOTHING` hides the mismatch, the row count still equals 40 while values are wrong. Add checksums/hashes or compare outputs by key and business transformation version.

Example recalculating net amount by a hypothetical formula and comparing:

```sql
SELECT s.payment_id,
       ROUND(s.gross_amount * 0.98, 2) AS expected_net,
       r.net_amount AS actual_net
FROM payment_snapshot s
JOIN payment_result r
  ON r.payment_id = s.payment_id
 AND r.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND r.net_amount <> ROUND(s.gross_amount * 0.98, 2);
```

**Warning:** Java `RoundingMode.HALF_EVEN` and PostgreSQL `round(numeric, 2)` can **differ on `.5` tie-breaking**. Hence the query above **only illustrates reconciliation structure**, and is not an exact oracle for every payment produced by the Java processor example. Production must enforce identical rounding rules on both sides or reconcile using a verified reference implementation.

## 15. Fault Injection Test: Partition Fails After One Chunk

A strong integration test must prove:

1. A worker fails **after committing one chunk**.
2. The first `JobExecution` becomes `FAILED`; outputs already committed by other workers are not deleted.
3. Restart uses the **same `JobInstance`** and context.
4. Partitions that previously reached `COMPLETED` are not arbitrarily reprocessed under default policy.
5. In the end, all **40 business keys** exist with zero duplicate rows.
6. In remote execution, no lingering old worker causes side effects after the test verifies completion.

### 15.1. Writer Decorator That Throws Once

In a test profile, wrap the real writer with a decorator:

```java
public final class FailOncePartitionWriter
        implements ItemWriter<NormalizedPayment> {

    private final ItemWriter<NormalizedPayment> delegate;
    private final AtomicBoolean failOnce;

    public FailOncePartitionWriter(
            ItemWriter<NormalizedPayment> delegate,
            AtomicBoolean failOnce) {
        this.delegate = delegate;
        this.failOnce = failOnce;
    }

    @Override
    public void write(Chunk<? extends NormalizedPayment> items)
            throws Exception {

        boolean containsPayment25 = items.getItems().stream()
                .anyMatch(item -> item.paymentId() == 25L);

        if (containsPayment25
                && failOnce.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected failure before writing payment 25");
        }

        delegate.write(items);
    }
}
```

With `chunk(3)`, partition `part-002` holds `20..29`; sequential execution without filtering commits `20,21,22` before chunk `23,24,25` throws. Other workers run concurrently, so **do not hard-code** their exact first-run statuses without deterministic scheduling control.

Create an `AtomicBoolean(true)` bean **in test scope only** spanning both launches; wire the decorator into `paymentWorker`. Merely declaring the class without wiring it into the Step **does not trigger fault injection**. Never deploy fault injectors to production.

### 15.2. Test Skeleton with Spring Batch Test

```java
@SpringBatchTest
@SpringBootTest(
    classes = PaymentBatchApplication.class,
    properties = {"spring.batch.job.enabled=false"})
class PartitionRestartIntegrationTest {

    @Autowired JobLauncherTestUtils jobLauncherTestUtils;
    @Autowired JobExplorer jobExplorer;
    @Autowired JdbcTemplate jdbcTemplate;

    private JobParameters params() {
        return new JobParametersBuilder()
                .addString("runKey", "settlement-2026-11-25-v1", true)
                .addString("snapshotId", "snapshot-2026-11-25-v1", true)
                .toJobParameters();
    }

    @Test
    void failedPartitionCanRecoverInSameJobInstance()
            throws Exception {

        // Pre-test fixture: 40 payment IDs 0..39; 4 fixed ranges;
        // fault injector enabled, clean test metadata DB.
        JobExecution first =
                jobLauncherTestUtils.launchJob(params());

        assertEquals(BatchStatus.FAILED, first.getStatus());

        // Do not wipe JobRepository, inputs, or committed outputs here.
        JobExecution resumed =
                jobLauncherTestUtils.launchJob(params());

        assertEquals(BatchStatus.COMPLETED, resumed.getStatus());
        assertEquals(first.getJobInstance().getInstanceId(),
                     resumed.getJobInstance().getInstanceId());
        assertNotEquals(first.getId(), resumed.getId());

        Long rows = jdbcTemplate.queryForObject("""
            SELECT COUNT(*) FROM payment_result WHERE run_key = ?
            """, Long.class, "settlement-2026-11-25-v1");

        assertEquals(40L, rows);
    }
}
```

**This skeleton is not immediately runnable**: it needs `PaymentBatchApplication`, a PostgreSQL/Testcontainers test datasource, Spring Batch metadata schema, bean factories, plan/fixture seeding, writer decorator, and test cleanup. `@SpringBatchTest` does not auto-generate 40 payments or wire the fault injector.

**Important:** If `@BeforeEach` clears `JobRepository` before *each launch* instead of before *each test*, the second launch creates a new `JobInstance` and the test does not prove restart. Preserve all metadata and outputs between the two attempts.

### 15.3. Checking Individual Worker Statuses

Use `JobExplorer` or SQL to inspect worker `StepExecution` history for the **same `JobInstance`**:

```java
JobInstance instance = resumed.getJobInstance();
List<JobExecution> attempts =
        jobExplorer.getJobExecutions(instance);

Set<String> partitionNames = attempts.stream()
        .flatMap(e -> e.getStepExecutions().stream())
        .map(StepExecution::getStepName)
        .filter(name -> name.startsWith("paymentWorker:"))
        .collect(Collectors.toSet());

assertEquals(
        Set.of(
                "paymentWorker:part-000",
                "paymentWorker:part-001",
                "paymentWorker:part-002",
                "paymentWorker:part-003"),
        partitionNames);
```

This asserts **stable worker naming**. To prove a `COMPLETED` partition did not rerun, check **how many times each worker `StepExecution` started by name/metadata or test writer invocation counts** and understand handler behavior. Do not infer non-rerun merely from all four names existing after restart.

### 15.4. Unit Testing the Partition Plan

```java
@Test
void rangesMustNotOverlap() {
    List<PaymentRange> ranges = List.of(
            new PaymentRange(0, 0, 10),
            new PaymentRange(1, 10, 20),
            new PaymentRange(2, 20, 30),
            new PaymentRange(3, 30, 40));

    for (int i = 0; i < ranges.size(); i++) {
        PaymentRange current = ranges.get(i);
        assertTrue(current.startId() < current.endId());

        if (i > 0) {
            PaymentRange previous = ranges.get(i - 1);
            assertEquals(previous.endId(), current.startId());
        }
    }
}
```

A unit test checks only the contiguous sample list; integration tests must verify the **actually loaded plan**, source `snapshot_id`, row counts per range, empty partitions, and out-of-range inputs.

### 15.5. Required Test Matrix

| Scenario | How to Trigger | What to Verify |
| --- | --- | --- |
| Happy path | 40 items, 4 partitions | Job `COMPLETED`, all 40 keys |
| Worker fails before chunk 1 commit | Throw in writer on first call | Zero writes from failed chunk committed |
| Worker fails after 1+ committed chunks | Throw before writing a later chunk | Prior outputs intact; worker resumes cleanly |
| Retry transient DB error | Bounded fault-tolerant retry | No duplicate keys; no infinite retries |
| Skip business-invalid item | Exception in skip policy | Quarantine/audit, per-worker and job skip totals |
| Restart with completed partitions | Fail one worker, keep others `COMPLETED` | Completed workers not replayed per default policy |
| Source snapshot modified | Alter input before restart in negative test | Invariant violation detected; no silent output drift |
| Partition mapping changed on restart | Intentionally change plan/name in negative test | Blocked/reported as error; never accepts wrong checkpoint |
| Remote worker crashes | Kill JVM mid-processing | Manager/worker recovery, zero duplicate side effects |
| Lost/late reply | Drop reply in transport | In-flight reconciled before restart |
| Manager crashes while workers run | Kill manager then observe workers | No overlapping execution launched for same business run |
| Poison message | Send persistently failing payload | Bounded retries, DLQ/quarantine, clear alerts |

## 16. Handling Repeatedly Failing Partitions

A partition that repeatedly stays `FAILED` is rarely solved by changing `run.id` to rerun the entire job. Diagnose accurately:

### Permanent Data Errors

For example, payment 25 has an invalid currency/amount and the processor always throws. Increasing retries just repeats the failure. Pick an approved policy:

- Fix the source and **create a new snapshot/version** if the old `JobInstance` input is no longer immutable.
- Skip/quarantine the item if business policy allows, with auditing.
- Mark the job non-compliant and block publishing incomplete results.
- For a new reprocess version, isolate the output `runKey` and preserve failure history.

### Transient Infrastructure Errors

Deadlocks, DB network timeouts, or unavailable brokers can recover with bounded retries, backoff, reduced concurrency, or restarting after infrastructure stabilizes. Measure lock waits, connection pool pending counts, p95/p99 chunk latency, and retry counts.

### Hotspots or Data Skew

One partition holds 90% of the data while others hold very little. It can time out and over-retry even when code is bug-free. Optimize queries/indexes, chunk sizes, concurrency caps, and build a balanced partition plan **for a new `JobInstance` or after a controlled migration**—never alter the mapping of a `JobInstance` awaiting restart.

### Serialization / Context Errors

A worker cannot read `ExecutionContext` due to schema, serializer, or DTO version changes. Never manually edit keys/values in context tables. Establish a version-compatibility strategy or an audited reprocess plan.

## 17. Monitoring Partitions, Throughput, and Bottlenecks

A useful dashboard does more than count total `COMPLETED` `JobExecution` runs. Monitor:

| Metric | Why Needed |
| --- | --- |
| Count of `COMPLETED`/`FAILED`/`STOPPED`/`STARTED` partitions per run | Track progress and incomplete slices |
| `readCount`, `writeCount`, `filterCount`, skip counts **per partition** | Distinguish business errors from infrastructure failures |
| `commitCount`, `rollbackCount`, retry/error counts | Detect workers repeating chunks excessively |
| Worker elapsed time p50/p95, slowest partition | Spot skew and hotspots |
| Reader DB query p95, writer/commit p95, lock waits | Pinpoint real bottlenecks |
| Active executor threads, queue depth, DB pool pending | Judge whether increasing concurrency helps |
| Remote broker in-flight, redeliveries, reply lag, DLQ | Assess orchestration reliability |
| Committed business keys per `runKey`/partition | Source of truth for results |
| Time from `FAILED` to restarted `COMPLETED` | Measure real recovery capability |

**Never treat `writeCount` as newly inserted rows:** an `ON CONFLICT DO NOTHING` writer may receive existing items and insert 0 rows. Metadata reflects framework semantics, whereas the business sink defines committed items.

### Benchmarking on Stable Snapshots and Outputs

Compare three setups:

| Approach | Workers | Expected Measurement | Risks |
| --- | ---: | --- | --- |
| Sequential chunk baseline | 1 | Correctness, baseline throughput | Single step processes entire input |
| Local partitioning | 4 | Higher throughput if DB/CPU has headroom | Skew, pool saturation, single worker failure |
| Remote partitioning | 4–N | Scales across processes/hosts; worker isolation | Broker/metadata/in-flight complexity |

Never assume more workers is always faster. If the database writer hits lock contention, adding workers can slow the job down and **increase rollback/restart rates**.

## 18. Production Runbook: Controlled Recovery

When the manager reports `FAILED` due to one or more workers:

1. **Identify the `JobInstance`** using job name + identifying `JobParameters`, `runKey`, and `snapshotId`. Never reflexively invent a new run ID.
2. **Lock new dispatches** for the same run key in the scheduler/work-order service if overlapping managers could launch.
3. **Read all `StepExecution` records** for manager and workers from `JobRepository`; record final statuses, errors, read/write/skip/commit counts, and checkpoints.
4. **Inspect real processes/workers:** for local, threads/executors; for remote, worker JVMs, broker requests/replies/DLQs, and in-flight transactions. A stale `STARTED` status does not prove whether a worker is alive or dead.
5. **Reconcile outputs** by business keys and bounds; never assume manager `FAILED` means zero data was written.
6. **Classify failures:** valid skippable data, transient retryable, permanent business error, partition plan skew, schema/serializer mismatch, or lost infrastructure connectivity.
7. **Fix the root cause**, ensuring the `JobInstance`'s input snapshot and partition plan were not altered outside control.
8. **Stop/drain old workers and resolve abnormal states** using verified procedures; never directly `UPDATE` metadata SQL to force a restart.
9. **Restart the same `JobInstance`** when the `JobExecution` is eligible, using `JobOperator`/`JobLauncher` with proper semantics. Observe which workers actually rerun.
10. **Final reconciliation:** all valid items present, zero out-of-snapshot items, zero payload mismatches, complete quarantine, and downstream published once per business contract.
11. **Record audit:** execution IDs, root cause, partition names, operator, replayed chunk counts, and recovery outcome.
12. **Tune before the next run:** adjust partition plans/indexes/worker concurrency based on measured data, not guesswork.

## 19. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Generating random partition names each run | Framework cannot link worker history | Fixed names from frozen plan |
| Changing grid size/range mapping on restart | Completed steps map to wrong slices | Freeze plan per `JobInstance` |
| Using `JobExecutionId` as business run key | ID changes on restart, duplicate writes | Stable identifying run key |
| Deleting all rows of a `FAILED` partition | May wipe valid committed outputs | Checkpoints + idempotent writer; separate reprocess if needed |
| Restarting manager while old worker runs | Overlapping writes, lock waits, duplicate side effects | Drain/ownership fencing and reconciliation |
| Using `skip(Exception.class)` | Hides DB/serialization failures as "data skips" | Skip only explicit business errors |
| Retrying permanently invalid items endlessly | Poison items cause retry storms | Cap retries, quarantine/DLQ |
| Treating manager `FAILED` as all workers `FAILED` | Loses track of completed work | Inspect each worker's status |
| Treating worker `COMPLETED` as guaranteed valid output | Misses external side effects and mismatches | Business reconciliation |
| Sharing reader state across workers | Races, skipped/duplicated data | `@StepScope` and isolated contexts |
| Adding `TaskExecutor` to stateful worker chunk step | Reader/checkpoint races | Scale at partition handler or audit thoroughly |
| Manually editing `BATCH_STEP_EXECUTION` on stuck `STARTED` | Risks two workers writing concurrently | Safe recovery runbook |
| Skipping unique keys on outputs | Retries/restarts create duplicate rows | Unique business key + idempotent writer |
| Skipping tests for lost replies and manager crashes | Happy path passes, production duplicates | Remote fault injection |
| Benchmarking rows/s without testing restart | Fast yet unrecoverable | Correctness + recovery before throughput |

## 20. Pre-Deployment Checklist

- [ ] Partition names are deterministic and stable across restarts of the same `JobInstance`.
- [ ] Partition plan/bounds are locked to a snapshot; validated non-overlapping and covering all inputs.
- [ ] Worker readers are late-bound via `StepExecutionContext`; no mutable cursor shared across workers.
- [ ] `ItemStream`/reader `saveState` and checkpoints behave soundly under chunk rollbacks/restarts.
- [ ] Writers enforce unique business keys and idempotency policies for retries/redeliveries.
- [ ] All business side effects outside DB transactions have idempotency keys/outboxes/compensation.
- [ ] Filter, skip, retry, rollback, restart, and broker redelivery are clearly separated.
- [ ] `skipLimit` and retry policies are intentionally configured per worker; skips have quarantine/auditing.
- [ ] `JobInstance` uses stable identifying `JobParameters`; no new `run.id` added merely to restart.
- [ ] Manager and worker `allowStartIfComplete` and `startLimit` are properly understood.
- [ ] Tests verify a `FAILED` worker alongside `COMPLETED` workers, and restart does not arbitrarily replay finished partitions.
- [ ] Tests verify failure **after a committed chunk** and before the next chunk; final reconciliation shows zero missing/duplicate items.
- [ ] Tests verify restart with an immutable snapshot and negative tests when the partition plan is altered.
- [ ] Remote workers have heartbeats/timeouts, correlation, DLQs, draining, and late-reply handling.
- [ ] Runbook exists for stale `STARTED`/`UNKNOWN` metadata when real processes died.
- [ ] Monitoring covers per-partition counts, statuses, skew, DB pools, queues/brokers, and time-to-recovery.
- [ ] Before publishing, results are verified by business keys and transformation version, not solely `BatchStatus.COMPLETED`.

## 21. Self-Check Questions

**1. When one worker becomes `FAILED`, do all outputs from `COMPLETED` partitions roll back?** Not by default. Each worker has its own transactions/chunks; committed writes may remain.

**2. Why must partition names stay stable?** Spring Batch uses worker step/partition names and `JobRepository` metadata to match slices across attempts. Changing names/mappings breaks restart correctness.

**3. Does `skipLimit(2)` on a worker cap skips at two items for the entire job?** Do not assume so. Each worker has its own `StepExecution`/fault-tolerance policy; aggregate and enforce business limits explicitly as required.

**4. After a worker crashes on the second chunk, does the reader start from the beginning of the partition or from a checkpoint?** If the reader implements `ItemStream`, state was persisted properly, and the `JobInstance` restart is valid, it can resume from the checkpoint. Never assume this if inputs or bounds changed.

**5. Is a `COMPLETED` worker rerun when the manager restarts?** Usually skipped under default policy if metadata/partition names match; special configurations can change this. Verify with real tests.

**6. Does a manager timeout mean the remote worker stopped?** No. The worker may still be reading/writing or may have committed before replying; inspect in-flight work and reconcile.

**7. Why is `ON CONFLICT DO NOTHING` insufficient to prove output correctness?** It prevents duplicate rows but can retain stale wrong results if a replay carries a different payload; use snapshot/versioning or checksum checks.

**8. Why shouldn't you create a new `run.id` to handle a failed partition?** Changing identifying `JobParameters` creates a new `JobInstance` and discards old worker history/checkpoints.

**9. Does using a `TaskExecutor` on the manager make a worker's reader thread-safe?** No. Partitioning gives each worker its own `StepExecution`/reader; if you additionally enable multi-threaded chunks inside a worker, you still must audit the reader/checkpoints.

**10. When should you choose reprocessing instead of restarting?** When input/rule versions change incompatibly with checkpoints, or when a `JobInstance` already completed yet intentionally needs recalculation; reprocessing needs its own identity/output version and reconciliation.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning models, manager/worker, and scaling approaches.
- [Spring Batch 5.2 — Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#partitioning): `Partitioner`, grid size, `StepExecution`, and restarts.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): statuses, `allowStartIfComplete`, `startLimit`, and checkpoints.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close` and `ExecutionContext`.
- [Spring Batch 5.2 — Fault Tolerance](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): retry policies and chunk retries.
- [Spring Batch 5.2 — Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html): skip policies and skip counts.
- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobInstance`/`JobExecution`/`StepExecution`/`ExecutionContext`.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and Job/Step testing.
- [Spring Batch 5.2 API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): contract for generating partition contexts.
- [Spring Batch 5.2 API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): executing worker steps locally.
- [Spring Batch 5.2 API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): splitting and restoring partition `StepExecution` instances.
- [Spring Batch 5.2 API — JdbcPagingItemReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/JdbcPagingItemReader.html): paging/sort keys and restartability.

**Key Takeaway:** **Recovering a failed partition does not mean rerunning the entire job from scratch or wiping already-written results.** Spring Batch can use **`JobRepository`, stable partition names, and `StepExecutionContext`** to recognize completed work and resume incomplete work. However, transactions/chunks, brokers, remote workers, and business sinks **do not automatically form a single job-wide atomic transaction**. Truly safe recovery requires freezing snapshots/partition plans, using idempotent writers, distinguishing skip/retry/restart, resolving in-flight workers, and reconciling all business keys after job completion.
