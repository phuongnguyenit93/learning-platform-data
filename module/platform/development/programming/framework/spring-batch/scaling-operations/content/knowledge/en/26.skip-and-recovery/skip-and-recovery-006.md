# Dead-Letter Records

In large data workloads, some records may lack identifiers, have malformed CSV, violate business constraints, or fail to write to the target system. If every error failed the job, millions of valid records could be blocked by a single bad record. Yet if you simply **skip** and discard it, the output could be missing data with no way to explain or fix it. **Dead-letter records** are a way to **quarantine and store evidence of records that cannot be processed under current policy**, enabling inspection, repair, reprocessing, or controlled exclusion approval.

This lesson belongs to the **Skip and Recovery** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module scales Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures based on real resource constraints. The content focuses on **record-level dead-lettering**, how to integrate with `SkipListener`, transaction boundaries, idempotency on retry, and recovery workflows when multiple chunks/partitions/workers commit independently.

**Principle:** Skipping an item does not mean that item has no business value. Rejected records need a **stable source identifier, standardized reason, subsequent handling status, and reconcilability**. Dead-lettering is not a place to swallow arbitrary exceptions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **dead-letter record**, **quarantine table**, **reject file**, **broker DLQ**, and audit logs.
2. Decide which errors to **skip**, which to **retry**, and which must **fail**.
3. Use the three callbacks `onSkipInRead`, `onSkipInProcess`, and `onSkipInWrite` in Spring Batch 5.x.
4. Design a dead-letter schema with batch/source identity, failure stage, reason code, snapshot, and recovery status.
5. Persist quarantine records in an appropriate transaction without decoupling from chunk outcomes when business rules forbid it.
6. Prevent duplicate writes on rollback/retry, worker restart, broker redelivery, or a record routed to two partitions.
7. Design a **job-wide skip budget**, avoiding confusing per-`StepExecution` `skipLimit` with a whole-batch cap.
8. Build a recovery job with claims/leases, idempotent output, and remediation audits.
9. Intentionally test read/process/write skips, storage errors, transaction rollbacks, restarts, and final data.

**Running scenario:** Every night, a system imports 5 million transactions from CSV files into PostgreSQL. Some lines have invalid structure; some have negative amounts or missing transaction IDs; some chunks hit transient DB timeouts. The job needs to continue with valid records and quarantine faulty records **allowed to be skipped**, while **not** turning DB connection errors or cross-tenant inconsistencies into bad records. The batch may only be published if overall dataset quality meets the threshold.

## 2. How Does a Dead-Letter Record Differ from a Broker Dead-Letter Queue?

A dead-letter record here is **a business record that did not produce normal output**, accompanied by metadata for investigation and replay. It can live in a database, reject file, object storage, or dedicated business topic. A broker dead-letter queue (DLQ) typically holds **an entire message** when delivery/processing cannot continue under retry policy.

| Concept | Unit | Purpose | Atomicity with Business DB |
| --- | --- | --- | --- |
| Record quarantine | One input record | Preserve evidence of a skipped record for fixing | Only if using the same transaction/resource |
| Skip count | Count of skipped items per step | Monitor error levels | Does not store input or reason needed for replay |
| Reject file | Multiple faulty data lines | Inspect and reload data | Usually not atomic with the DB |
| Broker DLQ | One message, possibly containing an entire chunk | Prevent poison messages from redelivering forever | Not atomic by default |
| Audit event | One processing/remediation event | Trace who did what and when | Depends on storage and transport |

Remote chunking example: a `ChunkRequest` contains 200 records. If 1 record has an invalid amount, dead-lettering **that record** differs from sending the **entire 200-item message** to a broker DLQ. The manager must still receive a valid chunk outcome or see the step fail—a message landing in a DLQ must never be treated as business success.

## 3. Which Errors Should Skip, Retry, or Fail?

| Error Category | Examples | Usually Suitable Policy | Explanation |
| --- | --- | --- | --- |
| Malformed input | Wrong CSV columns, unparseable number | Bounded skip + quarantine | Tied to a record and fixable |
| Business validation | Missing transaction ID, invalid negative amount | Approved skip + quarantine | Preserves evidence and recovery workflow |
| Transient infrastructure | DB timeout, HTTP 503, deadlock | Bounded **Retry** / backoff | Does not prove the input is bad |
| Code/configuration | `NullPointerException`, missing credentials, invalid SQL | **Fail job** | Skipping can mask widespread bugs |
| Consistency/security | Cross-tenant write, duplicate key with conflicting values | **Fail/alert** | Must not be treated as a routine bad record |
| Accepted business exclusion | Frozen account, excluded status | Skip/filter per contract with proper audit | Must agree on whether omission is permitted |

**Do not use `skip(Exception.class)` or `skip(RuntimeException.class)` out of habit.** A DB error failing an entire chunk does not mean every record in the chunk is a bad record.

**Retry** re-attempts an operation whose cause may disappear. **Skip** accepts that an item does not produce normal output in this run. **Dead-letter** records the trace of that decision. **Recovery** reprocesses quarantined records using verified sources and rules.

## 4. Records Flowing Through Read, Process, Write Phases

~~~mermaid
flowchart TD
    S["Immutable input snapshot"] --> R["ItemReader"]
    R -->|"Read OK"| P["ItemProcessor"]
    R -->|"Skippable parse error"| ER["onSkipInRead"]
    P -->|"Valid output"| W["ItemWriter"]
    P -->|"Skippable validation error"| EP["onSkipInProcess"]
    W -->|"Write OK"| O[("Business output")]
    W -->|"Skippable write error"| EW["onSkipInWrite"]
    ER --> DL[("Quarantine record")]
    EP --> DL
    EW --> DL
    DL --> REC["Review / repair / replay"]
