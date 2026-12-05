# Transaction Behavior Changes When Upgrading Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain why **the exact same batch job** can change its rollback, commit, retry, and restart outcomes when upgrading Spring Batch, Spring Framework, Spring Boot, JDBC drivers, or the database.
- Distinguish **configuration API** changes from **actual transaction semantics** changes, especially when moving from Spring Batch 4.x to 5.x.
- Select and wire `JobRepository`, `DataSource`, and `PlatformTransactionManager` properly when configuring `StepBuilder`, tasklets, and chunk-oriented steps on Java 17 / Spring Batch 5.x.
- Verify chunk transaction boundaries, propagation, isolation, timeouts, rollback rules, writer side effects, and `ExecutionContext` checkpoints.
- Understand risks with **two transaction managers / two databases**: business commit succeeds while repository metadata fails to write, leading to replay.
- Distinguish retry/skip/`noRollback` from `JobInstance` restart and remote worker redelivery.
- Pinpoint failure windows when scaling via multi-threaded steps, parallel flows, partitioning, remote chunking, and remote partitioning.
- Write pre-/post-upgrade tests using JUnit 5, a JDBC repository, PostgreSQL, and controlled fault injection.
- Design a migration/rolling deployment with version pinning, schema/metadata compatibility, metrics, canarying, and a rollback plan.
- Judge an upgrade successful when **output data, metadata state, and recovery capability** all pass—not merely when the application compiles or the job reports COMPLETED.

## 1. Scenario: The Job Runs After Upgrading, Yet Checkpoints Are No Longer Accurate

In the **SPRING_BATCH_SCALING_OPERATIONS** module, applications scale large data workloads through multi-threaded steps, parallel steps, partitioning, and multiple workers. A minor mistake in transaction configuration can be amplified into millions of replayed records or a wave of failed partitions.

Suppose the `importOrders` job reads a snapshot of 12 million orders:

- Before upgrading, chunk size was 200, and writer and metadata shared the same database/transaction resource per a tested configuration.
- After upgrading, a developer switches to the new `StepBuilder` and accidentally injects the **transaction manager meant for JobRepository**, while the writer uses a different `DataSource`.
- A chunk successfully writes 200 orders into the business DB, yet updating the checkpoint or metadata fails on the repository database.
- Upon restart, the chunk can be re-read because metadata never recorded the new progress. If the writer is not idempotent, the system can produce double charges, duplicate emails, or duplicate rows.

This is not merely a build error. **Synchronized commit/rollback between business data and checkpoints** is a property that must be verified on upgrade.

~~~mermaid
flowchart LR
    U["Upgrade Spring Batch / Boot / JDBC"] --> C["API + transaction wiring"]
    C --> S["Chunk: read / process / write"]
    S --> B["Business commit"]
    S --> R["JobRepository checkpoint"]
    B --> O["Business output"]
    R --> P["Durable restart position"]
    O --> V{"Are both states consistent?"}
    P --> V
    V -->|"No"| X["Replay / missing / duplicate effects"]
    V -->|"Yes"| Y["Safe restart"]
~~~

**Key point:** never assume “a minor upgrade never alters transaction behavior” or “using `@Transactional` makes it safe”. Inspect the exact transaction manager, resource bindings, and execution path.

## 2. What Does “Transaction Behavior” Include?

In batch processing, this phrase encompasses several distinct properties:

| Property | Question to Verify | Consequence If Changed |
| --- | --- | --- |
| **Transaction boundary** | Starts/ends around which chunk, tasklet, or method? | More or fewer items commit together |
| **Transaction manager** | Which manager owns connections for reader/writer/repository? | Business DB and metadata are no longer atomic as expected |
| **Propagation** | Where are `REQUIRED`, `REQUIRES_NEW`, `NESTED` applied? | Separate connection checkout/commit, unexpected rollbacks |
| **Isolation** | `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`? | Visibility, lock contention, phantom/serialization failures |
| **Rollback rules** | Which exceptions trigger rollback? | Partial side effects or retries on stale state |
| **Retry/skip/recovery** | Can items/chunks be retried or skipped? | Attempt amplification, missing data |
| **Timeout** | How do transaction/query/pool/HTTP timeouts interact? | Chunks fail or hold connections too long |
| **Checkpoint persistence** | Do `ItemStream.update`/`ExecutionContext` and business writes commit in the same boundary? | Replayed or skipped items on restart |
| **Concurrency ownership** | How many threads/JVMs update the same StepExecution? | Metadata conflicts, stale workers |
| **External side effects** | Are emails/APIs/brokers inside the DB transaction? | Commit succeeds yet ACK is lost, duplicate effects |
| **Metadata serialization/schema** | Can the new version read old state? | Restart fails even without business DB errors |

In Spring Batch, **a COMPLETED StepExecution only describes Step lifecycle**, not proof that every side effect across independent systems committed exactly once.

## 3. Upgrade Path: 4.x → 5.x → Target Version

### 3.1. Distinguishing Breaking APIs from Breaking Runtime Semantics

Spring Batch 5.x pairs with the Spring Framework 6 ecosystem and requires Java 17 as its baseline. Several legacy builder/factory APIs from prior lines were replaced or discouraged. In Spring Batch 5.x Java config, `StepBuilder` takes `JobRepository` and chunk/tasklet configurations take an **explicit `PlatformTransactionManager`**.

This can expose old assumptions: applications previously relied on a transaction manager auto-selected via factory/auto-configuration. Mechanically porting code while picking the wrong manager changes transaction behavior even when item processing code is untouched.

### 3.2. Verification Matrix Across Compatibility Axes

| Upgrade Axis | What to Confirm | Do Not Assume |
| --- | --- | --- |
| Spring Batch 4.x → 5.x | Job/Step builder APIs, Java baseline, repository config, metadata schema, serializers | “Only fixing imports preserves transactions” |
| Spring Batch 5.x minor → minor | Release notes, deprecated APIs, retry/restart behavior, repository configuration | “Minor upgrades never affect transactions” |
| Spring Batch 5.x → 6.x or newer line | Compatibility matrix, official migration guide of the **target** version, actual APIs/DDL | Never treat 5.x code/DDL as guaranteed for 6.x |
| Spring Boot 2.x → 3.x | DataSource/transaction auto-config, bean names, Java/Jakarta, Actuator instrumentation | “Any bean of the same type is interchangeable” |
| JDBC driver/database upgrade | SQLSTATE mapping, auto-commit, cursor holdability, isolation/locks/timeouts | “Without changing Spring Batch, transactions stay identical” |
| Broker/client upgrade | ACK/redelivery semantics, transaction scope, retries, and DLQ | “Broker ACK equals business DB commit” |

This table points out areas that must be **proven against your exact version set**. Not every case listed here has an announced default behavior change. Reading release notes, schema migrations, and running integration tests remain mandatory.

### 3.3. Lock Down a BOM Instead of Mixing Versions

Do not take one class from a Spring Batch 5.2 guide, an arbitrary `spring-retry`, and an incompatible Spring Boot release and expect smooth operation. Use a supported BOM/dependency management, pin tested versions, and record:

~~~text
Java runtime
Spring Boot
Spring Framework
Spring Batch
Spring Retry
JDBC driver
Database server
Broker / integration libraries
Schema migration revision
~~~

This inventory must live in your release artifact/runbook to reproduce pre-/post-upgrade results.

## 4. API Example: From StepBuilderFactory to StepBuilder with Explicit Transaction Manager

### Legacy Configuration to Recognize Intent

In Spring Batch 4.x projects, you may encounter code like:

~~~java
// Snippet illustrating Spring Batch 4.x style, NOT intended as
// compilable new source code for Spring Batch 5.x.
@Autowired StepBuilderFactory stepBuilderFactory;

@Bean
Step importStep() {
    return stepBuilderFactory.get("importStep")
            .<Order, Order>chunk(200)
            .reader(orderReader)
            .writer(orderWriter)
            .build();
}
~~~

In older environments, the factory/framework could supply `JobRepository` and a transaction manager according to app wiring. When migrating, **know which manager is actually used**; do not merely rename classes.

### Spring Batch 5.x / Java 17 Configuration

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.transaction.PlatformTransactionManager;

record Order(String snapshotId, long orderId, String payload) {}

@Configuration
class OrderStepConfiguration {

