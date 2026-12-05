# Quarantining Faulty Data

## 1. Why Is Quarantine Needed in Large-Scale Batch Processing?

In the **Skip and Recovery** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we need to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models while preserving thread safety, retry/restartability, and operability. A practical challenge is that **a small fraction of input data is invalid**: malformed dates, negative amounts, missing customer IDs, outdated schemas, or business rule violations.

If a job ingests 5 million CSV records and a single malformed line fails the entire job, recovery time can be very expensive. Conversely, enabling `skip(Exception.class)` to ignore all errors can **silently lose data** and mask severe incidents such as database disconnects or programming bugs.

**Quarantining faulty data** is the mechanism of **isolating records that cannot be processed under the current contract**, storing sufficient evidence for auditing and later repair/replay while allowing valid data to continue processing per policy. Quarantine relates to Spring Batch's `skip` mechanism but is **not identical to skip**:

- `skip` decides whether a step is allowed to continue upon encountering an exception.
- **Quarantine** decides what to store: **which record, which error, which source/version, when, who is authorized to fix it, and how to replay it**.
- **Recovery** decides the conditions for retrying, stopping, processing remaining work, and reconciling outputs.

Example when importing an invoice file:

```text
File invoices-2026-11-26.csv (1,000,000 records)

  997,800 valid records         -> processed -> invoice_validated table
    1,900 business-rule errors  -> quarantine BUSINESS_RULE
      300 malformed CSV records -> quarantine PARSE

The job may complete per each step's skip policy,
but may only be published if error rates/reasons fall within accepted thresholds.
```

These numbers are illustrative assumptions. In payment systems or datasets requiring full completeness, **skipping any record might be prohibited**. Quarantine is only useful when **business policy explicitly permits isolation and reconciliation**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **quarantinable** data errors, **retryable** transient errors, **must-fail** system errors, and **DLQ-bound** transport errors.
2. Understand `SkipListener` and the three callbacks `onSkipInRead`, `onSkipInProcess`, and `onSkipInWrite`.
3. Design a durable **source identity** so quarantine entries are never duplicated or lost across restarts.
4. Persist quarantine records **in the matching transaction** with the business writer, or use an outbox when external non-transactional systems are involved.
5. Configure a Spring Batch 5.x chunk step with `faultTolerant()`, `skip(...)`, `skipLimit(...)`, processor, and listener.
6. Analyze per-`StepExecution` skip limits in partitioning, and build a **job-wide quality threshold**.
7. Design a safe review/correct/replay workflow that never overwrites input data and avoids poison-record loops.
8. Use metadata, SQL, metrics, and fault injection to verify retry/restart/idempotency.

> **Principle:** A skipped record **does not mean it was successfully quarantined**. If the business requires tracing every dropped record, the system must ensure it **never commits continuation state without the corresponding quarantine record**; do not rely solely on logs.

## 2. Classify Errors Before Enabling Skip

Not every exception is a data error. A sound quarantine policy starts with an **error taxonomy**.

| Error Group | Examples | Usually Suitable Policy | Why |
| --- | --- | --- | --- |
| **Unparseable data** | Bad CSV amount, invalid date, missing field | Skip + quarantine if reader can advance safely | Error is tied to a specific source record |
| **Business rules** | Negative amount, missing required identifier | Skip + quarantine with rule code and source key | Record fails the current contract |
| **Verifiable data conflict** | Business key already exists with conflicting value | Quarantine or fail per policy | Not all duplicates may be treated as harmless |
| **Transient I/O errors** | HTTP timeout, database deadlock, broker disconnect | Bounded retry + backoff; usually fail if threshold exceeded | The data itself may be completely valid |
| **Critical infrastructure errors** | Database down, permission denied, disk full | Fail/escalate; never mass-skip | Continuing can lose data or corrupt transactions |
| **Programming errors** | `NullPointerException` from bug, misconfiguration | Fail, fix code, and restart | Must not be disguised as user data errors |
| **Transport poison message** | JMS payload fails schema, cannot deserialize | Bounded transport retry → message DLQ/quarantine | May not even have become a Spring Batch item yet |
| **Side-effect integration errors** | HTTP POST processed by server but response timed out | Investigate/idempotency; never blind-skip | Business outcome is uncertain |

### 2.1. Classification Rules as a Decision Tree

```mermaid
flowchart TD
    E["Item/request causes error"] --> R{"Is it a transient error?"}
    R -->|"Yes"| RET["Bounded retry + backoff"]
    RET --> RET_OK{"Succeeded?"}
    RET_OK -->|"Yes"| CONT["Continue valid commit"]
    RET_OK -->|"No"| FAIL["Fail or escalate"]
    R -->|"No"| D{"Can faulty record and policy code<br/>be identified?"}
    D -->|"Yes"| Q{"Does business allow skip?"}
    Q -->|"Yes"| QR["Persist quarantine durably"]
    QR --> QS{"Quarantine succeeded<br/>in matching transaction?"}
    QS -->|"Yes"| SK["Record skip + continue"]
    QS -->|"No"| FAIL
    Q -->|"No"| FAIL
    D -->|"No"| FAIL
```

This diagram shows **design intent**, not the exact internal execution order of all Spring Batch callbacks. In practice, `SkipListener` may fire at framework-determined points after a skip decision; atomicity also depends on the transaction manager and quarantine store.

**Avoid `.skip(Exception.class)` or `.skip(RuntimeException.class)`** in production unless every exception is proven to belong to invalid data. Overly broad configuration skips deadlocks, network failures, serialization errors, or code bugs instead of stopping cleanly.

## 3. How Do Skip, Retry, Filter, Quarantine, and DLQ Differ?

| Mechanism | When Does It Happen? | Outcome | Key Caveat |
| --- | --- | --- | --- |
| **Retry** | Transient error safe to re-attempt | Item gets a chance to succeed | Side effects may repeat if not idempotent |
| **Skip** | Exception accepted by `SkipPolicy` | Step continues, increments skip counter | Does not store faulty record in a separate store by default |
| **Filter** | `ItemProcessor` returns `null` | Item excluded from writer | **Not a skip**; does not invoke `SkipListener` |
| **Quarantine** | Faulty record persisted to isolation store | Evidence preserved for repair/replay/audit | Requires source identity and transactions |
| **DLQ** | Messaging transport cannot process message after retry policy | Holds message for investigation | Not automatically equivalent to a business-record quarantine |
| **Fail step** | Error exceeds policy or is critical | Step/job fails per flow | Already-committed chunks do not auto-rollback |

