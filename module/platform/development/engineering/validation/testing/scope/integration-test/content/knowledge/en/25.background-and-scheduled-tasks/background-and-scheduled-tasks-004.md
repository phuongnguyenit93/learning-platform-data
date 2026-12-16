# Integrating Batch Processing with Databases, Files, or Brokers

## 1. The Problem: A Job Is Not Just a Background Method

In a learning platform, every night the system imports enrollment records from a partner CSV file, updates PostgreSQL, and emits events so entitlement, analytics, and notification services process downstream. An import batch may contain a few records or millions of rows. Midway through, a malformed row appears, PostgreSQL disconnects, the broker becomes temporarily unavailable, or the application container restarts.

To test reliably, you cannot simply write:

```java
verify(repository).saveAll(any());
verify(eventPublisher).publish(any());
```

Those two calls do not prove the file was parsed accurately, the database committed, the broker acknowledged the message, the job can restart, or a second run avoids creating duplicates. Nor can you launch the job and immediately assert success: the background task may still be running on an executor or awaiting retry.

**Batch processing integration testing** must place clear boundaries between data source, step/chunk processing, PostgreSQL transactions, output files, and brokers. Each boundary has its own contract, failure modes, and completion signals.

This lesson belongs to the **Background and Scheduled Tasks** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module's goal is designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish job, step, chunk, tasklet, job instance, execution, and checkpoint in Spring Batch.
2. Design tests for three data paths: **file → database**, **database → file**, and **database ↔ broker**.
3. Launch a real job using JUnit/Spring TestContext without mocking the layer under verification.
4. Use PostgreSQL Testcontainers and real migrations to verify commits, unique constraints, and job state.
5. Control UTF-8 file fixtures, paths, CSV quoting, line errors, and data cleanup.
6. Distinguish transactional chunks from off-database side effects that do not share the same ACID transaction.
7. Test retry, skip, rollback, idempotency, checkpoints, and restarts after job failure.
8. Test publish/consume via real Kafka or RabbitMQ when messaging is in scope.
9. Isolate schedulers, job parameters, and background workers when CI runs in parallel.
10. Establish verifiable oracles: committed data, complete files, broker records, and `JobExecution`.

## 2. Mental Model: What Counts as "Complete"?

A job launch command can return at several stages:

```mermaid
flowchart LR
    T["JUnit test"] --> L["JobLauncher"]
    L --> R["JobRepository"]
    L --> J["Job / Steps"]
    J --> READ["Reader"]
    READ --> PROCESS["Processor"]
    PROCESS --> WRITE["Writer"]
    WRITE --> PG[("PostgreSQL")]
    WRITE -. "Not automatically atomic" .-> FILE["External file"]
    WRITE -. "Not automatically atomic" .-> BROKER[("Kafka / RabbitMQ")]
    R --> META[("Batch metadata")]
    T -. "Status + counters" .-> META
    T -. "DB oracle" .-> PG
    T -. "File oracle" .-> FILE
    T -. "Broker oracle" .-> BROKER
```

Six distinct questions:

- **Has it been scheduled?** The scheduler/API submitted the request.
- **Did the job actually start?** A `JobExecution` exists in `STARTING`/`STARTED` state.
- **How many records did the step process?** `StepExecution` records read/write/filter/skip/rollback counts.
- **Did PostgreSQL commit?** An independent connection/transaction reads durable data.
- **Is the file ready for downstream systems?** Final artifact exists, checksum/manifest are valid, not a half-written file.
- **Did the broker receive it and the consumer process it?** Those can be two separate milestones; producer acknowledgment does not mean the consumer DB committed.

When a test says "job COMPLETED", it must state **which side effects Spring Batch `COMPLETED` covers**. If Kafka sends run asynchronously or files publish after the job ends, `BatchStatus.COMPLETED` does not by itself prove those tasks finished.

## 3. Choosing the Right Test Boundary

| Test Type | Real Components | Replaced Components | Valid Conclusion |
| --- | --- | --- | --- |
| Processor unit | Business mapping/validation | Fake reader/writer | Per-record transformation rules |
| Reader integration | `FlatFileItemReader`, real resource | Service/DB may be omitted | Encoding, delimiter, quoting, headers, and line errors |
| Writer integration | Real writer → PostgreSQL | Fake reader | SQL mapping, constraints, and batch updates |
| Spring Batch job integration | `JobLauncher`, `JobRepository`, step, JDBC, file | Broker if out of scope | Commits, counters, metadata, restart |
| Broker integration | Real producer/consumer → Kafka/RabbitMQ Testcontainer | DB if out of scope | Serialization, topic/queue, ack, routing |
| Job + outbox + broker | Job, PostgreSQL, outbox publisher, broker | Other external consumers if out of scope | Events match committed DB and are published |
| API → background batch | Controller, service, launcher, DB, and worker | Unnecessary external dependencies | Request accepted, execution trackable, final side effects |

**Do not add PostgreSQL/Kafka to every test just to "look like integration".** Scope comes from invariants and failure modes, not container count. Conversely, do not mock `JdbcBatchItemWriter` and claim SQL transactions were tested.

## 4. Spring Batch: Job, Step, Chunk, Repository, and Restart

Spring Batch is a framework for stateful data processing workflows. With Spring Batch 5.x (commonly used with Spring Boot 3.x), key concepts include:

| Concept | Role | What to Verify |
| --- | --- | --- |
| `Job` | Batch workflow of one or more steps | Overall status, transitions, parameter identity |
| `Step` | Chunk or tasklet unit of work | Read/write/skip/rollback counts, status |
| `ItemReader` | Reads each item from file/DB/queue | EOF, parsing, cursor/checkpoint |
| `ItemProcessor` | Validates/transforms; can filter by returning null | Mapping, business filtering, determinism |
| `ItemWriter` | Writes a chunk of items | SQL mapping, constraints, duplicate handling |
| `JobRepository` | Persists `JobInstance`/`JobExecution`/`StepExecution` metadata | Restart, status, execution context |
| `JobParameters` | Identifies inputs/parameters for a run | Identity, restart vs. new run |
| `ExecutionContext` | State stored for restart/checkpoint | Reader position, durable keys |
| `JobExplorer` | Queries metadata | History/diagnostics, does not launch jobs |
| `JobLauncher` | Starts a job | Synchronous/asynchronous execution behavior |
| `Skip/Retry policy` | Handles bad records within limits | Does not silently swallow bad data |

### Simplified Chunk Cycle

```mermaid
sequenceDiagram
    participant Test as JUnit / JobLauncher
    participant Job as Spring Batch Step
    participant Reader as File Reader
    participant DB as PostgreSQL
    participant Repo as JobRepository
    Test->>Job: run(jobParameters)
    loop every chunk, e.g. 100 items
        Job->>Reader: read() multiple times
        Reader-->>Job: ImportRow / EOF
        Job->>Job: process, filter, validate
        Job->>DB: BEGIN; batch write
        Job->>Repo: Update execution state/checkpoint
        DB-->>Job: COMMIT or ROLLBACK
    end
    Job-->>Test: JobExecution status
```

This diagram is conceptual: exact order of metadata updates, transaction manager, connections, and checkpoints depends on step/repository configuration. What must be verified is the **chunk boundary** and restart state source; never infer from the diagram that external files/brokers also roll back.

### JobInstance Differs from JobExecution

A **JobInstance** is defined by the job name and *identifying job parameters*. The same `JobInstance` can have multiple **JobExecutions** when restarting a `FAILED`/`STOPPED` execution. Once an instance is `COMPLETED`, trying to launch again with the same identifying parameters usually raises `JobInstanceAlreadyCompleteException`.

Thus there are two distinct test styles:

- **Fresh run:** use a new `importId` as an identifying parameter.
- **Restart exact prior run:** keep the same identifying parameters and relaunch after `FAILED`/`STOPPED`, if the job is configured as restartable.

Do not add a random timestamp in a **restart** test, because doing so creates a new `JobInstance` and fails to test real checkpoints/restarts.

## 5. Running Case Study: Enrollment CSV → PostgreSQL → Broker

Suppose an import file comes from a partner system:

```csv
externalId,userId,courseId,registeredAt
enr-001,11111111-1111-4111-8111-111111111111,22222222-2222-4222-8222-222222222222,2027-03-01T08:00:00Z
enr-002,33333333-3333-4333-8333-333333333333,44444444-4444-4444-8444-444444444444,2027-03-01T08:01:00Z
```

**Assumed contract for this lesson**:

1. Each file is placed in a staging directory with `importId`, checksum, and source name.
2. Records are identified by `(source_system, external_id)`, not line numbers or current timestamps.
3. The reader reads UTF-8 CSV per agreed format; the processor validates UUIDs, timestamps, and business rules.
4. A chunk writes enrollments to PostgreSQL via appropriate JDBC/JPA.
5. For new or genuinely changed enrollments, the transaction writes an **outbox event** at the same time.
6. After commit, a publisher reads the outbox and publishes to a Kafka topic or RabbitMQ exchange.
7. A result report per `importId` includes read/write/filter/skip/reject counts and per-row errors per policy.
8. If the job is interrupted and restarted, committed data is not duplicated; uncommitted data is safely reprocessed.

