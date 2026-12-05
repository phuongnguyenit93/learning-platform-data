# Unique Keys for Duplicate-Write Prevention in Spring Batch

> **Chapter:** Idempotency  
> **Objective:** Choose **business-aligned unique keys**, enforce `PRIMARY KEY`/`UNIQUE` constraints in the database, safely handle concurrent writes from multiple workers, and design writers that can be re-executed safely across retries, restarts, local partitioning, remote chunking, or remote partitioning. Examples use **Java 17, Spring Batch 5.2.x, Spring JDBC, and PostgreSQL**.

## 1. Why prevent duplicate writes at the database layer?

An ingestion job receives the same invoice from two sources: a partner file and an event queue. The job uses four worker threads to speed up execution. During a run:

1. Worker A receives event `E-125` and writes the invoice to the database.
2. Worker B receives event `E-125` again due to broker redelivery.
3. Worker A commits, then loses its reply back to the manager.
4. The manager restarts or the source replays events, routing the same data to Worker C.

If each worker generates a fresh database ID, the same event can create **three identical rows** or—even worse—triple-credit an account balance.

A **unique key** is the database-layer guardrail: a set of values defining **the unique identity of an entity or event**. A `UNIQUE` constraint/index is enforced atomically, even when multiple threads, JVMs, or pods attempt to insert concurrently.

For the `SPRING_BATCH_SCALING_OPERATIONS` module, this matters because:

- **Multi-threaded step:** Multiple chunks write concurrently to the same table and may commit out of read order.
- **Parallel steps:** Separate business branches can encounter the same business record.
- **Partitioning:** Partitions with non-overlapping read ranges can still contain duplicate business keys if source data contains duplicates.
- **Remote chunking:** A message broker can redeliver chunks after worker crashes or lost ACKs/replies.
- **Remote partitioning:** A partition may be re-dispatched, or a stale worker may keep running after a timeout.
- **Retry/restart:** A writer may be re-invoked for already-processed items, even after an earlier job/step failed.

**Initial conclusion:** Never rely solely on in-memory Java checks (`Set`, `synchronized`, `SELECT EXISTS`) to prevent duplicate writes in distributed systems. A unique constraint in the **authoritative storage system** is what arbitrates among concurrent writers.

## 2. Choosing the right identity: row, event, or version?

Before writing `UNIQUE`, decide **what constitutes a duplicate**.

Suppose invoice `INV-42` has three valid events:

```text
E1: InvoiceCreated(invoice=INV-42, version=1, amount=100)
E2: InvoiceAdjusted(invoice=INV-42, version=2, amount=120)
E3: InvoiceCancelled(invoice=INV-42, version=3)
```

If the table stores **current state**, the unique key might be `(tenant_id, invoice_id)`: one active row per invoice.

If the table stores **event history**, the unique key might be `(tenant_id, source_system, event_id)` or `(tenant_id, invoice_id, version)`: the same invoice has **multiple valid events**.

If the table stores **ledger cash flows**, the key is usually a stable event ID/transfer ID; deduplicating by account ID alone would block legitimate future transactions.

| Target data | Example unique key | Guarantees | Does NOT guarantee |
| --- | --- | --- | --- |
| Current invoice state | `tenant_id, invoice_id` | One current row per invoice | Whether newer events arrive in order |
| Invoice change history | `tenant_id, source_system, event_id` | Each event appears at most once | That two differently ID'd events aren't semantically redundant |
| Rows imported from immutable snapshot | `snapshot_id, source_row_id` | One source row isn't imported twice within a snapshot | The same data might appear in another snapshot |
| Money transfer request | `tenant_id, transfer_request_id` | One transfer request is recorded once | Does not prevent external API calls outside the DB |
| CDC event | `source_system, table_key, change_sequence` | No two rows for the same change | Ordering and payload validity checked elsewhere |
| Remote chunk request | `step_execution_id, chunk_sequence` | Detects redelivery of the exact same request | Restarts re-grouping items into new chunks get new IDs |

**Two questions to ask business stakeholders:**

1. **Same key, same payload:** Is this a duplicate that can be safely ignored?
2. **Same key, different payload:** Is this a valid update event, a data quality violation, or an inconsistent upstream ID generator?

You cannot answer both questions with a single `ON CONFLICT DO NOTHING` statement alone.

### Natural keys, composite keys, and surrogate keys

- **Natural/business key:** Source ID or domain identifier that stays stable across replays.
- **Composite key:** Multiple columns combined (`tenant_id` + `source_system` + `event_id`) when an ID is unique only within a namespace.
- **Surrogate key:** Internal row ID such as `BIGSERIAL`/UUID; helpful for relations, yet **never replaces a unique business key** if regenerated on every write attempt.

Example:

```sql
CREATE TABLE invoice_event (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    source_system VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    invoice_id VARCHAR(128) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,

    CONSTRAINT uk_invoice_event_identity
        UNIQUE (tenant_id, source_system, event_id)
);
```

