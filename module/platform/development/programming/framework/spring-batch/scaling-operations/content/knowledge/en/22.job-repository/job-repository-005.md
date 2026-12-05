# Concurrent Updates on JobRepository

## 1. Context: as batch scales, metadata becomes more prone to contention

In the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed models. To track progress, stop, retry, and restart jobs, Spring Batch does more than process business data: it must also **write execution metadata** to `JobRepository`.

When only a single step runs sequentially, metadata updates rarely overlap. When you increase the number of threads, partitions, or workers across multiple JVMs, many transactions can concurrently access `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and the `ExecutionContext` tables. Two specific scenarios must be distinguished:

1. **The same metadata row is updated concurrently**, e.g., two actors write to the same `StepExecution` based on the same previously read version. The repository's **optimistic locking** mechanism can reject one write to prevent lost updates.
2. **Many different metadata rows are written simultaneously**, e.g., 16 partitions each with its own `StepExecution`. There may not be version conflicts on the same row, yet they can still cause **lock contention, connection pool exhaustion, transaction log I/O**, and heavy load on the metadata database.

This lesson focuses on understanding the true causes of **concurrent updates on JobRepository**, rather than just looking for ways to "suppress the error" so the job keeps running.

After this lesson, you will be able to:

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, and both scopes of `ExecutionContext` under concurrent execution.
- Explain optimistic locking via the `VERSION` field, why stale-state updates are rejected, and how to handle them safely.
- Identify race conditions when two processes launch the same `JobInstance`.
- Distinguish metadata contention in multi-threaded steps, parallel steps, and partitioning.
- Design idempotent readers/writers, partition names, checkpoints, retry/restart logic, and request protocols.
- Measure commit counts, lock waits, connection waits, and repository update latency before increasing concurrency.

> **Core principle:** `JobRepository` protects Spring Batch's **execution metadata**, not acting as a distributed lock for all business data. **Optimistic locking** detects updates based on stale state; it does not guarantee writer thread safety, does not roll back executed HTTP calls, and does not automatically turn retried requests into exactly-once execution.

## 2. What does JobRepository actually store?

A job has multiple layers of identity and state:

| Component | Meaning | Common JDBC metadata location |
| --- | --- | --- |
| `JobInstance` | A logical job: job name and **identifying JobParameters** | `BATCH_JOB_INSTANCE` |
| `JobExecution` | One execution or restart attempt of a `JobInstance` | `BATCH_JOB_EXECUTION` |
| `StepExecution` | One step execution, including status, counters, version | `BATCH_STEP_EXECUTION` |
| Job `ExecutionContext` | State data stored at the job execution level | `BATCH_JOB_EXECUTION_CONTEXT` |
| Step `ExecutionContext` | Reader/writer/checkpoint state of a step or partition | `BATCH_STEP_EXECUTION_CONTEXT` |
| Job parameters | Parameters attached to an execution and instance identity | `BATCH_JOB_EXECUTION_PARAMS` |

`JobRepository` provides metadata operations such as creating `JobExecution`, saving `StepExecution`, persisting execution context, and updating status. Business readers/writers still interact with their own databases, files, or APIs; they are **not automatically protected** by optimistic locking on `StepExecution`.

### 2.1. A partitioned job has multiple StepExecution records

Suppose a manager splits one million transactions into four regions:

```mermaid
flowchart TD
    JI["JobInstance<br/>settlementJob + businessDate"] --> JE["JobExecution #82"]
    JE --> M["Manager StepExecution<br/>settlementManager"]
    M --> W0["worker:partition0<br/>StepExecution #901"]
    M --> W1["worker:partition1<br/>StepExecution #902"]
    M --> W2["worker:partition2<br/>StepExecution #903"]
    M --> W3["worker:partition3<br/>StepExecution #904"]
    W0 --> C0["Dedicated Step ExecutionContext"]
    W1 --> C1["Dedicated Step ExecutionContext"]
    W2 --> C2["Dedicated Step ExecutionContext"]
    W3 --> C3["Dedicated Step ExecutionContext"]
