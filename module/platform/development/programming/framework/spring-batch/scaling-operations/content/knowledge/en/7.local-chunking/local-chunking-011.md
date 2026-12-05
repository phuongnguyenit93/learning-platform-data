# Sample Local Chunking and How to Test It in Spring Batch

## Lesson Objectives

In the **Local Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we build a concrete Spring Batch example to understand **read → process → write → commit** and verify results after each run. This forms the required foundation before scaling large workloads via multi-threaded steps, parallel steps, partitioning, or distributed models.

After this lesson, you will be able to:

- Build a `Job` containing a chunk-oriented `Step` running locally and sequentially in one JVM.
- Write `ItemReader`, `ItemProcessor`, and `ItemWriter` with sample data whose expected output can be calculated beforehand.
- Explain the roles of `chunkSize`, transaction manager, `StepExecution`, and `JobRepository`.
- Use **Spring Batch Test** with JUnit 5 to run the job and verify status, counts, and actual committed data.
- Design tests for filtering, rollback, restart, idempotency, input stability, and empty input datasets.
- Know how to measure a baseline, spot bottlenecks, and increase concurrency only after sequential outputs are proven correct.

> **Version and limits:** Examples use **Spring Batch 5.2.x** APIs, Java 17+, compatible Spring Boot 3.x, and H2 2.x for tests. The `MERGE ... KEY(...)` SQL statements use **H2** syntax, not portable SQL for every database. On PostgreSQL, you can use `INSERT ... ON CONFLICT` per business rules. Real deployments must pick compatible dependency versions from the Spring Boot BOM.

## 1. What Is Local Chunking in This Example?

"Local chunking" here describes **chunk-oriented processing executing inside a single JVM**; it is not a dedicated Spring Batch interface or `Step` subclass. In the default setup without a `TaskExecutor`, one chunk is processed at a time within the step.

```mermaid
flowchart LR
    R["JdbcPagingItemReader"] --> P["ItemProcessor"]
    P --> W["JdbcBatchItemWriter"]
    W --> C["Commit transaction"]
    C --> N["Next chunk"]
    N --> R
```

With `chunk(2, transactionManager)`, the framework groups up to two input items to run the processing cycle in one transaction. On the normal path, each chunk:

1. Reads up to two items or hits end of data.
2. Transforms each item; the processor may return `null` to **filter** it out.
3. Writes the remaining output group via `ItemWriter.write(Chunk)`.
4. Commits the transaction and updates metadata/checkpoints per Spring Batch's contract.
5. Repeats until the reader returns `null` (EOF).

Chunk size is the **commit interval**, not a thread count, partition count, or guaranteed JDBC batch size. Commit details at EOF, retry/skip behavior, and checkpoint updates also depend on configuration and internal lifecycle rules, so do not apply one rigid formula to every technical counter.

### Topology of the Sample

```text
Job: localPaymentsJob
  |
  +-- Step: importPayments
        |
        +-- JdbcPagingItemReader<RawPayment>
        |     WHERE business_date = :businessDate ORDER BY id
        |
        +-- ItemProcessor<RawPayment, ReadyPayment>
        |     eligible=false => filter; eligible=true => net=amount*0.98
        |
        +-- JdbcBatchItemWriter<ReadyPayment>
              H2 MERGE by (business_date, payment_id)
```

Everything executes inside **one `StepExecution`** of the `importPayments` step. There is no `TaskExecutor`, `Partitioner`, `PartitionHandler`, or out-of-JVM worker process yet.

## 2. Defining Input Data and Expected Results

Suppose the source holds six payments for business date `2026-11-25`; one payment is excluded due to `eligible=false`. The simulated fee is 2% of gross amount; `net_amount = gross_amount × 0.98`, rounded to two decimal places using `HALF_EVEN`.

| ID | Currency | Gross amount | Eligible | Expected net |
| --- | --- | ---: | --- | ---: |
| 1 | USD | 100.00 | true | 98.00 |
| 2 | USD | 70.00 | true | 68.60 |
| 3 | VND | 50.00 | false | *Filtered — not written* |
| 4 | USD | 25.00 | true | 24.50 |
| 5 | VND | 80.00 | true | 78.40 |
| 6 | USD | 20.00 | true | 19.60 |

**Expected invariants:**

| Check | Value |
| --- | ---: |
| `StepExecution.readCount` | 6 |
| `StepExecution.filterCount` | 1 |
| `StepExecution.writeCount` | 5 |
| Total `payment_result` rows for this date | 5 |
| Target rows with `payment_id=3` | 0 |
| Sum of `net_amount` across 5 written rows | 289.10 |