~~~

This is a **logical diagram**, not the exact callback sequence for every error path. On write errors, Spring Batch may roll back, retry, and inspect individual items per fault-tolerance policy before actually deciding to skip.

### Why Use `SkipListener`?

`SkipListener` is designed by Spring Batch to report items **actually skipped**, unlike `onReadError`/`onProcessError`/`onWriteError` listeners which can receive errors **during an intermediate attempt** before a retry succeeds. The framework attempts to invoke `SkipListener` **once per skipped item** and **near chunk commit time** to facilitate writing audits in the transaction. Still, redeliveries, off-DB side effects, and custom code require idempotency.

## 5. What Fields Does a Dead-Letter Record Need?

A well-designed quarantine record must answer:

- **Which record?** A stable source record key; never generate a new UUID on each skip.
- **From which snapshot?** Batch key, snapshot/source version, file/record identifier, or PK.
- **Where did it fail?** `READ`, `PROCESS`, `WRITE`.
- **Why?** Allowlisted reason code; summary stripped of sensitive data.
- **Who owns it?** Tenant/domain if backed by trustworthy evidence.
- **Current status?** `PENDING`, `IN_REVIEW`, `REPROCESSED`, `WAIVED`...
- **Is it replayable?** Are immutable source data, rule version, and deduplication key still intact?

| Field | Example | Meaning |
| --- | --- | --- |
| `batch_key` | `settlement-2026-11-26` | Logical batch to reconcile |
| `source_key` | `snap-1/file-03/record-240` | Subject of deduplication across retries |
| `failure_stage` | `PROCESS` | Distinguishes parse, validation, and write |
| `reason_code` | `NEGATIVE_AMOUNT` | Stable error grouping |
| `reason_summary` | `Amount must be non-negative` | Does not store raw payload |
| `tenant_id` | `tenant-a` | Only when verified |
| `snapshot_id` | `snap-2026-11-26` | Identifies source version |
| `status` | `PENDING` | Error remediation lifecycle |

**CSV issue:** when data contains newlines inside quoted fields, **physical line number** differs from **logical record number**. For accurate replay, the source key must rely on the **snapshot and position verified by the reader/record envelope**, rather than guessing line N is always record N.

## 6. Quarantine Schema in PostgreSQL

~~~sql
CREATE TABLE dead_letter_record (
    batch_key      VARCHAR(100) NOT NULL,
    source_key     VARCHAR(240) NOT NULL,
    failure_stage  VARCHAR(16) NOT NULL
                   CHECK (failure_stage IN ('READ','PROCESS','WRITE')),
    snapshot_id    VARCHAR(100) NOT NULL,
    source_ref     VARCHAR(240) NOT NULL,
    tenant_id      VARCHAR(100),
    reason_code    VARCHAR(80) NOT NULL,
    reason_summary VARCHAR(300) NOT NULL,
    status         VARCHAR(24) NOT NULL DEFAULT 'PENDING'
                   CHECK (status IN (
                       'PENDING', 'IN_REVIEW', 'REPROCESSED',
                       'WAIVED', 'REJECTED')),
    first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_key, source_key, failure_stage)
);

CREATE INDEX idx_dead_letter_pending
    ON dead_letter_record (status, first_seen_at);

CREATE INDEX idx_dead_letter_reason
    ON dead_letter_record (batch_key, reason_code, failure_stage);
~~~

The primary key prevents the same logical failure from creating endless rows when an item is replayed. However, `ON CONFLICT DO NOTHING` can hide cases where **the same source key carries a different reason/content**. Production systems should verify key fields on conflict or keep an audit history, and fail when snapshot violations appear.

**Do not store raw records in the table by default.** If raw bytes are needed to diagnose parse errors, store payloads in encrypted object storage with proper access control and retention, and store only a reference. DB/parser exceptions sometimes contain PII, SQL values, or secrets.

## 7. The Three `SkipListener` Callbacks

~~~java
public interface SkipListener<T, S> {
    default void onSkipInRead(Throwable t) {}
    default void onSkipInProcess(T item, Throwable t) {}
    default void onSkipInWrite(S item, Throwable t) {}
}
~~~

`T` is the item type before the processor; `S` is the item type received by the writer. When the reader fails too early, Spring Batch **does not have an item yet**, so `onSkipInRead` receives only the exception.

| Callback | Has Item? | Usable Traceability Key | Notes |
| --- | --- | --- | --- |
| `onSkipInRead(Throwable)` | No | Reader exception + source position | Must verify offset or file/line |
| `onSkipInProcess(T,Throwable)` | Has input item | Source key in the item | Classified business rejection |
| `onSkipInWrite(S,Throwable)` | Has output item | Source key carried through processor | Writer may have retried multiple times |

Do not use `onProcessError` to conclude a record was rejected: that record might **succeed on retry**. When a writer throws a JDBC batch error, the specific failing item is not always immediately identifiable; if unsure whether the failure is **per item**, **fail** rather than guessing.

## 8. Model and Processor Example with Reason Codes

~~~java
record OrderInput(
        String sourceKey,
        String tenantId,
        String transactionId,
        BigDecimal grossAmount) {}

record OrderOutput(
        String sourceKey,
        String tenantId,
        String transactionId,
        BigDecimal netAmount) {}

final class InvalidRecordException extends RuntimeException {
    private final String reasonCode;

    InvalidRecordException(String reasonCode, String safeMessage) {
        super(safeMessage);
        this.reasonCode = reasonCode;
    }

    String reasonCode() {
        return reasonCode;
    }
}