```

The four worker executions have **different IDs and metadata rows**, so they can update their own `READ_COUNT`, `WRITE_COUNT`, and checkpoints without competing to edit **a single row**. The manager can aggregate their outcomes into its own manager `StepExecution`. These ID numbers are illustrative, not predicted framework values.

By contrast, a **multi-threaded chunk step** can still have only **one `StepExecution`** referenced by multiple chunk threads. Therefore, its state-sharing problem is completely different from partitioning.

## 3. Optimistic locking: preventing lost updates

### 3.1. Why is there a VERSION column?

In Spring Batch's standard JDBC schema, `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION` have a `VERSION` column. The repository uses this version number to detect when an actor attempts to update an object **that has already been modified by another actor**.

Consider two threads holding a snapshot of `StepExecution #901` at version 7:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant JR as JobRepository / DB
    A->>JR: read StepExecution #901 (VERSION=7)
    B->>JR: read StepExecution #901 (VERSION=7)
    A->>JR: UPDATE ... WHERE VERSION=7
    JR-->>A: success, VERSION=8
    B->>JR: UPDATE ... WHERE VERSION=7
    JR-->>B: no match, optimistic lock failure
```

Conceptual equivalent SQL:

```sql
-- Conceptual SQL describing the principle; NOT the exact internal SQL
-- of every Spring Batch DAO or every DB.
UPDATE BATCH_STEP_EXECUTION
SET VERSION = :expected_version + 1,
    STATUS = :new_status,
    LAST_UPDATED = :update_time
WHERE STEP_EXECUTION_ID = :step_execution_id
  AND VERSION = :expected_version;
```

If the row was already bumped from version 7 to 8, the statement with `expected_version=7` updates zero rows. Spring Batch treats this as a **stale update** and can raise `OptimisticLockingFailureException` instead of overwriting newer state.

**What optimistic locking guarantees:** detection of certain conflicting updates based on version. **What it does not guarantee:** item processing order, exactly-once business data writes, elimination of DB deadlocks, or protection of arbitrary mutable Java objects.

### 3.2. Optimistic locking vs. database row locks

| Mechanism | Purpose | Example |
| --- | --- | --- |
| **Optimistic locking** | Detect an update using a stale version | `VERSION` no longer matches during update |
| **Row-level locking** | Database coordinates transactions reading/writing locked rows | Transaction B waits for transaction A |
| **Transaction isolation** | Defines concurrent data visibility across transactions | Two transactions concurrently creating a job execution |
| **Unique constraint** | Blocks two rows with duplicate unique keys | Same job name and `JOB_KEY` |
| **Application synchronization/thread safety** | Protects shared state inside the JVM | Reader with mutable cursor and counters |

An `OptimisticLockingFailureException` is **not synonymous** with a SQL deadlock or connection timeout. Misclassifying the error can lead operations teams to increase pool sizes/timeouts while leaving the race condition intact.

### 3.3. Where does VERSION exist, and where does it not?

The `VERSION` column typically appears on `JOB_INSTANCE`, `JOB_EXECUTION`, and `STEP_EXECUTION` rows depending on the version's standard schema. **Do not assume `BATCH_STEP_EXECUTION_CONTEXT` has a matching `VERSION` column that resolves every checkpoint conflict.** State in `ExecutionContext` must still be managed within the step lifecycle and repository transaction rules.

Do not run ad-hoc SQL against `BATCH_*` rows to "fix" version mismatches. Directly altering `VERSION` or `STATUS` can break consistency between the framework's in-memory state and committed metadata.

## 4. Concurrent launch: two actors request the same JobInstance

A very common source of contention lies **not in chunk workers**, but in receiving job launch requests.

Suppose a scheduler and a message consumer receive the same launch request:

```text
jobName      = settlementJob
businessDate = 2026-11-26 (identifying parameter)
```

Two requests arrive nearly simultaneously. Without repository controls, both might assume the job is not running and try to create a `JobExecution` for **the same `JobInstance`**.

### 4.1. How does the repository resolve this race?

In Spring Batch JDBC, `JobExecution` creation uses a dedicated transaction and isolation level configured for `create*` methods; Spring Batch 5.x documentation specifies a default of `ISOLATION_SERIALIZABLE` to prevent two processes from concurrently creating invalid job executions. The database also enforces key/uniqueness constraints on metadata.

Depending on job history, status, and exact timing, a launch call may:

- Create an execution successfully if none is currently running and restart conditions allow.
- Be rejected because an execution for the same JobInstance is already running: `JobExecutionAlreadyRunningException`.
- Be rejected because the instance has already completed: `JobInstanceAlreadyCompleteException`.
- Be rejected due to restart policy: `JobRestartException`.
- Hit a transaction/DB error under heavy contention or misconfigured infrastructure.

**Do not apply a single blanket interpretation to every exception.** Inspect the state in `JobRepository` to determine whether the job is running, completed, restartable, or encountering a genuine DB error.

### 4.2. Example invoking JobLauncher with stable identifying parameters

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.repository.JobExecutionAlreadyRunningException;
import org.springframework.batch.core.repository.JobInstanceAlreadyCompleteException;
import org.springframework.batch.core.repository.JobRestartException;
import org.springframework.batch.core.repository.JobParametersInvalidException;

class DailySettlementRequestHandler {

    void handle(JobLauncher launcher, Job settlementJob) {
        JobParameters params = new JobParametersBuilder()
            .addString("businessDate", "2026-11-26", true)
            .toJobParameters();

        try {
            launcher.run(settlementJob, params);
        } catch (JobExecutionAlreadyRunningException ex) {
            // An execution is already running: do not create a new JobInstance.
            // Return an "already running" status to the caller per contract.
        } catch (JobInstanceAlreadyCompleteException ex) {
            // Same JobInstance already completed: do not rerun.
        } catch (JobRestartException | JobParametersInvalidException ex) {
            throw new IllegalStateException("Unable to launch job", ex);
        }
    }
}
```