These figures follow from **this sample's specific data and configuration**, not a universal formula across all readers/writers. `writeCount` represents items recorded by the framework via the writer, whereas **newly inserted rows** must be checked in the database, especially when using upserts.

> **Currency note:** Summing amounts across currencies in this sample is solely for mechanical test verification. In a real financial system, **never add different currencies into one business total**. Compare per currency, or convert using a defined exchange rate/snapshot. The value 289.10 here is purely an arithmetic checksum of the fixture data.

## 3. Minimum Dependencies

For a Spring Boot 3.x application compatible with Spring Batch 5.2.x, typical dependencies are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-batch</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.batch</groupId>
        <artifactId>spring-batch-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The Spring Boot BOM/parent selects compatible versions; **never mix Spring Batch 5.x and 6.x** on the same classpath. Real projects also include the production database driver and migrations for Spring Batch metadata and business tables.

Minimal application entry point:

```java
@SpringBootApplication
public class LocalChunkingApplication {
    public static void main(String[] args) {
        SpringApplication.run(LocalChunkingApplication.class, args);
    }
}
```

Place `LocalChunkingApplication` in the root package containing configuration classes so Spring Boot scans the beans. The `@Bean` methods in Sections 5–8 belong in a configuration class, for example:

```java
@Configuration
public class LocalPaymentJobConfig {
    // Place @Bean methods rawPaymentReader, paymentProcessor,
    // paymentWriter, importPaymentsStep, and localPaymentsJob here.
}
```

When assembling the project, replace the comment with the `@Bean` methods below; do not declare duplicate beans with the same name. Code blocks represent separate classes/records (requiring proper Java/Spring Batch imports); do not paste all `public` types into a single Java file.

## 4. Schema for the H2 Test

There are two tables: a source table and a target table. H2 suits fast integration tests; never use H2-specific quirks to infer production PostgreSQL/Oracle semantics.

```sql
CREATE TABLE IF NOT EXISTS raw_payment (
    id             BIGINT PRIMARY KEY,
    business_date  VARCHAR(10) NOT NULL,
    currency       VARCHAR(3) NOT NULL,
    gross_amount   DECIMAL(18, 2) NOT NULL,
    eligible       BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS payment_result (
    business_date  VARCHAR(10) NOT NULL,
    payment_id     BIGINT NOT NULL,
    currency       VARCHAR(3) NOT NULL,
    net_amount     DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (business_date, payment_id)
);

CREATE INDEX IF NOT EXISTS idx_payment_date
    ON raw_payment (business_date, id);
```

The `PRIMARY KEY (business_date, payment_id)` constraint enables testing idempotency per date. If multiple logical processing versions for the same business date are allowed to coexist, include `run_key` or `snapshot_version` in the key.

In this sample, the source dataset is treated as **immutable throughout a `JobInstance`**. In production, filtering by `business_date` does not automatically create a job-wide snapshot transaction: rows may be inserted, updated, or deleted during paging. Establish explicit snapshots/watermarks and rules for updates, deletes, and late arrivals.

## 5. Java Model and Pure Transformation

### 5.1. Two Record DTOs

```java
public record RawPayment(
        long id,
        String businessDate,
        String currency,
        BigDecimal grossAmount,
        boolean eligible) {}

public record ReadyPayment(
        String businessDate,
        long paymentId,
        String currency,
        BigDecimal netAmount) {}
```

All components are immutable values in this example; the processor creates a new output without mutating the input. When a record contains mutable lists or entities, inspect shallow immutability and reference ownership.

### 5.2. Filtering and Fee-Calculating Processor

```java
@Bean
ItemProcessor<RawPayment, ReadyPayment> paymentProcessor() {
    BigDecimal multiplier = new BigDecimal("0.98");

    return item -> {
        if (!item.eligible()) {
            return null; // Intentional filter, not an exception skip.
        }

        BigDecimal net = item.grossAmount()
                .multiply(multiplier)
                .setScale(2, RoundingMode.HALF_EVEN);

        return new ReadyPayment(
                item.businessDate(),
                item.id(),
                item.currency().toUpperCase(Locale.ROOT),
                net);
    };
}
```

The processor stores no `currentPayment`, `lastAmount`, or `total` in bean fields. Values exist only for one `process` call. If a chunk rolls back and retries, the same input yields the same output, reducing duplicate side-effect risk.

