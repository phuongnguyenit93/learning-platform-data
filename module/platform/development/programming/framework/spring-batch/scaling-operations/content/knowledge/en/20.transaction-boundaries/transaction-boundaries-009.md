# Coordinating Transactions with `JobRepository` in Spring Batch

A payment import job processes 12 million records across 32 partitions. Each worker writes 500 transactions and commits. One worker loses connectivity right as it writes the 80th chunk; on restart, several hundred outputs appear duplicated even though the SQL writer “ran inside a transaction”. Investigation reveals **business data** resides in one PostgreSQL database while **`JobRepository`'s `BATCH_*` tables** live in another database. The two systems use independent transaction managers, so checkpoints can drift out of sync with business commits.

This lesson **“Coordinating Transactions with `JobRepository`”**, part of the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, answers: **when is a chunk considered processed, what metadata records progress, and what happens if committing data and committing checkpoints are not truly atomic?**

The module focuses on scaling Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and selecting architectures based on real resources. The material below targets Spring Batch **5.2.x**, Spring Framework **6.x**, and Java **17+**. Code snippets are annotated configuration/logic fragments, not full standalone applications with every bean and schema initialization.

**Guiding principle:** `JobRepository` is the metadata store for orchestration and restarts; **the business database is the source of business effects**. They can commit within a single local transaction only when configured to actually share resources and transactions—or else another coordination mechanism is needed. When they commit independently, design **idempotency, durable state, stable snapshots, and reconciliation** for failure windows that annotations alone cannot eliminate.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish `JobRepository`, `JobExplorer`, `JobLauncher`, and `JobOperator` from worker `Step` transactions.
2. Identify relationships among `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and chunk progress.
3. Explain when `TaskletStep` updates metadata and why updating “before commit” **does not automatically guarantee atomicity** across two datasources.
4. Configure `JobRepository` and chunk steps to use **the same `DataSource`/`PlatformTransactionManager`** when local atomicity is required.
5. Configure separate metadata and business datasources without confusing the repository's `transactionManagerRef` with `chunk(..., transactionManager)`.
6. Analyze failure windows: business commits before checkpoint, checkpoint advances before business commit, uncertain commit outcomes, and worker crashes.
7. Design accurate reader checkpoints, idempotent writers, and immutable partition manifests so restarts neither miss records nor repeat business effects.
8. Understand isolation levels for `JobRepository.create*`, optimistic locking, transaction propagation, and multi-process job launching.
9. Choose among shared local transactions, JTA/XA, and outbox/inbox when multiple resources must coordinate.
10. Write fault-injection plans, reconciliation SQL, and runbooks for `STARTED`, `FAILED`, `UNKNOWN`, and disconnected remote workers.

## 2. What Does `JobRepository` Manage, and What Does It Not Manage?

`JobRepository` is Spring Batch's central metadata persistence component. It stores job identity, execution runs, steps, and restart state.

| Object | Meaning | Role on restart |
| --- | --- | --- |
| `JobInstance` | One logical run, identified by job name + identifying `JobParameters` | Identifies job history to recover |
| `JobExecution` | One specific **execution attempt** of a `JobInstance` | Records start/restart, status, and timestamps |
| `StepExecution` | One execution of a step (including partition worker steps) | Counters, status, commits/rollbacks, and errors |
| `ExecutionContext` | Serializable state map for Job/Step | Reader offsets, partition context, and checkpoints |
| `BatchStatus` | Technical state such as `STARTED`, `COMPLETED`, `FAILED` | Determines restart eligibility and what remains to run |
| `ExitStatus` | Outcome code for flow transitions | Does not replace `BatchStatus` or committed data |

Default JDBC schemas typically include these tables:

~~~text
BATCH_JOB_INSTANCE
BATCH_JOB_EXECUTION
BATCH_JOB_EXECUTION_PARAMS
BATCH_JOB_EXECUTION_CONTEXT
BATCH_STEP_EXECUTION
BATCH_STEP_EXECUTION_CONTEXT
BATCH_JOB_SEQ / BATCH_JOB_EXECUTION_SEQ / BATCH_STEP_EXECUTION_SEQ
  (or another DB-specific ID generation mechanism)
~~~

Exact table names, sequences, and details vary by vendor, table prefix, and version. Never hand-write or alter schemas from this list; use the schema matching your **exact Spring Batch version** and verify migrations.

**`JobRepository` is not a business database transaction coordinator.** It knows which Step is `COMPLETED`, yet it does not automatically know whether an HTTP charge succeeded, a file was published, or a JDBC write on another datasource committed.

### 2.1. `JobExplorer`, `JobLauncher`, and `JobOperator`

- `JobLauncher` accepts a Job and parameters, then starts a `JobExecution`.
- `JobExplorer` provides **read-only** access to historical metadata.
- `JobOperator` provides operational actions like start/stop/restart per API/version.
- `JobRepository` performs durable metadata CRUD so the components above work.

A dashboard reading only `JobExplorer` can conclude “the framework finished”. Before publishing financial reports, you still must reconcile business outputs against the approved source dataset.

### 2.2. Distinguishing Metadata from Business Data

~~~mermaid
flowchart TB
    JL["JobLauncher / JobOperator"] --> JR["JobRepository"]
    JR --> META[("Metadata BATCH_*")]
    JL --> J["JobExecution"]
    J --> S["Worker StepExecution"]
    S --> CT["Chunk transaction"]
    CT --> DATA[("Business tables")]
    S --> EC["ExecutionContext checkpoint"]
    EC --> JR
    S --> EXT["Message / HTTP / File"]
    EXT -.-> N["Not automatically in JDBC TX"]
~~~

A system may use the same database for `META` and `DATA`, or two separate databases. **An identical logical diagram does not mean they share one physical transaction.**

## 3. Four Transaction Boundaries Commonly Confused

Before inspecting code, distinguish:

1. **Repository CRUD transactions:** transactions used by `JobRepository`'s proxy/advice to create/update metadata.
2. **Chunk transactions:** transactions used by `StepBuilder.chunk(commitInterval, transactionManager)` for one read/process/write/checkpoint cycle.
3. **Job/step lifecycle updates:** creating `JobExecution`/`StepExecution`, marking `STARTED`/`COMPLETED`/`FAILED`; never assume all lifecycle updates share one transaction spanning the entire Job.
4. **External resource transactions:** Kafka/JMS/Rabbit local transactions, HTTP calls, file/object writes, or another JDBC datasource.

| Boundary | Resources | Guaranteed to cover entire `JobInstance`? |
| --- | --- | --- |
| `chunk(250, businessTxManager)` | Business datasource if writer participates properly | No; commits per chunk |
| `JobRepository` transactional methods | Repository's metadata datasource | No; methods use advised transactions |
| `@Transactional("auditTxManager")` | That manager's audit datasource | Does not automatically merge business and audit |
| Broker send/ACK | Broker channel/producer/session | Not atomic with business DB by default |
| HTTP charge | Remote service's own transaction | Does not roll back with a local JDBC transaction |

**Danger zone:** calling all of them “transactions” hides differing resources and commit times. A `StepExecution` can be `FAILED` even though many business chunks committed; a message can already reach a broker even though a chunk rolled back.

## 4. How Does a Chunk Flow Through `JobRepository`?

With a standard `TaskletStep`, the framework runs each chunk cycle inside a transaction managed by the **step transaction manager**. `ItemStream` can store state in `StepExecution.ExecutionContext`; the framework updates metadata near commit time.

~~~mermaid
sequenceDiagram
    participant S as Worker TaskletStep
    participant T as Step TX Manager
    participant R as Reader / Writer
    participant B as Business DB
    participant M as JobRepository
    S->>T: BEGIN chunk TX
    S->>R: read / process / write chunk
    R->>B: JDBC INSERT/UPDATE
    S->>R: ItemStream.update(ExecutionContext)
    S->>M: updateExecutionContext / update StepExecution
    S->>T: COMMIT
    Note over B,M: Atomic only with shared transactional resource/coordination
~~~

Spring Batch 5.2 documentation states `JobRepository` persists `StepExecution` and `ExecutionContext` periodically, **right before commit**. This does not mean the repository's transaction manager and the business Step's transaction manager automatically form one transaction. If they share the same local transaction, metadata updates generally participate in the same commit; if two different managers are used, a failure window exists.

### 4.1. Example with 1,050 Items and Chunk Size 100

Suppose the input is an immutable snapshot and the reader uses stable ID ordering:

| Cycle | Logical items | Business effect | Metadata/checkpoint |
| --- | --- | --- | --- |
| Chunk 1 | 1–100 | Commit | Marks progress past chunk 1 |
| Chunk 2 | 101–200 | Commit | Marks progress past chunk 2 |
| Chunk 3 | 201–300 | Rollback due to deadlock | Do not assume checkpoint advanced if metadata shares TX |
| Retry chunk 3 | Unfinished work | May commit after retry | Advances per `ItemStream` mechanics |
| Chunks 4–11 | 301–1,050 | Commit if successful | Step finishes |

In a **shared local transaction** setup, rolling back chunk 3 includes business updates and metadata changes **participating in that exact transaction**. In a **two-local-transaction** setup, test both skew directions; metadata may mismatch business outputs after a crash.

**The entire already-run Step does not roll back** when one chunk fails; previously committed chunks remain.

### 4.2. `ItemStream` and Checkpoints Are More Than `readCount`

`ItemStream.open(...)` restores state; `ItemStream.update(...)` provides checkpoint state; `ItemStream.close()` releases resources. `ExecutionContext` is persisted in `JobRepository` so restarts locate prior progress.

- File readers: offset/line number and assumption that the source file has not changed.
- JDBC cursor readers: read position per reader contract, deterministic queries, and consistent snapshots.
- Paging readers: page/keyset state, stable sort keys, and awareness of mutating datasets.
- Queue readers: redelivery and transport transactions/ACKs, not equivalent to file offsets.

`readCount` is a statistic; it **does not replace** reader state, business keys, and snapshots. If inputs change, a row-count checkpoint can point to a different record.

## 5. Model A: Sharing One `DataSource` and Transaction Manager

When metadata and business data can reside together in **one transactional datasource**, this is usually the simplest model for closing the gap between chunk commits and checkpoints.

~~~text
Single PostgreSQL database / one transaction domain
  ├─ BATCH_* metadata tables
  ├─ source_snapshot tables
  ├─ normalized_result tables
  └─ business_outbox table

Shared DataSource bean
Shared JdbcTransactionManager bean
JobRepository + Step chunk use shared transactional resource
~~~

### 5.1. Spring Batch 5.2.x Configuration with One DataSource

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchProcessing(
        dataSourceRef = "dataSource",
        transactionManagerRef = "transactionManager")
public class SharedTransactionBatchConfig {

    // DataSource bean named "dataSource" is provided elsewhere;
    // contains both Spring Batch metadata tables and business tables.

    @Bean("transactionManager")
    public PlatformTransactionManager transactionManager(
            @Qualifier("dataSource") DataSource ds) {
        return new JdbcTransactionManager(ds);
    }

    @Bean
    public Step normalizeStep(
            JobRepository jobRepository,
            @Qualifier("transactionManager")
            PlatformTransactionManager txManager,
            ItemReader<SnapshotRow> reader,
            ItemWriter<SnapshotRow> writer) {

        return new StepBuilder("normalizeStep", jobRepository)
                .<SnapshotRow, SnapshotRow>chunk(200, txManager)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
~~~

`SnapshotRow`, `dataSource`, and reader/writer are application-defined components. Code illustrates wiring, not a complete runnable project. `@EnableBatchProcessing` interacts with Spring Boot auto-configuration; **never mix multiple `JobRepository` creation mechanisms** and assume Boot picks the bean you intended. In Spring Batch 5.2, `dataSourceRef` selects the repository's datasource bean and `transactionManagerRef` selects the repository's manager bean.

### 5.2. Why “Same Database” Still Does Not Guarantee Same Transaction

| Observation | Sufficient to prove atomicity between metadata and writer? |
| --- | --- |
| Same hostname/DB URL | **No**: two separate connections/pools still commit independently |
| Same DB username | **No**: credentials do not define transactions |
| Two `DataSource` beans pointing to the same DB | **Not automatically**: they may acquire two physical connections |
| Two different `JdbcTransactionManager` beans | **Not automatically**: transaction resource binding can differ |
| Same `DataSource` bean + same `PlatformTransactionManager`, writer uses Spring-aware JDBC | Basis for sharing one local TX **if resources truly participate**; needs integration tests |
| Writer calls API/broker then commits JDBC | **No**: APIs/brokers are outside the JDBC TX |

For JDBC, `JdbcTemplate`/`JdbcBatchItemWriter` must use **the exact same datasource**. Manually calling `DriverManager.getConnection()` or an incompatible datasource proxy can open out-of-transaction connections.

### 5.3. End-to-End Rollback Testing

Look beyond annotations. A meaningful test:

1. Writes two business records inside a chunk, then has the writer throw an exception **before commit**.
2. Verifies uncommitted business rows **do not exist**.
3. Verifies the checkpoint did not jump past the rolled-back chunk.
4. Fixes the error, restarts the same `JobInstance`, and compares business key sets.
5. Also tests failures right around DB commit time, because “uncertain commit outcome” remains a state that must be reconciled.

Even in a single-DB model, external API/file writes outside the JDBC TX can still repeat on chunk retries.

## 6. Model B: `JobRepository` and Business on Two DataSources

Separating the metadata DB from business data helps isolate operations, credentials, or throughput. However, this model **does not automatically preserve chunk/checkpoint atomicity**.

~~~mermaid
flowchart LR
    S["Worker Step"] --> ST["Step TX Manager"]
    ST --> A[("Business Database A")]
    S --> JR["JobRepository"]
    JR --> MT["Repository TX Manager"]
    MT --> B[("Metadata Database B")]
    A -.->|"No shared local atomic commit"| B
~~~

### 6.1. Explicit Naming and Resource Configuration

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchProcessing(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTxManager")
public class SplitDataSourceBatchConfig {

    // Both DataSource beans are configured separately elsewhere.
    // Metadata tables use batchDataSource;
    // business writer uses businessDataSource.

    @Bean("batchTxManager")
    public PlatformTransactionManager batchTxManager(
            @Qualifier("batchDataSource") DataSource ds) {
        return new JdbcTransactionManager(ds);
    }

    @Bean("businessTxManager")
    public PlatformTransactionManager businessTxManager(
            @Qualifier("businessDataSource") DataSource ds) {
        return new JdbcTransactionManager(ds);
    }

    @Bean
    public Step migrateStep(
            JobRepository jobRepository,
            @Qualifier("businessTxManager")
            PlatformTransactionManager businessTx,
            ItemReader<SnapshotRow> reader,
            ItemWriter<SnapshotRow> writer) {

        return new StepBuilder("migrateStep", jobRepository)
                .<SnapshotRow, SnapshotRow>chunk(250, businessTx)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
~~~

`dataSourceRef`/`transactionManagerRef` belong to **repository configuration**. The second argument of `chunk(250,businessTx)` belongs to **worker chunk transactions**. These are two separate choices and must be documented clearly in operational docs.

### 6.2. Failure Window Table When Two Local Commits Are Non-Atomic

| Crash timing | Business A | Checkpoint B | Risk |
| --- | --- | --- | --- |
| Neither committed | No new chunk written | Not advanced | Restart redoes unfinished portion |
| A commits yet B has old state | Data written | Not marked | **Reprocesses items** already present in A |
| B advances yet A rolls back | Data missing | Appears processed | **Skipped items** if reader resumes past that chunk |
| A and B commit | Accurate | Accurate | Expected state |
| Connection lost near commit | Uncertain | Possibly uncertain | Must inspect both systems before restarting |

Exact order depends on transactional advice, propagation, commit phase, and failure point. **Never assume a fixed order and design defenses for only half the cases.**

Spring Batch 5.2 explicitly notes: the Step's transaction manager may differ from `JobRepository`'s manager, in which case **the repository and processing database are not in the same transaction**; if processing succeeds yet metadata fails to update, restarts can cause duplicate processing. Guard with **idempotent processing or external transaction coordination**.

### 6.3. Is a Repository Transaction a Distributed Transaction?

No. `JobRepository` and a business writer executing within one Java method/thread **does not** create two-phase commit. `@Transactional` on a service selects a single manager/transaction domain per Spring rules; Spring Batch does not enlist another datasource into that transaction automatically.

If A and B truly must commit in a single atomic transaction, evaluate `JtaTransactionManager` with **XA-capable resources** and a configured coordinator/recovery—not merely two local managers.

## 7. Risk-Reduction Strategies When a Shared Transaction Is Not Possible

With two independent databases, the pragmatic approach is **making business operations safe under replay** and building detection for metadata/output discrepancies.

1. Lock an **immutable snapshot** keyed by `snapshotId` and identifying `JobParameters`.
2. Use deterministic reader ordering and non-overlapping partition ranges.
3. Give writers unique business keys, upsert/version guards, and conflict-detection logic.
4. Give external side effects (payments, emails, brokers) idempotency keys or outbox/inbox.
5. Persist enough audit/correlation state to reconstruct committed items unconfirmed by the repository.
6. After crashes, compare metadata against business outputs; never restart blindly while commit state is uncertain.
7. Before publishing downstream, run reconciliation over business keys and aggregate totals.

**Note:** an idempotent writer primarily makes **replays** safe. It **does not fix the case where a checkpoint advanced while business rows never committed**. To guarantee no missing records, you need reconciliation, a durable work ledger/verification against the snapshot, or suitable transaction coordination.

### 7.1. Do Not Equate Idempotency with Ignoring Errors

If a writer receives the same `event_id` and source version again:

- Identical payload: idempotent no-op is acceptable.
- Different payload at the same version: that is a **conflict**; fail/audit rather than silently ignoring.
- Newer version: upsert if business semantics permit.
- Older version: never overwrite the newer version, and emit a stale-replay metric.

A bare `ON CONFLICT DO NOTHING` SQL statement cannot prove final output accuracy without version/payload comparison and reconciliation.

## 8. Example Schema: Immutable Source Data and Versioned Results

In PostgreSQL, an example physical snapshot source:

~~~sql
CREATE TABLE source_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY(snapshot_id, event_id)
);

CREATE TABLE normalized_event (
    event_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL
);
~~~

Constraints:

- `(snapshot_id,event_id)` is the unique identifier within the snapshot.
- One `JobInstance` should process **exactly one snapshot** with a stable range/file partition plan.
- If multi-tenant, `event_id` must expand to composite key `(tenant_id,event_id)` in outputs.
- `source_version` increases monotonically per business rules; never pick version merely because “a timestamp looks newer”.
- Snapshots must not be altered during retries/restarts; if changes occur, enforce explicit `JobInstance`/reprocessing policies.

### 8.1. Idempotent SQL Writer with Version Guard

~~~sql
INSERT INTO normalized_event(event_id, source_version, amount)
VALUES (:eventId, :sourceVersion, :amount)
ON CONFLICT (event_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE normalized_event.source_version < EXCLUDED.source_version;
~~~

When the same or older version is replayed, PostgreSQL may report **0 updated rows**. That is valid behavior, though it does not prove same-version payloads match. Check conflicts per business rules.

### 8.2. `JdbcBatchItemWriter` Using the Business Transaction's DataSource

~~~java
@Bean
public JdbcBatchItemWriter<SnapshotRow> resultWriter(
        @Qualifier("businessDataSource") DataSource ds) {

    return new JdbcBatchItemWriterBuilder<SnapshotRow>()
            .dataSource(ds)
            .sql("""
                INSERT INTO normalized_event(
                    event_id, source_version, amount)
                VALUES (:eventId, :sourceVersion, :amount)
                ON CONFLICT (event_id)
                DO UPDATE SET
                    source_version = EXCLUDED.source_version,
                    amount = EXCLUDED.amount
                WHERE normalized_event.source_version
                      < EXCLUDED.source_version
                """)
            .itemSqlParameterSourceProvider(row ->
                    new MapSqlParameterSource()
                        .addValue("eventId", row.eventId())
                        .addValue("sourceVersion", row.sourceVersion())
                        .addValue("amount", row.amount()))
            .assertUpdates(false)
            .build();
}
~~~

`SnapshotRow` is an application-supplied record/class; imports for `JdbcBatchItemWriter`, builder, `MapSqlParameterSource`, `@Bean`, and `@Qualifier` must exist in the app. `assertUpdates(false)` permits no-ops when replaying the same version; with default assertions enabled, an idempotent no-op item can be flagged as a writer error. This writer's existence **does not replace a datasource-matched transaction manager** or payload-conflict checks.

### 8.3. Why Upsert Does Not Solve Every Case

A financial workflow requires “adding amount to balance”. If retries execute `UPDATE balance = balance + :amount`, replays will **add twice**. Never consider additive code idempotent simply because it runs in a transaction.

Solutions include a **unique `event_id` ledger** updating balance in the same business transaction after checking whether the record was already applied, or computing deterministic results from the snapshot and upserting by version. When business effects live in an HTTP service, use stable idempotency keys or reconciliation with that system.

## 9. Reader Checkpoints: Snapshots, Ordering, and Restarts

A stateful reader must be managed via `ItemStream` for Spring Batch to persist restart state.

~~~java
@Bean
@StepScope
public JdbcCursorItemReader<SnapshotRow> snapshotReader(
        @Qualifier("sourceDataSource") DataSource ds,
        @Value("#{jobParameters['snapshotId']}")
            String snapshotId,
        @Value("#{stepExecutionContext['startInclusive']}")
            Long start,
        @Value("#{stepExecutionContext['endExclusive']}")
            Long end) {

    return new JdbcCursorItemReaderBuilder<SnapshotRow>()
            .name("snapshotReader")
            .dataSource(ds)
            .sql("""
                SELECT event_id, source_version, amount
                FROM source_snapshot
                WHERE snapshot_id = ?
                  AND event_id >= ?
                  AND event_id < ?
                ORDER BY event_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotId);
                ps.setLong(2, start);
                ps.setLong(3, end);
            })
            .rowMapper((rs, n) -> new SnapshotRow(
                rs.getLong("event_id"),
                rs.getLong("source_version"),
                rs.getBigDecimal("amount")))
            .fetchSize(500)
            .saveState(true)
            .build();
}
~~~

This example requires the `SnapshotRow` record, Spring beans, and imports. If `sourceDataSource` differs from the business datasource, the reader does not automatically join the business DB's local transaction; the input snapshot must remain stable per `JobInstance`.

### 9.1. Why Half-Open Ranges Matter

Two workers use:

~~~text
range-0000: [1,100001)
range-0001: [100001,200001)
~~~

The predicate `id >= start AND id < end` avoids boundary overlap. Using `BETWEEN start AND end` puts boundary IDs in both partitions because `BETWEEN` is inclusive.

On restart, never recompute `MAX(event_id)`, change `gridSize`, rename the worker step, or pull a fresh file list that diverges from checkpoint history.

### 9.2. `ItemStream` Checkpoints Do Not Guarantee Exactly-Once

Readers can restore saved offsets, yet:

- Business DB committed while metadata lagged: reader may replay items.
- Metadata advanced while business DB did not commit: reader may skip items.
- Mutable source: the same offset can point to a different record.
- Cursor/transaction semantics differ across JDBC, file, and broker readers.
- Multi-threaded steps with shared state and out-of-order commits are trickier than partitioned worker steps.

Checkpoints are a **technical progress-recovery mechanism** that must pair with business idempotency and data-completeness checks.

## 10. Isolation Levels and Concurrent `JobInstance` Creation

`JobRepository` must prevent two processes from accidentally creating/running **the same `JobInstance`** concurrently. Spring Batch's JDBC repository uses transaction advice around CRUD methods, with dedicated isolation for `create*` operations.

Spring Batch 5.2 example:

~~~java
@Configuration
@EnableBatchProcessing(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTxManager",
        isolationLevelForCreate = "SERIALIZABLE")
public class RepositoryIsolationConfig {
    // DataSource + PlatformTransactionManager beans configured separately.
}
~~~

Spring Batch documentation notes default isolation for repository `create*` is typically `SERIALIZABLE`. In some databases/workloads, `READ_COMMITTED` may suffice if concurrent `JobInstance` creation and unique constraints are verified; **changing isolation must be backed by concurrent multi-launch tests**, not just benchmark lock reduction.

### 10.1. Repository Create Isolation Differs from Chunk Isolation

| Parameter | Applies to | Purpose |
| --- | --- | --- |
| `isolationLevelForCreate` | Repository transaction creating `JobInstance`/`JobExecution` | Prevents races when two launchers create the same instance simultaneously |
| `transactionAttribute(...isolation...)` on Step | Chunk work transactions | DB consistency/locks for business operations |
| Remote worker database isolation | Worker transactions | Cannot be inferred from manager repository |
| Identifying `JobParameters` | Logical `JobInstance` identity | Not transaction isolation |

Never raise all chunk isolation to `SERIALIZABLE` merely because repository create uses it; multiple workers can suffer deadlocks/serialization retries and plummeting throughput.

### 10.2. `JobParameters`: Identifying vs. Non-Identifying

A `JobInstance` is identified by job name plus **identifying `JobParameters`**. Adding a fresh `run.id` on rerun can create a **different `JobInstance`**, rather than restarting the failed `JobInstance`.

~~~text
JobInstance A:
  jobName = settlementJob
  snapshotId = v42 (identifying)
  businessDate = 2026-11-25 (identifying)

JobExecution 1001: FAILED
JobExecution 1002: RESTART -> same JobInstance A

If snapshotId changes or an identifying run.id is added:
  JobInstance B -> lacks A's completed-worker history
~~~

During recovery, use `JobOperator`/launcher restart APIs and preserve identifying parameters. Never use a fresh start to bypass `FAILED` status if it causes the entire dataset to reprocess.


## 11. Coordinating `JobRepository` in a Partitioned Step

A partitioned step has a **manager `StepExecution`** and **worker `StepExecution`s**. The manager splits inputs into partition keys and `ExecutionContext`s; `PartitionHandler` runs the workers. Each worker has its own chunk transactions and checkpoints.

~~~mermaid
flowchart TB
    J["JobInstance(snapshot=v42)"] --> MS["Manager StepExecution"]
    MS --> PH["PartitionHandler"]
    PH --> W0["worker:range-0000"]
    PH --> W1["worker:range-0001"]
    PH --> W2["worker:range-0002"]
    W0 --> C0["COMMIT own chunks"]
    W1 --> C1["COMMIT own chunks"]
    W2 --> C2["COMMIT own chunks"]
    W0 --> JR[("JobRepository")]
    W1 --> JR
    W2 --> JR
    MS --> JR
~~~

A chunk rolling back in `range-0001` **does not** roll back chunks already committed in `range-0000` or `range-0002`. If worker `range-0001` ultimately ends `FAILED`, the manager/job may fail even though other partitions hold durable outputs.

### 11.1. Local Partitioning with a Shared Repository

~~~java
@Bean("workerStep")
public Step workerStep(
        JobRepository repository,
        @Qualifier("businessTxManager")
            PlatformTransactionManager businessTx,
        ItemReader<SnapshotRow> reader,
        ItemWriter<SnapshotRow> writer) {

    return new StepBuilder("workerStep", repository)
            .<SnapshotRow, SnapshotRow>chunk(250, businessTx)
            .reader(reader)
            .writer(writer)
            .build();
}

@Bean("managerStep")
public Step managerStep(
        JobRepository repository,
        Partitioner partitioner,
        @Qualifier("workerStep") Step worker,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("managerStep", repository)
            .partitioner("workerStep", partitioner)
            .step(worker)
            .gridSize(24)
            .taskExecutor(executor)
            .build();
}
~~~

These are illustrative bean methods; `Partitioner`, `TaskExecutor`, Spring imports, and datasource setup must be supplied. `gridSize(24)` is a hint to the partitioner, **not necessarily 24 threads**. If an immutable manifest creates 40 partitions, logical partition count can differ from the hint.

**Key takeaway:** every worker uses the injected `JobRepository` to save checkpoints. Business chunk work uses `businessTxManager`. If the repository sits on a different datasource, the two writes **are not automatically atomic** just because the same Java `JobRepository` object was passed to `StepBuilder`.

### 11.2. Partition Identity and `PartitionNameProvider`

~~~text
snapshot=v42
  workerStep:range-0000 => [1,100001)
  workerStep:range-0001 => [100001,200001)
  workerStep:range-0002 => [200001,300001)
~~~

On restart, the splitter matches worker step/partition names against historical metadata. Therefore:

- Use stable partition keys; never generate fresh UUIDs.
- Keep the source manifest and ranges non-overlapping.
- Never recompute `MAX(id)` or re-split partition counts by new pod counts.
- `PartitionNameProvider#getPartitionNames(...)` can retrieve **all names from the original manifest** to optimize restarts; the splitter decides which partitions need to run from `JobRepository`.
- Readers use `@StepScope` and each worker's own `ExecutionContext`; avoid sharing reader state across chunk threads.