This illustrates **Spring Batch 5.x** for a use case where only one `JobInstance` should exist per date. Real applications also need logging, auditing, authorization checks, returning the execution ID, and querying status from `JobExplorer`.

**Do not work around concurrent launches by adding `run.id=System.currentTimeMillis()` to every request:** a new identifying parameter creates a **different JobInstance**, allowing two jobs to process the same data period concurrently. If a broker redelivers a request after the prior execution became `FAILED`, Spring Batch may consider a restart; if business rules prohibit auto-restarting solely due to message redelivery, add separate **request-level deduplication**.

### 4.3. Isolation on execution creation is not the isolation of every chunk

Configuring `isolationLevelForCreate` only applies to the corresponding metadata creation transaction; **it does not turn every business read/write transaction into SERIALIZABLE**.

Maintain a DB-appropriate isolation level, watch lock costs and deadlocks, and keep schema/repository configuration consistent across nodes. Do not lower isolation merely due to contention without testing launch races on your real DB, driver, and load profile.

## 5. Multi-threaded step: multiple threads share one StepExecution

A multi-threaded chunk step can configure a `TaskExecutor` so chunks execute concurrently within **the same logical step**. This arrangement requires close attention to:

1. **Reader/writer:** multiple chunk threads can concurrently access the instances injected into the step.
2. **ExecutionContext:** checkpoint state may not map cleanly to a committed data prefix when chunks finish out of order.
3. **Counters and metadata:** `StepExecution` is step-level state; heavy concurrent activity can increase update frequency and contention if the application or extensions misuse lifecycle objects.
4. **Transactions:** each chunk needs its own proper transaction boundary; mutable connections/cursors must not be shared carelessly.

```mermaid
flowchart TD
    S["One multi-threaded StepExecution"] --> T1["Chunk thread A"]
    S --> T2["Chunk thread B"]
    S --> T3["Chunk thread C"]
    T1 --> READER["Shared Reader / Writer / state?"]
    T2 --> READER
    T3 --> READER
    READER --> JR["JobRepository<br/>shared step metadata"]
```

**Do not claim that Spring Batch always invokes `updateStepExecution` concurrently and unsynchronized on every chunk:** the framework has internal coordination and synchronization depending on implementation/version. However, spawning your own threads, calling the repository directly, sharing unsafe state, or writing listeners/extensions that update the same execution are real sources of bugs. Inspect stack traces and the actual implementation rather than guessing from a diagram.

### 5.1. @StepScope does not isolate per thread

`@StepScope` scopes target beans to **`StepExecution`**. If three chunk threads run within the same execution, they can all share **one** step-scoped reader.

For non-thread-safe stateful readers:

- Use a different processing model if restartability/ordering is critical.
- Where suitable, wrap/synchronize the reader and verify checkpoints; serializing `read()` may reduce throughput.
- Consider **partitioning** if the data can be split into regions with dedicated readers and `ExecutionContext` instances.

