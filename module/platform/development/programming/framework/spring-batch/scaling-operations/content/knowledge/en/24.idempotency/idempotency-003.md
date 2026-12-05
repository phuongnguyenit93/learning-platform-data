# Process indicator pattern: preventing duplicate processing when scaling Spring Batch

In a high-volume batch processing system, having a record **read or processed multiple times** is not always an error: retries, restarts, worker crashes, broker redeliveries, and multiple threads can all cause the same work to reappear. The real bug happens when those executions produce **duplicate business side effects**: double-counting revenue, sending two invoices, or recording duplicate transactions. The **Process indicator pattern** stores **processing state directly alongside the work data** so the program knows which records remain unfinished and can skip or continue in a controlled manner.

This lesson belongs to the **Idempotency** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Within the scope of scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed workers, we will distinguish process indicators from regular checkpoints, build duplicate-safe transactions, handle worker contention, design failure restarts, and select architectures based on database/broker characteristics. Examples use Java/Spring Batch **5.x** and PostgreSQL; PostgreSQL-specific SQL features are explicitly noted.

## 1. What is the Process indicator pattern?

Each work record carries a **processed flag** (*process indicator*) in the source table or a related status table:

```text
incoming_invoice
+----+------------+----------+-----------+
| id | account_id | amount   | processed |
+----+------------+----------+-----------+
| 11 | 100        | 150.00   | false     |
| 12 | 100        | 80.00    | true      |
| 13 | 200        | 95.00    | false     |
+----+------------+----------+-----------+
```

Workers only need to complete business work for records where `processed=false`; after writing the outcome successfully, they flip `processed=true` **in the same transaction** as the data write they protect. If a completed record is processed again, the flag update must detect that the work was already accepted earlier and **avoid applying the side effect a second time**.

The pattern has two common variants:

1. **Boolean indicator:** `processed=false/true`, suitable when the workflow has only two basic states and does not require long-lived worker ownership.
2. **Lifecycle state:** `NEW → CLAIMED → DONE`, with `claimOwner`, `leaseUntil`, `attemptCount`, and `lastError`; suitable when multiple workers compete for work, stalled jobs must be reclaimed, and auditing is required.

**The indicator's meaning must be unambiguous:** `DONE` means **the business side effect has been properly committed**, not merely "pulled a message from the queue" or "started calling the API". Marking completion too early causes the system to skip records that were never truly processed.

## 2. Why is it useful in distributed workloads?

Suppose one million invoices are processed overnight:

- The manager creates 64 partitions, each processed in chunks by a worker.
- Worker A commits 100 records, then crashes before sending its reply.
- The broker or job restart causes those 100 records to be read again.
- Worker B or a new thread picks up the same work again.

If the business writer simply runs `UPDATE account_total SET amount = amount + :value`, duplicates produce incorrect totals. If the same DB stores the **indicator** and only adds after "claiming processing ownership" once, Worker B sees the work is already complete and skips it.

```mermaid
flowchart LR
    R["Reader reads record"] --> T{"Indicator still NEW?"}
    T -- No --> S["Skip side effect"]
    T -- Yes --> G["Conditional UPDATE / claim inside DB transaction"]
    G --> C{"UPDATE row count = 1?"}
    C -- No --> S
    C -- Yes --> W["Write business update in same transaction"]
    W --> K{"Commit succeeded?"}
    K -- Yes --> D["Indicator DONE and side effect take effect together"]
    K -- No --> B["Roll back both; eligible for retry"]
```

This pattern reduces reliance on the reader remembering its **last position**: work completion state lives in durable data. However, it does **not** automatically solve every restart, concurrency, or delivery challenge, especially when work data and the indicator live in separate systems.

## 3. Three state layers that must not be conflated

| Layer | Example | What does it prove? | What does it NOT prove? |
| --- | --- | --- | --- |
| Spring Batch metadata | `JobExecution`, `StepExecution`, `ExecutionContext` | Progress and checkpoints from the job/step viewpoint | That all external/out-of-transaction effects occurred once |
| Process indicator | `incoming_invoice.processed=true` | A specific business operation completed **per design contract** | That the broker sent a reply or the manager recorded step progress |
| Middleware delivery | Message ACK, offset commit, reply | Transport-level acknowledgment between consumer and broker | That DB writes and external APIs committed properly |

The two states "job `COMPLETED`" and "all indicators `DONE`" must be **reconciled**, not treated as substitutes. If a business transaction commits while `JobRepository` in another database has not updated yet, the job may reprocess items. The indicator acts as a business guardrail when checkpoints and side effects do not share an atomic transaction.