`id` is the surrogate primary key; `uk_invoice_event_identity` protects **source event identity**. If two workers both submit `tenant=A, source=ERP, event=E-1`, the unique constraint permits only one record with that identity.

## 3. What happens when two workers INSERT the same key?

Suppose workers A and B concurrently insert event `E-1` into PostgreSQL using two independent transactions:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as PostgreSQL
    A->>DB: BEGIN; INSERT key=E-1
    B->>DB: BEGIN; INSERT key=E-1
    Note over B,DB: B may wait on A's unique-key lock
    A->>DB: COMMIT
    DB-->>B: unique conflict / ON CONFLICT branch
    B->>DB: Compare payload and handle duplicate
    B->>DB: COMMIT or ROLLBACK
```

If A performs **ROLLBACK** instead of COMMIT, B can proceed and insert successfully. The database resolves this via the **unique index + transaction mechanics**, without any cross-JVM `synchronized` block.

Distinguish two write styles:

```sql
-- A. No conflict clause: duplicates raise an error.
INSERT INTO invoice_event (
    tenant_id, source_system, event_id,
    invoice_id, amount, payload_sha256
) VALUES (?, ?, ?, ?, ?, ?);

-- B. With conflict policy: duplicates do not insert again.
INSERT INTO invoice_event (
    tenant_id, source_system, event_id,
    invoice_id, amount, payload_sha256
) VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, source_system, event_id)
DO NOTHING;
```

In case A, PostgreSQL typically reports SQLSTATE `23505`; Spring JDBC can translate this to `DuplicateKeyException` when configured with appropriate exception translation. In PostgreSQL, an unhandled SQL error inside a standard transaction puts the transaction into an aborted state until rollback; therefore **never catch `DuplicateKeyException` and keep issuing SQL in the same transaction as if nothing happened**. When duplicates are acceptable, `ON CONFLICT` is the right approach.

In case B, the insert count can be **0 rows** on duplicate. However, that count **does not prove payload equivalence**—compare stored fields or hashes when business rules require it.

### Why SELECT before INSERT still races

```text
A: SELECT EXISTS(key=E-1) → false
B: SELECT EXISTS(key=E-1) → false
A: INSERT(E-1)
B: INSERT(E-1) → conflict
```

Both `SELECT` statements can observe the state before the other commits. Never rely on "check first, then assume insert is safe". You may use `SELECT` as an **early optimization**, yet a unique constraint/UPSERT must remain the **final verification gate**.

Similarly, a `ConcurrentHashMap` protects only **one JVM's** memory; it vanishes on restart and is not shared across pods.

## 4. Designing UNIQUE properly: NULLs, case normalization, and tenant scope

A unique constraint works only when key columns faithfully represent identity.

### NULL is not treated as equal by default

In PostgreSQL's default semantics, `UNIQUE(email)` **allows multiple rows with `email IS NULL`**. If a column is a required part of the business key, declare it `NOT NULL`.

```sql
-- Avoid nullable event_id if used for deduplication.
CREATE TABLE bad_event (
    tenant_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(128),
    UNIQUE (tenant_id, event_id)
);

-- Better when event_id is mandatory:
CREATE TABLE good_event (
    tenant_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    UNIQUE (tenant_id, event_id)
);
```

PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT` if the domain truly intends NULLs to collide. Still, **never use NULL to represent an unknown event ID** hoping the unique index will enforce identity; fail validation or quarantine the record instead.

### Case, Unicode, and whitespace

Are `ERP-42` and `erp-42` the same event? If so, normalize per the **source contract** before writing or use an expression index.

```sql
-- Example when business identity defines email as case-insensitive:
CREATE UNIQUE INDEX uk_user_email_canonical
ON customer_account (tenant_id, LOWER(TRIM(email)));
```

Before adopting this, settle rules for Unicode, locale, normalization, and email/domain edge cases. Avoid blindly calling `lowercase()` on every business ID: many systems treat `AbC` and `abc` as distinct keys.

**Distinct inputs normalizing to the same key** can indicate inconsistent source data; detect and report them. If an index uses expressions, the `ON CONFLICT` target and writer queries must match the index definition rather than assuming raw column names suffice.

### Always define the uniqueness domain

`event_id=123` for tenant A and tenant B may be two unrelated events. If your schema only enforces `UNIQUE(event_id)`, you will **wrongly block** legitimate data from tenant B.

Likewise, `ERP` and `CRM` systems both emitting `E-100` may be unrelated. Composite keys must reflect the actual namespace; omit tenant/source only if upstream guarantees global IDs and business rules confirm it, and include them whenever IDs are scoped.

## 5. Three conflict-handling strategies

| Strategy | SQL / idea | When to use | Risk |
| --- | --- | --- | --- |
| **Fail fast** | `INSERT`, duplicate throws exception | Duplicates indicate a data-quality violation | Requires proper transaction rollback handling |
| **Ignore equivalent duplicate** | `ON CONFLICT DO NOTHING`, then compare payload | Already-applied events may be redelivered | Masks differing payloads if comparison is skipped |
| **Upsert state** | Conditional `ON CONFLICT DO UPDATE` | Same entity receives valid updates | Overwrites newer data if version guard is missing |