**Do not fix optimistic locking errors by slapping `synchronized` onto the entire `JobRepository`.** That does not resolve contention across multiple JVMs and can bottleneck throughput. Fix the component holding stale state or restructure the unit of work.

## 6. Partitioning: reducing contention by separating StepExecution records

In local/remote partitioning, the manager creates multiple worker `StepExecution` records, each with its own partition name and `ExecutionContext`. Instead of multiple threads sharing one cursor and checkpoint, **each partition reads/writes its own data range**.

```text
Manager StepExecution
    |
    +-- workerStep:partition0 -> StepExecution #101 -> context 0
    +-- workerStep:partition1 -> StepExecution #102 -> context 1
    +-- workerStep:partition2 -> StepExecution #103 -> context 2
    +-- workerStep:partition3 -> StepExecution #104 -> context 3
```

This prevents multiple workers from updating **a single worker StepExecution row**, provided each partition truly executes only once at a time. Still, other sources of contention remain:

- Workers share **one metadata database**, putting pressure on the connection pool and transaction log.
- The manager aggregates statuses and counters, updating the **manager StepExecution** metadata.
- Workers write to the same business table with hot unique indexes/locks.
- Dispatching **the same partition execution** twice can cause duplicate actors.
- Different jobs/flows may share uncoordinated business state or `JobExecutionContext`.

**Partitioning reduces execution-level state contention; it does not give the metadata database or target tables infinite throughput.**

### 6.1. Spring Batch 5.x Java example: safe ID-range partitioning

The following example partitions invoices with IDs from 1 to 1,000,000 into up to eight regions. Each worker uses `@StepScope` to create its own `JdbcCursorItemReader` and writes to a target table with a unique key on `invoice_id`. The example focuses on metadata boundaries; datasource, transaction manager, and schema must be provisioned separately.

```java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class InvoicePartitionMetadataConfiguration {

    record Invoice(long id, BigDecimal amount) {}

    @Bean
    Partitioner invoicePartitioner() {
        return gridSize -> {
            long minId = 1;
            long maxId = 1_000_000;
            int partitions = Math.max(1, gridSize);
            long span = (maxId - minId + partitions) / partitions;
            Map<String, ExecutionContext> result = new LinkedHashMap<>();

            int index = 0;
            for (long from = minId; from <= maxId; from += span) {
                long to = Math.min(maxId, from + span - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", from);
                context.putLong("toId", to);
                result.put("partition" + index++, context);
            }
            return result;
        };
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<Invoice> partitionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        return new JdbcCursorItemReaderBuilder<Invoice>()
            .name("partitionInvoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM invoice_source
                WHERE id BETWEEN ? AND ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) ->
                new Invoice(rs.getLong("id"),
                            rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    @Bean
    JdbcBatchItemWriter<Invoice> partitionWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Invoice>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO invoice_result (invoice_id, amount)
                VALUES (:id, :amount)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("id", item.id())
                    .addValue("amount", item.amount()))
            .build();
    }

    @Bean
    Step invoiceWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<Invoice> partitionReader,
            JdbcBatchItemWriter<Invoice> partitionWriter) {
        return new StepBuilder("invoiceWorker", jobRepository)
            .<Invoice, Invoice>chunk(100, transactionManager)
            .reader(partitionReader)
            .writer(partitionWriter)
            .build();
    }

    @Bean
    TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("invoice-part-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step invoiceManager(
            JobRepository jobRepository,
            @Qualifier("invoiceWorker") Step worker,
            Partitioner invoicePartitioner,
            @Qualifier("partitionExecutor") TaskExecutor executor) {
        return new StepBuilder("invoiceManager", jobRepository)
            .partitioner("invoiceWorker", invoicePartitioner)
            .step(worker)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
    }

    @Bean
    Job invoiceJob(JobRepository jobRepository,
                   @Qualifier("invoiceManager") Step manager) {
        return new JobBuilder("invoiceJob", jobRepository)
            .start(manager)
            .build();
    }
}
```

### 6.2. Why does this example reduce concurrent update risk?