## 4. Core condition: marking and business writing must be atomic

Suppose there are two operations:

```text
A. Add 150.00 to customer total
B. Mark invoice #11 processed=true
```

If A commits, B fails, and the system retries, the total can increase again. If B commits and A fails, workers skip an unprocessed invoice. For the indicator to represent success, **A and B must be in the same transaction**, or use a protocol providing equivalent guarantees when systems do not share a DB.

**Desired invariant:**

```text
processed = true  =>  business work committed successfully
processed = false =>  business work not yet confirmed; safe to process (or retry)
```

The converse is **not strictly guaranteed** if an operation emitted a side effect to an external system before the transaction rolled back. For example, sending an email and then rolling back the DB leaves `processed=false` while the recipient already received the email. For payment APIs, emails, and message publishing, you need **target-side idempotency keys** or a transactional outbox with proper replay handling.

## 5. Minimal schema: input and business outcome

PostgreSQL example:

```sql
CREATE TABLE incoming_invoice (
    id             BIGINT PRIMARY KEY,
    account_id     BIGINT NOT NULL,
    amount         NUMERIC(18, 2) NOT NULL,
    processed      BOOLEAN NOT NULL DEFAULT FALSE,
    processed_at   TIMESTAMPTZ NULL
);

CREATE TABLE account_total (
    account_id     BIGINT PRIMARY KEY,
    total_amount   NUMERIC(18, 2) NOT NULL DEFAULT 0
);

CREATE INDEX ix_incoming_invoice_unprocessed
    ON incoming_invoice (id)
    WHERE processed = FALSE;
```

`ix_incoming_invoice_unprocessed` is a **PostgreSQL partial index**, useful when querying unprocessed records while the share of `processed=true` rows is very large. Other databases may not support the exact syntax; choose indexes matching your query patterns and workload.

In this example, a unique invoice ID represents **one operation allowed to affect the total at most once**. If an invoice can be adjusted, refunded, or undergo multiple independent workflows, do not share a single `processed` boolean across all operations; maintain states or idempotency keys per **operation type and business version**.

## 6. Duplicate-safe SQL using conditional UPDATE

The most critical rule is **never check `processed` and write data in two separate transactions**. Put the condition directly inside the `UPDATE` statement:

```sql
BEGIN;

UPDATE incoming_invoice
   SET processed = TRUE,
       processed_at = CURRENT_TIMESTAMP
 WHERE id = :invoiceId
   AND processed = FALSE;

-- Only when the UPDATE returns exactly 1 row:
UPDATE account_total
   SET total_amount = total_amount + :amount
 WHERE account_id = :accountId;

COMMIT;
```

This is a **control-flow SQL pattern**: application code must inspect the updated row count and execute the second statement only when it equals `1`. If it returns `0`, the record may already be processed, missing, or claimed by another worker; classify accordingly based on operational requirements.

### Why mark first and add second?

Inside **the same database transaction**, updating the `incoming_invoice` row acquires a DB lock on that row. If two workers process ID 11 concurrently, only one worker can transition `processed=false` to `true` and proceed to the side effect after checking affected rows. The second worker either waits or no longer matches the condition; it will not add a second time.

If adding the amount or committing fails, the transaction rolls back both `processed=true` and the added amount. **Marking first inside the transaction is not premature completion**, because nothing is committed externally until the entire transaction succeeds.

Conversely, writing:

```sql
SELECT processed FROM incoming_invoice WHERE id = :invoiceId;
-- Both workers read FALSE.
UPDATE account_total SET total_amount = total_amount + :amount
WHERE account_id = :accountId;
UPDATE incoming_invoice SET processed = TRUE WHERE id = :invoiceId;
```

without appropriate locking/conditions in a single transaction causes a **check-then-act race**: both workers see `false` and both add to the balance.

**Guarantee scope:** both tables must participate in **the same database transaction** coordinated by one transaction manager. If the indicator lives in DB A while the business write targets DB B or an external API, this technique **does not create cross-system atomicity by itself**.

## 7. Spring Batch 5.x configuration: writer with indicator gate

The following example intentionally places **both the business update and the indicator update inside the same `ItemWriter`**. A Spring Batch chunk-oriented step invokes the writer inside the transaction configured via `PlatformTransactionManager`.

DTO definition:

```java
import java.math.BigDecimal;

public record InvoiceWork(
        long id,
        long accountId,
        BigDecimal amount,
        boolean processed) {}
```

Spring Batch 5.x writer:

```java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class InvoiceBusinessWriterConfiguration {

    @Bean
    ItemWriter<InvoiceWork> invoiceWriter(JdbcTemplate jdbcTemplate) {
        return chunk -> {
            for (InvoiceWork item : chunk) {
                int acquired = jdbcTemplate.update(
                        """
                        UPDATE incoming_invoice
                           SET processed = TRUE,
                               processed_at = CURRENT_TIMESTAMP
                         WHERE id = ?
                           AND processed = FALSE
                        """,
                        item.id());

                if (acquired == 0) {
                    // Already completed or no longer valid; do not add amount.
                    // If required by business rules, re-read status and classify.
                    continue;
                }
                if (acquired != 1) {
                    throw new IllegalStateException("Indicator UPDATE was not unique");
                }

                int updated = jdbcTemplate.update(
                        """
                        UPDATE account_total
                           SET total_amount = total_amount + ?
                         WHERE account_id = ?
                        """,
                        item.amount(), item.accountId());

                if (updated != 1) {
                    throw new IllegalStateException(
                            "Unable to update account " + item.accountId());
                }
            }
        };
    }
}
```

**Conditions for this example to be correct:**

1. `JdbcTemplate` points to the **same DataSource** managed by the worker step's transaction manager; both `UPDATE` statements participate in the **same chunk transaction**.
2. `account_total` already has a row per `account_id`; if missing, throwing an exception rolls back the indicator and other business writes in the chunk. If accounts must be auto-created, design an `INSERT ... ON CONFLICT` with the proper unique key.
3. Each invoice corresponds to **at most one addition** to `account_total`. If another flow edits invoices/amounts, snapshot or version them.
4. `UPDATE processed` must never commit independently before `UPDATE account_total`; do not use `REQUIRES_NEW`, separate autocommit, or two DataSources outside a shared transaction.
5. If `acquired=0` happens due to a missing ID or invalid state, production systems may need to **raise an error** instead of `continue`. The example uses "skip already processed" for illustration.

**Important caveat:** Spring Batch's `WRITE_COUNT` reflects items passed into the writer by the framework, **not necessarily the rows actually added to `account_total`** if the writer intentionally skips duplicates. Also track application-defined `businessOperationsApplied` and deduplication counters.

## 8. Readers must avoid "skipping items" caused by mutating the dataset

A **classic bug** is using `JdbcPagingItemReader` filtered by `processed = FALSE` while the writer simultaneously sets it to `TRUE`. Because paging readers paginate results, shrinking the result set after every chunk can cause the reader to **skip over** unprocessed rows.

Illustration using **offset paging**:

```text
Initially unprocessed: 1, 2, 3, 4, 5, 6
Page size = 2

Read 1: OFFSET 0 -> 1, 2
Writer marks 1,2 = TRUE
Remaining unprocessed: 3,4,5,6

Read 2: OFFSET 2 -> 5,6
Result: 3,4 are skipped!
```

This does not claim that **every database paging implementation** always uses raw `OFFSET` as shown; many readers optimize via sort keys or keyset pagination. Still, **filtering on a column mutated by the writer risks dataset instability**, especially on restart or with multiple workers. Do not pick `WHERE processed=FALSE` + paging just because the SQL looks simple; inspect the exact SQL generated by the reader and test with commits between pages.

### 8.1. Safe starting approach: read a stable key range

A straightforward pattern to start with:

1. The reader fetches data by **fixed primary key ranges**, without filtering on `processed`.
2. The writer uses `UPDATE ... WHERE processed=FALSE` to decide whether to apply the side effect.
3. Each partition owns a non-overlapping key range.
4. On restart, some items may be re-read, but business writes are not repeated.

In exchange, the reader may read already-processed items; this is a **trade-off between read cost and restart simplicity**. For very large datasets, design dedicated source queries or claiming mechanisms proven not to skip records.

## 9. Example JdbcPagingItemReader over a fixed key range

In remote partitioning, the manager passes `minId` and `maxIdExclusive` via each worker's `ExecutionContext`. The reader scans the range stably:

```java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceWorkReaderConfiguration {

    @Bean
    @StepScope
    JdbcPagingItemReader<InvoiceWork> invoiceWorkReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxIdExclusive']}")
                    Long maxIdExclusive) {

        if (minId == null || maxIdExclusive == null
                || minId >= maxIdExclusive) {
            throw new IllegalArgumentException("Invalid partition range");
        }

        return new JdbcPagingItemReaderBuilder<InvoiceWork>()
                .name("invoiceWorkReader")
                .dataSource(dataSource)
                .selectClause("SELECT id, account_id, amount, processed")
                .fromClause("FROM incoming_invoice")
                .whereClause("WHERE id >= :minId AND id < :maxId")
                .parameterValues(Map.of(
                        "minId", minId,
                        "maxId", maxIdExclusive))
                .sortKeys(Map.of("id", Order.ASCENDING))
                .rowMapper((rs, rowNum) -> new InvoiceWork(
                        rs.getLong("id"),
                        rs.getLong("account_id"),
                        rs.getBigDecimal("amount"),
                        rs.getBoolean("processed")))
                .pageSize(200)
                .saveState(true)
                .build();
    }
}
```

The reader SQL **does not filter on `processed`**, so writer flag updates do not shrink the reader's selected key set. However, keep the snapshot/range fixed and do not allow `id` to change between run and restart. The `processed` boolean returned by the reader may already be stale by the time the writer runs; **never rely on the previously read boolean for the final decision**. The conditional `UPDATE` in the writer is the *atomic gate*.

`saveState(true)` lets the paging reader persist state for Spring Batch restarts. This **does not make the reader thread-safe when shared across multiple threads within the same `StepExecution`**. In remote partitioning, each partition gets its own `@StepScope` reader; in a multi-threaded step, use a thread-safe reader design or proper synchronization per the documentation.

### 9.1. Wiring the worker step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step processInvoicePartition(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        JdbcPagingItemReader<InvoiceWork> invoiceWorkReader,
        ItemWriter<InvoiceWork> invoiceWriter) {
    return new StepBuilder("processInvoicePartition", repository)
            .<InvoiceWork, InvoiceWork>chunk(200, transactionManager)
            .reader(invoiceWorkReader)
            .writer(invoiceWriter)
            .build();
}
```

This is a method inside a `@Configuration` class. `InvoiceWork`, datasource, processor (if needed), job, and manager partitioner beans are declared separately. **Make sure `transactionManager` serves the same datasource** used by the business writer and indicator. If `JobRepository` metadata lives in a different DB, there is no default distributed transaction; the process indicator gate mitigates duplicate processing when checkpoints have not yet updated.

## 10. Comparing process indicators with checkpoints

| Aspect | Checkpoint / `ExecutionContext` | Process indicator |
| --- | --- | --- |
| Storage location | `JobRepository` | Business table / inbox table |
| State represented | How far the reader has read/committed | Whether a specific business operation completed |
| Granularity | Position, page, keyset, or item stream state | Usually per row or operation key |
| Best suited for | Restarting steps with ordered input and stable snapshots | Retries, replays, redeliveries, competing workers |
| If source data changes | Position/checkpoint can drift | Indicator still blocks key duplicates, though versioning/snapshots remain necessary |
| Atomic with business write | Depends on transaction topology | Can be atomic if in the same DB transaction |
| Overhead | Small state, updated per chunk | Extra columns/indexes, row updates/locks, and vacuuming |

**Both mechanisms complement each other.** Checkpoints reduce how much data must be re-read; indicators protect business operations when the same ID is seen again. You do not need to disable checkpoints to "prove idempotency".

### 10.1. When might saveState(false) be considered?

Some process indicator designs allow the reader to **avoid saving position**, scanning unfinished work on every restart. `saveState(false)` may be intentional when:

- The reader uses a `NEW`-finding strategy proven not to skip items under mutations.
- All side effects pass through an atomic/idempotent gate.
- Re-scanning many records on restart is acceptable.
- No other reader state needs recovery.

**Never use `saveState(false)` as a quick fix for concurrent reader bugs.** A reader holding mutable cursor/paging state does not become thread-safe simply by disabling checkpoint persistence.

## 11. Multiple concurrent readers: "SELECT WHERE NEW" alone is not enough

Two workers may both read record 11 with `processed=false`:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Database
    A->>DB: SELECT id=11, processed=false
    B->>DB: SELECT id=11, processed=false
    DB-->>A: false
    DB-->>B: false
    A->>DB: UPDATE ... WHERE processed=false
    DB-->>A: 1 row claimed
    B->>DB: UPDATE ... WHERE processed=false
    Note over DB,B: Waits or matches nothing after commit
    DB-->>B: 0 rows
    A->>DB: Side effect in same transaction + COMMIT
    Note over B: Does not execute side effect a second time
```

