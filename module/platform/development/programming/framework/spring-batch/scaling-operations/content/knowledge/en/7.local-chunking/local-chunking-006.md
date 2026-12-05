# No Automatic Retry and Skip in Spring Batch Writers

> **Chapter:** Local Chunking  
> **Goal:** Understand why an error in `ItemWriter` can roll back an entire chunk, how to configure deliberate **retry** and **skip** logic, how Spring Batch isolates failing write items, and safety conditions when scaling worker counts. Examples use **Spring Batch 5.2.x** with the imperative (JDBC) transaction model.

## 1. Real-World Problem: 1 Bad Item in a 100-Item Chunk

A job imports 5 million invoices following `read → process → write`. Each chunk holds up to 100 invoices. The writer sends the chunk's records to PostgreSQL. In one chunk, the 67th invoice carries an unacceptable value; at another moment, the DB connection hits a timeout or deadlock.

If the application treats both cases identically, the consequences can include:

- **Halting the entire job** over a single fixable data row;
- **Silently skipping data** when the DB is actually failing;
- **Writing duplicates or repeating side effects** because the chunk retried with a non-idempotent writer;
- **Reporting COMPLETED with missing data** because overly broad skipping ran without quality checks.

Business rules should distinguish:

| Scenario type | Preferred handling | Example |
| --- | --- | --- |
| Known bad data acceptable to discard | Skip with quota, record to quarantine | Invoice with negative amount per import rules |
| Recoverable transient error | Bounded retry with backoff where appropriate | Deadlock, transient timeout |
| Integrity violation or persistent infra failure | Fail the step and investigate | Bad schema, missing permissions, DB unavailable |
| Out-of-transaction side effect | Idempotency/outbox, dedicated recovery policy | Payment API call, publishing messages, sending email |

**Key point:** `ItemWriter` **does not decide on its own** which items to retry or skip simply because the step uses chunk processing or multiple worker threads. Those decisions belong to fault-tolerance configuration, transaction boundaries, and the writer's contract.

## 2. Default Behavior: A Writer Exception Rolls Back the Chunk

In a standard chunk-oriented step:

1. `ItemReader` returns items.
2. `ItemProcessor` (if present) transforms or filters items.
3. `ItemWriter.write(Chunk<? extends T>)` receives the **entire chunk** and performs write operations.
4. If everything succeeds, the chunk transaction commits.
5. If the writer throws an exception, **by default the chunk transaction rolls back**; if the error is not handled by retry/skip, the step fails.

`chunk(100)` **does not mean** "each item has its own transaction." On the standard path, write operations belong to the same chunk transaction, depending on the transaction manager and resources in use.

```mermaid
flowchart TD
    R["Read + process up to 100 items"] --> W["ItemWriter.write(chunk)"]
    W -->|Success| C["COMMIT chunk"]
    W -->|Throws exception| RB["ROLLBACK chunk transaction"]
    RB --> F{"Does Step have fault tolerance?"}
    F -->|No| FAIL["Step FAILED"]
    F -->|Yes| POLICY["Classify retry / skip / fail"]
    POLICY -->|Retry| AGAIN["Retry per policy"]
    POLICY -->|Skip allowed| ISO["Isolate failing item and continue"]
    POLICY -->|Not allowed| FAIL
```

Example: the writer writes items A and B to the DB, then fails on C. **If all three operations participate in the chunk's JDBC transaction**, rolling back undoes both A and B, even though their INSERT statements had already succeeded. During retry or skip handling, the framework may invoke the writer again for A and B.

However, a rollback **does not automatically undo** HTTP calls, published messages, out-of-transaction files, or independent transactions opened inside the writer. This is why you must distinguish "SQL rollback succeeded" from "all side effects rolled back."

## 3. Why Write Errors Are Harder to Skip Than Read/Process Errors