1. `Partitioner` creates dedicated contexts with `fromId`/`toId`; each context belongs to a separate worker `StepExecution`.
2. `@StepScope` gives each execution its own reader, avoiding cursor sharing.
3. `.gridSize(8)` only hints the partitioner to create eight regions; the `ThreadPoolTaskExecutor` in the example runs at most four workers concurrently. **Not eight threads**.
4. Each worker commits its chunks and updates its own metadata; the manager aggregates results once the handler returns the worker executions.
5. Partition names and ID ranges stay stable on restart **if identifying parameters, gridSize, and source snapshot remain unchanged**.

**Limitations:** SQL `INSERT` is not inherently idempotent; a unique key catches duplicates but can fail retries/restarts. Production systems need an upsert/deduplication policy aligned with business semantics rather than silently ignoring modified records. This sample omits schema creation, input snapshotting, datasource/metadata pools, alerting, and fault injection.

## 7. Concurrent updates on ExecutionContext

`ExecutionContext` is a key–value map for checkpoints and state. It is **not a general-purpose concurrent business map** for multiple workers to mutate together.

### 7.1. StepExecutionContext per partition

Example:

```text
worker:partition0
  fromId = 1
  toId = 125000
  reader checkpoint = ...

worker:partition1
  fromId = 125001
  toId = 250000
  reader checkpoint = ...
```

Separating context by partition prevents reader/writer state from overwriting each other. For `ItemStream` readers/writers, the framework calls `open`, `update`, and `close` properly to manage checkpoints.

However, if you **manually spawn multiple threads inside one StepExecution** and write to the same `ExecutionContext` key, `@StepScope` does not create a new context per thread. Avoid ad-hoc state updates, respect lifecycle boundaries, and test restarts when chunks commit out of order.

### 7.2. JobExecutionContext is shared space — be careful with promotion

Two parallel steps may need to report metrics back to the job:

```text
flow A / step A -> countA
flow B / step B -> countB
join -> reconcile step -> read countA + countB
```

Do not share a single `lastProcessedId` key updated continuously by both steps at job scope and expect zero lost updates. Let each step store state in its own `StepExecutionContext`, then **aggregate in a controlled manner** in a post-join step. If using `ExecutionContextPromotionListener` to promote keys to job context, control key namespaces, promotion conditions, and potential races between parallel steps.

**Remember:** having versioned execution rows in the repository does not turn arbitrary key reads/writes in `ExecutionContext` into atomic compare-and-set operations.

## 8. Retrying after an optimistic lock failure: why blind retries are dangerous

Suppose worker A writes business data for chunk X, and then an extension fails while updating `StepExecution` because it holds a stale snapshot/version. If the application catches the exception and **re-executes the entire chunk** without knowing which transaction committed, results can be written twice.

Do not treat `OptimisticLockingFailureException` as a "transient network blip" solved by raising `retryLimit(100)`. Classify it instead:

| Condition | Question to answer | Remediation |
| --- | --- | --- |
| Stale `StepExecution` | Are two actors editing **the same execution**? | Fix ownership/lifecycle; do not rewrite stale snapshots |
| Two launches for same `JobInstance` | Do both use the same identifying parameters? | Handle already-running/completed; deduplicate requests |
| SQL deadlock or lock timeout | What DB error occurred and which row/table was locked? | Check indexes, lock order, transactions, bounded retries |
| Connection pool exhausted | How many workers/chunks/jobs share the datasource? | Cap concurrency; size pool from metrics |
| Slow repo updates | Is `ExecutionContext` huge or are commits too frequent? | Shrink state, adjust chunk/partition size, profile DB |
| Remote worker receives duplicate request | Is the old worker still running or already committed? | Dedupe/fencing/idempotency; inspect repository and target DB |

If a retry at the transaction/DAO layer is truly required, you must **re-read current state**, replay only operations that remain **safe**, and ensure side effects do not duplicate. Never edit `VERSION` with SQL and never catch the error and force `BatchStatus.COMPLETED`.

### 8.1. Failure modes at transaction boundaries

| Incident | Metadata | Business data | Risk |
| --- | --- | --- | --- |
| Chunk rollback in same transaction as metadata | Checkpoint rolls back too | Chunk DB writes roll back too | Uncommitted portion can be redone |
| Target data uses a separate transaction manager from repository | Two commits can diverge | One side may commit | Replay causes duplicates or skips |
| Worker sends message after DB commit then loses ACK | Repository may be finished | DB already has data | Broker redelivery, duplicate side effects |
| Extension edits same StepExecution with stale copy | Optimistic lock failure | Side effects may already have happened | Hard to trace without correlation/transactions |
| Job manager times out while remote worker still runs | Status may not be settled | Worker may still commit | Risk of two workers running the same partition |

