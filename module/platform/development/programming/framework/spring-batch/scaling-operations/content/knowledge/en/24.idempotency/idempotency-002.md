# Idempotent ItemWriter

> **Chapter:** Idempotency
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson focuses on designing an `ItemWriter` that tolerates repeated writes during retry/restart, avoids duplicate side effects, and controls load when multiple workers write concurrently.

## Learning objectives

After this lesson, you will be able to:

1. Define **idempotency** of a write operation in terms of observable business outcomes.
2. Distinguish between retry, restart, re-run, and duplicate processing caused by parallel steps/partitioning, and choose a stable idempotency key accordingly.
3. Build an `ItemWriter` using unique constraints and `INSERT ... ON CONFLICT` to write safely when the same item appears multiple times.
4. Recognize when `UPDATE` operations, API calls, event publishing, or balance updates are **not** idempotent, even if the writer throws no exceptions.
5. Test, measure, and operate an idempotent writer under heavy workloads, including rollback, restart, and concurrent write scenarios.

## 1. What is an Idempotent ItemWriter?

In Spring Batch, `ItemWriter<T>` receives a **chunk** of read and processed items and writes them to a target. In Spring Batch 5.x and later, the core method signature is:

~~~java
void write(Chunk<? extends T> chunk) throws Exception;
~~~

A write operation is **idempotent** when re-applying **the same business request** does not change the final business state beyond the outcome of the first valid application. Expressed in terms of state:

\[
W(W(S, x), x) = W(S, x)
\]

Where `S` is the target state, `x` is an item with a stable identifier, and `W` is the effect of the writer. The formula describes **business state/effect**, without requiring the number of method invocations, log entries, or retry attempts to stay identical.

Examples:

| Operation on the same item | Idempotent? | Explanation |
| --- | --- | --- |
| `SET order_status = 'PAID'` | Usually yes, if no extra side effects occur | Assigning the same value twice yields the same stored result |
| `INSERT ... ON CONFLICT DO NOTHING` by stable event ID | Yes, for the table guarded by the unique key | Only the first call creates a row; subsequent calls ignore it |
| `balance = balance + 100` | No | Re-running the same item increases the balance by another 100 |
| `INSERT` generating a new auto-increment key every time | No | One event can create multiple rows |
| Calling an API to create a new payment request every time | No, unless the receiver deduplicates properly | Retries can create multiple transactions |
| `UPDATE ... SET updated_at = now()` | Not completely | Repeated writes alter the timestamp and may fire triggers/events |

**Idempotency is a property of the entire business effect**: keys, data, transactions, write conditions, triggers, downstream events, and external systems. A plain Java writer method does not automatically become idempotent simply by running inside Spring Batch.

## 2. Why can a writer be called repeatedly?

Spring Batch supports transactions and restart mechanisms, but that **does not** mean every side effect of a chunk occurs only once.

~~~mermaid
sequenceDiagram
    participant B as Spring Batch
    participant W as ItemWriter
    participant D as Database/Target
    B->>W: write(chunk A)
    W->>D: Write items 101, 102
    D-->>W: Success
    Note over B,D: Failure before completion / state recording
    B->>W: Retry or re-run chunk A
    W->>D: Re-write items 101, 102
    Note over D: Target must handle duplicate writes properly
~~~

Common sources of duplicate writes:

- **In-step retry:** Transient errors during processing/writing may cause the same item or group of items to be retried, depending on retry policy, rollback, and buffering.
- **Restart after failure:** The job resumes from checkpoint state; non-transactional operations or chunks whose commit was not recorded may execute again.
- **Re-run with the same source dataset:** Operators re-run the job with new parameters, a scheduler triggers again, or the source system replays events.
- **Multiple workers/partitions:** Overlapping partitions, redelivered messages, or two jobs pulling the same record set can write the same business key.
- **Uncertain target outcome:** The target received the operation, but the network dropped before returning the response; the sender cannot assume the request failed.

If the reader, processor, and writer all operate on the **same database** within the same chunk transaction, an error before commit normally rolls back uncommitted writes. However, a job still needs replay handling rules, especially for **non-transactional I/O**, input re-runs, failures after commit before the caller receives confirmation, and distributed systems. Retry/restart is an execution control mechanism; idempotency protects correctness at the destination.