In PostgreSQL under the default `READ COMMITTED` isolation level, conditional updates on the same primary key contend via row locks. **The writer example in Section 7 checks affected rows** and updates the account only after winning the claim. Test on your actual database, transaction isolation, and infrastructure; do not assume all datastores share identical semantics.

### 11.1. Why not use Java synchronized?

`synchronized` only coordinates threads inside **a single JVM**. With 8 worker processes on 8 machines, a lock in Worker A knows nothing about Worker B. Only **DB unique constraints, conditional mutations, row locking, or distributed leasing/fencing** coordinate across processes.

### 11.2. Why are non-overlapping partitions still needed?

An atomic gate stops duplicate balance additions, but it does not eliminate read overhead, DB lock contention, or broker redeliveries. When partitioning by ID, tenant, or file, still define non-overlapping ranges to minimize contention. Idempotency is the **last line of defense**, not an excuse for sloppy partitioner design.

## 12. Claim–lease–complete for long-running work queues

Boolean `processed` fits short-lived DB transactions. However, an operation calling a multi-minute API should not hold DB row locks or transactions open for the entire call. Instead, use lifecycle states:

```text
NEW -> CLAIMED(owner, claimVersion, leaseUntil) -> DONE
           |
           +-> FAILED_RETRYABLE -> NEW (with backoff)
           +-> DEAD_LETTER (non-recoverable error)
```

**Claim** establishes temporary ownership; **lease** allows reclaiming work if a worker crashes; a **fencing token** or claim version prevents a stale worker from falsely completing work after ownership has transferred.

Illustrative PostgreSQL schema:

```sql
ALTER TABLE incoming_invoice
    ADD COLUMN process_status VARCHAR(20) NOT NULL DEFAULT 'NEW',
    ADD COLUMN claim_owner VARCHAR(100),
    ADD COLUMN claim_version BIGINT NOT NULL DEFAULT 0,
    ADD COLUMN lease_until TIMESTAMPTZ,
    ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0;
```

This is an **illustrative extended variant**, not a ready-to-run production migration on tables already using `processed` without migrating legacy rows. In real applications, align `process_status` with legacy flags, add check constraints, and plan backfills.

### 12.1. Claiming a batch without contention

PostgreSQL example using `FOR UPDATE SKIP LOCKED`:

```sql
WITH candidate AS (
    SELECT id
      FROM incoming_invoice
     WHERE process_status = 'NEW'
        OR (process_status = 'CLAIMED' AND lease_until < CURRENT_TIMESTAMP)
     ORDER BY id
     LIMIT :batchSize
     FOR UPDATE SKIP LOCKED
)
UPDATE incoming_invoice i
   SET process_status = 'CLAIMED',
       claim_owner = :workerId,
       claim_version = claim_version + 1,
       lease_until = CURRENT_TIMESTAMP + INTERVAL '5 minutes',
       attempt_count = attempt_count + 1
  FROM candidate c
 WHERE i.id = c.id
RETURNING i.id, i.account_id, i.amount,
          i.claim_owner, i.claim_version, i.lease_until;
```

The claim transaction should be **short**: commit immediately after claiming. The worker then processes the payload, executes side effects per protocol, and transitions to `DONE` if it is still the valid owner. When a lease expires, another worker can reclaim the task, so **at-least-once processing still occurs**.

### 12.2. Completion with fencing

```sql
UPDATE incoming_invoice
   SET process_status = 'DONE',
       processed = TRUE,
       processed_at = CURRENT_TIMESTAMP,
       claim_owner = NULL,
       lease_until = NULL
 WHERE id = :invoiceId
   AND process_status = 'CLAIMED'
   AND claim_owner = :workerId
   AND claim_version = :claimVersion;
```

Only when affected rows = `1` did the worker still hold valid completion authority for that **claim version**. `0` means the claim expired/transferred, the ID is invalid, or the work already finished. Inspect the state and handle the result according to contract.

**Design warning:** if Worker A's lease expires after calling an external API, and Worker B claims and calls the API again, `UPDATE ... claim_version` only stops A from falsely marking `DONE`—**it cannot undo A's API call**. You need a **business idempotency key forwarded downstream** or downstream-enforced fencing tokens; otherwise leases aid scheduling without guaranteeing exactly-once execution.

## 13. Process indicators in remote partitioning and remote chunking

### 13.1. Remote partitioning