This is not a real platform schema/API; all tables, DTOs, and fields in the example are hypothetical to illustrate test construction. For other systems, adapt the contract to the real domain.

### Data Path Map

```mermaid
flowchart LR
    File["CSV in staging"] --> Reader["FlatFileItemReader"]
    Reader --> Processor["Validation / normalization"]
    Processor --> Writer["JdbcBatchItemWriter"]
    Writer --> PG[("PostgreSQL enrollments")]
    Writer --> Outbox[("PostgreSQL outbox")]
    Outbox --> Publisher["Outbox publisher"]
    Publisher --> Broker[("Kafka topic / RabbitMQ exchange")]
    Broker --> Consumer["Consumer / projection"]
    JobRepo[("Batch metadata")] -. "Job/Step ExecutionContext" .-> Reader
    JobRepo -. "Status" .-> Writer
```

Test oracles sit at **independent checkpoints**: known CSV fixtures, PostgreSQL rows from queries, Batch metadata, broker records with `eventId`/`importId`, and consumer side effects when in scope.

## 6. Data Contract and Database Schema

An illustrative PostgreSQL design:

```sql
-- Application tables created via Flyway/Liquibase migrations.
CREATE TABLE import_runs (
    import_id UUID PRIMARY KEY,
    source_system TEXT NOT NULL,
    file_sha256 CHAR(64) NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    user_id UUID NOT NULL,
    course_id UUID NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL,
    UNIQUE (source_system, external_id)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
```

**Two different kinds of tables:** `import_runs`/`enrollments`/`outbox_events` belong to the application; `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and related metadata tables belong to the Spring Batch `JobRepository`. Spring Batch requires metadata schemas compatible with the database/platform and framework version. Never invent "some similar metadata tables" and expect restarts to work.

### A Constraint Against Duplicates

`UNIQUE (source_system, external_id)` enforces the invariant in the database. The processor should not rely merely on `SELECT exists` before `INSERT` and assume races are prevented: two concurrent jobs can both see nonexistence. Use unique constraints and an intentional `ON CONFLICT`/upsert policy.

### Outbox Atomicity

To guarantee enrollments and outbox commit/roll back together, both writes must share the **same database transaction**. If the enrollment writer writes inside the chunk transaction while another listener calls the publisher directly before commit, there is no atomicity. Tests must inspect both tables after commit and after controlled rollback.

## 7. Reader: Real Files Are a Dependency to Test

A flat file reader obeying its contract must handle:

- UTF-8 and BOM rules, CRLF/LF newlines, presence/absence of headers.
- Separators, quotes, commas inside quoted values.
- Required fields, extra/missing fields, whitespace, null values.
- Duplicate rows, malformed IDs, non-ISO-8601 timestamps.
- Missing files, unreadable files, files modified mid-run.
- Input paths must not escape the staging root.
- Line/cursor checkpoints and determinism on restart.

### Use Record DTOs, Not JPA Entities as File DTOs

```java
import java.util.UUID;
import java.time.Instant;

public record ImportRow(
    String externalId,
    String userId,
    String courseId,
    String registeredAt
) {}

public record NormalizedEnrollment(
    UUID enrollmentId,
    String sourceSystem,
    String externalId,
    UUID userId,
    UUID courseId,
    Instant registeredAt
) {}
```

### FlatFileItemReader Using Job Parameters

```java
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
FlatFileItemReader<ImportRow> enrollmentCsvReader(
        @Value("#{jobParameters['inputFile']}") String inputFile) {

    return new FlatFileItemReaderBuilder<ImportRow>()
        .name("enrollmentCsvReader")
        .resource(new FileSystemResource(inputFile))
        .encoding("UTF-8")
        .linesToSkip(1)
        .strict(true)
        .delimited()
        .names("externalId", "userId", "courseId", "registeredAt")
        .fieldSetMapper(fields -> new ImportRow(
            fields.readString("externalId"),
            fields.readString("userId"),
            fields.readString("courseId"),
            fields.readString("registeredAt")
        ))
        .build();
}
```

This snippet assumes Spring Batch 5.x, complete imports, and that the resource path was validated before running the job. `@StepScope` is essential so job parameters resolve **when the step executes**, not when the Spring context constructs a singleton reader.

**Do not equate parsing with business validation.** The reader can read a date field as a string; the processor decides which formats are accepted. `DelimitedLineTokenizer` supports basic CSV delimiter/quote handling, yet is not a universal multi-dialect parser understanding every third-party dialect, escaping rule, and header convention. If inputs involve multiple dialects or complex quoted multiline fields, choose an appropriate parser and test with real fixtures.

### Path Safety

If `inputFile` originates from an API, never use a client-supplied path directly without validation. The service must resolve the file under the staging root, canonicalize/normalize, and verify the path stays inside the allowed directory; consider symlinks, permissions, and file-swap races. Integration tests should try paths outside staging and path traversal to verify the job cannot open sensitive files.

## 8. Processor: Deterministic and Distinguishing Reject, Filter, Skip

A sample processor:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.batch.item.ItemProcessor;

class EnrollmentNormalizer
        implements ItemProcessor<ImportRow, NormalizedEnrollment> {

    private final String sourceSystem;

    EnrollmentNormalizer(String sourceSystem) {
        this.sourceSystem = sourceSystem;
    }

    @Override
    public NormalizedEnrollment process(ImportRow raw) {
        if (raw.externalId() == null || raw.externalId().isBlank()) {
            throw new InvalidImportRowException("externalId is blank");
        }

        return new NormalizedEnrollment(
            enrollmentIdFor(sourceSystem, raw.externalId()),
            sourceSystem,
            raw.externalId().trim(),
            UUID.fromString(raw.userId().trim()),
            UUID.fromString(raw.courseId().trim()),
            Instant.parse(raw.registeredAt().trim())
        );
    }
}
```

`InvalidImportRowException` and `enrollmentIdFor` must be defined. Generating a fresh UUID on each reprocessing pass can produce different IDs across checkpoints/restarts; one option is a deterministic ID derived from normalized business keys or lookup/upsert by unique key. **However**, do not automatically treat every row sharing an `externalId` as a brand-new record: duplicate, update, and versioning rules belong in the contract.

Spring Batch distinguishes:

- Processor **returns null** → item is intentionally *filtered*; increments filter count, not written.
- Reader/processor/writer throws an exception **configured as skippable** → item is skipped within limits/policy.
- Unskipped or unrecovered exception → step/job can become `FAILED` and the current chunk rolls back.

Never write `catch (Exception) { return null; }` for all errors. That turns database errors, parser bugs, and code defects into "validly filtered" items, causing the job to report false success.

## 9. Writer: Committing Data and Independent Oracles

### 9.1. JdbcBatchItemWriter

In Spring Batch 5, writers typically receive a `Chunk<? extends T>`; `JdbcBatchItemWriter` maps data into parameterized SQL statements:

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder
    .JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