@Bean
ItemProcessor<OrderInput, OrderOutput> validateAndNormalize() {
    return input -> {
        if (input.transactionId() == null
                || input.transactionId().isBlank()) {
            throw new InvalidRecordException(
                    "MISSING_TRANSACTION_ID", "Transaction ID is required");
        }
        if (input.grossAmount() == null
                || input.grossAmount().signum() < 0) {
            throw new InvalidRecordException(
                    "INVALID_AMOUNT", "Amount must be non-negative");
        }
        return new OrderOutput(
                input.sourceKey(),
                input.tenantId(),
                input.transactionId(),
                input.grossAmount().setScale(2, RoundingMode.HALF_UP));
    };
}
~~~

**The source key must not rely solely on the transaction ID**, because that ID itself may be missing. Generate the source key from the snapshot/manifest and a reliable record ordinal before processing. The processor preserves this key in the output so traceability remains intact even if a write failure occurs.

## 9. Java Example: `SkipListener` Writing to Quarantine

~~~java
final class DeadLetterSkipListener
        implements SkipListener<OrderInput, OrderOutput> {

    private final JdbcTemplate jdbc;
    private final String batchKey;
    private final String snapshotId;
    private final String sourceId;

    DeadLetterSkipListener(JdbcTemplate jdbc, String batchKey,
                           String snapshotId, String sourceId) {
        this.jdbc = jdbc;
        this.batchKey = batchKey;
        this.snapshotId = snapshotId;
        this.sourceId = sourceId;
    }

    @Override
    public void onSkipInRead(Throwable error) {
        if (!(error instanceof FlatFileParseException parse)
                || parse.getLineNumber() <= 0) {
            throw new IllegalStateException(
                    "Cannot identify skipped source record", error);
        }
        // Only valid if reader line -> record mapping is stable.
        String key = sourceId + ":line:" + parse.getLineNumber();
        quarantine(key, "READ", null,
               "CSV_PARSE_ERROR", "Cannot parse source record");
    }

    @Override
    public void onSkipInProcess(OrderInput item, Throwable error) {
        quarantine(item.sourceKey(), "PROCESS", item.tenantId(),
               reason(error), "Business validation rejected item");
    }

    @Override
    public void onSkipInWrite(OrderOutput item, Throwable error) {
        quarantine(item.sourceKey(), "WRITE", item.tenantId(),
               reason(error), "Write validation rejected item");
    }

    private String reason(Throwable error) {
        if (error instanceof InvalidRecordException invalid) {
            return invalid.reasonCode();
        }
        throw new IllegalStateException(
                "Unexpected non-business skip", error);
    }

    private void quarantine(String key, String stage, String tenant,
                        String reason, String safeSummary) {
        if (key == null || key.isBlank()) {
            throw new IllegalStateException("Missing stable source key");
        }
        jdbc.update("""
                INSERT INTO dead_letter_record(
                    batch_key, source_key, failure_stage,
                    snapshot_id, source_ref, tenant_id,
                    reason_code, reason_summary)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (batch_key, source_key, failure_stage)
                DO NOTHING
                """,
                batchKey, key, stage, snapshotId, sourceId,
                tenant, reason, safeSummary);
    }
}
~~~

**Preconditions for this example:** `batchKey`, `snapshotId`, and `sourceId` must be fixed; `JdbcTemplate` participates in the worker's transaction if commit/rollback atomicity with output is required. `FlatFileParseException.getLineNumber()` should only be used if source position mapping is stable, including multiline CSVs. `DO NOTHING` handles deduplication but does not resolve **duplicates with differing reasons/values**; production code should inspect conflicts or write a separate audit history. If the source record cannot be identified, the example intentionally fails rather than generating a random key.

### Why Not Log Raw `error.getMessage()`?

Exceptions can contain raw payloads, SQL values, customer data, or credentials. Store an **allowlisted reason code** and safe summary; raw data belongs only in access-controlled, encrypted storage with clear retention.

## 10. Fault-Tolerant Step Skips Only Approved Errors

~~~java
@Bean
@StepScope
SkipListener<OrderInput, OrderOutput> deadLetterSkipListener(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['batchKey']}") String batchKey,
        @Value("#{jobParameters['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['sourceId']}") String sourceId) {
    return new DeadLetterSkipListener(
            jdbc, batchKey, snapshotId, sourceId);
}

@Bean
Step importOrderStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> reader,
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer,
        SkipListener<OrderInput, OrderOutput> deadLetterListener) {
    return new StepBuilder("importOrderStep", jobRepository)
            .<OrderInput, OrderOutput>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .skip(FlatFileParseException.class)
            .skip(InvalidRecordException.class)
            .skipLimit(30)
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .listener(deadLetterListener)
            .build();
}
~~~

This is a Spring Batch 5.x / Java 17+ skeleton; you need reader/writer beans, imports, and a transaction manager matching the datasource. `sourceId` comes from `StepExecutionContext` and must be supplied when partitions are created. If a single step has no `sourceId`, pass it from `JobParameters` or reader metadata—never leave it null and corrupt quarantine keys.

`skipLimit(30)` is the **skip limit for one `StepExecution`**, applying to the sum of read/process/write skips. When a job has multiple partitions, each worker `StepExecution` gets its own cap; **it is not automatically a 30-error limit for the entire `JobExecution`**. The batch-wide allowed skip count requires an aggregated quality gate.

## 11. Read Skip: When There Is No Item

Example:

~~~text
snapshot=file-2026-11-26-v1
line 1: transaction_id,tenant_id,amount
line 2: tx-001,tenant-a,100.00
line 3: tx-002,tenant-b,INVALID
line 4: tx-003,tenant-a,200.00
~~~