For errors in `read()`, the framework knows the read call failed. For errors in `process(item)`, the framework knows **which item** threw the exception. But `ItemWriter.write(chunk)` typically receives **multiple items at once**. An exception from a bulk JDBC operation does not always identify which business record caused it.

Consider chunk `[A, B, C, D]`:

- The writer writes A and B, then the DB throws an error on C.
- The initial chunk write transaction rolls back.
- If the error type is **configured as skippable** and quota remains, the framework can enter a **scan/isolation** phase, retrying smaller writes to pinpoint C.
- A, B, and D can commit successfully in valid transactions; C is recorded as a **write skip**.
- If the error cannot be isolated to a single item or keeps occurring on others, the step may fail or exceed the skip limit.

```mermaid
sequenceDiagram
    participant S as Spring Batch
    participant W as Writer
    participant DB as Database
    S->>W: write([A,B,C,D])
    W->>DB: Write A, B then C fails
    DB-->>S: Exception
    S->>DB: ROLLBACK chunk
    Note over S: Error marked skippable
    S->>W: Retry to isolate failing item
    W->>DB: Write valid items via scan mechanism
    S->>S: Record write skip for C
    Note over S: Do not assume every attempt succeeds
```

**Consequences to prepare for:**

- The writer can be called **multiple times for the same item** after rollbacks; `write()` invocation count does not equal committed item count.
- Processor output objects may be regenerated during chunk reprocessing; if the writer mutates those objects directly, be careful with caches.
- A global infrastructure failure (DB disconnected) cannot be solved safely by "skipping item by item" because every item fails for the same reason.
- Scanning takes more time and transactions than the normal path, especially for large chunks. Frequently occurring invalid data should be validated **before the writer** whenever possible.

## 4. Retry, Skip, Rollback, and Fail Are Distinct

| Decision | Condition | Behavior | Goal |
| --- | --- | --- | --- |
| **Rollback** | Writer throws an error per transaction rules | Discards uncommitted changes in the chunk transaction | Restore consistent state |
| **Retry** | Exception is retryable and retry policy has attempts left | Retries the operation; may roll back/reprocess per step rules | Overcome transient errors |
| **Skip** | Exception is skippable and quota remains | Does not commit the bad item, continues with valid items | Tolerate bounded data errors |
| **Fail** | Fatal exception, retry exhausted, or skip quota exhausted | Stops step in failed state, handles restart via metadata | Avoid false success |

An exception can belong to both retryable and skippable categories. In that case, the framework can retry first and then evaluate skipping if it still fails. This interaction must be designed and tested for each exception type; avoid `.retry(Exception.class)` or `.skip(Exception.class)` just to "keep running."

### Basic Configuration in Spring Batch 5.2

```java
return new StepBuilder("importInvoicesStep", jobRepository)
        .<Invoice, Invoice>chunk(100, transactionManager)
        .reader(invoiceReader)
        .writer(invoiceWriter)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidInvoiceForWriteException.class)
        .skipLimit(10)
        .build();
```

Where:

- `TransientDataAccessException` belongs to Spring's DAO hierarchy representing **transient** data access errors; inspect actual driver error types and exception translation behavior.
- `InvalidInvoiceForWriteException` is an **application-defined** business exception for rejected write data, not a system exception.
- `retryLimit(3)` bounds retries per policy; do not interpret it as "three extra transactions guaranteed to succeed."
- `skipLimit(10)` permits **at most 10 skips** across the entire `StepExecution` across read + process + write. On the 11th skip, the step fails.
- `faultTolerant()` **enables** retry/skip configuration; the `retry(...)` and `skip(...)` calls determine which exception classes are handled.
- If using `skipPolicy(customPolicy)`, the custom policy must enforce its own limit; do not rely on `skipLimit(...)` alongside a custom policy by default.

This is an abbreviated snippet. The next section provides complete beans and a concrete writer example.

## 5. Java Example: Writer Throws Business Errors, Step Decides Skip