The manager builds an `ExecutionContext` ID range for each worker `StepExecution`. Partition-scoped readers read a stable ID set, and writers pass through the conditional indicator gate:

```text
Manager partition 00 -> [0, 100000)
Manager partition 01 -> [100000, 200000)
Manager partition 02 -> [200000, 300000)
```

If `partition01` fails and the job restarts with the same `JobInstance`, `StepExecution`/checkpoints resume unfinished work; the indicator prevents duplicate effects if a side effect committed before the checkpoint saved. Key requirement: **partition keys, ranges, source snapshots, and identifying JobParameters must remain stable**.

### 13.2. Remote chunking

The manager sends `ChunkRequest` messages and workers return `ChunkResponse`. If a worker commits and crashes before replying, the broker may redeliver the same chunk. On the worker, writers use operation keys or process indicators to protect business state; the manager still needs proper `jobId/sequence` correlation to record outcomes.

**Do not use the indicator as a substitute for replies:** `processed=true` proves work finished per the DB contract, yet the manager may still be waiting for `ChunkResponse`. Build reply/ACK recovery and pending-request reconciliation. Because workers in remote chunking do not each own a `StepExecution` like in remote partitioning, do not look for worker partition state in `JobRepository` and assume metadata is missing.

## 14. External side effects: inbox and outbox

If a worker sends emails, publishes events, or calls payment gateways, a DB `processed` flag alone is insufficient:

```text
DB transaction A:  marked DONE
External API B:    may fail, time out, or succeed with a lost reply
```

Two approaches to consider:

1. **Inbox/deduplication table:** persist a unique operation key in the same transaction as the DB business update. Redelivered messages are still received, but the business operation applies only once.
2. **Transactional outbox:** in the same DB transaction, insert an outbox event row alongside the business update and indicator. A separate publisher dispatches events from the outbox; downstream consumers **must still be idempotent** because the publisher can resend after a crash.

Minimal outbox example:

```sql
CREATE TABLE business_outbox (
    event_id       UUID PRIMARY KEY,
    operation_key  VARCHAR(100) NOT NULL UNIQUE,
    event_type     VARCHAR(80) NOT NULL,
    payload        JSONB NOT NULL,
    published_at   TIMESTAMPTZ NULL
);
```

In the same transaction that updates `account_total` + `incoming_invoice.processed`, insert an outbox event keyed by a durable `operation_key`. The publisher provides at-least-once delivery; consumers deduplicate using `event_id/operation_key`. Never invoke an external API and treat `processed=true` alone as an exactly-once guarantee.

## 15. Inspecting failure windows

| Failure point | What is the indicator state if in the same DB transaction? | Expected behavior |
| --- | --- | --- |
| Crash before conditional update | `false` | Can be reprocessed |
| Crash after indicator update, **before commit** | Transaction rolls back, `false` | Can be reprocessed without duplicates |
| Crash after business update, **before commit** | Both business update and indicator roll back | Can be reprocessed |
| Commit succeeded, worker crashes before reply/ACK | `true` | Broker may redeliver; writer skips side effect |
| Reader saw stale `false`; another worker committed | DB actually holds `true` | Conditional update returns `0`; no second write |
| Data error causes writer to throw exception | Transaction rolls back | Retry/skip per policy; not marked `DONE` |
| External API succeeded, then DB transaction rolled back | Indicator remains `false` | Requires downstream idempotency/outbox; indicator alone is insufficient |
| Lease expired while old worker kept running | Claim changed owner/version | Fencing blocks stale completion; external side effects still require deduplication |

**Do not ignore "unknown" states:** a database timeout can happen after the server committed when the client missed the commit ACK. On retry, the conditional indicator gate and unique business key reconcile against committed state instead of blindly re-applying side effects.

## 16. Retry, skip, and non-recoverable errors

Spring Batch can retry transient exceptions in chunk-oriented steps. With process indicators:

- **Transient errors:** deadlocks, DB timeouts—retry after rollback with bounded backoff.
- **Data errors:** invalid records must move to `REJECTED/DEAD_LETTER` or be recorded under an explicit skip policy; never mark `DONE` if the side effect did not execute.
- **Uncertain commit errors:** verify the indicator and business-key outcome before re-invoking external services.
- **Schema/serializer errors:** can occur **before reader/processor/writer** when remote messaging deserializes payloads, requiring broker-level monitoring and DLQs.

If an `ItemWriter` runs multiple side-effect statements and one throws an exception, Spring Batch typically rolls back the chunk transaction according to configured rules. **Never blindly apply `noRollback(...)`** to errors affecting the indicator, or the flag may commit while business state remains incomplete.

