# Retry, Skip, and Handling Bad Records According to Application Policy

> **Chapter:** Background and Scheduled Tasks  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learning to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies. Practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI test suites.

An import job running at 02:00 might process 9,999 records cleanly and then hit a 10,000th record with a malformed date. If the job fails completely, the system may fail to finish remaining work; if configured with `skip(Exception.class)`, it can **swallow database connection failures, payment errors, or code bugs**, making the report look successful. Retrying every error infinitely lets one permanently malformed row tie up a worker forever. Marking "processed" before transaction commit causes restarts to skip unsaved data.

**Retry, skip, and handling bad records per application policy** is the problem of deciding **which errors are recoverable, which may be skipped with an audit trail, which must halt the job, and which side effects must be atomic or idempotent on replay**. This lesson looks beyond retry counts, cutting across boundaries: scheduler, Spring Batch step, chunk transaction, database, source file/API, message broker, error store, checkpoint/restart, and CI.

Our running example is a batch job importing transaction rows from a staging table into `invoice_entries`. Certain invalid business rows must be quarantined in `import_rejections`; PostgreSQL connections may fail transiently and be retried within bounds; any configuration error, data inconsistency, or exceeded bad-record ratio must stop the job for human intervention.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retry** (re-attempting), **skip** (conditionally omitting), **fail** (halting), and **quarantine/dead-letter** (storing bad records for follow-up).
2. Design decision tables based on root cause, business criticality, idempotency, and error budgets.
3. Explain how retries differ across scheduler, job/step, chunk, item, JDBC, HTTP client, and message listener layers.
4. Configure Spring Batch 5+ `faultTolerant().retry(...).retryLimit(...).skip(...).skipLimit(...)` with selective exception classes.
5. Design readers, processors, writers, skip listeners, and error stores so data is never lost across transaction rollbacks/restarts.
6. Distinguish read skips, process skips, write skips, total skip limits, and consequences when writers or transactions fail.
7. Design idempotency/unique constraints, `JobRepository`, `JobParameters`, restartability, and safeguards preventing overlapping scheduled runs.
8. Test using JUnit 5, `spring-batch-test`, Spring TestContext, and PostgreSQL Testcontainers: successful transient retry, permanent skip, threshold failure, rollback, and restart.
9. Verify error handling when calling HTTP, S3, Kafka, or another system outside the PostgreSQL transaction.
10. Build stable CI test suites with deterministic failure injection, clear clocks/attempt counters, error reports, and observability free of sensitive data.

## 1. Running Scenario: Daily Transaction Data Import

An application has a scheduler triggering a nightly job. The job reads `staging_invoice_rows` populated by an upstream pipeline under a fixed `import_id`, validates each row, normalizes it, and writes `invoice_entries` to PostgreSQL. For rows with bad content, the job records reasons in `import_rejections`; infrastructure failures may retry or stop the job.

```mermaid
flowchart LR
    SCH["Scheduler @Scheduled / JobLauncher"] --> JOB["Spring Batch Job"]
    JOB --> R["ItemReader: staging rows"]
    R --> P["ItemProcessor: validate + normalize"]
    P --> W["ItemWriter: insert invoice entries"]
    W --> DB[("PostgreSQL")]
    P -.->|"Allowed skip"| Q["SkipListener / rejection row"]
    Q --> DB
    JOB --> REPO[("Spring Batch JobRepository")]
    DB -.-> OUT["Outbox events if Kafka needed"]
```

Suppose the input is:

| `row_key` | `import_id` | `amount` | `currency` | Scenario |
|---|---|---:|---|---|
| R-001 | import-2026-12-11 | 125000 | VND | Valid |
| R-002 | import-2026-12-11 | -50 | VND | Business error, eligible for quarantine |
| R-003 | import-2026-12-11 | 230000 | VND | Valid; insert may hit transient deadlock |
| R-004 | import-2026-12-11 | 99999 | XXX | Unsupported currency |
| R-005 | import-2026-12-11 | 500000 | VND | Valid |

**Business terms to clarify:** "Skippable" does not mean dropping data without a trace. For critical payment or accounting data, policy may require **the job to mark `FAILED` if any row is invalid**, or permit importing valid rows while keeping rejections in a pending-approval state. Rules in this lesson are **examples**, not substitutes for real system requirements.

### Output Contract

In this example, a job may publish `COMPLETED_WITH_REJECTIONS` in a **dedicated business report** only when: every row has been classified, valid rows committed, skippable bad rows persisted durably, error count/rate remain within budget, and no infrastructure errors remain. Spring Batch `BatchStatus.COMPLETED` **does not express all those conditions by itself**; job listeners/reports/metrics and final guards are needed.

## 2. Four Distinct Actions

| Action | Definition | When Appropriate? | When Misused |
|---|---|---|---|
| **Retry** | Re-attempt an operation failed due to transient conditions | Brief timeouts, deadlocks, `429/503` per contract | Infinite loops, duplicated side effects |
| **Skip** | Accept omitting an item per approved rules | Malformed CSV row, invalid record within skip budget | Silently losing critical data |
| **Fail / stop** | Halt execution, mark job/step failed | Unrecoverable DB, schema mismatch, security/invariant breach | Bottlenecks if every minor error halts |
| **Quarantine** | Store payload/ID, reason, timestamp, status for separate handling | Permanent errors requiring audit/re-drive | Bad records buried in logs or unowned DLQs |

"Retry then skip" can make sense for a **per-record** failure retried within bounds and then skipped. Yet retrying a **global DB failure** and then skipping the current record is dangerous: the root failure is shared infrastructure, not the item's content.

### No One-Size-Fits-All Exception Policy

```java
// Anti-pattern: swallows every failure, including missing writes.
stepBuilder.faultTolerant()
    .retry(Exception.class)
    .retryLimit(10)
    .skip(Exception.class)
    .skipLimit(1000);
```

With `skip(Exception.class)`, a `NullPointerException` in the processor or `DataAccessResourceFailureException` in the writer gets reported as "dirty data row" and work continues falsely. Base policies on a taxonomy of **root causes and side-effect scopes**, not broad `Exception` class names.

## 3. Units of Retry: Same Word, Different Scopes

```mermaid
flowchart TB
    SCH["Scheduler trigger"] --> J["JobExecution"]
    J --> ST["StepExecution"]
    ST --> CH["Chunk transaction"]
    CH --> ITEM["Item read/process/write"]
    ITEM --> HTTP["HTTP/JDBC/storage attempt"]
    ITEM -.-> Q["Skip/quarantine if allowed"]
```

| Layer | What Is Retried | Who Decides? | Primary Risk |
|---|---|---|---|
| Scheduler | Launching the next job run | Cron/`fixedDelay`/Quartz/orchestrator | Overlapping runs; reprocessing same input |
| Job | Whole job or incomplete portions | `JobRepository`/`JobLauncher`, `JobParameters`, restart | Mutable input, repeated side effects |
| Step | Failed step or partition | Spring Batch repository/restart | Other committed steps do not roll back together |
| Chunk | Group of items inside a transaction | Spring Batch retry/rollback | Processor/writer may be re-invoked |
| Item | One failing row | `RetryPolicy`/`SkipPolicy` | Replays must keep same business identity |
| JDBC operation | Failing statement/transaction | DB/client/Spring Retry | Aborted connection/tx; requires fresh transaction |
| HTTP call | Request to provider | HTTP client/resilience layer | Non-idempotent POST can duplicate side effects |
| Kafka record | Unacked/uncommitted message | Broker/listener error handler | At-least-once delivery, duplicate effects |

If every HTTP call retries 3 times, chunks retry 3 times, and the scheduler retries 4 times, **actual attempts multiply** rather than add. Depending on configuration, one logical operation can hit a provider dozens of times. Establish an **overall time/attempt budget** and observe all layers.

## 4. Classify Errors Before Writing Configuration

Establish a policy table owned by the application/domain:

| Category | Examples | Retry? | Skip? | Store Error? | Desired Outcome |
|---|---|---|---|---|---|
| **Permanent validation** | Negative amount, invalid currency | No | Possibly, within budget | Yes, with row ID/reason | Item quarantined, job continues |
| **Format parse error** | Bad CSV date, missing required column | No, if data immutable | Possibly if line/row identifiable | Yes | Must not misalign next row mapping |
| **Retryable DB deadlock/serialization** | Transaction picked as deadlock victim | Yes, bounded | **Never** treat as row error | Operational metric | Retry transaction/abort if exhausted |
| **Lost DB connection** | Connection refused, pool/DB down | Within infra budget | **Never** | Incident/metrics | Job `FAILED`/`STOPPED` if unrecovered |
| **Unique constraint from duplicate logical item** | Row already imported earlier | Usually no | Not necessarily; idempotent no-op | Audit if payload differs | Single business effect |
| **Referential integrity constraint** | Missing account | Depends on contract and waiting ability | Per policy | Yes | Do not skip if it corrupts ledger |
| **Provider rate limit** | HTTP 429 with `Retry-After` | Bounded | Per business rules, usually no | Log/pending state | Bounded retry with checkpoint |
| **Provider 503** | Service maintenance | Bounded | Usually no | Yes | Job may stop and restart |
| **Provider HTTP 400** | Permanently invalid payload | Do not auto-retry | Quarantine per domain | Yes | Owner fixes data |
| **Programming bug** | NPE, mapping bug, broken serialization assumptions | Not by default | No | Incident/sanitized stack trace | Job `FAILED` to fix code |
| **Unauthorized** | 401/403, invalid service credentials | Never blindly retry | No | Security alert | Halt and fix config/permissions |
| **Unsupported schema version** | Event v9 hitting processor v1 | No | Quarantine per policy, usually fail gate | Yes | Do not misclassify as "bad row" |

**Exceptions sharing a class name may not share a policy:** `DataIntegrityViolationException` can mean a harmless unique duplicate (when business key and payload match), a foreign-key failure from bad data, or an ordering bug. Never skip an entire exception class without inspecting `SQLSTATE`/constraint names/business context.

## 5. Bounding Retries, Backoff, Jitter, and Overall Deadlines

Retries should specify:

- **Max attempts:** maximum tries, including the initial attempt per the API's semantics.
- **Backoff:** wait between attempts, e.g., capped exponential backoff.
- **Jitter:** randomized spread across workers to avoid synchronized retry storms.
- **Overall deadline:** never exceed the job/chunk/operation time budget.
- **Retry condition:** only recoverable errors; never retry permanent validation failures.
- **Idempotency:** preserve the same `business_operation_id` across retries.
- **Circuit breaker / rate limit:** protect providers during widespread failures rather than endlessly "trying until success".

Illustrative numbers to reason with:

```text
maxAttempts = 4 (initial attempt + up to 3 retries)
delay = min(250 ms * 2^(retryNumber - 1), 2_000 ms)
jitter = random 0..100 ms per try
deadlineRemaining = jobDeadline - elapsed
Stop if no attempts/deadline remain.
```

These numbers are examples, not Spring Batch defaults. `retryLimit(3)` in Spring Batch must be interpreted per the **retry limit/attempt counting** semantics of your version; tests should assert actual callback counts rather than guessing from property names. Some Spring Retry layers count `maxAttempts` including the first attempt; avoid conflating APIs in reports.

### Why Not `Thread.sleep` Inside the Processor?

Sleeping inside a processor holds chunk transactions, JDBC connections, or worker threads, stretching timeouts and causing cascading failures. For retry/backoff, use framework-supported mechanisms and measure real budgets; to defer an item for hours, **move it to a durable pending queue with `next_attempt_at`** instead of keeping a thread asleep.

## 6. Retries Must Respect Transaction Boundaries

In chunk-oriented Spring Batch, chunk items are usually processed within one transaction covering reader/processor/writer per Step/transaction manager configuration. When the writer throws and the transaction rolls back:

1. DB writes in that transaction roll back.
2. The framework may **re-read or re-process items** to retry/skip under the fault-tolerant strategy.
3. The processor may be re-invoked for the same item; side effects inside the processor **must not be non-idempotent HTTP mutations**.
4. When an item is skipped in the writer, Spring Batch may have to isolate the failing item via re-attempts/re-writes; exact writer invocation counts depend on version/config and transaction behavior.
5. Once the transaction finally commits, `JobRepository` updates states/counts in Spring Batch metadata. Never assume Kafka/HTTP/S3 also roll back.

```mermaid
sequenceDiagram
    participant S as Spring Batch Step
    participant DB as PostgreSQL
    participant API as External provider
    S->>DB: BEGIN chunk transaction
    S->>DB: INSERT valid row A
    S->>API: POST non-idempotent operation B
    API-->>S: Committed remotely
    S->>DB: INSERT row C => SQL failure
    S->>DB: ROLLBACK chunk (A,C)
    Note over S,API: Remote POST B did not roll back
    S->>DB: BEGIN retry chunk
    S->>API: POST B again
    Note over S,API: Duplicate external effect if idempotency missing
```

**Practical rule:** use processors for pure data validation/transformation, writers for transactional DB writes or outbox intents; isolate external HTTP/payment/email/Kafka publishes behind their own retry/idempotency boundary. If calling a provider inside a writer is unavoidable, design status/reconciliation and test response-lost scenarios rather than trusting `@Transactional` to protect the provider.

## 7. Retryable Does Not Mean Skippable

A valid infrastructure test:

```text
row R-003 valid
writer attempt #1 -> transient deadlock
transaction rollback
writer attempt #2 -> success
commit row
expected rejected rows for R-003 = 0
```

Conversely:

```text
row R-002 amount=-50
processor validation throws InvalidInvoiceRowException
no network/DB retry
skip according to approved budget
record rejection for R-002
continue processing R-003
```

When exceeding the skip quota, the Step must become **`FAILED`** (or policy state) so uncommitted portions can restart; never write a listener that catches all exceptions, logs, and returns so the framework thinks the item succeeded. If the app requires "stop immediately on any invalid row", the right policy is fail-fast with no skip.

## 8. Designing the PostgreSQL Schema: Stable Input, Idempotent Output, Traceable Errors

Inputs are loaded into a staging table **before running the job**. An import is identified by `import_id`; each record has a stable `row_key`. This is essential so a restarted job after failure operates on the exact same dataset.

```sql
CREATE TABLE staging_invoice_rows (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    account_id VARCHAR(80) NOT NULL,
    amount_text VARCHAR(80) NOT NULL,
    currency VARCHAR(8) NOT NULL,
    PRIMARY KEY (import_id, row_key)
);

CREATE TABLE invoice_entries (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    account_id VARCHAR(80) NOT NULL,
    amount NUMERIC(19, 2) NOT NULL
        CHECK (amount > 0),
    currency VARCHAR(8) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (import_id, row_key)
);

CREATE TABLE import_rejections (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    reason_code VARCHAR(80) NOT NULL,
    reason_message VARCHAR(500) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (import_id, row_key)
);

CREATE INDEX idx_import_rejections_reason
    ON import_rejections(import_id, reason_code);
```

**Roles of the three tables:**

- `staging_invoice_rows` stores inputs; for a given `import_id`, **do not edit/delete/insert** rows while the Step reads or restarts unless an explicit snapshot/versioning design exists.
- `invoice_entries` holds business effects with composite primary key `(import_id, row_key)`; if the same chunk re-writes after restart, idempotent statements avoid duplicate rows.
- `import_rejections` persists allowed permanent errors with a unique key; one retry must never create 5 rejection rows for one row.

### Job State Is Not Business State

Spring Batch manages its own metadata tables such as `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and `BATCH_STEP_EXECUTION_CONTEXT`. They track Job/Step statuses, counts, and Spring Batch checkpoints; they **do not replace** `import_rejections` or business validation that imported data is acceptable. Metadata schemas must be initialized via migrations or Boot/test setup properly; never hand-edit those tables to force a job `"COMPLETED"`.

### Constraints Are the Last Line of Defense

If a writer only checks `SELECT exists` before inserting, two jobs/partitions can both see false and insert duplicates. Real unique keys in PostgreSQL protect against concurrency; `ON CONFLICT DO NOTHING` works for **the exact same logical input**, yet you must define what happens when payloads sharing a key **have changed**. With immutable input snapshots, payload mismatch is a bug/incident, not a normal duplicate to silently ignore.

## 9. Modeling Items and Strongly Typed Validation Errors

Example using Java records (Java 17+):

```java
import java.math.BigDecimal;

public record SourceInvoiceRow(
    String importId,
    String rowKey,
    String accountId,
    String amountText,
    String currency
) {}

public record InvoiceEntry(
    String importId,
    String rowKey,
    String accountId,
    BigDecimal amount,
    String currency
) {}

public final class InvalidInvoiceRowException
        extends RuntimeException {
    private final String reasonCode;

    public InvalidInvoiceRowException(
            String reasonCode, String message) {
        super(message);
        this.reasonCode = reasonCode;
    }
    public String reasonCode() { return reasonCode; }
}
```

`reasonCode` is a stable code for reporting and reprocessing, e.g., `INVALID_AMOUNT`, `UNSUPPORTED_CURRENCY`, `MISSING_ACCOUNT`. `message` should be sanitized text free of full PII or raw CSV lines; if raw payloads must be retained for correction, store them in an access-restricted area under a retention policy.

## 10. ItemProcessor: Separating Data Errors from System Errors

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.stereotype.Component;

@Component
public class InvoiceRowProcessor
        implements ItemProcessor<SourceInvoiceRow, InvoiceEntry> {

    @Override
    public InvoiceEntry process(SourceInvoiceRow input) {
        if (input.accountId() == null ||
            input.accountId().isBlank()) {
            throw new InvalidInvoiceRowException(
                "MISSING_ACCOUNT", "Account id is missing");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(input.amountText());
        } catch (NumberFormatException | NullPointerException e) {
            throw new InvalidInvoiceRowException(
                "INVALID_AMOUNT", "Amount is not numeric");
        }

        if (amount.signum() <= 0 ||
            amount.scale() > 2 ||
            amount.precision() > 19) {
            throw new InvalidInvoiceRowException(
                "INVALID_AMOUNT",
                "Amount must be positive and fit NUMERIC(19,2)");
        }

        if (!"VND".equals(input.currency())) {
            throw new InvalidInvoiceRowException(
                "UNSUPPORTED_CURRENCY",
                "Currency is not supported for this import");
        }

        return new InvoiceEntry(
            input.importId(), input.rowKey(), input.accountId(),
            amount.setScale(2, RoundingMode.UNNECESSARY),
            input.currency());
    }
}
```

**Conditions:** This is an example data policy; in reality VND may have zero decimal places, precision/scale limits follow domain rules, and currency whitelists need clear versioning/units. The parser intentionally translates input errors into **`InvalidInvoiceRowException`**, letting other programming bugs escape so the Step becomes `FAILED`; avoid `catch(Exception)` turning everything into `"INVALID_AMOUNT"`.

### Why Should Processors Be Near-Pure Functions?

During chunk rollbacks, Spring Batch may re-invoke the processor for the same item. If `process` sends emails, writes to another DB's ledger, or invokes non-idempotent `POST /payments`, retries duplicate side effects. The sample processor only validates and builds `InvoiceEntry`, performing zero side effects. If DB account lookups are needed, design consistent lookup/transaction/caching and test transient failures, without firing external mutations directly inside the processor.

### Skippable Data Is Deliberately Classified

For row R-002, the processor throws `InvalidInvoiceRowException("INVALID_AMOUNT", ...)`. It is skipped only if Step policy permits and skip budget has room. For row R-003, a DB connection exception from the writer **must never** be turned into `InvalidInvoiceRowException` just to keep the job moving; that is an infrastructure failure to retry or fail on.

## 11. ItemReader: Maintaining Ordering and Stable Datasets for Restart