### Strategy 1 — Fail fast

```sql
INSERT INTO invoice_event (
    tenant_id, source_system, event_id,
    invoice_id, amount, payload_sha256
) VALUES (?, ?, ?, ?, ?, ?);
```

If duplicates are violations, let the exception fail the chunk/step or route it to a **domain-accurate** skip policy. Never mark `DuplicateKeyException` globally skippable across the entire job if duplicates signal serious logic errors.

### Strategy 2 — Accept equivalent duplicates

```sql
INSERT INTO invoice_event (
    tenant_id, source_system, event_id,
    invoice_id, amount, payload_sha256
) VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, source_system, event_id)
DO NOTHING;
```

When update count equals `0`, query `payload_sha256`/comparable fields from the existing row. **No-op only if content is equivalent**. If payloads differ, raise a conflict—never silently treat it as a valid redelivery.

### Strategy 3 — Update state only for newer versions

For an `invoice_current` table holding one row per invoice:

```sql
CREATE TABLE invoice_current (
    tenant_id VARCHAR(64) NOT NULL,
    invoice_id VARCHAR(128) NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id)
);
```

Use a conditional upsert:

```sql
INSERT INTO invoice_current (
    tenant_id, invoice_id, source_version, amount
) VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, invoice_id)
DO UPDATE
SET source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE invoice_current.source_version < EXCLUDED.source_version;
```

If version 4 already committed, retrying version 3 will not overwrite version 4. Still, an update count of 0 could mean either an **older version** or **the same version**. Same-version differing payloads must still be checked and alerted.

This is a **versioned projection** model; it does not replace an event-level ledger when events carry additional side effects, nor does it automatically enforce contiguous version numbers without gaps.

## 6. Numeric example: duplicates must not double-credit balances

A dangerous statement:

```sql
UPDATE account_balance
SET balance = balance + 500
WHERE account_id = 'A-1';
```

If the chunk carrying event `TRANSFER-99` re-executes, this `UPDATE` adds **500 again**. A unique key on `account_balance.account_id` cannot prevent this, because updating a valid row does not violate uniqueness.

To stop duplicate effects, key by **the action identity** and commit recording the action alongside the effect in one transaction:

```mermaid
flowchart TD
    EVT["Payment event<br/>eventId=TRANSFER-99"] --> TX["BEGIN database transaction"]
    TX --> INS["INSERT into transfer_event<br/>UNIQUE(tenant, transferId)"]
    INS --> D{"Inserted 1 row?"}
    D -->|Yes| BAL["UPDATE account_balance<br/>balance = balance + amount"]
    D -->|No| CHECK{"Payload hash equivalent?"}
    CHECK -->|Yes| NOOP["Do not credit again"]
    CHECK -->|No| ERR["Fail due to ID conflict"]
    BAL --> COMMIT["COMMIT same transaction"]
    NOOP --> COMMIT
    ERR --> RB["ROLLBACK"]
```

**Remember:** A unique key prevents duplication **only on the entity it constrains**. It does not automatically prevent side effects in another table, HTTP API, or message broker. To use a unique event key as an execution gate, all **expected-atomic** side effects must share the same transaction as the event insert; external side effects require dedicated idempotency/outbox handling.

## 7. Java Spring Batch 5.2 example: business-key duplicate-safe writer

This section uses the `invoice_event` table from Section 2. Because each event has an immutable identity and fingerprint, the writer inserts directly into the **business target table**, eliminating the need for a separate marker table here.

