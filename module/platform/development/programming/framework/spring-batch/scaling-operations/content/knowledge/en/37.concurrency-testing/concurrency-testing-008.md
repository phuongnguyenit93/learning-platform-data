# Testing transaction rollback in Spring Batch under concurrent processing

## 1. Why doesn't a "job FAILED" test prove data rolled back?

Suppose a job processes 100,000 transactions using **remote partitioning**, with each worker writing results in 500-row chunks. Worker A inserts 300 rows and then an invalid item causes `ItemWriter` to throw an exception. Spring Batch marks the partition `FAILED`. Yet querying the database shows those 300 rows "already written", while worker B keeps committing chunks from another partition.

This can be **expected or a critical bug**, depending on transaction scope:

- If all 300 `INSERT`s belonged to **the failing chunk's transaction**, they must roll back when that transaction actually rolls back.
- If they were committed by another transaction (such as `REQUIRES_NEW`, a different datasource/transaction manager, or auto-commit), rolling back the outer transaction **does not undo** them.
- **Previously committed** chunks remain persisted. A failed job **does not mean every result across the entire job rolls back**.
- Other workers/partitions hold **independent transactions**; one partition failing does not automatically roll back another partition's data.
- If a worker committed the business DB and then crashed before updating metadata/reply, `FAILED`/`STARTED` status is insufficient to conclude no business output exists.

Accordingly, the **"Test transaction rollback"** lesson in the **Testing concurrency** chapter of `SPRING_BATCH_SCALING_OPERATIONS` tests more than error codes: it designs practical tests proving **what rolled back, what stayed committed, whether retry/restart causes duplicate writes**, and whether concurrent workers break business invariants.

The module aims to scale Spring Batch for large workloads via multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, ensuring thread safety, retry/restart, job operations, and selecting architectures based on real resources.

After this lesson, you can:

1. Draw accurate boundaries for **chunk transactions**, `StepExecution`, `JobExecution`, and resources (business DB, `JobRepository`, broker, files/APIs).
2. Write a test where a chunk fails between `write()` and `COMMIT`, then query the database from an independent transaction to confirm rollback.
3. Verify multiple chunks: prior chunks remain committed, the failing chunk rolls back, and `FAILED` job status does not imply whole-job atomicity.
4. Separate rollbacks from reader/processor/writer errors, commit failures, deadlocks, `40001`, and timeouts.
5. Test `retry/skip/noRollback` under fault-tolerant policies without corrupting business data.
6. Handle rollbacks when two threads, parallel steps, or remote workers access the database concurrently.
7. Identify **non-transactional** side effects: HTTP, email, brokers, files, `REQUIRES_NEW`, and JPA flush.
8. Verify restarts with the same `JobInstance`, checkpoints, idempotency, duplicate deliveries, and "unknown commit outcomes".
9. Build tests with barriers/fault injection, bounded deadlines, and a runbook for investigating rollback failures.

**Version scope:** examples use Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, JUnit 5, Spring JDBC, PostgreSQL, and Testcontainers. For Spring Batch 6.x / Spring Boot 4.x, check exact APIs and auto-configuration behavior per version. Snippets clearly distinguish **standalone code** from pieces requiring surrounding project/test configuration.

## 2. Chunk transaction: the unit of rollback is normally one chunk

For a chunk-oriented step:

~~~java
return new StepBuilder("paymentWorkerStep", jobRepository)
        .<PaymentInput, PaymentOutput>chunk(250, businessTransactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
~~~

This is **illustrative wiring**, assuming `jobRepository`, `businessTransactionManager`, `reader`, `processor`, `writer`, and DTOs are provided. In Spring Batch 5.x, `chunk(250, transactionManager)` selects the transaction manager for the chunk step.

In a simple setup with one JDBC datasource and the right transaction manager, the flow is typically:

~~~mermaid
sequenceDiagram
    participant S as Spring Batch Step
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant D as Business DB
    S->>D: BEGIN chunk transaction
    loop Up to 250 items/chunk
        S->>R: read()
        R-->>S: item
        S->>P: process(item)
        P-->>S: output
    end
    S->>W: write(Chunk<Output>)
    W->>D: INSERT/UPDATE inside transaction
    D-->>W: SQL execution returned
    S->>D: COMMIT
    D-->>S: Commit acknowledged
    Note over S,D: Chunk succeeded; prior chunks remain durable per DB policy
~~~

If an exception causes the **transaction manager to roll back**, all SQL within **that exact physical transaction** must be undone. Other transactions and out-of-transaction side effects are not automatically undone.

### 2.1. Three scopes never to confuse

| Scope | Unit | When a chunk fails |
|---|---|---|
| **Chunk transaction** | A batch of items inside one worker step | Changes **joining that transaction** roll back |
| **`StepExecution`** | One run of a step/partition | Can turn `FAILED` even though earlier chunks committed |
| **`JobExecution`** | One run of the whole job | Can turn `FAILED` while other steps/partitions committed |

**Spring Batch does not wrap an entire multi-hour job in one transaction** simply because steps share a `JobExecution`. Holding a job-wide transaction causes severe lock/undo/connection costs and cannot coordinate commits across separate brokers/APIs/files.

### 2.2. Chunk size 3 example

Input `[1,2,3,4,5,6,7]`, `chunk(3)`:

| Chunk | Items | SQL outcome | Expected state |
|---|---|---|---|
| 1 | 1, 2, 3 | COMMIT | Three rows exist |
| 2 | 4, 5, 6 | Writer processes part of chunk then throws before COMMIT | All DB writes **in this transaction** roll back |
| 3 | 7 | Not started in fail-fast step | Zero rows |

After a `FAILED` job, valid output **can contain `1,2,3`**. A test asserting output must be empty because the job failed misunderstands transaction boundaries. Conversely, if `4/5/6` committed despite sharing the business transaction, inspect auto-commit, transaction propagation, datasource wiring, and fault-injection placement.

## 3. Defining the test oracle: what must be measured to prove rollback?

A good rollback test needs **three groups of conditions**, not merely a single exception:

### 3.1. Metadata oracle

- `JobExecution.getStatus()` reflects `FAILED`/`COMPLETED`/`STOPPED` per policy and fault location.
- Worker `StepExecution.getRollbackCount()` reflects framework-handled rollbacks; **this counter depends on fault-tolerance/transaction mechanics** and does not always equal business rollbacks across external resources.
- `readCount`, `writeCount`, `commitCount`, `filterCount`, and `skipCount` match the chunk lifecycle.
- `ExecutionContext` checkpoints do not skip past items needing reprocessing on restart.
- With remote partitions, the manager aggregates worker execution states properly rather than treating replies/ACKs as proof of commit.

### 3.2. Business-data oracle

- Querying from an **independent connection/transaction** after the step ends confirms rows from the failing chunk **did not commit**.
- Previously committed chunks remain intact.
- Independent partitions/transactions can still finish per contract.
- The **business key set**, payloads/checksums, and final aggregates match after restart; never rely solely on `writeCount`.
- Duplicate deliveries/retries never apply business effects twice.

### 3.3. Recovery oracle

- Errors are classified as retriable vs. permanent; retries are bounded and never hang.
- When commit outcomes are uncertain, the application uses idempotency/reconciliation instead of guessing.
- Restarts use the same identifying `JobParameters` and stable input snapshot/partition plan.
- Stale workers cannot continue causing side effects when work units are reassigned against contract.
- No pending jobs/partitions remain stranded forever after fault injection.

**The test passes** when metadata, outputs, and recovery align. A green test with `assertThat(jobExecution.getStatus()).isEqualTo(FAILED)` that never reads the database **has not verified rollback**.

## 4. Test data sources must be immutable and isolated

Use PostgreSQL rather than H2 alone to test real production transactions, unique keys, lock waits, and SQL semantics.

### 4.1. Minimal test schema

~~~sql
CREATE TABLE source_payments (
    snapshot_key VARCHAR(80) NOT NULL,
    payment_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    PRIMARY KEY (snapshot_key, payment_id)
);

CREATE TABLE posted_payments (
    snapshot_key VARCHAR(80) NOT NULL,
    payment_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_key, payment_id)
);
~~~

With 1,003 fixed events:

~~~sql
INSERT INTO source_payments
    (snapshot_key, payment_id, account_id, amount_cents)
SELECT
    'rollback-snap-001',
    n,
    MOD(n, 17),
    n * 10
FROM generate_series(1, 1003) AS g(n);
~~~

If output is an identity transform, expected output is **1,003 unique keys** and total `5,035,060` cents. This is **staging/test** data, not production business data.

### 4.2. Verify by key set, not just `COUNT(*)`

~~~sql
-- Present in input, missing from output:
SELECT payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = 'rollback-snap-001'
EXCEPT
SELECT payment_id, account_id, amount_cents
FROM posted_payments
WHERE snapshot_key = 'rollback-snap-001';
~~~

~~~sql
-- Wrong or extra output:
SELECT payment_id, account_id, amount_cents
FROM posted_payments
WHERE snapshot_key = 'rollback-snap-001'
EXCEPT
SELECT payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = 'rollback-snap-001';
~~~

Both sets must be empty after a successful run/restart of an **identity pipeline**. `EXCEPT` uses set semantics; if output lacks a unique constraint, verify multiplicity/deduplication separately. For filtering/transforming jobs, compare against the **expected business-transformed set**.

### 4.3. Scoped cleanup

- Give tests isolated databases/schemas or snapshot namespaces.
- Seed fixtures and COMMIT **before managers/workers read**, avoiding test `@Transactional` hiding uncommitted inputs from worker processes.
- Clean `posted_payments` by snapshot in the test DB; never `TRUNCATE` a DB shared with other suites/workers.
- `BATCH_*` metadata schemas must match the **exact Spring Batch version**; never build stripped-down metadata tables and assume restart behavior matches the standard repository.
- Restart tests must preserve the `JobInstance`'s metadata across both executions; never wipe the repository between failure and restart.

## 5. Classifying fault points and expected rollbacks

| Injection point | What can happen? | What tests must verify |
|---|---|---|
| `ItemReader.read()` fails | Incomplete chunk; writer may not be called | Transaction/reader checkpoint, state, and retry policy |
| `ItemProcessor.process()` fails | Mid-chunk processing | Failing chunk output does not commit unless skip policy applies |
| `ItemWriter.write()` fails **after SQL** | Some SQL statements already ran in TX | All SQL in the transaction rolls back |
| `EntityManager.flush()` then throws | Hibernate sent SQL but hasn't committed | Rows not visible/committed after rollback |
| JDBC `executeBatch()` fails | Partial statements may execute before error | Physical TX rolls back; never trust update counts |
| JDBC `COMMIT` fails/drops connection | Client may **not know** if commit succeeded | Reconcile business keys; idempotent replay |
| Deadlock `40P01` | PostgreSQL aborts victim transaction | Rollback, bounded **full-transaction** retry |
| Serialization failure `40001` | Transaction cannot commit under isolation | Retry full transaction per policy |
| Unique violation `23505` | Statement errors if unhandled | Business duplicate or poison data? Never retry blindly |
| External HTTP/email runs before rollback | Side effect may already have occurred | Outbox/idempotency or compensation; DB rollback doesn't undo APIs |
| Broker ACK before business COMMIT | Message may be considered handled on DB fail | Right ACK/transaction/replay policy |
| Metadata DB differs from business DB | Two commit boundaries exist | Never assume atomicity between `JobRepository` and output |