The example uses **Spring Batch 5.2.x**, **Java 17**, JDBC, and **PostgreSQL**. Assume the target table:

```sql
CREATE TABLE invoice_import (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
```

An invoice with `amount < 0` is a skippable business error in this example; retries apply only to transient infrastructure errors. The writer never swallows exceptions. To minimize duplicates on restart, the write statement uses an upsert keyed by `invoice_id`.

```java
package com.example.batch;

import java.math.BigDecimal;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoiceImportConfig {
    private static final Logger log =
            LoggerFactory.getLogger(InvoiceImportConfig.class);

    public record Invoice(long id, BigDecimal amount) {}

    public static final class InvalidInvoiceForWriteException
            extends RuntimeException {
        public InvalidInvoiceForWriteException(long id) {
            super("Rejected invoice id=" + id);
        }
    }

    @Bean
    public ItemWriter<Invoice> invoiceWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (Invoice item : chunk) {
                // Validation only knowable at the write boundary in this example.
                if (item.amount() == null ||
                        item.amount().signum() < 0) {
                    throw new InvalidInvoiceForWriteException(item.id());
                }

                // PostgreSQL syntax: write using a stable business key.
                jdbc.update("""
                    INSERT INTO invoice_import (invoice_id, amount)
                    VALUES (?, ?)
                    ON CONFLICT (invoice_id)
                    DO UPDATE SET amount = EXCLUDED.amount
                    """, item.id(), item.amount());
            }
        };
    }

    @Bean
    public SkipListener<Invoice, Invoice> invoiceSkipListener() {
        return new SkipListener<>() {
            @Override
            public void onSkipInRead(Throwable error) {
                log.warn("invoice_read_skipped cause={}",
                        error.getClass().getSimpleName());
            }

            @Override
            public void onSkipInProcess(Invoice item, Throwable error) {
                log.warn("invoice_process_skipped id={} cause={}",
                        item.id(), error.getClass().getSimpleName());
            }

            @Override
            public void onSkipInWrite(Invoice item, Throwable error) {
                log.warn("invoice_write_skipped id={} cause={}",
                        item.id(), error.getClass().getSimpleName());
            }
        };
    }

    @Bean
    public ThreadPoolTaskExecutor invoiceChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("invoice-chunk-");
        return executor;
    }

    @Bean
    public Step importInvoicesStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer,
            @Qualifier("invoiceSkipListener")
                    SkipListener<Invoice, Invoice> skipListener,
            @Qualifier("invoiceChunkExecutor")
                    ThreadPoolTaskExecutor executor) {

        return new StepBuilder("importInvoicesStep", jobRepository)
                .<Invoice, Invoice>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .faultTolerant()
                // Skippable data errors, subject to total limit.
                .skip(InvalidInvoiceForWriteException.class)
                .skipLimit(10)
                // Transient DB errors retried before failing.
                .retry(TransientDataAccessException.class)
                .retryLimit(3)
                .listener(skipListener)
                .taskExecutor(executor)
                .build();
    }
}
```

**Assumptions for applying this pattern properly:**

1. The application defines `invoiceReader`, `JdbcTemplate`, `JobRepository`, `PlatformTransactionManager`, and a job invoking the step. `invoiceReader` must be designed for use with the executor; never share a cursor reader carelessly.
2. `JdbcTemplate` must use the `DataSource` managed by the step's transaction manager; if the writer's DB differs from the step's transaction manager, chunk rollbacks may not cover the writes.
3. The writer uses only local variables and holds no mutable lists across chunks. `JdbcTemplate` is thread-safe once configured.
4. `ON CONFLICT DO UPDATE` is an idempotent example for **replaying identical inputs**; it can **overwrite newer values** if upstream emits multiple versions of the same invoice. Production needs version checks, source timestamps, or immutability rules as appropriate.
5. `amount < 0` could be checked in the processor; moving it there turns the error into a **process skip** instead of a **write skip**. It sits in the writer here to illustrate write-error handling.
6. `ThreadPoolTaskExecutor` has its lifecycle managed by Spring; in Spring Batch 5.x, effective concurrency also depends on throttle/step operations, not pool size alone.
7. The example omits sample inputs, Job configuration, and DB tests; verify with integration tests against PostgreSQL and the real transaction manager before operating in production.

