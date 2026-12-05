# Rollback and Retry Within the Same Partition in Spring Batch

A system importing 18 million transactions splits the work into 24 partitions to meet its batch window. Each worker reads its assigned slice, processes chunks of 200 records, and writes to PostgreSQL. On partition `range-0017`, a chunk containing a record hits a deadlock; Spring Batch retries. After several retries, this partition reports `FAILED` while the other 23 partitions have `COMPLETED`.

Three operational questions immediately arise: **Did the rollback delete all data for `range-0017` or only the failing chunk? Does retry re-run already-committed items? When restarting the `JobInstance`, will completed partitions run again?** Answering these incorrectly can lead operators to delete valid data, re-run the entire job, or create duplicate business effects.

This lesson **“Rollback and Retry Within the Same Partition”** belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large workloads via multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating within real resource limits. This lesson focuses on **the rollback boundary of a chunk inside a partition, the difference between immediate retry and checkpoint restart, and how to preserve results when multiple workers run concurrently**.

Examples target Spring Batch 5.2.x, Spring Framework 6.x, and Java 17+, with PostgreSQL for illustrative SQL. Snippets may require project infrastructure beans and Spring Boot configuration; where pseudocode is used, it is marked explicitly. There is no rule that Spring Batch automatically provides exactly-once semantics across every resource.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **item**, **chunk**, **transaction**, **partition**, **worker `StepExecution`**, **`JobExecution`**, and **`JobInstance`**.
2. Explain why rollback typically undoes only **uncommitted updates in the current chunk transaction** rather than deleting previously committed chunks.
3. Understand how retrying a transient error **within an active `StepExecution`** differs from restarting a partition **in a subsequent `JobExecution`**.
4. Configure `FaultTolerantStepBuilder` with `retry`, `retryLimit`, `skip`, `skipLimit`, and bounded backoff.
5. Classify which errors should be retried, skipped, or failed rather than retried infinitely.
6. Keep `Partitioner`, `ExecutionContext`, and reader checkpoints stable so failed partitions recover without re-running `COMPLETED` partitions by default.
7. Design JDBC writers that are idempotent under crash/rollback replay and identify external out-of-transaction side effects.
8. Analyze remote partitioning, message redelivery, and stale-worker scenarios.
9. Perform fault-injection tests before commit, after commit, on lost responses, and on lost `JobRepository` metadata.
10. Measure retries/rollbacks, committed throughput, DB locks, and SLAs to choose appropriate resource limits.

## 2. Boundary Map: Rollback Belongs to the Transaction, Not the Partition

A partitioned step creates one **manager `StepExecution`** and multiple **worker `StepExecution`s**. Each worker typically processes a sequence of chunks, and each chunk has its own transaction.

~~~mermaid
flowchart TD
    J["JobInstance: import(snapshot=v42)"] --> M["Manager PartitionStep"]
    M --> P0["worker:range-0000"]
    M --> P1["worker:range-0001"]
    M --> P2["worker:range-0002"]
    P1 --> C1["Chunk #1 → COMMIT"]
    P1 --> C2["Chunk #2 → COMMIT"]
    P1 --> C3["Chunk #3 → ROLLBACK"]
    C3 --> RT["Retry per fault tolerance policy"]
    RT --> OK{"Retry succeeded?"}
    OK -->|Yes| C4["Commit chunk and continue"]
    OK -->|No| F["Worker StepExecution FAILED"]
~~~

**There is no single JDBC transaction spanning an entire partition** in a standard chunk-oriented step configuration. If a partition committed 50 chunks and the 51st chunk rolls back, the first 50 chunks **remain in the database**. The framework does not roll back 50 already-committed chunks simply because the partition's final status is `FAILED`.

### 2.1. Five State Layers You Must Not Confuse

| Layer | Example | What to understand |
| --- | --- | --- |
| Item | `event_id=10057` | Can be reprocessed on chunk rollback or restart |
| Chunk | 200 items/processing cycle | Typically one transaction/commit boundary; fault tolerance can replay multiple times |
| Worker partition | `worker:range-0017` | One `StepExecution` with its own context, counters, checkpoint, and status |
| Manager step | `importManager` | Coordinates splitting, handlers, and aggregating worker results |
| Job | `importJob(snapshot=v42)` | One `JobInstance` can have multiple `JobExecution`s across restarts |

**Rollback** belongs to the resource transaction scope. **Retry** is the decision to re-attempt an operation or item/chunk after a recoverable failure. **Restart** starts a new `JobExecution` on **the same `JobInstance`**, using history in `JobRepository` and checkpoints.

### 2.2. A Short Sentence to Prevent Confusion

> *“Rollback does not mean undoing all committed chunks; retry does not mean creating a new `JobExecution`; restart does not mean creating a new `JobInstance`.”*

These are three actions at three distinct boundaries. They can occur sequentially during an incident, yet they do not substitute for one another.

## 3. The Chunk Processing Cycle and Where the Transaction Sits

Example worker step:

~~~java
@Bean
public Step eventWorkerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<SourceEvent> reader,
        ItemProcessor<SourceEvent, SourceEvent> processor,
        ItemWriter<SourceEvent> writer) {

    return new StepBuilder("eventWorker", repository)
            .<SourceEvent, SourceEvent>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

In a standard chunk-oriented step, each chunk cycle executes under a transaction coordinated by the Step's `PlatformTransactionManager`. The framework coordinates `ItemStream`, `ExecutionContext`, and metadata before commit according to `TaskletStep` mechanics.

~~~mermaid
sequenceDiagram
    participant S as Worker Step
    participant T as Transaction Manager
    participant R as ItemReader / Processor
    participant W as ItemWriter
    participant D as Business Database
    participant J as JobRepository
    S->>T: BEGIN chunk transaction
    loop Read and process up to chunk size
        S->>R: read() / process()
    end
    S->>W: write(Chunk)
    W->>D: INSERT / UPDATE
    S->>J: Update ExecutionContext / StepExecution
    S->>T: COMMIT
    Note over S,D: If write/commit fails, roll back uncommitted work
~~~

This diagram shows the **common logical flow**; it does not promise exact ordering of every callback or atomicity across two datasources. If `JobRepository` and the business DB use **two different local transaction managers**, checkpoints and business writes do not automatically commit as one transaction.

### 3.1. Illustration with 1,250 Records

Assume a partition reads 1,250 records in ascending ID order, `chunk(100)`, and writes to one transactional JDBC datasource.

| Chunk | Expected IDs | First pass | Outcome |
| --- | --- | --- | --- |
| 1–10 | 1–1,000 | `COMMIT` | 1,000 records durably persisted |
| 11 | 1,001–1,100 | `ROLLBACK` due to deadlock | Chunk 11 changes uncommitted |
| 11 retry | Same unfinished work | `COMMIT` if retry succeeds | Writes chunk, continues |
| 12–13 | 1,101–1,250 | `COMMIT` if error-free | Partition finishes |

If chunk 11 retries ultimately fail, the partition may end `FAILED` even though records 1–1,000 **already committed**. On a safe restart, the reader uses checkpoints from committed chunks and resumes the remainder. Exactly which IDs are re-read depends on reader implementation, snapshot, checkpoint, transaction boundary, and replay—never infer it mechanically from `readCount`.

### 3.2. Distinguish the Transaction Manager from the DataSource

Rollback protects only SQL/side effects that actually participate in the transaction of the `transactionManager` passed to the worker Step. If the writer uses datasource B while the chunk manager governs datasource A, writes on B may auto-commit or run in another transaction. In that case, “Spring Batch rolled back the chunk” **does not mean B's output rolled back**.

For JDBC, ensure reader/writer/`JdbcTemplate` and manager use the right resource factory. For JPA, pick `JpaTransactionManager` for the matching `EntityManagerFactory`. If `JobRepository` uses a separate datasource, test the failure window between checkpoint and business commit.

## 4. Retry **Within the Running Partition** vs. Restarting a Partition After Failure

Spring Batch provides two recovery layers.

### 4.1. Retry Inside a `StepExecution`

A running worker partition encounters an exception classified as retryable. A fault-tolerant chunk step can re-attempt the operation/item per policy **without creating a new `JobExecution`**. Retry state, attempt count, and reprocessing details depend on the failing phase (read/process/write), retry policy, and rollback behavior.

~~~text
JobExecution #510
  worker:range-0017
    chunk X -> attempt 1 -> transient DB error -> rollback
            -> next attempt -> success -> COMMIT
    worker remains RUNNING / finishes normally
~~~

Benefit: short-lived errors like deadlocks, lock timeouts, or brief network glitches can be resolved within the same execution.

### 4.2. Restarting the Partition's `StepExecution` in a New `JobExecution`

When retries hit the limit or an exception is non-retryable, the worker ends `FAILED`. The manager may fail and the `JobExecution` does not complete. After operations verifies sources/side effects, you can **restart the same `JobInstance`** so the framework inspects partition metadata.

~~~text
JobInstance: import(snapshot=v42)

JobExecution #510
    worker:range-0000  COMPLETED
    worker:range-0001  COMPLETED
    worker:range-0017  FAILED
    worker:range-0023  COMPLETED
    manager            FAILED
    job                FAILED

JobExecution #511 (restart same JobInstance)
    worker:range-0017  recovered from prior ExecutionContext
    previously COMPLETED partitions do not rerun by default
    manager/job COMPLETED if recovery succeeds
~~~

Post-restart `StepExecution`s receive **new identities/IDs and execution history**, while retaining logical partition names and saved contexts for matching. `SimpleStepExecutionSplitter` decides which partitions to execute based on `JobRepository` state and restart configuration.

### 4.3. Does the Retry Budget Carry Over Across Two `JobExecution`s?

**Never treat an in-memory retry count as a global durable counter.** A retry policy in a worker `StepExecution` typically tracks attempts for the current execution; when a new `StepExecution` is created on restart, the retry context may start fresh. If a poison record consistently throws a transient exception, the job can keep wasting work across restarts even though each run has `retryLimit(3)`.

Production requires **a durable attempt limit per business key/partition** if lifecycle-wide caps are required, along with failure classification and quarantine/manual review instead of endless restarts.

### 4.4. Comparison Table

| Property | Immediate retry in worker | Restart same `JobInstance` |
| --- | --- | --- |
| Trigger | Retryable exception in read/process/write | Failed/stopped `JobExecution`/`StepExecution` eligible for restart |
| Scope | Operation/item/chunk per retry policy | Unfinished worker partitions per repository |
| New `JobExecution`? | No | Yes |
| Checkpoints used | Internal rollback/retry state + `ItemStream` | Reads persisted context from prior run |
| Other `COMPLETED` partitions | Continue working independently | Do not re-run by default |
| When input source mutates | Risk of reading different data | Severe risk for restarts/cursors |
| External side effects | Needs idempotency | Still needs idempotency |
| Retry budget | Usually local per policy/run | Needs durable policy if capping across executions |

## 5. Which Errors to Retry, Skip, or Fail

No single classification fits every job. Policies must be based on **recoverability and business impact**, not exception names alone.

| Error | Starting policy | Rationale |
| --- | --- | --- |
| Database deadlock / brief lock contention | Bounded retry with backoff/jitter | Likely succeeds once contention clears |
| Network timeout reading versioned data | Bounded retry if call has deadline | Likely transient |
| HTTP 429/503 | Retry after `Retry-After`/backoff if quota allows | Avoids retry storms |
| Unique constraint on replaying same business key/version | Handle idempotently in writer or classify valid duplicate | Should not turn normal replay into failure |
| Missing mandatory field on unfixable record | Skip/quarantine if policy allows; otherwise fail | Retrying does not alter the record |
| SQL syntax error/schema mismatch | Fail fast | Needs code/migration fix; retries do not help |
| Invalid authentication/authorization | Fail and alert ops | Usually configuration/policy issue |
| Snapshot data checksum changed | Fail closed | Continuing restart may corrupt outputs |
| Disk full, prolonged DB outage | Bounded retry then fail to allow infra recovery | Infinite retries add pressure |
| POST charge/email already executed before lost response | Never retry blindly; use idempotency key/status check | External system outside DB TX may have succeeded |
| Consistent business rule violation | Fail or audited skip | Not transient |

**Skip does not mean “ignore harmlessly”.** For financial/reconciliation data, dropping a record can violate invariants and must fail the entire job. If skipping is allowed, enforce limits, audit logging, and clear downstream reconciliation.

## 6. Configuring Retry/Skip with `FaultTolerantStepBuilder`

Example designed for transient DB errors and one class of business records routable to quarantine:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step importWorkerStep(
        JobRepository repository,
        @Qualifier("businessTxManager") PlatformTransactionManager tx,
        ItemReader<ImportEvent> reader,
        ItemWriter<ImportEvent> writer) {

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(200L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2_000L);

    return new StepBuilder("importWorker", repository)
            .<ImportEvent, ImportEvent>chunk(200, tx)
            .reader(reader)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .skip(RecoverableRecordException.class)
            .skipLimit(10)
            .build();
}
~~~

`ImportEvent` and `RecoverableRecordException` are application-defined types; add `@Bean`, `@Qualifier` imports, and Batch infrastructure. If business policy forbids dropping records, **omit all `skip(...)`/`skipLimit(...)`** and fail on data errors.

### 6.1. Critical Details About `retryLimit`

- `retryLimit(3)` configures the attempt limit per the builder's retry policy. Do not claim this always equals exactly three **re-invocations** after failure across every phase; verify semantics for Spring Batch 5.2 and via integration tests.
- Retry belongs to the Step; it does not retry completed `StepExecution`s/partitions.
- Exception breadth matters: `TransientDataAccessException` is an **exception hierarchy** covering many cases; narrow it in production to failure modes proven safe.
- Exponential backoff reduces simultaneous worker retries, yet cannot cure a persistently overloaded DB.
- `skipLimit(10)` applies to the **worker step** in the example; with 24 partitions, do not assume a job-wide skip cap of 10 when each worker has its own `StepExecution`.
- `RetryListener`/`SkipListener` can log metrics/audits, but understand callback timing vs. commits so side effects are never doubled.

### 6.2. Retries in Read, Process, and Write Are Not Identical

| Failure phase | Typical consequence | What to verify |
| --- | --- | --- |
| Transient `read()` error | Reader may be re-invoked per retry policy | Is reader state/cursor still valid? |
| Retryable `process(item)` error | Item may be reprocessed | Is the processor stateless/idempotent? |
| `write(Chunk)` error | Chunk transaction usually rolls back; writer may be re-invoked | Were there out-of-transaction side effects before error? |
| Commit/connection lost with unknown outcome | Unsure whether server committed | Business idempotency keys and reconciliation |
| Skip after retry exhaustion | May skip item per policy and continue | Auditing, skip counts, no violated business obligations |

On writer errors, the framework may **replay the chunk and scan items individually to isolate the failing item** along the recovery/skip path. Never assume `process()` or `write()` runs only once per item. With stateful `ItemStream` readers, test checkpoints and ordering on realistic data.

### 6.3. Be Careful with `noRollback()`

Spring Batch lets you classify exceptions that **do not require rollback** in certain cases, yet abusing `noRollback(...)` for writer failures can cause partial writes and inconsistency. Spring Batch documentation emphasizes that rollback is normally needed when a writer fails; alter this policy only after proving reader/writer/transaction semantics with thorough recovery tests.

**Never use `noRollback` to mask a deadlock**: once the database has aborted the transaction, the Step must re-run in a new transaction rather than “keeping the commit” of a failed transaction.

## 7. What Does Rollback Actually Do in a Worker Transaction?

A JDBC transaction wrapping a chunk can contain multiple SQL statements. If a writer executes:

~~~sql
BEGIN;

INSERT INTO normalized_event(event_id, source_version, amount)
VALUES (1001, 1, 20.00);

INSERT INTO normalized_event(event_id, source_version, amount)
VALUES (1002, 1, 30.00);

-- Then deadlock/constraint error occurs (before COMMIT)

ROLLBACK;
~~~

If both inserts **actually participate in the same JDBC transaction**, rollback removes both updates in the chunk. However:

- Previously committed chunks are not undone.
- An already-sent email/HTTP request does not roll back with the SQL.
- SQL on a different datasource may have committed independently.
- Successful file appends/object uploads do not automatically revert.
- Kafka/Rabbit publishes/ACKs have their own transactions/confirms.
- `JobRepository` metadata updates using another DB can have an independent commit timeline.

### 7.1. Transactions and Business Effects Are Two Different Scopes

~~~mermaid
flowchart LR
    B["Chunk TX in worker"] --> D[("Business JDBC DB")]
    B --> J["JobRepository metadata"]
    B --> API["HTTP / Broker / File"]
    D --> R["Rolls back if in same DB TX"]
    J --> Q["Atomic only if configured in same transaction"]
    API --> N["Does not automatically roll back with JDBC"]
~~~

In every example, **the Step's transaction manager must match the writer's resource**. One `PlatformTransactionManager` cannot roll back “everything Java code touches”.

### 7.2. Never Hold a Transaction Across a Network Call

Suppose a chunk processes 200 items, each calling an API taking 100 ms sequentially. Waiting alone takes roughly 20 seconds per chunk. With 16 workers, transactions hold connections/locks long enough to spike `Hikari pending` and DB deadlocks, thereby causing **even more retries**.

Split network enrichment into a step outside any outer DB transaction (durable claim → API call → persist response), then let Spring Batch process the immutable snapshot in short chunk transactions. For side-effecting APIs, use stable idempotency keys and outbox/inbox.

## 8. Why Doesn't Failure in One Partition Roll Back Other Partitions?

In a standard partitioned step, each worker has its own `StepExecution`. Worker A rolling back a chunk does not directly roll back transactions already committed by worker B.

~~~text
Manager Step: importManager
  Worker P0: chunk #1 COMMITTED, chunk #2 COMMITTED → COMPLETED
  Worker P1: chunk #1 COMMITTED, chunk #2 FAILED    → FAILED
  Worker P2: chunk #1 COMMITTED, chunk #2 COMMITTED → COMPLETED

=> No global transaction combining P0+P1+P2.
=> P0/P2 outputs still remain when manager/job fails.
~~~

The manager can report `FAILED` when one worker is `FAILED`, yet aggregate status **creates no backward-in-time JDBC rollback** for completed partitions.

### 8.1. Partition Keys and `ExecutionContext`

~~~text
worker:range-0000
  snapshotId = v42
  minInclusive = 1
  maxExclusive = 100001

worker:range-0001
  snapshotId = v42
  minInclusive = 100001
  maxExclusive = 200001
~~~

The framework persists these contexts in `JobRepository` and matches partition names on restart. Logical ranges must be **non-overlapping and immutable**. A retry failure on P1 must not expand P1 into a wider range and re-run on the same `JobInstance`.

### 8.2. `PartitionNameProvider` on Restart

If a `Partitioner` implements `PartitionNameProvider`, `getPartitionNames(gridSize)` lets the splitter obtain **the partition names from the prior plan** without recomputing the full context map. The interface does not filter for only `FAILED` partitions; the splitter uses repository status to do that.

**The name set must match the original partitioning run.** Never generate fresh UUIDs, alter partition counts based on pod count at restart, or use a “latest” file list instead of the original snapshot.

## 9. Foundation for the Example: Immutable Snapshot and Idempotent Output

Example immutable source snapshot and PostgreSQL output table:

~~~sql
CREATE TABLE event_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, event_id)
);