**Core insight:** an exception **does not automatically prove** all changes rolled back. To be sure, know which transaction manager governs which connection/resource, actual commit state, and which business invariants must hold.

## 6. Real integration test: writer executes SQL then throws before COMMIT

Test objectives:

1. Spring Batch genuinely opens a transaction for the chunk.
2. `JdbcTemplate` and the chunk transaction use the **same datasource/transaction manager**.
3. `ItemWriter` executes `INSERT`s successfully and then throws.
4. The job/step fails and **the database contains zero rows from the failing chunk**.

Never use a mock database for objective 4. Use **Testcontainers PostgreSQL** and Spring Boot Test for production-faithful transaction behavior.

### 6.1. Minimal dependencies for tests

A Gradle/Maven project requires corresponding dependencies:

~~~text
runtime:
  spring-boot-starter-batch
  spring-boot-starter-jdbc
  postgresql JDBC driver

test:
  spring-boot-starter-test (JUnit 5 + AssertJ)
  spring-batch-test
  testcontainers-junit-jupiter
  testcontainers-postgresql
~~~

This list describes **dependency roles**, not fixed artifact/group/version names for every Spring Boot/Testcontainers release. Pick BOMs and coordinates matching your project version; test hosts need Docker or a compatible container runtime.

### 6.2. A self-contained test class running a single job

The example below uses **one PostgreSQL datasource** for both Spring Batch metadata and the test business table `tx_probe`, so `JdbcTemplate` joins the chunk transaction manager configured by Spring Boot. The test deliberately **does not** annotate the test method with `@Transactional`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.support.ListItemReader;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@Testcontainers
@SpringBootTest(
        classes = ChunkRollbackIT.TestApplication.class,
        properties = {
            "spring.batch.job.enabled=false",
            "spring.batch.jdbc.initialize-schema=always"
        })
class ChunkRollbackIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("rollback_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void dataSourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApplication {

        @Bean
        Job rollbackJob(JobRepository repository, Step failingStep) {
            return new JobBuilder("rollbackJob", repository)
                    .start(failingStep)
                    .build();
        }

        @Bean
        Step failingStep(
                JobRepository repository,
                PlatformTransactionManager transactionManager,
                JdbcTemplate jdbc) {

            // Single-run test job: reader needs no restart/checkpoint.
            ListItemReader<Long> reader =
                    new ListItemReader<>(List.of(1L, 2L, 3L));

            ItemWriter<Long> failingWriter = chunk -> {
                for (Long id : chunk) {
                    // Shares the chunk's JDBC datasource and transaction.
                    jdbc.update(
                            "INSERT INTO tx_probe(payment_id) VALUES (?)",
                            id);
                }
                // SQL executed; transaction NOT YET COMMITTED.
                throw new IllegalStateException(
                        "Injected failure after SQL, before commit");
            };

            return new StepBuilder("failingStep", repository)
                    .<Long, Long>chunk(3, transactionManager)
                    .reader(reader)
                    .writer(failingWriter)
                    .build();
        }
    }

    @Autowired JobLauncher jobLauncher;
    @Autowired Job rollbackJob;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void createBusinessFixture() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS tx_probe (
                payment_id BIGINT PRIMARY KEY
            )
            """);
        jdbc.update("DELETE FROM tx_probe");
    }

    @Test
    void failedChunkRollsBackAllItsBusinessRows() throws Exception {
        JobExecution execution = jobLauncher.run(
                rollbackJob,
                new JobParametersBuilder()
                        .addString("testRun", UUID.randomUUID().toString())
                        .toJobParameters());

        assertThat(execution.getStatus())
                .isEqualTo(BatchStatus.FAILED);
        assertThat(execution.getStepExecutions())
                .singleElement()
                .satisfies(step ->
                        assertThat(step.getRollbackCount())
                                .isGreaterThan(0));

        // Query from test method after job ends,
        // outside the rolled-back chunk transaction.
        Long rows = jdbc.queryForObject(
                "SELECT count(*) FROM tx_probe", Long.class);
        assertThat(rows).isZero();
    }
}
~~~

**Requirements to run:** Spring Boot Batch auto-configuration must provide `JobRepository`, `JobLauncher`, and `PlatformTransactionManager` for the test datasource, with metadata initialized from the matching Spring Batch schema version. If the application has multiple transaction managers, select **the right business transaction manager** via qualifiers and verify datasource wiring. This is a **single-run integration test**, not a pattern for reusing a singleton `ListItemReader` across multiple runs: `ListItemReader` keeps an in-memory cursor and lacks checkpoint/restart like a JDBC `ItemStreamReader`.

**Why isn't `@Transactional` on the test?** If the JUnit test method opens a transaction and rolls it back at the end, a wiring bug can be hidden: queries see 0 rows merely because the **test transaction rolled back**, not because the chunk rolled back. Moreover, metadata and worker threads typically use separate transactions and may miss uncommitted fixtures from the test method.

### 6.3. Assertions you should avoid

Avoid:

~~~java
// Wrong meaning: writer was invoked, proves nothing about commit.
assertThat(writerInvocationCount).isEqualTo(1);
// Wrong meaning: Job FAILED alone does not prove output is empty.
assertThat(execution.getStatus()).isEqualTo(BatchStatus.FAILED);
// Never reading the DB means rollback was not tested.
~~~

Correct verification requires **both step failure and an empty business table** for the deliberately failing chunk, with verified DB fixtures and transaction boundaries.

## 7. Testing prior chunk COMMIT, subsequent chunk rollback

This differs from section 6. With `chunk(3)` and input `[1,2,3,4,5,6,7]`, the goal is:

- First chunk containing `1,2,3` commits cleanly.
- Next chunk's writer inserts `4,5,6` and **throws before commit**.
- Final output contains **exactly `1,2,3`**, and none of `4,5,6,7`.

Illustrative test writer:

~~~java
ItemWriter<Long> failOnSecondChunk = chunk -> {
    for (Long id : chunk) {
        jdbc.update(
                "INSERT INTO tx_probe(payment_id) VALUES (?)",
                id);
    }
    if (chunk.getItems().contains(5L)) {
        throw new IllegalStateException(
                "Inject failure into second chunk");
    }
};
~~~

Place this writer in a **separate Step** with a fresh reader containing `1..7` and `chunk(3, businessTransactionManager)`. Test flow:

~~~text
Given:
    tx_probe empty
    input = 1..7
When:
    launch job with a distinct identifying testRun
Then:
    JobExecution.status == FAILED
    committed tx_probe.payment_id == {1, 2, 3}
    StepExecution has rollback evidence
    no output key 4, 5, 6 or 7
~~~

Never reuse a `ListItemReader` exhausted by another test; give each test case a **fresh reader instance**, its own test context, or `@StepScope` with a checkpointed reader. This test proves **the chunk is the transaction boundary**, not the entire job.

### 7.1. Extending to chunk commits and metadata

Compare side by side:

~~~sql
SELECT payment_id
FROM tx_probe
ORDER BY payment_id;
~~~

with `StepExecution.getCommitCount()` and `getRollbackCount()`. Spring Batch manages those counts across the full step lifecycle, which can include transactions beyond the naive intuition "1 chunk = 1 transaction"; **do not rigidly assert `commitCount=1`** without verifying version/listener/retry/reader behavior. Focus on **committed business row constraints** and meaningful rollback evidence.

### 7.2. When the wrong transaction manager is wired

A classic bug:

~~~text
Step.chunk(..., batchMetadataTransactionManager)
Writer JdbcTemplate uses businessDataSource
businessDataSource still has autoCommit=true
Writer INSERTs 4,5,6
Writer throws, metadata transaction rolls back
Business rows 4,5,6 remain persisted
~~~

This is a **bug class tests should catch**, not a recommended configuration. With two datasources, verify the transaction manager matches the resource; if metadata and business writes must commit atomically together, use a transaction topology that genuinely provides that property rather than merely slapping `@Transactional` on top.

## 8. Distinguishing JDBC execute, JPA flush, COMMIT, and rollback

Many tests fail by confusing **SQL sent to the DB** with **transaction committed**.

### 8.1. JDBC batch: executeBatch can succeed before commit

~~~java
ItemWriter<Payment> writer = chunk -> {
    for (Payment p : chunk) {
        jdbcTemplate.update("""
            INSERT INTO posted_payments
                (snapshot_key, payment_id, account_id, amount_cents)
            VALUES (?, ?, ?, ?)
            """,
            p.snapshotKey(), p.paymentId(),
            p.accountId(), p.amountCents());
    }
    throw new IllegalStateException("Fail before chunk commit");
};
~~~

If all JDBC operations share the **same transaction-bound connection** for the chunk, zero rows from the failing chunk survive. If the writer uses another auto-commit connection or calls external APIs, outcomes differ.

JDBC `BatchUpdateException#getUpdateCounts` reports statement execution outcomes, **not transaction commit confirmation**. Drivers can report several statements succeeded prior to an error; tests must let rollback complete and read output in an **independent transaction**.

### 8.2. JPA/Hibernate: flush is not commit

~~~java
@PersistenceContext
private EntityManager entityManager;

public void writeAndFail(List<PaymentEntity> payments) {
    for (PaymentEntity p : payments) {
        entityManager.persist(p);
    }
    entityManager.flush(); // SQL may already have executed.
    throw new IllegalStateException("Failure after flush");
}
~~~

If `EntityManager` participates in the **same chunk transaction**, rollback undoes uncommitted DB changes. Still:

- `EntityManager.flush()` is not `COMMIT`.
- `saveAndFlush` does not make transactions durable by itself.
- The persistence context must be cleared/reset cleanly after rollback if reused.
- Database sequences/auto-increment values, external triggers, and other side effects may **not roll back simply**.
- Never test "rollback" using an `EntityManager` not bound to the active transaction.

With Hibernate batch SQL, test `flush/clear`, memory, and checkpoints; never cite printed SQL logs as proof that rows committed.

### 8.3. Pre-commit vs. post-commit callbacks

| Observation point | Valid conclusion | Invalid conclusion |
|---|---|---|
| `ItemWriteListener.afterWrite` | Writer returned normally per callback lifecycle | Chunk transaction has `COMMIT`ted |
| SQL `executeBatch` returned | DB/driver processed statements per API | Transaction is durable |
| `EntityManager.flush` | Persistence context synced SQL per JPA | `COMMIT` succeeded |
| `ChunkListener.afterChunk` | Chunk lifecycle reported post-processing success | External non-DB resources are exactly-once |
| Transaction synchronization `afterCommit` | Commit of **the hooked transaction** succeeded | Callback definitely gets scraped/logged after process crash |
| `StepExecution.COMPLETED` | Step metadata persisted completion | External API/broker/file side effects are atomic with DB |

Never use a timer on `ItemWriter.write` as **committed write latency**. Measure transactions/commits at the right layer and verify business outputs in the database.

## 9. Spring Batch fault tolerance: retry and skip change rollback expectations

When a Step uses `.faultTolerant()`, many errors trigger **retry or skip** so the job still finishes per policy, rather than "any exception makes the job `FAILED`".

~~~java
return new StepBuilder("faultTolerantWorkerStep", jobRepository)
        .<PaymentInput, PaymentOutput>chunk(200, businessTxManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidPaymentException.class)
        .skipLimit(10)
        .build();
~~~

This is **illustrative wiring**, assuming an application-defined `InvalidPaymentException` and configured beans. `TransientDataAccessException` is Spring's hierarchy for certain DB errors, yet **you should not retry every case blindly just because it shares a base class**; classify by SQLState/business semantics and design idempotency.

### 9.1. Retry can roll back and re-execute the same chunk

Suppose a chunk holds 100 items:

~~~text
Attempt 1:
  writer executes 100 SQL operations
  deadlock/serialization failure
  transaction rolls back

Attempt 2:
  processor/writer re-invoked per fault-tolerant lifecycle
  transaction COMMITs

Business DB:
  expected 100 unique business outcomes, not 200

Telemetry:
  attempted writer items may exceed 100
  StepExecution writeCount may reflect committed contributions
~~~

**Retry order and which items are re-read/reprocessed depend on reader buffering/transactional readers and fault-tolerance settings.** Tests should not hardcode exact `process()` call counts without verifying the behavior for your specific version/setup.

### 9.2. Skipping in the writer is trickier than skipping in the processor

When a chunk writer hits an invalid item, the framework may **roll back, replay/scan** to isolate the offending item, and then skip per policy. During that scan, the writer can be invoked multiple times with different item subsets. A writer with **non-transactional side effects** is dangerous here because replayed calls can send emails/APIs or credit balances multiple times.

Tests must verify:

- The invalid item does not appear in output if policy specifies skipping.
- Valid items commit **once logically**.
- `writeSkipCount`/`processSkipCount` increment per expected policy.
- Exceeding `skipLimit` prevents the job from finishing `COMPLETED`.
- Results stay accurate when the exception fires **after some SQL statements already ran**.
- Idempotency guards hold when the writer replays the same item.

### 9.3. `noRollback(...)` does not make database errors safe

Spring Batch provides ways to configure exceptions that do not trigger rollback within supported bounds. However:

- Never apply `noRollback` to a database transaction **already marked aborted by PostgreSQL** after a SQL error; every subsequent statement in that transaction fails until rollback.
- Never apply `noRollback` just to keep `writeCount` cleaner or dodge reprocessing when the writer already emitted external side effects.
- Tests must prove business/transaction outcomes match real exception classification.

**Retry/skip/`noRollback` policies are part of the tested contract**, not throughput tweaks to alter without checking correctness.

## 10. Testing two concurrent transactions: one rolls back, one commits

Worker A's rollback **must not undo** worker B's committed transaction. This is a core invariant for parallel steps, multi-threaded steps, and remote partitioning.

### 10.1. Timeline to force deliberately

~~~mermaid
sequenceDiagram
    participant T1 as Worker A / Tx A
    participant DB as PostgreSQL
    participant T2 as Worker B / Tx B
    T1->>DB: BEGIN; INSERT payment 101
    T2->>DB: BEGIN; INSERT payment 202
    Note over T1,T2: Barrier: both executed INSERT, neither committed yet
    T1->>DB: THROW -> ROLLBACK
    T2->>DB: COMMIT
    Note over DB: Expected committed IDs = {202}
~~~

Use two **distinct business keys** to isolate **transaction independence** first; test hot-key/lock contention next.

### 10.2. JUnit 5 + TransactionTemplate + CountDownLatch

The snippet below is an **additional method** for the test class with `JdbcTemplate jdbc`, table `tx_probe`, and PostgreSQL transaction manager from section 6. The test spawns two threads, each running **its own JDBC transaction**, without `@Transactional` on the test method.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

// Additional field in ChunkRollbackIT:
@Autowired PlatformTransactionManager transactionManager;

@Test
void oneTransactionRollsBackButOtherCommits() throws Exception {
    TransactionTemplate tx = new TransactionTemplate(transactionManager);
    CountDownLatch bothInserted = new CountDownLatch(2);
    CountDownLatch allowFinish = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Void> failA = () -> {
        tx.executeWithoutResult(status -> {
            jdbc.update(
                    "INSERT INTO tx_probe(payment_id) VALUES (101)");
            bothInserted.countDown();
            awaitOrFail(allowFinish);
            throw new IllegalStateException("Injected rollback A");
        });
        return null;
    };
    Callable<Void> commitB = () -> {
        tx.executeWithoutResult(status -> {
            jdbc.update(
                    "INSERT INTO tx_probe(payment_id) VALUES (202)");
            bothInserted.countDown();
            awaitOrFail(allowFinish);
        });
        return null;
    };

    try {
        Future<Void> a = pool.submit(failA);
        Future<Void> b = pool.submit(commitB);
        assertThat(bothInserted.await(10, TimeUnit.SECONDS)).isTrue();

        // PostgreSQL READ COMMITTED: two uncommitted INSERTs
        // are invisible to the test's independent connection.
        Long visibleBefore = jdbc.queryForObject(
                "SELECT count(*) FROM tx_probe", Long.class);
        assertThat(visibleBefore).isZero();

        allowFinish.countDown();
        assertThatThrownBy(() -> a.get(15, TimeUnit.SECONDS))
                .isInstanceOf(ExecutionException.class)
                .hasCauseInstanceOf(IllegalStateException.class);
        b.get(15, TimeUnit.SECONDS);

        List<Long> committed = jdbc.queryForList(
                "SELECT payment_id FROM tx_probe ORDER BY payment_id",
                Long.class);
        assertThat(committed).containsExactly(202L);
    } finally {
        allowFinish.countDown();
        pool.shutdownNow();
    }
}

private static void awaitOrFail(CountDownLatch latch) {
    try {
        if (!latch.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timeout");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(interrupted);
    }
}
~~~

**Conditions to run properly:** the JDBC pool needs enough connections for **both transactions + the JUnit thread's inspection query** (typically at least three concurrent connections). If the Hikari pool only has two slots, `visibleBefore` can block on the pool and time out; that is a **test capacity issue**, not PostgreSQL isolation. Size `maximumPoolSize` appropriately in test configs, match the datasource to the transaction manager, and never reuse fixtures across test cases.

In the example, `TransactionTemplate` runs on each thread so Spring binds separate connections/transactions. `@Transactional` on the JUnit test **does not propagate implicitly** to `ExecutorService` threads.

### 10.3. What this test proves and does not prove

Proven:

- Two transactions can coexist concurrently on separate connections.
- A's row rolled back; B's row committed.
- Uncommitted data from both is invisible to another `READ COMMITTED` transaction.

Not yet proven:

- A remote partition request runs accurately across two separate **processes**.
- Broker duplicate message/ACK semantics.
- Job-wide reader/checkpoint/restart behavior.
- Two transactions concurrently updating **the same aggregate row** is safe.

To verify remote multi-worker behavior, elevate tests to **multi-process integration** with a shared `JobRepository` and real broker.

## 11. When two workers contend on the same row: locks, deadlocks, and lost updates

Two partitions with **non-overlapping input ranges** can still write to the same aggregate table—for example, transactions in two files both updating `account_id=42`'s balance. This creates **write ownership** contention, not a partition-reader bug.

### 11.1. Lost updates from computing in the application

Anti-pattern:

~~~text
Worker A SELECT balance = 100
Worker B SELECT balance = 100
Worker A UPDATE balance = 110
Worker B UPDATE balance = 120
Expected business balance = 130
Actual = 120 (lost update)
~~~

Never test two transactions inserting **two distinct keys** and claim no lost updates exist. Test two transactions reading/writing **the exact same row** and verify business correctness after concurrent commits.

An atomic additive update in PostgreSQL:

~~~sql
UPDATE account_balances
SET balance_cents = balance_cents + :deltaCents
WHERE account_id = :accountId;
~~~

PostgreSQL serializes contending writes via row locks, yet **does not** solve **the same event being redelivered twice**: if the statement runs twice, the balance still increases twice.

### 11.2. Event ledger and aggregate update must commit together

An idempotent pattern for **one event**:

~~~sql
WITH accepted_event AS (
    INSERT INTO applied_events
        (snapshot_key, event_id, account_id, delta_cents)
    VALUES
        (:snapshotKey, :eventId, :accountId, :deltaCents)
    ON CONFLICT (snapshot_key, event_id) DO NOTHING
    RETURNING account_id, delta_cents
)
UPDATE account_balances AS b
SET balance_cents = b.balance_cents + a.delta_cents
FROM accepted_event AS a
WHERE b.account_id = a.account_id;
~~~

**Conditions:** `applied_events` has unique key `(snapshot_key,event_id)`, `account_balances` already has a row for the account, and both ledger insert and balance update sit in **one transaction**. If an event is inserted yet no matching balance row is updated, the transaction **must never silently commit an "applied" ledger**: verify affected-row counts or business invariants and throw to roll back. With multiple events in one statement/batch, adjust SQL/logic to sum accurately per account.

### 11.3. Deadlocks and serialization failures

In PostgreSQL:

- `40P01`: deadlock detected; transaction is aborted/rolled back.
- `40001`: serialization failure under applicable isolation; must retry **the entire transaction**.
- After a SQL error puts a PostgreSQL transaction into an aborted state, you cannot simply catch and run the next statement **in the same transaction**.

**Proper test:** force two transactions to lock rows in **opposite orders** using a barrier after the first lock, catch bounded retry/rollback, and verify final business balances/ledger accuracy. Never use sleep hoping a deadlock occurs.

### 11.4. Isolation levels and test oracles

| Isolation | What to test | What never to assume |
|---|---|---|
| `READ_COMMITTED` | Uncommitted rows invisible; each statement gets a fresh snapshot | No lost updates under application-side read-modify-write |
| `REPEATABLE_READ` | Stable read snapshot per PostgreSQL semantics | Never needing retries on concurrent updates |
| `SERIALIZABLE` | Certain anomalies yield `40001` and transaction retries | All concurrent operations finish error-free |

Behavior and SQLState error codes vary by DB/driver/version. With Spring Batch on PostgreSQL, test on the **exact target database engine** before altering isolation levels to "fix" races.

## 12. Multi-threaded Step: one StepExecution yet multiple chunk threads

In a **multi-threaded chunk step**, chunks can execute concurrently within the **same logical `StepExecution`**. This differs from remote partitioning: `@StepScope` creates beans **per `StepExecution`**, not automatically one reader instance per chunk thread.

### 12.1. Risks of stateful readers/writers

A `JdbcCursorItemReader`, file reader, or custom reader with a mutable cursor/index is unsafe when shared across chunks. If two threads read from the same reader:

- Duplicate reads or skipped items.
- Checkpoints diverge from processed inputs.
- Rollback/restart reads the wrong range.
- A test asserting total `writeCount` can miss one lost business key masked by a duplicated key.

Do not treat synchronizing the whole reader as a default fix: it serializes all I/O, erasing concurrency gains while still leaving transaction/checkpoint semantics exposed.

### 12.2. Overlapping per-chunk rollbacks

~~~text
Thread A: Chunk A begins -> writes A1, A2 -> exception -> ROLLBACK
Thread B: Chunk B begins -> writes B1, B2 -> COMMIT

Expected:
  A1, A2 absent from Tx A
  B1, B2 present from Tx B
  StepExecution state and restart handle uncommitted data accurately
~~~

When chunk threads use proper **transaction managers and thread-bound JDBC connections**, A's rollback does not undo chunk B. Conversely, if a writer shares a mutable JDBC `Connection`/`EntityManager` outside transaction scope across threads, assumptions break down.

### 12.3. Checklist for concurrent tests

- Are reader/writer/processor genuinely thread-safe or state-isolated?
- Does each chunk hold its own connection/transaction identity?
- Can one chunk roll back while another commits cleanly?
- Does retrying after rollback preserve the **exact business key set**?
- Do metadata/checkpoints stay consistent with non-sequential progress?
- Is `TaskExecutor` bounded, and is the Hikari pool adequate without overloading the DB?
- Are listener/metric counters thread-safe so parallel callbacks lose no increments?
- Do tests cover **restart** after an exception mid-chunks?

**Avoid testing with `Thread.sleep` and claiming concurrency is verified.** Use barriers/latches/controlled faults and measure actual overlapping transaction windows.

## 13. Parallel steps and local partitioning: independent transactions

When running two parallel flows/steps or local partitioning with `TaskExecutorPartitionHandler`:

~~~mermaid
flowchart TD
    J["JobExecution"]
    J --> A["StepExecution A / Partition P0"]
    J --> B["StepExecution B / Partition P1"]
    A --> TA["Business Transaction A"]
    B --> TB["Business Transaction B"]
    TA --> DB[(Shared DB)]
    TB --> DB
    A --> MA[(JobRepository)]
    B --> MA
~~~

If P0 fails and P1 commits, business output can contain P1; the manager step/job normally cannot report overall partitioning success while a required partition remains failed. Tests must check:

1. **No overlap** of input ranges/keys outside the plan.
2. P0 records from the failing chunk did not commit.
3. P0 chunks committed before the failure remain persisted per transaction design.
4. P1 committed output remains intact and is not "undone" because P0 failed.
5. `StepExecution`/`ExecutionContext` statuses and checkpoints are accurate.
6. Restart does not reprocess completed partitions against contract or duplicate effects.

`gridSize=8` **does not guarantee** eight concurrent worker threads/pods; actual concurrency depends on the executor, handler, broker consumer/prefetch, pool, and infrastructure. Concurrency tests must prove **two execution intervals overlapped**, not merely that the manager created eight partitions.

### 13.1. Step-scoped readers for workers

A Spring Batch partitioning reader typically late-binds:

~~~java
@Bean
@StepScope
public JdbcCursorItemReader<Payment> partitionReader(
        @Value("#{stepExecutionContext['fromInclusive']}")
            Long fromInclusive,
        @Value("#{stepExecutionContext['toExclusive']}")
            Long toExclusive,
        @Value("#{jobParameters['snapshotKey']}")
            String snapshotKey,
        @Qualifier("businessDataSource")
            DataSource businessDataSource) {
    // Use [fromInclusive, toExclusive) and stable ORDER BY key.
    // Return a fresh reader per worker StepExecution.
    return new JdbcCursorItemReaderBuilder<Payment>()
            .name("partitionPaymentReader")
            .dataSource(businessDataSource)
            .sql("""
                SELECT snapshot_key, payment_id, account_id, amount_cents
                FROM source_payments
                WHERE snapshot_key = ?
                  AND payment_id >= ?
                  AND payment_id < ?
                ORDER BY payment_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotKey);
                ps.setLong(2, fromInclusive);
                ps.setLong(3, toExclusive);
            })
            .rowMapper((rs, n) -> new Payment(
                    rs.getString("snapshot_key"),
                    rs.getLong("payment_id"),
                    rs.getLong("account_id"),
                    rs.getLong("amount_cents")))
            .saveState(true)
            .build();
}
~~~