Processor example:

```java
return invoice -> {
    if (invoice.customerId().startsWith("TEST-")) {
        return null; // filter, does not trigger skip/quarantine
    }
    if (invoice.amount().signum() < 0) {
        throw new InvalidInvoiceException("NEGATIVE_AMOUNT");
    }
    return validate(invoice);
};
```

If the contract requires recording every record not written to the target table, **`return null` is not enough**: you need another mechanism to record a "filtered/rejected" status or turn it into a policy-quarantined error. Conversely, intentionally excluded test records may only need `filterCount` and should not pollute the error store.

### 3.1. At What Level Does Skip Limit Operate?

With:

```java
.faultTolerant()
.skip(FlatFileParseException.class)
.skip(InvalidInvoiceException.class)
.skipLimit(100)
```

`100` is the skip threshold of **one worker step execution under this policy**, counting combined read/process/write skips; the 101st skippable record fails the step for exceeding the threshold. If there are 20 independent partitions, **do not infer the whole job allows only 100 skips**: each worker has its own counters/policy scope. With multi-threaded chunks in the same step, chunks share the step context and require verifying implementation/thread safety.

Dataset-wide quality thresholds such as "quarantine ≤ 0.5% of input" require **a job-level aggregation/reconciliation step**. The manager may see all partitions `COMPLETED` while the business gate still blocks publication because too many records failed.

### 3.2. Skip Limit Is Not a Quota Across All Historical Attempts

After rollbacks, retries, or restarts, the same business record may be read/evaluated again. `StepExecution` counters are execution-level technical metadata, **not unique faulty records across all runs**. When reporting quality, count **unique quarantined source records** per manifest/processing period rather than summing historical attempts and double-counting.

## 4. Designing the Quarantine Store and Record Lifecycle

A solid quarantine record must answer:

1. **Source:** which file/URI/version, source table, or message stream/topic/offset?
2. **Identifier:** a stable ID recognizing the **same source record** across restarts/replays.
3. **Reason:** read/parse, business validation, or write failure, and which `reasonCode`?
4. **Evidence:** rule code, error class, sanitized message, checksum, or pointer to raw data.
5. **Context:** job/manifest, partition, first/last attempt, timestamp detected.
6. **Next steps:** review/replay status, who fixed it, rule version, and reconciliation outcome.

### 4.1. Recommended Data Contract

| Field | Example | Role |
| --- | --- | --- |
| `manifest_id` | `invoice-close-20261126-v1` | Keeps input snapshot stable across restarts |
| `file_id` | `vendorA-001@sha256:...` | Distinguishes files/versions that may share a name |
| `source_ref` | `line:145` or `record:INV-003` | Identifies the record at the source |
| `stage` | `READ`, `PROCESS`, `WRITE` | Identifies which phase could not process it |
| `reason_code` | `BAD_AMOUNT`, `NEGATIVE_AMOUNT` | Root-cause analysis with stable codes |
| `error_class` | `FlatFileParseException` | Aids debugging, does not replace reason code |
| `safe_summary` | `invalid amount` | Never exposes raw PII or stack traces |
| `payload_digest` / `payload_ref` | SHA-256 or encrypted URI | Traces source and verifies file immutability |
| `status` | `OPEN`, `REVIEWED`, `CORRECTED`, `REPLAYED`, `CLOSED` | Post-run remediation workflow |
| `first_seen_at` / `last_seen_at` | Timestamps | Auditing and observability |

### 4.2. Choosing a Sufficiently Stable Source Identity

**For files:** `(manifestId, fileId/version, lineNumber)` can be a stable key if the file is immutable, one line equals one record, and the parser uses consistent line rules. For **quoted multiline** CSVs, a physical line number is not necessarily one record; you may need a record offset, extracted ID, or manifest-level parser.

**For JDBC:** prefer a business key or immutable source key combined with a source snapshot/version if rows can mutate. **Do not** use "1000th item in the query" if ordering and row sets can shift after restart.

**For messages:** use a stable event ID / business event ID or `topic/partition/offset` with stream identity and retention contract; never treat a new broker delivery ID on redelivery as a new record.

**For read errors:** `onSkipInRead(Throwable)` **receives no item object**, because the reader did not return an item. You must extract info from the exception/reader, such as `FlatFileParseException.getLineNumber()`, `getInput()`, or manifest file ID; if a specific record cannot be identified, **fail or route to file-level intake quarantine**, never invent an `unknown` key that causes multiple failures to overwrite one another.

### 4.3. Quarantine State Machine

```mermaid
stateDiagram-v2
    [*] --> OPEN: Faulty record saved
    OPEN --> REVIEWED: Triage + confirm error
    REVIEWED --> CORRECTED: Fix data/rule with audit
    REVIEWED --> CLOSED: Permanently reject with reason
    CORRECTED --> REPLAYING: Separate replay with pinned input/version
    REPLAYING --> REPLAYED: Business commit + reconciliation succeeded
    REPLAYING --> REVIEWED: Recurring error / needs investigation
    REPLAYED --> CLOSED: Finalized and retained per policy
```

This is a **recommended business state machine**, not Spring Batch's built-in `BatchStatus` values. An `OPEN` quarantine record can exist while the main job is `COMPLETED` because policy permitted skipping; those two statuses should be reported separately.

## 5. Transactions: How to Avoid "Skip Succeeded Yet Lost the Error Trail"?

This is the single most critical concern in quarantining.

### 5.1. Safe Pattern: Business Write and Quarantine in the Same DB Transaction

With a chunk step using `DataSourceTransactionManager` and the same `DataSource` for business tables + quarantine tables:

```mermaid
flowchart LR
    C["Chunk transaction"] --> R["Reader + processor"]
    R --> W["Business writer:<br/>valid items"]
    R --> S["SkipListener:<br/>quarantine invalid items"]
    W --> DB[("Single database / transaction")]
    S --> DB
    DB --> COMMIT{"Commit?"}
    COMMIT -->|"Yes"| DONE["Valid data + quarantine<br/>persisted consistently"]
    COMMIT -->|"Rollback"| AGAIN["Do not trust uncommitted trails;<br/>retry/restart per checkpoint"]
```