CREATE TABLE normalized_event (
    event_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL
);
~~~

Contract:

- Every worker reads **the same locked `snapshot_id`**, never reading a live source table mutating during retries/restarts.
- `event_id` is the unique business identifier in this example; if multi-tenant, the key must include `tenant_id`.
- `source_version` increases monotonically per confirmed business semantics.
- Partition by half-open ID range `[minInclusive,maxExclusive)`.
- Writer creates no duplicates for the same `event_id/source_version`; older versions never overwrite newer ones.

### 9.1. Why Does an Immutable Snapshot Matter?

A cursor reader may checkpoint by item count read. If source rows are inserted/deleted between two `JobExecution`s, the same checkpoint offset can point to different records. Ranges remain numerically disjoint, yet restarts can **skip or re-read** items.

A physical snapshot, versioned file manifest, or database CDC/cutoff with explicit semantics is a prerequisite. Simply adding `WHERE updated_at <= cutoff` is insufficient if rows can be altered/backdated past the cutoff.

### 9.2. Replay-Safe SQL Writer

~~~sql
INSERT INTO normalized_event(event_id, source_version, amount)
VALUES (:eventId, :sourceVersion, :amount)
ON CONFLICT (event_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE normalized_event.source_version < EXCLUDED.source_version;
~~~

If the same ID/version is replayed, the statement may affect **0 rows**; that is valid behavior when data already exists. If payloads differ at the same version, **detect the conflict** and fail/quarantine rather than assuming `ON CONFLICT` verifies identical data.

## 10. Example Partition Reader and Checkpoint

Workers can use a `@StepScope` `JdbcCursorItemReader` to read each partition's fixed range:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record ImportEvent(
        long eventId, long sourceVersion, java.math.BigDecimal amount) {}