**Never implement skipping directly inside the writer** like this:

```java
// Anti-pattern: writer swallows errors so Spring Batch never knows an item was dropped.
for (Invoice item : chunk) {
    try {
        writeOne(item);
    } catch (Exception ignored) {
        // Wrong: skipCount is not updated and error types are hidden.
    }
}
```

When a writer "swallows" errors, the step may commit and report success with zero `writeSkipCount`. Error classification and permission to drop items belong in the fault-tolerant step; the writer should throw meaningful exceptions.

## 6. Processing Order of a Chunk with a Writer Error

Suppose a chunk has A, B, C, D, and C has `amount = -10`:

| Step | What happens | Data after step |
| --- | --- | --- |
| 1 | Writer receives `[A,B,C,D]` | Uncommitted |
| 2 | Writer writes A, B, throws `InvalidInvoiceForWriteException` at C | A/B exist only inside uncommitted transaction |
| 3 | Spring Batch rolls back the chunk | A/B from this attempt are undone if sharing the DB transaction |
| 4 | Fault-tolerant step sees a skippable error | Begins isolating the failing item |
| 5 | Framework retries via scan/recovery path | A/B/D can commit successfully; C is skipped |
| 6 | `onSkipInWrite(C, exception)` runs per listener contract | Can record to quarantine |
| 7 | Step continues until completion or another failure | `writeSkipCount` reflects skipped items |

**Never assume a fixed number of `write()` calls:** retries, rollbacks, item isolation, and transaction conditions can all generate extra calls. If every attempt still fails because the DB is down, skipping will not turn that outage into "bad data rows."

### Bulk Writer Considerations

With `JdbcBatchItemWriter` or writers batching SQL statements, an exception like `BatchUpdateException` may be wrapped by Spring as a `DataAccessException`; that exception **does not necessarily identify the exact bad item**. Do not blindly mark the whole chunk as bad data. To skip individual items, classify exceptions carefully and verify the framework can scan/isolate items after rollback.

Also remember: some DBs mark a transaction as unusable after any failed statement. Isolation attempts therefore require a fresh valid transaction; continuing SQL inside an aborted transaction causes every subsequent item to fail.

## 7. Why Must the Writer Be Idempotent?

**Idempotent** means reapplying the same operation for the same business identifier produces no new unintended effects. This matters because the writer may be re-invoked after:

- rolling back and retrying a chunk;
- scanning to isolate a write error;
- restarting a failed `JobInstance`;
- a worker crashing after writing but before metadata persists synchronously;
- re-delivering a message/partition in distributed execution.

| Writer style | Risk on replay | Design solution |
| --- | --- | --- |
| `INSERT` without unique key | Duplicate rows | Unique business key, conditional upsert/merge |
| `UPDATE balance = balance + amount` | Double-crediting or double-debiting | Ledger table with unique event ID, version checks, or deduplication |
| Sending emails inside `write()` | Duplicate emails when DB rolls back | Transactional outbox and idempotent delivery worker |
| Calling credit-card charge API | Multiple charges | End-to-end idempotency key; avoid coupling directly to chunk retry |
| Writing files outside DB transaction | File changed while DB rolled back | Stage temporary files, finalize via protocol, reconcile |
| Writer mutates item objects | Retry uses partially mutated objects | Keep outputs immutable; avoid mutating inputs |

**One transaction per chunk does not mean end-to-end exactly-once.** A DB transaction protects changes **participating in that transaction**. Out-of-DB side effects and metadata in separate transactions/resources still require their own recovery mechanisms.