### 11.3. Restarting Incomplete Partitions

~~~text
JobExecution #700:
  workerStep:range-0000 COMPLETED
  workerStep:range-0001 FAILED
  workerStep:range-0002 COMPLETED

JobExecution #701 (same JobInstance):
  workerStep:range-0001 is considered for re-execution
  range-0000 and range-0002 do not rerun by default
~~~

Conditions: consistent metadata, unchanged names, no policy forcing completed steps to rerun, and no old worker still running. When the repository uses a DB distinct from the writer, perform extra reconciliation before restart because metadata may lag behind business commits.

## 12. Post-Crash Repository Status Does Not Fully Reflect Business State

| Status | Common meaning | Right action |
| --- | --- | --- |
| `STARTING` | Execution created but not fully started | Check launcher/worker |
| `STARTED` | Metadata shows execution running | Never assume worker is dead just from lost connectivity |
| `COMPLETED` | Step/Job finished technically | Reconcile business outputs before publishing |
| `FAILED` | Framework recorded failure | Inspect checkpoints, committed data, and retry/restart |
| `STOPPING` | Stop requested | Monitor graceful shutdown |
| `STOPPED` | Coordinated stop completed | Evaluate restart preconditions |
| `UNKNOWN` | State cannot be determined reliably | Investigate; never edit metadata arbitrarily |