If the reader throws `FlatFileParseException` on line 3, the listener can store a source key based on **file snapshot + line number**. However, files with newlines inside quotes or custom `RecordSeparatorPolicy` can make line position differ from record ordinal. For workloads needing automated replay, a safer approach is **staging a record envelope with a stable record ID before business parsing**.

**Do not** generate `UUID.randomUUID()` as the source key inside the listener: the same record would create multiple quarantine rows after rollback/restart. UUIDs suit individual audit events, not logical record identity.

## 12. Process Skip and Filter Are Different

In the processor, input may parse validly yet violate business rules, such as a negative amount. When `InvalidRecordException` is skipped, `onSkipInProcess(item,error)` has a verified source key and tenant for quarantine.

Conversely, if `ItemProcessor.process` returns `null`, Spring Batch treats it as **filtering the item**, neither incrementing skip counts nor invoking `SkipListener`. A record with status `CANCELLED` excluded from reports per policy can be a **valid filter**, not a dead-letter. Distinguish them in the reconciliation contract:

~~~text
Input snapshot
    = processed + approved filtered + quarantined
      + deferred by explicit policy (if permitted)
~~~

Do not have the processor return null on every exception and call that "resilient": doing so loses error reasons, skips skip counters, and lets the batch report success with unaccounted-for data.

## 13. Write Skip Is Harder Than Process Skip

An `ItemWriter` can write an entire 200-item chunk via JDBC batching. If the DB throws a batch-level exception, the **specific offending item** is not always immediately obvious. In a fault-tolerant step, Spring Batch may roll back, retry, and isolate the failing item per configured policy; therefore:

- Do not assume a single `onWriteError` means **the entire chunk** belongs in dead-letter.
- Do not assume every writer error is a **data error**. DB timeouts, connection drops, and deadlocks usually require retry or failure, not skip.
- The writer must be **replay-safe** across re-attempts; external non-transactional side effects may repeat.
- `onSkipInWrite` must receive an output item still carrying a stable **source key**.
- If an error cannot be attributed to **a single record**, fail instead of guessing the last record was the culprit.

Example that must not be skipped:

~~~text
Writer writes 200 transactions.
Database connection pool exhausts, causing timeout.
All items are valid.

Wrong: skip(SQLException.class), treating batches of items as bad data.
Right: bounded retry/backoff, then fail if infrastructure has not recovered.
~~~

Example that can be skipped: the writer checks an account rule and throws `InvalidRecordException("ACCOUNT_BLOCKED")` for an identified item, rollback/retry logic is proven safe, and business policy allows quarantining that item.

## 14. Writing Quarantine Must Be Consistent with Chunk Commit

~~~mermaid
sequenceDiagram
    participant B as Spring Batch Step
    participant D as Business DB
    participant Q as Quarantine table
    B->>D: BEGIN chunk transaction
    B->>B: Process and identify skippable record
    B->>D: Write valid records
    B->>Q: SkipListener INSERT dead-letter
    Note over D,Q: Atomic if same DB resource/transaction
    B->>D: COMMIT or ROLLBACK
~~~

If business output and quarantine reside **in the same PostgreSQL datasource**, sharing the Spring-managed transaction that both writer and listener genuinely participate in, you can ensure:

1. Valid items in the chunk and dead-letter rows for skipped items commit **together**.
2. If the transaction rolls back, output writes and quarantine writes **in that transaction** both roll back.
3. Before the transaction commits, a successful `JdbcTemplate.update()` is **not** proof the dead-letter row is durable.

If quarantine writes to a **different DB**, file, HTTP API, or broker, it does **not** automatically roll back with the chunk. In that case, an outbox/reconciliation pattern or an explicit partial-processing contract is required.

**Two cases that must be tested:**

- **Quarantine insert fails before commit:** if persisting dead-letter records is mandatory, the listener must propagate the failure; the step must not treat the skip as complete. Whether synchronous rollback occurs depends on transactional resources.
- **Chunk committed, manager lost reply:** worker or manager may replay the item. Both the business writer **and** quarantine writer must use stable keys and idempotency.

Never write `catch(Exception e) { log.warn(...); }` around a quarantine insert and keep reporting success; that increments the skip count while losing evidence of the record.

## 15. Why Is an Outbox Better Than Publishing Directly to a Broker?

Suppose a `SkipListener` callback publishes a bad-record event directly:

~~~text
T1: Worker processes faulty record.
T2: SkipListener publishes bad-record to broker.
T3: Broker accepts event.
T4: Business DB transaction rolls back.

Broker already has an event for an uncommitted skip.
~~~

The symmetric failure is the DB committing while the broker publish fails. If events must be emitted to a dead-letter processor, a **transactional outbox** is a solid choice:

~~~sql
CREATE TABLE bad_record_outbox (
    event_id      VARCHAR(200) PRIMARY KEY,
    batch_key     VARCHAR(100) NOT NULL,
    source_key    VARCHAR(240) NOT NULL,
    failure_stage VARCHAR(16) NOT NULL,
    payload       JSONB NOT NULL,
    state         VARCHAR(20) NOT NULL DEFAULT 'NEW',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Within the same DB transaction:

~~~text
Write committable business output.
Write dead_letter_record.
Write bad_record_outbox with a stable eventId.
COMMIT.
~~~

An independent publisher dispatches outbox events when the broker is ready. If it crashes after publishing but before marking `SENT`, the same event may **be published again**; consumers must deduplicate by `eventId`. A suitable event ID when there is one quarantine event per logical failure is a normalized tuple `(batchKey, sourceKey, failureStage, "QUARANTINED")`.

**Do not replace Spring Batch Integration's `ChunkResponse` payload with `{"status":"SUCCESS"}` JSON just to carry dead-letter events.** Remote chunking has its own request/reply protocol, whereas bad-record events are a separate business stream.

## 16. Skip Limit per `StepExecution` vs. Job-Wide Budget

Suppose there are 20 partitions, each worker step configured with `skipLimit(30)`. If each partition hits 20 errors, every `StepExecution` remains under 30, yet **the whole job has 400 skipped records**. There is no global skip budget of 30 just from setting a parameter on the worker step.

A post-worker quality gate can measure:

~~~sql
SELECT failure_stage, reason_code, COUNT(*) AS quarantined
FROM dead_letter_record
WHERE batch_key = :batchKey
  AND status IN ('PENDING', 'IN_REVIEW', 'REJECTED')
GROUP BY failure_stage, reason_code;
~~~

Example contract:

~~~text
Expected records: 1,000,000
Max total quarantine: 100 records.
Zero CROSS_TENANT or BALANCE_MISMATCH allowed.
No source key in an unexplained state.
No worker still writing data before validation.
Only publish batch when all conditions pass.
~~~

**Do not rely solely on `COUNT(*)`**: one item might have multiple failure stages or recovery states, while another item is missing. Reconcile against the **set of source keys**, approved filter rules, `StepExecution` outcomes, and the snapshot.

If you need to fail early when the whole job exceeds a threshold, you need a **durable, concurrency-safe** coordinator/global counter. Running workers may still commit in-flight chunks before a stop signal propagates; therefore **pre-publication validation** is easier to verify than a static in-memory counter.

## 17. Retry, Restart, and Redelivery

~~~text
T0: worker P3 reads record r-72 from snapshot S
T1: processor detects INVALID_AMOUNT
T2: fault-tolerant step decides to skip
T3: SkipListener writes dead_letter_record(r-72)
T4: chunk COMMIT
T5: worker crashes or reply is lost
T6: worker/manager restarts same JobInstance and snapshot
T7: r-72 may reappear due to checkpoint/replay
T8: quarantine INSERT hits unique key -> no second row created
~~~

Invariants:

1. `batchKey`, snapshot, and identifying `JobParameters` stay identical when **restarting the same `JobInstance`**.
2. Source record keys and partition mapping do not change.
3. Both business output writer and quarantine writer are replay-safe.
4. If a record is fixed, create an explicit correction/version rather than secretly mutating the old snapshot.
5. If a broker redelivers a `ChunkRequest`, one message may hold multiple items; business idempotency must still apply **per item**.

**Do not use broker message ID as the dead-letter record key**, because a logical input may arrive in a new request or redelivered message with a different transport identity. If an item was already processed successfully but the reply was lost, retry must verify business output and respond per protocol rather than dumping a valid item into dead-letter.

## 18. Multi-Threaded Steps, Partitioning, and Tenant Isolation

With multiple workers, a record can enter two partitions if data splitting logic is flawed. `ConcurrentHashMap` and Java `synchronized` only protect state **within one JVM**, and cannot replace unique constraints in a shared database.

**Tenant isolation must apply to quarantine as well:**

~~~text
tenant-a / transaction-42
tenant-b / transaction-42
~~~

`transaction-42` alone is insufficient as a key if the same ID can repeat across tenants. Use a batch-wide unique source key or a composite key with a tenant namespace. When a parse error prevents knowing the tenant, record the tenant only if verified from a trusted manifest/source; never assign a default tenant.

### Avoid Mutable Singletons

~~~java
class UnsafeDeadLetterWriter {
    private String currentTenant; // Easily overwritten by another worker.
}
~~~

Replace with immutable parameters/records, `@StepScope` for per-`StepExecution` state where appropriate, or repository APIs requiring an explicit tenant ID. Shared readers/writers must be thread-safe; `@StepScope` does not automatically protect other singleton services.

## 19. Recovery: Fixing a Record Without Breaking a Published Batch

Dead-letter is an **input to a remediation workflow**, not just a table for viewing errors. A workflow should include:

1. **Triaging:** classify source, tenant, reason code, severity, and reproducibility.
2. **Verify ownership:** confirm the handler/operator has permission to access that record.
3. **Recover input:** read the exact snapshot and securely stored raw source; determine the fix.
4. **Versioning:** create a new `repairBatchKey`/correction version rather than modifying the old `JobInstance` snapshot.
5. **Claim work:** prevent two recovery workers from processing the same record, using state/leases/fencing when needed.
6. **Replay:** re-validate and write output idempotently; never invoke irreversible side effects twice.
7. **Mark recovery:** transition to `REPROCESSED` only after the transaction holding actual effects commits.
8. **Reconcile and publish:** if the original batch is already `PUBLISHED`, emit adjustment/correction events or a new batch per reporting contract.

An audit table can record progress:

~~~sql
CREATE TABLE dead_letter_recovery_event (
    recovery_id      VARCHAR(160) PRIMARY KEY,
    batch_key        VARCHAR(100) NOT NULL,
    source_key       VARCHAR(240) NOT NULL,
    failure_stage    VARCHAR(16) NOT NULL,
    repair_batch_key VARCHAR(120),
    action           VARCHAR(40) NOT NULL,
    actor_id         VARCHAR(120),
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

If the repaired source has values differing from the original version, recovery is no longer a pure replay of the same snapshot. Preserve the **origin and repair version** for later business reconciliation/rollback if needed.

## 20. Claiming a Record So Multiple Recovery Workers Do Not Collide

One PostgreSQL pattern is `FOR UPDATE SKIP LOCKED`:

~~~sql
BEGIN;

SELECT batch_key, source_key, failure_stage
FROM dead_letter_record
WHERE status = 'PENDING'
ORDER BY first_seen_at, source_key
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Within the same transaction, transition selected rows
-- to IN_REVIEW, recording owner/lease if needed.
COMMIT;
~~~

**Note:** row locks last **only until the end of the transaction**. If you merely `SELECT` and `COMMIT` without durably updating state/lease, a second worker can immediately claim the same rows. The snippet above is illustrative, not a complete recovery implementation.

Recovery must handle expired leases, lingering old workers, and failures occurring after business effects commit but before marking `REPROCESSED`. **Idempotency at the sink** is the final line of defense against duplicate claims/redeliveries.

## 21. Never Lose Dead-Letter Records When Storage Fails

| Situation | Risk | Safeguard |
| --- | --- | --- |
| Quarantine DB unreachable | Skip succeeds without leaving an audit trail | Fail/rollback when dead-lettering is mandatory |
| Quarantine in a different DB from business DB | Two stores commit independently | Outbox or reconciliation |
| `ON CONFLICT DO NOTHING` sees a different reason | Masks source key or snapshot bug | Verify existing row / audit conflicts |
| Reject file out of disk space | Cannot write faulty record | Alert/backpressure/fail; do not silently drop |
| Retention purges too early | Cannot replay or investigate | Retention/backup aligned with SLA |
| PII in raw errors | Customer data leak | Sanitization, encryption, ACLs, and access audits |
| Repair crashes after output commit | Quarantine status unchanged | Idempotent replay and reconciliation |

If policy permits dropping a record only **with mandatory proof**, losing the ability to write quarantine is a **job failure**, and must not be downgraded to a warning and allowed to continue.

## 22. Reconciling Inputs, Outputs, Filters, and Quarantine

Every source record needs an **accounted-for terminal state**:

~~~text
Expected input snapshot
  = processed
  + approved filtered
  + quarantined
  + intentionally deferred (only when contract permits)

No source key may be both processed and PENDING quarantine
unless a recovery protocol explicitly explains the transition state.
~~~

SQL example (assuming `source_record`, `normalized_order`, and `filtered_record` contain `batch_key, source_key`):

~~~sql
SELECT s.source_key
FROM source_record AS s
LEFT JOIN normalized_order AS o
  ON o.batch_key = s.batch_key
 AND o.source_key = s.source_key
LEFT JOIN filtered_record AS f
  ON f.batch_key = s.batch_key
 AND f.source_key = s.source_key
LEFT JOIN dead_letter_record AS d
  ON d.batch_key = s.batch_key
 AND d.source_key = s.source_key
 AND d.status IN ('PENDING','IN_REVIEW','REJECTED','WAIVED')
WHERE s.batch_key = :batchKey
  AND o.source_key IS NULL
  AND f.source_key IS NULL
  AND d.source_key IS NULL;
~~~

This is a **coverage** check and does not by itself prove mutual exclusion of states or value accuracy. Add queries to detect **duplicate states**, outputs outside the snapshot, mismatched values, and recovered/published records. If valid inputs are filtered by policy, persist corresponding filter evidence.

**`COUNT(*)` can mislead:** 1,000 inputs, 990 outputs, 10 quarantined—yet one record appears twice and another is missing. Only reconciling **sets of business/source keys** exposes the bug.

## 23. Dead-Lettering in Remote Chunking and Remote Partitioning

**Remote chunking:** the manager holds the `ItemReader` and sends `ChunkRequest` messages containing multiple items; workers process/write and return `ChunkResponse`. A deserialization error on the whole request can send the **message** to the broker DLQ, whereas a business-invalid item requires a quarantine record if the fault-tolerant worker flow permits skipping per contract. These two quarantine scopes have **different granularities**.

**Remote partitioning:** each worker `StepExecution` has its own reader and checkpoint; skip counts and listeners live on the worker. The quarantine store must be accessed consistently across JVMs or aggregated with an explicit contract. Per-worker `skipLimit` is not a job-wide quality gate.

### ACK, DB Commit, and Reply Boundaries

~~~text
Worker receives request C17.
Worker commits business output and quarantine.
Worker dies before broker ACK/reply.
Broker redelivers C17 or manager replays after timeout.

Output and quarantine must not duplicate.
Manager must receive protocol-accurate outcome, never fake SUCCESS.
~~~

A message in the broker DLQ does not prove bad record data; it may be payload incompatibility, routing errors, or infrastructure failures. A message sitting in the DLQ while the manager still awaits a reply must be investigated, never silently marked chunk `COMPLETED`.

## 24. Security, Tenant Permissions, and Retention

Faulty records have often bypassed validation and can easily contain sensitive data or untrusted payloads. Measures:

- Store minimal metadata; raw inputs belong in separate encrypted storage with retention policies.
- Use allowlisted reason codes; avoid `error.getMessage()` containing raw SQL/PII.
- Restrict `SELECT`/`UPDATE` permissions on quarantine by tenant/domain and operational role.
- Never put credentials or signed URLs in source refs, logs, or broker headers.
- Validate repaired source data before replay, avoiding unsafe parsers/deserializers.
- Audit all `WAIVED`, `REPROCESSED`, and policy-change actions.
- Do not use source keys/transaction IDs as high-cardinality metric tags.
- Enforce SLA-aligned data deletion, backup/restore, and legal compliance policies.

If hashing sensitive content, plain hashes can still be guessed on small value domains; consider HMAC or storing references only per threat model.

## 25. Dashboards and Quality Metrics

| Metric | Question | Alert Signal |
| --- | --- | --- |
| Read/process/write skip count | Where are errors occurring? | Spike in a specific stage |
| Pending quarantine count | How many records await review? | Exceeds policy/quota |
| Dead-letter oldest age | How long has the oldest record waited? | Breaches recovery SLA |
| Skip ratio per tenant/source | Which source degraded in quality? | One anomalous tenant/file |
| Quarantine insert failure | Is storage healthy? | **Any unexpected error** |
| Duplicate key/conflict | Valid retry or unstable source? | Same key, differing content |
| Recovery throughput | Are fixes keeping up with incoming errors? | Backlog and age growing |
| Reconciliation mismatches | Are records missing, duplicated, or wrong value? | Block batch publication |
| Job/StepExecution status | Which worker is `FAILED`/`UNKNOWN`? | Retry/skip budget exceeded |
| Broker DLQ/reply timeout | Are message-level failures impacting runs? | DLQ growing, requests lack outcomes |

Keep correlation/source keys in access-controlled logs/tracing with retention; do not turn every source key into a distinct time-series metric.

## 26. Unit Tests: Reason Classification and Deduplication

~~~java
@Test
void invalidAmountIsClassifiedForSkip() throws Exception {
    ItemProcessor<OrderInput, OrderOutput> processor =
            validateAndNormalize();

    OrderInput bad = new OrderInput(
            "snap-1/file-1/record-42",
            "tenant-a", "tx-42", new BigDecimal("-10.00"));

    InvalidRecordException ex = assertThrows(
            InvalidRecordException.class,
            () -> processor.process(bad));

    assertEquals("INVALID_AMOUNT", ex.reasonCode());
}

@Test
void duplicateSkippedRecordCreatesOneQuarantineRow() {
    var listener = new DeadLetterSkipListener(
            jdbcTemplate, "batch-1", "snapshot-1", "file-1");
    var bad = new OrderInput(
            "snapshot-1/file-1/record-7",
            "tenant-a", "tx-7", new BigDecimal("-1.00"));
    var error = new InvalidRecordException(
            "INVALID_AMOUNT", "Amount must be non-negative");

    listener.onSkipInProcess(bad, error);
    listener.onSkipInProcess(bad, error);

    Integer count = jdbcTemplate.queryForObject("""
            SELECT COUNT(*)
            FROM dead_letter_record
            WHERE batch_key = 'batch-1'
              AND source_key = 'snapshot-1/file-1/record-7'
              AND failure_stage = 'PROCESS'
            """, Integer.class);
    assertEquals(1, count);
}
~~~

The tests above require a DB fixture with schema, connection, and cleanup. Calling the listener directly only proves **SQL/idempotency logic**, not that Spring Batch invokes the right callback before commit or rolls it back with the chunk. Full-step integration tests are required.

## 27. Integration Tests for Read/Process/Write Skips

Prepare 100 immutable input records: 2 malformed, 3 violating business rules, and 95 valid:

1. **Read skip:** trigger `FlatFileParseException` with source position; verify 2 rows in stage `READ` and no raw data leaked.
2. **Process skip:** processor throws `InvalidRecordException` on 3 records; verify 3 rows in stage `PROCESS` and 95 outputs.
3. **Write skip:** trigger a **per-item** skippable write error in a separate test; verify rollback/retry and `onSkipInWrite` for the exact item.
4. **Skip limit:** add a sixth error with `skipLimit(5)` in a **separate test `JobInstance`**; the step must fail upon exceeding the threshold.
5. **Transient DB:** inject a temporary timeout; retries must not write dead-letter entries for items that succeed.
6. **Quarantine failure:** force the dead-letter insert to fail; verify no false completion is reported and rollback follows the transaction contract.
7. **Crash/restart:** kill a worker after a chunk commit; restart the same `JobInstance`/snapshot and verify zero duplicate outputs or quarantine rows.
8. **Partitioning:** multiple `StepExecution` instances below individual limits whose job total exceeds the cap; the quality gate must block `PUBLISHED`.

### Testing Commit Boundaries with a Latch

~~~java
final class DeadLetterCommitProbe {
    final CountDownLatch listenerCalled =
            new CountDownLatch(1);
    final CountDownLatch allowCommit =
            new CountDownLatch(1);

    void afterQuarantineSqlBeforeCommit()
            throws InterruptedException {
        listenerCalled.countDown();
        if (!allowCommit.await(15, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test timeout");
        }
    }
}
~~~

The test runner awaits `listenerCalled`, verifies from a **separate connection** that uncommitted rows are not visible under the active isolation level, and then lets it commit or throws an exception to roll back. Release latches in `finally` and always set timeouts. **Listener invocation does not mean the transaction has committed.**

## 28. Failure Injection and Recovery Tests

| Scenario | Injection | Expected Outcome |
| --- | --- | --- |
| Two workers skip the same source record | Intentional duplicate delivery | One quarantine row via unique key |
| Worker commits then loses reply | Drop response after DB commit | Replay produces no duplicate output/quarantine |
| Partition mapping overlap | Route same source key to two partitions | Ownership conflict detected |
| Source modified on restart | Alter snapshot file in negative test | Does not silently replay wrong record |
| Two recovery workers claim same record | Start concurrently via latch | Lease/claim and business dedupe protect |
| Recovery crashes after output commit | Crashes before marking `REPROCESSED` | Idempotent retry reconciles state |
| Message deserialization failure | Malformed `ChunkRequest` | Broker DLQ handled separately from record quarantine |
| Cross-tenant write | Worker carries mismatched tenant | Fail/alert; never skip under broad policy |
| Quarantine storage down | Listener JDBC exception | Batch never reports fake `COMPLETED` |

**Test against a real broker** when using remote chunking/partitioning: an in-JVM `DirectChannel` does not prove ACK, durability, redelivery, or late replies. Separate **real process kills** from tests that merely throw exceptions, because commit/ACK states differ.

## 29. Runbook When Dead-Letters Spike Unexpectedly

1. **Isolate scope:** `JobInstance`, snapshot, tenant, file/partition, stage, and reason code.
2. **Find root cause:** did CSV schema or rule version change, did upstream emit bad data, or did encoding/reference data change?
3. **Rule out infrastructure failures:** were DB timeouts, broker restarts, or credential issues mistakenly skipped?
4. **Reconcile:** compare `JobRepository` skip counts against quarantine rows and input/output/filter source keys.
5. **Check thresholds:** global bad-record count/ratio, forbidden reason codes, and SLA.
6. **Block publication:** incomplete/inaccurate data must not be marked `FINAL`.
7. **Fix root cause:** fix validator or correct versioned source; never mutate a running `JobInstance` snapshot.
8. **Controlled recovery:** claim/lease, correction batch, idempotent replay, and audit.
9. **Post-fix reconciliation:** verify keys/values/tenants, zero orphans, and accurate dead-letter statuses.
10. **Close incident:** report error counts, waived/reprocessed counts, recovery duration, and preventive actions.

**Never truncate the dead-letter table, raise `skipLimit` infinitely, or force `JobRepository` to `COMPLETED`** just to clear red dashboards. A batch can "technically complete" while still missing critical data.

## 30. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `COMPLETED` yet missing records | No quality gate | Global budget + coverage reconciliation |
| Duplicate dead-letters after restart | Random source key, missing constraint | Stable key + idempotent insert |
| Successful retry still quarantined | Written in `on*Error` instead of skip decision | Use `SkipListener` in the proper phase |
| DB timeouts treated as bad data | Overbroad skip policy | Retry/fail per classifier |
| Parse errors untraceable | Missing snapshot/position | Stable record envelope or reader offset |
| Quarantine commits while chunk rolls back | Sink in separate transaction | Same DB transaction / outbox |
| Chunk commits without quarantine | Listener swallows write errors | Fail when dead-lettering is mandatory |
| Same IDs across tenants merged | Key lacks owner scope | Composite/global source identity |
| Repair runs twice | Non-durable claim or lingering old worker | Lease/fencing + idempotent sink |
| Repair mutates published output | Missing correction version | Adjustment batch / publication policy |
| Broker DLQ count differs from skip count | Confusing message with record | Two-tier metrics |
| Logs leak PII | Logging raw exceptions/payloads | Sanitize/encrypt/access control |

## 31. End-of-Lesson Lab

Design a job with 10,000 source records from a fixed CSV snapshot split into four partitions. Intentionally seed faulty data: 3 records with malformed CSV structure, 4 missing transaction IDs, 2 with negative amounts, and **one transient DB timeout** in another chunk.

Goal: **9 data-error records** are quarantined; the DB timeout must be retried per policy and **must not** become a bad record. Test the entire pipeline without assuming the goal is met merely by enabling fault tolerance.

1. Create an immutable input snapshot and source key; quarantine schema with a unique constraint.
2. Design the reader to report parse errors with reliable positions.
3. Processor throws `InvalidRecordException` with reason codes while preserving source identity.
4. Business output writer is idempotent; `SkipListener` writes quarantine inside the transaction where appropriate.
5. Reconcile the 9 bad records and remaining output/filtered sets.
6. Lower `skipLimit` to prove the step fails when exceeding the threshold; test a global quality gate across all four partitions.
7. Kill a worker after commit, restart the same `JobInstance`, and verify zero duplicates.
8. Test recovering fixed records via a correction batch, updating statuses and audits.
9. If using a broker, test a redelivered `ChunkRequest` and distinguish message DLQ from item-level quarantine.
10. Measure throughput, commits/rollbacks, quarantine insert latency, and recovery wait time.

### Pre-Production Checklist

- [ ] Errors are explicitly classified into **skip/retry/fail**; no broad exception skipping.
- [ ] Source record keys, batch/snapshot, tenant scope, and partition mapping are stable.
- [ ] Read skips carry reliable input identifiers, including multiline records.
- [ ] `SkipListener` is bound to the right callbacks; not every error callback is treated as a skip.
- [ ] Quarantine has a unique key, detects conflicting-content duplicates, and uses safe reason codes.
- [ ] Dead-letter and business output share a transaction if atomicity is required; separate resources use outbox/reconciliation.
- [ ] Policy defined for quarantine write failures: never silently drop.
- [ ] Per-`StepExecution` skip budget and job-wide `JobExecution` quality gate are clearly separated.
- [ ] Per-key coverage and value checks exist, not just `COUNT(*)`.
- [ ] Review/repair/waive workflow includes audits, versioning, claims/leases, and SLAs.
- [ ] Snapshots and already-published batch outputs are never mutated directly during replay.
- [ ] Tenant isolation, PII sanitization, ACLs, retention, and backups are in place.
- [ ] Tests cover read/process/write skips, rollbacks, worker crashes, restarts, and redelivery.
- [ ] Metrics track skip stage/reason, pending age, quarantine failures, and reconciliation.

**Key Takeaway:** Dead-letter records ensure **skipped records are never lost**, but they are only effective when paired with accurate Spring Batch skip decisions, **stable source identities**, **durable transaction-consistent persistence**, and a recovery/reconciliation workflow. In parallel or distributed workloads, distinguish **record quarantine** from **broker DLQs**, enforce batch-wide skip thresholds, and protect replays with immutable snapshots and business idempotency.