## 3. Choosing an idempotency key before writing code

Deduplication is impossible if the system cannot identify **which two requests actually represent the same business task**.

| Data type | Suggested key | Notes |
| --- | --- | --- |
| Event from source system | `(source_system, source_event_id)` | Event ID must remain unchanged across retries and replays |
| Versioned order import | `(source_system, order_id, version)` | Same order ID with a new version may represent a valid change |
| Money transfer / payment request | `business_request_id` or caller-provided idempotency key | Never generate a new UUID for each retry |
| Row in an immutable file | `(file_identity, row_id)` | `file_identity` must be a stable identifier of the source batch |
| Writing current entity state | Entity key + version / upsert rule | Must clearly define how newer updates overwrite older ones |

Common mistakes:

- Using `JobExecutionId`, current timestamp, or a UUID generated **inside each writer call**: retries get different keys and cannot detect duplicates.
- Using raw line numbers alone when files can be replaced, reordered, or altered between runs.
- Using `order_id` alone when business rules allow multiple valid versions or events for the same order.
- Deduplicating with an in-memory `HashSet`: offers no protection across restarts, multiple JVMs, or multiple partitions.
- Checking `SELECT EXISTS` before `INSERT` without a unique constraint: two threads can both observe "not found" and both insert.

**Baseline requirement:** the key must be stable, have a well-defined uniqueness scope, and be stored where all workers can observe it. For high-volume systems, a database unique index/constraint is usually the most critical guardrail when multiple jobs or partitions write concurrently.

## 4. Hands-on example: JdbcBatchItemWriter writing events once

Suppose a job receives transaction events from an upstream system. Each event has `sourceSystem`, `eventId`, `orderId`, `amountCents`, and `payloadHash`. If upstream replays the same event, we want to store only **one** record. The example uses PostgreSQL and Spring Batch 5.x APIs.

### 4.1. Enforcing uniqueness in the database

~~~sql
CREATE TABLE ingested_order_events (
    source_system  VARCHAR(40)  NOT NULL,
    event_id       VARCHAR(120) NOT NULL,
    order_id       VARCHAR(120) NOT NULL,
    amount_cents   BIGINT       NOT NULL,
    payload_hash   CHAR(64)     NOT NULL,
    PRIMARY KEY (source_system, event_id)
);
~~~

The primary key guarantees that two concurrent transactions cannot both commit two rows with the same `(source_system, event_id)` pair. `payload_hash` can be used to **detect identical IDs with differing payloads**, rather than treating every conflict as a legitimate duplicate.

### 4.2. Writer using upsert with duplicate-ignore branch

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record OrderEvent(
        String sourceSystem,
        String eventId,
        String orderId,
        long amountCents,
        String payloadHash) {}

@Configuration
class ImportWriterConfig {

    @Bean
    JdbcBatchItemWriter<OrderEvent> idempotentEventWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderEvent>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO ingested_order_events
                        (source_system, event_id, order_id,
                         amount_cents, payload_hash)
                    VALUES
                        (:sourceSystem, :eventId, :orderId,
                         :amountCents, :payloadHash)
                    ON CONFLICT (source_system, event_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                        .addValue("sourceSystem", item.sourceSystem())
                        .addValue("eventId", item.eventId())
                        .addValue("orderId", item.orderId())
                        .addValue("amountCents", item.amountCents())
                        .addValue("payloadHash", item.payloadHash()))
                .assertUpdates(false)
                .build();
    }
}
~~~

**Why is `assertUpdates(false)` needed?** When PostgreSQL handles a duplicate row with `DO NOTHING`, the affected row count can be **0**. By default, `JdbcBatchItemWriter` treats a batch that updates no rows as an error when update assertions are enabled; disabling this check is appropriate when **0 rows written** is a valid business outcome. Track actual inserted rows using separate metrics or queries.

This example uses **PostgreSQL** `ON CONFLICT` syntax; MySQL, SQL Server, and other databases have their own UPSERT/merge mechanisms, whose locking behavior and safety properties must be verified per product. `JdbcBatchItemWriter` does not provide deduplication on its own unless the SQL statement defines it.