Per the Spring Batch contract, `SkipListener` is invoked when the framework determines an item is skipped; documentation notes callbacks are scheduled **before transaction commit** and once per item actually skipped by framework handling. This makes it possible to write quarantine rows within the active transaction **when the repository/DAO participates in that transaction**.

**Conditions to verify in practice:**

- The `JdbcTemplate` writing quarantine uses the **same datasource and transaction manager** as the business writer.
- Do not carelessly put `@Transactional(REQUIRES_NEW)` on quarantine writes: it can commit "faulty records" while the business chunk rolls back, creating **orphan quarantine rows**.
- Callbacks must never swallow quarantine write exceptions; if evidence cannot be persisted, **fail the chunk/step** instead of silently skipping.
- Consistency with **`JobRepository`** also depends on whether the repository shares or separates its transaction manager/database.
- Never make HTTP calls, send emails, upload to S3, or publish to Kafka directly from a listener expecting a JDBC rollback to undo those side effects.

### 5.2. Cross-DB / Remote Store Pattern: Transactional Outbox

When quarantine must flow into a search index, object storage, or topic:

1. In the appropriate source/target transaction, persist both the **quarantine record and an outbox event** in the same database.
2. After commit, a relay publishes outbox events to the external store/broker.
3. Consumers use a **stable event ID + deduplication** so redeliveries never create duplicate quarantine entries.
4. Mark events delivered only under a reliable protocol; use retry/backoff/DLQ for transport errors.

```text
Chunk transaction (DB A):
  ├── valid business writes
  ├── quarantine rows
  └── outbox(event_id, payload_pointer, state=PENDING)
COMMIT
  ↓
Outbox relay -> broker/object store/index (at-least-once, idempotent)
```

**There is no automatic ACID transaction spanning JDBC + HTTP + broker + object store** simply by using Spring Batch. An outbox narrows the "DB committed then publish lost" window, but duplicate deliveries must still be handled by consumers.

### 5.3. Comparing Quarantine Write Approaches

| Approach | Pros | Risks | When Suitable |
| --- | --- | --- | --- |
| JDBC insert in chunk transaction | Easy atomicity with business DB | Adds DB/transaction load | Same datasource, moderate error volume |
| Processor returns `Accepted/Rejected`, writer routes in transaction | Independent of skip callbacks, explicit business states | Custom writer/counter logic needed | Rejecting records is normal business flow |
| Outbox + relay | Transports to external systems with replay | Adds worker/outbox lag | Centralized quarantine, indexing/notifications |
| Write file/S3 directly in listener | Quick in demos | Rollback cannot undo side effects, prone to duplicates/gaps | Only with strict idempotency and reconciliation contracts |
| Log exceptions only | Minimal code | No record store for replay/audit | Unsuitable if all errors must be preserved |

## 6. PostgreSQL SQL: Quarantine Table with Deduplication Key

An illustrative schema for record-level failures:

```sql
-- This is a business table, NOT part of the BATCH_* schema.
CREATE TABLE batch_quarantine_record (
    manifest_id   VARCHAR(160) NOT NULL,
    file_id       VARCHAR(256) NOT NULL,
    source_ref    VARCHAR(256) NOT NULL,
    stage         VARCHAR(16) NOT NULL
                  CHECK (stage IN ('READ', 'PROCESS', 'WRITE')),
    reason_code   VARCHAR(80) NOT NULL,
    error_class   VARCHAR(220) NOT NULL,
    safe_summary  VARCHAR(500) NOT NULL,
    payload_ref   VARCHAR(1000),
    status        VARCHAR(20) NOT NULL DEFAULT 'OPEN'
                  CHECK (status IN ('OPEN', 'REVIEWED', 'CORRECTED',
                                   'REPLAYING', 'REPLAYED', 'CLOSED')),
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (manifest_id, file_id, source_ref, stage)
);

CREATE INDEX idx_batch_quarantine_status
    ON batch_quarantine_record (status, reason_code, first_seen_at);
```

**The primary key** guarantees callbacks/restarts do not insert extra rows for the same `manifest_id/file_id/source_ref/stage`. If a record can genuinely produce **multiple errors in the same stage**, design a separate event/history table with `event_id` alongside a "current quarantine state" table with a unique key; do not collapse distinct errors into an unauditable row.

### 6.1. Idempotent Insert

```sql
INSERT INTO batch_quarantine_record (
    manifest_id, file_id, source_ref, stage,
    reason_code, error_class, safe_summary
)
VALUES (
    :manifestId, :fileId, :sourceRef, :stage,
    :reasonCode, :errorClass, :safeSummary
)
ON CONFLICT (manifest_id, file_id, source_ref, stage)
DO NOTHING;
```

`DO NOTHING` means "this error record was already recorded" **only when the key and manifest are genuinely immutable**. It does not mean discarding new information is always safe. To track new attempts or rule version changes, insert a separate audit event or update under controlled rules; **never silently overwrite a reviewed record**.

### 6.2. Do Not Blindly Store Sensitive Data

Quarantine stores may contain unvalidated CSV lines, PII, account numbers, or financial data. Therefore:

- Prefer `sourceRef + contentVersion + digest` and a pointer to an immutable source rather than copying full raw payloads.
- If raw payloads must be retained, encrypt at rest, enforce purpose-based access controls, cap retention, and audit access.
- Do not copy `Throwable.getMessage()` verbatim into `safe_summary` if parsers/drivers may embed raw sensitive data.
- Limit lengths/error classes, and avoid storing stack traces in hot-path tables.
- Separate **replay** permissions from read-only review permissions to prevent unauthorized side effects.

## 7. Spring Batch 5.x Example: CSV Reader, Validation, and Quarantine Listener

The example below imports invoice CSVs into PostgreSQL. Files are snapshotted in a manifest, one file per partition; workers read and validate records, malformed or rule-violating lines are quarantined, and valid records are written idempotently to the target table.

**Environment assumptions:**

- Java 17+, Spring Batch 5.x, and compatible Spring Framework.
- `JobRepository`, appropriate JDBC `PlatformTransactionManager`, `DataSource`, and Spring Batch schema are configured.
- `invoice_source` here is a CSV file with header `recordId,customerId,amount`; `recordId` is unique within a `fileId`.
- Input set is fixed; `manifestId` is an identifying `JobParameter`, and `fileId`/`inputUri` live in the partition `ExecutionContext`.
- `invoice_validated(file_id,record_id,customer_id,amount)` has unique key `(file_id,record_id)`.
- `batch_quarantine_record` is created per Section 6 and resides in the **same datasource/transaction** as the target table.
- Demo format is simple CSV: no quoted multiline fields. Complex CSVs require an appropriate tokenizer/parser and source identity.

