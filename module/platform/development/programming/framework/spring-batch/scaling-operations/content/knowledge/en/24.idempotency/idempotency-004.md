# Marking Processed Records in Spring Batch: Idempotency and Safe Reprocessing

> **Chapter:** Idempotency  
> **Scope:** Designing a processed marker (*processed marker*) or processing ledger (*processing ledger*) to prevent duplicate business effects across Spring Batch retries/restarts, multi-threaded steps, partitioning, remote chunking, and remote partitioning. Examples use **Spring Batch 5.2.x**, Java 17, Spring JDBC, and PostgreSQL.

## 1. Why mark processed records?

A job receives 1 million invoice events from a file or message queue, normalizes them, and writes them to a database. During the initial run:

1. Chunk A successfully writes 100 invoices and commits.
2. Chunk B hits an infrastructure failure; the step transitions to `FAILED`.
3. On restart, the reader may re-read some previously written invoices, depending on source, checkpoints, transactions, and data partitioning.
4. Under remote chunking, another worker may even receive the **exact same old chunk request** if the previous worker crashed after DB commit but before sending its reply/ACK.

If the writer naively executes `INSERT` with a new key every time or runs `UPDATE balance = balance + amount`, the same source data can produce **duplicate effects**. Framework retry/restart mechanics orchestrate execution; they **do not automatically guarantee an exactly-once effect across all sources and target systems**.

The solution covered in this lesson is **marking a processed record/business event**, and using that marker to decide whether to re-apply the write effect.

Example:

```text
Source event:   sourceSystem=ERP, eventId=INV-2026-00042
Processing #1:  no marker yet → write invoice → commit marker + data
Processing #2:  marker exists with same payload → do not write again
Processing #3:  same eventId with different payload → raise conflict error
```

**Working definition:** An idempotent operation can be invoked multiple times with **the same data and logical identity** without duplicating **business effects**. This is a property of **outcomes**, not a guarantee that "the writer is invoked only once".

## 2. Distinguishing markers, checkpoints, and Batch metadata

| Concept | What does it hold? | Scope | Sufficient to prevent duplicate writes? |
| --- | --- | --- | --- |
| **Processed marker** | Stable business key, applied flag, payload fingerprint | Per event/record at destination | Can be, if transactions and deduplication are designed properly |
| **`ExecutionContext`** | Reader position, restart state, partition parameters | Per `StepExecution` or `JobExecution` | **No**; unaware of every committed side effect |
| **`StepExecution` counts** | `readCount`, `writeCount`, `skipCount`, `commitCount`... | Step execution run | **No**; aggregate counters only |
| **`JobInstance`** | Job identity by identifying parameters | One logical job run | **No**; input can be replayed under a new instance |
| **Broker ACK / message ID** | Message delivery metadata | Middleware layer | **No**; ACKs and DB commits usually span different transactions |
| **Unique constraint** | Prevents two rows with the same business key | Database layer | Prevents key duplicates; does not cover all side effects by itself |

In a multi-threaded step, multiple chunks belong to the same `StepExecution` yet commit independently. In partitioning, each partition has its own `StepExecution` and checkpoint. Therefore, **never use `stepExecutionId` as the unique key to mark individual records**.

Similarly, `JobExecution ID` changes on restart, so keys like `jobExecutionId + itemIndex` fail to recognize the same record reprocessed in a new `JobExecution`. Markers must rely on the **event's stable business identity**, not thread, partition, or run IDs.

## 3. Choosing the right idempotency key before writing code

The key must answer: **Which two occurrences actually represent the same business operation?**

Example multi-tenant system receiving invoices from two sources:

```text
tenantId      = tenant-a
sourceSystem  = erp
sourceEventId = invoice-created-20261126-00042
```

The tuple `(tenantId, sourceSystem, sourceEventId)` can serve as a valid deduplication key if upstream guarantees each `sourceEventId` represents **exactly one immutable event**.

Avoid defaulting to:

- `Thread.currentThread().getName()`: thread pools reuse threads.
- `StepExecution ID` or `JobExecution ID`: change across partitions/restarts.
- `System.currentTimeMillis()` or a fresh UUID per attempt: replays generate new keys.
- `invoiceId` alone if an invoice undergoes multiple valid update events.
- Payload hash **without source identity** when two records happen to share identical payloads yet represent two distinct valid events.

### Keys for versioned data

If the same invoice receives `created`, `adjusted`, and `cancelled` events, a static `invoiceId` cannot represent the entire history. Common approaches:

| Source type | Suitable key | Condition |
| --- | --- | --- |
| Event stream with immutable event ID | `tenant + source + eventId` | Upstream never reuses an event ID for a different payload |
| Versioned snapshot | `tenant + source + businessId + version` | Version increments monotonically and is never reused |
| Immutable CSV file | `sourceSnapshotId + recordIndex` or stable business ID | Snapshot is immutable; record index is computed consistently |
| CDC/outbox event | `source + aggregateId + eventSequence` | Sequence is unique within the aggregate |
| API with idempotency key | `tenant + operation + idempotencyKey` | Key stays stable across retries; conflicting payloads are detected |

**Mandatory business decision:** Marking "the same **event** was processed" differs from "the invoice is now in its latest state". An event-level ledger prevents applying one event twice, yet **does not automatically enforce ordering** between event version 3 and version 4. When maintaining a versioned projection, verify version order on the target projection table.

## 4. Architecture: marker and data must commit atomically

Core pattern:

```mermaid
flowchart TD
    I["Read source event"] --> V["Validate ID + hash + business rules"]
    V --> T["BEGIN worker transaction"]
    T --> M{"INSERT marker<br/>unique business key"}
    M -->|Inserted = 1| B["Perform business write"]
    B -->|Success| C["COMMIT marker + business data"]
    B -->|Error| RB["ROLLBACK both marker and business data"]
    M -->|Already exists| H{"Payload hash matches?"}
    H -->|Yes| N["No-op / record duplicate delivery"]
    H -->|No| X["FAIL / quarantine conflict"]
    N --> C
    X --> RB
```

The processed marker should never commit **before** business data completes. If the marker and business write share **the same transaction in the same database**, both outcomes happen together:

- **Commit:** the marker exists **and** the data effect has been applied.
- **Rollback:** the marker does not exist **and** the uncommitted data effect is also reverted.

This establishes an invariant to uphold:

> Whenever a marker indicates event X succeeded, there must be proof that all required business effects of X also committed.

### Two common anti-patterns

**Mistake A — Marking first in a separate transaction:**

```text
INSERT marker(X); COMMIT;
writeBusinessData(X);    // fails, ROLLBACK

On retry: marker(X) already exists → skipped
Result: business effect of X is lost
```

**Mistake B — Writing data first, then marking in a separate transaction:**

```text
writeBusinessData(X); COMMIT;
INSERT marker(X);          // process crashes before INSERT

On retry: marker(X) missing → business write runs again
Result: duplicate rows / double-credited amounts
```

If the two operations span **two databases or two transaction managers**, atomicity is not automatic. Choose an architecture such as transactional outbox, saga/compensation, or idempotent endpoints to close the failure window.

## 5. Designing the processed marker schema in PostgreSQL

A minimal schema for immutable events:

```sql
CREATE TABLE batch_processed_event (
    tenant_id        VARCHAR(64)  NOT NULL,
    source_system    VARCHAR(64)  NOT NULL,
    source_event_id  VARCHAR(128) NOT NULL,
    payload_sha256   CHAR(64)     NOT NULL,
    processed_at     TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (tenant_id, source_system, source_event_id)
);

CREATE TABLE imported_invoice_event (
    tenant_id        VARCHAR(64)  NOT NULL,
    source_system    VARCHAR(64)  NOT NULL,
    source_event_id  VARCHAR(128) NOT NULL,
    invoice_id       VARCHAR(128) NOT NULL,
    amount           NUMERIC(18, 2) NOT NULL,

    PRIMARY KEY (tenant_id, source_system, source_event_id)
);
```

In this lesson, each valid event creates **one effect row** in `imported_invoice_event`. Production may touch multiple business tables, yet all mandatory writes must join **the same transaction** as the marker to maintain the atomic invariant.

**Why use a unique/primary key?** Because two concurrent workers can both observe "no marker yet" if checking with `SELECT` beforehand. A unique constraint acts as the database synchronization point across multiple threads and JVMs.

`payload_sha256` is computed from a **canonical, deterministic representation** of business-relevant source content (for example normalized fields, property ordering, and encoding). It detects when an ID reappears with a different payload. Never hash with `String.hashCode()`, never log raw PII, and never assume hashing fixes upstream bugs.

**The table has no `IN_PROGRESS` column** because this example records only **completion** within the same transaction. Pre-committing `PENDING`/`PROCESSING` states requires timeouts, leases/fencing, cleanup, and recovery rules—a different architecture.

### Avoid storing oversized payloads in the marker

A marker typically needs keys, fingerprints, timestamps, and audit metadata. Avoid copying full 10 KB–10 MB payloads per record into the deduplication table because doing so:

- inflates index size and I/O;
- complicates PII and retention governance;
- increases lookup and backup costs;
- heightens contention under heavy load.