```java
package com.example.batch.idempotency;

import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class UniqueKeyInvoiceWriterConfig {

    public record InvoiceEvent(
            String tenantId,
            String sourceSystem,
            String eventId,
            String invoiceId,
            BigDecimal amount,
            String payloadSha256) {
    }

    public static final class ConflictingDuplicateException
            extends RuntimeException {
        public ConflictingDuplicateException(String eventId) {
            super("Same event key, conflicting payload: " + eventId);
        }
    }

    @Bean
    public ItemWriter<InvoiceEvent> uniqueKeyInvoiceWriter(
            JdbcTemplate jdbc) {

        return chunk -> {
            for (InvoiceEvent event : chunk) {
                requireValid(event);

                int rows = jdbc.update("""
                    INSERT INTO invoice_event (
                        tenant_id, source_system, event_id,
                        invoice_id, amount, payload_sha256
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT
                        (tenant_id, source_system, event_id)
                    DO NOTHING
                    """,
                    event.tenantId(),
                    event.sourceSystem(),
                    event.eventId(),
                    event.invoiceId(),
                    event.amount(),
                    event.payloadSha256());

                if (rows == 1) {
                    // Brand-new event. Insert participates in the chunk
                    // transaction when the DataSource is configured properly.
                    continue;
                }

                if (rows != 0) {
                    throw new IllegalStateException(
                            "Unexpected insert count: " + rows);
                }

                // Conflict: verify it is the same event with identical content.
                String storedHash = jdbc.queryForObject("""
                    SELECT payload_sha256
                    FROM invoice_event
                    WHERE tenant_id = ?
                      AND source_system = ?
                      AND event_id = ?
                    """,
                    String.class,
                    event.tenantId(),
                    event.sourceSystem(),
                    event.eventId());

                if (!Objects.equals(storedHash, event.payloadSha256())) {
                    throw new ConflictingDuplicateException(event.eventId());
                }

                // Same event already exists: do not insert a second row.
            }
        };
    }

    private static void requireValid(InvoiceEvent event) {
        if (event == null
                || isBlank(event.tenantId())
                || isBlank(event.sourceSystem())
                || isBlank(event.eventId())
                || isBlank(event.invoiceId())
                || event.amount() == null
                || event.payloadSha256() == null
                || !event.payloadSha256().matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                    "Invalid invoice event or identity");
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

### What is protected?

- `UNIQUE (tenant_id, source_system, event_id)` works across **multiple threads and JVMs**.
- `ON CONFLICT DO NOTHING` prevents duplicates from throwing `23505` and poisoning the PostgreSQL transaction.
- `rows=0` with matching hashes → treated as an **equivalent duplicate delivery**.
- `rows=0` with differing hashes → **conflict**; throws an exception to avoid silently losing data changes.
- If the writer is re-invoked after rollback/restart, the same event is never inserted twice, assuming stable keys and source contracts.

### Limitations of this example

1. Requires `JdbcTemplate`, PostgreSQL schema, `JobRepository`, transaction manager, reader, and job beans. The writer above is **not a complete standalone application**.
2. The hash is precomputed from a **canonical payload**. To catch changes in any business field, canonicalization must include **all critical fields** with consistent encoding, decimal scale, and ordering.
3. `JdbcTemplate` must use the datasource managed by the chunk's `PlatformTransactionManager`. Otherwise JDBC writes may autocommit outside the chunk.
4. Preventing duplicates in this table does not automatically guard external actions like sending emails or charging cards.
5. The pattern assumes a committed row with the same key is not concurrently **deleted** before the hash check. If cleanup/retention runs, define locking/retention rules and handle `SELECT` finding zero rows.
6. `ON CONFLICT DO NOTHING` applies only to the declared conflict target; violations on **other unique constraints** still throw exceptions. That is usually desirable because it surfaces unrelated domain conflicts.
7. The code executes one `INSERT` per item plus a `SELECT` on duplicate for clarity. At very high volume, evaluate JDBC batching/staging and benchmark performance without sacrificing differing-payload conflict checks.

## 8. Wiring ItemWriter into a chunk Step

A minimal step for the writer above:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step importInvoiceEventsStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("invoiceEventReader")
                ItemReader<UniqueKeyInvoiceWriterConfig.InvoiceEvent> reader,
        @Qualifier("uniqueKeyInvoiceWriter")
                ItemWriter<UniqueKeyInvoiceWriterConfig.InvoiceEvent> writer) {

    return new StepBuilder("importInvoiceEventsStep", repository)
            .<UniqueKeyInvoiceWriterConfig.InvoiceEvent,
              UniqueKeyInvoiceWriterConfig.InvoiceEvent>
                    chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

Assumes the application supplies a reader emitting `InvoiceEvent` records matching the source schema. Spring Batch manages the chunk transaction; if the writer throws an unskipped/unretried exception, the transaction rolls back and the step may become `FAILED`.

**Enabling `faultTolerant()` is not required for idempotency.** These are two independent layers:

- **Unique key/idempotency:** No matter how often the writer is re-invoked, duplicate effects do not occur.
- **Retry/skip:** Which exceptions are retried or skipped and within what limits.

A `ConflictingDuplicateException` should normally **fail/quarantine** rather than be silently skipped. Transient database errors can be retried within bounds when the writer is safe to repeat.

## 9. Using JdbcBatchItemWriter: watch out for update counts of 0

On huge clean datasets, `JdbcBatchItemWriter` sends multiple statements via JDBC batching. With `ON CONFLICT DO NOTHING`, **duplicate items can return an update count of 0**.

In Spring Batch 5.2, `JdbcBatchItemWriter` exposes **`assertUpdates`**, which by default expects statements to update rows per the writer contract. If duplicate no-ops are allowed, explicitly evaluate this setting.

Example strictly for sources **with an agreed equivalent-duplicate contract under control**:

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<UniqueKeyInvoiceWriterConfig.InvoiceEvent>
        fastInvoiceWriter(DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<
            UniqueKeyInvoiceWriterConfig.InvoiceEvent>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO invoice_event (
                    tenant_id, source_system, event_id,
                    invoice_id, amount, payload_sha256
                ) VALUES (
                    :tenantId, :sourceSystem, :eventId,
                    :invoiceId, :amount, :payloadSha256
                )
                ON CONFLICT
                    (tenant_id, source_system, event_id)
                DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("tenantId", item.tenantId())
                            .addValue("sourceSystem", item.sourceSystem())
                            .addValue("eventId", item.eventId())
                            .addValue("invoiceId", item.invoiceId())
                            .addValue("amount", item.amount())
                            .addValue("payloadSha256", item.payloadSha256()))
            // 0 affected rows is an expected outcome of deduplication.
            .assertUpdates(false)
            .build();
}
```