### 7.1. Data Models and Business Exception

```java
import java.math.BigDecimal;

record RawInvoice(
    String fileId,
    String recordId,
    String customerId,
    BigDecimal amount
) {}

record ValidInvoice(
    String fileId,
    String recordId,
    String customerId,
    BigDecimal amount
) {}

final class InvalidInvoiceException extends RuntimeException {
    private final String reasonCode;

    InvalidInvoiceException(String reasonCode) {
        super(reasonCode);
        this.reasonCode = reasonCode;
    }

    String reasonCode() {
        return reasonCode;
    }
}
```

These records/classes live in your application package and are imported into the `@Configuration` below if placed in separate Java files.

### 7.2. One-File-Per-Partition Reader

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ResourceLoader;

@Bean
@StepScope
FlatFileItemReader<RawInvoice> invoiceFileReader(
        ResourceLoader resourceLoader,
        @Value("#{stepExecutionContext['inputUri']}") String inputUri,
        @Value("#{stepExecutionContext['fileId']}") String fileId) {

    return new FlatFileItemReaderBuilder<RawInvoice>()
        .name("invoiceFileReader")
        .resource(resourceLoader.getResource(inputUri))
        .encoding("UTF-8")
        .strict(true)
        .linesToSkip(1)
        .saveState(true)
        .delimited()
        .names("recordId", "customerId", "amount")
        .fieldSetMapper(fs -> new RawInvoice(
            fileId,
            fs.readString("recordId"),
            fs.readString("customerId"),
            fs.readBigDecimal("amount")))
        .build();
}
```

`@StepScope` creates a reader per `StepExecution`, giving each partition its own cursor/checkpoint. `saveState(true)` lets the framework persist reader state via `ExecutionContext` at checkpoint boundaries, though it **does not** guarantee input file immutability. If a manifest file/version or parser changes after a crash, line offsets may become invalid.

### 7.3. `ItemProcessor` Classifying Business Errors

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;

@Bean
ItemProcessor<RawInvoice, ValidInvoice> invoiceValidator() {
    return item -> {
        if (item.recordId() == null || item.recordId().isBlank()) {
            throw new InvalidInvoiceException("MISSING_RECORD_ID");
        }
        if (item.customerId() == null || item.customerId().isBlank()) {
            throw new InvalidInvoiceException("MISSING_CUSTOMER");
        }
        if (item.amount() == null ||
            item.amount().signum() < 0) {
            throw new InvalidInvoiceException("NEGATIVE_AMOUNT");
        }

        return new ValidInvoice(
            item.fileId(),
            item.recordId(),
            item.customerId(),
            item.amount().setScale(
                2, java.math.RoundingMode.HALF_UP));
    };
}
```

Here, the processor **throws an explicit exception** instead of returning `null`. This routes the error into the `skip` policy and `SkipListener`. `InvalidInvoiceException` represents a business error unfixable by immediate runtime retry; never use it for database outages or programming bugs.

### 7.4. JDBC Writer for Valid Data

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<ValidInvoice> invoiceWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ValidInvoice>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO invoice_validated
                (file_id, record_id, customer_id, amount)
            VALUES (:fileId, :recordId, :customerId, :amount)
            ON CONFLICT (file_id, record_id)
            DO UPDATE SET
                customer_id = EXCLUDED.customer_id,
                amount = EXCLUDED.amount
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("fileId", item.fileId())
                .addValue("recordId", item.recordId())
                .addValue("customerId", item.customerId())
                .addValue("amount", item.amount()))
        .build();
}
```

PostgreSQL `ON CONFLICT` prevents inserting duplicate rows with the same key on replay. It is business-safe only if **the same `fileId` represents immutable content**, validation is deterministic, and a "last writer wins" update policy is acceptable. In financial closing systems, conditional updates/version checks may be needed instead of blindly overwriting historical results.

## 8. Quarantine DAO and `SkipListener`

### 8.1. DAO Writing Quarantine in the Active Transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class QuarantineDao {
    private final JdbcTemplate jdbc;

    QuarantineDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void record(
            String manifestId, String fileId, String sourceRef,
            String stage, String reasonCode, Throwable error) {

        // Do not store error.getMessage(): it may expose raw input/PII.
        String safeSummary = switch (stage) {
            case "READ" -> "Unable to parse input record";
            case "PROCESS" -> "Failed business validation rules";
            case "WRITE" -> "Writer rejected record per policy";
            default -> "Record quarantined";
        };

        jdbc.update("""
            INSERT INTO batch_quarantine_record
              (manifest_id, file_id, source_ref, stage,
               reason_code, error_class, safe_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (manifest_id, file_id, source_ref, stage)
            DO NOTHING
            """,
            manifestId, fileId, sourceRef, stage,
            reasonCode, error.getClass().getName(), safeSummary);
    }
}
```

This DAO **does not** open a `REQUIRES_NEW` transaction. It uses the connection bound to the active transaction **if `JdbcTemplate` and the transaction manager are configured on the same `DataSource`**. This is a design constraint to test, not an automatic property of arbitrary datasources.

If `jdbc.update(...)` fails, never catch and ignore it. **Let the exception propagate** so the chunk/step fails; otherwise skip counts rise while the quarantine store captures zero evidence.

### 8.2. Listener for the Three Skip Types