With skip policies, clearly distinguish **DONE**, **SKIPPED**, and **FAILED**. A skipped record might never be re-read if a reader only filters `NEW`; build a dedicated handling workflow for errored records.

## 17. Measuring bottlenecks when indicators add contention

Indicators improve correctness, yet every record requires at least one mutation/lock to transition state. As workers scale up, the DB can become the new bottleneck.

| Metric | Meaning |
| --- | --- |
| `rowsRead/sec` | Reader throughput, which may include re-read `DONE` records |
| `businessOperationsApplied/sec` | Committed valid side effects—the primary productivity KPI |
| `duplicateGateRejected/sec` | Multiple workers or restarts encountering the same operation again |
| `indicatorUpdateLatency` p95/p99 | Lock and update cost on the process indicator |
| Lock waits/deadlocks/rollbacks | Contention between workers |
| `NEW/CLAIMED/DONE` backlog & oldest age | Pending work and stuck leases |
| Retry/redelivery/DLQ | Instability in broker and workers |
| `JobExecution`/`StepExecution` status | Overall batch step health |
| Missing/duplicate business IDs | Final data correctness |

### 17.1. Illustrative sizing

```text
Input:                          2,000,000 invoices
Chunk size:                           200
Logical chunks:                    10,000
4 workers x 2 consumers:               8 concurrent lanes (theoretical)
```

Scaling to 16 or 32 consumers will not double or quadruple throughput if they all update a small number of `account_total.account_id` rows. **Row-lock hotspots** can make wait times outweigh parallelism gains. Partition by `account_id` to reduce contention, aggregate via staging tables before merging, or enforce ordered processing per business key.

**Measure throughput by accurately committed business operations, not just items returned by readers or broker ACKs.**

## 18. Mandatory pre-production testing

A test lab should include a real PostgreSQL instance (or equivalent DB), `JobRepository`, a fixed input dataset, and the ability to kill workers at critical boundaries. Test with 1,000 invoices:

1. **Baseline:** run a single worker; all indicators become `DONE`, and sums by `account_id` match exact input totals.
2. **Replay:** re-run the same 1,000 records using a reader without `processed` filtering; totals remain unchanged, and duplicate-gate metrics increment accurately.
3. **Two workers, same ID:** intentionally assign the same ID to two workers; after commit, the total increases only once.
4. **Crash after indicator update before commit:** force rollback; verify both the flag and total revert to pre-transaction state.
5. **Crash after commit before reply/ACK:** redeliver the same request; the flag does not magically deliver the reply, yet the business side effect is not duplicated.
6. **Paging regression:** test a reader filtering `processed=false` while flipping flags between pages to observe skips; compare against a stable ID-range reader.
7. **Restart JobInstance:** keep identifying parameters/snapshot stable, inspect `ExecutionContext` and actual applied operation count.
8. **Business update failure:** omit an `account_total` row; verify the writer throws and the indicator rolls back.
9. **Lease expiry:** Worker A remains alive after lease expires; B reclaims. Fencing rejects stale completion, while downstream remains idempotent.
10. **External side effect:** publish to outbox and kill the publisher before marking published; confirm the consumer deduplicates redelivered events.
11. **Load test:** run concurrency 1, 2, 4, 8, 16 with identical inputs; record throughput, lock waits, deadlocks, CPU/heap, and DB pool metrics.

### Data reconciliation SQL

```sql
-- Remaining unprocessed work
SELECT COUNT(*) AS remaining
FROM incoming_invoice
WHERE processed = FALSE;

-- Reconcile input totals per account against target balances
SELECT i.account_id,
       SUM(i.amount) AS expected_total,
       a.total_amount AS actual_total
FROM incoming_invoice i
JOIN account_total a ON a.account_id = i.account_id
GROUP BY i.account_id, a.total_amount
HAVING SUM(i.amount) <> a.total_amount;
```

The second query only holds in a **lab setup** where `account_total` starts at `0` and only input invoices contribute. Real systems with prior balances, adjustments/cancellations, or multiple sources must reconcile by **snapshot, operation type, and period** rather than summing the entire table.

### What should writer unit/integration tests verify?

An essential test case: open a transaction, invoke the writer with `InvoiceWork(id=11, amount=150)`, verify the indicator updates and the account increases by `150`. Commit, call the writer a second time with the same ID, and verify the account stays unchanged. Repeat across two concurrent transactions and test rollback after the conditional update. **Unit tests mocking `JdbcTemplate` cannot prove atomicity or row locking**; write integration tests against a real database.