When a remote worker receives `SIGKILL` or its node loses power, it has **no chance** to update `StepExecution` to `FAILED`. `JobRepository` can keep showing `STARTED` even after the process died.

### 12.1. Never Edit `BATCH_*` to Force Completed

~~~sql
-- ANTI-PATTERN, DO NOT EXECUTE:
UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'COMPLETED'
WHERE STEP_EXECUTION_ID = :id;
~~~

Changing status via SQL does not materialize missing business rows, does not fix reader checkpoints, and can break optimistic-locking versions. When metadata is `STARTED`/`UNKNOWN`, check worker liveness, DB commits, brokers, logs, and snapshots before deciding recovery.

### 12.2. Optimistic Locking Is Not Distributed Fencing

Spring Batch repositories use version fields and optimistic locking to catch inconsistent metadata updates. However, metadata optimistic locking **does not stop a stale worker** from continuing to send HTTP charges, write files, or commit a JDBC writer on another resource.

If the manager loses contact with worker A while A is still running, launching worker B on the same partition can cause double execution. Use liveness checks, leases/fencing where needed, and business idempotency.

## 13. Remote Partitioning and Shared Metadata

Remote partitioning scales worker `StepExecution`s across multiple JVMs/pods. The manager sends `StepExecutionRequest`; workers receive and execute with the right repository/context.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant W as Worker JVM
    participant B as Business DB
    participant R as JobRepository
    M->>R: Create worker StepExecutions
    M->>Q: StepExecutionRequest
    Q->>W: Deliver request
    W->>R: Load StepExecution / ExecutionContext
    W->>B: Process chunk + COMMIT
    W->>R: Update checkpoint/status
    Note over W,Q: Worker crashes before reply or ACK
    W--xM: Reply never reaches manager
    Note over M,Q: Timeout does not prove business did not commit