    @Bean("importOrdersStep")
    Step importOrdersStep(
            JobRepository repository,
            @Qualifier("businessTransactionManager")
                PlatformTransactionManager businessTxManager,
            @Qualifier("orderReader")
                ItemReader<Order> reader,
            @Qualifier("orderWriter")
                ItemWriter<Order> writer) {

        return new StepBuilder("importOrdersStep", repository)
                .<Order, Order>chunk(200, businessTxManager)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
~~~

**Meaning:**

- `JobRepository` handles execution metadata; that does not mean `businessTxManager` automatically manages all repository transactions.
- `chunk(200,businessTxManager)` specifies the manager coordinating the Step's chunk transactions.
- `orderWriter` must use a resource actually managed by the **selected manager**, or have a separate contract when resources differ.
- `@Qualifier` prevents accidentally picking the wrong manager when multiple `PlatformTransactionManager` beans exist.
- `Order`, `orderReader`, `orderWriter`, datasource, and repository are components the application must supply. The snippet shows core configuration, not a standalone runnable project.

### For a Tasklet Step

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.transaction.PlatformTransactionManager;

@Bean("validateSnapshotStep")
Step validateSnapshotStep(
        JobRepository repository,
        @Qualifier("businessTransactionManager")
            PlatformTransactionManager txManager) {

    return new StepBuilder("validateSnapshotStep", repository)
            .tasklet((contribution, context) -> {
                // Only perform validation matching the transaction/resource
                // managed by this manager.
                return RepeatStatus.FINISHED;
            }, txManager)
            .build();
}
~~~

Both `TaskletStep` and chunk steps need transaction manager audits during migration. Never assume a `Tasklet` only reads input so every side effect will automatically roll back on failure.

## 5. JobRepository Transaction Does Not Equal Chunk Transaction

In JDBC architectures, distinguish **metadata transactions** from **business transactions**.

~~~mermaid
flowchart TD
    JOB["JobLauncher / Job"] --> ST["Chunk Step"]
    ST --> TM["PlatformTransactionManager used by Step"]
    ST --> JR["JobRepository"]
    TM --> BD["Business DataSource"]
    JR --> RM["Repository transaction configuration"]
    RM --> RD["Metadata DataSource"]
    BD --> O["Output rows / side effects"]
    RD --> E["StepExecution / ExecutionContext"]
~~~

If business logic and repository share a properly configured transaction resource, data updates and checkpoints **can** commit/roll back together inside the chunk transaction. If they use two distinct resources/transaction managers, they **do not automatically have atomic commits**.

### Scenario Table

| Business Writer | Repository | Atomic Commit by Default? | What Must Be Prepared |
| --- | --- | --- | --- |
| Same DB, same local transaction/manager, proper wiring | Same resource | Can be atomic at chunk boundary once verified | Rollback/checkpoint integration tests |
| Different database, two local managers | Separate metadata DB | **No** by default | Idempotent writer, reconciliation, crash tests |
| JDBC target + HTTP side effect | Metadata in JDBC | **No** for HTTP calls | External idempotency keys/outbox |
| JDBC target + broker publish | Metadata in JDBC | **No** automatic shared tx | Outbox/dedup/ACK contracts |
| JDBC writer + inner `REQUIRES_NEW` | Metadata uses outer transaction | Independent commit in inner tx | Retry tests, ownership, and failure windows |

### An Error-Prone “Quick Fix”

Changing:

~~~text
chunk(..., businessTransactionManager)
~~~

to:

~~~text
chunk(..., repositoryTransactionManager)
~~~

simply because the latter bean is handy to inject can cause the writer to execute outside its expected transaction. A `JdbcTemplate` on another datasource is not automatically enlisted by that manager; business operations may autocommit or use a separate transaction. Job status and `COMMIT_COUNT` alone will not detect this.

## 6. Chunk Transaction Lifecycle: What Happens Around Commit?

Conceptual model for a chunk-oriented step:

~~~mermaid
sequenceDiagram
    participant S as Step / Chunk
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant D as Business DB
    participant J as JobRepository
    S->>S: Begin chunk transaction
    loop Items in chunk
      S->>R: read
      S->>P: process
    end
    S->>W: write batch
    W->>D: SQL / business writes
    S->>J: Persist state / execution metadata per lifecycle
    S->>D: Commit or rollback
    Note over D,J: Atomicity depends on resources + transaction wiring
~~~

This diagram does not guarantee the exact internal call/write sequence of every reader, fault-tolerant step, and repository. What must be tested is **durable state after every failure window**.

### Chunk Size Is Not Just About Performance

With `chunk(200, txManager)`, transactions are structured around groups of items, yet you cannot strictly assume “every 200 items create exactly one SQL transaction and one commit” in the presence of skips, filters, retries, read EOF, rollbacks, and custom writers. Increasing chunk size can:

- Reduce metadata/commit overhead.
- Hold connections/row locks longer.
- Increase the amount of work replayed upon failure before a checkpoint.
- Increase memory usage and JDBC batch sizes.
- Shift tail latency and deadlock probability when multiple workers write concurrently.

Evaluate chunk size alongside transaction latency, `READ_COUNT`/`WRITE_COUNT`/`COMMIT_COUNT`, unique business commits, DB lock waits, and restart correctness.

## 7. Rollback Behavior: Never Assume the Same Exception Always Behaves Identically

Spring Batch supports fault-tolerant read/process/write, retry, skip, and rollback policies. Actual behavior depends on the **phase where the exception occurs**, transaction manager, exception type, and Step configuration.

| Error Location | Behavior to Verify | Upgrade Risk |
| --- | --- | --- |
| Reader | Does the exception trigger rollback or get skipped/retried per policy? | Reader fails to rewind properly, checkpoint drifts |
| Processor | Are there side effects? How many times is an item reprocessed? | Emails/APIs called repeatedly on retry |
| Writer | Does the transaction roll back properly on SQL error? | Partial business commit / autocommit |
| ItemStream update | When is the checkpoint persisted, how does it roll back? | Missed or duplicated items after crash |
| Listener | Do Throwables/ExitStatus alter flow? | Job reports COMPLETED despite business errors |
| Metadata persistence | Does a repository failure roll back same-resource business data? | Replay from old checkpoint |
| External API/broker | Did the target commit before timeout? | Duplicate event/payment |

**Never make blanket claims that all errors in ItemReader/Processor/Writer roll back identically.** Spring Batch applies specific rules to read errors and fault-tolerant processing; when transactional guarantees matter, test your exact version and exact read/process/write path.

### Exception Classification Can Change Due to JDBC/Framework

After upgrading drivers or Spring Framework, the same SQLSTATE may translate into a different `DataAccessException` subclass. If a retry policy matches only one class, the system can switch from retrying to failing fast (or vice versa). Record:

- SQLSTATE/vendor error codes returned by the DB.
- Translated exception chains, without logging secrets inside messages.
- Configured `retry(...)`, `noRetry(...)`, `skip(...)`, `noRollback(...)`.
- Whether the transaction rolled back or any independent commit occurred.

### Do Not Use `noRollback` to Mask DB Errors

For SQL/constraint/deadlock errors that mark the transaction rollback-only, forcing `noRollback(...)` typically cannot turn a broken transaction into a successful commit. Rollback policies may be used for errors **proven safe not to roll back**, backed by integration tests verifying data correctness.

## 8. Fault-Tolerant Step Example: Explicit Retry/Skip Classification

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

Step createRetryingStep(
        JobRepository repository,
        PlatformTransactionManager businessTx,
        ItemReader<Order> reader,
        ItemProcessor<Order, Order> processor,
        ItemWriter<Order> writer) {

    var backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(250L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(4000L);

    return new StepBuilder("retryingImportStep", repository)
            .<Order, Order>chunk(200, businessTx)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(CannotAcquireLockException.class)
            .retry(TransientDataAccessResourceException.class)
            .retryLimit(4)
            .backOffPolicy(backoff)
            .build();
}
~~~

This is an illustrative Spring Batch 5.x configuration. `retryLimit` follows the specific semantics of the configured library/phase; test actual invocation counts rather than guessing from generic multiplication. Beans are left unwired to keep the snippet focused on the API. The Spring Retry dependency must be compatible with your Spring Batch release.

**Important migration note:** if pre-upgrade code broadly retried `SQLException` or `RuntimeException`, replacing it with a sharply classified policy is not a mere “refactor”: it changes recovery behavior and fail/skip decisions. Any such change must be reviewed as a business-logic change.

## 9. Transaction Timeout Differs from Query Timeout and Pool Timeout

A chunk can time out at multiple layers:

| Timeout | Typical Impact | Guaranteed to Roll Back Business DB? |
| --- | --- | --- |
| Transaction timeout | Transaction bounded by manager/DB | Depends on whether manager/driver enforces timeout and tx state |
| JDBC statement/query timeout | Statement exceeds limit | May require transaction rollback; DB/vendor-specific |
| Hikari `connectionTimeout` | Thread waits too long to borrow from pool | No connection acquired for that op; other ops may already be committed |
| JDBC socket/network timeout | Lost server response | May **not know** whether DB committed |
| HTTP request timeout | External API fails to reply in time | Unknown whether remote side effect completed |
| Broker ACK timeout | Acknowledgment not received on time | Does not prove consumer did not commit |

Do not treat raising `connectionTimeout` as a fix for transaction contention. It may merely keep threads waiting longer and trigger retry storms in another layer.

### Explicit Transaction Attributes Can Be Configured

~~~java
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.interceptor.DefaultTransactionAttribute;

// Example: pay attention to the real database's isolation behavior.
var txAttr = new DefaultTransactionAttribute();
txAttr.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRED);
txAttr.setIsolationLevel(
        TransactionDefinition.ISOLATION_READ_COMMITTED);
txAttr.setTimeout(30);

// Inside the builder of a chunk step that already has a transaction manager:
// new StepBuilder("...", repository)
//     .<Input, Output>chunk(200, businessTxManager)
//     .transactionAttribute(txAttr)
//     .reader(...).writer(...).build();
~~~

**Do not choose `READ_COMMITTED` or a 30s timeout just because the example does.** They must fit consistency needs, lock contention, processing duration, and your database driver. Default isolation may come from the database; hardcoding a different isolation level during migration can alter outputs and retry behavior.

## 10. Isolation and Optimistic Locking in JobRepository

`JobRepository` creates and updates execution metadata via the database. Especially when **two schedulers concurrently launch identical identifying JobParameters**, the transaction/isolation settings of creation methods affect whether duplicate launches are prevented.

### Configurations Worth Checking

- `isolationLevelForCreate` in JobRepository configuration: affects execution creation methods; do not confuse it with isolation of the entire business chunk.
- One scheduler/manager can race another scheduler; verify only one execution is permitted to own the job lifecycle.
- `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION` carry `VERSION` to detect some stale optimistic updates.
- ExecutionContext is serialized/persisted under its own workflow; never assume every context edit has independent compare-and-swap.
- Changing the transaction manager bean or isolation changes lock waits/deadlocks and exception types.

### Read-Only SQL for Inspection, Never Edit Framework Tables

~~~sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    VERSION,
    STATUS,
    START_TIME,
    END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
~~~

~~~sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    VERSION,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

**Never manually run `UPDATE BATCH_STEP_EXECUTION SET VERSION=...`** to “fix” retry/restart after an upgrade; doing so breaks optimistic locking and checkpoint correctness.

## 11. Two DataSources: Failure Window Between Business Commit and Checkpoint

When separating repository and business data, we commonly configure:

~~~text
repoDataSource      -> PostgreSQL metadata database
businessDataSource  -> PostgreSQL orders database

repoTransactionManager      -> manages metadata transactions
businessTransactionManager  -> manages business JDBC transactions
~~~

Two `PlatformTransactionManager` instances do not merge into a two-phase transaction simply by coexisting in the Spring context.

### Scenario: Commit Succeeds While Metadata Remains Stale

~~~mermaid
sequenceDiagram
    participant W as Batch Worker
    participant T as Business Transaction
    participant O as Orders DB
    participant R as JobRepository
    participant N as Restart Worker
    W->>T: Begin processing chunk N
    T->>O: INSERT/UPDATE 200 orders
    O-->>T: Commit OK
    Note over W,R: Crash / metadata write fails
    N->>R: Load last durable ExecutionContext
    R-->>N: Checkpoint at chunk N-1
    N->>O: Replay chunk N
    O-->>N: Duplicate/UPSERT depending on idempotency
~~~

This is a **possible window when resources do not share a transaction**, not a claim that Spring Batch always commits business data before metadata in a fixed order. The inverse window must also be considered if an application manages checkpoints itself: recording progress early before output commits can cause **skipped data**.

### How to Mitigate

1. **Prefer verifying a shared local transaction resource** for writer and metadata if architecture allows, rather than relying only on bean names.
2. When two DBs or HTTP/broker calls are genuinely required, use stable business operation identities and **idempotent writers**.
3. Persist immutable input snapshots/partition ranges to replay with identical business keys.
4. Reconcile source-to-target after recovery; never rely solely on `COMMIT_COUNT` or `WRITE_COUNT`.
5. If cross-system atomicity is required, evaluate outbox/saga or an appropriate transaction protocol; never assume picking `JtaTransactionManager` suffices when resources lack support.
6. Simulate failures **before commit**, **after business commit**, and **after metadata persist** in integration tests.

### Application-Owned Table Guarding Against Duplicates

~~~sql
CREATE TABLE app_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

INSERT INTO app_order_result (
    snapshot_id, order_id, source_version, payload
)
VALUES (:snapshotId, :orderId, :sourceVersion, :payload)
ON CONFLICT (snapshot_id, order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    payload = EXCLUDED.payload
WHERE (
    app_order_result.source_version,
    app_order_result.payload
) IS DISTINCT FROM (
    EXCLUDED.source_version,
    EXCLUDED.payload
);
~~~

This UPSERT pattern protects the **final database row** when replaying the same snapshot, but it does not automatically protect triggers, external APIs, emails, or broker publishes. Replaying a transaction requires business keys/operation IDs and proper reconciliation. Never use `ON CONFLICT DO NOTHING` across all records if business rules require failing when the same key arrives with conflicting payloads.

## 12. Transaction Propagation: `REQUIRED`, `REQUIRES_NEW`, and `NESTED`

When upgrading frameworks, inspect custom services using `@Transactional` inside ItemProcessor/ItemWriter.

| Propagation | Core Idea | Risk at Scale |
| --- | --- | --- |
| `REQUIRED` | Joins existing transaction or creates a new one | Rollback-only can poison the outer transaction |
| `REQUIRES_NEW` | Suspends outer and starts an independent transaction | Extra connection checkout; inner commit does not roll back with outer |
| `NESTED` | Savepoint inside existing transaction if supported | Driver/transaction manager may not support as expected |
| `NOT_SUPPORTED` | Runs outside current transaction | Side effects/autocommit may not roll back |
| `MANDATORY` | Requires an active transaction | Fails immediately if proxy/wiring did not open a transaction |

### Anti-Pattern: A New Transaction Per Item

~~~java
// Dangerous pattern if this service is called inside a chunk transaction.
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void auditItem(Order order) {
    // Can commit audit before the outer chunk fails.
    jdbcTemplate.update("INSERT INTO app_audit ...");
}
~~~

The result can be that `app_audit` commits while the orders chunk rolls back, and then retry writes another audit row. If auditing must stay synchronized with the business commit, keep it in the same transaction or use a transactional outbox as required.

### A Spring AOP Pitfall

~~~java
public void process(Order order) {
    saveInNewTransaction(order); // self-invocation inside the same bean
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void saveInNewTransaction(Order order) {
    // Standard Spring proxies do not intercept
    // internal calls like 'this.saveInNewTransaction(...)'.
}
~~~

With Spring proxy-based AOP, self-invocation bypasses `@Transactional`. If proxy/bean composition changes across an upgrade, runtime semantics can diverge unexpectedly. Extract the transactional method into a separate service bean invoked through its proxy or use `TransactionTemplate` deliberately, then test commit/rollback.

### Connection Pool Starvation When Using REQUIRES_NEW

If each of eight worker threads holds one connection for its outer transaction and simultaneously needs a second connection for `REQUIRES_NEW` from the **same pool with max=8**, all eight can block indefinitely until checkout timeout. Raising retries will not break this deadlock. Reduce nested transactions, reserve pool headroom, and monitor Hikari `active/pending/usage`.

## 13. Transaction Timeout and Isolation Settings: Migrations Must Measure the Real DB

Several isolation levels may be used:

- `READ_COMMITTED`: each statement sees committed data per DB semantics.
- `REPEATABLE_READ`: transaction snapshot/visibility rules can differ from `READ_COMMITTED`.
- `SERIALIZABLE`: DB may abort competing transactions with serialization failures, requiring full-transaction retries per policy.
- `DEFAULT`: lets the database/transaction manager choose; do not guess the exact level without checking DB config.

Switching from `DEFAULT` to an explicit level can increase retryable failures or change read visibility compared to before.

### PostgreSQL: Inspecting Backend State Under Contention

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

An `idle in transaction` session can hold snapshots/locks even while running no SQL; never equate `Hikari active` with PostgreSQL queries actively burning CPU.

### Two Timeouts Are Not Identical

Suppose transaction timeout is 30 seconds while an HTTP call inside the processor has a 40-second timeout: if code keeps holding the transaction/connection across the HTTP call, the Step can miss SLAs and rollback/commit behavior becomes unpredictable. Separate external I/O from critical transactions where architecture permits, using idempotency/outbox instead of holding DB locks across network calls.

### Do Not Change Isolation to “Fix” Restart

If the input source mutates while a reader pages/cursors over it, arbitrarily raising isolation does not guarantee a post-crash restart sees the exact same record set. You need an **immutable snapshot or stable watermark + deterministic ordering** alongside verified checkpoint semantics.

## 14. Cursor Readers, Paging Readers, and Transaction Connection Lifetime

For large workloads, reader choice also impacts transaction behavior:

| Reader | Operating Pattern | Upgrade Risk |
| --- | --- | --- |
| `JdbcCursorItemReader` | Can hold connection/cursor across Step `open() → close()` | Driver cursor holdability, autocommit/fetchSize, connection use/rollback |
| `JdbcPagingItemReader` | Queries page by page with sort keys | Offset/keyset paging, snapshot drift, transaction visibility |
| File `ItemStreamReader` | Does not use DB to read input | Checkpoint path/line count, file immutability |
| JPA reader | ORM/persistence context and transaction semantics | Flush/clear, lazy loads, connections, and retries |
| Broker/HTTP reader | Resource outside JDBC transaction | ACK/replay, API consistency, and backpressure |

### Cursor Reader Is Not a Stateless Statement

`JdbcCursorItemReader` typically opens a dedicated connection for the cursor; depending on `useSharedExtendedConnection` and proxy support, the connection interacts differently with chunk transactions. When changing JDBC drivers or transaction managers, test:

- Does the cursor stream according to `fetchSize` and real autocommit, or does the driver materialize the entire result set?
- When the writer rolls back, does cursor position reset properly per state/retry protocol?
- When a chunk commits, does the cursor stay usable or get closed by driver/server?
- After failover, does the reader reopen from its checkpoint over the **same immutable snapshot** or read mutated live data?
- Does pool budget cover long-lived cursor connections **plus** writer transaction connections?

Never enable `useSharedExtendedConnection=true` solely to shrink active connections without verifying driver/`ExtendedConnectionDataSourceProxy` support and restart semantics.

### Paging Also Requires a Unique Sort Order

A non-unique sort key can cause pages to return duplicate or skipped records, especially when DB isolation/config or source data shifts. With partitioning, split stable ranges over a snapshot/primary key and test restart after failures at page boundaries.

## 15. Multi-Threaded Step: Transactions Per Chunk Yet State May Be Shared

Multi-threaded steps allow multiple chunks to run concurrently via a `TaskExecutor`. Active transactions and connections scale with concurrency.

~~~mermaid
flowchart TD
    ST["One StepExecution"] --> CH1["Chunk thread A / tx A"]
    ST --> CH2["Chunk thread B / tx B"]
    ST --> CH3["Chunk thread C / tx C"]
    CH1 --> DB["Business DB"]
    CH2 --> DB
    CH3 --> DB
    ST --> JR["Shared StepExecution metadata"]
    CH1 --> S["Reader/writer shared state?"]
    CH2 --> S
    CH3 --> S
~~~

### Why Changing Transaction Manager Can Create Hard-to-Reproduce Bugs?

- If the new manager does not manage the writer datasource, chunk writes may autocommit even when the step rolls back.
- If shared reader/writer objects are not thread-safe, chunks can read/write overlapping items.
- `@StepScope` binds beans to StepExecution, **not a separate bean instance per thread** inside the same Step.
- A slow chunk or retry causes chunks to complete out of read order.
- Reader `ExecutionContext`/checkpoints do not naturally represent the exact committed set when chunks finish out of order.
- Higher metadata concurrency can surface `JobRepository` lock contention or optimistic locking conflicts.

### Safer Tuning

1. Establish a baseline at concurrency 1 and verify business reconciliation.
2. Increase 2 → 4 → 8 slots within DB pool/lock capacity.
3. Inject an error in one chunk while letting another chunk finish first.
4. Kill the JVM and restart the same JobInstance.
5. Reconcile output unique keys/versions and metadata checkpoints.
6. If thread safety/checkpoints cannot be guaranteed, **partitioning** with separate `StepExecution`s may fit better.
7. Never use `Thread.sleep` to “force ordering” in production; use latches in tests to control schedules.

**Transaction per chunk does not create end-to-end exactly-once** if reader indexes, input data, or external side effects break contract.

## 16. Parallel Steps: Each Flow Has Its Own Transaction, No Default Start Order

With `split(TaskExecutor)`, flows execute concurrently. Each Step uses the transaction manager configured for that Step; flows are not automatically merged into one shared transaction.

~~~mermaid
flowchart TD
    START["Job Start"] --> V["validateSnapshotStep"]
    V --> SPLIT["Split with TaskExecutor"]
    SPLIT --> A["loadCustomersStep / tx A"]
    SPLIT --> B["loadOrdersStep / tx B"]
    A --> JOIN["Join / barrier"]
    B --> JOIN
    JOIN --> REC["reconcileStep"]
    REC --> PUB["publishStep"]
~~~

If `loadOrdersStep` needs `loadCustomersStep`'s output, **never make them independent siblings** just for parallelism. A committing does not mean B waits for A to finish. Express dependencies via the flow graph or an explicit readiness protocol.

### What If A Commits While B Fails?

- A may have committed many chunks, and A's metadata may be `COMPLETED`.
- B may be `FAILED` or have rolled back its last chunk.
- Overall JobExecution may fail; never publish totals while a branch is missing.
- Restarts may skip already-completed steps per policy; if A's data was purged, verify replay/rebuild capability.
- Rolling back a transaction in B **does not** roll back commits already made in A.

Therefore, during upgrades, test **partial-success** across parallel flows, restarts, and pre-publication gates.

## 17. Local Partitioning: Transaction Manager Follows Worker Step, Not Manager Step

In partitioning, the manager splits input into multiple `ExecutionContext`s, and each worker Step processes one range. Java 17/Spring Batch 5.x example:

~~~java
import java.util.LinkedHashMap;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean("rangePartitioner")
Partitioner rangePartitioner() {
    return gridSize -> {
        long[] bounds = {1, 1001, 2001, 3001, 4001};
        var result = new LinkedHashMap<String, ExecutionContext>();

        for (int i = 0; i < bounds.length - 1; i++) {
            var context = new ExecutionContext();
            context.putString("snapshotId", "fixed-test-snapshot");
            context.putLong("startInclusive", bounds[i]);
            context.putLong("endExclusive", bounds[i + 1]);
            result.put("partition" + i, context);
        }
        return result;
    };
}

@Bean("partitionExecutor")
ThreadPoolTaskExecutor partitionExecutor() {
    var executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(4);
    executor.setThreadNamePrefix("part-worker-");
    executor.initialize();
    return executor;
}

@Bean("partitionManagerStep")
Step partitionManagerStep(
        JobRepository repository,
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("rangePartitioner") Partitioner partitioner,
        @Qualifier("partitionExecutor")
            ThreadPoolTaskExecutor executor) {

    return new StepBuilder("partitionManagerStep", repository)
            .partitioner("workerStep", partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
~~~

This is a **local partitioning structural example**. `workerStep` must be configured with the **right business transaction manager** as in Section 4, and `snapshotId`/ranges must be persisted/reused stably across restarts; the fixed `rangePartitioner` here is purely illustrative, not a production manifest producer.

### What Must Be Tested

- Each partition has its own `StepExecution` and checkpoint.
- Each worker's chunks use the right transaction manager.
- Ranges neither overlap, miss items, nor shift on restart.
- The manager receives and aggregates statuses accurately without auto-publishing when a worker is `FAILED`.
- Connection pool suffices for concurrent cursor readers and writers without exceeding DB capacity.
- A partition that committed output before losing its reply has a replay-safe business key.
- `gridSize` is a partitioning hint, never assumed to equal actual thread count in remote architectures.

## 18. Remote Partitioning: No Single Transaction Spans All Workers

A manager may dispatch multiple `StepExecution`s over a broker to separate JVMs. Each worker uses the transaction manager, datasource, driver, and code **of its own JVM**.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant A as Worker A vOld
    participant B as Worker B vNew
    participant D as Business DB
    participant R as JobRepository
    M->>Q: Dispatch step execution 501
    Q->>A: Deliver 501
    A->>D: Commit chunk N
    A->>R: Update metadata
    Note over A,M: Reply is lost
    Q->>B: Redelivery 501
    B->>R: Reload execution state
    R-->>B: Latest status/version/context
    B->>M: Ownership/recovery decision needed
~~~

**No single DB transaction** naturally spans manager + broker + worker A/B + repository. During a rolling upgrade, old and new workers can coexist; if they use different transaction isolations or schema serializers, a redelivery can exhibit unexpected semantics.

### Fencing and Idempotency

- The manager must ensure the same partition never has two uncontrolled active writers.
- A new worker must reload metadata and obey takeover rules; old messages are not the sole source of truth.
- `BATCH_STEP_EXECUTION.VERSION` helps catch some stale metadata updates, yet **does not** stop an old worker from calling external APIs or committing to another database.
- When changing transaction behavior, add tests for **split-brain, lost replies, and duplicate deliveries**.
- For critical side effects, use owner generations/leases verified by the **write target** or fence off old owners before redispatching.

## 19. Remote Chunking: Broker ACK Is Neither Business Commit Nor Checkpoint

In remote chunking, the manager typically owns reader/chunk metadata while workers process/write items and return replies.

~~~text
Manager reads chunk K
    -> publish request K
Worker receives request K
    -> business write/commit
    -> reply K
Manager receives reply
    -> continue checkpoint/dispatch
~~~

If a reply is lost, manager/broker may resend chunk K even though the worker already committed. Changing the worker's transaction manager or broker ACK policy during an upgrade can open a **new failure window**.

### Boundary Matrix

| Failure Point | What May Have Happened | What Must Be Proven |
| --- | --- | --- |
| Before worker business commit | Request may retry | No items lost |
| After business commit, before reply | Output exists yet manager is unaware | Idempotent replay |
| After reply, before durable manager checkpoint | Manager may re-read chunk | Replay-safe and correlation |
| Broker redelivery while old worker is still processing | Two workers attempt to write | Dedup/ownership |
| Manager restarts on new serializer | Old replies/requests may remain in queue | Contract compatibility |

Spring Batch chunk retry inside a worker **differs** from broker delivery retry/redispatch and whole-job restart. A step's `retryLimit(4)` does not control message redelivery counts.

### Do Not Nest Retries Without Bounds

If workers retry JDBC, HTTP clients retry separately, brokers redeliver, and schedulers restart the whole job, attempt counts multiply. Set a total retry budget, backoff/jitter, DLQ/replay protocol, and business idempotency.

## 20. Metadata Schema Compatibility and ExecutionContext Serialization

When upgrading versions, more than builder code changes. **JobRepository metadata schema** and `ExecutionContext`/`JobParameters` encoding can differ across version lines.

### Axes to Review

| Component | Pre-Migration Question |
| --- | --- |
| `BATCH_JOB_INSTANCE` | Do identifying JobParameters still yield the same logical identity? |
| `BATCH_JOB_EXECUTION_PARAMS` | Do schema and parameter type/value storage match target DDL? |
| `BATCH_STEP_EXECUTION` | Are counters/status/version readable and migration scripts compatible? |
| `BATCH_*_EXECUTION_CONTEXT` | Can the new serializer/deserializer read old contexts? |
| Custom `ExecutionContextSerializer` | Does it support old object types and new Java/Jakarta changes? |
| Job/Step names | Are names/flow graphs stable for restarting old executions? |
| Reader state keys | Are names + checkpoint keys interpreted with identical semantics? |
| Batch DB transaction semantics | Do schema migrations lock/alter tables affecting active executions? |

Spring Batch 5.x introduced major metadata format and job parameter handling changes compared to 4.x. However, **never declare that every serializer and persisted context migrates automatically**. Always use official migration scripts **for your exact source/target versions**, paired with fixtures reading back old job metadata.

### Pitfall When Restarting After Upgrade

Suppose `JdbcCursorItemReader` stores state under a key derived from the reader name. When refactoring renames the bean/item stream name, the new reader may fail to read the old checkpoint, causing a restart from scratch or failure. Transaction behavior may appear to have “changed” even though the root cause is **state compatibility**.

**Never edit `BATCH_*` directly or delete checkpoints to force a job to run.** If data migration is needed, execute it in a controlled window with backups, a rollback plan, and tests on metadata copied to staging.

## 21. Pre-/Post-Upgrade Contract Tests: Choosing the Right Oracle

A migration test should not ask “Did the Step reach COMPLETED?” and stop there. It must specify an implementation-independent **transaction contract**.

### Core Invariants

| Invariant | PASS Criterion |
| --- | --- |
| **Same-resource atomicity** | When the writer throws inside a chunk, zero business rows from that chunk are committed |
| **Accurate post-commit progress** | Checkpoints reflect only committed work and can recover |
| **Bounded retry** | Transient exceptions retry per policy without swallowing fatal errors |
| **Explicit failure** | When unable to proceed, Step/Job never falsely reports COMPLETED |
| **No duplicate effects** | Crash followed by replay produces zero duplicate business operations |
| **Data isolation** | Each partition/StepExecution preserves distinct input ranges and state |
| **Metadata compatibility** | New version accurately reads execution history/contexts from old-version fixtures |
| **JobInstance identity** | Same identifying parameters identify the same logical job per contract |
| **Bounded resources** | JDBC pool/lock waits do not exceed quota as worker count grows |
| **Deterministic outcome** | Independent of completion order across parallel steps |
| **Rollback deployment** | Old version only runs again when schema/serializers are proven compatible and planned |

### Compare by Business Output, Not Timestamps

A test can compare two runs over logically identical input snapshots executed by two release binaries:

~~~text
Release old:
  input snapshot S
  expected output keys K
  end-state business rows O_old

Release candidate:
  same logical snapshot S (isolated fixture)
  output keys K
  end-state business rows O_new

PASS when:
  O_new == O_old by business equality
  metadata/restart invariants hold
  failure/retry behavior is acceptable
~~~

Do not require identical `JOB_EXECUTION_ID`s or timestamps across two test databases: sequences and scheduling legitimately differ. Compare **business keys, payloads/versions, post-fault-injection state**, and relative metrics.

## 22. Java 17 + JUnit 5: Testing That the Transaction Manager Rolls Back the Right DataSource

Before testing a large job, verify **the writer uses the right manager** with a tiny integration test against the application database. Use a test PostgreSQL or Testcontainers with an application-owned table:

~~~sql
CREATE TABLE app_tx_probe (
    run_id VARCHAR(100) PRIMARY KEY,
    payload TEXT NOT NULL
);
~~~

### Business DB Rollback Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class BusinessTransactionWiringIT {

    @Autowired
    @Qualifier("businessTransactionManager")
    PlatformTransactionManager businessTx;

    @Autowired
    @Qualifier("businessJdbcTemplate")
    JdbcTemplate businessJdbc;

    @Test
    void mustRollbackBusinessWriteOnRuntimeFailure() {
        String runId = UUID.randomUUID().toString();
        var tx = new TransactionTemplate(businessTx);

        assertThrows(IllegalStateException.class, () ->
                tx.execute(status -> {
                    businessJdbc.update(
                            "INSERT INTO app_tx_probe(run_id, payload) " +
                            "VALUES (?, ?)",
                            runId, "synthetic-test");
                    throw new IllegalStateException(
                            "Injected failure before commit");
                }));

        Integer committedRows = businessJdbc.queryForObject(
                "SELECT COUNT(*) FROM app_tx_probe WHERE run_id = ?",
                Integer.class, runId);

        assertEquals(0, committedRows);
    }

    @Test
    void rollbackOnlyMustNotLeaveBusinessRows() {
        String runId = UUID.randomUUID().toString();
        var tx = new TransactionTemplate(businessTx);

        tx.execute(status -> {
            businessJdbc.update(
                    "INSERT INTO app_tx_probe(run_id, payload) " +
                    "VALUES (?, ?)",
                    runId, "synthetic-test");
            status.setRollbackOnly();
            return null;
        });

        Integer committedRows = businessJdbc.queryForObject(
                "SELECT COUNT(*) FROM app_tx_probe WHERE run_id = ?",
                Integer.class, runId);

        assertEquals(0, committedRows);
    }
}
~~~

**Test conditions:**

- `businessJdbcTemplate` must use the **same DataSource** managed by `businessTransactionManager`. When using JDBC with `DataSourceTransactionManager`, the template participates in the transaction via Spring's thread-bound resource mechanism.
- Do not annotate the whole test method with `@Transactional` so test-framework rollback does not mask commit state.
- Application tables are created via migrations/test setup; **do not modify `BATCH_*`**.
- This test proves the transaction manager for **one DataSource** works, **not yet** that `StepBuilder` received the right manager. Add Step-level integration tests below.
- When the app uses JPA, connection proxies, or datasource routing, test manager-specific behavior rather than blindly copying the JDBC example.

### Negative Test to Catch a Miswired Manager

In a dedicated test configuration, intentionally wrap an insert using `businessJdbcTemplate` on another resource with a `TransactionTemplate` from the **repository DataSource**. The test asserts rollback of the business row; if the row persists, it proves the two resources do not share a local transaction as expected.

This is a **test on an isolated database** to verify wiring, not a recommendation to intentionally pick the wrong manager in production.

## 23. Spring Batch Integration Test: Mid-Chunk Failure Must Not Commit Incorrectly

The wiring test in Section 22 only tests the JDBC layer. Run a **real Step** via `JobLauncher`/`JobLauncherTestUtils` and `JdbcJobRepository` to verify migration behavior.

Spring Batch 5.x skeleton example:

~~~sql
-- Application-owned tables exclusively for the test environment.
CREATE TABLE app_tx_input (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

CREATE TABLE app_tx_output (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBatchTest
@SpringBootTest
class ChunkRollbackCompatibilityIT {

    @Autowired JobLauncherTestUtils launcher;
    @Autowired JdbcTemplate businessJdbc;

    @Test
    void failingWriterMustNotCommitUnfinishedChunk()
            throws Exception {

        String snapshotId =
                "test-snapshot-" + UUID.randomUUID();

        // Fixture creates synthetic input and output tables
        // in the test database before launch.
        prepareSnapshotFixture(snapshotId);

        JobExecution result = launcher.launchStep(
                "rollbackProbeStep",
                new JobParametersBuilder()
                    .addString("snapshotId", snapshotId, true)
                    .toJobParameters());

        // rollbackProbeStep is defined in test config:
        // writer inserts into app_tx_output then intentionally throws
        // IllegalStateException within the same chunk transaction.
        assertEquals(BatchStatus.FAILED, result.getStatus());

        Integer persisted = businessJdbc.queryForObject(
                "SELECT COUNT(*) FROM app_tx_output " +
                "WHERE snapshot_id = ?",
                Integer.class, snapshotId);

        assertEquals(0, persisted);
    }

    private void prepareSnapshotFixture(String snapshotId) {
        // Ensure fixture is committed before launchStep().
        businessJdbc.update(
                "INSERT INTO app_tx_input(snapshot_id, order_id, payload) " +
                "VALUES (?, ?, ?)",
                snapshotId, 42L, "synthetic-input");
    }
}
~~~

This is an **intentional skeleton**: the test application must declare `rollbackProbeStep` reading `app_tx_input`, with a writer inserting into `app_tx_output` and intentionally throwing **inside the same chunk transaction**. Ensure `JobLauncherTestUtils` binds to the right job if the context contains multiple Job beans. Do not run this test class alone and conclude the framework is broken; wire the described test beans and use an isolated database only.

### Additional Assertions for Step-Level Tests

- Writer was invoked, attempted to insert inside the transaction, and threw **after the insert**, rather than failing in fixture setup before the Step started.
- Final `StepExecution` is `FAILED`; output DB holds no rows from the unfinished chunk.
- `JobRepository` retains valid metadata for testing restart.
- Once the writer is fixed to succeed and **the same JobInstance restarts**, output holds exactly one row per business key.
- With skip/retry enabled, distinguish intentionally fatal errors from exhausted transient attempts.
- If business and repository use two databases, design atomicity expectations around the real contract; do not assert “joint rollback” when the architecture deliberately lacks distributed transactions.

### Failure Windows to Test Individually

| Injection | When Sharing Local Resource | When Using Two Resources |
| --- | --- | --- |
| Writer throws before commit | Business chunk usually rolls back | Business tx must roll back via proper manager |
| Business commit succeeds, repository checkpoint write fails | Window narrows when sharing transaction | Committed chunk may replay |
| Worker crashes right after commit | Reload last durable state | Verify checkpoint/UPSERT and side effects |
| Retries exhausted | Step must fail or follow skip policy | Also inspect business output committed on prior attempts |
| Process restart alters reader state keys | Must load valid checkpoint | Must never silently “reset offset” |

## 24. Testing Concurrency with Barriers Instead of Thread.sleep

After an upgrade, a new transaction manager/isolation level may cause two chunks or partitions to hit locks at different times. To reproduce a controlled race, use `CountDownLatch`.

### Test Pattern for Two Writers on the Same Business Key

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class ConcurrentWriteCompatibilityIT {

    @Autowired JdbcTemplate businessJdbc;
    @Autowired PlatformTransactionManager businessTransactionManager;

    @Test
    void concurrentUpsertsKeepOneUniqueBusinessRow()
            throws Exception {

        String snapshotId = UUID.randomUUID().toString();
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        var executor = Executors.newFixedThreadPool(2);

        try {
            var a = executor.submit(() ->
                    upsert(snapshotId, "same-payload", ready, start));
            var b = executor.submit(() ->
                    upsert(snapshotId, "same-payload", ready, start));

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            a.get(15, TimeUnit.SECONDS);
            b.get(15, TimeUnit.SECONDS);
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    10, TimeUnit.SECONDS));
        }

        Integer count = businessJdbc.queryForObject(
                "SELECT COUNT(*) FROM app_order_result " +
                "WHERE snapshot_id = ? AND order_id = ?",
                Integer.class, snapshotId, 42L);

        assertEquals(1, count);
    }

    private void upsert(
            String snapshotId, String payload,
            CountDownLatch ready, CountDownLatch start) {

        ready.countDown();
        try {
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Gate timeout");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }

        var template = new TransactionTemplate(
                businessTransactionManager);

        template.execute(status -> {
            businessJdbc.update(
                    "INSERT INTO app_order_result(" +
                    "snapshot_id, order_id, source_version, payload) " +
                    "VALUES (?, ?, ?, ?) " +
                    "ON CONFLICT(snapshot_id, order_id) DO UPDATE " +
                    "SET payload = EXCLUDED.payload",
                    snapshotId, 42L, 1L, payload);
            return null;
        });
    }
}
~~~

**Setup:** the test database must contain `app_order_result` as in Section 11. If the app has multiple managers, use `@Qualifier` instead of unqualified autowiring as in the skeleton. Both payloads are identical because the test targets **idempotent replay**; to verify conflict resolution when payloads differ, write a dedicated test with clear version/ownership semantics.

### Extended Tests When Upgrading Transaction Behavior

1. Have thread A hold a row lock in a **controlled test transaction** while thread B attempts to write the same row; observe SQLSTATE and rollback.
2. Swap A/B roles; never assume one worker always wins.
3. Commit one branch while another branch fails; assert downstream publication does not execute before barrier/reconciliation.
4. Hold one chunk before commit while another chunk completes; kill the process and inspect checkpoints.
5. For remote workers, force duplicate delivery of the same `StepExecutionId` and verify ownership/fencing.
6. Inspect pool/DB lock waits, not merely test runner latency.

Never use `Thread.sleep(200)` to “create a lock race”; sleep does not guarantee scheduler/connection timing and makes CI flaky.

## 25. Migration and Rolling Deployment: Safe Sequence

When transaction behavior or metadata schema may change, deployment needs a **consistent plan across old/new binaries and active executions**.

~~~mermaid
flowchart TD
    A["Inventory version + transaction wiring"] --> B["Migration dry-run on copied metadata"]
    B --> C["Golden contract + fault tests"]
    C --> D["Quiesce/stop active jobs where required"]
    D --> E["Backup + supported schema migration"]
    E --> F["Deploy manager/workers per compatibility plan"]
    F --> G["Canary + business reconciliation"]
    G --> H{"Metrics + restart tests PASS?"}
    H -->|"Yes"| I["Controlled scale-out"]
    H -->|"No"| J["Stop dispatch, recover/rollback plan"]
~~~

### Phase 1: Inventory

- List all `DataSource`s and `PlatformTransactionManager`s on manager/workers.
- Record bean names injected into StepBuilder, transaction attributes, retry/skip rules, and timeout settings.
- Verify whether source/target/JDBC repository share a DB/transaction manager.
- Record the version matrix: Java, Spring Boot, Spring Batch, Retry, JDBC driver, DB, and broker.
- Inventory **jobs currently STARTED**, queued/leased partitions, broker unacked/retry/DLQ messages, and persisted context serializers.

### Phase 2: Rehearsal

- Copy metadata/test data per security policy; **never use production credentials** in fixtures.
- Run supported DDL migration for the exact source→target versions.
- Have the candidate binary reload an old JobExecution with checkpoints and resume against a test snapshot.
- Test failures after business commit/before metadata persist, duplicate deliveries, and rollbacks.
- Measure before/after JobRepository write latency and throughput.
- Prepare rollback for **both schema and binaries**; never assume post-migration downgrade is feasible.

### Phase 3: Deployment

- For compatibility-breaking migrations, **stop dispatching and bring active jobs to a safe state** before altering schemas.
- Verify old manager and workers genuinely stopped or are fenced; never mix old/new when metadata/message contracts are incompatible.
- Back up metadata and inspect pending broker messages; never purge queues to “clean up” before deploy.
- Deploy by verified compatibility groups. Rolling deploys are viable only once **proven** old/new support the same schema and execution state; never by default.
- Canary on a snapshot with known expected output and test restarts, not only the happy path.
- Only raise concurrency once DB pool/lock metrics and business goodput pass.

### Phase 4: Rollback

If the candidate reveals a migration breaks restart compatibility:

1. Immediately halt dispatching/running new work per procedure.
2. Verify neither old nor new workers are still updating executions.
3. Determine which metadata schema/serializer format has been written.
4. **Never** point the old binary at the new schema unless rollback compatibility was proven.
5. Use the tested backup or forward-fix migration, reconciling data committed during the upgrade window.
6. Resume the same JobInstance/snapshot when possible; avoid inadvertently creating a new JobInstance.
7. Evaluate business side effects that occurred before restoring metadata to prevent duplicate replays.

## 26. Observability: Separating Transaction Failures from Capacity Bottlenecks

Monitor before and after upgrade on the **same workload**:

| Group | Signal | Diagnosis |
| --- | --- | --- |
| Chunk | commit/rollback counts, p95 chunk duration | Longer transactions or more retries? |
| Metadata | `BATCH_STEP_EXECUTION.VERSION`, status, update latency | Concurrent stale writers or repository bottleneck? |
| JDBC pool | Hikari active/idle/pending/max, acquire latency | Writers/readers waiting on pool? |
| Database | lock waits, deadlocks, transaction age, IO/CPU | Isolation/connection strategy shift causing contention? |
| Retry | attempts, exhausted, backoff, skip count | Post-upgrade exception mapping changed? |
| Worker | concurrency slots, queue, partition skew | Adding workers overloading DB? |
| Recovery | restart success, RTO, checkpoint replay length | Are metadata/serializers and transactions compatible? |
| Business | unique committed items/s, missing/extra keys | Goodput/correctness, not attempts/s |
| Broker | unacked, redelivery, DLQ, reply latency | Remote commit/ACK mismatch? |

### PostgreSQL SQL to Inspect Transaction Waits

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    left(query, 120) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start NULLS LAST;
~~~

~~~sql
SELECT
    pid,
    pg_blocking_pids(pid) AS blocking_pids,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND cardinality(pg_blocking_pids(pid)) > 0;
~~~

Use appropriate monitoring privileges only and avoid logging raw SQL containing sensitive information. Data from `pg_stat_activity` is a point-in-time snapshot; a `state='active'` session may be **waiting on a lock**, not necessarily using CPU.

### Do Not Look Only at “Fewer Exceptions”

An upgrade may lower exception counts by altering rollback/retry behavior while unique committed items/sec drop or data goes missing. **A proper SLO includes business outcomes and recovery**, not merely successful attempt counts.

## 27. Fault-Injection Matrix When Transaction Behavior May Change

A strong migration test does not just run the happy path on one thread. It reproduces **multiple pre- and post-commit states** alongside varied execution schedules.

| Scenario | How to Inject Fault in Test/Staging | Expected Outcome |
| --- | --- | --- |
| Writer throws before commit | Insert synthetic row then throw in chunk | Same-resource transaction rolls back, zero rows remain |
| Writer fails after several completed chunks | Fail at chunk N after chunks 1..N-1 committed | Restart causes zero duplicates and zero omissions |
| Reader throws mid-chunk | Stateful test reader | Retry/skip and checkpoint follow policy |
| Processor hits fatal exception | Throw validation failure | Fails/skips properly without emitting blind side effects |
| SQL deadlock/serialization | Trigger lock/concurrent update in test DB | Rolls back, bounded retry/backoff, no silent overwrite |
| Wrong transaction manager | Test config using repo manager for business JDBC | Negative test detects business rollback violates contract |
| `REQUIRES_NEW` commits then outer fails | Audit service uses inner tx, outer throws | Test isolates independent commit; fix if unacceptable |
| JDBC connection timeout | Lower pool max and trigger concurrent checkouts | No lost state, clear metrics/feedback |
| Database socket timeout | Proxy/drop network in exact failure window | Never assume remote commit did not happen |
| Business commits then metadata fails | Two DBs/resources, inject repository outage | Idempotent replay and reconciliation PASS |
| Context serializer cannot read old state | Persist fixture with pre-upgrade version | Controlled fail/migrate, no silent offset reset |
| Two launches with identical identifying params | Barrier before JobLauncher | Never two active owners for same instance |
| Parallel step A completes, B fails | Inject failure in flow B | Incomplete downstream output is not published |
| Multi-threaded chunks finish out of order | Latch between process/write | Checkpoint/restart loses zero items |
| Remote partition reply lost | Drop reply after worker commits | Manager reloads state, ownership/fencing holds |
| Remote chunk reply lost | Worker commits then broker redelivers | Duplicate delivery does not double-apply side effects |
| Old worker stays alive on failover | Sever control plane, keep DB path | Two owners never write the same partition unchecked |
| Rolling schema migration with active jobs | Rehearse on staging copy | Blocks upgrade that breaks active execution/serialization |
| Rollback binary after schema update | Test old binary reading new schema | Roll back only when compatibility is proven |
| Autoscaling saturates DB | Scale worker replicas on test DB | Bounded throughput, rollbacks/lock waits monitored |
| Intentionally corrupted business output | Insert missing/extra/wrong-version records | Reconciliation FAILS even if JobExecution COMPLETED |

### Testing Without Production Data

- Use test databases/Testcontainers and synthetic snapshots with the **exact shape**, never copying real credentials.
- For transaction faults, inject failures via application-owned DAOs/proxies/fixtures. Never edit `BATCH_*` tables managed by Spring Batch directly to manufacture desired outcomes.
- Use `CountDownLatch`/barriers and controlled executors instead of `Thread.sleep` to coordinate timing.
- Keep test timeouts finite; clean up workers/sessions after each run.
- Verify exception classes, SQLSTATE, rollbacks, `StepExecution` status, repository context, and business output together.
- Run the exact same suite against the **current production release** and the **upgrade candidate release**, with real DB vendor/driver/isolation settings.
- When results differ, classify **intentional behavior changes** vs. **regressions**; update contracts/specs if the business genuinely permits the change.

### Key- and Version-Based Reconciliation SQL

Assume application-owned input/output tables carry snapshot, order ID, and source version:

~~~sql
-- Business keys expected in input that are missing from output.
SELECT order_id
FROM app_input_snapshot
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT order_id
FROM app_order_result
WHERE snapshot_id = :snapshotId;
~~~

~~~sql
-- Output keys absent from the input snapshot.
SELECT order_id
FROM app_order_result
WHERE snapshot_id = :snapshotId
EXCEPT
SELECT order_id
FROM app_input_snapshot
WHERE snapshot_id = :snapshotId;
~~~

~~~sql
-- Matching key but mismatched source version/payload.
SELECT i.order_id
FROM app_input_snapshot i
JOIN app_order_result o
  ON o.snapshot_id = i.snapshot_id
 AND o.order_id = i.order_id
WHERE i.snapshot_id = :snapshotId
  AND (
      i.source_version IS DISTINCT FROM o.source_version
      OR i.payload IS DISTINCT FROM o.payload
  );
~~~

Expect **0 rows** when the business contract is verbatim copying. For transforms/filters, compute expected output per actual rules. Two sets with identical counts can still have different keys; therefore never compare `COUNT(*)` alone.

## 28. Runbook When an Upgrade Alters Commit/Rollback/Restart

If `UnexpectedRollbackException` appears post-deploy, rollback counts jump, jobs fail differently than before, or output is wrong despite COMPLETED status:

1. **Freeze scope:** identify the release, Java/Boot/Batch/driver/DB versions, and exact change timestamp.
2. **Isolate JobInstance/JobExecution/StepExecution:** input snapshot, identifying parameters, partition map, and Step name.
3. **Check whether one job has multiple owners** before triggering any restart.
4. **Compare actual transaction wiring:** which bean is injected into `chunk(...,txManager)`/`tasklet(...,txManager)`; which datasources are used by JDBC/JPA/HTTP writers?
5. **Identify resource boundaries:** do repository + business share one local transaction or use two independent resources?
6. **Check propagation/isolation/timeouts:** are there `REQUIRES_NEW`, self-invocation, altered DB isolation, or rollback-only flags?
7. **Inspect metadata via SELECT:** statuses, `VERSION`, counters, checkpoint presence; never modify `BATCH_*` tables.
8. **Cross-check DB activity:** SQLSTATE, lock waits, transaction age, connection pool pending/timeouts, and driver behavior.
9. **Locate uncertain commit windows:** could the business DB have committed while repository/broker reported an error?
10. **Check serialization/schema:** can the candidate read old contexts; did reader names/keys change?
11. **Pause publish/dispatch** if data is missing or dual owners exist; never create a new JobInstance just to bypass an error.
12. **Recover per tested policy:** restart with identical identifying params when valid, keeping immutable snapshots/manifests and idempotent writers.
13. **If deployment rollback is needed:** verify schema/metadata compatibility with the old binary before running; consider forward-fix instead of an unsupported downgrade.
14. **Re-run contract/fault tests** on staging or canary with the exact running configuration.
15. **Reconcile business output and side effects** before permitting downstream publication.
16. **Document root cause**: API/wiring change, dependency mapping, transaction propagation, checkpoint codec, concurrency ownership, or downstream commit/ACK.

### Dangerous Actions to Avoid

- Manually updating `BATCH_STEP_EXECUTION.VERSION`, `STATUS`, or serialized `ExecutionContext` to force a job restart.
- Deleting repository metadata thinking “an old transaction is stuck”.
- Changing identifying `run.id` to spin up a different JobInstance while the old job is still active.
- Treating `JobExecution.getStatus()==COMPLETED` as sufficient for correctness.
- Disabling retry/rollback checks just to hit old throughput numbers.
- Increasing `maximumPoolSize`/worker count when DB lock waits are already saturated.
- Assuming restoring a DB backup rolls back business outputs committed after the backup timestamp.
- Letting old and new managers/workers process the same StepExecution before message/schema/transaction contracts are compatible.

## 29. Case Study Exercise: Upgrading a 12-Million-Order Import

A company runs the `importOrders` job:

~~~text
Before:
  Java: 11
  Spring Batch: 4.x
  Repo DB and business DB: same PostgreSQL resource
  Chunk size: 200
  Worker concurrency: 4 local partitions

After:
  Java: 17
  Spring Batch: 5.x
  Repo DataSource separated from business DataSource
  Worker concurrency: 16 partitions
  Chunk size: 500

Observed:
  WriteCount increases quickly
  PostgreSQL lock waits increase
  JobRepository pending JDBC connections > 0
  A worker crashed after a chunk business commit
  Restart replayed some records and sent duplicate emails
~~~

One team member proposes “just increase `connectionTimeout` to 120 seconds and retry every `SQLException` 20 times”. Another proposes rolling binaries back to the old version on **the exact metadata schema that was just migrated**.

**Questions:**

1. How many variables changed simultaneously, making root-cause analysis difficult?
2. Why does 5.x `StepBuilder` require verifying the transaction manager explicitly?
3. Does separating repository/business DataSources automatically create an atomic cross-DB transaction?
4. If business output commits yet metadata fails to update, what happens on restart?
5. Why can raising chunk size 200→500 affect lock waits and replay cost?
6. Can raising concurrency 4→16 slow down the DB even when CPU is not high?
7. Why does rising `WriteCount` fail to prove unique commits/sec increased?
8. What can `REQUIRES_NEW` inside a writer audit call do if the outer chunk rolls back?
9. Switching to `SERIALIZABLE` from `READ_COMMITTED` may require what kind of retry adjustment?
10. Can a DB transaction roll back emails that were already sent?
11. Should you change `run.id` so the job starts over from scratch to dodge checkpoint errors?
12. Why is rolling back old binaries onto a newly migrated schema dangerous?
13. Propose three mandatory tests **before** letting 16 partitions run in production.
14. Which metrics indicate whether the bottleneck is the repository or the business DB?
15. Choose a safer approach than both proposals (“increase timeout” and “immediate downgrade”).

### Answer Hints

- **(1)** At least Java, Spring Batch/API wiring, separated resources/transaction managers, concurrency, chunk size, plus possibly Boot/driver/schema serializers. Isolate one variable at a time in rehearsal.
- **(2)** To ensure the chunk writer uses the manager managing the right datasource; the repository manager cannot automatically substitute for the business manager.
- **(3)** No. Two independent local transaction managers do not create cross-DB atomicity.
- **(4)** The last durable checkpoint can be stale, causing chunks to replay; writers must be idempotent and external side effects must have dedup/ledgers.
- **(5)** Longer transactions, locks held longer, more in-flight/uncheckpointed items; impacts DB contention and restarts.
- **(6)** Yes. Lock, I/O, and session/connection contention can bottleneck even when CPU has headroom.
- **(7)** `WRITE_COUNT` records batch activity per framework semantics, not unique newly committed records after UPSERTs/retries.
- **(8)** The inner tx can commit the audit independently while the outer rolls back, causing discrepancies or duplicates on retry.
- **(9)** Serialization failures require rolling back/retrying the **entire valid transaction** under a finite policy and SQLSTATE classification.
- **(10)** No. External emails/APIs do not participate in a local JDBC transaction; use outbox/idempotency/reconciliation.
- **(11)** No. New identifying parameters create a different JobInstance, risking reprocessing/double side effects.
- **(12)** DDL/job parameters/context serialization may be unreadable by old binaries; rollback must be rehearsed.
- **(13)** Test writer-failure rollback, crash after business commit/before checkpoint, duplicate delivery or concurrent partitions + reconciliation; plus context-migration restart test.
- **(14)** Repository pool/latency/lock waits and Step metadata update duration vs. target DB transactions, Hikari pending, deadlocks, and goodput.
- **(15)** Temporarily throttle dispatch to a safe level, isolate transaction wiring, reconcile output, enforce writer idempotency, verify metadata compatibility, and canary one variable at a time; only raise throughput after proving correctness.

### Controlled Rollout DAG

~~~mermaid
flowchart TD
    A["Check transaction wiring + schema"] --> B["Run rollback and crash tests"]
    B --> C["Verify idempotent business output"]
    C --> D["Canary 1 to 4 workers"]
    D --> E{"Reconciliation + SLO PASS?"}
    E -->|"Yes"| F["Scale gradually to target"]
    E -->|"No"| G["Stop dispatch and recover"]
~~~

Lesson: **“application upgraded successfully” does not mean “transaction contract stayed intact”** when resource topology, chunk size, and concurrency change at the same time.

## 30. Pre-Production Checklist

- [ ] Inventoried versions of Java, Boot, Framework, Batch, Retry, JDBC driver, DB, broker, and metadata schema.
- [ ] Read migration guides/release notes for the **exact** source and target versions.
- [ ] Classified config API changes vs. runtime semantic changes via tests.
- [ ] `StepBuilder` chunks and tasklets inject the **right** `PlatformTransactionManager` with `@Qualifier` where needed.
- [ ] Verified actual datasources/transaction boundaries used by writer, reader, and repository.
- [ ] Where business and metadata use separate resources, clearly designed idempotency and failure windows.
- [ ] Never assumed `@Transactional` self-invocation or `REQUIRES_NEW` rolls back with the outer transaction.
- [ ] Tested transaction propagation, isolation, timeouts, and JDBC exception mapping.
- [ ] Classified retryable, skippable, and fatal exceptions plus rollback rules; no blanket retry.
- [ ] Verified `noRollback`/skip/retry semantics on a real Step, not just unit mocks.
- [ ] Tested writer insert followed by throw: same-resource transaction leaves zero uncommitted rows.
- [ ] Tested post-commit crash and restart of the same `JobInstance`: zero missing/duplicate business keys.
- [ ] Idempotency ledger/outbox in place for side effects outside JDBC transactions.
- [ ] Input snapshots/partition manifests/reader sort orders are immutable across restarts.
- [ ] `ExecutionContext` and `JobParameters` from old versions read/migrate properly without silently resetting state.
- [ ] Job/Step/item-reader names unchanged so checkpoints are not lost on resume.
- [ ] Tested concurrent launches and optimistic metadata conflicts in JobRepository.
- [ ] Tested out-of-order multi-threaded chunk commits and thread safety of readers/writers.
- [ ] Parallel flows never publish downstream before all dependencies are valid.
- [ ] Local/remote partitions have separate StepExecutions, ownership, and fencing on redispatch.
- [ ] Remote chunking has correlation, business idempotency, and handling for lost ACKs/replies.
- [ ] Sized JDBC DB pool budgets for manager/workers, including rolling surges and failover.
- [ ] Instrumented chunk commit/rollback metrics, transaction age/lock waits, repository latency, and unique commits/s.
- [ ] Executed fault-injection matrix and benchmarks on a production-equivalent environment.
- [ ] Tested DDL migrations/backups before touching live metadata.
- [ ] Never run mixed old/new binaries when schema/serializer compatibility is unproven.
- [ ] Rollback plan covers **binaries, schemas, and already-committed business effects**.
- [ ] Never manually edit `BATCH_*`, delete contexts, or invent new identifying parameters to bypass errors.
- [ ] Runbooks ready for orphan `STARTED`, metadata conflicts, job restarts, and message redeliveries.
- [ ] Final gate: valid metadata, output reconciliation PASS, recovery RTO and throughput SLA met.

## 31. References

- [Spring Batch 5.2 Reference](https://docs.spring.io/spring-batch/reference/5.2/index.html): API/semantics reference for the 5.2 line.
- [Spring Batch – Migration](https://docs.spring.io/spring-batch/reference/migration.html): migration and version compatibility guides; check page location per version.
- [Spring Batch – Configuring a Job](https://docs.spring.io/spring-batch/reference/job.html): JobInstance identity, JobExecution, and restart.
- [Spring Batch – Configuring a Step](https://docs.spring.io/spring-batch/reference/step.html): Step/chunk/tasklet and configuration.
- [Spring Batch – Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk/commit behavior.
- [Spring Batch – Transaction Attributes](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/transaction-attributes.html): Step transaction settings.
- [Spring Batch – Controlling Rollback](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/controlling-rollback.html): rollback policies and fault tolerance.
- [Spring Batch – Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retry/recovery semantics.
- [Spring Batch – Configuring JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): JDBC JobRepository and isolation-for-create.
- [Spring Batch – Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): tables, job parameters, execution contexts, and versioning.
- [Spring Batch – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): checkpoint open/update/close.
- [Spring Batch – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning.
- [Spring Batch – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking and remote partitioning.
- [Spring Batch – Testing](https://docs.spring.io/spring-batch/reference/testing.html): `spring-batch-test` and integration testing.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): declarative/programmatic transactions.
- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): REQUIRED, REQUIRES_NEW, and NESTED.
- [Spring Boot – SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): DataSource and transaction auto-configuration.
- [Spring Retry](https://github.com/spring-projects/spring-retry): RetryTemplate, BackOffPolicy, and retry classifiers.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels and serialization behavior.
- [PostgreSQL – Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, wait events, and blockers.
- [PostgreSQL – SQL INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): replay-safe SQL patterns.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/): JUnit tests and assertions.
- [Java 17 – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): deterministic concurrency tests.

These links support deep research; **they do not replace the release notes/migration guide of the exact artifact versions you run**. Code examples target Spring Batch 5.x; if targeting 6.x or another line, verify signatures/semantics before applying. This STEP 4 article provides design and test cases, **and does not claim a build or STEP 6 specialist QA was executed**.

## Key Takeaways

**“Transaction behavior changes” when upgrading Spring Batch are not merely compile errors or builder syntax updates.** You must re-verify `JobRepository`, `PlatformTransactionManager`, `DataSource`, chunk boundaries, isolation, propagation, rollback, retry, checkpoints, and metadata serialization. In architectures with **multiple resources or remote workers**, business commits, repository checkpoints, and broker ACKs do not automatically form one atomic transaction. Keep input snapshots/partition identities stable, use idempotent writers, and test both failure windows and owner takeovers; never manually edit `BATCH_*` to force restarts. During rolling upgrades, prove compatibility across **binaries + metadata schema + serializers + message contracts** before mixing versions. **An upgrade is only safe when final data is accurate, recovery works, and throughput stays stable within SLA — not merely when a job shows COMPLETED.**