The key point is that **transaction contracts must be verified on the exact datasource and transaction manager**. The mere presence of a repository does not turn HTTP calls, file writes, or cross-database transactions into a single atomic unit.

## 9. JobRepository database: isolation, connection pool, and throughput

### 9.1. The metadata database is also a shared resource

As worker count increases, metadata can become the bottleneck even when business readers and writers are fast. Every worker writes `StepExecution`/checkpoints, the manager aggregates status, and job launchers create new executions.

Approximate example for one million items at commit interval 100:

```text
1,000,000 items / 100 items/chunk
    = roughly 10,000 data-bearing chunks

When split into 20 partitions:
    each partition performs multiple commits/checkpoints
    + metadata creates/completes StepExecutions
    + manager aggregation
```

`10,000` is an **estimate of data-bearing chunks** without errors or filtering. Actual `COMMIT_COUNT` may differ due to EOF, retries/rollbacks, and metadata SQL statements do not map 1-to-1 to chunks. The point is to recognize that shrinking the commit interval dramatically increases metadata transaction frequency.

### 9.2. Potential bottlenecks

| Bottleneck | Symptom | What to inspect |
| --- | --- | --- |
| Metadata connection pool exhausted | Threads wait for connections; slow launch/updates | Pool active/pending/timeouts, total workers |
| Row lock/transaction contention | DB lock waits, deadlocks | Slow queries, lock graphs, isolation |
| Optimistic lock conflicts | `VERSION` mismatches | Are multiple actors editing the same execution? |
| Oversized metadata | Slow `ExecutionContext` serialization/writes | Context size and update frequency |
| Database disk/log I/O | High WAL/redo, rising commit latency | Storage and transaction commit metrics |
| Too many partitions | Many `StepExecution` rows, slow startup/finish | `gridSize` and actual partition count |
| Retry storm | Jobs/workers repeat failures, updates surge | Retry budgets, backoff, and root causes |

In remote partitioning, multiple JVMs may share **the same repository database**, so adding nodes does not automatically scale metadata DB capacity. Avoid unshared in-memory repositories in distributed setups: nodes will not agree on `JobExecution`/`StepExecution` state.

### 9.3. Resource sizing for stability

- Use a database and metadata schema **matching your Spring Batch version**.
- Keep transaction manager/repository wiring consistent across manager and workers.
- Cap active workers/chunks based on CPU, I/O, connection pools, and metadata DB capacity.
- Measure `JobRepository` update latency and DB waits before increasing thread pools.
- Keep `ExecutionContext` small; store **keys/offsets/checkpoints**, never millions of items.
- Leverage separate partition `StepExecution` records to reduce state contention instead of hammering one shared execution.
- Never run batch schema migrations while large jobs are updating metadata without compatibility/maintenance windows.

**Do not grow the connection pool unboundedly:** databases have limits on connections, locks, and IOPS. An oversized pool can worsen contention instead of increasing throughput.

## 10. SQL queries to diagnose concurrent updates

### 10.1. Viewing StepExecution versions and statuses

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    VERSION,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

**How to read:** If `worker:partition0` has multiple historical `StepExecution` rows, check which `JobExecution` each belongs to and whether restarts occurred; do not conclude duplication solely from seeing different IDs.

### 10.2. Viewing JobExecution and VERSION

```sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    VERSION,
    STATUS,
    EXIT_CODE,
    CREATE_TIME,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_INSTANCE_ID = ?
ORDER BY JOB_EXECUTION_ID;
```

In Spring Batch 5.x, the `VERSION` column is a useful indicator that metadata changed. However, a version incrementing many times **does not by itself prove** a conflict occurred; valid repository updates throughout the execution lifecycle also increment version.

### 10.3. Tracking partitions across multiple restarts

```sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.VERSION,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = ?
  AND se.STEP_NAME LIKE 'invoiceWorker:%'
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
```

These queries are for **observation**, not editing data. If you need to read `ExecutionContext` contents, prefer `JobExplorer`/framework APIs; `SHORT_CONTEXT` or `SERIALIZED_CONTEXT` formats depend on serializer/version and should not be edited directly in the DB.