@Bean
@StepScope
public JdbcCursorItemReader<ImportEvent> eventReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['minInclusive']}") Long minInclusive,
        @Value("#{stepExecutionContext['maxExclusive']}") Long maxExclusive) {

    return new JdbcCursorItemReaderBuilder<ImportEvent>()
            .name("eventReader")
            .dataSource(dataSource)
            .sql("""
                SELECT event_id, source_version, amount
                FROM event_snapshot
                WHERE snapshot_id = ?
                  AND event_id >= ?
                  AND event_id < ?
                ORDER BY event_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotId);
                ps.setLong(2, minInclusive);
                ps.setLong(3, maxExclusive);
            })
            .rowMapper((rs, rowNum) -> new ImportEvent(
                    rs.getLong("event_id"),
                    rs.getLong("source_version"),
                    rs.getBigDecimal("amount")))
            .fetchSize(500)
            .saveState(true)
            .build();
}
~~~

`ImportEvent` is an illustrative Java 17 record; the block combines record declaration and bean method to explain configuration, not as a standalone compilable Java file. The reader bean is instantiated per **worker `StepExecution`** via `@StepScope`.

Specifically:

- `minInclusive` and `maxExclusive` ensure one partition never reads into another slice.
- `ORDER BY event_id` and a unique source key guarantee deterministic ordering for reader restarts.
- `saveState(true)` lets `ItemStream` persist state, provided Spring Batch manages its lifecycle properly.
- `snapshotId` must be an identifying context of the `JobInstance`, and the snapshot must be genuinely immutable.
- `JdbcCursorItemReader` owns its own cursor/connection resource; avoid sharing the same reader across multiple chunk threads in a **multi-threaded step**.
- With local partitioning, separate worker `StepExecution`s help isolate state; mutable singleton processors/writers still require thread safety.

### 10.1. Reader Rollback Behavior Differs from Queue Readers

JDBC cursors, file readers, and transactional queue readers have different semantics on transaction rollback. A queue reader may return messages to the broker/session for redelivery; a file reader typically relies on checkpoints/internal state control; a JDBC cursor reader may use its own connection/cursor.

Never assume SQL rollback always **rewinds** every reader identically. Test mid-chunk failures, rollbacks, retries, and restarts with the **real reader implementation**, source, and driver.

## 11. Writer Using the Same Business Transaction and Keeping Replays Idempotent

Example `JdbcBatchItemWriter` executing upserts inside the chunk transaction:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<ImportEvent> eventWriter(
        DataSource businessDataSource) {

    return new JdbcBatchItemWriterBuilder<ImportEvent>()
            .dataSource(businessDataSource)
            .sql("""
                INSERT INTO normalized_event(event_id, source_version, amount)
                VALUES (:eventId, :sourceVersion, :amount)
                ON CONFLICT (event_id)
                DO UPDATE SET
                    source_version = EXCLUDED.source_version,
                    amount = EXCLUDED.amount
                WHERE normalized_event.source_version
                      < EXCLUDED.source_version
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                        .addValue("eventId", item.eventId())
                        .addValue("sourceVersion", item.sourceVersion())
                        .addValue("amount", item.amount()))
            .assertUpdates(false)
            .build();
}
~~~

**Why `assertUpdates(false)`?** A conditional idempotent upsert can update 0 rows when the same or older version is already stored. If the writer defaults to requiring every item to affect at least one row, a valid replay can fail unnecessarily.

More importantly:

- The writer uses **the exact `DataSource`** managed by the Step's `businessTxManager`.
- If a worker crashes after DB commit yet before metadata is confirmed, replaying the same business key/version neither increases row counts nor overwrites newer data.
- If the writer also calls external APIs/queues outside the JDBC transaction, upserts do not protect external side effects.
- If business logic requires “crediting funds” or “deducting inventory”, never merely upsert a result and assume additions/subtractions are idempotent. You need a ledger/unique event ID or purposefully designed conditional updates.
- If the writer contends with online traffic, check lock ordering, isolation, and version conflicts.


## 12. Manager Step and Partition Plan Must Stay Stable

To retry/restart **the same partition** accurately, preserve each partition's identity and bounds across runs. A `Partitioner` can read the locked range list from a manifest instead of recomputing from current `MAX(id)`.

~~~java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.PartitionNameProvider;
import org.springframework.batch.item.ExecutionContext;

record RangeSpec(
        String key, long minInclusive, long maxExclusive) {}

interface RangePlanStore {
    // Reads the immutable manifest for this JobInstance snapshot.
    List<RangeSpec> rangesFor(String snapshotId);
    List<String> partitionNamesFor(String snapshotId);
}

public final class SnapshotRangePartitioner
        implements Partitioner, PartitionNameProvider {

    private final RangePlanStore store;
    private final String snapshotId;

    public SnapshotRangePartitioner(
            RangePlanStore store, String snapshotId) {
        this.store = store;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (RangeSpec range : store.rangesFor(snapshotId)) {
            if (range.key() == null || range.key().isBlank()
                    || range.minInclusive() >= range.maxExclusive()) {
                throw new IllegalStateException("Invalid range");
            }

            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("snapshotId", snapshotId);
            ctx.putLong("minInclusive", range.minInclusive());
            ctx.putLong("maxExclusive", range.maxExclusive());

            if (result.putIfAbsent(range.key(), ctx) != null) {
                throw new IllegalStateException(
                        "Duplicate partition key: " + range.key());
            }
        }

        if (result.isEmpty()) {
            throw new IllegalStateException("No partition plan");
        }
        return result;
    }

    @Override
    public Collection<String> getPartitionNames(int gridSize) {
        return List.copyOf(store.partitionNamesFor(snapshotId));
    }
}
~~~

This example implements Spring Batch 5.2 interfaces. Production code must validate **coverage/disjointness** of all ranges, non-blank/unique keys, and equality between `partition(...).keySet()` and `getPartitionNames(...)`. Both methods must rely on **the same immutable manifest**, never querying a mutating source.

### 12.1. Bean Scope to Resolve the Right Snapshot