**Distinguish filtering from skipping:** returning `null` from a processor is normal filtering and increments `filterCount`. Throwing an exception fails the step by default unless explicit fault-tolerance/skip/retry rules apply. Never wrap errors in `try/catch` to silently return `null`, as that turns data or infrastructure failures into silent filters.

## 6. Parameterized Reader with Stable Paging

`JdbcPagingItemReader` reads page by page and tracks state via `ItemStream`. Here `businessDate` comes from `JobParameters`:

```java
@Bean("rawPaymentReader")
@StepScope
JdbcPagingItemReader<RawPayment> rawPaymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['businessDate']}") String businessDate) {

    return new JdbcPagingItemReaderBuilder<RawPayment>()
            .name("rawPaymentReader")
            .dataSource(dataSource)
            .selectClause("""
                SELECT id, business_date, currency,
                       gross_amount, eligible
                """)
            .fromClause("FROM raw_payment")
            .whereClause("WHERE business_date = :businessDate")
            .parameterValues(Map.of("businessDate", businessDate))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .pageSize(2)
            .rowMapper((rs, index) -> new RawPayment(
                    rs.getLong("id"),
                    rs.getString("business_date"),
                    rs.getString("currency"),
                    rs.getBigDecimal("gross_amount"),
                    rs.getBoolean("eligible")))
            .build();
}
```

Notable points:

- `@StepScope` enables late binding of `businessDate` when the step runs, rather than when Spring builds the `ApplicationContext`.
- `name("rawPaymentReader")` names the reader's state key in `ExecutionContext`.
- `sortKeys(Map.of("id", Order.ASCENDING))` orders paging by `id`; the sort key must be unique so pages never drop or duplicate rows.
- `pageSize(2)` is purely for easy step-by-step observation—**not** a recommendation for large datasets.
- Spring Batch must invoke the reader's `open/update/close` lifecycle for proper checkpointing; declaring the concrete return type ensures the `@StepScope` proxy exposes `ItemStream` contracts.
- Even when running locally and sequentially, fixing the input set and choosing a proper sort key remain necessary for safe restarts.

In a multi-threaded step, `@StepScope` **does not give each thread its own reader** within the same `StepExecution`. This pattern targets sequential chunking first; do not attach a `TaskExecutor` to it without auditing thread safety and checkpoints.

## 7. Idempotent Writer via H2 `MERGE`