~~~

If any worker accidentally points to a different `JobRepository` schema, it may fail to find `StepExecution` or update the wrong metadata. Workers must agree on:

1. Metadata JDBC URL/schema/table prefix.
2. Transaction manager/isolation and resource policies.
3. Spring Batch version and `ExecutionContext` serializer.
4. Job/Step names, identifying `JobParameters`, and partition keys.
5. Schema migrations, permissions, and connection pools.
6. Correlation IDs and broker request/reply contracts.
7. Graceful stop, retries, and timeouts.

A local transaction **is not sent over messages**. A shared repository is persisted coordination, not a distributed transaction spanning all remote workers.

### 13.1. Three Signals That Cannot Substitute for Each Other

| Signal | Indicates | Does NOT prove |
| --- | --- | --- |
| Broker ACK | Message acknowledged per transport policy | Business DB committed or manager got reply |
| Worker reply success | Worker sent execution result | Downstream API side effect occurred once |
| `StepExecution.COMPLETED` | Repository persisted technical completion | Independent business output reconciled |
| Business row with key/version | Writer persisted business effect | Checkpoint reflects that commit |
| Outbox marked `SENT` | Dispatcher recorded send | Consumer applied exactly once |

When ACKs/replies are lost, never blindly resend worker requests if the old worker could still be active. Verify `StepExecution`, liveness, and business data before recovering.