If raw payloads are needed for replay, store them in a source archive or separate quarantine referenced by authorized IDs.

## 6. Concurrent inserts: one worker wins, the other gets a safe answer

Consider the same event X arriving at two workers nearly simultaneously:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as PostgreSQL
    A->>DB: BEGIN
    B->>DB: BEGIN
    A->>DB: INSERT marker(X) ON CONFLICT DO NOTHING
    DB-->>A: 1 row inserted
    B->>DB: INSERT marker(X) ON CONFLICT DO NOTHING
    Note over B,DB: May block waiting on Transaction A
    A->>DB: INSERT business(X)
    A->>DB: COMMIT
    DB-->>B: Conflict; 0 rows inserted
    B->>DB: SELECT hash marker(X)
    DB-->>B: Matching hash
    B->>DB: COMMIT (no-op)
```

If A **rolls back**, B can proceed to insert the marker once A aborts and execute the business write itself. If A commits and B encounters a conflict, B skips only after **verifying the marker carries the same payload hash**.

Key points:

1. `INSERT ... ON CONFLICT ... DO NOTHING` is an atomic database operation, unlike `SELECT EXISTS` followed by `INSERT`.
2. PostgreSQL may make the second insert **wait** on the transaction currently holding the conflicting unique lock; do not assume both run lock-free.
3. The post-conflict `SELECT` should read from the same primary database in the appropriate transaction. Under stricter isolation levels, serialization/concurrent update failures can occur and require retrying the **entire transaction** per policy.
4. If the marker exists while the business row was manually deleted/edited earlier, skipping can hide missing data. Reconciliation is required.
5. On databases other than PostgreSQL, use native syntax and locking (`MERGE`, upsert, unique constraints) according to actual semantics rather than copying `ON CONFLICT` verbatim.

## 7. Java code: ItemWriter marking and writing in the same chunk transaction

Spring Batch **5.2.x** example using `ItemWriter<InvoiceEvent>`. `JdbcTemplate` must use the `DataSource` managed by the worker step's `PlatformTransactionManager`.

**Example assumptions:** `eventId` is unique per tenant + source; payloads are immutable; each event inserts one `imported_invoice_event` row.

```java
package com.example.batch.idempotency;

import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Configuration(proxyBeanMethods = false)
public class IdempotentInvoiceWriterConfig {

    public record InvoiceEvent(
            String tenantId,
            String sourceSystem,
            String sourceEventId,
            String invoiceId,
            BigDecimal amount,
            String payloadSha256) {
    }

    public static class ConflictingEventException
            extends RuntimeException {
        public ConflictingEventException(String eventId) {
            super("Same event ID with different payload: " + eventId);
        }
    }