**Trade-off:** `assertUpdates(false)` lets the writer accept a count of 0, yet **does not compare `payload_sha256` on duplicates**. It can also mask unexpected zero-update bugs. Use it only when differing-payload duplicates are ruled out by contract, or paired with a **validation/reconciliation step** that catches conflicts. For strict financial/audit workloads, prefer thorough checks like `uniqueKeyInvoiceWriter` in Section 7 or design a batch upsert returning inserted/conflicted row identities for verification.

Some JDBC drivers return special update-count constants during batch execution; verify behavior on your exact driver and database version instead of assuming every item always yields `0` or `1`.

## 10. Unique keys when workers are re-invoked

```mermaid
flowchart TD
    S["Job / source event"] --> SPLIT["Parallel chunks / partitions"]
    SPLIT --> W1["Worker 1"]
    SPLIT --> W2["Worker 2"]
    W1 --> DB[("invoice_event<br/>UNIQUE business key")]
    W2 --> DB
    DB --> C{"Insert outcome"}
    C -->|New| N["Row inserted"]
    C -->|Duplicate, same payload| D["No-op"]
    C -->|Duplicate, different payload| E["Fail / quarantine"]
    N --> DONE["Commit in transaction"]
    D --> DONE
```

### Multi-threaded step

Chunks have independent transactions and may commit out of read order. If two chunks carry the same event ID, the unique index still arbitrates concurrently. However, shared reader cursors, `ExecutionContext` checkpoints, and stateless/thread-safe processors remain separate concerns; a unique key **cannot fix dropped items caused by reader races**.

### Parallel steps

Two business flows may read the same record if input configurations overlap. A unique key prevents double inserts, yet two flows concurrently trying to **update** the same row can trigger deadlocks or version conflicts. Separate data ownership or establish explicit business contracts.

### Local/remote partitioning

Each partition needs a clear input scope, such as key ranges or file shards. Unique constraints remain necessary because:

- real-world source data contains duplicates;
- partition read ranges do not always match business keys;
- a partition may be reprocessed after crash/restart;
- two remote workers might run duplicates due to timeouts or dispatch bugs.

Each partition gets its own `StepExecution`, yet **the idempotency key must follow the event**, not `StepExecution`.

### Remote chunking

Brokers may redeliver **the exact same chunk** if a worker crashes before sending ACK, even after DB commit. Unique keys recognize already-persisted events. Never treat broker ACKs or `ChunkResponse` as a reason to skip unique constraints; they do not provide end-to-end exactly-once guarantees.

### Restart

A new `JobExecution` may re-read the same events based on checkpoints. If keys were built from `jobExecutionId + rowNumber`, restarts produce fresh keys and create duplicates. Use source event IDs or snapshot versions that stay immutable across all attempts.

## 11. Unique keys for final state vs. events are two separate concerns

A system may need **two unique keys** across two tables:

```sql
-- Store each source event at most once.
CREATE TABLE invoice_event_history (
    tenant_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    invoice_id VARCHAR(128) NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, event_id),
    UNIQUE (tenant_id, invoice_id, source_version)
);

-- Store one current state per invoice.
CREATE TABLE invoice_current (
    tenant_id VARCHAR(64) NOT NULL,
    invoice_id VARCHAR(128) NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id)
);
```

`PRIMARY KEY (tenant_id, event_id)` stops the same event from being recorded twice. `UNIQUE (tenant_id, invoice_id, source_version)` in history helps catch two distinct events falsely claiming the same invoice version.

The current table keeps one row per invoice, yet a version guard must protect against **stale events arriving late**:

```sql
INSERT INTO invoice_current (
    tenant_id, invoice_id, source_version, amount
) VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, invoice_id)
DO UPDATE
SET source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE invoice_current.source_version < EXCLUDED.source_version;
```

Add policies for two events carrying **the same version with different payloads** and for version gaps. Never equate "unique row" with "current state is always accurate".

## 12. Transaction boundaries: constraints do not replace atomic commits

In Spring Batch, a **chunk's** writer is invoked inside the step's transaction under standard imperative chunk configuration. JDBC operations sharing the same datasource/transaction manager commit or roll back together.

Comparison of write patterns:

| Write pattern | When transaction rolls back | Duplicate risk |
| --- | --- | --- |
| `INSERT invoice_event` inside chunk TX | Uncommitted row rolls back | Retry can re-insert; unique key still protects committed rows |
| `INSERT invoice_event` via autocommit outside chunk TX | Row may already be committed | Framework chunk rollback **cannot undo that row** |
| `INSERT event` then `UPDATE balance` in same DB TX | Both effects commit/roll back together | Protects balance when event serves as effect gate |
| `INSERT event` then call HTTP API | DB rollback cannot undo HTTP call | Requires API idempotency key |
| `REQUIRES_NEW` writes event, outer TX writes effect | Event can commit even if effect rolls back | May drop effect on retry |