### 13.2. Remote Chunking Has Different Checkpoints

In **remote chunking**, the manager reads items and sends chunk requests to workers; in **remote partitioning**, workers read their own shards. Both can experience redelivery after broker/worker crashes, yet where reader state lives and how metadata is saved differ.

Never copy retry protocols between the two models without inspecting transaction boundaries, request correlation, replies/ACKs, and ownership.

## 14. `@Transactional`, Propagation, and Resource Separation

A reader/processor/writer callback normally runs inside the chunk transaction. If a callback calls a `@Transactional` service, the outcome depends on **selected manager and propagation**.

| Service/callback | When chunk is transactional | Risk |
| --- | --- | --- |
| `@Transactional("businessTxManager")` + `REQUIRED` | May join the same chunk TX | Suitable if resources match |
| `REQUIRES_NEW` same manager | Opens new TX, suspends outer | Inner commit survives even if chunk rolls back; may need extra connection |
| `@Transactional("auditTxManager")` | May open a different transaction domain | Audit commits independently of business |
| `NOT_SUPPORTED` | Suspends matching TX | Does not automatically release outer transaction locks |
| `@Async` | New thread does not inherit imperative TX | Side effect can happen before commit and be lost on crash |
| Direct broker send from writer | Broker outside JDBC transaction | Message can publish while DB rolls back |

### 14.1. Dedupe Marker Inside `REQUIRES_NEW` Corrupts Data

~~~java
@Transactional(
        transactionManager = "businessTxManager",
        propagation = Propagation.REQUIRES_NEW)
public void markApplied(long itemId) {
    auditDao.insertAppliedMarker(itemId);
}
~~~

If invoked inside an outer chunk's writer, this method can commit the marker independently. If the outer chunk then rolls back, the “applied” marker **still persists** while business data never committed. A restart seeing the marker and skipping the item will **lose data**.

If a marker protects idempotency, commit it **in the same transaction/resource as the business write**, or build an explicit durable workflow.

### 14.2. Proxy Boundaries, Exceptions, and Transaction Timeouts

- In default proxy mode, `this.helper()` within the same bean bypasses `@Transactional` because it skips the Spring proxy.
- By default `@Transactional` rolls back on `RuntimeException`/`Error`; checked exceptions may need `rollbackFor`.
- Catching and swallowing exceptions can make the interceptor treat the method as successful and commit.
- Transaction timeouts do not abort blocking HTTP calls by default; configure HTTP client deadlines.
- A `@Transactional` selecting the wrong manager can leave writers on another datasource uncommitted/unrolled-back.

Never verify solely via unit tests with mocked managers; run integration tests against real resources.

## 15. Writing DB and Publishing Broker: Use Outbox, Not Checkpoints as a Queue

Calling broker send inside `ItemWriter` before chunk commit is a **dual-write problem**:

~~~text
BEGIN business DB TX
UPDATE order_projection
broker.publish("ORDER_READY")   -- message may already have reached consumer
ROLLBACK business DB            -- broker event does not roll back with JDBC
~~~

Conversely, if the DB commits and the process crashes **before** publishing, downstream may never receive the event.

**Transactional outbox** places the intent to publish and the business write in the same local DB transaction, and a dispatcher publishes after commit:

~~~mermaid
sequenceDiagram
    participant S as Spring Batch Writer
    participant D as Business DB
    participant X as Outbox Dispatcher
    participant Q as Broker
    S->>D: BEGIN
    S->>D: UPSERT business result
    S->>D: INSERT outbox event
    S->>D: COMMIT
    X->>D: Claim pending event; COMMIT
    X->>Q: Publish outside DB TX
    Q-->>X: Confirm
    X->>D: Mark SENT; COMMIT
    Note over X,Q: Crash after publish before SENT => may resend
~~~

### 15.1. Outbox SQL on the Same Business DataSource

~~~sql
CREATE TABLE normalized_event_outbox (
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'NEW',
    PRIMARY KEY(event_id, source_version, event_type)
);

-- Inside the SAME business chunk transaction as normalized_event:
INSERT INTO normalized_event_outbox(
    event_id, source_version, event_type, payload)
VALUES (
    :eventId, :sourceVersion,
    'EVENT_NORMALIZED', CAST(:payload AS jsonb))
ON CONFLICT (event_id, source_version, event_type)
DO NOTHING;
~~~

An outbox on a different datasource from the business write **is not atomic** just for being in the same Java method. The dispatcher should claim and commit prior to the network call rather than holding JDBC locks while waiting on the broker. Consumers need inbox/deduplication by stable event ID because publishing can repeat after crashes.