`JdbcCursorItemReader` suits reading staging rows in deterministic order; it holds a cursor/connection across the Step, requiring proper datasource/timeout/lifecycle configuration.

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceReaderConfiguration {
    @Bean
    @StepScope
    JdbcCursorItemReader<SourceInvoiceRow> invoiceReader(
            DataSource dataSource,
            @Value("#{jobParameters['importId']}") String importId) {
        return new JdbcCursorItemReaderBuilder<SourceInvoiceRow>()
            .name("invoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT import_id, row_key, account_id,
                       amount_text, currency
                  FROM staging_invoice_rows
                 WHERE import_id = ?
                 ORDER BY row_key
                """)
            .preparedStatementSetter(ps ->
                ps.setString(1, importId))
            .rowMapper((rs, rowNum) -> new SourceInvoiceRow(
                rs.getString("import_id"),
                rs.getString("row_key"),
                rs.getString("account_id"),
                rs.getString("amount_text"),
                rs.getString("currency")))
            .saveState(true)
            .build();
    }
}
```

**Boundary to remember:** `saveState(true)` lets the reader store checkpoints in `ExecutionContext` per framework rules; accurate restarts require a **persistent `JobRepository`**, stable reader name, and unchanging input position/ordering. `ORDER BY row_key` requires a total/deterministic order; when paginating across partitions, avoid overlaps/gaps. A cursor reader does not provide a cross-run snapshot if staging rows mutate.

### When Reading CSV Instead of a Staging Database

With `FlatFileItemReader`, a parse error can be `FlatFileParseException` carrying a line number; when skipping read errors, `onSkipInRead(Throwable)` receives no typed item. To quarantine, define format/source file ID/line number and safe raw-record extraction; do not assume an item object exists after a parser failure. Moreover, skipping malformed multi-line CSV/quoted records can desynchronize the reader from subsequent records if the parser mishandles record boundaries.

In the main code example, we **do not skip read errors**: the reader loads raw `String` columns into `SourceInvoiceRow`, then the processor classifies validation errors; JDBC/read infrastructure errors make the job `FAIL` per policy.

## 12. ItemWriter: Writing Transactionally and Surviving Re-Execution

```java
import java.sql.PreparedStatement;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class InvoiceEntryWriter
        implements ItemWriter<InvoiceEntry> {
    private final JdbcTemplate jdbc;

    public InvoiceEntryWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends InvoiceEntry> chunk) {
        if (chunk.isEmpty()) return;

        jdbc.batchUpdate("""
            INSERT INTO invoice_entries
                (import_id, row_key, account_id, amount, currency)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (import_id, row_key) DO NOTHING
            """,
            chunk.getItems(),
            chunk.size(),
            (PreparedStatement ps, InvoiceEntry e) -> {
                ps.setString(1, e.importId());
                ps.setString(2, e.rowKey());
                ps.setString(3, e.accountId());
                ps.setBigDecimal(4, e.amount());
                ps.setString(5, e.currency());
            });
    }
}
```

In Spring Batch 5+, `ItemWriter.write(Chunk<? extends T>)` replaces older `List`-based signatures; the snippet uses `JdbcTemplate.batchUpdate(String, Collection<T>, int, ParameterizedPreparedStatementSetter<T>)` with generic inference, requiring compatible Spring JDBC. `ON CONFLICT` is **PostgreSQL-specific**; never treat H2 results as proof of PostgreSQL SQL dialect/locking behavior.

### Two Things Never to Infer from `ON CONFLICT DO NOTHING`

1. If a row already exists with a different `amount`, that may be an **input collision** requiring an alert rather than a valid retry. If business rules allow, include a checksum/fingerprint/version in the business key and compare payloads on conflict; never silently drop conflicting data.
2. No-op on duplicate is valid only when the prior record was committed per contract. If the earlier transaction rolled back, the unique row does not exist yet and this attempt must insert.

### Writer Exceptions Differ from Processor Validation

For example, `DataIntegrityViolationException` from a missing foreign key may arise because a staging account ID became invalid or because schema/migrations are wrong. Never add a blanket `.skip(DataIntegrityViolationException.class)`. If the target is bad account data, validate/filter explicitly and quarantine records **before the writer**, or enforce a policy checking exact constraints/`SQLSTATE` with full auditing.

## 13. SkipListener: Persisting Rejections Without Misaligning Transactions

A skip does not count as "handled" if the system cannot trace the omitted record. In Spring Batch, `SkipListener` provides callbacks for read/process/write skips. In this example, only processor validation errors are skippable:

```java
import org.springframework.batch.core.SkipListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class InvoiceRejectionListener
        implements SkipListener<SourceInvoiceRow, InvoiceEntry> {
    private final JdbcTemplate jdbc;

    public InvoiceRejectionListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void onSkipInProcess(
            SourceInvoiceRow row, Throwable error) {
        if (!(error instanceof InvalidInvoiceRowException e)) {
            throw new IllegalStateException(
                "Unexpected skip reason", error);
        }

        jdbc.update("""
            INSERT INTO import_rejections
                (import_id, row_key, reason_code, reason_message)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (import_id, row_key)
            DO UPDATE SET
                reason_code = EXCLUDED.reason_code,
                reason_message = EXCLUDED.reason_message
            """,
            row.importId(), row.rowKey(),
            e.reasonCode(), e.getMessage());
    }
}
```

### Why Use the Same Transaction Manager?

Spring Batch invokes skip listeners at designed points to notify of skips before commit, with guarantees depending on listener type/version and fault-tolerant chunk transactions. With `JdbcTemplate` sharing the **same `DataSource` and `PlatformTransactionManager`** as the business writer, rejection rows can commit alongside the chunk. Verify this with **rollback/duplicate/restart integration tests**, rather than assuming every listener or external HTTP logger is automatically atomic.

If the listener uses `REQUIRES_NEW` or sends rejections to **another DB/Kafka/HTTP** and the business transaction rolls back, the rejection may remain even though the item will be retried. That may be a valid attempt audit, yet does not equal "permanently skipped record". Distinguish **attempt logs** from **terminal rejection records**.

### Can Failures to Save Rejections Be Ignored?

No. If `import_rejections` itself fails to write due to a PostgreSQL error, policy may require **the job to fail**; never return success while losing records needing investigation. Under heavy rejection volumes, use a durable error outbox/table in the same transaction and export reports asynchronously, never sacrificing durability just so callbacks "stay fast".

### Skip Listeners Cannot Fix Misclassified Exceptions

If the entire Step uses `skip(Exception.class)`, the listener fires for system failures too and might try recording reason `UNKNOWN`; that remains a broken policy. First fix the `SkipPolicy`/exception allowlist, then ensure skip reporting is solid.

## 14. Spring Batch 5+: Configuring Job, Step, and Fault Tolerance

Spring Batch 5+ style example:

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class InvoiceImportJobConfiguration {
    @Bean
    Step importInvoiceStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<SourceInvoiceRow> invoiceReader,
            InvoiceRowProcessor processor,
            ItemWriter<InvoiceEntry> writer,
            InvoiceRejectionListener rejections) {

        return new StepBuilder("importInvoiceStep", jobRepository)
            .<SourceInvoiceRow, InvoiceEntry>chunk(
                25, transactionManager)
            .reader(invoiceReader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .skip(InvalidInvoiceRowException.class)
            .skipLimit(10)
            .listener(rejections)
            .build();
    }

    @Bean
    Job invoiceImportJob(
            JobRepository jobRepository, Step importInvoiceStep) {
        return new JobBuilder(
                "invoiceImportJob", jobRepository)
            .start(importInvoiceStep)
            .build();
    }
}
```

**Version note:** `StepBuilder(...).chunk(int, PlatformTransactionManager)` targets Spring Batch 5.x. Across other Spring Batch versions, signatures and modules changed; never copy an old `StepBuilderFactory` config into newer Spring Batch without checking compatibility. This snippet is a skeleton needing project dependencies/configs for `JobRepository`/`JobLauncher`/Spring Batch schemas.

### Exact Meaning of the Configuration

- `retry(TransientDataAccessException.class)`: only errors Spring JDBC classifies as transient are allowlisted; certain other transient or transaction-manager errors use different exception types. Base this on **actual cause classification** and tests.
- `retryLimit(3)`: bounds Spring Batch retry behavior; verify exact attempt counts in your version/config.
- `skip(InvalidInvoiceRowException.class)`: only processor-classified bad data is skippable.
- `skipLimit(10)`: maximum 10 skips counted across the **Step's total skip counts**, not resetting per chunk.
- `listener(rejections)`: audits process skips; if reader parse errors or writer errors are skippable, provide matching listeners and error schema contracts.

**Job scope:** If 12 bad rows appear across one million rows, the Step may become `FAILED` upon exceeding the limit of 10; **previously committed chunks do not automatically roll back** just because the job ultimately fails. This is an intentional consequence of chunk processing that must be clear to data consumers and supported on restart.

### Do Not Add `noRollback` Just for Throughput

Spring Batch lets you configure rollback classification/`noRollback(...)` in certain scenarios, yet getting it wrong can leave partial side effects or inconsistent checkpoints for a failing item. Before using it, prove writers/processors hold zero non-atomic side effects and write integration tests for exact failure cases.

## 15. JUnit + PostgreSQL Testcontainers: Testing Committed Retries, Skips, and Rejections

The first test keeps **real PostgreSQL and real Spring Batch `JobRepository`**, using a controlled fault injector to throw a transient exception before the writer hits the DB. This proves retry wiring without waiting for the database to randomly deadlock.

### Test Setup and Fault Injection

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import javax.sql.DataSource;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBatchTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false",
    "spring.batch.jdbc.initialize-schema=always"
})
@Import(InvoiceBatchPostgresIT.RetryProbeConfig.class)
@Execution(ExecutionMode.SAME_THREAD)
class InvoiceBatchPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("invoice_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class RetryProbeConfig {
        @Bean AtomicBoolean failFirstWriterCall() {
            return new AtomicBoolean(false);
        }

        @Bean AtomicInteger writerCallCount() {
            return new AtomicInteger();
        }

        @Bean
        @Primary
        ItemWriter<InvoiceEntry> instrumentedWriter(
                InvoiceEntryWriter jdbcWriter,
                AtomicBoolean failFirstWriterCall,
                AtomicInteger writerCallCount) {
            return items -> {
                writerCallCount.incrementAndGet();
                if (failFirstWriterCall.compareAndSet(true, false)) {
                    throw new TransientDataAccessResourceException(
                        "Synthetic transient failure before JDBC write");
                }
                jdbcWriter.write(items);
            };
        }
    }

    @Autowired Job invoiceImportJob;
    @Autowired JobLauncherTestUtils jobs;
    @Autowired JdbcTemplate jdbc;
    @Autowired AtomicBoolean failFirstWriterCall;
    @Autowired AtomicInteger writerCallCount;
    final List<String> imports = new ArrayList<>();

    @BeforeEach
    void setup() {
        jobs.setJob(invoiceImportJob);
        failFirstWriterCall.set(false);
        writerCallCount.set(0);
    }

    String freshImportId() {
        String id = "it-" + UUID.randomUUID();
        imports.add(id);
        return id;
    }

    void seed(String importId, String rowKey,
            String account, String amount, String currency) {
        jdbc.update("""
            INSERT INTO staging_invoice_rows
                (import_id, row_key, account_id, amount_text, currency)
            VALUES (?, ?, ?, ?, ?)
            """, importId, rowKey, account, amount, currency);
    }

    long rows(String table, String importId) {
        String sql = switch (table) {
            case "invoice_entries" ->
                "SELECT count(*) FROM invoice_entries WHERE import_id = ?";
            case "import_rejections" ->
                "SELECT count(*) FROM import_rejections WHERE import_id = ?";
            default -> throw new IllegalArgumentException(table);
        };
        return jdbc.queryForObject(sql, Long.class, importId);
    }

    JobExecution launch(String importId) throws Exception {
        return jobs.launchJob(new JobParametersBuilder()
            .addString("importId", importId, true)
            .toJobParameters());
    }

    @Test
    void skipsPermanentValidationErrorsAndPersistsReasons()
            throws Exception {
        String id = freshImportId();
        seed(id, "R-001", "acct-a", "100.00", "VND");
        seed(id, "R-002", "acct-b", "-50", "VND");
        seed(id, "R-003", "acct-c", "230.00", "VND");
        seed(id, "R-004", "acct-d", "999.00", "XXX");

        JobExecution run = launch(id);

        assertThat(run.getStatus()).isEqualTo(BatchStatus.COMPLETED);
        assertThat(rows("invoice_entries", id)).isEqualTo(2);
        assertThat(rows("import_rejections", id)).isEqualTo(2);

        Long badAmount = jdbc.queryForObject("""
            SELECT count(*) FROM import_rejections
             WHERE import_id = ? AND row_key = ?
               AND reason_code = ?
            """, Long.class, id, "R-002", "INVALID_AMOUNT");
        assertThat(badAmount).isEqualTo(1);
        assertThat(run.getStepExecutions()).hasSize(1);
        assertThat(run.getStepExecutions()
            .iterator().next().getProcessSkipCount()).isEqualTo(2);
    }

    @Test
    void transientWriterFailureRetriesWithoutRejectingRow()
            throws Exception {
        String id = freshImportId();
        seed(id, "R-101", "acct-x", "400.00", "VND");
        seed(id, "R-102", "acct-y", "500.00", "VND");
        failFirstWriterCall.set(true);

        JobExecution run = launch(id);

        assertThat(run.getStatus()).isEqualTo(BatchStatus.COMPLETED);
        assertThat(writerCallCount.get()).isGreaterThanOrEqualTo(2);
        assertThat(rows("invoice_entries", id)).isEqualTo(2);
        assertThat(rows("import_rejections", id)).isZero();
    }

    @Test
    void overSkipBudgetFailsStepInsteadOfPretendingSuccess()
            throws Exception {
        String id = freshImportId();
        for (int i = 0; i < 11; i++) {
            seed(id, "BAD-" + String.format("%03d", i),
                "acct", "-1", "VND");
        }

        JobExecution run = launch(id);
        assertThat(run.getStatus()).isEqualTo(BatchStatus.FAILED);
        assertThat(run.getStepExecutions()).hasSize(1);
        // Do not hardcode expectations for committed rejection count
        // in the rolled-back chunk when skip limit is exceeded.
    }

    @AfterEach
    void cleanupOwnedRows() {
        for (String id : imports) {
            jdbc.update(
                "DELETE FROM import_rejections WHERE import_id = ?", id);
            jdbc.update(
                "DELETE FROM invoice_entries WHERE import_id = ?", id);
            jdbc.update(
                "DELETE FROM staging_invoice_rows WHERE import_id = ?", id);
        }
        imports.clear();
    }
}
```

### Prerequisites for Running the Example

This is an **illustrative integration sample**, not compiled or executed in the current repository. It needs Spring Boot compatible with Spring Batch 5+, `spring-batch-test`, Spring Batch JDBC metadata schema, Spring JDBC, PostgreSQL driver, JUnit 5, Testcontainers PostgreSQL, AssertJ, and the classes from Sections 9–14. Migrations creating the three business tables must run before `JobExecution`; `spring.batch.jdbc.initialize-schema=always` only creates **Spring Batch metadata** in test setups and does not create `staging_invoice_rows`/`invoice_entries`/`import_rejections`.

`@SpringBatchTest` supplies helpers like `JobLauncherTestUtils` where compatible with framework versions and `JobLauncher`/`JobRepository` config. `@DirtiesContext(AFTER_CLASS)` prevents caching a Spring context whose datasource points to a stopped PostgreSQL container; it **does not delete** committed rows. If a project defines multiple `Job` beans, `jobs.setJob(invoiceImportJob)` selects the target job.

**Specifically:** the test class uses an `@Primary` writer decorator to inject **a synthetic transient failure**; it proves **Spring Batch retry behavior against real PostgreSQL**, not that PostgreSQL actually deadlocked or dropped a connection. To test DB error translation, create real `SQLSTATE`/lock/connection failure scenarios or use Testcontainers Toxiproxy.

### Valid Conclusions

| Evidence | Valid Conclusion |
|---|---|
| Job `COMPLETED`, DB 2 invoice rows, 2 rejection rows | Valid rows committed, policy-invalid rows recorded rejections |
| `processSkipCount=2` | Spring Batch Step recognized two process skips |
| Writer threw transient before write, re-invoked and DB accurate | Retry configuration recovered in this test |
| 11 invalid rows made Job `FAILED` | Skip budget is not treated as "unlimited skip" |
| `@Transactional` service/Step committed DB rows | Only if the test queries committed rows via JDBC outside the job transaction |
| Did not run HTTP/Kafka | Cannot claim external providers or consumers retry/skip properly |

Never define a "retry succeeded" test solely by an exception being caught. Inspect **actual attempts, Job/Step status, DB rows, and rejection counts** together. A "success" produced by swallowing errors will be caught by missing rows or inconsistent state.

## 16. Skip Limit Is a Total Limit: Read, Process, and Write

Spring Batch tracks counters like `readCount`, `writeCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `rollbackCount`, and `filterCount`. Depending on Step and reader/writer behavior, counts may differ from physical callback calls due to retries/rollbacks.

**Example:** `skipLimit(10)` does not mean each 25-row chunk can skip 10. If a Step sees 6 process skips, 3 read skips, and 1 write skip, total skips reached 10. The next skippable error can fail the Step per policy/version. Observe all three skip counters, not just `processSkipCount`.

### Skip Differs from Filter

`ItemProcessor.process(...)` can **return `null`** to filter an item out before the writer. Spring Batch counts that as a **filtered item**, not an error/skip; `SkipListener` is not invoked for normal filters. Using `return null` to "skip" negative amounts without recording rejections lets the Step finish `COMPLETED` with `filterCount>0` yet **no error trace**.

Rule:

- Valid filter: exclude a record **by business scope**, e.g., confirmed out-of-scope row, with separate reporting if needed.
- Error skip: allowlisted exception with reason/identity, incrementing skip count and persisting rejection.
- Fail: data or infrastructure must not be lost; requires intervention or restart.

### Read Skips Are Harder Than Process Skips

Readers can fail **before constructing an object**, e.g., a CSV parser failing to parse a line. `SkipListener.onSkipInRead(Throwable)` receives only the exception, not a parsed `SourceInvoiceRow`. To retain raw lines, safely record source ID/line number/offset and ensure restarts do not misalign on subsequent records; never assign a fabricated row key to an identity-less exception.

### Write Skips May Invoke the Writer Multiple Times

When an item in a chunk causes a skippable writer error, Spring Batch may roll back the chunk and retry items/subsets to pinpoint the bad record. With writers calling external APIs, that is especially dangerous because **each write** can trigger side effects. With pure transactional DB writers, rollback + unique constraints/idempotency limit risk; still verify with real tests.

## 17. Classify Exceptions by **Phase**, Not Only by Class

In a staged pipeline, the exact same `IOException` can appear when the reader fetches S3, the writer exports CSV reports, or an HTTP client fetches reconciliation info. They **do not necessarily** share one policy.

| Phase | Exception or Signal | Sensible Policy | What to Avoid |
|---|---|---|---|
| Read file header/schema | Missing required header | Fail entire import | Skipping row-by-row when schema shifted |
| Read single malformed line | `FlatFileParseException` with line number | Controlled skip if policy allows | Losing record boundaries, unlimited skip |
| Process validation | `InvalidInvoiceRowException` | Audited skip/quarantine | Retrying immutable bad input |
| Process reference lookup | Account API 503 | Bounded retry or fail job | Marking account invalid while lookup is down |
| Writer JDBC deadlock | `DeadlockLoserDataAccessException`/transient family per version | Roll back transaction then retry | Skipping item and losing business record |
| Writer unique collision | PostgreSQL unique constraint | Evaluate idempotency/payload | Skipping all `SQLIntegrity` errors |
| Writer storage disk full | `IOException`/device error | Fail/stop and alert | Retrying endlessly without fixing disk |
| Notification HTTP 400 | Bad request payload | Quarantine/fail per contract | Retrying 10 times identically |
| Notification HTTP 429 | Rate limit | Honor `Retry-After`/budget | Simultaneous retry stampedes |
| `JobRepository` metadata error | DB metadata failed to commit | Fail execution | Application forcing job `COMPLETED` |

If logic requires more than `skip(Class)`/`retry(Class)`, configure `SkipPolicy`/`RetryPolicy` by cause/phase with **unit decision tests**, followed by integration tests proving the config is wired into the Step. Never match generic exception names to swallow failures across every layer.

## 18. Policies Based on Bad-Record Count **and Ratio**

`skipLimit(10)` caps raw error count, while million-row imports often need a maximum **error ratio**, or both:

```text
Absolute skip budget: <= 100 rows
Percentage budget: <= 0.5% of all rows examined
Critical tenant/customer/account: zero skips allowed
Validation errors must be categorized and audited
Job is publishable only if both budgets and review gates pass
```

These are **illustrative policies**, not defaults. One error in 100 rows is 1%, while 20 errors in 100,000 rows is 0.02%. Evaluating ratio too early after reading 10 rows can abort prematurely on a tiny denominator; policy must define when to evaluate, e.g., after a minimum sample, at job end, or over a rolling window.

### Where to Place Gates?

- **Pre-job:** verify schema/input metadata, tenant, expected totals if provided.
- **In-step:** skip by allowlist and absolute limit to halt floods of corrupted data.
- **Post-step before publish:** compare `read/write/skip/filter` counts against expected rows, rejection ratio, business entry counts, and invariants.
- **Post-job:** produce a report with `NEEDS_REVIEW`/`ACCEPTED` status; do not emit downstream `ImportCompleted` solely from `BatchStatus.COMPLETED` when quality gates fail.

If a job already committed chunks and is then rejected by a quality gate, keep it in an **unpublished** state with a logical rollback/compensation workflow if the domain requires "nothing visible until approved". Changing `Job` `ExitStatus` does not automatically roll back committed chunks.

## 19. JobParameters and JobInstance: "Retrying a Job" Does Not Mean Creating a New Job

In Spring Batch, a **JobInstance** is identified by job name and **identifying `JobParameters`**. Each execution belongs to a `JobExecution`; a failed `JobInstance` can restart per policy, whereas a `COMPLETED` instance normally **cannot re-run** with the same identifying parameters.

```mermaid
flowchart TB
    J["Job: invoiceImportJob"]
    J --> I["JobInstance(importId=2026-12-11)"]
    I --> E1["Execution #1: FAILED, 25 rows committed"]
    I --> E2["Execution #2: restart -> COMPLETED"]
    J --> I2["JobInstance(importId=2026-12-12)"]
    I2 --> E3["Execution #3: new import"]
```

| Action | Parameters | Expected Outcome |
|---|---|---|
| First run of 12/11 import | `importId=D11` identifying | Creates `JobInstance` D11 |
| Restart same import after `FAILED` | **Same `importId=D11`** | New execution in same instance, uses checkpoint |
| Relaunch already `COMPLETED` D11 | **Same identifying params** | Rejected/does not re-run as a fresh job |
| Run 12/12 | `importId=D12` | New `JobInstance` |
| Intentional replay of fixed D11 | `importId=D11, revision=2` identifying per clear policy | New `JobInstance`, intentional business dedup/rebuild |
| Adding fresh `run.id` timestamp on every cron tick | Every tick creates a new instance | **Dangerous** if re-running same input without idempotency |

If a scheduler adds the current timestamp as an identifying parameter to "dodge `JobInstanceAlreadyCompleteException`", it can reprocess the entire file/staging dataset repeatedly. Do that only when business rules **demand a fresh run** and idempotency keys/side effects tolerate replay.

### Checkpoint Metadata Must Match Input

Reader `saveState(true)` relies on `ExecutionContext` and read order. On restart, staging data for the same `importId` must stay stable: do not edit `row_key`/sort order or delete early rows before restarting. For S3/CSV object inputs, use **immutable object keys/versions/ETags** and verify unchanged sources rather than pointing to paths overwritten by others.

### Rerunning Must Not Blindly Wipe Prior Results

Because chunk processing might commit 25,000 rows before the Step becomes `FAILED`, restarts must continue or rely on idempotency to rewrite safely. A "cleanup" truncating `invoice_entries` before each run can break data already read by other services and corrupt `JobRepository` checkpoints. Ownership by `importId` and publish statuses separate draft/staging data from accepted data.

## 20. Integration Test Restart After One Chunk Committed

To prove restarts, you need a fault injector that **lasts long enough for the Job to FAIL**, then clear the fault and relaunch with the **same identifying `JobParameters`**. An error occurring once and recovering inside the same execution is a **retry test**, not a restart test.

### Failing Only When Writer Hits Chunk Containing R-026

In a **separate** test class, replace Section 15's `RetryProbeConfig` with the decorator below (never register two `@Primary ItemWriter`s together):

```java
@TestConfiguration(proxyBeanMethods = false)
static class OutageProbeConfig {
    @Bean AtomicBoolean storageOutage() {
        return new AtomicBoolean(false);
    }

    @Bean
    @Primary
    ItemWriter<InvoiceEntry> instrumentedWriter(
            InvoiceEntryWriter delegate,
            AtomicBoolean storageOutage) {
        return chunk -> {
            boolean secondChunk = chunk.getItems().stream()
                .anyMatch(item ->
                    "R-026".equals(item.rowKey()));
            if (secondChunk && storageOutage.get()) {
                throw new TransientDataAccessResourceException(
                    "Synthetic downstream outage on second chunk");
            }
            delegate.write(chunk);
        };
    }
}
```

Test:

```java
@Test
void failedSecondChunkRestartsWithoutDuplicatingFirst()
        throws Exception {
    String id = freshImportId();
    for (int i = 1; i <= 26; i++) {
        String key = "R-" + String.format("%03d", i);
        seed(id, key, "acct-a", "100.00", "VND");
    }
    storageOutage.set(true);

    JobExecution first = launch(id);
    assertThat(first.getStatus()).isEqualTo(BatchStatus.FAILED);
    assertThat(rows("invoice_entries", id)).isEqualTo(25);

    storageOutage.set(false);
    JobExecution restart = launch(id); // SAME identifying importId.
    assertThat(restart.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);
    assertThat(rows("invoice_entries", id)).isEqualTo(26);
    assertThat(rows("import_rejections", id)).isZero();

    Long distinct = jdbc.queryForObject("""
        SELECT count(DISTINCT row_key)
          FROM invoice_entries
         WHERE import_id = ?
        """, Long.class, id);
    assertThat(distinct).isEqualTo(26);
}
```

**This is an extension snippet inside a test class sharing Section 15 helpers**, plus `@Import(OutageProbeConfig.class)` and `@Autowired AtomicBoolean storageOutage`. It is not a standalone complete Java class. `chunkSize=25` and `ORDER BY row_key` place the fault target in chunk 2. With real `JobRepository` and business DB transaction managers/configs, chunk 1 commits, chunk 2 rolls back, and restart finishes cleanly.

### What to Observe to Avoid False Conclusions

1. First execution **`FAILED`**; it wasn't that the scheduler failed to run.
2. After first execution, **25** business rows committed, R-026 absent.
3. Second execution belongs to the **same `JobInstance`** with identifying `importId`, not a new instance.
4. After restart, **26 unique rows** exist without duplicates or omissions.
5. Reader state and input snapshot stay stable; writer idempotency does not hide mismatched data as a valid duplicate.

If `JobRepository` metadata and the business DB live on **two datasources** with separate transaction managers, never assume checkpoint metadata commits atomically with business rows. Design appropriate restart/idempotency and separately test **crashes between the two commits**. This example highlights a unified PostgreSQL datasource and Spring Batch transaction setup.

### Restart After Process Kill Differs from In-Process Retry

The test above does not kill the JVM; it simulates a **failed execution with durable metadata** and calls `JobLauncher` again. To verify real crash/restart:

- Run the worker in a separate process/container sharing a persistent PostgreSQL DB.
- Commit a checkpoint/chunk and emit a post-commit signal.
- Kill the process and start a new process with the **same job name/`JobParameters`**.
- Assert `JobRepository` allows recovery per policy; crashed executions left in `STARTED` may need recovery/marking before launch.
- Assert zero duplicate/missing data without restarting by deleting metadata.

**Never use `@DirtiesContext` to simulate a process crash** if the test merely rebuilds beans without a live mid-run execution state or real offset/checkpoint.

## 21. `@Scheduled`: Trigger Policy Differs from Item-Handling Policy

Spring `@Scheduled` fits relatively simple single-instance scheduling. It **does not provide distributed locking, durable fire history, or exactly-once launches** when deployed across multiple replicas.

Example combining `Clock` to determine business date:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InvoiceImportScheduler {
    private final JobLauncher launcher;
    private final Job invoiceImportJob;
    private final Clock clock;

    public InvoiceImportScheduler(
            JobLauncher launcher, Job invoiceImportJob, Clock clock) {
        this.launcher = launcher;
        this.invoiceImportJob = invoiceImportJob;
        this.clock = clock;
    }

    @Scheduled(
        cron = "${jobs.invoice.cron}",
        zone = "${jobs.invoice.zone:UTC}")
    public void trigger() throws Exception {
        LocalDate targetDate = LocalDate
            .now(clock.withZone(ZoneId.of("UTC")))
            .minusDays(1);
        String importId = "daily-" + targetDate;

        JobParameters params = new JobParametersBuilder()
            .addString("importId", importId, true)
            .toJobParameters();
        launcher.run(invoiceImportJob, params);
    }
}
```

This code **only illustrates launching**: it needs a `Clock` bean and `@EnableScheduling` in the right config; `JobLauncher.run` can throw exceptions for completed `JobInstance`, running `JobExecution`, or non-restartable jobs. Production schedulers must **classify those cases**, emit alerts/metrics, and never blindly retry an already-running job. When time zones/business dates matter, use `Clock` with a consistent zone and test day rollovers/DST.

### Schedulers Do Not Automatically Pick Up "Yesterday" After Delays

If day D's job suffers a two-day outage and the scheduler always computes `today - 1`, upon recovery it can **skip D**, running only the latest date. Maintain a durable backlog/import manifest or catch-up mechanism checking unfinished dates/`importId`s instead of deriving state purely from the current cron tick.

### Multi-Instance: Preventing Two Pods from Launching the Same Import

Two `@Scheduled` instances can emit the same `importId`. Spring Batch `JobRepository` coordinates `JobInstance`/`JobExecution` when metadata DB is configured properly, yet **never rely solely on `findRunningExecutions` followed by launch** due to races across pods. When requiring a single active run per business dataset:

- Rely on verified `JobRepository` unique constraints/launch semantics, or a **distributed lock/lease** (Quartz clustered store, DB advisory/lease table, scheduler orchestrator) per topology.
- Use **stable identifying parameters** and business unique keys even if locks lapse.
- If using leases, apply expiry/heartbeats/fencing so stale workers stop committing after a new worker claims the lease.
- Test two concurrent scheduler instances, not just two threads inside one singleton.

### `fixedRate`, `fixedDelay`, Cron: Different Expectations

- `fixedDelay` measures delay after the previous execution completes per scheduler semantics.
- `fixedRate` sets a fixed cadence, potentially building backlog or overlapping under slow runs or multi-threaded pools; does not prevent cross-pod overlap by default.
- Cron follows calendar/time zones, facing DST, missed triggers, and multi-node duplicate launches.

**Do not merge "scheduler doesn't double-fire" with "writer tolerates reruns"**: both need dedicated tests. Even with solid scheduler locks, networks/restarts can still reprocess items/chunks.

## 22. When Retries Must Wait Hours: Durable Pending Tasks Instead of Holding Transactions

An item waiting 2 hours for an external provider to recover does not fit long chunk transactions or repeated `Thread.sleep` backoffs. Design a **durable task queue** in PostgreSQL or a broker:

```sql
CREATE TABLE background_work_items (
    id UUID PRIMARY KEY,
    business_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING','IN_PROGRESS','COMPLETED','FAILED','QUARANTINED'
        )),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    error_code TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_work_ready
    ON background_work_items(status, next_attempt_at);
```

Workers claim due rows using **row locks**/`FOR UPDATE SKIP LOCKED` or atomic claim/lease logic; process each item in a short transaction, increment attempts and `next_attempt_at` on transient failure, or move to `QUARANTINED` on permanent failure. Errors surface to owners with a re-drive policy.

### Be Careful with Leases/Fencing

If worker A holds a 30-second lease yet calls a slow provider for 40 seconds, worker B may reclaim the item upon expiry. Both A and B can run concurrently. A DB unique `business_key` and idempotency tokens/provider support help; to stop stale A from committing, enforce fencing tokens/optimistic versions on durable transitions. Never treat `lease_until` alone as a "single-worker" guarantee in a world of pauses and network partitions.

### Retrying Scheduled Tasks Is Not Spring Batch Skip

With an `@Scheduled` worker polling `background_work_items`, the application owns `attempts`/`status`/`next_attempt_at`. There is no built-in `skipLimit` or `SkipListener`. If using Spring Batch for this, map policy/metadata appropriately; never write a `catch(Exception)` and call it "skip".

## 23. Error Store: Rejections Must Be Investigable and Re-Drivable

An `import_rejections` table with just `reason_message` is rarely enough for long-term operations. For re-drive, auditing, and data ownership, store fields such as:

| Field | Purpose | Notes |
|---|---|---|
| `import_id`/`source_id` | Which import produced the error | Use immutable source versions |
| `row_key`/`line_number` | Identifies original item | Do not generate random keys on retry |
| `reason_code` | Stable classification | Do not make exception class names a business contract |
| `message_sanitized` | Guides remediation | Free of PII/secrets/raw tokens |
| `schema_version` | Interprets original structure | Vital when replaying after deployments |
| `payload_reference`/`digest` | Controlled source reference | Encryption/ACL/retention per policy |
| `rejected_at` | Time of terminal rejection | Separate from attempt timestamps |
| `job_execution_id` | Links to Spring Batch metadata | Never use as business dedup key |
| `retry_count`/`last_error_code` | Analyzes transient attempts | May live in a separate attempt table |
| `owner`/`resolution_status` | Who owns the fix | `OPEN`/`RESOLVED`/`REDRIVEN`/`SUPPRESSED` |
| `replay_revision` | Rerun attempt after fix | Avoid deleting old audit trails |

### Distinguishing Attempt Logs from Terminal Rejections

```text
row R-003:
  attempt #1: DB deadlock (transient)
  attempt #2: success
  terminal rejection? NO

row R-002:
  attempt #1: INVALID_AMOUNT
  allowed process skip
  terminal rejection? YES, reason INVALID_AMOUNT

row R-004:
  attempt #1: unexpected NullPointerException in writer
  Step FAILED
  terminal rejection? NO (incident; do not tag as bad data)
```

Inserting into `import_rejections` on every exception even when the writer later retries and succeeds mislabels good records as "rejected". Terminal status must reflect the **final skip decision**, not every intermediate callback failure.

### Re-Drive Requires Authorization and Audit

When an operator fixes R-002's input, do not silently delete `import_rejections` and mark the old job `COMPLETED`. Create a **revision/new import ID** with clear source and approver, idempotency key/version, new outcome report, and preserved original audit (per retention). Where prior runs emitted side effects, verify already-completed items so Kafka/emails/payments are not erroneously re-sent.

## 24. HTTP, Kafka, S3, and Side Effects That Do Not Roll Back with Chunks

In the main example, the writer writes only to PostgreSQL, so transactions protect entries and rejections. In real systems, a job may:

- Call HTTP to verify an account or submit a financial command.
- Read a file from S3 and write metadata.
- Publish `InvoiceImported` to Kafka.
- Email import results to users.

Those actions generally **do not participate in the PostgreSQL transaction**.

```mermaid
sequenceDiagram
    participant B as Spring Batch chunk
    participant DB as PostgreSQL
    participant K as Kafka
    participant P as HTTP payment provider
    B->>DB: BEGIN TX
    B->>DB: INSERT invoice R-001
    B->>K: Publish InvoiceImported R-001
    K-->>B: Ack record
    B->>P: POST /charge R-001
    P-->>B: Effect completed, response lost
    B->>DB: INSERT R-002 -> SQL error
    B->>DB: ROLLBACK TX
    Note over K,P: Kafka record/remote charge may still exist
    B->>DB: Retry transaction
    Note over B,P: Side effects risk duplication
```

### Alternative Design: Outbox or Durable Work Intent

Inside one DB transaction:

```sql
BEGIN;

INSERT INTO invoice_entries (...)
VALUES (...)
ON CONFLICT (import_id, row_key) DO NOTHING;

INSERT INTO invoice_outbox (
    event_id, aggregate_key, event_type, payload, published
) VALUES (..., ..., 'InvoiceImported', ..., false)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
```

This is an **illustrative SQL pattern**, not a directly runnable migration due to `...`. The crux is business row + outbox sharing the same PostgreSQL transaction; an outbox publisher sends to Kafka **post-commit** and can retry. Downstream consumers must be idempotent or use inboxes/business uniqueness because publishers can resend after Kafka ack before marking the outbox.

### HTTP POST with Unknown Outcome

If a provider commits a payment and TCP resets before returning the response, a retry can create a second payment. Never treat `IOException` as "the provider did nothing". When retrying is required, preserve the **exact same idempotency key**, durable operation state, and provider reconciliation/query APIs if offered. If the provider lacks support, choose an explicit business trade-off/manual investigation rather than claiming exactly-once.

### S3 Uploads

Writing an object successfully and then rolling back the DB chunk leaves an orphaned object. With S3 multipart uploads, aborted runs can leave unfinished parts. Design `PENDING`/`READY`/`FAILED` states or cleanup intents, and test storage-complete-before-DB-failure separately; never expect `@Transactional` to "roll back S3".

### Kafka Consumer Error Handling Differs from Spring Batch Skip

`@KafkaListener` uses Spring Kafka's `DefaultErrorHandler`/retry/DLT semantics; it **does not use Spring Batch's `skipLimit`** unless running inside a Step. When a scheduled batch reads from Kafka, define who owns offsets/acks and who writes checkpoints; never naively call `reader.next()` and ack before DB commit.

## 25. Scheduled Tasks Outside Spring Batch: Exceptions Need Durable State

Sometimes a small job uses `@Scheduled` to poll work items due at `next_attempt_at` without `JobRepository` or skip listeners. A safer structure:

```java
@Scheduled(fixedDelayString = "${jobs.work-poller.delay-ms}")
public void poll() {
    // Bounded claim, e.g., 20 due PENDING items.
    // Each item is processed in a separate transactional service bean.
    for (WorkItem item : workQueue.claimReadyItems(20)) {
        try {
            worker.processOne(item.id());
        } catch (RetryableWorkException e) {
            workQueue.scheduleRetry(
                item.id(), sanitizedCode(e));
        } catch (PermanentWorkException e) {
            workQueue.quarantine(
                item.id(), sanitizedCode(e));
        }
        // Unclassified programming/infra errors propagate
        // or transition to job-wide FAILED/incident per contract.
    }
}
```

This is **Java pseudocode inside a class with hypothetical dependencies**, not a built-in Spring API. `claimReadyItems` needs real leases/row locking; `scheduleRetry` must durably update attempt count and retry timestamp; `quarantine` needs terminal reasons/audits. If worker execution and status updates sit in separate transactions, tests must cover crash and reprocessing windows.

### Avoiding `@Transactional` Self-Invocation Bugs

If `poll()` calls `this.processOne(...)` on the same class, `@Transactional` on `processOne` may not be applied by Spring AOP due to bypassing the proxy. Move `processOne` to a separate Spring bean or use programmatic transaction management intentionally. Test rollback with real PostgreSQL rather than trusting annotation presence.

### Scheduled Errors Are Not HTTP Errors

An exception thrown from `@Scheduled` has no HTTP client waiting to receive a 500. Depending on scheduler/error handler, the error may be logged and the schedule continue, or that specific task halt. For monitoring/orchestration, maintain metrics/alerts/status stores and test post-exception behavior; never rely on console logs as proof of handling or retries.

### `@Async` Does Not Guarantee Delivery

`@Async` only submits tasks to an in-process executor (unless paired with a durable store). If the JVM dies before completion, queued work can vanish; `void @Async` exceptions need dedicated handlers. For work that must not be lost, use durable queues/outbox/`JobRepository` instead of an in-memory `Executor` alone. Retries inside `@Async` also require idempotency and bounded pools.

## 26. Transaction Propagation and Error Store: The Decisive Test

Suppose the listener persists rejections in `REQUIRES_NEW`:

```text
chunk TX-A: BEGIN
  processor row R-002 -> InvalidInvoiceRowException
  skip listener starts TX-B (REQUIRES_NEW)
  TX-B: INSERT rejection R-002
  TX-B: COMMIT
  chunk TX-A: later FAIL/ROLLBACK due to another item
result:
  rejection may be recorded, yet original chunk did not commit
```

Under those semantics, the rejection table records an **attempt** or provisional decision, not a terminal skip inside a committed chunk. Reports treating it as "permanently rejected" can be wrong. For an error store in the same datasource, prefer persisting **within the transaction tied to the terminal skip decision**, or design a state machine distinguishing provisional from final.

### Rollback Tests Must Cross-Check Multiple Tables

Fault scenario:

1. Reader returns valid R-001, invalid R-002, valid R-003.
2. Processor skips R-002; listener is expected to record rejection.
3. Writer receives an injected non-retryable SQL failure, rolling back the chunk.
4. From a separate JDBC connection, inspect whether chunk business rows and rejection rows committed.
5. Restart job; verify R-001/R-003 and R-002's rejection process cleanly without duplicates.

Even when the listener shares the transaction, if callbacks run around commit boundaries, exact order depends on the fault-tolerant step implementation. **Inspect the DB post-failure** rather than inferring from a `"onSkipInProcess called"` log that the rejection committed.

### Why Not One Transaction for the Whole Import?

Chunk size 25 means a 100,000-row Step spans many transaction commits. If chunk 300 fails, earlier chunks already committed; Job `FAILED` does not roll back committed chunks. To achieve "publish data only if the whole file passes", use staging/import versions + `DRAFT`/`ACCEPTED` statuses or atomic publish pointers once quality gates pass, rather than holding a 100,000-row transaction or long HTTP calls open.

## 27. Testing Real PostgreSQL Failures Instead of Only Fake Exceptions

A fault injector before the writer is useful for testing retry wiring, yet does not prove:

- PostgreSQL `SQLSTATE` errors translate via Spring JDBC into the expected `TransientDataAccessException` subclass.
- A transaction rolled back cleanly after deadlock and opened a fresh one.
- Connection pools recover from TCP resets.
- `JobRepository` metadata and business transactions stay consistent when the DB flakes.

### Real Deadlock/Serialization Conflicts

A scenario with two transactions updating two rows in opposite order:

```sql
-- T1
BEGIN;
UPDATE counters SET value = value + 1 WHERE id = 1;
-- wait while T2 holds id=2
UPDATE counters SET value = value + 1 WHERE id = 2;

-- T2 (concurrent, reverse order)
BEGIN;
UPDATE counters SET value = value + 1 WHERE id = 2;
-- wait while T1 holds id=1
UPDATE counters SET value = value + 1 WHERE id = 1;
```

This **illustrates deadlock formation**, not a script to run sequentially. To test deterministically, use two independent connections and a barrier synchronizing after the first statement; PostgreSQL chooses one transaction as the deadlock victim. The aborted transaction must roll back and then retry **in a new transaction**. Assert final counters against committed transaction counts, not just exception types.

### Network Faults via Toxiproxy/Testcontainers

You can place a proxy between the app datasource and PostgreSQL to inject connection refused, latency, or resets per test scenario. Ensure:

1. App/`JobRepository` **actually connects via the proxy**, not the direct mapped JDBC URL.
2. Wait until the Step actually starts processing before injecting the fault; do not break DB startup from the beginning if testing mid-chunk failure.
3. Capture status/exception cause chains, rolled-back/committed rows, and pool recovery metrics.
4. Remove the fault in `finally` so other tests do not hit a broken proxy.
5. Restart with identical identifying parameters once connectivity recovers.

Not every network fault surfaces as `TransientDataAccessException` or gets retried as expected by Spring Batch; drivers/pools/transaction managers may wrap different exceptions. **Inspect real exceptions**, classify them explicitly, and add tested allowlist entries.

### When to Use Test Harnesses vs. Real DB Faults?

For the policy "retry twice then succeed", a pre-writer fault injector is fast and deterministic. For the claim "PostgreSQL deadlock rolls back cleanly and Spring opens a fresh transaction", real PostgreSQL and concurrent transactions are required. For "restarts after process kill", separate worker processes/containers with durable DB metadata are required. The layers complement rather than replace one another.

## 28. Test Matrix: Which Policy Needs Evidence at Which Layer?

A strong integration suite goes beyond happy paths, specifying **the layer enforcing each policy, fault conditions, and durable-state oracles**.

| ID | Scenario | Fault/Input | Mandatory Oracle |
|---|---|---|---|
| `BATCH-01` | Valid rows | 5 valid rows | Job `COMPLETED`, 5 entries, 0 rejections |
| `BATCH-02` | Validation error | Negative amount | Process skip=1, rejection has reason, no bad entry |
| `BATCH-03` | Invalid currency | Unsupported currency | No useless retries, rejection saved for right row |
| `BATCH-04` | Transient writer | Inject one fault pre-JDBC | Writer re-invoked, eventually 1 effect/row |
| `BATCH-05` | Retries exhausted | Persistent transient error | Step/Job `FAILED`, not auto-skipped |
| `BATCH-06` | Exceeds `skipLimit` | 11 invalid with limit 10 | Job `FAILED`, no false `COMPLETED` |
| `BATCH-07` | Malformed read | CSV parse fail with line number | Read skip + audit if policy allows |
| `BATCH-08` | Reader infra failure | DB cursor connection drop | Job `FAILED`/restart per config, not bad-row skip |
| `BATCH-09` | Writer unique duplicate same payload | Chunk/attempt rerun | Business row count unchanged |
| `BATCH-10` | Duplicate key, different payload | Same import/row key, new amount | Alert/invariant, not silent no-op |
| `BATCH-11` | Reader/processor repeat | Chunk rolls back post-process | No duplicate external side effects |
| `BATCH-12` | Skip listener failure | Rejection insert fails | Job must not finish missing audit |
| `BATCH-13` | Chunk rolls back after skip callback | Inject writer DB failure | No false terminal rejection or clear reconciliation |
| `BATCH-14` | Process vs. filter | Processor returns `null` | `FilterCount` differs from `SkipCount`, separate report |
| `BATCH-15` | Checkpoint restart | Fail chunk 2, chunk 1 committed | Restart same params without duplicating first 25 rows |
| `BATCH-16` | Rerun completed instance | Same identifying parameters | Does not re-run as new `JobInstance` |
| `BATCH-17` | Overlapping cron ticks | Two launches same business date | At-most-one active execution per lock/`JobRepository` policy |
| `BATCH-18` | Missing day after outage | Scheduler missed day D | Backlog catch-up launches D cleanly |
| `BATCH-19` | Quarantine re-drive | Fix R-002 under new revision | Old audit intact, only valid effect created |
| `BATCH-20` | Payment response lost | Provider commits yet TCP resets | Idempotency key/reconciliation, no double charge |
| `BATCH-21` | Kafka publish after DB | Producer acks then publisher crashes | Outbox retry + consumer dedup |
| `BATCH-22` | S3 write succeeds, DB rolls back | Storage object remains | Orphan cleanup/compensation |
| `BATCH-23` | Real DB deadlock | Two transactions wait circularly | Victim rolls back, new tx retries, final state right |
| `BATCH-24` | DB network reset | Toxiproxy fault mid-Step | Fails/retries per real classification, pool recovers |
| `BATCH-25` | Ratio-based error budget | 1% error against 0.5% threshold | Publish gate rejects/`NEEDS_REVIEW` |
| `BATCH-26` | Malformed DLT/source | Record missing key/schema version | Safely quarantined; never marked processed |
| `BATCH-27` | Multi-instance scheduled work | Two pods claim same work | DB lease/fencing/idempotency keeps one logical effect |
| `BATCH-28` | Worker crashes between durable claim and success | Worker restarts | Reclaims after lease, no lost items |
| `BATCH-29` | Sensitive rejection | Payload carries customer data | Logs/DLT leak no PII; proper ACL/retention |
| `BATCH-30` | Suite parallelism | N tests/containers in one environment | Unique IDs, isolated `JobRepository`/DB, non-flaky |

### Oracles Commonly Overlooked

| Layer | Observable Data | False Positive If Omitted |
|---|---|---|
| Spring Batch metadata | `JobExecution.status`, `StepExecution.status`, `ExitStatus`, skip/retry/rollback counters | Relying only on `"finished"` logs |
| Business PostgreSQL | Committed rows, keys/values/tenants, distinct business operations | Job `COMPLETED` while writer was mocked |
| Rejection store | Reason code, source ID, terminal rejection count | `SkipCount` increased yet error records lost |
| Fault injector | Attempt counts and fault sequence | Unsure retries actually fired |
| Restart | Same `JobInstance` + new Execution, checkpoint | Actually ran a fresh job via timestamp |
| External API | Request IDs, provider-side outcomes | Mockito verify only proves method was called |
| Scheduler | Scheduled trigger time + claim/execution state | One instance passes while two pods double-run |
| CI | JUnit cases executed, elapsed, container readiness | Green build with 0 executed tests |

### Do Not Infer "Skip Worked" Solely from Rejection Writes

A rejection row can be written on one attempt before the processing transaction rolls back. Correlate **skip counts, commit/transaction state, and reasons**. Conversely, a job can complete without rejections because the processor returned `null` to filter items. Evaluate metrics at the right layer before drawing conclusions.

## 29. CI Isolation: Separating Time, Data, Job Metadata, and Background Threads

### Flakiness Sources and Fixes

| Issue | Cause | How to Make Tests Reliable |
|---|---|---|
| Job auto-runs before seeding | Spring Boot launches Batch Jobs at context startup | `spring.batch.job.enabled=false` then launch explicitly |
| Tests wait for real cron | Time zones/wall clock/OS scheduling | Call `trigger()` with injected `Clock` or dedicated test scheduler |
| "Rerun" blocked as `COMPLETED` | Colliding identifying params | Unique `importId` for new tests; preserve exact ID when testing restarts |
| Subsequent test hits duplicate rows | Cleanup missed committed chunks | Delete by `importId`/namespace; never truncate whole DB |
| PostgreSQL container stops while context cached | Class/static Testcontainers lifecycle | Align container/context lifecycles or use `@DirtiesContext` |
| Flaky skip listener | Different datasource or transaction timing | Assert DB commits, not bare callback logs |
| Retry count shifts | Chunk rollback/writer re-invocation specifics | Assert bounded attempts/side effects rather than uncontracted exact counts |
| "Transient" differs from reality | Mock throws different exception type than JDBC translation | Dedicated `SQLSTATE`/DB/Toxiproxy tests |
| Datasource pool exhausted | Concurrent jobs/long transactions | Bound pools/workers/chunks, monitor pending/leased |
| Scheduled job double-runs across pods | `@Scheduled` is a local trigger | Shared locks/leases/`JobRepository` uniqueness, race tests |
| Error store leaks PII | Raw exception/payload logging | Sanitization, encryption/ACL/retention |
| DLT topic/message stolen | Shared groups/offsets/topics across suites | Dynamic topics/groups/keys, broker Testcontainers |
| `@Transactional` test auto-rolls back | JUnit context masks real committed state | Omit test-managed TXs in commit/restart scenarios |
| Step restart input changed | Staging/CSV mutated or reordered | Immutable `importId` snapshots + deterministic ordering |
| Context config version drift | Batch 4/5/6 API differences | Pin dependencies and test against actual target runtime |

### Sample Spring Boot Configuration for Integration Tests

```properties
spring.batch.job.enabled=false
spring.batch.jdbc.initialize-schema=always
spring.datasource.hikari.maximum-pool-size=12
logging.level.org.springframework.batch=INFO
```

**Conditions:** `initialize-schema=always` fits **dedicated test databases only**; production must manage Spring Batch metadata schemas via controlled migrations/configs so runtime tables are never unintentionally reset. Readers of this guide **do not** run project builds or alter configs blindly; treat this purely as reference for integration.

### Clock Can Be Injected; Cron Should Never Be the Oracle of Business Logic

```java
@TestConfiguration
class TestClockConfiguration {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T02:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

When testing scheduler business dates, `Clock.fixed` tests `targetDate=2026-12-11` without waiting until 02:00. Yet it **does not prove the cron scheduler fires at the right time across clusters or DST**. To verify real triggers, use scheduler integration tests or controllable clock/trigger abstractions independent of CI wall-clock time.

### Prefer Deterministic Inputs and Clear Failure Feedback

Generate test rows under a random `importId` with **fixed `row_key`s per scenario**. When injecting writer failures, use `AtomicBoolean`/`AtomicInteger` to fail deterministically on target attempts instead of "one in 100 DB calls might time out". Use synchronous `JobLauncher` when asserting terminal `JobExecution` directly; if using an async launcher, await `JobRepository` terminal status with Awaitility and a timeout instead of asserting right after `launch`.

### Protect CI from Retry Storms

A test hitting a simulated 503 provider error might unintentionally retry across multiple layers with multi-minute backoffs, hanging the build worker. In test profiles, configure small retry delays/attempt counts while **preserving error classification logic**, using virtual/test clocks where applicable, overall test timeouts, and proper client teardown. Never make tests pass by removing timeouts or skip limits that are themselves requirements under test.

### Operational Metrics to Measure

| Metric/Trace | Meaning | Cardinality/PII |
|---|---|---|
| `batch_job_runs_total{job,status}` | Rate of completed/failed/stopped runs | Never use random `importId` as a label |
| `batch_step_skip_total{phase,reason}` | Read/process/write skips by type | Stable reason codes, no raw messages |
| `batch_retry_attempts_total{operation,errorClass}` | Retries by layer and cause | Avoid putting `rowKey` in metric labels |
| `batch_chunk_rollback_total` | Signal of DB transaction instability | Correlate with DB error rates |
| `batch_rejections_open` | Open unhandled terminal errors | Group by source/tenant where appropriate |
| `batch_job_duration_seconds` | Job time to completion or failure | Distinguish reruns/restarts |
| `batch_pending_work_age_seconds` | Stuck durable backlog | Critical for catch-up jobs |
| `batch_retry_deadline_exceeded_total` | Total timeout across layered retries | Distinguish business deadlines |
| `batch_external_side_effect_reconciliations_total` | Lost provider responses/uncertain outcomes | Never record raw tokens/PII |

These names are **instrumentation suggestions**; never assume Spring Batch exports all of them out of the box. Configure collectors or listeners for your Micrometer/Prometheus/Spring Batch versions. Logs should record `jobExecutionId`, `importId`, sanitized `rowKey`, and attempt/reason codes without exposing full customer data or credentials.

### Splitting Suites by Cost

| Suite | Goal | Dependencies |
|---|---|---|
| `InvoicePolicyUnitTest` | Taxonomy/ratio/`SkipPolicy` decisions | No Docker |
| `InvoiceBatchPostgresIT` | Spring Batch config + `JobRepository` + DB commit/rollback | PostgreSQL Testcontainers |
| `InvoiceRestartIT` | Partial commit and restart with same params | Persistent PostgreSQL metadata |
| `InvoiceScheduleIT` | Trigger identity/date, overlap/catch-up | Fixed `Clock` + repository/locking |
| `InvoiceDbFailureIT` | Real deadlocks/connection resets | PostgreSQL + optional Toxiproxy |
| `InvoiceProviderIT` | HTTP 429/503/timeouts/idempotency | HTTP server stub/sandbox |
| `InvoiceOutboxKafkaIT` | DB outbox → Kafka + consumer dedup | PostgreSQL + Kafka Testcontainers |
| `InvoiceCrashRecoveryIT` | Process kill/restart/resume | Process/container orchestration |

Not every local save needs all suites. Yet PRs touching `SkipPolicy`, transaction boundaries, or `JobParameters` must run the corresponding suite with real evidence; tests labeled "integration" that mock DB/`JobRepository` do not count as real DB restart verification.

## 30. Guided Scenario Practice Exercises and Reference Solutions

**Context:** A company imports daily transaction reports from an external source into PostgreSQL. A Scheduler launches daily jobs; each reads staging, normalizes, and writes ledger entries and error reports. Certain new states trigger outbox events to Kafka. Requirements: lose zero valid rows, trace all omitted data, and prevent duplicate writes when restarting after transient failures.

### Exercise 1 — Classify 12 Failure Scenarios

For each scenario, choose `RETRY`, `SKIP/QUARANTINE`, `FAIL`, or a special workflow:

| Scenario | Recommended Policy | Why |
|---|---|---|
| Negative amount in one row | Audited `SKIP` if business permits | Immutable bad data; retrying is pointless |
| PostgreSQL deadlock | Bounded transaction `RETRY` | Recoverable after rollback |
| PostgreSQL unreachable for 20 minutes | `FAIL`/`STOP` + restart post-outage | Cannot skip like a bad row |
| Currency `XYZ` outside allowlist | `SKIP`/`QUARANTINE` or `FAIL` per criticality | Content error, not infrastructure |
| `NullPointerException` in writer | `FAIL` + incident | Likely a bug, not an "invalid record" |
| HTTP 429 + `Retry-After` | Bounded `RETRY`/deferred work | Provider rate-limiting |
| HTTP 400 invalid payload | `QUARANTINE`/`FAIL` per domain | Usually permanent |
| HTTP POST payment response lost | Reconcile/idempotent retry | Provider outcome unknown |
| Kafka publisher acks then crashes | Outbox retry + consumer inbox | Re-sends event; consumer must dedupe |
| CSV header missing a column | `FAIL` entire import | Cannot parse row identities reliably |
| Referenced account temporarily unsynced | Delay/retry or quarantine per SLA | Distinguish pending data from truly missing accounts |
| Skip budget exhausted | `FAIL` job + report | Never drop data beyond approved limits |

**Task:** Build the table for your actual domain rules, adding `maxAttempts`, max delay, owner, rejection retention, and recovery path. Answers cannot just be "retry everything 3 times"; justify by recoverability and side effects.

### Exercise 2 — Processor Validation and Typed Skips

Given data:

```text
R-001: 125000.00 VND  valid
R-002: -50.00 VND     invalid amount
R-003: abc VND        invalid amount
R-004: 999.00 XXX     invalid currency
R-005: 500.00 VND     valid
```

Requirements:

1. Implement processor throwing `InvalidInvoiceRowException` with concrete reasons.
2. Configure `skip(InvalidInvoiceRowException.class)` and `skipLimit(3)`.
3. Run Job against PostgreSQL Testcontainers.
4. Verify Job `COMPLETED`, 2 entries, 3 rejections, `processSkipCount=3`.
5. Add invalid R-006, run with a new `importId`, and confirm Job `FAILED` for exceeding budget.

**Reference guidance:** Validation errors do not retry; rejections commit inside the proper transaction. Returning `null` instead of throwing counts those rows as **filtered**, not skipped; tests should catch the difference.

### Exercise 3 — Do Not Turn Infrastructure Failures into Skips

Given a writer wrapper throwing `TransientDataAccessResourceException` on the first 3 attempts. Configure bounded retries while **excluding transient exceptions from the skip list**.

Verify:

1. If errors clear within the policy's allowed attempts, Job `COMPLETED` with exactly one DB row.
2. If errors persist past the retry budget, Job `FAILED` and no terminal rejection tagged `INVALID_AMOUNT`.
3. Why does `skip(Exception.class)` make business results untrustworthy?
4. Why is `writerCallCount` better evidence of retry than merely seeing `COMPLETED`?

**Reference guidance:** Avoid asserting a brittle hardcoded attempt count if `retryLimit` semantics across versions/phases aren't confirmed; assert bounded attempts and zero duplicate DB results. Valid records must never be "discarded" just because the database briefly dropped.

### Exercise 4 — Transaction Rollback While Recording Rejections

Given chunk: valid R-001, invalid R-002, valid R-003. After R-002 is marked for skip, inject a writer SQL failure before chunk commit.

Requirements:

- From an independent JDBC connection, query `invoice_entries` and `import_rejections` post-failure.
- Verify no partial business effects or false terminal rejections due to transaction rollback; if rejections commit in a separate transaction, explain the provisional status that must be recorded.
- Remove the fault and restart the same `JobInstance`; assert 2 entries and 1 rejection.
- Note that `SkipListener` may fire per framework lifecycle, yet **a callback firing does not mean the row committed**.

**Reference guidance:** Base tests on committed DB state; never assert solely with `Mockito.verify(listener)` or logs. If using `REQUIRES_NEW` for rejection audits, clearly separate attempt vs. terminal records as in Section 26.

### Exercise 5 — Restarting the Exact JobInstance

Seed 26 valid rows, `chunk(25, transactionManager)`, injector fails writer on R-026 until retries exhaust.

1. `JobExecution` #1 `FAILED`, 25 entries committed.
2. Clear injector outage.
3. Launch with the **same identifying `importId`** to restart.
4. `JobExecution` #2 `COMPLETED`, 26 distinct rows total, zero duplicates.
5. Verify metadata holds **one `JobInstance` and two `JobExecutions`** per policy.
6. Explain why adding `run.id=random` as an identifying parameter invalidates restart proof.

**Reference guidance:** Immutable input snapshots, valid checkpoints, and business unique constraints still guard reprocessing. Relaunching an already-`COMPLETED` instance with the same params is normally rejected instead of spawning a fresh execution.

### Exercise 6 — Ratio-Based Quality Gate

An import has 1,000 rows, absolute skip limit 100, yet maximum acceptable error rate is 0.5%. The job records 10 validation rejections.

- Does `skipLimit(100)` leave the Step `COMPLETED` or `FAILED` if no other errors occur? (Within skip limit, Step can reach `COMPLETED`.)
- Does 10/1000 = 1% breach the quality gate? (Yes.)
- If all valid rows already committed to `invoice_entries`, how do we avoid publishing an unqualified dataset? (Keep import state `NEEDS_REVIEW`, publish pointer/`READY` flag only after the gate, do not emit outbox `"ImportAccepted"`.)
- What should be reported? (Rejected counts, reasons, source version, owner, approval workflow.)

**Reference guidance:** Spring Batch `BatchStatus` and **business data acceptance status** are distinct. To force the Step `FAILED` when ratio exceeds threshold, wire an explicit policy gate; `skipLimit` is only an absolute cap.

### Exercise 7 — Two Scheduler Instances Triggering Together

Deploy two pods `scheduler-A` and `scheduler-B`. Both compute `importId=daily-2026-12-11` and call `JobLauncher` nearly simultaneously.

Requirements:

1. Select a `JobRepository`/cluster lock/lease strategy and state trust boundaries.
2. Prove **no two uncontrolled active writers** operate on the same import.
3. Use database unique constraints to protect output even if locks/leases lapse.
4. If the scheduler goes down for 2 days, design backlog catch-up for missed `importId`s.
5. When one pod holds a lease and stalls past expiry, handle stale workers via fencing or idempotency.

**Reference guidance:** Plain `@Scheduled` across two JVMs fires two triggers; Java `synchronized` never blocks the other pod. Testing two instances/processes sharing PostgreSQL `JobRepository` is what provides cluster-wide proof.

### Exercise 8 — Poison Records, DLT, and Unparseable Sources

In a CSV file, line 120 contains an unclosed quote, preventing the parser from finding record boundaries.

- Does `onSkipInRead` receive a `SourceInvoiceRow`? (Not necessarily; only a `Throwable`.)
- Should we skip and continue at "the next line" if the parser lost boundaries? (No, unless record boundaries can be safely re-established.)
- What should happen to the source? (Fail file/job, quarantine file/line range, require fix and versioned replay.)
- If input is a malformed Kafka record, what DLT semantics need testing? (Error metadata serialization, successful recoverer publish, offset/ack post-recover, zero lost records.)

**Reference guidance:** Never use `skip(Exception.class)` to treat every parse failure as a skipped bad row. Identify source, location, ordering, and integrity.

### Exercise 9 — HTTP Request Executed by Provider Yet Response Lost

A Batch writer calls `POST /payments` for R-005; the provider charges and drops TCP before responding. Spring Batch rolls back the DB chunk.

Requirements:

1. Sketch the timeline across both transaction domains: PostgreSQL and provider.
2. Use stable `idempotencyKey=importId+rowKey+operationType` across retries; verify the provider contract supports that key.
3. Assert **logical charges** on the provider stub/sandbox stay 1 even if HTTP attempts are ≥2.
4. If the provider lacks idempotency/query endpoints, describe `UNKNOWN`/reconciliation/manual review state.
5. Explain why `@Transactional` on the writer does not roll back the payment.

**Reference guidance:** Any "retry POST" must stem from side-effect/idempotency contracts, not catching `IOException` and hoping the previous request never reached the server.

### Exercise 10 — Saving Errors Without Leaking PII

Given a rejection containing raw email, account number, and SQL error:

```text
R-102: account=0123456789, email=alice@example.test
reason="violated unique constraint ... account ..."
```

Requirements:

- Save `row_key`/`import_id`/`reason_code`, safe message, and ACL-protected source reference.
- Never write raw payloads into logs or metric labels.
- Separate terminal rejections from transient attempt records.
- Enforce proper permissions, approvals, audit, and retention for re-drive.
- Test reading rejections with lower privileges does not expose sensitive payloads.

**Reference guidance:** An error store is still business/sensitive data, not an uncontrolled dumping ground for raw exceptions.

### Exercise 11 — Spring Batch vs. Durable Polling Queue?

Given three requirements:

1. Nightly 2-million-row file import, checkpoint restart, quality gate.
2. Sending 200 small SMS every few minutes, each SMS retrying next after 30 minutes.
3. Kafka consumer receiving continuous events and processing per offset/group.

**Reference guidance:** (1) chunk-oriented Spring Batch with `JobRepository` and controlled error handling; (2) durable work queue + scheduler/lease/attempt state (or batch framework if workflow fits); (3) Spring Kafka listener/error handler/inbox following broker semantics, not arbitrarily applying Batch's `skipLimit` without a Step.

Document why **retries at the chosen layer** do not multiply attempts at other layers and how side effects are protected.

### Exercise 12 — Writing a Reviewable Coverage Report

```text
Requirement: JOB-RETRY-SKIP-006
Test: InvoiceBatchPostgresIT.transientWriterFailureRetries...
Input: immutable staging importId=it-UUID, 2 valid rows
Real:
  Spring Batch JobLauncher/Step/JobRepository,
  Spring transaction manager, PostgreSQL Testcontainers,
  JDBC reader/processor/writer and business/rejection tables
Injected:
  Test-only writer decorator throws a transient exception once
Observed:
  writer attempts >= 2, Job COMPLETED,
  invoice_entries=2, import_rejections=0
Excluded:
  Real PostgreSQL deadlock, external HTTP, Kafka, multi-pod scheduler,
  process kill and restart
Residual risk:
  JDBC SQLState translation, multi-instance locking, provider idempotency
```

**Passing criteria:** reviewers can tell whether faults occurred **before or after transaction commit**, which dependencies ran real, which side effects were protected, and what needs separate tests—never claiming "DB deadlock recovery proven" just because a fault injector threw a transient subclass.

### Practice Acceptance Matrix

| Area | Minimum Evidence |
|---|---|
| Policy | Decision table for retry/skip/fail by error class and business context |
| Process skip | Rejection record with right ID/reason and Step skip count |
| Transient retry | Measurable attempts, Step finishes cleanly, zero duplicate DB effects |
| Skip limit | Exceeding threshold causes `FAILED`, no silent success |
| Transaction | Rollback and rejection storage verified across DB commits |
| Restart | Same `JobInstance`/`JobParameters`, committed rows not duplicated |
| Scheduler | Deterministic clock, overlap/catch-up verified at right scope |
| External systems | Idempotency/outbox/reconciliation in separate commit domain |
| CI | PostgreSQL Testcontainers, isolated fixtures/metadata, executed test reports |

## 31. Checklist Before Accepting a Retry, Skip, and Bad-Record Policy

- [ ] Defined the **business unit** of items, import IDs, row keys, and unique identities.
- [ ] Distinguished scheduler retry, job restart, chunk retry, item retry, and HTTP/Kafka retry.
- [ ] No default `retry(Exception.class)` or `skip(Exception.class)` masking errors.
- [ ] Taxonomy separates permanent data errors, transient infra errors, programming bugs, and security errors.
- [ ] `InvalidInvoiceRowException` comes solely from true business validation, not wrapping every `Throwable`.
- [ ] Processors create no side effects outside DB transactions or enforce idempotency.
- [ ] Retries have clear max attempts, backoff/jitter, overall deadlines, and rate-limit policies.
- [ ] Never keep transactions/chunk threads sleeping for hours; move long-delay retries to durable pending work.
- [ ] `skipLimit` is understood as the Step's total skip limit per framework/version, not per-chunk.
- [ ] Distinguished `filterCount` from `readSkipCount`/`processSkipCount`/`writeSkipCount`.
- [ ] Reader/CSV parser errors decided by record boundaries and source traceability.
- [ ] Writer SQL errors classified by constraint/`SQLSTATE`/domain; never skip infrastructure failures.
- [ ] Rejection rows store `importId`/`rowKey`/`reasonCode`, not only free-form logs.
- [ ] Rejection writes and business writes share the right transaction or use a state machine separating provisional/terminal.
- [ ] Failed rejection writes are never swallowed to report job success.
- [ ] Skip listener + chunk rollback tests confirm committed rejection semantics.
- [ ] Writers have unique business keys or stable idempotency keys across attempts/restarts.
- [ ] Same-key duplicates with differing payloads are detected by policy rather than silently dropped.
- [ ] PostgreSQL Testcontainers actually runs migrations/schemas and required transactions.
- [ ] Spring Batch `JobRepository` uses persistent metadata matching checkpoints/restarts.
- [ ] Reader `saveState`, bean names, and input ordering/source versions are stable.
- [ ] Identifying `JobParameters` represent the business import; no random timestamps added to dodge completed instances.
- [ ] Tests cover Job `FAILED` in a later chunk after earlier chunks committed; restart loses/duplicates nothing.
- [ ] Never place `@Transactional` on JUnit test methods to accidentally roll back/hide committed job effects.
- [ ] Tests cover single-retry success, retry exhausted, and skip budget exceeded.
- [ ] Fault-injector tests explicitly state they are not real DB deadlock/network recovery tests.
- [ ] Claims about `SQLSTATE`/transient rollback have real PostgreSQL/deadlock/Toxiproxy tests.
- [ ] `@Scheduled` triggers define time zones, business dates, catch-up, and multi-instance overlap policies.
- [ ] Never use JVM `synchronized` as a distributed lock across pods.
- [ ] Where leases exist, expiry/stale workers/fencing/idempotency are addressed.
- [ ] Scheduled pollers track durable `attempts`/`status`/`nextAttemptAt` for long-lived retries.
- [ ] `@Async` is never treated as a durable queue or guaranteed delivery.
- [ ] Outbox/inbox is used whenever Kafka/DB occupy different commit domains.
- [ ] HTTP POST/payments carry idempotency keys/reconciliation when responses can drop.
- [ ] S3/external storage is never expected to roll back with PostgreSQL chunks.
- [ ] Quality gates cover absolute skip counts, ratios, critical exceptions, and publish/review states.
- [ ] Spring Batch `COMPLETED` is never confused with "dataset approved".
- [ ] Error stores enforce access controls/retention/audit/re-drive without logging secrets/PII.
- [ ] Jobs/suites use unique import IDs and ownership cleanup; never truncate shared data.
- [ ] Spring TestContext and container lifecycles never reuse stopped datasources/brokers.
- [ ] Async launcher tests await terminal state with bounded polling, never measuring before completion.
- [ ] CI confirms test methods actually executed, not skipped/0 tests.
- [ ] Reports clearly state verified boundaries and residual risks for providers, scheduler clusters, process kills, and Kafka.

## 32. Summary

**Retry, skip, and handling bad records per application policy** is not turning on annotations or tuning `retryLimit`/`skipLimit` and checking if a job returns `COMPLETED`. Sound policies start by defining **error causes, recoverability, permission to drop records, repeatable side effects, and durable state on failure**. In Spring Batch, chunk rollbacks and restarts can read, process, or write items multiple times; therefore data needs stable identities, writers need idempotency or business constraints, and every business skip must be recorded durably for follow-up.

Integration tests should respect exact risk boundaries: JUnit + PostgreSQL Testcontainers for transactions/`JobRepository`/rejections/restarts; fault injection for retry wiring; real PostgreSQL/Toxiproxy when verifying deadlocks and connection failures; real HTTP/Kafka/S3 adapters or protocol servers when external side effects exist. **Scheduler triggers, `JobInstance` restarts, and message redelivery are three distinct mechanisms**, each requiring its own deduplication strategy and oracle.

Whenever the system permits skipping, always answer **how many skipped, why, who owns remediation, whether sufficient evidence persisted, and whether an unqualified dataset is blocked from publishing**. Whenever the system retries, answer **which layer retries, how many times, for how long, and where duplicate side effects could occur**. Once every answer is backed by transactions, metadata, state, and test results rather than logs alone, you have a dependable integration testing foundation for background and scheduled tasks in CI.

**Self-assessment questions:** Should a writer deadlock count as "bad data" to skip? If chunk 1 commits and chunk 2 fails, can `@Transactional` on the Step roll back the whole job? If two scheduler pods launch the same import ID, what lock protects the data? If an HTTP provider executed a request yet returned a timeout, will retries reuse the same idempotency key or trigger a second side effect? And if a Job finishes `COMPLETED` with 2% rejected rows against a 0.5% policy threshold, is the dataset eligible for release? A strong integration test suite proves each answer through **concrete execution paths, commits, and policies**.