This is an **illustrative method**: it requires `@Bean`, `@StepScope`, `@Value`, `@Qualifier`, `DataSource`, `JdbcCursorItemReader`/builder, and the application's `Payment` record. It does not define the manager/worker Job by itself. On restart, **reader name** and `ExecutionContext` keys must stay stable; if the input snapshot changes mid-run, positional/sort-key checkpoints become invalid.

## 14. Remote partitioning: a worker rollback is not a manager rollback

In remote partitioning, the manager creates worker `StepExecution`s and dispatches requests over transport. Workers load persisted metadata and run reader/processor/writer against their resources:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant J as Shared JobRepository
    participant Q as Broker
    participant W1 as Worker A
    participant W2 as Worker B
    participant D as Business DB
    M->>J: Persist partition StepExecutions P0/P1
    M->>Q: Dispatch P0/P1
    Q->>W1: Request P0
    Q->>W2: Request P1
    W1->>D: P0 chunk SQL -> ERROR -> ROLLBACK
    W2->>D: P1 chunk SQL -> COMMIT
    W1->>J: P0 FAILED / rollback count
    W2->>J: P1 COMPLETED
    W1-->>Q: Reply/error per topology
    W2-->>Q: Reply per topology
    Q-->>M: Results / state observations
    Note over M,J: Manager must aggregate each StepExecution status
~~~

### 14.1. Oracle for remote rollback

A proper integration test requires:

- Manager, broker, and **at least two worker processes/contexts** sharing `JobRepository`.
- P0 hits an exception after business SQL before commit; P1 commits cleanly.
- `JobExplorer`/repository shows **P0 failed, P1 completed** by execution identity.
- Business output **contains no keys from P0's failing chunk**, while containing P1's committed keys.
- Any P0 chunks committed earlier remain intact.
- Manager does not falsely mark the entire job `COMPLETED` when a required partition failed.
- After restart, P0 finishes remaining work while P1 creates zero duplicate business effects.

Tests using only mocked `MessageChannel`s or loading manager and workers in the same context **do not prove** socket disconnects, broker ACKs, or redelivery. Testcontainers broker + PostgreSQL + separate worker processes test much closer to production.

### 14.2. Replies and ACKs do not prove rollback/commit

Brokers may ACK messages per transport contract before or after worker completion; replies can be delayed, duplicated, or lost. A `COMPLETED` reply may not share a transaction resource with the business DB if misconfigured. To prove rollback, query **business output**, not just request/reply counts.

### 14.3. Never blindly redispatch requests to stale workers

When the manager thinks worker A died while A is still running, worker B may pick up the same partition on redelivery. Two transactions can then **run concurrently** on the same business keys. Enforce idempotency, real-resource leases/fencing where needed, and recovery policies preventing duplicate side effects. A metadata token alone **does not prevent** an old worker from committing if the business DB does not verify the token or unique business key.

## 15. Two datasources, propagation, and Spring Batch JobRepository

A production system might use:

~~~text
metadataDataSource -> JobRepository, BATCH_JOB_EXECUTION, BATCH_STEP_EXECUTION
businessDataSource -> source_payments, posted_payments, balances
brokerDataSource / external message broker -> request/reply/ACK
~~~

Even when two PostgreSQL datasources point to the same **database server**, never assume they share a local transaction if they use **different physical connections/transaction managers**.

### 15.1. Distinguishing combinations

| Topology | Can business output roll back when chunk fails? | Are metadata and business always atomic? |
|---|---|---|
| Business JDBC sharing `DataSourceTransactionManager`, one chunk-bound connection | Yes, for SQL joining the transaction | Never generalize to external side effects/resources |
| Batch metadata and business operations truly sharing one local transaction | Yes, per local transaction boundary | **Only** operations genuinely joining that transaction are atomic |
| Metadata DB A, business DB B, each with its own local TX manager | Business rolls back independently | **No**, no automatic XA/JTA/distributed coordination |
| Writer opens its own auto-commit connection | SQL may commit immediately | **No**; outer chunk rollback does not undo |
| Writer calls `REQUIRES_NEW` method on a separate datasource | Inner TX can commit independently | **No**; outer rollback does not undo inner committed result |
| Writer calls HTTP/email/object storage | Side effects may occur before/outside DB commit | **No** |
| JTA/XA with proper resource enlistment and recovery operations | Depends on config, provider/resources | Requires dedicated distributed failure tests; not automatic "exactly-once business" |

### 15.2. When `REQUIRES_NEW` breaks rollback tests

~~~java
@Service
public class PaymentAuditService {

    @Transactional(
        transactionManager = "auditTransactionManager",
        propagation = Propagation.REQUIRES_NEW)
    public void insertAudit(Payment payment) {
        // Writes audit separately and may COMMIT before chunk TX.
        auditRepository.insert(payment);
    }
}
~~~

**This is an anti-pattern if business rules require audit rows to roll back with payments** (requires `@Service`, `@Transactional`, `Propagation`, `Payment`, and `auditRepository`). When the outer writer later throws and the chunk rolls back, the audit record may **remain persisted**.

If the audit must belong to the same atomic business effect, write it within the **same resource/transaction**. If the audit is intentionally an "attempt log" capturing failed attempts too, a separate commit can be **deliberately correct**; document clearly in tests that audit rows are not treated as completed payments.

### 15.3. Where is the transaction manager chosen?

In Spring Batch 5.x chunk builders:

~~~java
.chunk(250, businessTransactionManager)
~~~

`businessTransactionManager` directly determines the step's transaction resource. With multiple `PlatformTransactionManager`s, use explicit `@Qualifier`/bean selection so you never accidentally wire the metadata manager to the business writer.

**Minimum wiring test:**

1. Writer uses `JdbcTemplate`/`EntityManager` targeting the intended business resource.
2. Throw after SQL, before COMMIT.
3. Business table contains zero rows from the failed chunk.
4. If deliberately wired to the wrong transaction manager in a lab test, the test must turn **red** because rows persist.
5. Metadata states are informative, never sole proof of business rollback.

Never try to fix this by wrapping an entire remote job in `@Transactional` on the manager: worker processes never inherit the manager's thread-bound transaction context.

### 15.4. Savepoints and nested transactions

`PROPAGATION_NESTED` can use savepoints when supported by the transaction manager/driver/resource. Rolling back to a savepoint **differs** from rolling back the full physical transaction. `REQUIRES_NEW` starts an independent transaction (per resource/config capability), whereas `REQUIRED` normally joins an active transaction.