### 15.2. Is an `AFTER_COMMIT` Callback Enough?

`@TransactionalEventListener(phase=AFTER_COMMIT)` or transaction synchronization invokes handlers after DB commit while the JVM stays alive, yet **does not guarantee durable delivery** if the JVM dies right after commit. Only a durable outbox row or equivalent mechanism protects that failure window.

`BATCH_STEP_EXECUTION_CONTEXT` does not replace an outbox. It holds framework **checkpoints**, not a business message queue designed for millions of events, retries/DLQs, and downstream payloads.


## 16. Single Local Transaction, JTA/XA, or Eventual Consistency?

| Architecture | Guarantee | Strengths | Costs/risks |
| --- | --- | --- | --- |
| Repository + business share JDBC datasource/manager | Can commit in **one local DB transaction** if both enlist properly | Shrinks checkpoint/business gap | Shared DB load, metadata contention |
| Separate repository DB + separate business DB | Two independent local commits | Isolates data, permissions, and ops | Replay/missing items when metadata and output skew |
| JTA/XA with XA-capable resources | Global two-phase commit when properly enlisted | Stronger atomicity across supported resources | Coordinator/recovery, in-doubt states, longer locks, overhead |
| Business DB + transactional outbox | Atomic business result + **intent to send** in DB | Durable event recovery, fits brokers/APIs | Eventual delivery, consumer dedupe |
| Durable work ledger + idempotency | Recovery per business operation | Flexible with HTTP/external services | State machines, leases, reconciliation |
| Saga/compensation | Independent transactions with compensating steps | Avoids forcing XA on every resource | Complex compensation logic and intermediate states |

### 16.1. JTA/XA Is More Than Swapping a Bean

To make metadata DB A and business DB B atomic:

1. Have a real **global transaction coordinator** with recovery logs.
2. Both datasources must be XA-capable and enlisted in **the same global transaction**.
3. `JobRepository` advice and Step transactions must use matching transaction coordination.
4. Drivers, connection pools, isolation levels, and timeouts must support XA.
5. Test coordinator crashes, in-doubt states, and heuristic outcomes.
6. Benchmark two-phase commit, lock durations, and throughput at peak load.

`JtaTransactionManager` does not automatically turn an ordinary JDBC `DataSource` into an XA resource. HTTP APIs, file outputs, and many broker setups do not participate in XA, still requiring outbox/idempotency or other protocols.

### 16.2. `ChainedTransactionManager` Does Not Create Atomicity

A chain commits manager A and then manager B with no prepare phase. If A commits and B fails, A cannot simply be rolled back afterward. Never treat chained local transactions or transaction synchronization as an XA substitute when business rules require atomic cross-resource commits.

**Rule:** identify which resources must commit together, whether they share a local transaction/XA, and how any remaining partial outcomes are recovered.

## 17. `JobRepository` Under Heavy Load: Locks and Resource Pools

Scaling from 4 to 64 workers increases `StepExecution`s and chunk commits. The metadata DB can become a bottleneck via locks, connection acquisition, or IOPS even when the business writer has plenty of headroom.

### 17.1. Estimating Metadata Update Rate

Suppose 32 worker `StepExecution`s run concurrently, each committing an average of 10 chunks/s:

\[
R_{\mathrm{chunk}}=32\times10=320\ \text{chunk commits/s}.
\]

**Do not equate** 320 chunk commits/s with exactly 320 metadata SQL statements/s. A single chunk can update `StepExecution`, `ExecutionContext` when dirty, and run other callbacks; exact SQL counts depend on implementation. Measure the real `JobRepository` DB.

### 17.2. Chunk Size vs. Partition Count

| Increasing parameter | Possible benefit | Risks |
| --- | --- | --- |
| Chunk size `K` | Fewer commits/metadata updates | Longer transactions, locks, rollback scope, heap |
| Partition count `P` | Reduces skew and creates work units | `StepExecution` metadata, startup/reader overhead |
| Worker concurrency `C` | Hides I/O waits, raises CPU utilization | Business/`JobRepository` pool contention, retry storms |
| Repository JDBC pool | Lowers pending waits if DB has headroom | DB lock/IOPS saturation if already maxed |
| Business JDBC pool | Conditionally lowers acquire waits | Raises DB CPU, locks, contention |
| Repository create isolation | Controls job-launch races | Too strict hurts locks; too weak allows races |

For example, 20 million records with `chunk(200)` corresponds to roughly **100,000 ideal chunk commits** (excluding retries/skips/partial chunks). Raising to chunk 2,000 cuts ideal commits roughly tenfold while holding locks/heap longer. Benchmark with failures and restarts, not just clean runs.

### 17.3. Cluster-Wide Connection Budget

Eight worker pods, each with a Hikari max of 12 business connections; manager max 8:

\[
C_{\mathrm{configured}}=8\times12+8=104.
\]

This is the configured ceiling of the hypothetical group, not active connections. If the metadata DB is separate, it has its own connection budget; if sharing a server, CPU/IOPS load still adds up. `JdbcCursorItemReader` may hold a separate cursor connection alongside the writer chunk connection depending on driver/config.

### 17.4. Splitting the Metadata DB Alters the Recovery Contract

It can isolate IOPS, backups, permissions, and capacity, yet shifts the topology **from one shared local transaction to two local commits** if previously shared.

Before deploying, require idempotent writers, immutable source snapshots, fault tests between business commit and metadata update, reconciliation detecting missing keys, and `JobRepository` HA/backups. A metadata DB outage while the business DB stays healthy **must never silently ignore checkpoint failures**.

## 18. SQL for Reading Metadata and Reconciling Business Outputs

The SQL queries below are **read-only diagnostics** only. Never use SQL to manually alter `BATCH_*` statuses.

### 18.1. `StepExecution` History Within a `JobInstance`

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
    se.START_TIME,
    se.END_TIME,
    se.VERSION
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY se.STEP_NAME, se.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
~~~

With partitioning, the same logical partition name can appear across `JobExecution`s. `VERSION` here is optimistic-locking metadata, **not** the business source version.

Never sum `READ_COUNT` across all executions to count unique items: retries/restarts can re-read the same records.

### 18.2. Viewing `JobExecution`s and Statuses

~~~sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    STATUS,
    EXIT_CODE,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_INSTANCE_ID = :jobInstanceId
ORDER BY JOB_EXECUTION_ID;
~~~

Multiple `JobExecution`s under one `JobInstance` may reflect restarts. If similar `JobInstance`s exist, inspect identifying `JobParameters`, especially `snapshotId` and `run.id`.

### 18.3. Reconciliation by Business Key and Version

~~~sql
SELECT s.event_id, s.source_version
FROM source_snapshot s
LEFT JOIN normalized_event o
       ON o.event_id = s.event_id
      AND o.source_version = s.source_version
WHERE s.snapshot_id = :snapshotId
  AND o.event_id IS NULL;
~~~

This query finds source rows lacking an output at the matching version. **Limitation:** if `normalized_event` stores only the latest version from a later snapshot, this query can flag false gaps under an unsuitable retention model. To verify individual snapshots accurately, store output/audit keyed by `snapshot_id` or a versioned ledger.

### 18.4. Counts and Totals Are Only Partial Evidence

~~~sql
SELECT COUNT(*) AS expected_count,
       COALESCE(SUM(amount), 0) AS expected_amount
FROM source_snapshot
WHERE snapshot_id = :snapshotId;

SELECT COUNT(*) AS output_count,
       COALESCE(SUM(amount), 0) AS output_amount
FROM normalized_event
WHERE event_id IN (
    SELECT event_id FROM source_snapshot
    WHERE snapshot_id = :snapshotId
);
~~~

Matching counts/totals **do not prove** zero missing or duplicate records; one missing row and one duplicate can cancel out. Check unique business keys, source versions, domain invariants, and independent aggregates.