## 19. When NOT to use a process indicator

The pattern is not always optimal:

| Situation | Drawback | Alternatives to consider |
| --- | --- | --- |
| Read-only or external data source | Cannot add/update status columns on source | Separate inbox/deduplication table, staging DB |
| Billions of immutable records | Flag updates cause write amplification, index churn, vacuuming | Immutable event log + business idempotency key / checkpoint |
| Side effects are mostly external payments/APIs | Indicator cannot be atomic with remote APIs | Downstream idempotency keys, appropriate outbox/saga |
| Many workers updating one hot row | Lock contention limits scaling | Shard by business key, staging/aggregation |
| One input passes through multiple workflow versions | A single boolean cannot represent states | Key by operation + workflow version, state machine |
| Need to reset/reprocess historical slices | Setting `processed=false` risks repeating side effects | Compensating runs/events, versioned operation keys |

If a job simply scans an immutable file sequentially once a day with stable checkpoints and no dangerous replay, adding an indicator column per item can be unnecessary overhead. Choose patterns based on **actual failure points** and **required data guarantees**.

## 20. Self-check exercises

**Question 1.** Why can `if (!processed) { updateBalance(); markProcessed(); }` fail with two workers?

**Answer:** It is a check-then-act race unless locked/updated atomically within the same DB transaction. Both workers can read `false` and credit the balance twice. Use conditional `UPDATE ... WHERE processed=false`, inspect affected rows, and perform the business write in the same transaction.

**Question 2.** Does `processed=true` always prove an email was sent exactly once?

**Answer:** No. Sending email sits outside the DB transaction; it could succeed while the DB rolls back, or the DB could commit while email sending fails. You need an outbox/downstream idempotency and recovery mechanism.

**Question 3.** `JdbcPagingItemReader` filters `processed=false`, while the writer flips the flag to `true` between pages. What bug can occur?

**Answer:** The paginated dataset shrinks dynamically, causing skips or duplicate reads depending on paging algorithm/SQL/isolation. Read by stable key ranges, or use a claiming/reader strategy explicitly tested against indicator mutations.

**Question 4.** Why doesn't `saveState(false)` make a stateful `ItemReader` thread-safe?

**Answer:** It only changes whether restart state is persisted; it does not protect mutable cursor/paging positions from concurrent access.

**Question 5.** Worker A holds a lease until 10:00, stalls until 10:01. Worker B reclaims the task and calls the API. Does the fencing version prevent A from having called the API at 10:00:59?

**Answer:** No. Fencing controls completion authority at the DB or a fencing-aware downstream; it cannot undo external side effects already executed. The API needs an idempotency key or appropriate compensation.

**Question 6.** Why are broker ACKs and `JobExecution=COMPLETED` still insufficient to prove 1,000 invoices were written exactly once?

**Answer:** ACKs are transport-level and `JobRepository` tracks batch state. You must reconcile business keys, indicators, side effects, and actual deduplication mechanisms.

**Question 7.** If `incoming_invoice` and `account_total` reside in two separate databases without a shared transaction, does conditional update automatically guarantee atomicity?

**Answer:** No. You need an appropriate coordination/consistency mechanism such as inbox/outbox, idempotency with reconciliation, or an explicitly designed distributed transaction protocol; never assume atomicity.

## 21. References

- [Spring Batch — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): transaction boundaries and chunk commits.
- [Spring Batch — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring.html): reader, writer, transaction manager, and step configuration.
- [Spring Batch — ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): `ExecutionContext`, `open`/`update`/`close`, and checkpointing.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): cursor/paging readers and sort key requirements.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, remote processing, and thread safety.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction scope, rollback, and datasources.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) and [`SELECT`](https://www.postgresql.org/docs/current/sql-select.html): row locking and `FOR UPDATE SKIP LOCKED`.

**Takeaway:** The **Process indicator pattern** binds `NEW/DONE` or `processed=false/true` state to each **business operation**. Its core value lies in **atomic conditional updates + side effects in the same transaction**; Spring Batch checkpoints remain a separate orchestration layer. When deploying multiple workers, prevent races, design readers that never skip when filter columns change, add claim/lease/fencing when needed, and use business idempotency/outbox for non-DB effects. Measure success by **accurately committed business operations**, not merely read counts, ACKs, or `COMPLETED` status.