A test invoking a `@Transactional` method via **self-invocation within the same bean** bypasses the Spring proxy, so propagation rules do not apply as assumed. To test `REQUIRES_NEW`/`NESTED`, invoke through a properly wired Spring bean/proxy and query the DB after each boundary.

## 16. Non-transactional side effects: rollback is not an "undo everything" button

Worker example:

~~~text
1. INSERT payment into business DB (uncommitted)
2. Send "payment confirmed" email via HTTP API
3. Update a file / object storage
4. SQLException before DB COMMIT
5. ROLLBACK business DB
~~~

The outcome can be **customer received email** while the DB has no payment. Spring Batch rolling back a chunk transaction cannot unsend emails or unpublish objects unless the application designs compensation or commit coordination.

### 16.1. Transactional outbox

Instead of emitting messages/emails directly inside the writer:

~~~sql
BEGIN;

INSERT INTO posted_payments
    (snapshot_key, payment_id, account_id, amount_cents)
VALUES
    (:snapshotKey, :paymentId, :accountId, :amountCents);

INSERT INTO payment_outbox
    (event_key, event_type, payload_json, state)
VALUES
    (:eventKey, 'PAYMENT_POSTED', :payloadJson, 'PENDING');

COMMIT;
~~~

When both tables share **the same database transaction**, an error before COMMIT rolls back both payment and outbox event. A separate outbox relay dispatches messages afterward with retry/deduplication; relays/brokers can still deliver duplicates, so downstream consumers need idempotency.

**Never call an outbox "exactly-once message delivery"**. It ensures **atomic business change + event intent** at the database boundary; network delivery remains at-least-once.

### 16.2. Testing outbox rollback

Test two scenarios:

| Test | Fault point | Oracle |
|---|---|---|
| Writer throws before commit | After `posted_payments` and `payment_outbox` INSERTs | Both tables hold **zero rows** from the failing chunk |
| Business COMMIT, relay dies before broker ACK | Relay sends / uncertain ACK | Outbox remains discoverable; retry/dedup creates zero duplicate business effects |

If calling a broker's `send()` directly inside the chunk transaction without a strong transaction coordinator, rolling back the business DB **may not undo the sent message**. Tests must document exact ACK modes and protocols.

### 16.3. File outputs and JPA/brokers

A file writer can flush buffers or write files before the database transaction completes. If the chunk then rolls back, written bytes do not automatically vanish. Spring Batch `ItemStream` persists checkpoints and manages restarts, yet **does not turn arbitrary filesystems into transactional resources**.

For critical outputs:

- Write temporary files per run/partition; never let downstreams read unvalidated files.
- Account for append/checkpoint/truncate semantics of your writer and storage.
- Once complete, reconcile checksums/counts before publishing versioned output.
- Accept that DB commits, file publishes, and broker ACKs are not atomic by default.

On object storage, renames are not necessarily atomic like on a local POSIX mount; use explicit publish markers, object versioning, or listing contracts.

### 16.4. Compensation is not DB rollback

Once a billing API or email has been sent, you may need **compensating actions** ("refund", "retract notification") instead of rollback. Compensation itself can fail, requiring idempotency and auditing. Tests must separate:

- **Physical rollback**: an uncommitted resource transaction is undone.
- **Compensation**: an already-executed effect is offset by a new business action.

The two have distinct timings, failure modes, and invariants.

## 17. Fault injection at exact commit boundaries

"Kill a worker at any random moment" works for broad chaos testing, yet cannot reliably hit the window **after SQL before commit**. For repeatable rollback testing, place deliberate fault points.

### 17.1. Boundaries to distinguish

~~~text
F0  Before reader.open() / chunk begin
F1  After reader/processor, before writer
F2  After one or more SQL statements inside writer
F3  Writer returned, before physical transaction COMMIT
F4  While COMMIT is in flight, response uncertain
F5  Business COMMIT confirmed
F6  Metadata / ExecutionContext update / reply / ACK
F7  Manager aggregation / job completion
~~~

At F2/F3, when transactions are wired properly, rollback leaves zero failing-chunk output. At F4, clients **cannot assume** commit failed; from F5 onward, throwing a Java exception can no longer "roll back" a committed business transaction.

### 17.2. Pre-commit test hook with transaction synchronization

A test-only writer can register a callback:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.batch.item.ItemWriter;

AtomicBoolean failOnce = new AtomicBoolean(true);

ItemWriter<Payment> writer = chunk -> {
    // Delegate executed SQL on the chunk transaction's connection.
    jdbcDelegate.write(chunk);

    if (failOnce.compareAndSet(true, false)) {
        if (!TransactionSynchronizationManager
                .isSynchronizationActive()) {
            throw new IllegalStateException(
                    "No active transaction synchronization");
        }
        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void beforeCommit(boolean readOnly) {
                        throw new IllegalStateException(
                                "Injected failure before COMMIT");
                    }
                });
    }
};
~~~

This is a **test snippet**, assuming `jdbcDelegate`/`Payment` and active Spring transaction synchronization. `beforeCommit` runs during the commit sequence; if it throws prior to physical commit and the local transaction manager rolls back cleanly, the chunk's output must be absent. Never ship this hook to production and **never assume** all transaction managers/providers share identical callback ordering or commit-failure semantics.

### 17.3. Testing post-commit failures

A `TransactionSynchronization.afterCommit()` callback fires **only after physical commit succeeded** in the active transaction manager. If it throws:

- The database **cannot be rolled back merely because `afterCommit` threw**.
- The application/step may record an error in subsequent lifecycle phases.
- The worker may not yet have published its reply/ACK.

This test is invaluable to prove **exception status and business durability are distinct**. If the application must notify downstreams, never rely solely on in-memory callbacks; use a crash-recoverable outbox/ledger.

### 17.4. Network cut around COMMIT

For the hard F4 case, use a fault proxy / network injection in **staging**:

~~~text
Worker  -->  Fault proxy  -->  PostgreSQL
                     |
               DROP connection
               right during COMMIT
~~~

Even a fault proxy cannot always prove whether the server committed before the drop. Classify test outcomes as **confirmed rollback**, **confirmed commit**, or **unknown** by reading from a fresh connection and reconciling business keys. Never label every connection reset a rollback.

**Never inject faults into production to run tests.** Staging must use synthetic data, support resets/restores, and avoid harming other workloads.

## 18. Restart after rollback: progress must never jump past uncommitted data

In Spring Batch, a `FAILED` job can normally restart when configuration and `JobInstance` allow. On restart:

1. Use the **same identifying `JobParameters`** for the same input snapshot.
2. Rely on persisted `JobRepository` and `ExecutionContext` to find valid progress.
3. Keep job/step/reader/partition names stable.
4. Readers must support checkpoints with consistent sort keys/input ordering.
5. Writers must be idempotent for replayed items/chunks.
6. Prevent old workers from processing the same work unit concurrently without side-effect protection.
7. Finally reconcile the business key set, not just `writeCount`.

### 18.1. Progression example

~~~text
Input snapshot: payments 1..1,003
Chunk size: 250

Commit chunk 1: 1..250
Commit chunk 2: 251..500
Chunk 3:        501..750 (writer throws, ROLLBACK)
Job FAILED

Restart same JobInstance:
  last valid checkpoint ~ 500 (per reader/stream semantics)
  reprocess uncommitted data
  commit 501..750, 751..1,000, 1,001..1,003

Expected final output:
  exactly 1,003 unique payment IDs
~~~

`last valid checkpoint ~ 500` is **logical illustration**, not an absolute guarantee across every paging/cursor/multi-threaded reader or database schema. Tests must inspect actual `ItemStream`/`ExecutionContext` state rather than guessing from `readCount` that resumption starts at row 501.

### 18.2. Idempotent writer with unique business keys

~~~sql
INSERT INTO posted_payments
    (snapshot_key, payment_id, account_id, amount_cents)
VALUES
    (:snapshotKey, :paymentId, :accountId, :amountCents)
ON CONFLICT (snapshot_key, payment_id) DO NOTHING;
~~~

With a unique key, a row committed before a crash will not be inserted again on replay. However, if the same key arrives with a differing payload/amount, `DO NOTHING` masks data corruption; enforce checksum/version validation and immutable snapshot contracts.

For additive updates, a unique constraint **on the aggregate row** is insufficient for idempotency: pair an **event ledger in the same transaction** as applying the delta (as in section 11).

### 18.3. JobInstance, JobExecution, and StepExecution

| Entity | Identity | Impact on rollback/restart |
|---|---|---|
| `JobInstance` | Job name + identifying `JobParameters` | Identifies the logical job to restart |
| `JobExecution` | One run/attempt of a `JobInstance` | Retries/restarts create new executions |
| `StepExecution` | One run of a step/partition | Holds its own counts/context/status |
| **Business key** | E.g. `snapshotKey + paymentId` | Must stay stable across executions/retries to block double effects |

**Never use `stepExecutionId` as the sole business deduplication key**, because restarting the same logical input creates a new attempt with a different ID.

### 18.4. Never use a random `run.id` to "fix" a failed job

If every resubmit passes:

~~~text
JobParameters: snapshotKey=rollback-snap-001, run.id=<random>
~~~

then Spring Batch treats it as a **new `JobInstance`**; metadata and checkpoints from the failed instance are bypassed. This can accidentally reprocess all business inputs and create duplicate effects if writers are not idempotent.

Only create a new instance when the business contract genuinely intends **a brand-new run**, never to mask rollback/metadata failures.

## 19. Remote chunking: rollback sits at both ends of the pipeline

**Remote chunking** differs from remote partitioning: the manager **reads items and creates chunks**, while workers receive chunks, process/write, and return results via messaging. Because the reader lives on the manager, source checkpoints cannot be interpreted like a remote partition worker's reader.

~~~mermaid
flowchart LR
    R["Manager ItemReader"] --> C["Manager chunks + request messages"]
    C --> Q[(Broker)]
    Q --> W["Worker ItemProcessor / ItemWriter"]
    W --> DB[(Business DB)]
    W --> A["Reply / ACK"]
    A --> M["Manager aggregates/checkpoints"]
~~~

### 19.1. What tests must be added?

- Worker runs SQL then throws: **business chunk transaction** rolls back cleanly; manager handles error/retry per contract.
- Worker business commit succeeds yet reply is lost: manager may resend the **same chunk**; writer is idempotent.
- Manager reader/metadata checkpoints before worker truly commits: test proves no items are dropped on worker crash.
- Broker redelivers the same chunk: zero duplicate business output.
- Manager restarts with pending messages: chunk/attempt correlation prevents old messages from corrupting new runs.
- Concurrent worker chunks hit the same aggregate key: avoid lost updates, lock contention, and double-applied events.

Never infer from manager `reader.readCount` that the worker database committed matching rows. **ACKs/replies and JDBC commits cross separate resource boundaries** unless the topology provides strong coordinated transactions tested under failure modes.