**Transactions:** Attach this writer to a chunk step using a `PlatformTransactionManager` managing the **same DataSource/transaction** as the write statement. Avoid opening an independent transaction per item: if part of a chunk commits separately and the rest fails, the step's rollback model will behave unexpectedly.

**Idempotency scope:** This example guarantees "write at most one event row for this key" in the target table. If you also update balances, deduct inventory, or call an API afterwards, those side effects must have their own idempotency mechanisms or be combined properly in the transaction.

### 4.3. Do not silently ignore payload conflicts

`DO NOTHING` will also ignore records carrying **the same event ID but a different amount/hash**. If business rules disallow this, add a dedicated detection and handling step:

1. Normalize payloads and compute the hash using a fixed rule in upstream or the processor.
2. On conflict, compare the hash and critical fields against the stored record; if they differ, route to investigation or raise a data error.
3. Treat a duplicate record as successful only if both the key **and business content** match agreed rules.

Some systems use `ON CONFLICT DO UPDATE SET ...` to store the latest state. This is idempotent only when updating with identical input generates no extra observable effects; triggers, audit rows, `updated_at = NOW()`, and publishing events on every `UPDATE` can break that property.

## 5. Harder case: apply-once cumulative updates

Suppose an event requests **deducting 500 units** from a balance. You cannot make the writer idempotent by repeating this SQL statement:

~~~sql
UPDATE accounts
SET balance_cents = balance_cents - 500
WHERE account_id = 123;
~~~

Every re-execution deducts again. You must record that the event was processed and apply the change **within the same transaction**:

~~~sql
CREATE TABLE processed_debits (
    event_id      VARCHAR(120) PRIMARY KEY,
    account_id    BIGINT NOT NULL,
    amount_cents  BIGINT NOT NULL
);
~~~

An example writer implementing this logic at the JDBC layer:

~~~java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

record DebitEvent(String eventId, long accountId, long amountCents) {}

final class DebitOnceWriter implements ItemWriter<DebitEvent> {
    private final JdbcTemplate jdbc;

    DebitOnceWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends DebitEvent> chunk) {
        for (DebitEvent event : chunk) {
            int inserted = jdbc.update("""
                INSERT INTO processed_debits
                    (event_id, account_id, amount_cents)
                VALUES (?, ?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """,
                event.eventId(),
                event.accountId(),
                event.amountCents());

            // Only the first accepted occurrence of the event affects the balance.
            if (inserted == 1) {
                int updated = jdbc.update("""
                    UPDATE accounts
                    SET balance_cents = balance_cents - ?
                    WHERE account_id = ? AND balance_cents >= ?
                    """,
                    event.amountCents(),
                    event.accountId(),
                    event.amountCents());

                if (updated != 1) {
                    throw new IllegalStateException(
                        "Account does not exist or has insufficient balance");
                }
            }
        }
    }
}
~~~

This code **illustrates the principle**, assuming `event_id` is globally unique, amounts are valid (positive), the `accounts` table exists, and both SQL statements execute on the **same database and same chunk transaction**. When the balance update fails and an exception triggers rollback, the `processed_debits` row must also roll back. If the writer opens a separate transaction, or the two tables live in separate systems that do not share a transaction, this guarantee no longer holds. In financial applications, additional checks for authorization, fee rules, transaction identifiers, and domain invariants are needed per your design.

Two workers receiving the same `eventId` will contend on the unique key; at most one transaction will succeed in inserting the `processed_debits` row. Thus only the winning worker proceeds to debit the balance. The conditional account update also protects the balance when **different events** execute concurrently. You still need a business policy for events sharing a key with different payloads: never automatically treat them as valid duplicates.

**Rule:** Deduplicating via a ledger table and mutating primary state must share an **atomic boundary**. Simply inserting "processed" and then calling another system leaves a crash window between the two steps where an event is marked done even though its actual effect never happened.

## 6. When the writer calls APIs or sends messages

Spring Batch database transactions normally **cannot** roll back HTTP requests, emails, payments, or events already published to a broker. There are two opposing failure modes:

| Processing order | Failure window | Consequence |
| --- | --- | --- |
| Call API first, then record checkpoint | API succeeds, but job dies before checkpoint | Retry may call the API again |
| Mark processed first, then call API | Job dies after marking, before API succeeds | Event may be dropped |

### 6.1. If the API supports an idempotency key