### `processorNonTransactional()` Is Not a Default Optimization

In a fault-tolerant step, when the writer rolls back, the framework may re-run items through the processor. `processorNonTransactional()` can cache processor outputs when those outputs are safe to reuse. However, if the writer **mutated output state** (such as a JPA entity assigned an ID during a failed flush), caching that result can make the next retry fail differently.

Enable this optimization only after verifying that processor outputs are **immutable or safe to rewrite**, and that the writer does not mutate them in breaking ways.

## 8. Exception Classification: Do Not Skip All `DataAccessException`s

Starter classification examples for design (verify against actual exceptions thrown by your driver/ORM):

| Exception or error family | Retry? | Skip? | Notes |
| --- | --- | --- | --- |
| `InvalidInvoiceForWriteException` | No | Bounded | Deterministic data error; ideally caught earlier |
| `DeadlockLoserDataAccessException` / fitting transient errors | Bounded | No | Transient DB contention; retries can help |
| `CannotGetJdbcConnectionException` | Depends on policy and recovery window | No | Prolonged outage must fail the step |
| `DuplicateKeyException` | Usually no | Only if business-approved | Duplicates may indicate a bug/replay; do not blindly skip |
| Generic `DataIntegrityViolationException` | Usually no | Not by default | May indicate foreign key, schema, or consistency bugs |
| `OutOfMemoryError` / severe JVM errors | No | No | Never retry or skip in the writer |
| Unclassified exceptions | Not by default | No | Fail fast to investigate |

You should not blindly retry **every** `TransientDataAccessException` in every service. Some operations are non-idempotent or may already have produced side effects when the DB returns an error, requiring deeper classification and replay safety checks.

Avoid:

```java
.faultTolerant()
.skip(Exception.class)
.skipLimit(1000000)
```

This configuration hides driver errors, timeouts, logic flaws, and writer bugs. When specific exclusions are needed, `noSkip(SomeException.class)` refines the policy along the exception hierarchy. A skip limit must represent an **acceptable data-loss threshold**, not merely a large number to keep the job moving.

### Custom Rollback Rules Require Caution

In Spring Batch, **writer exceptions trigger rollback by default**, even with skip/retry enabled. `noRollback(SomeException.class)` can be used for known exceptions that do not corrupt the transaction; however, doing so when the DB has already marked the transaction rollback-only or after partial writes can cause inconsistent state.

`noRollback` **does not replace** `skip` or `retry` and does not turn an exception into a "harmless error." Consider it only after verifying the exact effect of that exception on your resource and transaction.

## 9. Differences Under Multi-Threaded Local Chunking

Adding `.taskExecutor(executor)` to a step does not add retry/skip automatically. It merely runs multiple **chunk executions** across worker threads; fault tolerance still requires explicit configuration.

```mermaid
flowchart LR
    STEP["One StepExecution"] --> POOL["TaskExecutor pool"]
    POOL --> A["Thread A: chunk 1 / TX-A"]
    POOL --> B["Thread B: chunk 2 / TX-B"]
    POOL --> C["Thread C: chunk 3 / TX-C"]
    B --> FAIL["Writer error → rollback TX-B"]
    A --> OK1["Commit TX-A"]
    C --> OK2["Commit TX-C"]
    FAIL --> REC["Retry / skip / fail per policy"]
```

Key considerations when combining writer fault tolerance with concurrency:

1. **Independent transactions:** Once chunk A commits, a failure in chunk B does not roll back A. On restart, already-committed data must be safe to re-encounter.
2. **Stateful readers:** A cursor-sharing reader may not be thread-safe. `SynchronizedItemStreamReader` serializes `read()`, yet **does not guarantee accurate checkpoints** when chunks commit out of order.
3. **Writer thread safety:** A singleton or step-scoped `ItemWriter` may be invoked concurrently by workers; never keep shared mutable buffer lists without synchronization and a clear contract.
4. **Step-scoped does not mean thread-scoped:** One `StepExecution` is shared across multiple threads/chunks; `@StepScope` does not give each thread an independent writer.
5. **Skip statistics:** `readSkipCount`, `processSkipCount`, and `writeSkipCount` are aggregated per `StepExecution`, not per worker thread. With partitioning, each partition typically gets its own `StepExecution`, so aggregate across partitions if business rules track a job-wide quota.
6. **Quotas and in-flight work:** Dispatched chunks can finish out of order. Do not assume from the log timestamp of the Nth skip that every worker will halt instantaneously.
7. **Downstream contention:** Retries can amplify lock waits, open connections, and transaction load when the pool is busy. Size concurrency to DB pool capacity and workload behavior.
8. **Thread-local context:** Transactions and logging MDC belong to the executing thread; they do not propagate automatically to another async thread spawned by the writer.

If output must be processed strictly once with tight checkpointing, consider **partitioning by fixed range/key** with isolated readers, an idempotent writer, and reconciliation. Multi-threaded steps require real restart testing, especially with shared readers/cursors.

## 10. Retry and Restart: Re-Running Does Not Mean Automatic Full Recovery

Distinguish clearly:

- **Retry:** Within the same step execution, re-attempting a failed operation per policy. The writer may receive previously attempted items again.
- **Skip:** Accepting failure to process a specific item. The job may complete, yet output data **lacks some source items**.
- **Restart:** After a `JobInstance` fails or stops, resuming via `JobRepository` metadata and reader/writer restart state. Steps already `COMPLETED` are skipped by default when restarting the same instance.
- **Quarantine replay:** A separate job re-submitting skipped items after data fixes; it **does not happen automatically** on restart.

Suppose chunks A, B, and C run concurrently: A committed, B rolled back leaving the step FAILED, and C may have committed. On restart, **never assume** every item between A's and C's checkpoints was committed. With an idempotent writer and business-key completeness/uniqueness checks, the application can handle re-reads and re-writes safely; if reader/checkpoint guarantees are insufficient, change the data-splitting strategy.

If `JobRepository` and the business database use **separate transaction managers**, metadata updates and business data can also diverge during a crash. Design idempotency, reconciliation, or transaction coordination accordingly rather than treating step status as sole proof every row exists.

## 11. Observing Properly with `SkipListener` and `StepExecution`

Never use `ItemWriteListener.onWriteError` to conclude an item was skipped. That callback can fire when an error is retried and **later writes successfully**. By contrast, `SkipListener.onSkipInWrite(item, throwable)` reflects items actually skipped in the write phase per the framework contract.

You can inspect `StepExecution` counters after the step finishes:

```java
long writeSkipped = stepExecution.getWriteSkipCount();
long readSkipped = stepExecution.getReadSkipCount();
long processSkipped = stepExecution.getProcessSkipCount();
long allSkipped = stepExecution.getSkipCount();
long committed = stepExecution.getCommitCount();
long rolledBack = stepExecution.getRollbackCount();
long written = stepExecution.getWriteCount();

log.info("stepExecutionId={} writeCount={} " +
                "skipRead={} skipProcess={} skipWrite={} " +
                "skipTotal={} commitCount={} rollbackCount={}",
        stepExecution.getId(), written,
        readSkipped, processSkipped, writeSkipped,
        allSkipped, committed, rolledBack);
```

The snippet assumes `stepExecution` comes from `StepExecutionListener.afterStep` or an equivalent step context, and `log` is the application logger. Counters aid diagnostics, but do not replace source-to-target record reconciliation after abnormal restarts.

For large workloads, persist a quarantine record containing:

| Field | Purpose |
| --- | --- |
| `sourceRecordId` / `invoiceId` | Stable source item identifier |
| `jobInstanceId`, `stepExecutionId` | Execution and restart traceability |
| `phase=WRITE`, `exceptionType` | Identifies the failing phase and error type |
| `errorCode` / sanitized message | Supports data remediation without leaking PII |
| `payloadReference` | Pointer to original payload in access-controlled storage |
| `recoveryStatus` | Tracks NEW, FIXED, REPLAYED, REJECTED |

Deduplicate quarantine entries by key. Spring Batch invokes skip listeners near commit time to support transactional audit persistence; however, crashes/restarts, out-of-transaction stores, or non-idempotent audit writes can still emit duplicates.

### Alerts Worth Having

- `writeSkipCount / source record count` ratio exceeds SLA (agree on the denominator).
- Unusual spike in rollback count relative to baseline.
- Sudden surge in DB retries correlated with connection-pool pending counts or lock waits.
- Repeated writer errors with the same exception across multiple items/chunks—signaling a **systemic error** rather than bad individual items.
- Job `COMPLETED`, yet successfully written invoice count differs from the expected valid count.

In Prometheus/Micrometer, avoid putting `stepExecutionId` or `invoiceId` in metric labels due to unbounded cardinality. Keep IDs in **structured logs** and query metadata via `JobRepository`; keep metric labels low-cardinality such as job name, step name, phase, and error family.

## 12. Cost of Retry/Skip and Measuring Bottlenecks

A writer inserting 500-item chunks via batch SQL can be very fast when all data is clean. If just 1 item fails and forces the framework to roll back and scan to isolate it, throughput can drop sharply compared to smaller chunks or pre-writer validation.

Illustrative example values:

| Scenario | Chunk size | Data errors | Hypothetical throughput | Notes |
| --- | ---: | ---: | ---: | --- |
| Clean data | 100 | 0 | 25,000 items/s | Baseline |
| 0.01% write errors | 100 | 100 / 1M | 20,000 items/s | Occasional rollback/scan overhead |
| 2% write errors | 100 | 20,000 / 1M | 4,000 items/s | Scanning dominates runtime; may hit skip quota |
| Validated before write | 100 | errors shifted to process skip | 22,000 items/s | Avoids bulk write failures; quality quota still required |

This table is not a benchmark and defines no standard speed. Measure directly on your application's data and database:

1. Establish a sequential baseline on clean data and realistic error rates.
2. Record `writeCount`, `writeSkipCount`, `rollbackCount`, elapsed time, writer call counts, and transaction counts.
3. Monitor `ItemWriter.write` duration, DB lock/connection waits, active workers, and executor queue depth.
4. Sweep chunk sizes (50, 100, 500) and effective concurrency (1, 2, 4) under identical inputs.
5. Deliberately inject deadlocks, timeouts, and mid-run kills to verify data after retry/restart.
6. If data errors occur frequently, move deterministic checks into the processor or an earlier validation step instead of relying on write scanning.

**Do not add threads to mask rollback overhead.** When the DB is already saturated, more concurrent chunks and retries raise pending connections and deadlocks, dragging throughput down.

## 13. Common Incidents

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Single bad row in writer fails the entire step | `faultTolerant` not configured or exception missing from skip policy | Check actual exception class and configure an explicit whitelist |
| `retryLimit` configured yet no retries occur | Missing `retry(ExceptionClass.class)` or exception wrapped in another type | Inspect stack trace and classify the actual thrown exception |
| Writer called multiple times for one invoice | Retries, rollbacks, and write scanning are expected behavior | Make writes idempotent; do not treat invocations as commits |
| `writeSkipCount=0` even though items were not written | Writer catches and swallows exceptions, or processor filters with `null` | Let exceptions reach the step; distinguish filtering from skipping |
| `skipLimit(10)` set yet custom policy skips more | `skipPolicy(custom)` replaces the default limit mechanism | Enforce quota via `skipCount` inside the custom policy |
| Chunk partially written despite rollback | Writer used an out-of-transaction resource or non-transactional side effect | Align TX boundaries; use outbox/idempotency |
| DB connection lost yet job ends `COMPLETED` | DB exception family marked skippable too broadly | Remove system errors from skip list; use bounded retries then fail |
| Write skips make the job extremely slow | Large chunks, item-by-item scanning, and frequent rollbacks | Validate early, narrow the skip whitelist, clean bad input |
| Multi-threaded step drops/duplicates records on restart | Shared reader state/checkpoint out of sync with commits, non-idempotent writer | Test kill/restart; switch to partitioning with dedicated readers if needed |
| `onWriteError` logs repeatedly while write skips stay zero | Errors retried and succeeded, or step eventually failed | Use `SkipListener.onSkipInWrite` and metadata to verify real skips |