### 19.2. Transactional queue readers and buffering

In some Batch architectures, an item reader reads from a transaction-aware queue; rollback can return messages to the queue. Spring Batch exposes configuration flags around "reader is transactional queue" depending on version to adjust buffering/replay. Picking the wrong mode can cause:

- Items processed twice via both framework buffering and broker redelivery.
- Lost items if messages ACK outside the transaction and the chunk fails.
- Tests passing with `ListItemReader` while production JMS/Kafka semantics diverge.

Test the actual reader/broker with **ACK/offset commits**, transaction managers, and retry settings rather than assuming every `ItemReader` behaves identically after rollback.

## 20. Inspecting transaction rollback counts and metadata meaningfully

`StepExecution` holds:

- `getReadCount()`, `getWriteCount()`, `getFilterCount()`.
- `getReadSkipCount()`, `getProcessSkipCount()`, `getWriteSkipCount()`.
- `getCommitCount()`, `getRollbackCount()`.
- `getStatus()`, `getExitStatus()`.
- `ExecutionContext` with reader/writer state when `ItemStream` saves checkpoints.

### 20.1. Why isn't `rollbackCount` the "number of rolled-back SQL rows"?

One rollback can undo **500 SQL statements**, or **zero SQL** if the reader failed before the writer. One SQL batch may send many statements before transaction rollback. Conversely, an external API failure can throw without rolling back the external side effect.

`rollbackCount` helps inspect **framework transaction attempts**, not rejected business rows. `writeCount` does not equal newly committed rows when using `ON CONFLICT DO NOTHING`, skips/retries, bulk writers, or non-standard writer side effects.

### 20.2. Reading metadata after tests

In PostgreSQL using the matching Spring Batch 5.x metadata schema:

~~~sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       READ_SKIP_COUNT,
       PROCESS_SKIP_COUNT,
       WRITE_SKIP_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

This is a **read-only query**; verify column names for your installed schema version. In remote partitioning, inspect **both the manager step and every worker partition `StepExecution`**. A `FAILED` manager can contain completed worker steps; that is valid when those chunks/partitions already committed.

### 20.3. Explaining test failures with evidence

A good failure report captures:

~~~text
jobExecutionId: 720
stepExecutionId: 1234
workerInstanceId: worker-a
partitionName: partition-0003
failurePoint: AFTER_SQL_BEFORE_COMMIT
businessTransactionManager: businessTxManager
businessDataSource: paymentsDb
metadataDataSource: batchDb
expectedChunkKeys: [501..750]
committedChunkKeysAfterFailure: []
previousCommittedKeys: [1..500]
jobStatus: FAILED
rollbackCount: > 0 (observed)
~~~

This is a **report template**, not live output or logs from an executed job. `failurePoint` must be instrumented at the real boundary; never label an exception thrown after writer return as `AFTER_SQL_BEFORE_COMMIT` without controlling commits.

## 21. Observability: tracking rollbacks without fabricating metrics

A useful failure dashboard links three classes of evidence:

| Source | Metric/log | Explains |
|---|---|---|
| Spring Batch | Job/Step status, commit/rollback/skip/retry counts | Framework progress |
| Worker | Writer-call duration, chunk error counts, transaction retry categories | Attempts and error handling |
| Business DB | Unique committed keys, checksums, transaction/wait/lock evidence | Actual outcomes |
| `JobRepository` DB | Metadata write/read latency, stale `STARTED` executions | Coordination and checkpoints |
| Broker | Queue age, redeliveries, ACK/reply, DLQ | Recovery/routing |
| JVM/Pool | Hikari active/pending/acquire p95, CPU/GC, thread activity | Resource causes of rollbacks/timeouts |

### 21.1. PostgreSQL transaction and wait metrics

Database-level transaction overview:

~~~sql
SELECT datname,
       xact_commit,
       xact_rollback,
       deadlocks,
       conflicts,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
~~~

These counters are **database-wide cumulative totals** and may include other applications, so you cannot attribute every rollback to one Spring Batch worker. Compute rates from deltas between two samples and account for co-located workloads.

When suspecting DB locks:

~~~sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY transaction_age DESC NULLS LAST;
~~~

`transaction_age` is transaction duration, **not** exact lock wait time. Use `pg_blocking_pids` and SQL/transaction traces to pinpoint blockers. Avoid heavy polling every second in production if it adds load.

### 21.2. Separating metric stages

These names are **custom instrumentation suggestions**, not metrics exported automatically by Spring Batch:

~~~text
batch.chunk.writer.items.attempted
batch.chunk.write.call.duration
batch.chunk.rollback.observed
batch.chunk.commit.duration
batch.step.retry.attempts
batch.step.skip.events
batch.business.unique.keys.committed
batch.worker.active.executions
batch.broker.redelivery
~~~

Incrementing a counter inside `ItemWriter` measures **attempted** items, not committed ones. Incrementing inside `afterCommit` uses an in-memory callback that **fails to run on crash** and does not know how many new rows `ON CONFLICT DO NOTHING` actually inserted. Use the business ledger/output as the reconciliation source.

### 21.3. Avoiding high-cardinality metric labels

Prometheus labels must use bounded values: `logicalJobName`, `stepRole`, `errorCategory`, `poolName`, `environment`, `statusCategory`. Put `jobExecutionId`, `stepExecutionId`, `requestId`, `partitionName`, raw input paths, and business keys in structured logs/traces or audit stores rather than long-lived time-series labels.

Never emit a separate time series per failing item; scaling to 10 million items will overwhelm monitoring systems.

## 22. Designing integration tests with real PostgreSQL and broker

A unit test with `SimpleMeterRegistry` or a mocked writer tests callbacks, never physical JDBC rollbacks. An H2 integration test differs from PostgreSQL on SQLStates, row locks, transaction isolation, `ON CONFLICT`, and savepoints.

### 22.1. Minimal Testcontainers infrastructure

Section 6 already showed `PostgreSQLContainer` for chunk rollbacks. For remote workers, add a **broker container matching your transport** (RabbitMQ/Kafka/JMS) and separate contexts/processes:

~~~text
JUnit/Test harness
     |
     +--> PostgreSQL (Spring Batch metadata + business schema)
     +--> Real broker (durable request/reply per config)
     +--> Worker process A  ---+
     +--> Worker process B  ---+--> Shared metadata and DB
     +--> Manager process
~~~

**Two workers running on two threads in the same JVM** is a helpful concurrency integration test, yet **does not prove** socket disconnects, isolated application contexts, process kills, broker reconnects, or mixed-version deliveries. In remote partitioning tests, workers must share `JobRepository`, step names, and converters accurately.

### 22.2. E2E rollback scenario

1. Seed an immutable input snapshot and empty output table.
2. Build 4 half-open partitions `[1,252)`, `[252,503)`, `[503,754)`, `[754,1004)`.
3. Start at least two worker processes and confirm broker consumers are ready.
4. Manager creates `StepExecution`s and dispatches work.
5. Inject a pre-commit writer failure on the partition holding key 600 while other partitions commit.
6. Wait for job failure within a **bounded deadline**; capture `JobRepository` state and logs.
7. Query the business DB: failing chunk rolled back while already-committed chunks/partitions remain.
8. Stop/drain old workers and restart the same `JobInstance`/snapshot/partition plan.
9. Reconcile **1,003 expected keys** and total `5,035,060`.
10. Verify duplicate requests/replies/ACKs cause zero double effects.

The injection point must sit at the business DB's **physical transaction boundary**. Injecting an error on the manager before workers start tests dispatch failure, **not post-writer-SQL rollback**.

### 22.3. At least two classes of tests

| Test class | Tools | Proves |
|---|---|---|
| **Business rollback** | Spring Batch Test + real PostgreSQL, single worker | Chunk transactions and DB outputs |
| **Distributed recovery** | Real broker + shared repository + ≥2 worker processes | Redelivery, crashes, metadata/correlation, and idempotency |

Do not skip the first class to run only flaky E2E tests: when E2E fails at the broker, transaction bugs become hard to isolate. Nor should you stop at the first class and declare the whole remote topology safe.

## 23. Layered transaction rollback test matrix

A strong test suite includes **concrete variants** with expected outputs and expected metadata, not just one "writer throws" test.

| Test ID | Scenario | Expected business output | Expected metadata / recovery |
|---|---|---|---|
| TX-01 | Writer throws after SQL, before commit of chunk 1 | **Zero chunk-1 rows** | Step/Job `FAILED`, rollback evidence |
| TX-02 | Chunk 1 commits, chunk 2 throws | Only chunk-1 rows | Job `FAILED`, restarts from valid progress |
| TX-03 | Reader throws before writer | Zero writes for failing chunk | Retry/failure per policy |
| TX-04 | Processor fails permanently | Zero partial writes for failing chunk | Skip/fail per configured policy |
| TX-05 | JDBC batch statement k hits constraint | Zero new committed rows from **same failing TX** | Rollback; error not swallowed |
| TX-06 | JPA flush then throw | DB keeps zero entity rows from failing TX | Step `FAILED`, persistence context handled |
| TX-07 | Transient fault retried once | Single set of unique outcomes | Bounded retry and valid Step status |
| TX-08 | Skip one invalid item | Valid items commit once | Accurate `SkipCount`/`ExitStatus` |
| TX-09 | Exceed skip limit | Only policy-committed chunks | Step `FAILED`, no false success |
| TX-10 | `REQUIRES_NEW` audit commits, outer rolls back | Audit may remain, payment rolls back | Test documents side-effect split |
| TX-11 | Concurrent transactions: A rolls back, B commits | Only B's output | No cross-rollback |
| TX-12 | Two workers contend on same balance row | Balance matches all unique committed events | No lost updates / double applies |
| TX-13 | PostgreSQL deadlock `40P01` | Zero partial effects from aborted TX | Bounded full-transaction retry |
| TX-14 | PostgreSQL serialization `40001` | Serializable outcome per contract | Retry honoring isolation semantics |
| TX-15 | Commit response lost | Output may or may not have committed | Reconcile before replay |
| TX-16 | Crash after business commit, before metadata | Output present; metadata may be stale | Idempotency and restart |
| TX-17 | Broker redelivers request | Single logical business effect | Zero duplicates even after ACK loss |
| TX-18 | Manager crashes, worker still running | Zero double-execution side effects | Accurate ownership/recovery |
| TX-19 | Worker A rolls back, worker B commits | A's chunk absent, B's chunks present | P0 `FAILED`, P1 `COMPLETED` |
| TX-20 | Restart with same identifying params | Exact expected key set | Proper resume/`JobInstance` |
| TX-21 | Restart with altered partition plan | Must detect / never silently pass | Checkpoint contract protected |
| TX-22 | External API inside chunk fails after send | Sent side effect does not auto-rollback | Outbox/compensation test |
| TX-23 | Outbox row + business row share TX | Both roll back together on throw | Post-commit relay retries cleanly |
| TX-24 | Pool starvation across two worker TXs | Zero data loss | Deadlines and pressure metrics |
| TX-25 | Multi-threaded step reader state race | Exact output with no gaps/duplicates | Reader/`StepExecution` thread safety |