Choose a key **fixed by the business request** and send the exact same key on every retry:

~~~http
POST /payments
Idempotency-Key: payment-request-8cf2
Content-Type: application/json

{"orderId":"O-1842","amountCents":50000}
~~~

This example is illustrative: the endpoint must **actually** define and store outcomes by `Idempotency-Key`; merely adding a header on the client provides no guarantee. Verify the key scope (per account/merchant), deduplication retention TTL, behavior when the same key is sent with a different payload, status codes while a request is in flight, and how to retry after timeouts. Never generate a new key on network errors.

### 6.2. If publishing events to a broker: Transactional Outbox

Instead of calling the broker directly inside `ItemWriter`, the writer persists business data alongside an outbox row carrying a unique `event_id` within the database transaction. A separate process publishes messages from the outbox and marks delivery status:

~~~mermaid
flowchart LR
    R["Chunk writer"] --> TX["DB transaction:<br/>business state + outbox"]
    TX --> O[("Outbox")]
    O --> P["Publisher<br/>retry on failure"]
    P --> Q["Broker / API"]
    Q --> I["Consumer: inbox / unique event_id<br/>prevents duplicate processing"]
~~~

An outbox prevents losing events between updating the database and sending messages, **yet the publisher can still resend** when the broker received the message but the response/ack was lost. Consumers should maintain an inbox/deduplication store by event ID or perform idempotent business handling. This is **at-least-once delivery with controlled deduplication**, not an "exactly once" promise across all involved systems.

## 7. Thread safety and partitioning: two independent design axes

A writer can be idempotent yet **not thread-safe**; conversely, a completely thread-safe writer can still write duplicates that are valid from a concurrency standpoint.

- **Thread safety:** Do two concurrent `write()` calls corrupt shared buffers, state lists, or connections inside the writer instance?
- **Idempotency:** Do two calls processing the **same business event** produce additional business effects?

For example, a custom writer storing `lastWrittenId` in an unsynchronized field can race even when the database has a unique key. For JDBC-based writers, avoid mutable per-chunk state on singleton beans; use local variables inside `write()` and delegate concurrent update control to database transactions and unique constraints. Under partitioning, each partition has its own `StepExecution`, yet **all partitions writing to the same destination still require a shared deduplication rule**.

| Scaling model | Duplicate write risk | Preferred safeguards |
| --- | --- | --- |
| Multi-threaded step | Chunk retries; shared state in processor/writer | Thread-safe writer, unique keys, transactions, contention tests |
| Parallel steps | Two steps targeting the same business key | Clear ownership or target-side deduplication |
| Local partitioning | Overlapping ranges/files; partition retries | Non-overlapping source splits, durable keys, per-partition checkpoints |
| Remote partitioning/chunking | Messages or chunks redelivered/re-received | Stable message/event ID, durable target deduplication, idempotent side effects |

Do not rely on an in-memory lock inside the writer to block duplicates when a job runs across multiple JVMs: that lock protects only a single process. Only a shared, durable unique constraint or deduplication table solves contention across multiple workers.

## 8. Retry/restart: design and operational considerations

An idempotent writer makes write operations safe to repeat; it **does not replace** reader checkpoints, accurate partition boundaries, or proper error handling.

1. **Define replay scope:** Which chunks can be re-invoked on rollback? Will re-running the job with new `JobParameters` reuse the same source event IDs? Which records might arrive again days later?
2. **Control transaction boundaries:** Ensure target tables and ledger/dedupe tables update in the same transaction whenever atomicity is required. For external side effects, use receiver-side keys or outbox/inbox.
3. **Define conflict policy:** Identical duplicates can be no-ops; duplicates with differing payloads must be recorded as data errors or versioned updates. Never swallow every unique constraint error as "success".
4. **Manage deduplication retention:** If old keys are purged too early or an API retains keys briefly, a late replay can still apply a second time.
5. **Account for resource limits:** Dedupe indexes, batch SQL, connection pools, lock contention, and throughput must be measured under realistic worker counts.
6. **Separate Batch status from business status:** `COMPLETED` on a Job/Step does not by itself prove that exactly one email was sent, one charge occurred, or the exact expected number of rows was inserted.

### Metrics to monitor