## 14. Hands-On Exercises

**Exercise A — Measure default behavior.** Configure a step with `chunk(4)` without `faultTolerant()`. Supply 4 invoices where the 3rd has a negative amount and the writer throws an exception. Observe chunk rollback, `FAILED` status, and confirm the DB contains no changes from that chunk when all statements share the transaction.

**Exercise B — Enable bounded write skips.** Add `faultTolerant().skip(InvalidInvoiceForWriteException.class).skipLimit(2)`. With 1 negative invoice, verify valid items commit and `writeSkipCount` increments. With 3 negative invoices, verify the step fails once skips exceed the quota.

**Exercise C — Retry transient failures.** Simulate a recoverable `TransientDataAccessException` (e.g., writer fails twice then succeeds) with bounded retry configured. Confirm success does not increment `writeSkipCount`. Next, simulate a persistent failure and verify the step fails.

**Exercise D — Prove idempotency.** Let one chunk succeed and trigger failure in another; restart the exact `JobInstance` or replay inputs under controlled scenarios. Compare row counts, business keys, and final values to ensure no duplicate writes or unintended overwrites occur.

**Exercise E — Local chunking.** Enable a 4-worker pool with concurrency-safe reader/writer, trigger a deterministic error in one chunk and a transient DB error in another. Observe `thread`, `stepExecutionId`, and commit/rollback counts. Reconcile source/target records and final skip counts; never infer commit order from log order.

**Exercise F — Quarantine and replay.** Persist `onSkipInWrite` events keyed by business key into a quarantine table with a unique constraint. Fix the bad invoices, run a dedicated replay job, and run replay a second time. Ensure backfilling creates no duplicates.

### Production Readiness Checklist

- [ ] Exceptions are classified into **retryable**, **skippable**, and **fatal** per business rules.
- [ ] Hard skip quotas, data-quality thresholds, and alerts are defined.
- [ ] Writer **never swallows errors** and writes only through well-understood transactions/resources.
- [ ] Writer is safe under re-execution; out-of-transaction side effects use idempotency/outbox.
- [ ] `SkipListener` and quarantine handling exist for rejected items.
- [ ] Tested write scanning, rollbacks, retry exhaustion, skip exhaustion, and restarts.
- [ ] Reader/processor/writer verified thread-safe whenever `TaskExecutor` is enabled.
- [ ] Measured throughput of **successfully committed** items, rollbacks, DB waits, and scan overhead.

## 15. Official References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Intercepting Step Execution / SkipListener](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/intercepting-execution.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)

> **Version scope:** Code here targets Spring Batch **5.2.x** (`chunk(size, transactionManager)`, `faultTolerant()`, `TaskExecutor`). Spring Batch 6 changes builders and packages, so verify against the Javadoc for your exact version; avoid mixing 5.x and 6.x APIs in the same example.

**Takeaway:** `ItemWriter` can receive multiple items within **one chunk transaction**. Writer errors roll back by default and can fail the step. Retry and skip require explicit exception classification and policies; even when configured, the writer may be invoked multiple times and must remain safe across transactions, idempotency, restarts, and concurrent execution.