### 23.1. Expected artifacts per test

**Never hardcode `JobStatus=FAILED` for every scenario.** In tests that retry and succeed, the job can finish `COMPLETED`. In valid skip tests, the job can also succeed per policy. In hard-kill crash tests, metadata can stay `STARTED` temporarily until recovery; never force it immediately to `FAILED` if the infrastructure lacks that mechanism.

Document for every test:

~~~text
inputSnapshot
expectedInitialBusinessState
failureBoundary / injectedException
expectedRollbackScope
expectedCommittedBusinessKeys
expectedStepExecutionStates
expectedRetries / skips
expectedEndStateAfterRestart
timeout / cleanup
~~~

### 23.2. Can a rollback test have multiple valid intermediate outcomes?

Consider losing the network right during `COMMIT`: **the client does not know** whether the server committed. A test cannot demand every network-cut injection yield the **exact same pre-check DB state**. However, **after reconciliation**, the final state must uphold all invariants:

- Zero double business effects.
- Zero dropped valid business inputs.
- Metadata/retry states are recoverable.
- Unknown commit outcomes are detected and resolved via read-after-failure / unique keys.

A test can have **two realistic branches** (commit or rollback), yet both must converge on **one accurate final business outcome** after recovery.

## 24. Splitting the test suite across CI gates

You do not need multi-process fault injection on every unit test. Know which tier is under test:

| Gate | Tools | Suggested cadence | Requirements |
|---|---|---|---|
| **G1 Unit** | JUnit 5, mocked writers/policies, pure functions | Every PR | Exception classification, retry/skip rules, partition ranges |
| **G2 JDBC transaction** | PostgreSQL Testcontainers + Spring Batch step | Every PR | Writer throw-before-commit, partial chunks, metadata/data oracle |
| **G3 Concurrency** | Real PostgreSQL, threads/barriers | Critical PRs | A rollback/B commit, hot keys, pools, isolation |
| **G4 Messaging/remote** | Real broker, shared `JobRepository`, ≥2 worker processes | Merge/release | Worker crash/redelivery, manager aggregation, stale workers |
| **G5 Resilience/load** | Staging fault proxies, chaos controls, benchmarks | Periodic/release | Unknown commits, network partitions, rolling deploys, retry storms |

These gates are **process recommendations**, not built-in Spring Batch features. When CI lacks Docker, record **which gates could not run** and keep G2/G4 on container-capable runners; never replace a Testcontainers integration test with a mock and claim equal fidelity.

### 24.1. Preventing flakiness with conditions instead of sleeps

- Use `CountDownLatch`/`CyclicBarrier`/test hooks to pause transactions at exact boundaries.
- Use `Future.get(timeout)` or Awaitility for repository/DB states with finite deadlines.
- Give each thread/process its own transactions; never share one JDBC `Connection` arbitrarily.
- Keep the immutable snapshot, schema/constraints, and input ordering fixed.
- Prevent cleanup races: stop old workers before wiping fixtures/schemas.
- Capture fault points, DB SQLStates, transaction statuses, and process identities.
- When tests time out, preserve metadata/logs/DB wait states for analysis instead of merely raising timeouts.
- Never enforce tight p95 performance thresholds on shared CI runners.

### 24.2. Protecting test environments

Fault hooks, intentional deadlocks, connection kills, and poison messages must run only in **test/staging** on synthetic data. Never expose a public endpoint capable of killing workers, mutating `BATCH_STEP_EXECUTION`, or dropping production transactions.

## 25. Runbook when transaction rollback behaves unexpectedly

An incident usually begins with one of these symptoms:

- Job `FAILED` yet output contains rows from a chunk thought to have rolled back.
- Worker retries the same item and doubles an amount.
- Chunks roll back continuously while Hikari pending counts / DB locks climb.
- Job `COMPLETED` yet valid business keys are missing from output.
- Worker/broker reply arrives late, leaving the manager unsure whether the business transaction committed.

### Step 1 — Lock down the investigation scope

Capture `jobName`, identifying `JobParameters`, input snapshot/cutoff, `JobInstance`, `JobExecution`, worker `StepExecution`s, and partition names. If an old worker is still active, resolve ownership before redispatching work.

### Step 2 — Confirm the exact fault point

Did failure occur before writer, mid-JDBC batch, after `executeBatch` before COMMIT, during COMMIT, or after COMMIT before reply? **This is the first question**, not "did the job throw an exception?". Without knowing the boundary, never guess rollback happened.

### Step 3 — Inspect the transaction manager and physical resources

- Which `PlatformTransactionManager` does the step builder use?
- Which datasource does the writer's `JdbcTemplate`/EntityManager target?
- Is there auto-commit, a second connection, `REQUIRES_NEW`, or an external API?
- Do business DB and metadata DB share one local transaction?
- Do custom listeners invoke non-transactional resources?

If the manager is wrong, fix wiring and add a "write then throw" regression test rather than tweaking exception handling.

### Step 4 — Query the database in an independent transaction

Compare exact keys/amounts/checksums for the failing chunk and prior chunks. On PostgreSQL, use a separate connection after job/workers stop to confirm **committed state**. Never rely solely on `writeCount` or SQL execution logs.

### Step 5 — Analyze the fault-tolerance policy

Inspect `retryLimit`, `skipLimit`, `noRollback`, exception classification, and transaction propagation. Once a DB transaction aborts, roll it back before retrying; never execute further SQL inside the failed physical transaction.

### Step 6 — Check contention and resource pressure

Collect `pg_stat_activity`/`pg_blocking_pids`, Hikari active/pending/acquire times, DB CPU/WAL/IO, and rollback/deadlock counters. `40P01` deadlocks or `40001` serialization failures may be **concurrency side effects** rather than business validation bugs.

### Step 7 — Prevent double side effects during recovery

Before restarting or redispatching:

- Verify already-committed business rows.
- Ensure writers enforce unique business keys or event ledgers.
- Assess already-fired external API/file/broker side effects.
- Check whether old workers are still active and verify stale requests/leases/fencing.
- Verify the input snapshot and partition plan stayed unchanged.

If commit outcomes are unknown, **reconcile before retrying**. Never inject a random `run.id` to force a new job when the goal is restarting.

### Step 8 — Restart via the Spring Batch lifecycle

Use the `JobOperator`/`JobRepository` procedures matching your version and operational permissions; never edit `BATCH_*` metadata directly. Keep identifying parameters and replay uncommitted chunks per `ExecutionContext`/reader semantics. For remote workers, monitor specific `StepExecution`s and manager aggregation.

### Step 9 — Reconcile all business outputs

Do not check counts alone: use bidirectional `EXCEPT`, checksums/aggregates, and unique constraints. One missing row and one duplicated row cancel out in totals. For transforming/filtering pipelines, compare against the expected transformed set.

### Step 10 — Ramp load back up gradually and add regression tests

If failures stemmed from DB locks or pool starvation, throttle worker concurrency/in-flight partitions and retry storms during recovery. Once output is verified, record the failure boundary, SQLState, and transaction topology, and add a deterministic test to prevent recurrence.

## 26. Dangerous anti-patterns

| Anti-pattern | Why the test can lie | Fix |
|---|---|---|
| Asserting only `JobExecution.FAILED` | Hides what committed in the business DB | Query committed keys from an independent connection |
| Annotating JUnit test `@Transactional` and asserting 0 rows | Test transaction rollback masks real leaks | Commit fixtures separately; never auto-rollback oracle checks |
| Mocking `JdbcTemplate.update` and claiming rollback | Mocks have no physical transactions | PostgreSQL Testcontainers |
| Swallowing exceptions inside writer without rethrowing | Framework may COMMIT the failing chunk | Classify errors and propagate/mark rollback per contract |
| `REQUIRES_NEW` everywhere "to avoid losing data" | Inner commits escape chunk rollback | Share transaction or use an intentional separate ledger |
| Treating `flush()` as `COMMIT` | Flushed changes can still roll back | Assert after transaction boundaries |
| Treating `BatchUpdateException.updateCounts` as committed rows | SQL executed ≠ durable transaction | Read DB after transaction resolution |
| Assuming `Job FAILED` rolled back all chunks | Earlier chunks already COMMITted | Test partial progress and restart |
| Assuming one failing partition rolls back the cluster | Workers run separate transactions | Test P0 failed / P1 committed concurrently |
| Treating `rollbackCount` as rolled-back row count | Counter tracks framework TX attempts | Query affected committed business keys |
| Using `Thread.sleep` to induce races | Flaky / proves zero overlap | Latches/barriers/fault hooks |
| Sharing one JDBC `Connection`/`EntityManager` across threads | Breaks thread safety / TX isolation | `TransactionTemplate` / thread-bound resources |
| Using H2 for PostgreSQL deadlock/SQLState behavior | Semantics differ | Real PostgreSQL integration |
| Using random `run.id` on "restart" | Starts a new `JobInstance`, skips checkpoints | Same identifying parameters |
| Using `stepExecutionId` as business dedup key | ID changes across restarts | `snapshotKey + businessEventId` |
| Letting broker ACK before durable handoff unchecked | Loses messages on worker crash | Test ACK/replay/outbox |
| Single-worker test labeled concurrency test | Zero overlap | ≥2 threads/processes with evidence |
| Altering partition plans on restart | Checkpoints and ownership mismatch | Stable plan or dedicated migration |
| Directly editing `BATCH_*` tables to force success | Corrupts lifecycle/versions/contexts | Restart APIs and reconciliation |
| Overly tight timeouts across all CI runs | Flaky from runner contention | Reasonable functional deadlines; separate perf benchmarks |

## 27. Checklist before promoting rollback policies to production