```java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
SkipListener<RawInvoice, ValidInvoice> invoiceQuarantineListener(
        @Value("#{jobParameters['manifestId']}") String manifestId,
        @Value("#{stepExecutionContext['fileId']}") String fileId,
        QuarantineDao quarantineDao) {

    return new SkipListener<RawInvoice, ValidInvoice>() {

        @Override
        public void onSkipInRead(Throwable error) {
            if (!(error instanceof FlatFileParseException parseError)) {
                // Record unidentifiable: do not fabricate a sourceRef.
                throw new IllegalStateException(
                    "Unexpected read skip without source identity", error);
            }

            String sourceRef = "line:" + parseError.getLineNumber();
            quarantineDao.record(
                manifestId, fileId, sourceRef,
                "READ", "CSV_PARSE_ERROR", error);
        }

        @Override
        public void onSkipInProcess(RawInvoice item, Throwable error) {
            String reason = (error instanceof InvalidInvoiceException e)
                ? e.reasonCode() : "PROCESS_REJECTED";

            quarantineDao.record(
                manifestId, item.fileId(),
                "record:" + item.recordId(),
                "PROCESS", reason, error);
        }

        @Override
        public void onSkipInWrite(ValidInvoice item, Throwable error) {
            // Only called when a write exception is actually
            // allowed to skip under the worker step policy.
            quarantineDao.record(
                manifestId, item.fileId(),
                "record:" + item.recordId(),
                "WRITE", "WRITE_REJECTED", error);
        }
    };
}
```

**Key points:**

1. `onSkipInRead(Throwable)` receives no `RawInvoice`. With `FlatFileParseException`, line number and input details from the exception are available; the example **stores only a line reference**, never copying raw CSV/PII into the DB.
2. `onSkipInProcess(item, error)` receives the initial item; it uses stable `fileId + recordId` to prevent duplicates after restart.
3. `onSkipInWrite(item, error)` receives the output item determined to be skipped. **It is not automatically invoked for all writer errors.** The step config below **does not permit skipping JDBC errors**, so this callback illustrates the extension point for a narrow, verified write-skip policy.
4. The listener is `@StepScope` so each partition receives its own `fileId` and `manifestId`; never use a mutable singleton field like `currentFileId` shared across workers.
5. Do not rely on `StepExecutionId` as the unique quarantine key: execution IDs change across restarts of the same `JobInstance`.

**Read quarantine limitation:** Some read errors occur before the parser identifies a line or mid-I/O; not every read failure produces a `FlatFileParseException`. Without reliable source identity, **fail or quarantine the entire file at intake**, rather than writing an `unknown` record and continuing.

## 9. Configuring the Fault-Tolerant Chunk Step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceImportWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        FlatFileItemReader<RawInvoice> invoiceFileReader,
        ItemProcessor<RawInvoice, ValidInvoice> invoiceValidator,
        JdbcBatchItemWriter<ValidInvoice> invoiceWriter,
        SkipListener<RawInvoice, ValidInvoice> invoiceQuarantineListener) {

    return new StepBuilder("invoiceImportWorker", jobRepository)
        .<RawInvoice, ValidInvoice>chunk(500, transactionManager)
        .reader(invoiceFileReader)
        .processor(invoiceValidator)
        .writer(invoiceWriter)
        .faultTolerant()
        .skip(FlatFileParseException.class)
        .skip(InvalidInvoiceException.class)
        .skipLimit(100)
        .listener(invoiceQuarantineListener)
        .build();
}
```

The code above is the **core configuration** for Spring Batch 5.x. To run it, place the `@Bean` methods in a `@Configuration`, provide the schema/datasource/transaction manager, freeze the file manifest, and configure a `Job` or `PartitionStep`. The example intentionally skips only **parse** and **business validation** errors, not database errors.

### 9.1. Why Not Skip All Writer Exceptions?

`JdbcBatchItemWriter` can throw exceptions due to:

- Lost DB connection, transaction timeout.
- Deadlock or lock contention.
- Unique constraint caused by a business logic flaw.
- Wrong schema or incompatible SQL.

If you configure `.skip(DataAccessException.class)` broadly, the job may "succeed" while dropping huge numbers of records during a DB outage. For transient DB exceptions, use **bounded retry**, for example:

```java
.faultTolerant()
.retry(org.springframework.dao.DeadlockLoserDataAccessException.class)
.retryLimit(3)
.skip(FlatFileParseException.class)
.skip(InvalidInvoiceException.class)
.skipLimit(100)
```

This is a policy snippet; choose actual exception types matching your driver/datasource and consider backoff and idempotency. Never allow a writer error to be quarantined merely to keep the "job green."

### 9.2. A Write Error Can Roll Back the Entire Chunk

A JDBC writer usually receives **multiple items** in one chunk. If one item fails, the chunk transaction can roll back, and the fault-tolerant step identifies the failing item via retry/skip logic. This process may re-invoke the writer/processor and is **not guaranteed to execute only once at the method-call level**.

`SkipListener` has a contract for items confirmed as skipped, yet you must still keep **quarantine writes idempotent**; never rely on "the writer is called exactly once" to prevent duplicate external side effects.

### 9.3. What If a Record Is Filtered?

`ItemProcessor` returning `null` increments `filterCount` and **does not invoke `onSkipInProcess`**. If the business wants to audit records "checked and intentionally dropped," use another status record type or a writer receiving `Accepted/Rejected` results. Do not lump all filtered cases into `skipCount`.

## 10. Quarantine with Partitioning or Multi-Threaded Steps

### 10.1. Partitioning: One `ExecutionContext` per Partition

```mermaid
flowchart TD
    P["Manager PartitionStep"] --> P0["worker:partition0<br/>file A"]
    P --> P1["worker:partition1<br/>file B"]
    P --> P2["worker:partition2<br/>file C"]
    P0 --> Q[("Quarantine table<br/>unique source key")]
    P1 --> Q
    P2 --> Q
    P0 --> V[("Validated business table")]
    P1 --> V
    P2 --> V
    P0 --> JR[("JobRepository")]
    P1 --> JR
    P2 --> JR