**Never put `REQUIRES_NEW` on the marker/event insert assuming business data will commit along with it.** That intentionally opens an independent transaction and can break the "event exists ⇔ effect applied" invariant.

If `JobRepository` resides in a different database from the business database, metadata and effects can commit out of sync. Unique business keys help absorb replays, yet checkpoints and `JobInstance` states still need reconciliation. Metadata unique constraints and business unique constraints serve completely different roles.

## 13. Situations where a unique key is not enough

| Situation | Why a unique constraint isn't enough | Supplement needed |
| --- | --- | --- |
| Event credits balance multiple times via `UPDATE` | No new row inserted to trigger constraint | Unique event ledger + effect in same transaction |
| Sending email from writer | SMTP does not join JDBC transactions | Outbox, delivery ID, and consumer deduplication |
| Sending HTTP payment | External service commits independently | Provider idempotency key, reconciliation |
| Upsert overwrites newer state | Unique enforces one row/key, not ordering | Version guard, domain optimistic locking |
| Two sources reuse the same event ID | Key lacks namespace | Composite key including tenant/source |
| Payload changes after restart | Existing unique key can mask changes | Hash/version checks, immutable snapshots |
| Soft delete then recreate | Unique key blocks recreate or allows historical duplicates | Lifecycle-aware key and intentional partial unique index |
| Deduplicating prematurely in RAM | State does not survive across JVMs/pods | Constraint on primary DB |
| Reading files without losing rows | Unique keys don't fix reader/checkpoint bugs | Partitioning/checkpoints and reconciliation |
| Purging committed rows / retention | Deleted unique rows no longer block replays | Adequate retention, archiving, or durable dedup ledger |

Example **partial unique index** for soft deletes:

```sql
-- Allow only one active row per business key.
CREATE UNIQUE INDEX uk_active_customer
ON customer_record (tenant_id, external_customer_id)
WHERE deleted_at IS NULL;
```

This **intentionally** allows multiple soft-deleted historical rows with the same business key. If your goal is blocking an **already-processed event** from replaying after a row is deleted, a partial unique index on the active table is **insufficient**; maintain a dedicated event ledger with proper retention.

## 14. Migration: adding UNIQUE to a table with existing duplicates

Introducing a unique constraint into a table holding millions of rows requires data verification beforehand.

### Step 1 — Discover duplicates

```sql
SELECT tenant_id, source_system, event_id,
       COUNT(*) AS duplicate_count
FROM invoice_event
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC;
```

With live production data, never blindly assume **keeping the lowest ID row** is right. If two rows share a key with differing payloads, define a merge/selection policy and investigate upstream if necessary.

### Step 2 — Normalize data and resolve conflicts

- Confirm the canonical business key, namespace, and whether NULL values exist.
- Separate **equivalent** duplicates from **conflicting** duplicates.
- Decide whether to keep, merge, quarantine, or fix upstream.
- Dry-run on snapshots/staging first, with backups and a migration rollback plan.
- Ensure active writers stop creating new duplicates during cleanup.

### Step 3 — Create the unique index/constraint safely

PostgreSQL example:

```sql
-- Run only after data cleanup and index-load assessment.
CREATE UNIQUE INDEX CONCURRENTLY uk_invoice_event_identity_idx
ON invoice_event (tenant_id, source_system, event_id);
```

`CREATE INDEX CONCURRENTLY` avoids long write locks compared to a standard index build, yet **cannot run inside a transaction block** and still consumes I/O and CPU; a failed build can leave an invalid index requiring runbook cleanup. Never paste it into a migration framework that wraps migrations in a single transaction without configuring non-transactional execution.

You can attach a `UNIQUE` constraint onto an existing unique index (where PostgreSQL syntax/schema permits), aligned with your team's database migration policy. Every change on massive tables needs a rollout plan, lock-wait monitoring, and rollback readiness.

### Step 4 — Update writers to match the conflict policy

Once the unique constraint is live, update `INSERT`/`ON CONFLICT` statements to match exact semantics. During rolling multi-version deployments, ensure both old and new application versions remain compatible with the keys and duplicate handling rules.

**Never drop a unique index just to let a failing job push past bad data.** Doing so turns an observable error into silent duplicates that are hard to repair later.

## 15. Performance: unique indexes add cost while reducing risk

Every insert checks the unique index; at scale, that costs CPU, I/O, WAL writes, and occasional lock waits. This overhead is **intentional** to safeguard data integrity.

Key factors:

- Number of workers/transactions concurrently inserting into the index.
- Key distribution (random vs. sequential, per-tenant hotspots).
- Duplicate rate (causing conflict waits and follow-up `SELECT`s).
- Chunk size / transaction duration: larger transactions hold row/index locks longer.
- Index layout, dataset size, storage speed, and cache hit ratio.
- Available DB connections; `JobRepository` may share the same pool.
- Cost of payload canonicalization/hashing before the writer.
- How the JDBC driver reports batch update counts under `ON CONFLICT`.