    @Bean
    public ItemWriter<InvoiceEvent> idempotentInvoiceWriter(
            JdbcTemplate jdbc) {

        return chunk -> {
            // Fail closed: this example relies on the transaction opened by the Step.
            if (!TransactionSynchronizationManager
                    .isActualTransactionActive()) {
                throw new IllegalStateException(
                        "Writer requires an active chunk transaction");
            }

            for (InvoiceEvent event : chunk) {
                requireValid(event);

                int inserted = jdbc.update("""
                    INSERT INTO batch_processed_event
                        (tenant_id, source_system,
                         source_event_id, payload_sha256)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT
                        (tenant_id, source_system, source_event_id)
                    DO NOTHING
                    """,
                    event.tenantId(), event.sourceSystem(),
                    event.sourceEventId(), event.payloadSha256());

                if (inserted == 0) {
                    // Marker already exists: allow no-op only
                    // when the ID refers to the same canonical content.
                    String previousHash = jdbc.queryForObject("""
                        SELECT payload_sha256
                        FROM batch_processed_event
                        WHERE tenant_id = ?
                          AND source_system = ?
                          AND source_event_id = ?
                        """,
                        String.class,
                        event.tenantId(), event.sourceSystem(),
                        event.sourceEventId());

                    if (!Objects.equals(
                            previousHash, event.payloadSha256())) {
                        throw new ConflictingEventException(
                                event.sourceEventId());
                    }

                    // Already committed duplicate delivery: do not write again.
                    continue;
                }

                if (inserted != 1) {
                    throw new IllegalStateException(
                            "Unexpected marker insert count: " + inserted);
                }

                // Marker and business effect share the same JDBC transaction.
                jdbc.update("""
                    INSERT INTO imported_invoice_event
                        (tenant_id, source_system, source_event_id,
                         invoice_id, amount)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    event.tenantId(), event.sourceSystem(),
                    event.sourceEventId(), event.invoiceId(),
                    event.amount());
            }
        };
    }

    private static void requireValid(InvoiceEvent event) {
        if (event.tenantId() == null
                || event.sourceSystem() == null
                || event.sourceEventId() == null
                || event.invoiceId() == null
                || event.amount() == null
                || event.payloadSha256() == null
                || !event.payloadSha256().matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                    "Missing/invalid identity, amount or hash");
        }
    }
}
```

**Important code notes:**

- `JdbcTemplate` is safe to share once configured. The writer lambda holds no mutable buffer, making it suitable for invocation across different partition/worker threads when dependencies are thread-safe.
- A Spring Batch chunk step opens a transaction on the worker thread; `TransactionSynchronizationManager` only verifies that the **current thread** has an active imperative transaction. It **does not** prove `JdbcTemplate` targets the right datasource—verify that via configuration and integration tests.
- Never place `@Transactional(REQUIRES_NEW)` around marker creation; it would commit the marker ahead of the business transaction.
- If inserting into `imported_invoice_event` fails, the exception rolls back the chunk: the newly inserted marker also rolls back **when sharing the datasource/transaction**.
- If the same event already committed, the writer skips the new write. A legitimate duplicate **is not an error** and does not increment Spring Batch's `writeSkipCount`.
- If the same ID arrives with a different hash, the exception fails the chunk/step by default. Production systems should route conflicts to quarantine/alerts rather than skipping unconditionally.
- `payloadSha256` is assumed **computed/verified before the writer receives the item**; the example omits canonicalization logic. Hashing must be deterministic across replays.
- Never apply `ON CONFLICT DO NOTHING` on a business table to hide an unrelated failure and still mark the event processed; verify every business invariant for each effect.

### A Spring Batch Step wiring the writer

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
Step invoiceImportStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("invoiceEventReader")
                ItemReader<IdempotentInvoiceWriterConfig.InvoiceEvent> reader,
        @Qualifier("idempotentInvoiceWriter")
                ItemWriter<IdempotentInvoiceWriterConfig.InvoiceEvent> writer) {

    return new StepBuilder("invoiceImportStep", repository)
            .<IdempotentInvoiceWriterConfig.InvoiceEvent,
              IdempotentInvoiceWriterConfig.InvoiceEvent>
                    chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

This step bean is a **configuration snippet** placed in an application `@Configuration` class; you also need `invoiceEventReader`, `JobRepository`, transaction manager, datasource, job launcher, and database schema beans. Readers holding shared cursors must use proper scoping when concurrency is enabled.

**Important for remote chunking:** `RemoteChunkingWorkerBuilder` processes requests via a Spring Integration flow; **do not assume the worker automatically runs inside a local-step chunk transaction**. If the remote worker lacks a transaction-bound context, the writer code above will fail. Establish an explicit transaction boundary **on the worker**, such as wrapping both marker and business writes in `TransactionTemplate`, and handle middleware ACK/reply semantics separately.

## 8. Why not mark in ItemProcessor or ItemReader?

Checking the marker early in the reader/processor and returning `null` for already-processed records can sound optimal. Pre-**checking** can save work, yet you must never rely on "already checked the marker" alone to prevent duplicates.

### Check time and commit time can be far apart

```text
Worker A: SELECT marker(X) → not found
Worker B: SELECT marker(X) → not found
Worker A: write business(X), INSERT marker(X)
Worker B: write business(X), INSERT marker(X) → conflict too late
```

If B's business effect **does not share the same transaction** or already called an external API, the marker conflict arrives too late to undo that effect.

Therefore, a **unique insert inside the write transaction** must serve as the final line of defense. Preloading markers can optimize reads, provided preload hits are treated as *advisory* rather than replacing locks/transactions.

### Why returning null from a processor is not a skip

Spring Batch treats `null` returned by `ItemProcessor.process(...)` as a **filter**, not an exception-driven `skip`. Consequently:

- `filterCount` increments, whereas `skipCount` does not.
- If you want metrics on duplicate deliveries, maintain dedicated counters/audits.
- Never persist a marker before returning `null` from a processor if business processing has not truly committed.
- When a processor emits side effects, re-invoking it after rollback/retry can duplicate them.

**Recommendation:** For multi-worker workloads, the final processed-state gate belongs **inside the effect-committing transaction** at the writer/service layer, not in a standalone check-then-act step.

## 9. Crash windows and expected outcomes

The following table assumes marker + business write share a single PostgreSQL transaction:

| Where does the worker crash? | Marker state after recovery | Business effect state | What should retry do? |
| --- | --- | --- | --- |
| Before BEGIN | Absent | Absent | Execute normally |
| After marker INSERT, before business write, **uncommitted** | Rolled back → absent | Absent | Re-execute |
| After business INSERT, before COMMIT | Rolled back → absent | Rolled back → absent | Re-execute |
| **Right after COMMIT**, before broker ACK/reply | Marker present | Data present | Receive again and no-op if hash matches |
| After ACK/reply completes | Marker present | Data present | No retry needed; duplicates still no-op |
| Partial side effect called external API before COMMIT | Depends on DB tx | API may have succeeded | Requires API idempotency/outbox, not marker alone |

A **timeout during COMMIT** leaves the client uncertain whether the transaction committed or rolled back. On retry, the unique marker + business key resolves the outcome without trusting a transient error message alone.

**Never conclude** "job `FAILED` means no output was written". Previously committed chunks/partitions may persist when a job fails. A committed marker certifies that its associated effect executed within the designed transaction boundary.

## 10. Retry, skip, and restart: do markers replace them?

**No.** Markers prevent **duplicate effects** for a chosen key; Spring Batch still needs lifecycle management and fault-tolerance policies.

| Scenario | Spring Batch / middleware mechanism | How does the marker help? |
| --- | --- | --- |
| Recoverable SQL deadlock or timeout | `faultTolerant().retry(...)` or bounded retry | When re-executed, avoids duplicating effects |
| Truly invalid data item | Bounded skip policy, quarantine | Never create a `SUCCESS` marker for skipped items without effects |
| Chunk committed; job crashed before metadata flush | Restart via `JobRepository`, reader replay per design | Re-encountered committed records become no-ops |
| Broker redelivers remote request | Redelivery/backoff/DLQ | Same event key blocks duplicate effects |
| Partition reassigned after timeout | Partition handler / restart protocol | Blocks duplicate effects; duplicate workers still need coordination |
| Same business event across two different `JobInstance`s | Event identity independent of batch run | Marker still detects the duplicate event |
| New event for same invoice with newer version | Business event/version identity | New marker for new event; does not block valid updates |

### Do not turn metadata errors into skips

`OptimisticLockingFailureException` from `JobRepository` does not mean "event already processed". Metadata errors signal contention or stale executions; investigate ownership and restarts. Markers in the business DB do not automatically make `StepExecution` records consistent.

### Restarts require immutable sources

If an input file is modified between initial run and restart, the same `sourceEventId` might carry different content. The marker must **detect the conflict** rather than silently ignoring it. Persist manifest/snapshot IDs, checksums, and input versions stably across restarts.

## 11. Marking per chunk vs. per item

Two granularities exist:

| Criterion | Marker per **item/event** | Marker per **chunk/request** |
| --- | --- | --- |
| Key | Stable business event ID | `StepExecution` ID + chunk sequence or request ID |
| Detects broker redelivery of same chunk | Yes, item by item | Yes, if request ID is stable |
| Detects item regrouped into a new chunk on restart | **Yes** | Unlikely, as request/chunk IDs change |
| Storage cost | One marker row per event | One marker row per chunk |
| Flexibility | Handles duplicates mixed with valid items | Simple for whole-chunk atomic effects |
| Compatibility with item-level skip | Easy to distinguish each processed item | Must track which chunks completed and which items skipped |
| When chunk size changes | Still recognizes prior events | Can change identity and break deduplication |

**Practical default for workloads with restarts, replays, or multiple sources:** Prefer **business item/event keys**. A chunk ledger helps optimize duplicate delivery of **the exact same request**, yet **cannot replace** item keys if inputs can be re-chunked in a later run.

If using a chunk ledger, commit the marker and every chunk effect atomically; verify a fingerprint of the item list rather than just a sequence number, and define recovery for incomplete chunks. Never rely on `chunkIndex` purely by read order, as read order is not guaranteed stable in multi-threaded steps.

## 12. Multiple resources: DB, HTTP, Kafka, and outbox

Suppose a business case must both save an invoice and publish an `InvoiceImported` event to Kafka:

```text
Worker:
  INSERT processed_event
  INSERT invoice_import
  publish Kafka event
  COMMIT database
```

Publishing to Kafka before DB commit risks emitting events even if the DB rolls back. Committing the DB first and publishing afterwards risks the worker crashing before publishing. A DB marker **does not automatically make Kafka publishing atomic**.

The **transactional outbox** pattern:

```mermaid
flowchart LR
    W["Spring Batch worker"] --> TX["Single DB transaction"]
    TX --> M["processed_event"]
    TX --> B["invoice_import"]
    TX --> O["outbox_event"]
    O --> P["Separate publisher<br/>bounded retry"]
    P --> K[("Kafka / broker")]
    K --> C["Idempotent consumer"]
```

Within one DB transaction, the worker saves the marker, business effect, and outbox record. An independent publisher reads the outbox and dispatches events. Because the publisher may emit **duplicates** if it crashes after publishing before marking sent, consumers still need deduplication/idempotency.

For HTTP payment APIs, use an end-to-end idempotency key supported by the payment provider or reconciliation/compensation workflows. **Never charge twice just because a Spring Batch marker transaction rolled back.**

Some architectures adopt sagas or distributed transactions (XA), which add complexity and require careful throughput and operational evaluation; they are not automatic features of `StepBuilder.chunk(...)`.

## 13. Should PROCESSING/FAILED states be stored in the marker?

Distinguish two architectures:

### Pattern A — Record only completion inside the same transaction

This is the pattern presented in this lesson:

```text
No row                      → effect not yet committed
Row present, matching hash  → effect already committed
Row present, different hash → data conflict
```

Pros: simple, no stuck `IN_PROGRESS` markers to clean up. Cons: long transactions hold unique-key contention; unsuitable for multi-minute tasks or HTTP calls inside transactions.

### Pattern B — State machine with claim/lease

For long-running or out-of-transaction tasks, design:

```text
NEW → CLAIMED(owner, leaseUntil, attempt) → APPLIED
                      ↓ timeout/failure
                 RETRYABLE / FAILED
```

Required additions:

1. `ownerId` and `leaseUntil` to track temporary ownership;
2. Monotonic `fencingToken` so stale workers cannot write after losing a lease;
3. Retry/backoff rules and criteria for terminal `FAILED`;
4. Reconciliation when an owner crashes;
5. A contract to complete the effect and transition to `APPLIED` without false positives;
6. Target-system idempotency whenever a single DB transaction cannot span everything.

**Do not confuse them:** Simply adding `status='PROCESSING'` and committing before business logic **does not solve idempotency**. It introduces stuck markers on worker crashes and demands a stricter recovery protocol.

## 14. Retention and proper cleanup of marker tables

At 20 million events/day, `batch_processed_event` grows rapidly. Keeping every marker forever without capacity planning is unsustainable, yet **purging too early breaks deduplication**.

### Derive retention from the actual replay window

Evaluate:

- How late can a `JobInstance` still be restarted?
- How long does the broker retain messages, including DLQ replays?
- How late can partners retransmit old files/events?
- How many days/years are required for audit and reconciliation?
- Does destination data enforce **permanent** unique business keys?
- If markers are purged, could an old replay trigger irreversible side effects?

For instance, if a broker can replay events after 90 days, purging markers after 7 days is unsafe unless the target layer maintains another permanent safeguard.

### Common strategies

| Strategy | Benefit | Risks / preconditions |
| --- | --- | --- |
| Long-term marker retention | Easily catches old replays | Index/storage cost, privacy policies |
| Partition marker table by date | Easy retention management (drop partitions) | Global uniqueness can be complex depending on partition key |
| Archive markers with cold-tier lookup | Keeps hot index small | Higher lookup latency; must prevent races across hot/cold |
| Rely additionally on target business unique keys | Stronger durable protection | Does not block side effects outside that table |
| Purge by confirmed watermark | Bounded retention with rationale | Must prove no older replays can bypass the watermark |

Never delete markers still needed by incomplete jobs, restarts, or messages sitting in DLQs. Before cleanup, reconcile source, queue, and `JobRepository` states.

## 15. Observability and reconciliation: are markers alone proof of success?

A marker represents a **design-level business commitment**, yet systems still need reconciliation to catch misconfigurations, manual SQL edits, or out-of-transaction incidents.

Example query detecting orphaned markers without effect rows (assuming one marker maps to one invoice effect here):

```sql
SELECT p.tenant_id, p.source_system, p.source_event_id
FROM batch_processed_event p
LEFT JOIN imported_invoice_event i
       ON i.tenant_id = p.tenant_id
      AND i.source_system = p.source_system
      AND i.source_event_id = p.source_event_id
WHERE i.source_event_id IS NULL;
```

If rows are returned, data violates the **marker ↔ effect** invariant. Investigate:

- Did the writer use two different datasources or transaction managers?
- Did someone manually delete or alter business rows?
- Was the marker inserted in a separate transaction?
- Did another step write a `SUCCESS` marker without applying the effect?
- Were result rows archived/moved by a process unknown to reconciliation?

Depending on the domain, one event might produce **multiple** effects or valid events might be filtered; write reconciliation queries matching the exact business contract rather than assuming a 1:1 row ratio everywhere.

### Metrics to monitor

| Signal | Meaning |
| --- | --- |
| `processed_new_total` | New events that actually applied an effect |
| `duplicate_delivery_total` | Replayed events with matching ID and hash |
| `conflicting_event_total` | Same ID with differing payload; requires investigation |
| `marker_tx_rollback_total` | Transactions writing marker/effect that rolled back |
| DB unique conflict wait / lock wait | Contention during marker inserts |
| Job/Step `readCount`, `writeCount` | Input/output stats per Batch semantics |
| `commitCount`, `rollbackCount`, `skipCount` | Processing and retry health |
| Quarantine / DLQ backlog | Work units unable to complete |
| Reconciliation mismatch count | Invariant violations requiring immediate attention |

**Batch metric caveat:** `StepExecution.writeCount` does not always equal **newly inserted rows**. An idempotent writer may receive 200 items, skip 30 committed duplicates, and insert only 170 rows, while the framework still records `writeCount=200` for items handed to the writer successfully. Track a dedicated **newlyApplied** counter or use SQL reconciliation to know the exact count of new effects.

Avoid putting high-cardinality `tenantId`, `sourceEventId`, `stepExecutionId`, or payload hashes into Prometheus metric labels. Keep fine-grained IDs in access-controlled structured logs/traces, and keep metrics tagged with bounded dimensions like job, step, and outcome.

## 16. Performance and bottlenecks of the marker table

Marking every event has a cost:

- one unique index lookup/insert per event;
- an extra read upon duplicate detection;
- higher WAL/redo log and storage usage;
- potential hotspots if workers contend on one key/index range;
- longer transaction duration when marker and effect execute together.

Illustrative hypothetical numbers for 100,000 events:

| Scenario | Worker threads | Duplicate rate | Hypothetical duration | Observation |
| --- | ---: | ---: | ---: | --- |
| No dedup, sequential demo only | 1 | 0% | 90 s | Not replay-safe |
| Ledger transaction | 1 | 0% | 125 s | Added write/index overhead |
| Ledger transaction | 4 | 0% | 52 s | Scales well while DB has headroom |
| Ledger transaction | 8 | 0% | 60 s | DB contention/pool becomes bottleneck |
| Ledger transaction | 4 | 40% | 45 s | No-ops skip business writes, still do lookups |

These figures illustrate trends only and are **not a Spring Batch benchmark**. Never drop unique constraints just because duplicate rates are high.

### Controlled tuning workflow

1. Capture a sequential baseline on clean data, then simulate 1%, 10%, and 40% duplicate rates.
2. Measure transaction duration, insert latency, unique-conflict waits, DB pool pending requests, read/write throughput, and job elapsed time.
3. Choose chunk sizes (50/200/500) balancing memory and rollback cost; oversized chunks hold transactions/locks longer.
4. Scale concurrency 1 → 2 → 4 with identical workload and key distribution; stop when DB waits spike.
5. Check table/index bloat, autovacuum/analyze, and retention under realistic DB policies.
6. Run fault injection for worker crashes before/after commit, message redelivery, and reader restarts.
7. Reconcile business key sets after every run rather than checking `BatchStatus.COMPLETED` alone.

At very high item volumes, consider **batching marker inserts** or staging merges with unique constraints, keeping marker + effect in the same commit. Never aggregate markers across workers in a shared mutable in-memory list hoping to deduplicate across processes.

## 17. Common errors and fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Marker exists, business row missing | Marker committed ahead of effect or in separate tx | Share datasource/transaction, reconcile and repair data |
| Duplicates still written to target table | Marker key used `JobExecutionId` or per-attempt UUID | Choose a business event ID stable across retries/restarts |
| Two workers both apply side effect | Checked `SELECT EXISTS` before processing | Use atomic unique insert/claim before the effect |
| Duplicate skipped despite different payload | Fingerprint/version not stored or checked | Validate hash/version; raise conflict/quarantine |
| Duplicate rate rises while `skipCount=0` | Writer no-ops are not Batch skips | Measure `duplicate_delivery_total` separately |
| `DuplicateKeyException` on business table | Marker uniqueness and business uniqueness have different scopes or conflicting data | Verify constraints and domain rules before retrying |
| Remote worker re-receives chunk and inserts new row | Marker used changing chunk ID or non-idempotent writer | Key by event ID; test redelivery/crash windows |
| New event wrongly ignored after restart | Input mutated while reusing old ID | Snapshot/version, compare hashes, never silently ignore |
| DB slows down when adding workers | Unique index / connection pool / lock contention | Measure waits, tune concurrency/chunk size and partition keys |
| `IN_PROGRESS` stays stuck forever | Claim committed separately; worker died without releasing | Add lease/fencing/recovery, or use atomic completion markers |
| Rerun sends duplicate emails | Email sits outside DB transaction | Use outbox + idempotent consumer, or provider idempotency |
| Marker cleanup lets old replays re-apply | Retention shorter than replay window | Size retention to source/broker/DLQ windows and target uniqueness |
| Job COMPLETED, row count lower than writeCount | Duplicate no-ops or filters/skips | Reconcile data and track `newlyApplied` separately |
| Metadata optimistic locking failure | Two updaters writing stale `StepExecution` | Fix `JobRepository` ownership; markers do not fix metadata races |

## 18. Practice labs and recovery tests

**Lab A — Initial write and replay.** Create 5 unique `InvoiceEvent` items and run the writer via a chunk step. After commit, replay the exact 5 events with identical keys/hashes. Verify the effect table holds exactly 5 rows, the marker table holds 5 rows, and no duplicate event re-applied.

**Lab B — Payload conflict.** Resend `sourceEventId=E-1` with a modified `amount` and matching hash. Verify the writer throws `ConflictingEventException`, does not silently overwrite prior data, and rolls back the chunk transaction per policy.

**Lab C — Rollback after marker insert.** Intentionally trigger a constraint failure on `imported_invoice_event` after the marker insert succeeds. Verify the transaction rolls back and **no marker remains** for that event. Fix the error and retry; the event should succeed normally.

**Lab D — Two workers racing on the same key.** Launch two independent threads, each with its own transaction, processing event X nearly simultaneously. Verify the unique constraint lets only **one** marker/effect commit. The losing worker either no-ops or waits/retries per isolation level.

**Lab E — Crash after commit before ACK.** In a remote chunking test, kill the worker right after DB commit but before broker ACK/reply. Let the broker redeliver the same `ChunkRequest` to a new worker. Verify output does not grow and the manager retains a valid recovery path.

**Lab F — Restart with altered chunk boundaries.** Run a job with chunk size 100 and fail it after a few chunks; then replay the source under a test setup with a different chunk boundary. Confirm **item ID**-based markers still recognize processed items regardless of chunk sequence.

**Lab G — Two versions of the same invoice.** Send two valid events `invoice-updated-v3` and `invoice-updated-v4`. Demonstrate that the ledger accepts both, whereas a "latest state" projection write still requires version/ordering checks beyond event markers.

**Lab H — External side effect.** Simulate a worker sending a notification before a chunk rollback. Observe that the notification may already have been sent; refactor notifications into a transactional outbox with consumer deduplication.

**Lab I — Reconciliation and retention.** Write a `LEFT JOIN` query detecting markers lacking effects. Simulate purging markers too early followed by replaying old events; derive minimum retention from replay windows/SLAs.

### Acceptance checklist

- [ ] Idempotency key is derived from **business event identity** and stays stable across restarts.
- [ ] Database unique constraint arbitrates concurrent processing.
- [ ] `SUCCESS` marker and business effect participate in the **same transaction** when sharing a DB.
- [ ] Duplicates with the same ID validate fingerprint/version instead of ignoring conflicts blindly.
- [ ] Writer tolerates retries/restarts without swallowing critical business exceptions.
- [ ] External HTTP/Kafka/email side effects use an outbox or independent idempotency mechanism.
- [ ] Reader/processor/writer align with concurrency, partitioning, and transaction boundaries.
- [ ] `writeCount` is never mistaken for newly inserted rows after deduplication.
- [ ] Marker ↔ effect reconciliation, duplicate/conflict logs/counters, and alerts are in place.
- [ ] Marker retention exceeds the replay window or another durable guardrail exists.
- [ ] Crashes before/after commit, duplicate deliveries, lost replies, and restarts have been rehearsed.

## 19. Official references

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — ItemWriter interface API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/item/ItemWriter.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — JdbcTemplate API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/core/JdbcTemplate.html)
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

> **Version and architecture boundaries:** Code uses Spring Batch **5.2.x**, imperative Spring transactions, and PostgreSQL. `ON CONFLICT` syntax is PostgreSQL-specific; Spring Batch 6 APIs may adjust packages/builders. This pattern provides **conditional exactly-once effects within DB-transactional business writes**; it does not promise end-to-end exactly-once across all sources, brokers, or external side effects. Verify with integration tests against your actual datasource and transaction manager.

**Takeaway:** Marking processed records must rely on a **stable business event key**, guarded by a **unique constraint**, and committed **atomically alongside the business effect**. After retries, restarts, or remote redeliveries, markers let workers detect prior commits and no-op for identical payloads while treating mismatched payloads as conflicts. True idempotency goes beyond a `processed=true` column: it spans transaction boundaries, concurrency, error handling, retention, reconciliation, and protecting non-DB side effects.