Each output item is upserted by `(business_date, payment_id)`:

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<ReadyPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ReadyPayment>()
            .dataSource(dataSource)
            .sql("""
                MERGE INTO payment_result
                    (business_date, payment_id, currency, net_amount)
                KEY (business_date, payment_id)
                VALUES (:businessDate, :paymentId, :currency, :netAmount)
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                        .addValue("businessDate", item.businessDate())
                        .addValue("paymentId", item.paymentId())
                        .addValue("currency", item.currency())
                        .addValue("netAmount", item.netAmount()))
            .build();
}
```

**Why use `MERGE`?** If an item is written again due to retry, restart, or deliberate test replay, the target keeps only one row per key. Replaying the same item/business date produces the same final data.

This provides **DB row-level** idempotency; it does not automatically ensure the reader never drops items, that source data stays immutable, or that out-of-DB events (APIs, emails, queues) fire once. H2 `MERGE ... KEY` is vendor-specific syntax. When moving to PostgreSQL, use `INSERT ... ON CONFLICT (...) DO UPDATE ...` and consider version conditions.

If you need real inserted-row business counts, query the target table. `StepExecution.writeCount` counts items passed through the writer; when `MERGE` updates an existing row, `writeCount` does not mean "newly inserted rows."

## 8. Building the Step, Job, and Transaction

### 8.1. Sequential Step with Commit Interval 2

```java
@Bean("importPaymentsStep")
Step importPaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("rawPaymentReader")
        ItemStreamReader<RawPayment> reader,
        ItemProcessor<RawPayment, ReadyPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<ReadyPayment> writer) {

    return new StepBuilder("importPayments", jobRepository)
            .<RawPayment, ReadyPayment>chunk(2, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

This configuration omits `taskExecutor(...)`; chunks run sequentially by default. `chunk(2, transactionManager)` creates chunk transactions using the passed transaction manager. When the writer shares the `DataSource` and matching transaction manager, DB writes in a failed chunk roll back.

There is no need for `@JobScope` on the step. Components needing late binding (such as the reader) use `@StepScope`; the `Step` bean defines the processing pipeline.

### 8.2. Job

```java
@Bean("localPaymentsJob")
Job localPaymentsJob(
        JobRepository jobRepository,
        @Qualifier("importPaymentsStep") Step importStep) {

    return new JobBuilder("localPaymentsJob", jobRepository)
            .start(importStep)
            .build();
}
```

The job name and **identifying `JobParameters`** identify a `JobInstance`. Here `businessDate` is the identifying parameter. To reprocess the same business date after a job is `COMPLETED`, define an **explicit new `JobInstance` policy** (e.g., an identifying version parameter) and separate or rebuild target data per business rules. Never tamper with metadata manually just to "re-run."

### 8.3. Test Runtime Configuration

In Spring Boot tests, you can supply properties directly on the annotation:

```java
@SpringBatchTest
@SpringBootTest(
    classes = LocalChunkingApplication.class,
    properties = {
        "spring.batch.job.enabled=false",
        "spring.batch.jdbc.initialize-schema=always",
        "spring.datasource.url=jdbc:h2:mem:chunkdemo;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver"
    })
class LocalChunkingIntegrationTest {
    // See Section 9.
}
```

`spring.batch.job.enabled=false` prevents Spring Boot from auto-launching the job at `ApplicationContext` startup before tests seed fixtures. `spring.batch.jdbc.initialize-schema=always` creates the Spring Batch metadata tables. Use a different setting in projects managing migrations/batch schemas explicitly.

## 9. Integration Testing with Spring Batch Test and JUnit 5

The test goal is verifying **both framework metadata and committed DB state**—not merely asserting `JobExecution.getStatus() == COMPLETED`.

### 9.1. Seeding Fixtures with `JdbcTemplate`

```java
@Autowired JobLauncherTestUtils jobLauncherTestUtils;
@Autowired JobRepositoryTestUtils jobRepositoryTestUtils;
@Autowired JdbcTemplate jdbc;

@BeforeEach
void prepareData() {
    // Run only against a dedicated H2 test database.
    jobRepositoryTestUtils.removeJobExecutions();

    jdbc.execute("""
        CREATE TABLE IF NOT EXISTS raw_payment (
            id BIGINT PRIMARY KEY,
            business_date VARCHAR(10) NOT NULL,
            currency VARCHAR(3) NOT NULL,
            gross_amount DECIMAL(18,2) NOT NULL,
            eligible BOOLEAN NOT NULL
        )
        """);

    jdbc.execute("""
        CREATE TABLE IF NOT EXISTS payment_result (
            business_date VARCHAR(10) NOT NULL,
            payment_id BIGINT NOT NULL,
            currency VARCHAR(3) NOT NULL,
            net_amount DECIMAL(18,2) NOT NULL,
            PRIMARY KEY (business_date, payment_id)
        )
        """);

    jdbc.update("DELETE FROM payment_result");
    jdbc.update("DELETE FROM raw_payment");

    String sql = """
        INSERT INTO raw_payment
        (id, business_date, currency, gross_amount, eligible)
        VALUES (?, ?, ?, ?, ?)
        """;

    String day = "2026-11-25";
    jdbc.update(sql, 1L, day, "USD", new BigDecimal("100.00"), true);
    jdbc.update(sql, 2L, day, "USD", new BigDecimal("70.00"), true);
    jdbc.update(sql, 3L, day, "VND", new BigDecimal("50.00"), false);
    jdbc.update(sql, 4L, day, "USD", new BigDecimal("25.00"), true);
    jdbc.update(sql, 5L, day, "VND", new BigDecimal("80.00"), true);
    jdbc.update(sql, 6L, day, "USD", new BigDecimal("20.00"), true);
}
```

This `@BeforeEach` lives inside `LocalChunkingIntegrationTest` from Section 8.3. It creates business tables inline so you do not need a separate `schema.sql` file. In real projects, use Flyway/Liquibase or dedicated fixture scripts; never call `removeJobExecutions()` on a production repository.

### 9.2. Creating Stable `JobParameters`

```java
private JobParameters jobParameters() {
    return new JobParametersBuilder()
            .addString("businessDate", "2026-11-25", true)
            .toJobParameters();
}
```

`businessDate` is **identifying**. Once that `JobInstance` is `COMPLETED`, launching again with identical identifying parameters will not start a second execution of the same instance.

### 9.3. Asserting `JobExecution`, `StepExecution`, and Target Data

```java
@Test
void processesAndFiltersPayments() throws Exception {
    JobExecution execution =
            jobLauncherTestUtils.launchJob(jobParameters());

    assertEquals(BatchStatus.COMPLETED, execution.getStatus());

    StepExecution step = execution.getStepExecutions().stream()
            .filter(s -> s.getStepName().equals("importPayments"))
            .findFirst()
            .orElseThrow();

    assertEquals(BatchStatus.COMPLETED, step.getStatus());
    assertEquals(6L, step.getReadCount());
    assertEquals(1L, step.getFilterCount());
    assertEquals(5L, step.getWriteCount());

    Long storedRows = jdbc.queryForObject("""
        SELECT COUNT(*) FROM payment_result
        WHERE business_date = ?
        """, Long.class, "2026-11-25");
    assertEquals(5L, storedRows);

    Long invalidRows = jdbc.queryForObject("""
        SELECT COUNT(*) FROM payment_result
        WHERE business_date = ? AND payment_id = ?
        """, Long.class, "2026-11-25", 3L);
    assertEquals(0L, invalidRows);

    BigDecimal storedTotal = jdbc.queryForObject("""
        SELECT SUM(net_amount) FROM payment_result
        WHERE business_date = ?
        """, BigDecimal.class, "2026-11-25");

    assertNotNull(storedTotal);
    assertEquals(
            0,
            new BigDecimal("289.10").compareTo(storedTotal));
}
```

Why use `BigDecimal.compareTo` instead of `equals`? `BigDecimal.equals` compares scale too; a `DECIMAL(18,2)` column or JDBC driver might return a numerically equal value with a different scale. `compareTo == 0` checks numeric equality.

**Business assertions should separate currencies:** In real products, assert `USD = 210.70` and `VND = 78.40` separately rather than summing across currencies. Additional check example:

```java
BigDecimal usd = jdbc.queryForObject("""
    SELECT SUM(net_amount)
    FROM payment_result
    WHERE business_date = ? AND currency = ?
    """, BigDecimal.class, "2026-11-25", "USD");

assertEquals(0, new BigDecimal("210.70").compareTo(usd));
```

### 9.4. Expecting a `COMPLETED` `JobInstance` Cannot Re-Launch

```java
@Test
void doesNotLaunchCompletedInstanceTwice() throws Exception {
    JobParameters parameters = jobParameters();

    JobExecution first = jobLauncherTestUtils.launchJob(parameters);
    assertEquals(BatchStatus.COMPLETED, first.getStatus());

    assertThrows(
            JobInstanceAlreadyCompleteException.class,
            () -> jobLauncherTestUtils.launchJob(parameters));
}
```

This is **standard `JobRepository` behavior** when attempting to re-launch an already-completed `JobInstance`, not a reader/writer bug. Because `@BeforeEach` cleared metadata beforehand, this test starts with a clean repository. Never treat changing a random `run.id` as a "restart"—changing identifying parameters creates a **different `JobInstance`**.

### 9.5. Empty Input Case

```java
@Test
void completesWithEmptyInput() throws Exception {
    jdbc.update("DELETE FROM raw_payment");

    JobExecution execution =
            jobLauncherTestUtils.launchJob(jobParameters());

    assertEquals(BatchStatus.COMPLETED, execution.getStatus());

    StepExecution step = execution.getStepExecutions().iterator().next();
    assertEquals(0L, step.getReadCount());
    assertEquals(0L, step.getWriteCount());

    Long rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM payment_result", Long.class);
    assertEquals(0L, rows);
}
```

Depending on business rules, empty input may be valid or signal an upstream failure. The sample lets the job end `COMPLETED`; in production, you may add a validation step to fail if at least N records are expected.

## 10. Deliberate Testing of Transaction Rollback and Restart

The happy path only verifies execution when **no errors occur**. A production chunk-oriented job must be tested when the writer fails after one or more chunks have already committed.

### 10.1. Fail-Once Scenario

With `chunk(2)`, six inputs, and one filtered item:

1. The first chunk reads items 1 and 2 and commits two target rows.
2. The next chunk reads 3 and 4; item 3 is filtered.
3. The test writer **throws once** upon seeing output item 4, before delegating the chunk write.
4. The first job run finishes `FAILED`; rows from the previously committed chunk remain.
5. Re-launch with the **same identifying `JobParameters`** once the writer no longer throws.
6. Spring Batch uses `JobRepository`/reader checkpoints to resume; final output must hold all five valid payments with no duplicates and no missing rows.

A writer decorator simulating failure **in a test profile**:

```java
final class FailOnceOnPaymentWriter
        implements ItemWriter<ReadyPayment> {

    private final ItemWriter<ReadyPayment> delegate;
    private final AtomicBoolean shouldFail;

    FailOnceOnPaymentWriter(
            ItemWriter<ReadyPayment> delegate,
            AtomicBoolean shouldFail) {
        this.delegate = delegate;
        this.shouldFail = shouldFail;
    }

    @Override
    public void write(Chunk<? extends ReadyPayment> chunk)
            throws Exception {

        boolean includesPayment4 = chunk.getItems().stream()
                .anyMatch(item -> item.paymentId() == 4L);

        if (includesPayment4
                && shouldFail.compareAndSet(true, false)) {
            throw new IllegalStateException("Injected test failure");
        }

        delegate.write(chunk);
    }
}
```

How to use it in tests:

- Create an `AtomicBoolean(true)` in test configuration spanning **both launches**.
- Wrap the original `paymentWriter` bean in `FailOnceOnPaymentWriter` and inject the **decorator** into the step instead of the raw writer. Use a test profile and distinct qualifier to avoid circular bean references.
- On the first launch, the writer throws on the chunk containing item 4; on the second launch, the flag has flipped to `false`, so the delegate proceeds normally.
- Never include fault injectors in production config, and never throw an unhandled exception inside the processor to simulate a database commit failure.

**This is an optional test fixture, not wired into the default example config.** To run this test, declare the decorator bean explicitly for tests rather than copying the class and expecting Spring Batch to invoke it automatically.

### 10.2. Assertions After Failure and Restart

Assertion flow (once the test wires the decorator):

```java
JobParameters parameters = jobParameters();

JobExecution first = jobLauncherTestUtils.launchJob(parameters);
assertEquals(BatchStatus.FAILED, first.getStatus());

// Results already committed before failure; check explicitly rather than
// assuming FAILED status means the database must be empty.
Long rowsAfterFailure = jdbc.queryForObject(
        "SELECT COUNT(*) FROM payment_result",
        Long.class);
assertEquals(2L, rowsAfterFailure);

JobExecution second = jobLauncherTestUtils.launchJob(parameters);
assertEquals(BatchStatus.COMPLETED, second.getStatus());

Long rowsAfterRestart = jdbc.queryForObject(
        "SELECT COUNT(*) FROM payment_result",
        Long.class);
assertEquals(5L, rowsAfterRestart);
```

The count `2` after the failure depends specifically on the **fault injection point**, commit interval, and transaction wiring described. If the error is injected after an out-of-transaction side effect, tests must account for that side effect already having happened. Never hard-code `2` across different failure scenarios.

### 10.3. What Else to Verify Beyond `JobStatus`

| Scenario | What to verify |
| --- | --- |
| Writer fails before commit | Writes in the failing chunk roll back within the same transaction |
| Failure after an earlier committed chunk | Earlier chunk data remains; restart does not wipe it accidentally |
| Retry re-processes items | Unique keys / idempotency prevent duplicate side effects |
| Paging reader restart | Resumes at exact checkpoint without skipping due to source mutations |
| Two launches of same `JobInstance` | `FAILED` run can restart; `COMPLETED` run cannot re-launch with same identifying parameters |
| Process killed instead of throwing exception | May require operational recovery of `STARTED`/`UNKNOWN`/abandoned runs per runbook; never edit metadata recklessly |
| Out-of-transaction API/file/message | Idempotency keys/outbox or compensation; DB rollback does not undo external side effects |

## 11. Distinguishing Filter, Skip, Retry, and Rollback

| Mechanism | Trigger | What to test |
| --- | --- | --- |
| **Filter** | `ItemProcessor` returns `null` | `filterCount` increments; item never reaches writer |
| **Skip** | Exception configured in `skip(...)` within `skipLimit(...)` | Failing item bypassed safely; `read/process/writeSkipCount` accurate |
| **Retry** | Exception configured in `retry(...)` within `retryLimit(...)` | Transient error retried; no duplicated data |
| **Rollback** | Chunk transaction aborted on error/rollback policy | Same-transaction DB writes do not persist after rollback |
| **Restart** | Re-launching a failed `JobInstance` via `JobRepository` | Reader restores checkpoint; final output complete |

**Extension snippet** if testing fault tolerance:

```java
new StepBuilder("importPayments", jobRepository)
        .<RawPayment, ReadyPayment>chunk(2, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(DeadlockLoserDataAccessException.class)
        .retryLimit(3)
        .skip(BusinessValidationException.class)
        .skipLimit(5)
        .build();
```

Both exception classes merely illustrate policy setup: `DeadlockLoserDataAccessException` is a Spring DAO exception; `BusinessValidationException` is a hypothetical application-defined exception. Never use `skip(Exception.class)` or unbounded retries to hide all failures. Ensure real skip/retry exceptions are thrown at the right layer and interact properly with the transaction manager.

> Note: Add fault tolerance only when needed; the main sample omits skip/retry so unexpected errors fail the job cleanly for restart testing.

## 12. Checking Metadata and Reconciling Data

Sometimes `JobExecution` reports `COMPLETED` yet outputs are still wrong due to query bugs, business logic bugs, or mutating upstream data. Combine both verification layers.

### 12.1. Metadata Query

```sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

This table holds `StepExecution` counts and status. For a single-step sample and one `JobExecution`, you typically see one row named `importPayments`.

Across restarts, the same `JobInstance` can accumulate **multiple `JobExecution`s and `StepExecution`s**. Never sum `readCount` across all runs to compute unique business items; verify DB results by business key, snapshot/run key, and final state.

### 12.2. Per-Currency Reconciliation

```sql
SELECT currency,
       COUNT(*) AS item_count,
       SUM(net_amount) AS total_amount
FROM payment_result
WHERE business_date = '2026-11-25'
GROUP BY currency
ORDER BY currency;
```

Expected fixture results:

| Currency | Item count | Net total |
| --- | ---: | ---: |
| USD | 4 | 210.70 |
| VND | 1 | 78.40 |

This reports totals cleanly by currency unit, unlike the cross-currency checksum. In production, include business dimensions such as tenant, exchange-rate version, or account as needed.

### 12.3. ID Coverage Reconciliation

```sql
SELECT p.id
FROM raw_payment p
LEFT JOIN payment_result r
  ON r.payment_id = p.id
 AND r.business_date = p.business_date
WHERE p.business_date = '2026-11-25'
  AND p.eligible = TRUE
  AND r.payment_id IS NULL;
```

This query must return **0 rows** when all valid items have been written. Relying solely on `COUNT(*)` could miss one item while duplicating another so counts happen to match without constraints. Reconciling by business key is far stronger.

## 13. Benchmarking Local Chunking: From Correct to Fast

Optimize performance only after correctness tests pass. Sequential local chunking serves as the essential **baseline** for comparing multi-threaded steps, parallel steps, and local/remote partitioning.

### Controlled Experiments to Try

| Experiment | Hold constant | Observe |
| --- | --- | --- |
| `chunkSize` 50 → 200 → 500 | Same snapshot, processor, writer, indexes | Commit count, lock time, CPU, heap, job duration |
| `pageSize` 100 → 500 → 1,000 | Same input and sort key | DB round-trips, memory, restart behavior |
| Change JDBC batch strategy | Same schema and business result | DB throughput, contention, statement time |
| Optimize queries/indexes | Same item set | Read latency, execution plan, pool load |
| Raise threads after safety audit | Same correctness invariants | Throughput, races, restarts, DB saturation |
| Partition by independent ID ranges | Same source and business key | Data skew, metadata overhead, per-partition checkpoints |

Never interpret `chunkSize=1,000` as "a transaction containing exactly 1,000 newly inserted rows": filtering, EOF, skips/retries, and writer upserts alter actual counts. Larger chunks can lower commit overhead while prolonging transactions, increasing memory usage, and raising rollback cost.

### Metrics to Collect

- End-to-end `JobExecution` duration and `importPayments` runtime.
- `readCount`, `filterCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount`.
- CPU, heap allocation/GC, active/pending DB pool connections, query latency, lock waits.
- Actual target row count, missing/duplicate business keys, checksums/totals per currency.
- Recovery duration from job failure to successful restart; amount of reprocessed work.

### Why Is `TaskExecutor` Not Enabled Right Away in the Sample?

A multi-threaded step can invoke the reader and writer across multiple threads within **the same `StepExecution`**. Paging readers hold state; `@StepScope` does not give each thread its own reader. Without proving concurrency and checkpoint safety first, merely adding `.taskExecutor(executor)` can introduce races or drop items when chunks commit out of order.

For truly large workloads, evaluate local partitioning (each partition owns its `StepExecution` and reader state), multi-threaded steps (only when reader/writer have safe concurrent contracts), parallel steps (independent business stages), or remote chunking/partitioning across hosts. Choose based on the bottleneck, not desired thread count.

## 14. Common Issues When Running the Sample

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Job ran before fixture was seeded | Boot auto-launched job at startup | Set `spring.batch.job.enabled=false` in tests |
| Missing table `BATCH_JOB_INSTANCE` error | Spring Batch metadata schema not initialized | Enable initialize-schema for H2 or run proper migrations |
| `@StepScope` reader misses `businessDate` | Bean invoked outside `StepExecution` context or missing `JobParameters` | Launch via `JobLauncher`/TestUtils; verify parameter name |
| Paging reader misses or duplicates rows | Non-unique sort key or source changed mid-paging | Use unique sort key and snapshot/watermark |
| `writeCount` differs from new row count | Writer uses UPSERT or filters/skips ran | Check target table by business key |
| Second job throws `JobInstanceAlreadyCompleteException` | Identical identifying `JobParameters` on an already `COMPLETED` `JobInstance` | Create a deliberate new logical run or reset test repo in isolation |
| Restart produces unexpected data | Source mutated, broken checkpoint, or accidental new `JobInstance` | Keep source/snapshot and identifying parameters stable |
| Writer fails yet target rows exist | Earlier chunk committed or out-of-transaction side effect | Audit transaction boundaries and idempotency |
| Query works on H2, syntax error on PostgreSQL | `MERGE ... KEY(...)` is H2-specific | Write upsert in production dialect |
| Test total differs from expected | Rounding/filtering/fixture mismatch | Compare per item, per currency, and use `BigDecimal.compareTo` |
| Multiple tests hit duplicate keys in same in-memory DB | Shared metadata/fixtures across parallel tests | Isolate test DBs, clean up properly, avoid parallelizing shared fixtures |

## 15. Sample Completion Checklist

- [ ] Have a `Job` with one sequential chunk-oriented `Step` (no accidental `TaskExecutor`).
- [ ] `ItemReader` has deterministic ordering, fixed input scope, and participates in `ItemStream`/checkpointing.
- [ ] Processor is stateless, uses local variables, and filters with `null` per explicit rules.
- [ ] Writer enforces unique keys / idempotency aligned with retry/restart.
- [ ] `chunkSize` and transaction manager are clearly configured; commit interval is never confused with concurrency.
- [ ] Tests use `@SpringBatchTest`, `JobLauncherTestUtils`, isolated repository metadata, and dedicated H2 datasource.
- [ ] Happy path asserts `JobExecution`/`StepExecution` status, `readCount`, `filterCount`, and `writeCount`.
- [ ] Tests verify final DB data: row counts, business keys, and per-currency net amounts.
- [ ] Tested empty input, repeated `JobInstance`, pre-commit fault injection, and restart with identical identifying `JobParameters`.
- [ ] Never rely on processor or singleton counters to determine how many items committed.
- [ ] Never run `removeJobExecutions()` or fixture `DELETE` statements against production databases.
- [ ] Measured baseline and defined criteria for switching to multi-threaded steps or partitioning.
- [ ] Fault-injection test beans remain strictly confined to test profiles and disabled in deployments.

## References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): reader/processor/writer cycle and commit intervals.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and Job/Step testing.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): transactions, step builders, and listeners.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): prerequisites for moving from sequential local chunking to multi-threaded steps or partitioning.
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html): `@StepScope`, `JobParameters`, and `ExecutionContext`.
- [Spring Batch 5.2 API — JdbcPagingItemReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/JdbcPagingItemReader.html): paging, sort keys, restarts, and thread safety.
- [Spring Batch 5.2 API — JdbcBatchItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html): JDBC batch writing.
- [Spring Batch 5.2 API — JobRepositoryTestUtils](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/test/JobRepositoryTestUtils.html): test metadata cleanup helpers.

**Takeaway:** A useful local chunking sample must have **predictable outputs** and automated tests across both layers: `Job/StepExecution` metadata and committed database results. Start with a sequential chunk-oriented step, stateless processor, idempotent writer, and ordered/snapshotted source; then test filtering, rollbacks, and restarts before raising concurrency. **`Job COMPLETED` alone is not proof of correct data**—verify using business keys, transactions, and real reconciliation checks.