**Hypothetical table for learning measurement methodology**, not a benchmark:

| Worker threads | Chunk size | Duplicate rate | Hypothetical throughput | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 100 | 0% | 8,000 events/s | Baseline |
| 4 | 100 | 0% | 21,000 events/s | DB has spare capacity |
| 8 | 100 | 0% | 19,000 events/s | Locks/pool/I/O saturating |
| 4 | 100 | 20% | 18,000 events/s | More conflict lookups and SELECTs |
| 4 | 500 | 20% | 16,500 events/s | Long transactions raise contention |

**Measurement workflow:** Keep a fixed snapshotted dataset and duplicate rate, varying one parameter at a time; record `items/s`, p95 DB insert latency, unique-conflict waits, lock waits, DB pool pending count, commits/rollbacks, **newly inserted** counts, and no-op duplicate counts. `StepExecution.writeCount` typically reflects items passed to the writer, **not necessarily** newly created rows when `DO NOTHING` triggers.

Never raise concurrency just to work around duplicate failures. When multiple workers receive the same business keys, more threads can increase lock waits without increasing useful effects.

## 16. Monitoring duplicates and conflicts properly

Distinguish at least these write outcomes:

| Outcome | Meaning | Action |
| --- | --- | --- |
| `APPLIED_NEW` | Key absent; new row inserted and committed | Increment newly applied metric |
| `DUPLICATE_EQUIVALENT` | Key present; payload matches | No-op; emit metric/trace |
| `DUPLICATE_CONFLICT` | Key present; payload differs | Fail / quarantine / alert |
| `WRITE_FAILED` | DB/transient or other failure | Retry/fail per policy |
| `RECONCILIATION_MISMATCH` | Row/business effect counts diverge from contract | Investigate; never treat as valid duplicate |

Example structured logs:

```text
INFO  job=invoiceImport step=importInvoiceEventsStep
      outcome=DUPLICATE_EQUIVALENT eventKeyHash=... worker=chunk-2

ERROR job=invoiceImport step=importInvoiceEventsStep
      outcome=DUPLICATE_CONFLICT source=ERP tenant=tenant-a
      eventKeyHash=... error=ConflictingDuplicateException
```

For sensitive data, **never log raw account numbers, emails, or full payloads**. If hashing IDs in logs, review privacy requirements, predictability, and salting/secrets per your threat model.

Keep metrics tagged with bounded dimensions like job name, step name, outcome, and source type; never put high-cardinality event IDs, `JobExecution ID`, or `StepExecution ID` into Prometheus labels. Keep correlation IDs in structured logs and traces.

Also monitor:

- Unexpected spikes in duplicate rates by file/source.
- Payload conflict counts (target is normally near zero).
- `rollbackCount`, retry rate, and deadlock rate rising after scaling.
- DB unique-index growth and storage usage.
- Redelivered message age, DLQ backlog, and job restart counts.
- Discrepancies between valid source events and expected business effects post-deduplication.

## 17. Common pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Duplicate rows despite auto-increment primary key | New surrogate ID generated on each attempt | Add a unique business key |
| Duplicate rows only across multiple pods | In-memory deduplication or local locks | Enforce `UNIQUE` constraint in target DB |
| Same ID with different content wrongly ignored | `DO NOTHING` without payload comparison | Compare hash/fields; fail on conflict |
| `DuplicateKeyException` breaks PostgreSQL transaction | Unique violation caught and SQL continued | Use `ON CONFLICT` or roll back and retry full transaction |
| `JdbcBatchItemWriter` fails on 0 rows updated | `ON CONFLICT DO NOTHING` duplicate with `assertUpdates=true` | Configure appropriately and validate conflicts outside batching |
| `assertUpdates(false)` masks bad data | Accepts 0 counts blindly without verification | Canonical payload validation and conflict auditing |
| Key uses only `invoiceId`, blocking valid events | New events for the same invoice treated as duplicates | Separate event identity from state identity |
| Cross-tenant collision | Unique key missing tenant/source | Use namespaced composite business key |
| Same logical key stored with differing casing | Inconsistent normalization rules | Define canonicalization and matching expression index |
| Multiple `NULL` rows despite `UNIQUE` | Default `NULL` uniqueness semantics | Declare `NOT NULL` or explicit null policy |
| Worker A commits, manager loses reply | Redelivery meets already-committed output | Idempotent writer, reconciliation/restart |
| Balance credited twice despite `account_id` UNIQUE | Aggregate `UPDATE` doesn't violate row uniqueness | Unique event key + effect in same transaction |
| Old event overwrites newer state | Upsert lacks source-version check | Conditional update with version conflict handling |
| Index-build migration fails | Existing duplicates, low disk, or lock contention | Clean data first, monitor build, prepare rollback runbook |
| Job COMPLETED, row count lower than writeCount | Valid duplicate no-ops or filters/skips | Track `newlyInserted` metric and reconcile source/target |
| Purging old rows lets replays duplicate effects | Unique constraint protects only existing rows | Align retention with replay window or keep durable ledger |