- [ ] Clearly mapped **chunk / `StepExecution` / `JobExecution`** boundaries without mistaking `Job FAILED` for job-wide rollback.
- [ ] Identified which **transaction manager** each Spring Batch step uses.
- [ ] JDBC/JPA writers join the intended transaction-bound datasource/`EntityManager`.
- [ ] Zero accidental standalone auto-commit connections.
- [ ] Tested writer throwing **after executing SQL, before COMMIT** on a real database.
- [ ] Inspected post-rollback business data from a separate connection/transaction.
- [ ] Tested chunk 1 COMMIT, chunk 2 rollback without losing chunk 1.
- [ ] Tested reader, processor, and writer errors per dedicated policies.
- [ ] Tested `retry/skip/noRollback` and exception classification/rollback semantics.
- [ ] Never retries SQL inside an aborted PostgreSQL transaction.
- [ ] Checked metadata and business data states **independently**.
- [ ] Distinguished `getRollbackCount` from rolled-back business rows.
- [ ] Verified `writeCount` is not mistaken for newly committed row counts.
- [ ] Tested `EntityManager.flush()` then throw without confusing flush with commit.
- [ ] With multiple datasources, tested actual business/metadata transaction atomicity.
- [ ] Tested `REQUIRES_NEW` and savepoints/nested transactions where used.
- [ ] External API/email/file/broker side effects are not assumed JDBC-transactional.
- [ ] With outbox patterns, business mutations and outbox intents share one transaction.
- [ ] Stable idempotency keys / unique business keys protect retries/restarts/redeliveries.
- [ ] Conflicting payloads on duplicate keys are detected and handled, not hidden by `DO NOTHING`.
- [ ] Tested lost updates / hot-row concurrent transactions on real PostgreSQL.
- [ ] Proved at least two threads/transactions overlap via barriers rather than sleep.
- [ ] Evaluated thread safety for multi-threaded readers/writers/processors.
- [ ] `@StepScope` understood as per-`StepExecution`, not automatically per chunk thread.
- [ ] Parallel steps/partitions verify non-overlapping input coverage and output reconciliation.
- [ ] Remote partitioning shares `JobRepository`, matching step names, and execution identities.
- [ ] Tested worker A rollback, worker B commit, and manager aggregation.
- [ ] For remote chunking, verified manager reader checkpoints, worker writes, and broker replays.
- [ ] Tested pre-COMMIT and post-COMMIT crashes **separately**.
- [ ] Uncertain COMMIT outcomes are resolved via reconciliation/idempotency.
- [ ] Broker never ACKs prior to durable handoff unless work loss is permitted by policy.
- [ ] Restarts preserve identifying `JobParameters`, snapshots, and partition plans.
- [ ] Never directly edit `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` to force statuses.
- [ ] Bounded retries/backoff/jitter prevent lock and retry storms.
- [ ] Tested lost/delayed replies, duplicate deliveries, and stale workers on the target topology.
- [ ] Metrics track rollback/retry/lock/commit latencies, Hikari pending counts, and broker redeliveries.
- [ ] Never use JUnit `@Transactional` as an ambiguous test oracle.
- [ ] CI separates unit, JDBC integration, concurrency, multi-process remote, and fault injection.
- [ ] Bounded timeouts, deterministic fault hooks, logs/traces, and isolated fixture cleanup are in place.
- [ ] After recovery, exact business keys/checksums/aggregates match the input snapshot.

## 28. Hands-on exercises

### Exercise 1 — Basic chunk rollback

Starting from `ChunkRollbackIT` in section 6, have the writer `INSERT` IDs `1,2,3` and throw. Run with PostgreSQL Testcontainers and assert:

1. `JobExecution.status == FAILED`.
2. `StepExecution.rollbackCount > 0` per configuration.
3. `SELECT count(*) FROM tx_probe == 0` after the job ends.
4. When removing the `throw`, the job finishes `COMPLETED` and the table holds all three IDs.

Explain why assertion (3) must read from an independent transaction and cannot be replaced by Mockito `verify(jdbc.update(...))`.

### Exercise 2 — One chunk commits, next chunk rolls back

Input `1..7`, chunk size 3. Fail after the writer executes SQL for the chunk containing ID 5. Verify:

~~~text
Final business keys before restart: {1, 2, 3}
Job: FAILED
Keys 4, 5, 6, 7: absent from output
~~~

Then use a checkpointed reader and restart with identical identifying params; final output must contain `1..7`. Never use a singleton `ListItemReader` from a one-shot test as checkpoint/restart proof.

### Exercise 3 — Deliberately misconfiguring the transaction manager

In staging, point the business writer to a different datasource than the chunk transaction manager. Have the writer `INSERT` and throw. Observe business rows surviving due to auto-commit or a separate transaction. Fix wiring so the writer joins the right transaction and rerun; the test must flip from FAIL to PASS.

**Perform this only on a test database**, never break production transaction managers to simulate bugs.

### Exercise 4 — JDBC batch and constraint violations

Create a unique constraint on `(snapshot_key,payment_id)`. Have the writer persist a 100-item chunk where the 60th item violates the unique key. Inspect `BatchUpdateException`/SQLState per driver, roll back the full transaction, and query the DB post-failure. Answer: why don't JDBC update counts prove 59 new rows committed?

### Exercise 5 — JPA flush followed by rollback

Use `JpaItemWriter` or a custom writer calling `EntityManager.persist()` and `flush()`. Inject an exception **after flush before commit**. Query via a new `EntityManager`/connection to confirm zero rows remain. Inspect Hibernate SQL logs and explain why SQL executed yet rows vanished after rollback.

### Exercise 6 — Two concurrent transactions

Using `CountDownLatch`/`TransactionTemplate` from section 10, thread A inserts ID 101 and rolls back, while thread B inserts ID 202 and commits. Verify an independent query sees zero rows while both are uncommitted, and only ID 202 remains at the end. Shrink the JDBC pool deliberately to observe **pool starvation**, then restore test capacity.

### Exercise 7 — Lost updates and double application

Two workers receive distinct events both updating `account_id=42`. Force a race with a barrier:

- Wrong approach: `SELECT balance` then `UPDATE balance=<computed>`.
- Better approach: `UPDATE balance = balance + delta` inside a DB transaction.
- Replay-safe approach: unique event ledger `(snapshot,event_id)` plus balance update **in the same transaction**.

Write tests proving how the three designs behave under lost updates and duplicate delivery.

### Exercise 8 — Reproducible deadlock

In staging PostgreSQL, seed two account rows. Thread A locks/updates account 1 and waits at a barrier; thread B locks/updates account 2 and waits at the barrier. Past the barrier, A updates account 2 while B updates account 1. Observe `40P01` on one transaction, verify rollback, then retry the full transaction with max attempts/backoff. Never use sleep to "time" deadlocks.

### Exercise 9 — Retry and skip policies

Define a permanent `InvalidPaymentException`, a transient SQL exception, and configure:

~~~java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
.skip(InvalidPaymentException.class)
.skipLimit(2)
~~~

Write three test cases: single transient failure then success, one invalid item skipped, and three invalid items exceeding the skip limit. Reconcile exact output, skip/retry/rollback metadata, and writer side-effect replays. Contrast a valid `COMPLETED` job with a limit-exceeding `FAILED` job.

### Exercise 10 — Non-rolling-back side effects

Writer inserts a business row, sends a test message to a mock HTTP service, and throws. Query the DB to see the row rolled back while the mock service received the message. Replace direct sending with a transactional outbox; verify writer rollback removes **both business row and outbox row**, while after a successful commit, relay retries are deduplicated by the consumer.

### Exercise 11 — Real remote partitioning rollback

Using PostgreSQL + broker Testcontainers, a manager, and two worker processes, create four range partitions:

~~~text
P0 [1, 252)
P1 [252, 503)
P2 [503, 754)
P3 [754, 1004)
~~~

Make the worker handling P2 throw before commit on ID 600 while P0/P1/P3 proceed per policy. Verify committed chunk outputs, P2 metadata `FAILED`, and that the overall job does not report `COMPLETED`. Restart the same `JobInstance` and verify all 1,003 keys and total amount.

### Exercise 12 — Remote chunking and lost replies

Manager sends a 100-item chunk; worker `COMMIT`s cleanly yet the reply is blocked/dropped. Manager times out and may retry per contract. Use an idempotent writer so output holds 100 keys, inspect `StepExecution`/message correlation, and never treat broker ACK rate as committed business rate.

### Exercise 13 — Uncertain COMMIT outcome

With a test DB and fault proxy, sever the connection right during `COMMIT`. The test harness must not assume rollback. After connectivity returns:

1. Query business keys over a new connection.
2. If committed, do not reapply business effects.
3. If uncommitted, replay idempotently.
4. In both branches, final business output must be accurate.

Document what was instrumented to distinguish **confirmed commit**, **confirmed rollback**, and **unknown outcome**.

### Exercise 14 — Separating metadata DB from business DB

Create two independent PostgreSQL datasources/test schemas: one for `JobRepository`, one for business output. Inject failures at:

- Business SQL executed, not yet committed.
- Business committed, metadata not yet updated.
- Worker persisted metadata, reply lost.

For each case, test expected metadata/business states and recovery policies. Explain why `@Transactional` on the manager does not turn three resources into an atomic distributed transaction.

### Exercise 15 — Writing a runbook from an incident

A 16-partition job, after raising concurrency, logs:

~~~text
worker-A: SQLSTATE 40P01 (deadlock)
worker-B: StepExecution COMPLETED
worker-C: Hikari acquisition timeout
manager: 2 partitions FAILED
business DB: some unique events already exist
broker: redelivery count rising
~~~

Determine:

- Which partitions have committed chunks and which rolled back?
- Should pool size be increased immediately while the DB waits on locks?
- Which idempotency/ownership checks are needed before redispatching?
- How do you restart the right `JobInstance`?
- What evidence justifies declaring completion?

Propose a deterministic regression test to catch the root cause rather than merely raising timeouts.

### Self-check questions

- How does chunk rollback differ from job-wide rollback?
- Does `JobExecution.FAILED` prove all output vanished?
- Why isn't `JdbcBatchItemWriter.write`/`executeBatch` succeeding proof of commit?
- How does JPA `flush()` differ from `COMMIT`?
- Does transaction A rolling back undo committed transaction B?
- Why can `@Transactional` on a JUnit test corrupt the oracle?
- Is `StepExecution.rollbackCount` the count of rolled-back rows?
- When PostgreSQL reports `40P01` or `40001`, at what scope must you retry?
- Why can `REQUIRES_NEW` leave audit rows behind after an outer rollback?
- Why don't HTTP/email and broker ACKs join JDBC chunk transactions by default?
- When a commit response is lost, how do you know whether output persisted?
- Why must business deduplication keys stay stable across `StepExecution` attempts?
- Does `@StepScope` automatically make a reader thread-safe across chunk threads?
- How do remote partitioning and remote chunking differ in reader/checkpoint placement?
- Why must the partition plan stay fixed across restarts?
- What qualifies a rollback test as PASS on both data and metadata?

## 29. Summary

**Testing transaction rollback** in Spring Batch means verifying **physical commit boundaries and data accuracy** under failure, not merely confirming an exception occurred. In chunk-oriented steps, rollbacks are typically scoped to **the failing chunk's transaction**; prior committed chunks, independent workers/partitions, and external side effects are not automatically undone just because the job ended `FAILED`.

A reliable strategy begins with **executing SQL and throwing before `COMMIT` on real PostgreSQL**, inspecting outputs via an independent connection; then progressing through multi-chunk partial commits, concurrent transactions, deadlocks/isolation, retries/skips, split metadata/business DBs, lost ACKs, and worker crashes. On restart, keep identifying parameters, input snapshots, partition plans, and idempotent writers consistent so business outcomes apply strictly per contract.

**Final criterion:** after rollback, replay, or restart, every valid business event is applied the exact required number of times; zero out-of-transaction side effects are hidden, zero data is lost, and `JobRepository` states are fully explainable via real transaction evidence.