```

With local/remote partitioning, each worker `StepExecution` typically has its own `ExecutionContext`. `@StepScope` gives readers and listeners the proper `fileId`; the quarantine table enforces a unique key across workers so duplicate deliveries never create multiple error rows.

**Thresholds to separate:**

- `skipLimit(100)` applies per worker step execution under the configured policy.
- Total quarantine for the **entire `JobInstance`** must be computed from **unique source records** in the quarantine store or properly scoped aggregation.
- The manager may aggregate worker counters into the manager `StepExecution`. When building dashboards, **never add manager counts to all worker counts**.
- If file A's worker fails after 20 chunks, committed chunks from file B do not auto-rollback. On restart, keep the same manifest/file versions and checkpoints.

### 10.2. Multi-Threaded Step: Shared State and Source Identity

A multi-threaded chunk step runs multiple chunk threads inside **the same `StepExecution`**. `@StepScope` is **scoped to `StepExecution`**, not per thread; if a listener holds a mutable `currentRecord` field or a reader has an un-synchronized cursor, threads can write to the wrong quarantine entry or lose checkpoints.

Always:

1. Carry source identity **inside the item** or from an immutable partition context, avoiding mutable singletons or unmanaged thread-locals.
2. Use stateless listeners or properly synchronized state.
3. Persist quarantine using DB transactions and unique constraints.
4. Test skip/retry/restart when chunks commit out of order.
5. If large files can be split safely into multiple files/ranges, prefer **partitioning with dedicated readers** over multiple chunk threads contending on one `FlatFileItemReader`.

### 10.3. Remote Chunking: Manager Reads and Workers Write

In remote chunking, the manager reads and sends `ChunkRequest` messages to workers. Workers process/write and return `ChunkResponse`. There is no separate `StepExecution` per chunk by default.

Specific risks:

- **Read/parse errors** occur on the manager before chunks are sent.
- **Process/write errors** occur on workers and must be reported back per the remote chunking protocol.
- A chunk written to the DB whose reply is lost may be redelivered; both quarantine writers and business writers must be idempotent.
- The `SkipListener`/fault-tolerance callback path and where listeners are attached **depend on the worker flow/builder and Spring Batch Integration version**. Do not blindly apply a local chunk-step Java snippet to a remote worker and assume skip metadata aggregates identically to local runs.

When using remote chunking, define a clear **item/chunk-level error-reporting contract**, configure handlers/retries, and run end-to-end integration tests with a real broker—not just unit tests of `onSkipInProcess`.

## 11. Recovering After Crash: Quarantine Must Stay Stable Across a `JobInstance`

Example:

```text
T0: worker processes file A (manifest M)
T1: reads 500 items, 7 invalid -> quarantine candidates
T2: business writer writes 493 items
T3: quarantine callback writes 7 entries
T4: chunk commits
T5: worker crashes before sending reply
T6: job restarts, file A is re-read from valid checkpoint
```

At T5, if the transaction at T4 committed and the corresponding checkpoint was saved, restart normally skips re-processing that chunk. However, if the metadata repository and business database use **independent transactions** or the worker triggers external non-DB side effects, a state-skew window exists where the chunk may re-execute. Therefore:

- Business writer uses a unique business key and appropriate version checks.
- Quarantine table uses a unique source key and **does not add duplicate rows** on retry.
- Input manifest/file versions stay unchanged on restart.
- Do not use a random identifying `jobParameters.runId` to "restart": that creates a new `JobInstance`, reprocessing the entire file.
- Never manually update `BATCH_STEP_EXECUTION.STATUS`/`VERSION` via SQL to clear a `STARTED` worker after a crash without verifying the old owner is gone.
- After recovery, reconcile **valid source counts + unique quarantine + intentional filters** against the input snapshot; do not rely solely on `READ_COUNT`.

### 11.1. What If Quarantine Callback Succeeds Yet Chunk Rolls Back?

When quarantine shares the database transaction, the callback's insert rolls back too; on retry, the quarantine row is created once the skip is confirmed and the chunk commits.

If the callback uses `REQUIRES_NEW` or calls a remote API, the quarantine record may commit **before** the business chunk rolls back—a source of **phantom quarantine**. Never infer "quarantine exists" means "business step durably skipped" unless your system enforces an explicit reconciliation/transaction contract.

### 11.2. What If the Callback Fails to Write Quarantine?

For example, the quarantine table runs out of disk space or hits permission denied. If the system only does `log.warn` and swallows the exception, the worker continues while losing record evidence. Where requirements state "every skip must be traceable," **fail the step**, raise an alert, and restart once storage recovers. This interrupts the job, which is far better than an unauditable completion.

### 11.3. Error Thresholds and Publish Status

Do not equate `JobExecution.COMPLETED` with "data ready to publish." One pattern:

```mermaid
flowchart LR
    LOAD["Load + skip/quarantine"] --> RECON["Reconcile input vs valid vs quarantine"]
    RECON --> GATE{"Quarantine within policy?"}
    GATE -->|"Yes"| PUB["Publish staging/result"]
    GATE -->|"No"| HOLD["Hold + triage, do not publish"]
    HOLD --> FIX["Review/correct/replay"]
    FIX --> RECON
```

If the gate fails after some partitions committed, data may already sit in staging. The publish step needs **idempotent rules**; never assume a late job failure rolls back earlier committed chunks.

## 12. Replaying Quarantined Data: A Separate Controlled Pipeline

Quarantine delivers little value without a path to fix and reprocess the data.

### 12.1. Proposed Review/Replay Workflow

1. **Triage:** authorized people or systems inspect `reasonCode`, source/version, and sanitized evidence.
2. **Categorize:** bad source data, wrong mapping, missing reference data, or code bug.
3. **Correction:** create a dedicated fix or correction input event with `correctionId` and audit; never silently edit the snapshotted original file.
4. **Approval:** define policies for auto-fix, manual fix, and non-replayable rejections.
5. **Replay job:** run a dedicated job/pipeline reading **only approved quarantine records**, rather than endlessly re-scanning all `OPEN` rows.
6. **Target write:** enforce business idempotency keys and version/expected state; if already ingested from another source, prevent uncontrolled overwrites.
7. **Reconcile:** verify business outcomes and transition quarantine status `REPLAYED`/`CLOSED` with audits.
8. **Retry cap:** unfixable records must never enter an infinite retry–quarantine loop.

### 12.2. Replay Events Table to Preserve History

```sql
CREATE TABLE batch_quarantine_replay_event (
    replay_id       VARCHAR(160) PRIMARY KEY,
    manifest_id     VARCHAR(160) NOT NULL,
    file_id         VARCHAR(256) NOT NULL,
    source_ref      VARCHAR(256) NOT NULL,
    stage           VARCHAR(16) NOT NULL,
    correction_id   VARCHAR(160),
    status          VARCHAR(20) NOT NULL,
    attempt_count   INT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at    TIMESTAMPTZ,
    CONSTRAINT replay_quarantine_fk
      FOREIGN KEY (manifest_id, file_id, source_ref, stage)
      REFERENCES batch_quarantine_record
        (manifest_id, file_id, source_ref, stage)
);
```

This example includes only basic columns; production needs enums/check constraints, approvers, error details, audit details, and optimistic locking/leases if multiple replay workers run concurrently.

`replay_id` must be stable for **one logical replay request**; when a broker redelivers a message, do not create a new replay solely because the delivery ID changed. If the same quarantined item undergoes multiple approved corrections/replays, intentionally assign distinct replay IDs with audits.

### 12.3. Replay Is Not Restarting the Main Job

**Restarting** a failed `JobInstance` to finish its original snapshot differs from **replaying** quarantined and fixed records. Replay may use new sources/versions/rules and requires its own execution and contract, while protecting prior period business keys. Never mix the two operations and lose root-cause history.

## 13. Measuring Quarantine and Reconciling Data

### 13.1. Querying `StepExecution`

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

**How to read it:**

- `READ_SKIP_COUNT`: skips recorded by the framework in the reader.
- `PROCESS_SKIP_COUNT`: skips when the processor encounters an allowed error.
- `WRITE_SKIP_COUNT`: items skipped in the writer per policy.
- `FILTER_COUNT`: items for which the processor returned `null`; **not skips**.
- `COMMIT_COUNT` and `ROLLBACK_COUNT` help evaluate retries/chunk transactions, not unique quarantine records.

In partitioning, the manager may aggregate worker counters; avoid summing manager `READ_COUNT` with all workers to infer lines read. On restarts, `StepExecution` rows across multiple `JobExecution` runs may reprocess items; **do not sum historical skip counts as unique faulty records**.

### 13.2. Querying Error Reason Distribution

```sql
SELECT
    stage,
    reason_code,
    status,
    COUNT(*) AS unique_records