## 18. Practice exercises and fault-injection tests

**Exercise A — Surrogate key is insufficient.** Create a table with `id BIGSERIAL PRIMARY KEY` and no business `UNIQUE` constraint. Import the same 10 events twice. Count rows and explain why an auto-increment primary key does not block replays.

**Exercise B — Add a composite unique key.** Add `UNIQUE (tenant_id, source_system, event_id)`. Re-insert the 10 events using `ON CONFLICT DO NOTHING`; confirm only 10 rows exist.

**Exercise C — Duplicate payload conflict.** Insert `eventId=E-1` with `amount=100`, then replay the same key with `amount=999` and its corresponding hash. Verify `ConflictingDuplicateException` is thrown, the transaction rolls back, and the prior row stays untouched.

**Exercise D — Concurrent insert.** Run two worker threads on separate DB connections and transactions, both inserting `E-2`. Use a latch to start nearly simultaneously; verify only one row commits. Also test rolling back Worker A to confirm Worker B can insert afterwards.

**Exercise E — Versioned invoice state.** Insert version 4, then version 3. Use `ON CONFLICT DO UPDATE ... WHERE source_version < EXCLUDED.source_version` and confirm version 4 remains. Send another version 4 with a different amount and design conflict detection.

**Exercise F — Remote chunk redelivery.** Let a worker commit and crash before sending ACK/reply; let the broker redeliver the same chunk to a new worker. Verify no extra rows appear and the manager retains a valid recovery path.

**Exercise G — Restart with new JobExecution.** Run several chunks, force `FAILED`, and restart the same `JobInstance`. Confirm business keys stay stable across changing `JobExecution ID`s and reconcile final outcomes.

**Exercise H — JdbcBatchItemWriter.** Test SQL `DO NOTHING` with `assertUpdates(true)` then `false`; inspect update counts and write a test proving `false` does not detect payload conflicts on its own.

**Exercise I — NULL/case/tenant edge cases.** Test two rows with `event_id=NULL`, `ERP-1`/`erp-1`, and the same event ID across two tenants. Adjust constraints and normalization per business contract so results match expectations.

**Exercise J — Tuning.** Compare 1/2/4/8 workers, chunk sizes 50/200/500, and duplicate rates 0/10/40% on a fixed snapshotted input. Measure throughput, lock waits, p95 insert latency, duplicates, and newly inserted rows.

### Production acceptance checklist

- [ ] Event identity, state identity, and tenant/source scope are clearly defined.
- [ ] Unique business keys are enforced at the **target database**, not just in Java.
- [ ] Mandatory key columns are declared `NOT NULL`.
- [ ] Canonicalization, casing, Unicode, and fingerprinting rules are agreed upon.
- [ ] Equivalent duplicates no-op; differing-payload duplicates are detected.
- [ ] Newer versions update controllably without accidental overwrites.
- [ ] Multi-effect events commit event keys and effects in the same transaction, or use outbox/recovery.
- [ ] Writers re-run safely across retries, restarts, redeliveries, and concurrent workers.
- [ ] `JdbcBatchItemWriter.assertUpdates` matches the SQL conflict policy.
- [ ] Newly inserted, duplicate, and conflict counts are reconciled without confusing `writeCount` for new rows.
- [ ] Worker crashes before/after commit and lost manager replies have been tested.
- [ ] Migration/retention plans and performance monitoring are in place for unique indexes.

## 19. References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — JdbcBatchItemWriter API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html)
- [Spring Batch 5.2 — JdbcBatchItemWriterBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcBatchItemWriterBuilder.html)
- [Spring Batch 5.2 — Restartability](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Framework — JdbcTemplate](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html)
- [PostgreSQL — Unique Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — CREATE INDEX / Concurrent Index Builds](https://www.postgresql.org/docs/current/sql-createindex.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

> **Version boundary:** Examples use Spring Batch **5.2.x**, Java 17, and PostgreSQL, where `ON CONFLICT` and `NULLS NOT DISTINCT` have database-specific semantics (`NULLS NOT DISTINCT` requires PostgreSQL 15+). Do not copy this SQL verbatim to Oracle/MySQL/SQL Server or import 5.2 APIs blindly into Spring Batch 6 without checking compatibility. Migration and benchmark commands are for design study; test against snapshotted/staging databases and follow production change reviews.

**Takeaway:** A duplicate-preventing unique key must accurately model **business identity**, include proper namespaces/versions, and be enforced **atomically in the database**. It protects across multiple workers, retries, restarts, and redeliveries, yet does not automatically verify payload equivalence, update ordering, or out-of-transaction side effects. A truly idempotent writer combines unique constraints, accurate conflict policies, sound transaction boundaries, immutable source inputs, and recovery testing.