### 10.4. Combining with logs, metrics, and tracing

| Metric | Source | Purpose |
| --- | --- | --- |
| Optimistic lock failures per minute | Application logs / tracing | Detect metadata conflicts |
| `JobInstance` name, `JobExecutionId`, `StepExecutionId` | Contextual logging | Identify which two actors edited which object |
| Expected vs. actual `VERSION` | DAO errors/controlled logs | Understand stale updates |
| Transaction/commit latency | DB, APM, transaction manager | Measure metadata overhead |
| DB lock waits/deadlocks | Database metrics | Separate lock issues from version mismatches |
| Pool active/pending/timeouts | Datasource metrics | Detect connection exhaustion |
| Worker count, partition duration | Executor/JobRepository | Correlate with concurrency |
| Read/write/commit/rollback counts | `BATCH_STEP_EXECUTION` | Assess progress/retries |
| Duplicate/missing business keys | Business database | Verify restart safety |

Do not log entire `ExecutionContext` payloads or data containing PII/tokens. Identifiers and technical counters are normally sufficient to correlate symptoms.

## 11. Restart and recovery after metadata update failures

### 11.1. Do not manually edit VERSION and rerun

An optimistic locking failure can leave state that needs reconciliation:

1. Record `JobExecutionId`, `StepExecutionId`, partition name, and the exception.
2. Check whether the worker is still running or waiting on a transaction.
3. Inspect the repository: `BatchStatus`, `ExitStatus`, `VERSION`, and current checkpoint.
4. Inspect the business database: which business keys committed, and whether out-of-transaction side effects occurred.
5. Restart via Spring Batch APIs only when the job/execution is in a restartable state and the old worker has genuinely stopped.
6. Keep identifying parameters and data boundaries stable; enforce duplicate-write protection/idempotency.

Setting `STATUS` to `FAILED` or bumping `VERSION` via SQL to "bypass optimistic locking" while a worker is still alive is very dangerous: the old Java instance can keep updating, while the new job processes the same data.

### 11.2. A completed partition differs from a failed partition

Suppose four partitions exist: three are `COMPLETED`, one is `FAILED`. When restarting **the same `JobInstance`**, completed partitions are normally skipped under default policy while the failed one is considered for rerun from its checkpoint.

Do not change partition keys or `gridSize` so that the same name `partition2` maps to a new ID range while old metadata still exists. The `ExecutionContext` checkpoint must describe **the same data domain** to remain valid.

### 11.3. Remote worker receives duplicate requests

A worker commits a chunk and then loses connectivity before reporting its result. The broker may redeliver `StepExecutionRequest`. If two workers execute the same `StepExecution` simultaneously, the risk is not just a version mismatch—it is **duplicate business data writes**.

Mitigate the risk by:

- Stable partition/step execution identity, request correlation, and tracking which worker owns the work.
- Preventing concurrent execution of the same partition using ownership/fencing where needed.
- Idempotent writers/unique business keys, bounded retries, and redelivery monitoring.
- Reconciling `JobRepository` with target data before replaying when state is ambiguous.

**Optimistic locking on StepExecution is not a distributed lease for a partition.** It catches some conflicting metadata updates, but it does not stop two requests from calling external systems before the version update runs.

## 12. Diagnostic workflow by error type

```mermaid
flowchart TD
    E["JobRepository update or launch error"] --> Q{"What error?"}
    Q -->|"OptimisticLockingFailureException"| O["Check StepExecutionId + VERSION<br/>who else is updating this execution?"]
    Q -->|"AlreadyRunning / AlreadyComplete"| L["Check identifying JobParameters<br/>and duplicate requests"]
    Q -->|"Deadlock / lock timeout"| D["Check DB lock graph,<br/>transactions, and retry budget"]
    Q -->|"Pool timeout"| P["Measure pending connections,<br/>worker concurrency"]
    Q -->|"Lost reply / unknown worker"| R["Reconcile worker, broker,<br/>repository, and target data"]
    O --> S["Fix ownership/state, no blind replay"]
    L --> S
    D --> S
    P --> S
    R --> S
    S --> V["Test failure + restart<br/>and business key accuracy"]
```

### Checklist before increasing worker count