FROM batch_quarantine_record
WHERE manifest_id = :manifestId
GROUP BY stage, reason_code, status
ORDER BY unique_records DESC, stage, reason_code;
```

This counts **quarantine rows** keyed by `(manifest_id,file_id,source_ref,stage)`. A source record can appear in multiple stages in special situations; to count **unique source records**, query the source key without stage:

```sql
SELECT COUNT(DISTINCT (file_id, source_ref))
       AS distinct_source_records
FROM batch_quarantine_record
WHERE manifest_id = :manifestId;
```

**Do not treat `line:145` and `record:INV-145` as definitely the same record** without a mapping; a parse failure might not extract the business ID. For strict reconciliation, establish a unified source record ID at intake/parser or maintain an audit mapping between physical lines/record ordinals and business keys.

### 13.3. Data Quality Formula

Suppose a manifest contains `N` total source records, and `Q` is the count of unique quarantined source records:

\[
\text{quarantineRate} = \frac{Q}{N}\times 100\%.
\]

If `N=1,000,000` and `Q=2,200`, the rate is `0.22%`. However, not every small percentage is acceptable: one bad record in critical settlement data can force the job to hold. Combine:

- **Overall error rate** and rate per partner/file/partition.
- **Severity of `reasonCode`**; e.g., missing `customerId` differs from payment amount mismatch.
- **Written target count**, intentional filters, and checksum/amount reconciliation.
- **Open replay/correction status**, not just total skips.
- **Input manifest completeness**: any files not `READY`, unprocessed, or wholly quarantined.

### 13.4. Metrics and Alerts

| Metric | Source | Purpose |
| --- | --- | --- |
| Unique quarantined records by reason/stage | Quarantine DB | Assess input quality |
| Skip count and skip limit exceeded | `StepExecution` | Detect steps failing on threshold |
| Parse error rate by source/file/version | Reader + manifest | Catch upstream schema drift |
| Retry/rollback rate | Batch metadata/observability | Separate system errors from data errors |
| Quarantine insert latency/errors | JDBC/DB | Ensure evidence-capture mechanism is healthy |
| Outbox backlog and delivery age | Outbox/broker | Catch delayed quarantine replication |
| Replay success/failure/age | Replay job | Evaluate post-run remediation |
| Business key duplicates/missing | Target/reconciliation | Verify restart data accuracy |
| Quarantine `OPEN` age P95/P99 | Quarantine DB | Spot unhandled backlogs |
| Worker/partition duration | `JobRepository` | Spot skew and bottlenecks |

Metrics include standardized `reason_code`; **never use raw exception messages, business keys, or high-cardinality file URIs as labels**, as that explodes cardinality and risks leaking sensitive data.

## 14. Performance: Quarantine Can Become a Bottleneck Too

In a 20-million-item job with a 2% error rate, there could be 400,000 quarantine records. If each callback issues a separate SQL insert inside a transaction, write/index/lock overhead and `JobRepository` metadata updates can degrade throughput.

### Conditional Optimization Options

1. Tune indexes, table layout, connection pools, and transactions before adding workers.
2. Store only **source key + reason code + pointer** in quarantine, avoiding copying huge payloads into hot-path tables.
3. Use **transactional batch inserts** if callback/worker design permits safe batching without breaking the contract to preserve evidence on chunk commit.
4. For high event volume to external systems, use a transactional outbox with batched relaying.
5. Use partitioning with isolated `ExecutionContext` to cut shared mutable state, while monitoring unique-constraint contention in the quarantine DB.
6. Partition the quarantine table by date/manifest if DB and retention require; never casually alter period-wide unique keys.
7. When errors suddenly jump from 0.1% to 40%, **fail fast or hold** per policy rather than inserting millions of error rows and saturating the database.

**Never buffer quarantine records unboundedly in memory to flush in `afterStep()`.** A worker can crash and `afterStep()` will not run, losing all evidence. Any buffering must be bound to durable transactions/checkpoints with explicit bounds.

## 15. Security, Retention, and Access Control

Quarantine stores are often riskier than validated data tables because they hold unvalidated inputs and untrusted payloads. Enforce:

- **Least privilege:** only ingest workers insert; only review groups read sensitive data; only replay services re-emit.
- **Never execute quarantine content:** JSON/CSV/log fragments are pure data; never treat them as trusted SQL, shell commands, URLs, or templates.
- **Payload validation and size caps** to guard against giant lines, zip bombs, or unexpected encodings.
- **Encryption at rest/in transit**, auditing viewers and editors.
- **Retention** per business/legal policy; upon expiration, purge associated raw payloads, pointers, outbox rows, and replay artifacts as well.
- **Mask/redact** fields unnecessary for diagnosis; never copy entire stack traces containing PII.
- **Versioning** of rules/mappings/schemas and correction tools so replays can explain why outcomes changed.

Personal-data deletion obligations cannot be skipped merely because a record sits in quarantine in `OPEN` status.

## 16. Common Mistakes

| Misconception | Real Problem | How to Fix |
| --- | --- | --- |
| "Just enable `skip(Exception.class)`." | Masks DB outages and code bugs | Skip only explicit data exceptions |
| "A skipped item guarantees a quarantine row." | `skip` does not automatically persist faulty records | Transactional listener/dual-write/outbox |
| "Processor returning null is a skip." | That is a filter; `SkipListener` is not called | Separate filter vs. reject policies |
| "Read errors provide the item in the callback." | `onSkipInRead` receives only `Throwable` | Use source location / parse exception |
| "`skipLimit(100)` is a job-wide quota across partitions." | Each worker `StepExecution` applies its own policy | Job-level reconciliation/gate |
| "Using `StepExecutionId` makes a stable quarantine key." | Execution IDs change on restart | Manifest + file version + source ref |
| "HTTP quarantine writes in listener roll back with JDBC." | HTTP side effects are outside the transaction | Same-DB JDBC or outbox/idempotency |
| "`REQUIRES_NEW` is always safer." | Quarantine may commit even if chunk rolls back | Evaluate true atomicity |
| "Every writer exception deserves to be skipped." | May be infrastructure outage or bad schema | Retry/fail per taxonomy |
| "A replaced file can resume using saved line numbers." | Checkpoint no longer matches the input | Immutable manifest/version/hash |
| "Broker redelivery means a new record." | May be already-committed work | Business key / idempotency |
| "`OPEN` quarantine can be replayed endlessly until it passes." | Poison loops and duplicate side effects | Review/correct + retry budget |
| "Job `COMPLETED` means data is ready to publish." | Many records may have been skipped | Quality gate + reconciliation |
| "Just log raw input to make debugging easy." | Risks leaking PII/credentials | Sanitize, payload pointers, audits |
| "Scaling workers doesn't require measuring quarantine load." | Quarantine DB/indexes can saturate | Insert latency, pools, backlog, partitions |

## 17. Practice Lab: Quarantine Pipeline for Invoice Data

**Scenario:** A job imports 4 million invoices from 40 CSV files across eight partitions. Roughly 0.4% of lines fail parsing or business rules, and some database errors are transient. Requirements: zero lost trace of skipped records, safe restart, zero duplicate writes, a review/replay workflow, and publish only if total errors stay within approved limits.

Implementation steps:

1. **Manifest:** freeze the 40 files under `manifestId`, each with `fileId`/checksum/version/format and a stable partition name.
2. **Schema:** create `batch_quarantine_record` with the unique key from Section 6. Create `invoice_validated` with an appropriate unique business key.
3. **Parse errors:** add CSV lines with unparseable amounts. Enable `skip(FlatFileParseException.class)` and verify `onSkipInRead` saves `fileId + lineNumber`.
4. **Business validation:** add invoices with negative amounts or missing `customerId`. Use `InvalidInvoiceException` and `onSkipInProcess` to store `recordId`/`reasonCode`.
5. **Infrastructure failure:** temporarily disconnect the database. Verify the job **does not skip all DB errors** and does not report false green.
6. **Skip limit:** set `skipLimit(10)` and seed 11 errors in one partition; confirm the worker becomes `FAILED` and previously committed chunks remain intact.
7. **Transactions:** force the quarantine insert callback to throw after the writer runs but before commit; confirm the chunk rolls back or the step fails cleanly without silent skipping.
8. **Crash:** kill a worker right after commit and before reply in a remote model; restart with the same manifest. Verify unique quarantine keys and business keys do not duplicate.
9. **Scope:** run eight partitions concurrently; verify `@StepScope` listeners/readers use their exact `fileId` with no cross-partition source reference leaks.
10. **Filter:** have the processor return `null` on test records; confirm `filterCount` increments while quarantine does not, if that is the policy.
11. **Quality gate:** aggregate distinct quarantined source records against the input manifest. Hold publication when severe reasons appear, even if total skips are low.
12. **Replay:** fix a missing-`customerId` record via a correction event with `correctionId`, run a separate replay, reconcile results, and transition `OPEN → REPLAYED → CLOSED` with audits.
13. **Lost reply:** simulate a worker writing quarantine and the broker dropping the reply. Verify redelivery produces no duplicates and does not open a new `JobInstance`.
14. **Benchmark:** compare 4/8/16 workers and chunks of 100/500/1000; measure items/s, quarantine insert latency, DB lock waits, retries, heap, and reconciliation time.

### Self-Check Questions

1. How do `skip` and quarantine differ? Why might skipping be allowed while publishing is blocked?
2. When should you `retry` rather than `skip` and quarantine?
3. Does `onSkipInRead` receive the input item? With malformed CSVs, how do you identify the source record?
4. Why does `ItemProcessor` returning `null` not trigger `onSkipInProcess`?
5. Is `skipLimit(100)` across 16 partitions a job-wide budget of 100?
6. Why should quarantine keys never rely solely on `StepExecutionId` or JMS delivery IDs?
7. If a quarantine DAO uses `REQUIRES_NEW` and the chunk rolls back, what audit trail becomes inaccurate?
8. If quarantine must go to object storage, which failure windows does an outbox narrow?
9. Why should `onSkipInWrite` not be used to skip arbitrary `DataAccessException` errors?
10. How can a restart re-invoke writers/processors, and why is idempotency still necessary?
11. Why must you never replay a fixed record by silently editing the old snapshot file?
12. How do you calculate `quarantineRate` without double-counting across retries/restarts?
13. Which metrics indicate the quarantine DB is becoming a distributed bottleneck?
14. Which access controls, redactions, and retention rules are especially important for quarantined data?

## 18. References

- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html).
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Intercepting Step Execution / SkipListener](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/intercepting-execution.html).
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — FlatFileItemReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-reader.html).

**Key Takeaway:** Quarantining faulty data is a **workflow with transactions, source identity, and lifecycle management**, not a single `skip(...)` line. Spring Batch `SkipListener` captures records permitted to be skipped; reliable restarts and scaling require stable source keys, idempotent quarantine inserts, narrow exception classification, a job-wide quality gate, and audited replays. When a worker or broker fails, reconcile `JobRepository`, business data, and actual quarantine rows before replaying; prioritize preserving complete trails over a "green job" status that cannot account for missing records.