### 18.5. Two Databases Cannot Be Joined Directly by Default

When metadata and business reside in two databases:

1. Query `JobInstance`/`StepExecution` metadata from the repository DB.
2. Query output keys/versions/totals from the business DB.
3. Query the expected set from the immutable source snapshot.
4. Reconcile by `snapshotId` inside an audited read-only tool.
5. For mismatches, classify checkpoint behind, checkpoint ahead, or uncertain commit outcome.
6. Never mark a job `COMPLETED` merely because counts on both sides “look similar”.

## 19. Integration Testing: Proving Contracts Against Real Resources

Do not merely mock `PlatformTransactionManager` and assert rollback was called. Meaningful tests inspect **database outputs** and **`JobRepository` metadata** on both sides of the commit.

| Scenario | Fault injection | What it proves |
| --- | --- | --- |
| Shared datasource/manager | Throw between writer and commit | Uncommitted business rows + checkpoint roll back together |
| Earlier chunks committed | Fail on 6th chunk | Chunks 1–5 remain; chunk 6 leaves no partial commit |
| Two datasources | Kill at business commit/metadata update | Exposes crash windows; clean recovery |
| Ambiguous commit outcome | Drop JDBC connection right at commit | Business key reconciliation before retry |
| Repository DB disconnected | Block metadata DB | Step fails clearly; never falsely marked completed |
| Duplicate job launch | Two launchers with identical identifying params | Repository isolation/uniqueness works |
| Reader snapshot drift | Mutate source between executions | Fails closed; never resumes wrongly |
| Partition plan drift | Change keys/ranges | Detects or rejects altered plan |
| Partition `FAILED` | One worker fails, others `COMPLETED` | Only needed slice restarts |
| Remote worker crash | Kill after DB commit before reply | Idempotent writer handles redelivery |
| Remote worker A still running | Start worker B on same partition | Ownership/fencing or protocol prevents double effects |
| Outbox dispatcher crash | Kill after publish before `SENT` | Consumer inbox/dedupe works |
| Wrong transaction manager | Writer on datasource B, Step manager A | Integration test catches broken rollback |
| Concurrency | 1/4/8/16 workers | Correctness + committed throughput + locks |

### 19.1. Testing a Single Shared-Transaction DataSource

~~~text
Given:
  snapshot v42 has 1,000 items, chunk size=100;
  output empty; repository and writer share datasource/manager.

When:
  chunks #1 and #2 commit;
  chunk #3 writes partially then throws RuntimeException before commit.

Then:
  output contains exactly the 2 committed chunks;
  chunk #3 leaves zero partial rows;
  checkpoint does not advance past chunk #3;
  StepExecution records proper rollback/failure state.
~~~

### 19.2. Testing Two-DataSource Replay and Missing Rows

~~~text
Given:
  batchDataSource and businessDataSource are separate;
  same immutable snapshot and writer upserting by event_id/version.

When:
  simulate business COMMIT with stale checkpoint,
  then restart the same JobInstance.

Then:
  items may be replayed;
  writer produces zero duplicate business effects;
  final output == clean-run reference.

Also test:
  checkpoint advanced yet business output missing.
  Reconciliation detects missing business keys,
  recovery never silently marks completed.
~~~

Testing right at real commit boundaries can be hard to make deterministic; use a DB/network fault-injection harness or controlled hooks at crash points. Never claim full verification when you only have unit tests mocking services.

### 19.3. Concurrent Launch Isolation

Have two processes launch the same Job name + identifying parameters nearly simultaneously. The repository/DB must prevent invalid duplicate active executions. Observe constraints/exceptions and transaction behavior before relaxing default `SERIALIZABLE` to a weaker isolation level.


## 20. Runbook When `JobRepository` and Business Data Disagree

An operational runbook can follow this sequence:

1. **Hold output publication**: never push unreconciled data to billing or reporting systems.
2. **Capture identity**: record job name, `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, snapshot ID, and partition key.
3. **Verify liveness**: check which manager/workers are still running, especially remote workers still `STARTED`.
4. **Map resources**: identify which **datasource/transaction manager** `JobRepository` and the business writer use, and whether they share a local TX.
5. **Inspect metadata history**: status, commit/rollback counters, persisted checkpoints/`ExecutionContext`.
6. **Verify business output**: committed keys/versions, duplicate conflicts, incomplete chunks, and external side effects.
7. **Classify failure window**: checkpoint behind business, checkpoint ahead of business, unknown commit, or source snapshot drift.
8. **Find root cause**: metadata DB outage, deadlock, JDBC timeout, stale `StepExecution`, broker redelivery, or misconfiguration.
9. **Verify partition plan**: names and ranges match the initial run without overlap.
10. **Choose verified recovery**: restart the right `JobInstance` when replay is safe; for missing rows from checkpoint-ahead failures, run controlled repair/reprocessing by business keys.
11. **Never edit `BATCH_*` directly** to hide errors; follow an audited change procedure if metadata repair is strictly unavoidable.
12. **Reproduce with fault tests on staging** for similar scenarios; check worker generations and outputs.
13. **Reconcile again before publishing**: key sets, source versions, totals, and external operation IDs.
14. **Update incident notes and alerts**: add metrics tracking commit/metadata lag and SLA headroom.

### 20.1. Incident Example: Metadata Behind Business

~~~text
snapshot=v42; partition=workerStep:range-0017

09:00:00  Chunk A begins
09:00:01  Business DB A writes 250 items, COMMIT
09:00:01  Repository DB B has not persisted new checkpoint yet
09:00:01  JVM crash
09:05:00  Restart same JobInstance
09:05:01  Reader re-reads 250 items
~~~

In this state, **idempotent upserts** by event ID/version can prevent double writes on reader replay. Also check for conflicting payloads at the same version and inspect any emitted external side effects.

### 20.2. Incident Example: Metadata Ahead of Business

~~~text
snapshot=v42; partition=workerStep:range-0017

09:00:00  Chunk B begins
09:00:01  Metadata DB B records state advanced past item #500
09:00:01  Business DB A rolls back chunk due to connection failure
09:05:00  Reader restarts from state past #500
~~~

Without reconciliation, uncommitted items can be missed. **An idempotent writer cannot materialize a row for an item that is never read again.** Use durable audits/ledgers or snapshot-based reprocessing strategies to detect and repair missing keys. Avoid manually patching reader offsets without aligning output and repository state.

## 21. Common Misconceptions

| Claim | Correction |
| --- | --- |
| “A Step with `JobRepository` makes metadata and data atomic.” | Only when they genuinely share transaction resources/coordination. |
| “Two datasources pointing to one PostgreSQL server share one TX.” | Two connections/managers can commit independently. |
| “Step manager equals repository manager by default in all setups.” | They are two separate dependencies; check actual beans. |
| “`JobRepository.updateExecutionContext` before COMMIT is always safe.” | Two local transactions still have a crash window. |
| “`readCount` of 1 million means 1 million unique records processed.” | Retries/restarts can re-read and roll back. |
| “If business commits and metadata fails, Spring Batch sees the DB.” | Repository does not inspect out-of-transaction resources automatically. |
| “Idempotent writers also fix missing rows from checkpoint-ahead.” | They prevent duplicates on replay; they do not synthesize skipped items. |
| “Metadata `COMPLETED` means zero duplicate external effects.” | Reconcile business keys and broker/API operations. |
| “Using `REQUIRES_NEW` in a writer makes checkpoints stronger.” | Independent inner commits can break chunk atomicity. |
| “`@Async` runs after DB commit and survives crashes.” | Neither carries transactions nor provides durability. |
| “Outbox rows belong in `JobRepository` `ExecutionContext`.” | Context holds framework checkpoints, not business event queues. |
| “To restart a `JobInstance`, just increment `run.id`.” | New identifying params can create a different `JobInstance`. |
| “`SERIALIZABLE` for `create*` means chunks are `SERIALIZABLE` too.” | Repository create isolation differs from chunk isolation. |
| “64 partitions means 64 worker threads and 64 JDBC connections.” | `gridSize`, worker count, and pools are separate limits. |
| “Worker lost reply means it did not commit.” | Worker may have committed before losing ACK/reply. |
| “Updating `BATCH_STEP_EXECUTION` status to `COMPLETED` recovers it.” | Does not fix business output, checkpoints, or locking contracts. |
| “Having a JTA bean means both DBs are XA.” | Requires XA factories, coordinator, and real enlistment. |
| “Publisher confirm means the consumer applied once.” | Publish/ACK differs from business idempotency. |

## 22. Deployment and Operations Checklist

- [ ] Identified exact `DataSource` and `PlatformTransactionManager` for `JobRepository`.
- [ ] Identified transaction manager for every chunk/tasklet Step.
- [ ] Business writers genuinely enlist in the resource-matched transaction manager.
- [ ] Explicitly know whether metadata and business share one local TX or make two independent commits.
- [ ] `@EnableBatchProcessing`/Spring Boot auto-configuration does not create unintended repository beans.
- [ ] Schema, table prefix, `ExecutionContext` serializer, and Spring Batch version are aligned.
- [ ] Readers have stable `ItemStream`/checkpoints and immutable source snapshots.
- [ ] Identifying `JobParameters` for `JobInstance` are locked before the first run.
- [ ] Partition keys/`ExecutionContext`/manifests never mutate on restart.
- [ ] Remote workers share the right metadata repository and two generations never write the same partition.
- [ ] `@Transactional` callbacks use the right manager, proxy, and propagation.
- [ ] Writers are idempotent with unique business keys/versions and conflict detection.
- [ ] Reconciliation detects **both duplicates and missing rows** between source and output.
- [ ] External API/broker/file side effects use idempotency/outbox/inbox or compensation.
- [ ] `JobRepository.create*` isolation tested under concurrent launches.
- [ ] Metadata tables are never used as message queues/payload stores.
- [ ] Chunk size and worker concurrency benchmarked with `JobRepository` contention.
- [ ] Total JDBC connection pools summed across all manager/worker pods.
- [ ] Tested rollback/commit failures on real databases.
- [ ] Tested business commit–metadata lag and metadata ahead–business rollback.
- [ ] Tested remote redelivery, worker crashes, and lost replies.
- [ ] Dashboards monitor `JobRepository` latency, pending pools, rollback counts, and committed throughput.
- [ ] Runbooks handle `STARTED`/`UNKNOWN` without manually editing `BATCH_*`.
- [ ] Business outputs publish only after reconciliation passes.
- [ ] SLAs include recovery buffer for metadata DB outages.

## 23. Self-Check Questions

1. What metadata does `JobRepository` store, and why cannot it be treated as the business DB?
2. When `StepBuilder.chunk(250, businessTx)` takes a manager different from the repository manager, is a single shared local commit still guaranteed?
3. Why is updating metadata “right before commit” insufficient to guarantee atomicity across two datasources?
4. If the business DB commits yet the repository checkpoint stays old, what can a restart do?
5. If the repository checkpoint advances while the business DB rolls back, why is an idempotent upsert insufficient?
6. Do two pools pointing to the same JDBC URL form one transaction?
7. Which component's manager does `@EnableBatchProcessing(dataSourceRef,transactionManagerRef)` configure?
8. When using `@Transactional("auditTxManager")` inside a business chunk's writer, what must you watch out for?
9. How can `REQUIRES_NEW` cause a dedupe marker to commit while business data rolls back?
10. Why must `JobInstance` identifying parameters remain stable across restarts?
11. When `gridSize` or partition names change between restarts, what risk does the splitter face?
12. What scenario does repository `create*` isolation prevent?
13. Why should you not sum `READ_COUNT` across `JobExecution`s to count unique source records?
14. A remote worker commits to the DB and loses its reply; can you assume the partition was not processed?
15. Does `@TransactionalEventListener(AFTER_COMMIT)` guarantee an event is never lost after a JVM crash?
16. Which database must an outbox reside in to be atomic with the business writer?
17. Why do outbox dispatchers and consumers still need deduplication?
18. When should you consider XA instead of an outbox? What resources and infrastructure are needed?
19. A `JobExecution` finishes `COMPLETED`, yet business source/version counts diverge: can you publish the output?
20. Which test confirms a shared datasource/manager actually rolls back metadata and writer together?
21. Which metrics warn that `JobRepository` has become a bottleneck as workers scale up?
22. Why should you never manually edit `BATCH_STEP_EXECUTION.STATUS` to force a restart?

**Hints:** (1) Job/Step executions, contexts, statuses/counters; does not govern all business side effects. (2) No, when resources/managers differ. (3) Pre-commit callback ordering is not a distributed atomic commit. (4) Reprocesses already-written chunks; needs idempotency. (5) Reader may skip missing items. (6) Not automatically. (7) Repository datasource/manager. (8) Audit commits independently. (9) Inner TX commits before outer rollback. (10) Preserves `JobInstance` and checkpoint history. (11) Lost context mapping / duplicate or skipped reads. (12) Two launchers creating the same instance simultaneously. (13) Retries/restarts can re-read. (14) No; DB may already have committed. (15) No; needs a durable outbox. (16) Same transactional datasource/manager as business output. (17) Publishing can repeat after crashes before marking `SENT`. (18) XA-capable resources + coordinator/recovery. (19) No; must reconcile. (20) Inject a writer failure and inspect both DB and checkpoint. (21) Repository latency, pending/locked connections, chunk commit p99, throughput. (22) Can break context/version consistency and mask data issues.

## References

- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): Step manager can differ from repository manager; duplicate risk when business processing and metadata do not share a transaction.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): repository transaction advice, `@EnableBatchProcessing`, and `isolationLevelForCreate`.
- [Spring Batch 5.2 — Commit Interval](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html): chunk transaction boundary.
- [Spring Batch 5.2 — Transaction Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/transaction-attributes.html): Step propagation/isolation/timeout.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, and restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partition manager/worker and distributed patterns.
- [Spring Batch 5.2 — TaskletStep API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/step/tasklet/TaskletStep.html): chunk/transaction lifecycle and metadata state.
- [Spring Batch 5.2 — JobRepository API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/repository/JobRepository.html): `updateExecutionContext` and `update(StepExecution)`.
- [Spring Framework — Transaction Strategies](https://docs.spring.io/spring-framework/reference/data-access/transaction/strategies.html): local vs. JTA transaction managers.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional` and proxy boundaries.
- [Spring Framework — JDBC Connection Management](https://docs.spring.io/spring-framework/reference/data-access/jdbc/connections.html): `JdbcTransactionManager`, `DataSourceTransactionManager`, and resource binding.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): local broker transactions and XA limitations.
- [Spring Kafka — Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html): producer transactions, synchronization, and failure windows.

**Key takeaway:** `JobRepository` stores progress so Spring Batch can restart, yet **only when metadata and business operations genuinely share a transaction domain** do chunk commits and checkpoints have a basis for atomicity inside a local database. When independent transaction managers/datasources are used, the possibility always exists of **business committing while checkpoints lag** or **checkpoints advancing while business output is missing**. Keep immutable snapshots and stable partition plans, design idempotent writers alongside reconciliation that detects both duplicates and missing records, use outboxes for external events, and test crashes/restarts right across transaction boundaries. Scale workers and tune pools only after proving final data correctness.