~~~java
@Bean
@StepScope
public SnapshotRangePartitioner snapshotRangePartitioner(
        RangePlanStore store,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {
    return new SnapshotRangePartitioner(store, snapshotId);
}
~~~

`@StepScope` binds `snapshotId` from `JobParameters` when the manager step executes. Never store a mutable singleton `currentSnapshotId` that concurrent `JobExecution`s could overwrite.

### 12.2. Local Partitioning Manager

~~~java
@Bean
public Step importManagerStep(
        JobRepository repository,
        SnapshotRangePartitioner partitioner,
        @Qualifier("importWorkerStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("importManager", repository)
            .partitioner("importWorker", partitioner)
            .step(workerStep)
            .gridSize(24)
            .taskExecutor(executor)
            .build();
}
~~~

Imports for `StepBuilder`, `Step`, `JobRepository`, `TaskExecutor`, and annotations are omitted in this snippet; `importWorker` must match the worker **Step name**. This example configures local partitioning, not a remote message handler. The manifest's partition count may differ from 24; `gridSize` is merely a hint to the partitioner and does not guarantee 24 threads.

**On restart:** preserve key `importWorker:range-0017` and its context holding the original bounds. Scaling worker threads/pods can change **execution capacity**, but must never re-split the snapshot according to the new concurrency.

## 13. Status and Completion Signals at the Partition Level

A partition can have multiple historical executions within the same `JobInstance`. Key fields:

- `BatchStatus`: `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPING`, `STOPPED`, `UNKNOWN`.
- `ExitStatus`: business/flow outcome, which can differ from `BatchStatus`.
- `StepExecution`: ID, name, read/write/commit/rollback counters, timestamps, and exceptions.
- `ExecutionContext`: checkpoints and original partition info.
- `JobExecution`: a specific run, not the `JobInstance`.

### 13.1. `FAILED` Does Not Mean “No Input Was Processed”

~~~text
JobExecution #900
  importWorker:range-0017
    chunk 001 ... 050  COMMITTED
    chunk 051          FAILED, transaction rolled back
    StepExecution      FAILED
    Manager            FAILED
    Job                FAILED
~~~

Data from the first 50 chunks **may still exist** in the output table. If you delete all output for the partition and then restart using a checkpoint that already advanced past chunk 50, you risk **data loss** because the reader will not re-read completed items.

Conversely, creating a new `JobInstance` to reprocess everything with a non-idempotent writer can double-write chunks 1–50. Thus runbooks must never simply say “DELETE then restart”.

### 13.2. `COMPLETED` Partitions Should Not Re-run Arbitrarily

Spring Batch skips `COMPLETED` partitions by default on restart based on metadata. However, changing policies such as `allowStartIfComplete(true)`, renaming steps, altering identifying `JobParameters`, or writing a custom splitter can re-execute completed work.

A brand-new `JobInstance` lacks the prior instance's completion history to skip old partitions.

### 13.3. `STOPPED`/`UNKNOWN` Requires Liveness Investigation

During an orderly stop, metadata may show `STOPPED`. When a JVM loses power or a remote worker is still running, status can stay `STARTED` inaccurately or turn `UNKNOWN`. **Never force metadata to `FAILED`/`COMPLETED` via SQL** before verifying whether the worker is still writing.

An old still-running worker and a new worker writing the same range can cause duplicates/concurrent updates even if the original partition plan was disjoint.

## 14. Local, Remote, and Retrying Requests for the Same Partition

### 14.1. Local Partitioning

In local partitioning, the manager uses `TaskExecutorPartitionHandler` to run multiple worker `StepExecution`s in the same JVM. Retries inside one worker affect that worker's transaction; they do not roll back chunks already committed by other workers.

Primary risks:

- Mutable singleton reader/processor/writer causing data races.
- Connection pool saturation when too many workers run concurrently.
- A persistently failing partition tying up a worker thread, growing backlogs.
- Manager finishing failed while other partitions have committed data.
- Changing partition keys between runs breaking checkpoint mapping.

### 14.2. Remote Partitioning

In remote partitioning, the manager dispatches partition execution requests to worker JVMs over middleware. Workers typically read/write their own shards and use a compatible/shared `JobRepository` per architecture.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant W as Remote Worker
    participant D as Business DB
    participant R as JobRepository
    M->>Q: StepExecutionRequest(range-0017)
    Q->>W: Deliver request
    W->>R: Load worker StepExecution/context
    W->>D: Chunk transactions / retry
    D-->>W: COMMIT chunk
    W->>R: Update execution status/context
    Note over Q,W: Crash or lost reply after DB commit
    W--xM: Reply lost / worker unreachable
    Note over M,Q: Outcome unknown from message timeout alone
~~~

If the manager receives no reply, **never assume the worker has not processed the partition**. The worker may have committed to the DB before failing to send the reply; the broker may also redeliver the request. Identify the `StepExecution`, check the repository, verify worker liveness, and inspect business outputs before re-dispatching.

### 14.3. Message Acknowledgements Do Not Replace JDBC Commits

- Message ACK can occur **after** DB commit.
- A worker crash between DB commit and ACK can trigger message redelivery.
- Acking a message before business writes are durable can lose work if the ack policy is wrong.
- Reply correlation and worker `StepExecution` matching must be accurate, not based solely on request sequence numbers.
- Broker retries/DLQs do not replace Batch retry/skip policies.

This is why **business idempotency** must exist even when partition names are stable and checkpoints are accurate.

### 14.4. Remote Chunking Is a Different Model

In remote chunking, the manager reads items and sends **`ChunkRequest`** payloads for workers to process/write; in remote partitioning, workers read their own input shards. Both models can replay work on lost ACKs/replies, yet checkpoint boundaries and reader ownership differ.

Never copy retry-handler logic verbatim between remote chunking and remote partitioning without checking their ownership, metadata, and transaction boundaries.

### 14.5. Worker Ownership and Fencing

Suppose worker A is processing `range-0017` and experiences a long stall. The manager assumes A is dead and launches worker B. If A has not actually stopped, **two workers can write to the same shard**.

1. Confirm worker A has stopped or no longer holds the `StepExecution` before restarting.
2. Use orchestration generation/lease/fencing tokens if needed to reject stale writes.
3. Enforce idempotent writers, unique business keys/versions, and database constraints.
4. Never edit repository status to force re-execution without reconciling first.
5. Align timeouts, heartbeats, and grace periods with the longest chunk duration.

`JobRepository` is crucial for metadata/restart coordination, yet it does not automatically act as a global lock across all external side effects.

## 15. Retries on Out-of-Transaction Resources: Outbox and Durable State

A chunk writer calling `paymentGateway.charge(...)` and then writing to the database can hit:

~~~text
1. Charge succeeds at partner.
2. DB transaction rolls back due to deadlock.
3. FaultTolerantStep retries the same item.
4. Charge is called again.
5. Two charges exist for a single source item.
~~~

SQL rollback cannot undo a payment in an external system. When business rules require reliable side effects:

- Write **business record + outbox event** inside the same local JDBC chunk transaction.
- A separate dispatcher claims outbox events in a short DB transaction.
- The dispatcher calls APIs/publishes to brokers **outside DB transactions** with a stable idempotency key.
- Upon confirmed success, mark `SENT` in a short transaction.
- Target consumers/APIs deduplicate or query status by operation ID.
- If a crash occurs between publish and marking `SENT`, retrying the same event ID creates no new effect.

~~~mermaid
flowchart LR
    C["Chunk Writer"] --> DB[("Business DB<br/>Result + Outbox")]
    DB --> X["Dispatcher claims and COMMITs"]
    X --> E["External API / Broker"]
    E --> A["ACK / response"]
    A --> S["Mark SENT"]
    E -.->|"Lost response"| X
    X --> I["Stable idempotency key"]
    I --> E
~~~

**An outbox does not guarantee exactly-once delivery.** It guarantees the intent to publish is recorded alongside business data when sharing a DB transaction; redelivery still occurs after crashes, so target-side idempotency/inbox completes the contract.

### 15.1. What About Read-Only GET APIs in Processors?

A pure read-only GET is safer than a side-effecting POST, yet if it returns **live prices** or mutable state, retries may return different data than the first attempt. Use API versioning/ETags/snapshot cutoffs or stage responses so the `JobInstance` consumes deterministic results across restarts.

If network latency keeps chunk transactions holding DB connections/locks too long, split enrichment into an out-of-transaction phase, stage immutable responses, and let Batch workers process ready data.

### 15.2. Idempotency Keys Must Survive Retries and Restarts

Never generate a fresh UUID **on every retry of one logical request** and call that idempotency. Use a stable key tied to the business operation/version, for example:

~~~text
operationKey = "invoice-charge:" + invoiceId + ":" + operationVersion
~~~

The target system must accept and handle that same key idempotently. If the target lacks support, use transaction-status queries/reconciliation or compensation; never claim exactly-once via Spring Retry alone.

## 16. Retry Counts, Skip Counts, and Budgets Across Multiple Partitions

With `P=24` partitions, each worker configured with `retryLimit(3)` and `skipLimit(10)` **does not mean** the whole job retries at most three times or skips at most ten records.

Fault-tolerant step limits are normally scoped to **each worker `StepExecution`**:

- Every partition can fail and retry independently.
- Total retry calls across the job can far exceed a single worker's limit.
- Worker-level `skipLimit` can allow total skipped records across the job to exceed a single limit.
- Restarts can create new worker `StepExecution`s with fresh retry budgets.
- External effects need durable budgets if the same business item spans multiple executions.

### 16.1. Retry Storm Example

24 workers simultaneously hit a database experiencing lock contention. Each worker retries 3 times without backoff while backfill jobs run concurrently. Total retry workload can amplify load, slowing DB recovery.

Mitigations:

1. Bounded concurrency, executor queues, and request admission control.
2. Narrow retryable classification and finite `retryLimit`.
3. Backoff + jitter and cluster-wide caps where needed.
4. Never retry duplicate HTTP side effects lacking idempotency keys.
5. Lower worker concurrency when DB locks climb.
6. Circuit breakers for downstream where appropriate.
7. Alert when retry rates, p99 transaction duration, and `Hikari pending` rise.

### 16.2. Retry Cannot Fix a Poisoned Item

If a record has an invalid schema or violates an invariant, retrying 100 times will not fix it. Fail and repair source data in a controlled manner, or quarantine if business policy allows skipping. Log source ID, snapshot, partition key, and reason, then reconcile before publishing.

A worker reporting `COMPLETED` after skips does not mean Batch processed **100%** of mandatory records.

## 17. Impact on Throughput, Memory, and Resource Pools

When a chunk rolls back, CPU/DB work prior to the error may have to be re-executed. If retry backoff sleeps on the worker thread, effective concurrency drops even while executor threads remain active.

Suppose 8 workers normally achieve 300 committed items/s each, 20% of worker time goes to rollbacks/retries/backoff, and other contention remains constant:

\[
R_{\mathrm{committed}}
\approx 8 \times 300 \times (1-0.2)
=1,920\ \text{items/s}.
\]

This is a **hypothetical estimate**. Retries can simultaneously increase DB contention, pushing real throughput even lower. Once retries are exhausted and a partition fails, active worker count drops, while a skewed partition may dictate total completion time.

### 17.1. Resources to Monitor

| Resource | When rollbacks/retries rise | Metrics to inspect |
| --- | --- | --- |
| JDBC pool | Workers hold/wait for connections/locks longer | Active/idle/pending, acquire/hold latency |
| Database | Deadlocks, WAL/redo, and rollback work | Deadlocks/s, lock waits, transaction duration |
| CPU | Reprocessing processor/serialization | CPU quota, GC, allocations |
| Executor | Threads busy yet committed throughput low | Active threads, queue age, rejections |
| Middleware | Reply lag, redeliveries, duplicate requests | Unacked, redelivery rate, correlation lag |
| `JobRepository` | Metadata updates slow or stale | Update latency, status age |
| Memory | Retry buffers, chunk allocations | Heap/RSS, GC pauses |
| External API | Duplicate requests, 429/503s, tail latency | Retry rate, quota, p95/p99, dedupe hits |

### 17.2. Chunk Size Alters Rollback Scope

With `chunk(100)`, a pre-commit writer error may reprocess 100 items; with `chunk(10,000)`, the same error may roll back 10,000 uncommitted updates, holding DB locks longer and increasing memory usage.

Overly small chunks also incur high commit/metadata overhead. Benchmark with **fault injection**, not just clean-run throughput. Partition count affects skew and restart granularity; chunk size affects transaction duration and rollback scope—tune these two variables separately.

### 17.3. Cluster-Wide Connection Budget

Suppose eight worker pods each have a Hikari pool max of 10 connections, and the manager pool max is 6:

\[
C_{\mathrm{configured}}=8\times10+6=86.
\]

This is the configured pool ceiling for the illustrative group, **not active connections in use**, and excludes online traffic. If retries hold transactions open across network/lock waits, adding workers can slow the system down even with more pods.


## 18. Observing and Querying Partition History

To distinguish an in-execution retry from a cross-execution restart, inspect by **`JobInstance`** and **partition key**, not just the latest `JobExecution`.

### 18.1. Read-Only Metadata SQL

Example query against the default Spring Batch schema:

~~~sql
SELECT
    je.JOB_INSTANCE_ID,
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'importWorker:%'
ORDER BY se.STEP_NAME, se.JOB_EXECUTION_ID;
~~~

The goal is viewing **every run of similarly named workers** across `JobExecution`s. If a partition finished `COMPLETED` in #900 and does not appear as a re-run worker in #901, that likely indicates proper restart behavior.

Do not sum `READ_COUNT` across both executions and assume all items are distinct; one business key can be read multiple times across retries/restarts.

### 18.2. Recommended Metric Set

| Metric | Question |
| --- | --- |
| `retry_attempts_total{step,exceptionClass}` | Which errors are driving retries? |
| `rollback_count{partition}` | Which partitions roll back most often? |
| `committed_items_per_second` | Is real output advancing despite retries? |
| `chunk_transaction_duration_p99` | Are tails/locks stretching transactions? |
| `partition_duration_max/p95` | Are there stragglers from retries/skew? |
| `job_repository_update_latency` | Are checkpoints slow or timing out? |
| `writer_idempotency_conflicts` | Are replays frequent, or are payload conflicts occurring? |
| `remote_request_redelivery_count` | Is transport redelivering requests? |
| `hikari_pending_connections` | Are retries saturating the pool? |
| `sla_remaining_time_seconds` | Is there headroom for recovery before deadline? |

Metric names are **suggestions**, not all built into Micrometer/Spring Batch automatically. Avoid putting high-cardinality `event_id` values with millions of entries into metric labels; use logs/traces for high-cardinality IDs and metrics per step/error category.

### 18.3. Logs for Replay Reconciliation

A structured log should correlate:

~~~text
jobInstanceId
jobExecutionId
stepExecutionId
partitionKey
snapshotId
businessKey (if logging policy permits)
retryAttempt / chunkCorrelation
exceptionClass
transactionOutcome
externalOperationId / idempotencyKey
~~~

Never log sensitive payloads; use correlation IDs and protected audit stores. Even if `StepExecution` IDs change on restart, **partition key + snapshot + business key** tie records together across executions.

## 19. Testing Failures Across Pre-Commit and Post-Commit Boundaries

The most important business test is not “job reports `COMPLETED` on the happy path” but **output after failure/restart matches a clean run**.

| Scenario | How to simulate | Expected result |
| --- | --- | --- |
| Transient writer failure before commit | Throw retryable exception on 5th chunk | Uncommitted chunk rolls back; bounded retries |
| Writer fails past `retryLimit` | Always throw for one partition | Worker `FAILED`; previously committed chunks remain |
| Processor invalid record | Throw business validation error | Fail or skip per policy with audit |
| Uncertain JDBC commit | Drop connection right near commit | Idempotent writer + DB reconciliation |
| Reader cursor failure | Interrupt JDBC read mid-chunk | Reader restores state properly |
| Manager crash with some partitions `COMPLETED` | Kill manager before aggregation | Repository retains history; investigate worker liveness |
| Remote worker crash after DB commit | Kill before sending reply | No double effect on redelivery |
| Duplicate `StepExecutionRequest` | Redeliver same request ID | Ownership/idempotency handles safely |
| Snapshot drift | Modify file/checksum/rows between runs | Fail closed; do not resume wrongly |
| Partition plan drift | Change keys/ranges between restarts | Detect; never silently repartition |
| Wrong transaction manager | Writer uses datasource B, tx uses A | Integration test catches broken rollback |
| Stale worker still `STARTED` | Hang worker A, trigger recovery | No concurrent writes to same partition |
| Concurrent workers | Scale C=1/4/8 | Output matches reference; measure contention |
| Retry storm | DB timeout across multiple partitions | Backoff + bounded retries and quotas |
| Outbox dispatcher crash | Kill after publish before `SENT` | Consumer deduplicates properly |
| Restart right `JobInstance` | Fail one partition then restart | Completed partitions do not rerun by default |

### 19.1. Partition Naming Contract Test

An essential unit test:

~~~java
@Test
void partitionNamesMatchExactlyOnRestart() {
    SnapshotRangePartitioner p =
            new SnapshotRangePartitioner(store, "snapshot-v42");

    Map<String, ExecutionContext> plan = p.partition(24);
    List<String> names = List.copyOf(p.getPartitionNames(24));

    assertEquals(plan.keySet(), new HashSet<>(names));
    assertEquals(names.size(), new HashSet<>(names).size());
}
~~~

`store` is a test fixture reading an immutable manifest; add JUnit/collection imports. Production tests must also verify range coverage/disjointness, key uniqueness, matching snapshot ID, and unchanged contexts. This unit test **does not replace** integration tests of the splitter and `JobRepository` on restart.

### 19.2. Real JDBC Rollback Test

Run in an integration environment against a real database:

~~~text
Given:
  snapshot v42 has 500 events, output table is empty;
  worker partition range-0001 holds at least 300 events;
  chunk size = 100.

When:
  writer deliberately throws an exception before COMMIT of chunk #3;
  retryLimit is low enough that the worker ends FAILED.

Then:
  output contains exactly the two previously COMMITTED chunks
  (assuming both share the same transactional datasource).
  Zero uncommitted data from chunk #3 remains.
  StepExecution records accurate rollback/failure state.
~~~

Fix the fault or restore infrastructure and **restart the same `JobInstance`**:

~~~text
When:
  JobOperator.restart(failedJobExecutionId)
  or appropriate recovery mechanism.

Then:
  the FAILED partition re-executes.
  previously COMPLETED partitions do not rerun by default.
  final output by business key/source version
      == clean run on the same snapshot.
  zero duplicate external side effects.
~~~

### 19.3. Testing Bounded Retries

Use a fake repository/API that always throws a retryable error and count invocations inside a worker `StepExecution`. Once the retry limit is reached, the worker must fail or follow the defined skip policy rather than keeping the thread retrying forever.

**Measure actual total attempts** rather than assuming from literal `retryLimit(3)`. Across multi-`JobExecution` restarts, add a durable attempt budget if infinite retries for a single business key are disallowed.

### 19.4. Testing the Difference Between Rollback and Retry

A deep-learning test case:

~~~text
1. Seed 1,000 records in one partition; chunk size = 100.
2. Successfully write the first 4 chunks and verify DB has 400 rows.
3. Inject a transient error right in writer chunk #5.
4. Verify chunk #5's transaction rolled back with zero partial writes.
5. Let the next retry succeed and verify chunk #5 commits once logically.
6. Inject a permanent error on chunk #6 so the worker ends FAILED.
7. Restart the JobInstance without deleting the 500 committed records.
8. Reconcile business IDs: all 1,000 present, zero duplicates, accurate versions.
~~~

This sequence is an **integration test plan**, not requiring implementation source code here. Its goal is verifying transaction rollback, intra-execution retry, and cross-execution restart together.

## 20. Runbook When a Partition Fails Mid-Run (`FAILED`)

When a partition keeps rolling back/retrying in production, handle in order:

1. **Isolate:** record `JobInstance`, `JobExecution`, partition name, `StepExecutionId`, snapshot, and failure time.
2. **Hold output unpublished:** never publish results prior to reconciliation.
3. **Check worker liveness:** verify whether a remote worker is still alive or writing; prevent two generations writing concurrently.
4. **Determine rollback scope:** verify the current chunk actually rolled back and how much committed earlier.
5. **Find root cause:** transient deadlock/timeout, data validation, schema mismatch, or API outage.
6. **Inspect retry policy:** classification, `retryLimit`, backoff, `skipLimit`, retry storm.
7. **Inspect metadata:** partition history, `ExecutionContext`, checkpoints, and repository state.
8. **Inspect resource pools:** Hikari active/pending, DB locks, queue age, HTTP p99, and retry rate.
9. **Verify immutable inputs:** source checksum/version, min/max ranges, partition keys.
10. **Pick recovery path:** fix infra and restart the right `JobInstance`; poisoned data requires approved repair/quarantine; uncertain external effects need reconciliation before retrying.
11. **Never delete committed chunk outputs** without a synchronized checkpoint-rewind design.
12. **Never edit `BATCH_STEP_EXECUTION.STATUS` via SQL** to force continuation or mark completed.
13. **Run reconciliation:** IDs, source versions, totals, checksums, and external operation logs.
14. **Update runbook:** add fault tests, early alerts, and improved backpressure/limits.

### 20.1. Duplicate Prevention Scenario with Payments

A partition processes invoice `invoice_id=123` and submits a charge to a payment API. The API times out **after charging the card**. Merely enabling retry in `ItemProcessor` and generating a new request ID risks double-charging.

~~~text
businessOperationKey = "charge:invoice-123:v2"

1. Query operation status from the payment system if supported.
2. Retry with the same businessOperationKey if the gateway guarantees idempotency.
3. Persist durable charge state and reconcile with the ledger.
4. Never use DB rollback to assume the gateway did not charge.
~~~

If the payment gateway lacks idempotency/status-query support, you need dedicated reconciliation/exception workflows rather than promising exactly-once via Spring Retry.

## 21. Misconceptions to Avoid

| Claim | Correction |
| --- | --- |
| “If a partition is `FAILED`, all prior chunks roll back.” | Only uncommitted transactions roll back; committed chunks remain. |
| “Retry and restart are the same thing.” | Retry stays within the current execution; restart opens a new `JobExecution` on the same `JobInstance`. |
| “Retrying a partition always restarts from the beginning.” | Restarts can resume from checkpoints, depending on reader/source. |
| “Rollback automatically rewinds every reader.” | File, JDBC cursor, and queue readers have different semantics. |
| “`StepExecution` `FAILED` means zero output exists.” | Many prior chunks may already have committed. |
| “`COMPLETED` partitions must re-run if the manager `FAILED`.” | Standard splitters skip completed partitions on restart. |
| “Changing `gridSize` automatically rebalances old partitions.” | Plans must stay fixed when restarting the same `JobInstance`. |
| “`retryLimit(3)` is a lifetime cap per record.” | Retry budgets can reset across `JobExecution`s. |
| “Increasing `retryLimit` is always better.” | Increases lock contention, API throttling, and SLA risk. |
| “Skipping is fine as long as the job ends `COMPLETED`.” | Business rules must approve skips with audits/reconciliation. |
| “If JDBC writer rolls back, emails roll back too.” | External effects do not follow JDBC transactions automatically. |
| “Broker reply timeout proves the worker did not commit.” | Worker may have committed and lost reply/ACK. |
| “`@StepScope` creates a separate reader per chunk thread.” | Scoped per `StepExecution`, not per thread. |
| “`JobRepository` is always atomic with the writer.” | Only when sharing transaction resources and properly configured. |
| “`ON CONFLICT DO NOTHING` guarantees exactly-once.” | Fails to catch conflicting payloads for the same key. |
| “Just raise the pool when retries spike.” | Retries may stem from already-saturated DB/HTTP tiers. |
| “Job `COMPLETED` means zero duplicates.” | Reconcile business keys, versions, totals, and side-effect logs. |

## 22. Pre-Production Checklist

- [ ] Clearly separated item/chunk/transaction/partition/`StepExecution`/`JobExecution`/`JobInstance`.
- [ ] Every worker reader binds to an **immutable snapshot and partition range**.
- [ ] Partition keys and contexts do not mutate across restarts.
- [ ] Reader/processor/writer/transaction manager match real resources.
- [ ] Fault-tolerant retries cover transient errors only.
- [ ] `retryLimit`, bounded backoff, rate limits, and exhaustion runbooks are in place.
- [ ] Skip policy is business-approved with audit/quarantine and an error budget.
- [ ] Integration tests verify real rollback on writer DB errors.
- [ ] `ItemStream` and `JobRepository` checkpoints are durable rather than relying on bare counters.
- [ ] Writers are idempotent across rollbacks, crashes, and redeliveries.
- [ ] External APIs/messages use idempotency keys or outbox/inbox/reconciliation.
- [ ] Never hold JDBC transactions open over uncontrolled network waits.
- [ ] Resource pools, HTTP quotas, and concurrency are budgeted cluster-wide.
- [ ] Completed partitions are not forced to re-run against policy.
- [ ] Old remote workers cannot keep writing while a new worker handles the same partition.
- [ ] Tested pre-commit, post-commit, lost ACK/reply, and worker/manager crashes.
- [ ] Tested restarting the same `JobInstance` and comparing output to a clean run.
- [ ] Dashboards monitor rollbacks/retries/p99, committed throughput, worker status, and ETA.
- [ ] Poisoned-data repair procedures exist instead of infinite retries.
- [ ] Outputs stay unpublished until reconciliation passes.

## 23. Self-Check Questions

1. Why can a `FAILED` worker partition still have written thousands of valid rows?
2. Does rolling back the 51st chunk undo the 50 previously committed chunks?
3. How does retry inside `FaultTolerantStepBuilder` differ from `JobOperator.restart(...)`?
4. With 24 partitions and `retryLimit(3)` per worker, does the job retry at most three times in total?
5. With a valid `skip(...)` configured, what can happen after retries are exhausted?
6. Why can a writer be called multiple times for the same item during writer-failure recovery?
7. Why can a GET “latest” call return different data upon restart?
8. With `JdbcCursorItemReader.saveState(true)`, what must remain fixed to resume cleanly?
9. If the business DB and `JobRepository` use two different managers, what crash risk exists?
10. When one partition ends `FAILED`, do `COMPLETED` partitions re-run by default?
11. Does `PartitionNameProvider#getPartitionNames` return only failed partition names or all plan names?
12. Why is changing `gridSize`, ID ranges, or worker step names between restarts dangerous?
13. An HTTP POST charge times out: should you retry with a new request ID?
14. Why does a lost broker ACK/reply not prove the worker failed to commit?
15. Why can adding workers increase retry rates and rollback counts?
16. Why use `assertUpdates(false)` in an idempotent JDBC upsert?
17. Is `ON CONFLICT` enough to guard against payload conflicts at the same source version?
18. Why is `readCount` of the latest `JobExecution` insufficient to know how many unique items were processed?
19. Which metrics distinguish a deadlock/retry storm from partition skew?
20. What is the single most important integration test for accepting partition restarts?

**Hints:** (1) Earlier chunks committed before a later chunk failed. (2) No. (3) Retry stays within a `StepExecution`; restart starts a new `JobExecution` on the same `JobInstance`. (4) No; retry limits apply per worker context. (5) Audited/bounded skip or fail per policy. (6) Fault-tolerant recovery can replay chunks. (7) Mutable source. (8) Immutable snapshot, deterministic ordering, valid checkpoint. (9) Replay/duplicates or missing items if metadata and data diverge. (10) No, under standard splitters. (11) All names from the original plan. (12) Checkpoints and identities stop matching. (13) No; use a stable idempotency key or query status. (14) Reply can be lost after commit. (15) Contention/quota saturation. (16) Valid no-op upserts return update count 0. (17) No; explicitly compare for payload conflicts. (18) Retries/restarts can re-read business IDs. (19) Rollbacks/lock waits/Hikari + per-partition duration. (20) Inject a failure, restart the same instance, compare output to a clean run, and verify completed partitions did not re-run.

## References

- [Spring Batch Reference 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partition manager/worker and restart semantics.
- [Spring Batch Reference 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ExecutionContext`, `ItemStream`, and checkpoints.
- [Spring Batch Reference — Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): fault-tolerant steps and retryable exceptions.
- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip policy.
- [Spring Batch Reference — Controlling Rollback](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/controlling-rollback.html): rollback defaults and `noRollback`.
- [Spring Batch 5.2 — Transaction Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/transaction-attributes.html): transaction boundaries.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence.
- [Spring Batch API 5.2 — FaultTolerantStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): retry, skip, rollback.
- [Spring Retry — Backoff and Policies](https://docs.spring.io/spring-retry/docs/current/reference/html/): retry policies, bounded backoff.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): JDBC resource transactions and exception rollback.

**Key takeaway:** **Rollback belongs to the current chunk transaction, retry belongs to error handling inside the worker `StepExecution`, and restart belongs to the `JobInstance` history.** In a partitioned Spring Batch job, one failing partition does not undo already-committed chunks or data written by other partitions. To retry/restart within the same partition safely, you need **immutable snapshots + stable partition names + `JobRepository` checkpoints + idempotent writers + bounded retries + data reconciliation**. With remote workers and APIs/brokers, work can be replayed: design ownership, ACK/reply handling, outbox/inbox, and business idempotency accordingly.