JdbcBatchItemWriter<NormalizedEnrollment> enrollmentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedEnrollment>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO enrollments (
                enrollment_id, source_system, external_id,
                user_id, course_id, registered_at
            ) VALUES (
                :enrollmentId, :sourceSystem, :externalId,
                :userId, :courseId, :registeredAt
            )
            ON CONFLICT (source_system, external_id)
            DO NOTHING
            """)
        .beanMapped()
        .assertUpdates(false)
        .build();
}
```

`assertUpdates(false)` makes sense when `ON CONFLICT DO NOTHING` returns an update count of 0; however **do not overuse** this setting when business rules require each input row to create a new record. If rows are accidentally dropped, the writer will still throw no error. Separately verify unique row counts and intentionally seeded duplicate IDs.

### 9.2. Do Not Infer New Row Counts from Write Count

`StepExecution.getWriteCount()` counts items passed to the writer under framework semantics, which **does not necessarily equal** actual newly inserted rows when SQL uses `DO NOTHING` or merges. Tests need an oracle in the database:

```sql
SELECT source_system, external_id, user_id, course_id
FROM enrollments
WHERE source_system = 'partner-A'
ORDER BY external_id;
```

If you need the exact number of newly inserted rows, use SQL `RETURNING`/audit or a dedicated process recording true business statistics. Do not guess from Spring Batch counters when conflict behavior alters row effects.

### 9.3. Outbox in the Same Transaction

If business rules require emitting `EnrollmentCreated` **only for new rows**, a writer using `DO NOTHING` does not reveal which rows were actually inserted. You can use `INSERT ... ON CONFLICT ... RETURNING` or design a procedure/staging/merge writing outbox **in the same transaction** for accepted changes. Avoid emitting events for every input item and forcing consumers to absorb unnecessary duplicates.

An integration test should query **enrollments** and **outbox_events** by `importId`/`eventId` to verify 1-to-1 correspondence between real mutations and events after each chunk commit.

## 10. Step and Job Configuration in Spring Batch 5

### 10.1. Chunk Transaction

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class EnrollmentImportJobConfiguration {

    @Bean
    Step importEnrollmentsStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<ImportRow> enrollmentCsvReader,
            ItemProcessor<ImportRow, NormalizedEnrollment> processor,
            JdbcBatchItemWriter<NormalizedEnrollment> enrollmentWriter) {

        return new StepBuilder("importEnrollmentsStep", jobRepository)
            .<ImportRow, NormalizedEnrollment>chunk(
                100, transactionManager)
            .reader(enrollmentCsvReader)
            .processor(processor)
            .writer(enrollmentWriter)
            .build();
    }

    @Bean
    Job enrollmentImportJob(
            JobRepository jobRepository,
            Step importEnrollmentsStep) {
        return new JobBuilder("enrollmentImportJob", jobRepository)
            .start(importEnrollmentsStep)
            .build();
    }
}
```

This is a **skeleton** configuration for Spring Batch 5.x: you must provide the `processor` bean, the reader/writer from prior sections, and `JobRepository`/transaction manager from the Spring context. Boot can auto-configure Batch infrastructure given matching dependencies/properties. In Spring Boot 3.x, adding `@EnableBatchProcessing` inadvertently can alter auto-configuration paths; do not attach this annotation out of habit if relying on Boot-managed Batch infrastructure.

Chunk size 100 is an illustrative parameter, not a universal optimum. For a 250-record file, expect two chunks of 100 and one of 50; yet read counts, commit counts, and retries can change under filters/skips/faults. Test functional behavior with small, easily observable chunks; run performance tests with large datasets.

### 10.2. When a Job Needs Fault Tolerance

```java
new StepBuilder("importEnrollmentsStep", jobRepository)
    .<ImportRow, NormalizedEnrollment>chunk(
        100, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .faultTolerant()
    .skip(InvalidImportRowException.class)
    .skipLimit(5)
    .build();
```

This is a policy choice, not something to enable unconditionally. If the file has six invalid rows, the step should fail upon exceeding the skip limit; if a row triggers a system `DataAccessException` not configured as skippable, the step should fail rather than drop data.

**Important parser point:** exceptions can occur in the `reader` (e.g., `FlatFileParseException`) or in the `processor` (e.g., `InvalidImportRowException`). Skip policies must distinguish the two cases and capture bad-row details if required. Never configure unlimited `skip(Exception.class)` for a critical financial/enrollment batch.

### 10.3. Step-Level Tests Differ from Job-Level Tests

Testing `importEnrollmentsStep` in isolation verifies reader/processor/writer, yet skips job-level listeners, transitions, subsequent steps, or post-processing of files/brokers. When invariants span the **complete workflow**, launch the real `Job` and inspect the final `JobExecution`.

## 11. JobParameters: Identifying an Import Run and Restartability

`JobParameters` are not merely arguments. Parameters marked *identifying* determine the identity of the `JobInstance`.

### A New Import Run

```java
UUID importId = UUID.randomUUID();

JobParameters parameters = new JobParametersBuilder()
    .addString("importId", importId.toString())
    .addString("inputFile", csvPath.toAbsolutePath().toString())
    .addString("sourceSystem", "partner-A")
    .toJobParameters();

JobExecution execution =
    jobLauncher.run(enrollmentImportJob, parameters);
```

This assumes `JobLauncher jobLauncher` and `Job enrollmentImportJob` are injected. Parameters added via the overloads above are identifying by default. Same identifying parameter set = same `JobInstance`; once completed, launching again with the same parameters does not create a new import run.

### Retry and Restart Differ

| Operation | Identifying Parameters | Purpose | How to Test |
| --- | --- | --- | --- |
| Retry **a transient error inside a chunk** | Unchanged | Retry operation per policy inside execution | Count attempts, rollback/commit |
| Restart **FAILED `JobExecution`** | Preserved | Continue `JobInstance` from checkpoint | Verify only remaining items are processed |
| New business rerun | Different `importId` | Process another batch file | Verify idempotency by business key |
| Reprocess same file for reconciliation | Design-dependent, often new run with source checksum | Verify durable existing data | No duplicate side effects emitted |

If every launch adds an identifying `timestamp=now()`, you accidentally create a new `JobInstance` and make **restart tests pass for the wrong reason**. If you swap the file path while keeping the old `JobInstance`, checkpoints can point into different content. Therefore inputs must be **immutable or have checksums/manifests verified on restart**.

### Final Status

```java
assertThat(execution.getStatus())
    .isEqualTo(BatchStatus.COMPLETED);
assertThat(execution.getExitStatus().getExitCode())
    .isEqualTo(ExitStatus.COMPLETED.getExitCode());
```

`BatchStatus` and `ExitStatus` differ: a flow can use custom exit statuses or conditional transitions; verify whichever belongs to the contract. With an asynchronous `JobLauncher`, `run` can return an execution still `STARTING`/`STARTED`: await terminal status via `JobExplorer`/`JobRepository` with a deadline rather than asserting `COMPLETED` immediately.

## 12. Chunk Transactions: Which Data Can Roll Back?

A chunk typically covers reading, processing, writing, updating checkpoints, and committing. With a JDBC writer sharing the transaction manager:

```text
Chunk #1: rows 1,2 → INSERT PostgreSQL → COMMIT
Chunk #2: rows 3,4 → INSERT PostgreSQL → error → ROLLBACK
JobExecution: FAILED

On restarting the same JobInstance:
  Checkpoint after chunk #1
  Re-read rows 3,4
  Run writer → COMMIT
```

Exact checkpoint state depends on `ItemStream` readers, transaction manager, metadata storage, and skip/retry policies. **Do not assume any exception always rolls back every item across the entire file**: previously committed chunks generally remain.

### Three Categories of Side Effects

| Side Effect | Participates in PostgreSQL Transaction? | After Rollback |
| --- | --- | --- |
| `INSERT` enrollment via same datasource/tx manager | Yes | Uncommitted chunk rolls back |
| `INSERT` outbox in same transaction | Yes | Corresponding outbox rolls back |
| Writing bytes to a regular file | No shared ACID with DB | Written bytes may remain |
| Sending a Kafka record | Not automatically ACID with PostgreSQL | Broker may have received it despite DB rollback |
| Sending a RabbitMQ message | Not automatically ACID with PostgreSQL | Queue may have received it despite DB rollback |
| Calling partner HTTP | No | Remote side effect may already have happened |

Therefore, never send Kafka/HTTP unconditionally inside a writer and claim retries are safe because the writer runs under `@Transactional`.

### Failure Scenarios to Test

1. **Row error before insert:** no DB row added for the bad row; step skips/fails per policy.
2. **Constraint failure mid-chunk:** the entire chunk rolls back if using the same JDBC transaction without custom partial-commit logic.
3. **Process crash after commit:** checkpoints/`JobRepository` enable restart; idempotency still blocks unwanted replay.
4. **Publisher crashes after broker ack before marking outbox published:** record may republish; consumer must be idempotent.

## 13. FlatFileItemReader Restart and Checkpointing

Spring Batch `FlatFileItemReader` implements `ItemStream` and can persist its read position in `ExecutionContext` when state saving is enabled and the stream is managed by the Step. On restart, it seeks to the checkpoint instead of re-reading from the start.

### Prerequisites

- The reader is registered properly in the Step lifecycle with a unique name within step metadata.
- `JobRepository` metadata is durable and not wiped between the `FAILED` execution and restart.
- The input file is not modified, deleted, reordered, or truncated before restart.
- Identifying `JobParameters` are identical.
- Transaction/checkpoint configuration is valid without falsely assuming files roll back.
- Writers/side effects are idempotent if an item is reprocessed.

### A High-Signal Restart Test

```text
Given:
  File has 5 rows; chunk size = 2.
  Test-controlled processor/writer fails at row 3,
  non-skippable error occurring only on the first execution.

First run:
  Chunk rows 1,2 COMMIT.
  Row 3 causes job FAILED.

Assert:
  DB has exactly rows 1,2.
  Batch metadata FAILED, checkpoint saved.
  No row 3/4/5 or outbox from uncommitted chunk.

Restart with SAME identifying parameters:
  Processor no longer fails.

Assert:
  Job ends COMPLETED.
  DB has exactly 5 unique business keys.
  No duplicate outbox/events for rows 1,2.
```

**Note**: failing based purely on `process()` invocation count can be erratic due to Spring Batch rollback/retry re-invocations. Inject faults by **business row ID** and controlled **execution count**; if restarting in a separate context, inject test-specific fault flags/services. To prove real checkpointing, inspect per-execution read/processed IDs rather than just total row count, since unique constraints can mask re-reading the entire file.

### The Skip vs. Restart Trap

If the test skips row 3, the job may finish `COMPLETED` with `skipCount=1` and have nothing to restart. A restart test must intentionally leave the job `FAILED`/`STOPPED`, not "skip all errors and re-run" and call it a restart.

## 14. Output File Integration: Database → CSV/Report

Many jobs do not only import data; they also export enrollment reports, settlement files, or access lists for partners to download.

### Non-Transactionally Atomic Boundary

```mermaid
sequenceDiagram
    participant Job as Batch export step
    participant DB as PostgreSQL
    participant File as Filesystem/object store
    Job->>DB: SELECT committed data
    DB-->>Job: Rows
    Job->>File: Write report.csv.tmp
    Job->>DB: Update export metadata
    DB-->>Job: COMMIT
    Job->>File: Rename tmp → report.csv
    Note over Job,File: Crash between commit and rename leaves state skewed
```

A `FlatFileItemWriter` can participate in transaction buffering as supported by Spring Batch, yet **the filesystem does not share an atomic transaction with PostgreSQL**. If the process dies between steps, temporary files or written bytes may remain even if the DB chunk rolls back. With object storage (S3, GCS, ...), rename is typically not a simple atomic filesystem operation; you may need to upload to a staging key, verify ETag/checksum, copy/commit a manifest, and clean up.

### Two-Phase File Publication Pattern

1. Write to a **dedicated temporary path per `exportId`** on the same filesystem if aiming for an atomic rename.
2. Flush/close the writer; verify line count, checksum, and report schema.
3. Only after content is complete, move/rename to the published name; apply an explicit overwrite policy.
4. Record a manifest or `PUBLISHED` metadata status following the designed ordering/recovery protocol.
5. On restart, detect temp files/manifests and resume or clean up per policy.

Example filesystem operation:

```java
Path temporary = outputDir.resolve(exportId + ".csv.tmp");
Path finalFile = outputDir.resolve(exportId + ".csv");

// Writer writes and closes temporary file before this block.
try {
    Files.move(
        temporary, finalFile,
        StandardCopyOption.ATOMIC_MOVE
    );
} catch (AtomicMoveNotSupportedException unsupported) {
    // Fall back only if publication contract permits:
    // non-atomic rename/copy may expose incomplete files.
    throw new ExportPublicationException(
        "Atomic file publish is not supported", unsupported);
}
```

`exportId`, `outputDir`, and `ExportPublicationException` belong to the application design. `ATOMIC_MOVE` guarantees atomic rename only when supported by the filesystem/provider and preconditions hold; it does not automatically guarantee byte durability across power loss or atomicity between file + DB. If high durability is required, apply platform-appropriate flush/fsync and recovery protocols.

### Testing Output Files

```text
Given: PostgreSQL has 3 committed records.
When: Export job runs.
Then:
  JobExecution COMPLETED per contract.
  Final file exists at allowed path.
  File is UTF-8 with stable header and ordering.
  Contains exactly 3 business rows, none missing/duplicated.
  SHA-256, manifest, and DB export status match.
  No uncleaned .tmp file remains after success.
```

For a failure between write and publish, tests must assert **no partial final artifact is exposed**, and temp files are cleaned up or resumed by recovery. Never claim output files and the database roll back together.

## 15. CSV Ingestion: Bad Data and Safe File Handling

### Input Matrix

| Input | Possible Policy Choice | Test Oracle |
| --- | --- | --- |
| Valid file, 0 rows | `COMPLETED` 0 records or `REJECTED_EMPTY` | Clear status and count |
| Header only | Write no enrollments | DB count = 0 |
| Missing file | `FAILED` before side effects | No DB/outbox rows created |
| Wrong encoding/BOM | Reject or normalize per contract | No corrupted Unicode strings |
| Missing field/invalid UUID | Bounded skip or fail-fast | Row number and error category |
| Quoted comma | Reader parses single valid field | Value not split erroneously |
| CSV field with newline inside quotes | Use dialect-aware parser | Logical row count not inflated |
| Row containing email/PII | Mask in test logs | No real data leaked |
| File modified before restart | Hash mismatch → reject or reprocess policy | Do not resume against altered data |
| Oversized file | Bounded memory and throughput policy | Do not load entire file into RAM |
| Symlink/path traversal file | Validation blocks access outside staging | Sensitive files never opened |
| Duplicate external ID | Upsert/do-nothing or conflict policy | No duplicate side effects |

### Avoid Overly Clean Fixtures

If tests use only two neat ASCII lines, they do not test quoting, Unicode, `,` characters, CRLF, headers, or malformed input. Maintain a small fixture set that **distinguishes failure classes**: at least one valid row, one duplicate business key, one malformed UUID, and one quoted field matching the target dialect.

For sensitive imports, record checksums and source metadata immediately upon file receipt. Never search for "the newest file in a shared folder" when multiple tests run in parallel.

## 16. Broker Integration: Why Not Send Messages Directly from the Writer?

A naive design:

```java
void write(Chunk<? extends NormalizedEnrollment> chunk) {
    jdbcBatchInsert(chunk);
    for (NormalizedEnrollment item : chunk) {
        kafkaTemplate.send("enrollment-events", item.enrollmentId(), item);
    }
}
```

**Risks:**

- Kafka records the event yet the PostgreSQL chunk rolls back → consumer sees a nonexistent enrollment.
- PostgreSQL commits yet Kafka send fails → lost event.
- Kafka send is async; `send(...)` does not prove broker ack or consumer processing.
- Chunk restart may republish events.
- The writer suffers network latency, retries, and broker outages while holding DB transactions open.

A more suitable option is typically the **transactional outbox**: the chunk writes enrollment + outbox in the same DB transaction, and a separate publisher delivers to the broker after commit. Real broker integration tests remain necessary to verify routing/serialization/acks.

### Three Boundaries to Test

| Boundary | Keep Real | Oracle |
| --- | --- | --- |
| Batch writer → PostgreSQL/outbox | Chunk transaction, real DB | Enrollment/outbox commit together |
| Outbox publisher → broker | Publisher, serializer, broker container | Record on right topic/exchange, key, headers, event ID |
| Broker → consumer → DB | Broker, listener, service, DB | Consumer commits side effect, duplicates handled |

### Do Not Assume Cross-System Exactly-Once

Kafka transactions/exactly-once processing have specific conditions and scope. They do not create a joint transaction with PostgreSQL or the filesystem. RabbitMQ publisher confirms/acks do not turn DB + broker into a single ACID resource either. For batch workflows, design **at-least-once delivery + idempotent processing** or compensation/reconciliation per contract.

## 17. Kafka: From Outbox to Real Topic via Testcontainers

A test verifying the publisher independently can use Kafka Testcontainers.

### 17.1. Broker and Dynamic Configuration

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class OutboxPublisherKafkaIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

This example assumes the Testcontainers Kafka module and newer package API matching the pinned image; projects on other Testcontainers generations have their own packages/containers. **Do not treat image versions in the lesson as "use latest" advice.** Choose a combination verified in your repository.

### 17.2. Create Topic and Consumer Probe Before Publishing

A topology test should use `KafkaAdmin`/`NewTopic` or `AdminClient` to create the topic with the desired partition count, wait for metadata visibility, then start a dedicated consumer group and wait for assignment. Only then invoke the outbox publisher for the test event.

```text
Given:
  Kafka topic it-enrollment-{runId} exists.
  Consumer group it-probe-{runId} is assigned.
  PostgreSQL has outbox event E, published_at=NULL.

When:
  OutboxPublisher.publishPending() runs.

Then:
  Kafka consumer receives record with eventId=E.
  Key=enrollmentId, type/schema headers match contract.
  PostgreSQL published_at updated per policy.
  No event from another importId is received by mistake.
```

**Publisher ack ≠ consumer completed.** `KafkaTemplate.send(...).get(...)` only awaits producer send results, not consumer service commits. To test the consumer, await effects in the target DB/ack state with a timeout.

### 17.3. "Published Yet Unmarked Outbox" Failure

Inject a fault after Kafka receives the event yet before the DB marks `published_at`. The next publisher run may re-send E; tests must verify the consumer processes idempotently by `eventId`. **Never "fix" duplicates in the writer by dropping Kafka messages before transaction commit**, as that risks losing events.

## 18. RabbitMQ: Queues, Exchanges, and Batch Workers

Not all batches use Kafka. Some systems receive import requests from RabbitMQ or publish results to an exchange.

### 18.1. Illustrative Topology

```mermaid
flowchart LR
    API["Import API"] --> EX["Exchange: import.requests"]
    EX -->|routing key import.csv| Q["Queue: import.worker"]
    Q --> WORKER["Worker launches Job"]
    WORKER --> PG[("PostgreSQL + JobRepository")]
    WORKER --> OUTBOX[("outbox_events")]
    OUTBOX --> P["Publisher"]
    P --> RES["Exchange: import.results"]
    RES --> CQ["Queue: notifications"]
```

Spring AMQP can declare `DirectExchange`, `Queue`, and `Binding` beans so `RabbitAdmin` provisions them when the context connects to the broker:

```java
@Bean
DirectExchange importExchange() {
    return new DirectExchange("import.requests", true, false);
}

@Bean
Queue importWorkerQueue() {
    return QueueBuilder.durable("import.worker")
        .deadLetterExchange("import.dlx")
        .deadLetterRoutingKey("failed")
        .build();
}

@Bean
Binding importWorkerBinding(
        Queue importWorkerQueue,
        DirectExchange importExchange) {
    return BindingBuilder.bind(importWorkerQueue)
        .to(importExchange)
        .with("import.csv");
}
```

The example requires **`import.dlx`**, a DLQ queue, and the corresponding binding if observing dead lettering; setting DLX arguments on a queue does not create that exchange automatically. If a queue of the same name already exists with different arguments, RabbitMQ may fail redeclaration. Use RabbitMQ Testcontainers or isolated broker fixtures to avoid colliding with real topologies.

### 18.2. Broker Container

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

@Container
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:3.13-management-alpine")
    );

@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username",
        rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password",
        rabbit::getAdminPassword);
}
```

These snippets belong inside a test class with `@Testcontainers` and `@Container`; pin images per repository standards. `RabbitAdmin`, listener containers, and queues/bindings must be ready before publishing. `RabbitTemplate.convertAndSend` does not prove the consumer processed the message. Observe message delivery or DB side effects keyed by `importId`.

### 18.3. Ack, Job Execution, and Redelivery

If `@RabbitListener` launches a long-running job and returns immediately, AUTO ack can fire on **enqueue/launch only**, not batch completion. That is valid if the request was durably persisted and monitored/retried; yet never claim ack means the batch succeeded.

Two approaches:

1. **Durable command intake:** listener validates the request, persists `import_runs`, acks, and a separate worker/scheduler launches the job. Job status is independent of broker delivery.
2. **Synchronous job-coordinating consumer:** listener acks only after job completion per contract, though long runtimes risk connection/consumer timeouts or concurrency bottlenecks; consider limits carefully.

If the listener is invoked again due to requeue, unique `importId`/business keys must ensure the second attempt recognizes the job is already accepted/running/completed rather than launching duplicate jobs with double side effects.

### 18.4. Testing DLQ

```text
Given:
  Queue import.worker bound with matching routing key.
  Invalid request rejected by consumer per policy.
When:
  Publish request with unique importId.
Then:
  Message appears in DLQ or rejected state
  per defined contract; delivery count is bounded.
  No new enrollments or outbox rows exist.
```

To verify reliably, use the RabbitMQ management API or a consumer probe on the DLQ **without competing** with production listeners on the main queue. With TTL delays, await a bounded condition; never `Thread.sleep` and guess the message dead-lettered.

## 19. Scheduler: When Is "Scheduled" an Integration Boundary?

A batch can be triggered by cron, webhooks, HTTP commands, Kafka/RabbitMQ, or file watchers. Testing job processing does not require waiting until midnight; separate **trigger** from **business job**.

### 19.1. Thin Scheduled Trigger

```java
import org.springframework.boot.autoconfigure.condition
    .ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.import.scheduler.enabled",
    havingValue = "true"
)
class NightlyImportScheduler {
    private final ImportJobStarter starter;

    NightlyImportScheduler(ImportJobStarter starter) {
        this.starter = starter;
    }

    @Scheduled(cron = "${app.import.cron}", zone = "UTC")
    void trigger() {
        starter.launchPendingImports();
    }
}
```

Here `ImportJobStarter` is a real service to design: it assigns `importId`, verifies staged files, applies locks/idempotency, and launches jobs. `@Scheduled` requires scheduling enabled in the appropriate application configuration. `@ConditionalOnProperty` lets CI disable auto-triggers via `app.import.scheduler.enabled=false`, preventing unexpected job runs while the test context opens.

### 19.2. Testing the Scheduler Without Sleeping Until Cron

- Unit/component tests call `trigger()` or starter methods with a fake clock to verify schedule decision logic.
- Integration tests launch real `ImportJobStarter`/`JobLauncher` with test-prepared `JobParameters`, without waiting for cron.
- If proving cron/scheduler wiring, use a controllable clock/scheduler or a scoped trigger integration test rather than mixing it into every CSV test.

### 19.3. Multi-Instance and Duplicate Executions

If three application instances enable `@Scheduled`, all three can fire the trigger. Plain `@Scheduled` provides no distributed lock. You need DB locks, job claiming with unique keys, centralized scheduling, or an appropriate locking library. Concurrency tests can invoke `starter.launchPendingImports` twice in parallel and assert **only one `JobInstance`/claim executes** per contract.

`JobRepository` manages a given `JobInstance`, yet does not replace all distributed scheduling/fencing across every topology; a different job name or parameter set can still run concurrently.

## 20. JUnit + PostgreSQL Testcontainers: Running the Real Job

When proving CSVs are read and data commits into PostgreSQL, use Dockerized PostgreSQL via Testcontainers instead of in-memory H2.

### 20.1. Required Dependencies

- Spring Batch infrastructure and Spring Batch Test (if using `@SpringBatchTest`/test utilities).
- Spring Boot Test, JUnit Jupiter, AssertJ.
- PostgreSQL JDBC, Spring JDBC, application Flyway/Liquibase migrations.
- `org.testcontainers:junit-jupiter` and `org.testcontainers:postgresql`.
- No Kafka module needed in tests solely verifying CSV → DB.

Spring Boot 3.x typically provides batch auto-configuration via starters/dependencies and `spring.batch.job.enabled` to control startup auto-run. In tests calling `JobLauncher` manually, disable auto-run so jobs do not process files before fixtures are ready.

### 20.2. A Test Class with Broker Out of Scope

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@Tag("batch")
@Testcontainers
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false",
    "spring.batch.jdbc.initialize-schema=always",
    "app.import.scheduler.enabled=false"
})
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class EnrollmentImportJobIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired JobLauncher launcher;

    @Autowired
    @Qualifier("enrollmentImportJob")
    Job job;

    @Autowired JdbcTemplate jdbc;

    @TempDir Path tempDir;

    // Test methods in the following section.
}
```

**Conditions:** PostgreSQL Testcontainer requires a compatible Docker/engine; Flyway/Liquibase creates application tables while `spring.batch.jdbc.initialize-schema=always` relies on Boot-managed initialization compatible with the framework version to create Batch metadata. If project migrations also manage Batch tables, **do not run both schema creation mechanisms simultaneously**. Actual configuration must be consistent and verified on Spring context startup.

`@DirtiesContext(AFTER_CLASS)` prevents a context holding a datasource to a stopped PostgreSQL container from being cached across subsequent classes. In large suites, you can substitute a container living alongside the context/suite; never put `@DirtiesContext` on every method just to clean fixtures.

### 20.3. Positive Test: CSV → Database

```java
@Test
void importsCsvIntoCommittedPostgresRows() throws Exception {
    Path input = tempDir.resolve("enrollments.csv");
    Files.writeString(input, """
        externalId,userId,courseId,registeredAt
        enr-001,11111111-1111-4111-8111-111111111111,22222222-2222-4222-8222-222222222222,2027-03-01T08:00:00Z
        enr-002,33333333-3333-4333-8333-333333333333,44444444-4444-4444-8444-444444444444,2027-03-01T08:01:00Z
        """, StandardCharsets.UTF_8);

    UUID importId = UUID.randomUUID();
    JobParameters parameters = new JobParametersBuilder()
        .addString("importId", importId.toString())
        .addString("inputFile", input.toAbsolutePath().toString())
        .addString("sourceSystem", "partner-A")
        .toJobParameters();

    JobExecution execution = launcher.run(job, parameters);
    assertThat(execution.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);

    Integer count = jdbc.queryForObject(
        """
        SELECT count(*) FROM enrollments
        WHERE source_system = ?
          AND external_id IN (?, ?)
        """,
        Integer.class,
        "partner-A", "enr-001", "enr-002");
    assertThat(count).isEqualTo(2);

    var rows = jdbc.queryForList(
        """
        SELECT external_id, user_id, course_id
        FROM enrollments
        WHERE source_system = ?
          AND external_id IN (?, ?)
        ORDER BY external_id
        """,
        "partner-A", "enr-001", "enr-002");

    assertThat(rows).hasSize(2);
    assertThat(rows.get(0).get("external_id"))
        .isEqualTo("enr-001");
    assertThat(rows.get(1).get("external_id"))
        .isEqualTo("enr-002");
}
```

This test assumes `sourceSystem` is bound by the processor from the job parameter, schema/migrations match Section 6, and the writer uses the real datasource. With an **asynchronous** `JobLauncher`, await `JobExecution` terminal status via `JobExplorer` or a bounded signal **before asserting**. Never annotate the test method `@Transactional` and assume data committed; querying via JDBC after the job returns in a separate transaction is a more trustworthy oracle.

### 20.4. Asserting Counters and Outbox When In Contract

```java
var steps = execution.getStepExecutions();
assertThat(steps).hasSize(1);
var step = steps.iterator().next();
assertThat(step.getReadCount()).isEqualTo(2);
assertThat(step.getWriteCount()).isEqualTo(2);
assertThat(step.getSkipCount()).isZero();
```

With duplicate/upsert `DO NOTHING`, **write count does not guarantee new row count**. A DB oracle is still required. If the use case emits events, query the outbox by `importId`/`aggregateId` and assert exact business changes rather than inferring published event counts from `readCount`.

### 20.5. `@SpringBatchTest` Is Optional

`@SpringBatchTest` provides `JobLauncherTestUtils`, `JobRepositoryTestUtils`, and other Spring Batch Test utilities suited for running jobs/steps or cleaning metadata when needed. However, configurations with multiple `Job` beans must specify the target `Job`; avoid letting test utilities pick another job automatically. In tests preserving metadata for restart, **never clean `JobRepository` between failure and restart**.

`@SpringBatchTest` does not turn a mock test into an integration test; DB/broker boundaries are determined by real configuration, data, and assertions.

## 21. Failure Injection: Testing Rollback of a Chunk

### 21.1. Do Not Just Mock the Writer to Throw

Mocking a writer to throw tests Job/Step flow, yet **does not verify PostgreSQL rollback**. To prove SQL rollback, use a real DB and a controlled error: e.g., a constraint violation on a row mid-chunk, or a fault hook right before commit per transaction semantics.

### 21.2. Chunk Size Two Scenario

```text
Given:
  File has enr-001, enr-002, enr-003, enr-004, enr-005.
  Chunk size = 2; DB is clean for these external IDs.
  Fault triggers when processing enr-003 on first execution,
  policy does not skip and does not recover via retry.

When: Job runs.

Then:
  JobExecution FAILED.
  PostgreSQL has enr-001, enr-002 committed.
  No enr-003/004/005.
  No outbox events for uncommitted rows.
  Metadata/ExecutionContext permits restarting the same run.
```

With an error in the reader/processor of a new chunk, earlier chunks may already have committed. If a different transaction or cleanup tasklet deletes committed data, results differ; tests must reflect actual policy.

### 21.3. Restarting Without Duplicates

After disabling the fault:

```java
JobExecution restarted =
    launcher.run(job, sameIdentifyingParameters);

assertThat(restarted.getStatus())
    .isEqualTo(BatchStatus.COMPLETED);

Integer uniqueKeys = jdbc.queryForObject(
    """
    SELECT count(*) FROM enrollments
    WHERE source_system = 'partner-A'
      AND external_id IN (
          'enr-001', 'enr-002', 'enr-003', 'enr-004', 'enr-005'
      )
    """,
    Integer.class);
assertThat(uniqueKeys).isEqualTo(5);
```

`sameIdentifyingParameters` is the exact `JobParameters` **used by the FAILED execution**, not a fresh set with a different timestamp. Tests should assert row values, outbox event counts, read positions/checkpoints, and side effects after restart, because unique constraints can mask a reader restarting from the beginning.

### 21.4. When a Job Allows Skips

If policy skips 1 malformed record, another test must check:

- Step `COMPLETED` with accurate `readCount`, `skipCount`, `writeCount`.
- Reject report contains external ID and reason (without leaking PII).
- DB contains no bad row.
- Exceeding `skipLimit` causes job `FAILED` and proper chunk rollback.

Do not conflate **intentionally skipped items** with **filtered items**; they have different counters and business meanings.

## 22. Handling DB Committed Yet File Output/Publish Failed

This is a difficult recovery case: the database holds the new results, yet the CSV report was not published or the broker has not received the event.

### States to Model

| DB State | Temp File | Final File | Broker | Expected Reaction |
| --- | --- | --- | --- | --- |
| Input accepted | Not yet | Not yet | Not published | Job can start |
| Partial chunks committed | Possibly writing | Not yet | Outbox awaiting publish | Restart from checkpoint |
| DB `COMPLETED` | Temp complete | Not yet | Outbox unpublished | Recovery publishes file and outbox |
| DB `COMPLETED` | Moved | Exists | Outbox published | Workflow ends after verification |
| DB `FAILED` | Incomplete temp | Absent | No rollback events published | Cleanup/resume per policy |

Do not use `JobExecution.COMPLETED` as the sole status of **the entire workflow** if report publication/notification occurs after the job finishes. Use an application-level state machine (`PROCESSING`, `DB_COMMITTED`, `FILE_PUBLISHED`, `EVENT_PUBLISHED`) with idempotent transitions, or design step/job flows where every state is explicitly persisted/recovered.

### Testing the Failure Window

A test can inject an error **after closing the temp file yet before the atomic move**; assert:

1. Final file does not exist yet.
2. Temporary file carries manifest/`importId` and is cleaned up or retried per policy.
3. No half-written final file is created during retries.
4. When recovery runs, the final file contains accurate data and checksum.
5. Already-published events are not re-sent outside idempotency policy.

If the filesystem does not support atomic moves, tests must verify an alternative protocol (manifest ready marker, versioned object keys, two-phase file handoff) instead of silently falling back to a non-atomic copy.

## 23. Batch-Triggering API: 202 Does Not Mean Processing Finished

An HTTP endpoint may accept an import request:

```http
POST /api/imports HTTP/1.1
Content-Type: application/json

{"fileKey":"staging/partner-a/file-001.csv"}
```

A reasonable response for an asynchronous workflow:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/imports/81c8b695-d49a-4ce1-bcaf-61a4ff08ad62

{"importId":"81c8b695-d49a-4ce1-bcaf-61a4ff08ad62","status":"ACCEPTED"}
```

`202 Accepted` only confirms the request was accepted per contract; it does **not** prove the import is `COMPLETED`. Clients can call `GET /api/imports/{importId}` or subscribe to SSE to track progress; status APIs must read consistent `job`/`import_runs` data rather than a singleton variable residing on one instance.

### Testing API + Job with Two Oracles

1. Send a request to the real controller via MockMvc or a dynamic HTTP port.
2. Assert `202`, `Location`, and non-null `importId`; invalid input returns 4xx.
3. Wait for `import_runs`/`JobExecution` terminal status via Awaitility/`JobExplorer` with a deadline.
4. Query PostgreSQL to confirm committed enrollments/outbox matching `importId`.
5. If Kafka/RabbitMQ is in scope, verify broker records and consumer side effects by correlation ID.

Do not use `@WebMvcTest` with `@MockitoBean ImportJobStarter` and claim jobs/chunks/databases were integrated. That is only a controller slice test—still useful for request validation, yet a different boundary.

## 24. Shared Resources and Concurrent Processing: Preventing Two Jobs from Overwriting Each Other

In CI or production, two batch executions may run simultaneously:

- Two different import batches writing to the same `enrollments` table.
- Two workers both receiving the same `importId` due to broker redelivery.
- Two scheduled instances scanning the same staging folder.
- An export job reading the table while an import is committing chunks.
- Two test classes sharing a Kafka group/queue/file path or static `JobRepository`.

### 24.1. Three Levels of Isolation

| Level | Strategy | What to Check |
| --- | --- | --- |
| Job identity | Identifying `JobParameters`/`importId`, unique claim row | No two uncontrolled executions for the same business run |
| Data/business key | Unique constraint + upsert/versioning | No duplicate enrollments/events |
| Resources | Independent file paths/DB schemas/topics/groups | No interference from other test fixtures |

`JobRepository` only manages Spring Batch identity and execution metadata; it does not automatically create a distributed lock for arbitrary file paths or entities. If jobs A and B have different `importId`s yet touch the same source file or business keys, a business-layer duplicate policy is needed.

### 24.2. Concurrent Claim Test

A race test can use `CountDownLatch`/barriers:

```text
Given: Two workers both receive ImportRequested(importId=X).
When: Both attempt to claim X at nearly the same instant.
Then: One worker wins processing rights per unique/lock policy.
And: No two active JobExecutions produce double side effects.
And: The losing worker returns ALREADY_RUNNING/ALREADY_ACCEPTED
     or equivalent status per contract.
```

Do not solve the test with `synchronized` on an object in the same JVM and claim multi-instance safety: in-JVM locks do not coordinate two application processes. Use database unique/compare-and-set, leases/fencing tokens, or distributed scheduler locks matching the architecture; multi-instance tests must run against the same PostgreSQL/broker.

### 24.3. Do Not Wipe Shared Data in @BeforeEach

`TRUNCATE enrollments CASCADE` in test A can destroy parallel test B's fixtures. Prefer isolated `importId`/source keys/UUIDs and ownership-based cleanup. For unnamespaced tables, dedicate a separate schema/database per test class or disable parallelism intentionally.

### 24.4. Input Files Must Be Immutable for Restart

A path may stay the same while its contents were overwritten by another import. Store SHA-256 hashes/sizes/mtimes or immutable snapshots; on restart, compare against the manifest before using line-number checkpoints. Tests should intentionally mutate file contents between `FAILED` and restart and verify the system rejects/recovers per policy rather than silently reading line 3 of a different file.

## 25. Batch Processing with Database Data Sources

Not every batch starts from a file. Jobs read records from PostgreSQL:

- Cleaning up expired `import_runs`.
- Generating reports from committed enrollment states.
- Recomputing projections from outbox/event logs.
- Processing remaining retryable commands.

### 25.1. Paging/Cursor Readers

Spring Batch offers readers such as JDBC cursor/paging and JPA paging. They differ across:

| Property | Cursor Reader | Paging Reader |
| --- | --- | --- |
| Model | Holds open result set/cursor | Queries pages |
| Connections | May hold connection long | Split per page/query |
| Consistency snapshot | Depends on isolation/transaction and driver | Depends on ordering/paging key and concurrent writes |
| Restart | `ItemStream`/checkpoint | Page/position/checkpoint per reader |
| Risk | Long-lived transaction/connection | Offset pagination can repeat/skip if data changes |

If the source is updated mid-read, `OFFSET/LIMIT` paging on an unstable sort key can skip or duplicate rows. Keyset pagination or contract-defined snapshots/cursors may be better suited. Tests should inject concurrent inserts/updates and prove no critical records are lost.

### 25.2. Snapshot Point-in-Time

An export report may require an "as of" state. Running multiple chunks under `READ COMMITTED` does not automatically give a consistent job-wide snapshot: rows can mutate between queries. If the business requires a point-in-time snapshot, design isolation levels, event version cutoffs, or snapshot tables. Never claim a report is consistent merely because each chunk ran in a transaction.

### 25.3. N+1 Queries and DB Load

A processor querying a repository once per row can create N+1 queries. Performance tests can measure query counts and throughput on larger fixtures, kept separate from small functional tests. Never rely on absolute wall-clock duration on shared CI as sole evidence; compare SQL call counts, memory, and throughput relative to calibrated thresholds.

## 26. Distinguishing Three Completion Types When Using Brokers

An import may follow this path:

```mermaid
sequenceDiagram
    participant API as Import API
    participant Batch as Spring Batch
    participant DB as PostgreSQL
    participant Pub as Outbox publisher
    participant Broker as Kafka / RabbitMQ
    participant Consumer as Downstream worker
    API->>Batch: Start import
    Batch->>DB: Commit enrollments + outbox
    DB-->>Batch: Commit success
    Batch-->>API: Job status COMPLETED
    Pub->>DB: Read pending outbox
    Pub->>Broker: Publish event
    Broker-->>Pub: Broker confirmation
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Apply business effect
    Note over API,Consumer: Job completed != broker ack != consumer applied
```

**Completion A – Batch:** Job/Step `COMPLETED`, database state reached target.

**Completion B – Messaging:** Broker confirmed the record per producer configuration; outbox publisher updated publish state where applicable.

**Completion C – Consumer:** Downstream service received, processed idempotently, and committed business effects.

Testing A does not prove B/C. A suite should have layered tests plus representative cross-system scenarios where failures affect business outcomes.

### Observing from the Consumer Side

With Kafka, a consumer group has committed offsets, yet offset commit does not prove the downstream DB committed accurately if the container acks too early. With RabbitMQ, an acked message does not prove the DB action succeeded if code acks before the business transaction. The strongest oracle is the **committed business side effect** tied to the right `eventId`, combined with metadata/acks when testing protocol behavior.

## 27. Running in CI: Speed, Resources, and Repeatability

### 27.1. Layering Tests

| Group | Suggested Frequency | Scope |
| --- | --- | --- |
| Unit processor/validator | Every PR | Invalid rows, deterministic mapping, filtering |
| Reader/file integration | Every PR | UTF-8, CSV dialect, headers, EOF, and malformed data |
| JDBC writer integration | Every PR/CI integration | PostgreSQL constraints, upserts, transactions |
| Full Spring Batch + PostgreSQL | CI integration | Job/Step metadata, commits, restarts, counters |
| Broker publisher/consumer | CI integration | Kafka/RabbitMQ topology, serialization, acks, DLQ |
| File publication and recovery | CI integration | Temp/final paths, checksums, crash windows |
| Load/soak/fault injection | Dedicated schedule | Large datasets, broker outages, multi-instance races |

Do not force every commit to run multi-million-row jobs when a small fixture catches contract defects. Isolate benchmarks/soak tests onto dedicated CI resources. Never drop restart/idempotency tests from the pipeline, as they govern core batch quality.

### 27.2. JUnit Tags and Test Tasks

```java
@Tag("integration")
@Tag("batch")
@Tag("postgres")
class EnrollmentImportJobIT {
    // ...
}
```

JUnit tags only categorize; Gradle/Maven tasks must be configured to discover and execute the right suites. CI reports must show executed, skipped, and failed test counts—not merely `BUILD SUCCESSFUL`.

### 27.3. Container Images and Resources

- Pin Testcontainers and PostgreSQL/Kafka/RabbitMQ image versions per policy.
- Use mapped ports/container bootstrap URLs; never hardcode `localhost:5432/9092/5672`.
- Ensure CI runners have a Docker-compatible engine and adequate memory/CPU/disk.
- Never reuse production/staging service containers for destructive test fixtures.
- Clean up temporary files, container resources, and database namespaces by ownership.
- If container reuse is enabled, verify test isolation; reuse does not equal a clean fresh database.

### 27.4. Prevent Unexpected Scheduler Runs in CI

When a Spring context contains `@Scheduled` jobs or Kafka listeners, they can trigger side effects before tests register stubs or seed fixtures. Use test profiles/`@ConditionalOnProperty` to enable only background processes within scope. When testing a scheduler itself, enable only that trigger and control clocks/readiness.

### 27.5. Secrets and Sensitive Data

Fixtures must use synthetic user/course IDs with no real PII. Do not print entire CSVs containing personal data on parse errors. Mask broker credentials, DB passwords, access tokens, and webhook secrets in logs/CI artifacts. Record only row numbers, `importId`/`eventId`, and debuggable error codes.

## 28. Failure Matrix: Catching "Green Tests, Red Production"

| Symptom | Common Cause | First Evidence to Check |
| --- | --- | --- |
| Job auto-runs on context startup | `spring.batch.job.enabled`/scheduler not disabled | Test profile, startup logs |
| `JobInstanceAlreadyCompleteException` | Re-running same identifying parameters | Job name + parameter identity |
| `JobExecutionAlreadyRunningException` | Execution of same instance already running | Batch metadata, scheduler/job claim |
| Restart runs from start | Metadata/checkpoint lost, reader state disabled, or input changed | `ExecutionContext`, `JobRepository`, file checksum |
| Restart skips rows | Wrong reader cursor, reordered input | Checkpoint/line IDs and file manifest |
| H2 passes yet PostgreSQL fails | Different SQL dialect, constraints, transactions | PostgreSQL Testcontainer migrations |
| `WriteCount=100` yet only 98 new rows | `ON CONFLICT DO NOTHING`/filter logic | SQL row counts and business keys |
| Job `COMPLETED` yet downstream missed event | Outbox publisher didn't run/broker error | Outbox `published_at`, broker journal |
| Kafka send succeeded yet consumer DB lacks row | Listener hasn't processed or tx failed | Consumer logs, DB query by `eventId` |
| Final file missing lines | Writer unclosed/unflushed, renamed too early | File checksum/manifest/row count |
| `.tmp` files remain after failure | Publication crash/recovery didn't clean | Temp folder by `exportId` |
| CSV splits field containing comma | Wrong reader quote/dialect | Raw fixture + parsed object |
| Passes alone, fails in suite | Shared file paths/topics/groups/metadata | `importId`/resource namespaces |
| CI hangs | Async scheduler/launcher lacks timeout | `JobExplorer` status/thread dumps |
| Two instances process same file | Missing claim/lock/fencing | `import_runs` unique/active executions |
| Duplicate event after retry | Publisher re-sent after ack before marking | Outbox `eventId`, consumer idempotency |
| Message routed to DLQ erroneously | Wrong routing key/DLX/ack config | Broker topology/message headers |
| Job committed DB yet export file missing | Non-atomic DB/filesystem | Export state machine, temp files |
| Parse errors yet job `COMPLETED` silently | Overbroad skip/filter, no reject reporting | `StepExecution` skip/filter counts and error report |

### Ordered Triage Workflow

```mermaid
flowchart TD
    A["Batch integration test fails"] --> B{"Did the job start?"}
    B -->|No| C["Check JobParameters, JobRepository,<br/>launcher, scheduler, container startup"]
    B -->|Yes| D{"Did the reader parse input properly?"}
    D -->|No| E["CSV/path/encoding/header/line errors"]
    D -->|Yes| F{"Did chunk DB commit properly?"}
    F -->|No| G["Transaction manager, SQL constraints,<br/>skip/retry/checkpoint"]
    F -->|Yes| H{"Are file publication or outbox/broker accurate?"}
    H -->|No| I["Temp/final file, manifest,<br/>outbox publisher, broker ack"]
    H -->|Yes| J{"Did downstream consumer finish?"}
    J -->|No| K["Group/queue readiness, offset/ack,<br/>consumer DB side effects"]
    J -->|Yes| L["Check oracle and assertion timing"]
```

First pinpoint the **red boundary**, then fix the right layer. If the job failed to start because the same `JobInstance` was already `COMPLETED`, tweaking Kafka matchers helps nothing. If DB committed properly yet the final file is missing, never loosen SQL assertions to mask publication bugs.

### Diagnostics to Preserve on Test Failure

- Job name, `JobInstance` ID, `JobExecution` ID, **masked** identifying parameters.
- Step names, `BatchStatus`/`ExitStatus`, read/write/filter/skip/rollback/commit counts.
- Input file name in test directory, byte size, SHA-256, delimiter/encoding.
- `SQLSTATE`/constraint violation (without logging PII).
- Outbox event IDs/aggregate IDs and publish status.
- Kafka topic/partition/offset/group ID or RabbitMQ exchange/queue/routing key, ack/DLQ reason.
- Correlation ID across API → Job → DB → broker → consumer.
- Spring TestContext logs, Testcontainers startup logs, migration history.

Never dump raw customer input or credentials in exception diagnostics.

## 29. Capstone Practice Exercise

### Problem Statement

Build an integration test suite for enrollment import keyed by `importId`:

```text
Input:
  CSV staged under a path dedicated to importId.
  Each row: externalId, userId, courseId, registeredAt.

Processing:
  Reader + Processor + Writer (chunk size 2).
  PostgreSQL is the source of truth.
  Unique(source_system, external_id).
  Write outbox in the same transaction as new enrollments.

Downstream:
  Kafka topic "enrollment-events" with message key=enrollmentId.
  Consumer projection idempotent by eventId.

Output:
  Summary CSV report via temporary file → final artifact.
  Import state/JobExecution queryable.
```

### Tests to Write

1. **Happy path:** two-row CSV, `JobExecution` `COMPLETED`, DB has exactly two enrollments and matching outbox rows.
2. **Duplicate input:** re-import same `externalId`; creates no extra rows/outbox outside policy.
3. **Malformed row:** invalid UUID; assert skip/fail, row number, and error report per policy.
4. **Constraint failure:** current chunk rolls back; earlier chunk stays committed.
5. **Restart:** intentionally fail on row 3, restart with same identifying parameters, assert five total rows and no duplicate events.
6. **Input changed:** modify CSV between failure and restart; job detects checksum mismatch.
7. **Publish Kafka:** create dedicated topic/consumer group, await assignment, assert broker record has accurate `eventId`/key.
8. **Outbox publish failure:** inject failure after broker ack before mark, rerun publisher, consumer remains idempotent.
9. **File export:** assert final CSV header/rows/checksum; inject failure before rename and test recovery.
10. **Concurrent trigger:** two requests with the same `importId`; only one claim runs per policy.
11. **Scheduler off:** Spring context in tests does not auto-start jobs before fixtures are ready.
12. **Suite isolation:** run two imports in parallel using separate temp dirs without deleting each other's data.

### Sample Given–When–Then Matrix

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `importsValidCsv` | Two-row file, clean DB for IDs | `JobLauncher.run` | `COMPLETED` + two committed rows |
| `rejectsInvalidUuid` | Row with bad `userId` | Job runs | `FAILED`/skip per policy, no bad row |
| `rollsBackCurrentChunk` | First chunk valid, second fails | Job runs | First chunk remains, second absent |
| `restartsFromCheckpoint` | First execution `FAILED` after chunk 1 | Relaunch same params | Job `COMPLETED`, no duplicates |
| `keepsOutboxAtomic` | Writer fails mid-chunk | Job runs | Enrollment/outbox roll back together |
| `publishesToKafka` | Outbox pending, consumer ready | Publisher runs | Broker record accurate, published status updated |
| `replaysWithoutDoubleEffect` | Same `eventId` sent twice | Real consumer processes | Single projection |
| `publishesReportAtomically` | Report staged | Export finalizes | Complete final file |
| `preventsDoubleClaim` | Two workers with same `importId` | Concurrent launch | One valid claim |

### Mutation Checks for Detection Strength

Apply each mutation in a practice branch:

- Drop the unique constraint on `(source_system, external_id)`.
- Generate a fresh `UUID.randomUUID()` per row after restart.
- Make `writeCount` the sole oracle and drop DB queries.
- Call Kafka publish directly inside the chunk before DB commit.
- Add an identifying timestamp on restart.
- Alter the input file between executions while disabling checksum validation.
- Write the final file directly without a temporary path.
- Have two workers use the same output file path.

A strong suite must **fail on the exact violated invariant** when each bug is planted. Restore code and schema after the experiment.

## 30. Self-Assessment Questions

1. How does a `Job` differ from a `Step` and a `chunk`?
2. Why does `BatchStatus.COMPLETED` not suffice to prove a Kafka consumer processed the event?
3. Which values identify a `JobInstance`?
4. Why does adding a fresh timestamp on restart test the wrong goal?
5. What are the roles of `JobRepository` and `ExecutionContext` in restarts?
6. Does a previously committed chunk roll back when a later chunk fails?
7. How do `readCount`/`writeCount` differ from newly inserted DB rows when using `ON CONFLICT DO NOTHING`?
8. How does a processor returning `null` differ from throwing a skippable exception?
9. Why is unlimited `skip(Exception.class)` dangerous?
10. Which CSV errors are missed if tests use only simple ASCII files?
11. Why must input files be immutable or checksummed across restarts?
12. When does `@StepScope` let a reader resolve job parameters?
13. Do file writes and PostgreSQL share an ACID transaction?
14. What does `ATOMIC_MOVE` guarantee, and what does it not guarantee?
15. Why should you not send to Kafka directly inside a JDBC chunk writer?
16. Which failure window does a transactional outbox eliminate, and which duplicate possibility remains?
17. Does a Kafka producer acknowledgment prove downstream DB commit?
18. Does a RabbitMQ ack after launching an async job mean the job is complete?
19. Which signal must you wait for before asserting a consumer processed a message?
20. Why can an application with three instances running `@Scheduled` produce three triggers?
21. Why can `@Transactional` on a JUnit method hide bugs related to real commits?
22. Why does a test pass in isolation yet fail when run in parallel with the suite?
23. With a database paging reader, what bugs can an unstable sort key cause?
24. When should you use PostgreSQL Testcontainers instead of H2?
25. Which oracle proves a batch completed accurately after crash and restart?

## 31. Pre-CI Review Checklist for Batch Integration Tests

- [ ] Clear test boundaries: which files, DB, `JobRepository`, broker, consumer, and API are real.
- [ ] `Job`/`Step`, `JobParameters`, and restart semantics are defined.
- [ ] Input files live inside an authorized staging root; path traversal/symlinks are handled.
- [ ] Fixtures cover UTF-8, delimiters/quotes/headers/line errors per contract.
- [ ] Inputs are immutable or checksum-validated on restart.
- [ ] `@StepScope`/late binding is used properly for readers depending on job parameters.
- [ ] Processors have clear validation, filtering, and rejection policies.
- [ ] Skips/retries are bounded; system exceptions are never swallowed.
- [ ] Chunk transaction manager and real datasource are wired properly.
- [ ] PostgreSQL Testcontainers runs real migrations/constraints when in scope.
- [ ] Spring Batch metadata schema exists with appropriate lifecycle.
- [ ] Tests check `BatchStatus`, `ExitStatus`, and `StepExecution` counters.
- [ ] Independent DB queries verify committed business rows.
- [ ] Never substitute `writeCount` for actual inserted rows under upsert/do-nothing.
- [ ] Chunk rollback and restart are tested with the **same identifying parameters**.
- [ ] Duplicate business keys and database idempotency are tested.
- [ ] Enrollments and outbox share the same DB transaction if required by contract.
- [ ] Outbox publisher is tested against a real broker when messaging is in scope.
- [ ] Topics/queues, group IDs/bindings, and consumer readiness are controlled.
- [ ] Never confuse broker ack with consumer business completion.
- [ ] Retry/DLT/DLQ and duplicate delivery are tested where required.
- [ ] Output files write to staging, verify checksum/row count, and publish via an explicit protocol.
- [ ] Never assume filesystem/HTTP/Kafka/RabbitMQ roll back with PostgreSQL.
- [ ] Fault injection covers windows before/after commit and publication.
- [ ] Schedulers can be disabled in tests; triggers are invoked intentionally.
- [ ] Multi-instance/concurrent imports have claim/lock/idempotency contracts.
- [ ] Tests use isolated `importId`, `eventId`, file paths, and topic/group namespaces.
- [ ] Never `TRUNCATE`/purge shared resources during parallel test runs.
- [ ] Spring TestContext caching and Testcontainers lifecycles align.
- [ ] All waits on background work have readiness/terminal conditions and finite timeouts.
- [ ] CI actually discovers/executes the right tests, collects logs/counters, and masks secrets/PII.

## 32. Summary

**Batch integration tests do not stop at `JobLauncher` returning or `repository.saveAll` being called.** They must verify continuous behavior from **file or data source → reader/processor/writer → chunk transactions → PostgreSQL/`JobRepository`**, and extend to **file publication or broker/consumer** whenever those boundaries belong to the contract.

Spring Batch provides `Job`/`Step`, chunks, `JobRepository`, checkpoints, and restarts; PostgreSQL Testcontainers verifies constraints and real commits; JUnit/Spring TestContext launches, isolates fixtures, and observes state with timeouts. Yet **files, databases, and brokers do not share one ACID transaction**. That requires idempotent business keys, input immutability, outbox/reconciliation, publication protocols, and testing failure windows.

When designing your suite, distinguish **job completed**, **database committed**, **file published**, **broker acknowledged**, and **consumer applied**. Place independent oracles at each milestone, test rollback/restart/duplicates, control schedulers, and await background tasks with bounded conditions. Combining these principles builds stable batch integration tests capable of catching real operational bugs safely in CI.