Track total items passed to the writer, **new inserts**, **valid duplicates**, **payload conflicts**, retries/rollbacks, exceptions, write latency, queue depth, and database contention. With `ON CONFLICT DO NOTHING`, Spring Batch's `writeCount` **does not necessarily equal newly inserted rows**: an item may be counted as written even if SQL was a no-op. To measure actual inserted rows, inspect JDBC driver update counts where supported or reconcile against target data.

Write throughput monitoring must go hand in hand with correctness. Adding threads can increase unique index contention and degrade throughput; measure batch size, connection pool size, lock waits, and CPU/I/O instead of scaling concurrency unboundedly.

## 9. Mandatory test scenarios before scaling load

Suppose the source contains 100,000 unique events plus 5,000 replayed duplicates. Use a fixed dataset, generate upstream-aligned keys, and execute these scenarios:

| Scenario | Test action | Verification criteria |
| --- | --- | --- |
| Direct replay | Run writer twice on the same chunk | Each valid event has exactly one business effect |
| Replay after job restart | Kill job mid-run, restart with same input | No lost or duplicated committed data |
| Concurrent contention | Two threads/partitions write the same event ID | Unique key allows only one row to be inserted/applied |
| Failure before commit | Throw exception after ledger insert, before primary state update | Whole transaction rolls back; retry can re-apply |
| Failure after successful HTTP call | Simulate timeout/lost ack, then resend with same idempotency key | Receiver does not duplicate the side effect |
| Duplicate key, differing payload | Two events with identical ID but different amounts | Raises conflict per rules, not silently ignored |
| Late replay | Replay event after expected deduplication retention period | Retention policy covers realistic replay windows |

**Reconcile by business key**, not just exceptions or `writeCount`:

~~~sql
-- Example for the ingested_order_events table
SELECT COUNT(*) AS stored_events
FROM ingested_order_events;

-- (source_system, event_id) already has a PRIMARY KEY:
-- this query must return 0 rows.
SELECT source_system, event_id, COUNT(*)
FROM ingested_order_events
GROUP BY source_system, event_id
HAVING COUNT(*) > 1;
~~~

In an event import scenario without business filtering or skipping, expect **100,000 unique rows**, even though the source delivered 105,000 times. For balance workloads, also verify final balances, sum of applied transactions, journal/audit entries, and domain invariants. Actively inject failures across multiple transaction boundaries; a single "happy-path run" test does not prove idempotency.

## 10. Production checklist

Before increasing thread count or adopting partitioning/remote processing, answer these questions:

- By **which key** is the same item identified, and does that key remain stable across retries, restarts, re-runs, and multiple JVMs?
- Are two items with the same key but **different payloads** treated as an error or a newer version?
- Does the database enforce an **atomic** unique constraint/ledger to block races across multiple workers?
- Do primary state changes and ledger writes happen in the **same transaction**?
- Does the writer trigger side effects outside the database requiring target idempotency keys or outbox/inbox?
- On replay, do outputs preserve all business invariants regardless of chunk/partition completion order?
- Do metrics distinguish **items received**, **new items actually written**, and **duplicates/conflicts**?

### Self-check question

A job processes payments in 200-item chunks. The writer currently calls a charge API using a fresh UUID generated inside `write()`. After a timeout, the step retries and the customer is charged twice. Can you fully solve this problem by increasing `retryLimit`, marking the writer `@StepScope`, or adding `synchronized` to `write()`?

**Answer guidance:** No. More retries increase the likelihood of repeated side effects; `@StepScope` and in-process locks do not prevent duplicates across restarts or multiple workers. You need a stable business request ID used as an idempotency key, receiver-side deduplication by that key, payload conflict handling, and an appropriate retention policy. If charging follows a database transaction, design a transaction boundary/outbox or corresponding consistent state mechanism.

## References

- [Spring Batch Reference — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk reading, processing, writing, and commit mechanics.
- [Spring Batch API — JdbcBatchItemWriter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html): JDBC writer and update assertion semantics.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): conflict-handling syntax and semantics in PostgreSQL.

> **Takeaway:** Designing an idempotent `ItemWriter` rests on **stable business keys, atomic write constraints at the destination, and strict control over all side effects**. Retry and restart are only safe when the system can recognize the same request and re-execute it without duplicating business outcomes.