- [ ] Are readers/writers thread-safe, with no shared mutable state or cursor?
- [ ] Does each partition have its own `StepExecution` and `ExecutionContext`?
- [ ] Can two workers execute the same partition concurrently due to timeouts/redeliveries?
- [ ] Do `JobRepository` and the business database use properly designed transaction managers?
- [ ] Does `JobInstance` use stable identifying parameters preventing duplicate launches?
- [ ] Does the metadata datasource have enough connections, and can the DB sustain commits/sec?
- [ ] Are there separate metrics for optimistic lock failures, DB deadlocks, and pool pending waits?
- [ ] Have checkpoints, retry/restart, idempotent writes, and data reconciliation been tested?

## 13. Hands-on exercise: simulating concurrent updates and optimizing

**Scenario:** A job aggregates 8 million invoices and needs to run with 12 workers. When scaling from 2 to 12 workers, the application starts throwing `OptimisticLockingFailureException`, metadata queries slow down, and occasionally the same data period is launched twice from the scheduler and a message consumer.

Follow this sequence:

1. **Baseline:** run a sequential chunk step, recording job duration, `commitCount`, repository update latency, and connection pool metrics.
2. **Launch race:** send two concurrent `JobLauncher.run(...)` calls with the same identifying `businessDate`. Observe `JobInstance` and outcomes/exceptions; do not inject a new identifying timestamp to dodge the error.
3. **Version concept:** simulate two actors reading `VERSION=7`, with the first updating to 8; explain why the second actor must not overwrite the row with stale state.
4. **Multi-threaded chunk:** test a `TaskExecutor` with a stateful reader/writer in an isolated environment; identify thread-safety and checkpoint risks and observe when failures occur.
5. **Partitioning:** switch to 12 partitions with separate `@StepScope` readers; verify each partition creates a distinct worker `StepExecution`, stable names, and non-overlapping IDs.
6. **Metadata load:** test `chunkSize` values of 20, 100, 500 and pools of 4, 8, 12. Record repository commit latency, DB lock waits, connection pending counts, total job time, and execution counts.
7. **Redelivery:** simulate duplicate delivery of a partition execution request; verify two workers cannot write the same data without fencing/idempotency.
8. **Failure/restart:** fail one partition after a few chunks and confirm completed partitions are not improperly rerun when restarting the same `JobInstance`.
9. **Reconciliation:** compare distinct source/target business keys; do not simply sum manager and worker `READ_COUNT`/`WRITE_COUNT`, or sum across all historical executions.
10. **Report:** distinguish three root-cause groups — stale metadata updates, database lock/pool contention, and duplicate job launches — and propose targeted fixes for each.

### Self-check questions

1. What does `VERSION` in `BATCH_STEP_EXECUTION` help detect?
2. Why does optimistic locking differ from row-level locks and database isolation?
3. When do two `JobLauncher.run(...)` requests belong to the same `JobInstance`?
4. Why can adding a random identifying `run.id` make duplicate launches more dangerous?
5. How do a multi-threaded step and partitioning differ in `StepExecution` count and reader scope?
6. Does `@StepScope` create a separate bean for each chunk thread?
7. Why can't you blindly retry `OptimisticLockingFailureException` by rewriting a stale `StepExecution`?
8. Why do multiple partitions with separate executions still put pressure on the metadata database?
9. If metadata updated while an out-of-transaction HTTP side effect did or didn't commit, does the repository guarantee exactly-once?
10. When a remote partitioning manager times out, why must you check the old worker before re-dispatching the request?
11. To evaluate contention, what metrics should be measured besides `VERSION` and `BatchStatus`?
12. On restart, why must partition keys and source data remain stable?

## 14. References

- [Spring Batch 5.2 — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html).
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 API — JobRepository](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/repository/JobRepository.html).
- [Spring Batch 5.2 API — StepExecution](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/StepExecution.html).

**Remember:** Concurrent updates on `JobRepository` can involve **stale updates to the same metadata row**, **launch races on the same `JobInstance`**, or **database overload** even when partitions update distinct rows. `VERSION`/optimistic locking detects conflicts but does not solve thread safety, business transactions, or duplicate requests. Separate `StepExecution` records by partition when appropriate, keep checkpoints/identifying parameters stable, cap concurrency to match resources, and restart only after verifying actual worker state and target data.
