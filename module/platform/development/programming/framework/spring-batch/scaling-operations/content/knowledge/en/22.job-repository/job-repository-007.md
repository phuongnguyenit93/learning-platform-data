# JobRepository Transaction Isolation in Spring Batch

When two processes call `JobLauncher.run(...)` concurrently with **the same job name and the same set of identifying JobParameters**, each process must answer: *Does the JobInstance already exist?*, *Is there an execution already running?*, *Is creating a new JobExecution allowed?* If the answers are determined across multiple SQL statements without proper transaction protection, both launches can **simultaneously believe they are the first**. The result can be unique-key errors, serialization failures, or hard-to-explain job states.

**JobRepository transaction isolation** is the mechanism coordinating operations that persist and query **batch metadata** when multiple launchers, workers, or steps access the same repository. It is critical for large Spring Batch systems using multi-threaded steps, parallel steps, local/remote partitioning, remote chunking, or multiple applications launching jobs concurrently.

This lesson belongs to the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. We focus on the isolation level specifically for **JobInstance/JobExecution creation**, distinguishing it from data-processing transaction isolation, explaining why Spring Batch 5.x typically defaults to `SERIALIZABLE` for create operations, how to customize it safely, how to test contention, and how to monitor as throughput rises. The ultimate goal is to **launch only the permitted job runs, persist consistent metadata, and recover accurately after failures**.

## 1. What kinds of state does JobRepository hold?

`JobRepository` is where Spring Batch stores execution state: job identity, run history, steps, counters, and `ExecutionContext` for restarts.

| Concept | Meaning | Common metadata table in JDBC repository |
| --- | --- | --- |
| `JobInstance` | Logical identity of **job name + identifying JobParameters** | `BATCH_JOB_INSTANCE` |
| `JobExecution` | One execution attempt of a JobInstance, with status/timestamps/exit code | `BATCH_JOB_EXECUTION` |
| `JobParameters` | Launch parameters, with identifying flag | `BATCH_JOB_EXECUTION_PARAMS` |
| `StepExecution` | State of one step within a JobExecution | `BATCH_STEP_EXECUTION` |
| Job/Step `ExecutionContext` | Checkpoints, offsets, watermarks, and restart state | `BATCH_JOB_EXECUTION_CONTEXT`, `BATCH_STEP_EXECUTION_CONTEXT` |

**Distinguishing three levels:**

- Same job name but **different identifying parameters** ⇒ normally a **different JobInstance**.
- Same JobInstance rerun after failure ⇒ can create a **new JobExecution** if restart is valid.
- Same JobInstance already running ⇒ normally blocked from creating an overlapping running execution per Spring Batch lifecycle behavior.

Therefore, repository isolation matters most for **deciding whether an execution may be created**. It does not by itself prove that processors/writers will modify business data only once.

## 2. Why can concurrency cause a race right at launch?

Suppose two nodes A and B both receive the scheduled trigger for `dailySettlementJob` with identifying parameter `businessDate=2026-11-26`.

```mermaid
sequenceDiagram
    autonumber
    participant A as Launcher A
    participant DB as JobRepository DB
    participant B as Launcher B
    A->>DB: Find JobInstance(jobName, jobKey)
    B->>DB: Find JobInstance(jobName, jobKey)
    DB-->>A: Not found
    DB-->>B: Not found
    A->>DB: Create JobInstance + JobExecution
    B->>DB: Also try creating same JobInstance
    Note over A,B: Unique constraint / transaction isolation must resolve contention
    DB-->>A: One transaction can succeed
    DB-->>B: Blocked, rolled back, or errored depending on DB/timing
```

This diagram intentionally illustrates a **dangerous interleaving**. Spring Batch's actual create operation performs more state checks than two isolated SQL statements; exact behavior also depends on repository implementation, schema, and database.

This scenario can arise when:

1. A scheduler delivers the same event twice or two schedulers are active.
2. Two pods start up and automatically launch the job simultaneously.
3. An administrator clicks "run" right as the automated schedule fires.
4. Two nodes reprocess the same trigger event from a message broker.
5. A job fails and two recovery processes both attempt to restart the same JobInstance.
6. An application uses multiple threads to launch JobExecutions with identical identifying parameters.

**If all launchers see the same repository**, they can coordinate through metadata. If each pod uses a separate repository, high isolation in each local database **cannot prevent duplicate jobs across two independent metadata stores**.

## 3. What is an isolation level?

Isolation is a **database transaction** property: it defines how a transaction sees concurrent changes and how the database handles conflicts. Common ANSI level names:

| Isolation level | General isolation guarantee | Effect when multiple launchers read/create metadata |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Weakest visibility guarantee; engine-dependent behavior | Should not rely on uncommitted values to decide whether a launch is permitted |
| `READ_COMMITTED` | Reads only committed data; each statement may see a fresh snapshot | Two transactions can both see "not found" before either inserts |
| `REPEATABLE_READ` | Restricts visibility changes on already-read rows; DB-dependent | Does not universally prevent all concurrent insert / check-then-act races |
| `SERIALIZABLE` | Equivalent to transactions executing in some valid serial order | May force one transaction to wait, abort/fail serialization, or error per engine |

Exact behavior for each level **varies significantly** across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and other engines. For instance, PostgreSQL does not actually permit dirty reads under `READ_UNCOMMITTED` as defined theoretically; it behaves similarly to `READ_COMMITTED`.

**Serializable does not mean "never fails."** A database engine can detect a conflict and **abort a transaction** to preserve serializability. Applications must expect such contention errors, classify them properly, and decide whether to retry the launch operation cleanly.

**Database unique constraints** remain an essential line of defense so two rows never share the same JobInstance key; isolation is never a reason to remove constraints from the standard schema.

## 4. How does Spring Batch default isolation?

In typical **Spring Batch 5.x** JDBC `JobRepository` configurations, the framework uses a strict isolation level—**`ISOLATION_SERIALIZABLE` for create operations** (the `create*` methods wrapped in repository transactions). The goal is to protect the moment multiple processes concurrently create job metadata, especially during duplicate launches of the same JobInstance.

Three details to remember:

- **This property applies specifically to metadata creation operations**; it does not mean the entire repository, every `StepExecution` read/update, or every business data transaction runs at `SERIALIZABLE`.
- `isolationLevelForCreate` can be reconfigured based on needs and DB characteristics; **do not lower it merely because `SERIALIZABLE` feels "slow."**
- Actual effect depends on whether the transaction manager starts a **new transaction** or joins an existing one, along with the repository's validation policy.

In practice, many systems run well with `READ_COMMITTED` on create operations thanks to unique key constraints and proper contention handling. However, that choice must rest on **the specific database, duplicate-launch patterns, race tests, and restart requirements**, not just an isolation comparison table.

### Reading the setting name accurately

`isolationLevelForCreate` is not the same as:

- `spring.jpa.properties.hibernate.connection.isolation` for ORM applications.
- `@Transactional(isolation = ...)` on business service methods.
- The connection pool's default isolation for all transactions.
- `chunk(100, transactionManager)` or the commit interval.
- Broker locking in remote chunking/partitioning.

It targets **the JobRepository metadata creation methods**. Changing it can affect **concurrent launch** behavior, but it will not fix deadlocks caused by multiple workers writing to business tables.

## 5. JobInstance and identifying JobParameters are the true logical key

Spring Batch does not uniquely identify a job by job name alone. A `JobInstance` is normally identified by:

\[
\text{JobInstance identity}
=\text{jobName}+\text{identifying JobParameters}
\]

Suppose you have `dailySettlementJob`:

| Job name | Identifying parameters | Same JobInstance? |
| --- | --- | --- |
| `dailySettlementJob` | `businessDate=2026-11-26` | Baseline |
| `dailySettlementJob` | `businessDate=2026-11-26` again | **Yes** |
| `dailySettlementJob` | `businessDate=2026-11-27` | No |
| `dailySettlementJob` | `businessDate=2026-11-26, run.id=2` with both identifying | No, if `run.id` changes and is marked identifying |

This matters when schedulers or utilities automatically append `run.id`. If each new trigger receives a **different identifying parameter**, the repository treats it as a **different JobInstance**, no matter how strict your isolation level is.

**Never increment `run.id` as a way to "bypass already-running errors."** Doing so lets two independent JobInstances process the same business date concurrently, corrupting target data even while metadata remains technically valid.

If business rules require at most one job per date, design identifying parameters, scheduler deduplication, and idempotent output around **the business date/operation key**.

## 6. Which methods and transactions are affected?

Conceptually, the repository performs two distinct groups of operations:

**Metadata creation group:**

- Look up JobInstance by job name and identifying parameters.
- Check whether any existing JobExecution is still running or eligible for restart.
- Create JobInstance if absent; create a new JobExecution if allowed.

**Metadata operational group:**

- Update `BatchStatus`, `ExitStatus`, version, and timestamps on JobExecution/StepExecution.
- Write read/write/skip/rollback counts.
- Persist `ExecutionContext` for restarts.
- Query progress for monitoring and JobExplorer.

Isolation configured via `isolationLevelForCreate` primarily protects the **create** group. Update/context operations follow the transaction semantics and optimistic locking/version checks of the repository, database, and actual transaction manager.

```mermaid
flowchart TD
    L["JobLauncher.run(job, identifying params)"] --> J["JobRepository: create JobExecution"]
    J --> C["Metadata creation transaction<br/>isolationLevelForCreate"]
    C --> D["JOB_INSTANCE / JOB_EXECUTION"]
    D --> S["StepExecution created and executed"]
    S --> R["Reader / Processor / Writer"]
    R --> T["Step data-processing transaction"]
    S --> U["Metadata counters + ExecutionContext updates"]
    U --> M["Repository transaction + optimistic locking"]
    T --> X["Business DB / API"]
```

In this diagram, the **metadata creation transaction** and the **data-processing transaction** may share or use separate databases/transaction managers depending on configuration. Even when sharing one DataSource, never assume a single global transaction spans all steps, messages, or the entire job.

## 7. Configuring with @EnableBatchProcessing in Spring Batch 5.x

In an application **explicitly declaring Spring Batch 5.x infrastructure** via `@EnableBatchProcessing`, you can specify create isolation through the annotation attribute.

```java
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableBatchProcessing(
        isolationLevelForCreate = "ISOLATION_READ_COMMITTED")
public class BatchInfrastructureConfiguration {
}
```

This is **an example switching from the stricter default to READ_COMMITTED** to illustrate configuration syntax; it is not a recommendation to change the production default. Infrastructure beans such as `DataSource` and `PlatformTransactionManager` must also be provided as required.

**Important conditions:**

1. The attribute applies to **the repository created by this infrastructure configuration**, not necessarily a custom JobRepository bean injected elsewhere at runtime.
2. In Spring Boot projects, adding `@EnableBatchProcessing` can **cause Boot's Batch auto-configuration to back off**; do not add it just to change one parameter without checking the entire job launcher/repository/schema setup.
3. Do not mix multiple repository configuration styles (Boot auto-config, `@EnableBatchProcessing`, custom `JobRepositoryFactoryBean`) and guess which bean wins.
4. `"ISOLATION_READ_COMMITTED"` is the Spring transaction isolation constant name; do not mistakenly pass `"READ_COMMITTED"` where the full prefixed name is expected.

Without tests against your target database under concurrent launches, **keep the default** and focus on optimizing measured bottlenecks.

## 8. Configuring with DefaultBatchConfiguration

Spring Batch 5.x also provides `DefaultBatchConfiguration` for customizing infrastructure by overriding configuration methods. In this style, isolation is specified using Spring Transaction's enum:

```java
import org.springframework.batch.core.configuration.support.DefaultBatchConfiguration;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation.Isolation;

@Configuration
public class CustomBatchConfiguration
        extends DefaultBatchConfiguration {

    @Override
    protected Isolation getIsolationLevelForCreate() {
        return Isolation.READ_COMMITTED;
    }
}
```

This example shows **an alternative configuration style** to `@EnableBatchProcessing`. Do not use both mechanisms together without understanding bean discovery and which configuration takes effect.

When extending `DefaultBatchConfiguration`, verify:

- Which metadata DataSource `getDataSource()` returns, and which transaction manager backs the repository.
- Whether the `BATCH_*` schema is initialized for the matching version.
- Whether injected `JobLauncher`/`JobExplorer`/`JobRepository` beans share the same metadata source.
- Whether production overrides, multiple contexts, or multiple DataSources replace any beans.

**Version compatibility:** Code uses Spring Batch 5.x APIs. Before copying to Spring Batch 6.x or a different Boot version, verify version-specific Javadoc and your project's auto-configuration behavior.

## 9. Low-level configuration with JobRepositoryFactoryBean

When special multi-DataSource or custom repository requirements exist, `JobRepositoryFactoryBean` is a low-level infrastructure option in Spring Batch 5.x.

Core configuration pattern:

```java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.repository.support.JobRepositoryFactoryBean;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.support.JdbcTransactionManager;
import javax.sql.DataSource;

@Bean
public JobRepository jobRepository(DataSource metadataDataSource)
        throws Exception {

    JdbcTransactionManager metadataTx =
            new JdbcTransactionManager(metadataDataSource);

    JobRepositoryFactoryBean factory = new JobRepositoryFactoryBean();
    factory.setDataSource(metadataDataSource);
    factory.setTransactionManager(metadataTx);
    factory.setIsolationLevelForCreate("ISOLATION_SERIALIZABLE");
    factory.afterPropertiesSet();

    return factory.getObject();
}
```

This is a **focused sample illustrating isolation**, not a complete infrastructure configuration replacing Boot/Batch auto-config. Production setups may also need table prefixes, serializers, database type, incrementers, bean lifecycle management, step transaction managers, and related repository beans. Do not create a second `JobRepository` bean when a valid one already exists.

Here `ISOLATION_SERIALIZABLE` is kept to show how to **explicitly confirm** the default. If intentionally switching to `READ_COMMITTED`, evaluate it together with concurrent launch logic and metadata table constraints.

## 10. Should you lower SERIALIZABLE to READ_COMMITTED?

There is no single answer valid for every database and workload. Strict isolation on create operations protects check-then-create decisions when launching the same JobInstance; lighter isolation may reduce blocking/serialization conflicts in some deployments, yet can make **contention errors surface elsewhere**.

| Condition | Consideration |
| --- | --- |
| Two or more schedulers may launch the same job and params concurrently | Keep strict protective isolation and test races |
| Single launcher with verified leader election/dedup | Lower level may be evaluated, still keeping schema constraints and tests |
| DB frequently hits serialization failures in `createJobExecution` | Gather evidence first; evaluate timing, launch retries, and transaction scope |
| JobRepository DB has many partitions/steps updating metadata | Verify whether contention comes from `create*` isolation or update/repository load |
| Low launch rate, very long job durations | Lowering create isolation usually yields negligible item-throughput gains |
| Database poorly supports the requested isolation level | Adjust per engine capabilities, vendor guidance, and integration tests |
| Strict requirement never to run the same business work twice | Isolation is one layer; also need scheduler discipline and writer idempotency |

**Practical trade-off:** For most batch pipelines, execution creation overhead is **tiny** compared to reading/writing millions of items. Lowering create isolation simply because a job runs slowly usually targets **the wrong bottleneck**.

If you prove the create transaction is a bottleneck, first inspect JobInstances created per second, transaction duration, connection pools, DB CPU/I/O, table/index contention, and duplicate trigger history.

## 11. Unique constraints, optimistic locking, and isolation complement one another

Spring Batch uses multiple layers of defense, each solving a different problem.

**JobInstance unique constraint:** The standard repository schema enforces uniqueness on instance-identifying columns such as `JOB_NAME + JOB_KEY`. Two transactions inserting the same JobInstance cannot create duplicate keyed rows as long as schema constraints remain intact.

**Transaction isolation:** Ensures the read/check/create metadata sequence observes consistent state per DB rules. It governs **when** a transaction must wait, abort, or commit.

**Optimistic locking/version:** Metadata records include a `VERSION` column to detect certain concurrent updates to the same JobExecution/StepExecution. When the version no longer matches, the update can fail instead of overwriting with stale state.

| Mechanism | Prevents/reduces what risk? | Does not solve |
| --- | --- | --- |
| Unique `JOB_NAME, JOB_KEY` | Two JobInstance rows with identical identity | Two differently keyed JobInstances processing the same business date |
| Create transaction isolation | Check-then-create races | Duplicate side effects in business DB/APIs |
| Optimistic locking `VERSION` | Metadata lost updates on version mismatch | All races outside the repository, especially among remote workers |
| Idempotent writer / operation ledger | Re-applying the same business operation | Job stuck in STARTED or lost replies |
| Scheduler dedup / leader election | Duplicate launch triggers | Failures inside batch transactions or post-commit retries |

**Never drop unique indexes** to "eliminate duplicate key exceptions" during concurrent launches. Unique-key errors usually mean you need to handle launch collisions, not that the schema constraint is wrong.

## 12. Errors encountered when two launchers race

Distinguish **valid lifecycle outcomes** from **transaction infrastructure errors**:

| Outcome / exception | Common meaning | Suggested action |
| --- | --- | --- |
| `JobExecutionAlreadyRunningException` | Spring Batch determined the JobInstance already has a running execution | Do not create a new run; return "already running" status to caller |
| `JobInstanceAlreadyCompleteException` | JobInstance already completed and cannot run again as a new execution | Check business keys; do not bump `run.id` to bypass |
| `JobRestartException` | Restart invalid per current state/job policy | Investigate state and restartability |
| Serialization failure, e.g., PostgreSQL SQLSTATE `40001` | DB aborted one transaction to preserve isolation | Inspect competing transactions and launch-layer retry rules |
| Duplicate key constraint | Two metadata creation paths collided on one identity | Check schema, identifying params, race, and error policy |
| Deadlock, e.g., PostgreSQL `40P01` | Transactions waiting in a lock cycle | Inspect DB deadlock graph, lock ordering, and retries |
| Connection/lock acquisition timeout | Repository or DB pool saturated | Measure saturation before increasing attempts |

Do not expect the exact same exception type on every duplicate launch: **execution timing, DB engine, isolation, and exception translators** affect what surfaces. One node may launch successfully while another gets a lifecycle exception or a database conflict.

### Is retrying a failed launch always right?

**No.** Before retrying `JobLauncher.run(...)` after an "uncertain outcome" error, query the repository with **the exact identifying parameters** to check whether a JobExecution is already running or completed. An error occurring after execution creation but before the caller receives the response can still leave a live execution behind.

If the error indicates the job already ran, the right response is usually to **track the existing execution**, not launch a new job with a different timestamp/`run.id`. For transient pre-commit transaction conflicts, bounded retries can make sense, provided caller logic handles multiple lifecycle outcomes gracefully.

## 13. An existing outer transaction can neutralize isolationLevelForCreate

Spring transactions have **propagation semantics**. When a repository method is called inside a transaction already opened at an outer layer, default propagation joining the existing transaction can prevent the interceptor's isolation setting from **starting a new database transaction**.

Configuration pitfall example:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void launchFromBusinessTransaction(
        JobLauncher launcher,
        Job job,
        JobParameters parameters) throws Exception {

    // Do not assume the repository can change the isolation
    // of a transaction already opened by an outer service.
    launcher.run(job, parameters);
}
```

Beyond isolation issues, a long-running business transaction can hold locks while the launcher/job lifecycle is triggered.

In default Spring Batch JDBC setups, the repository also performs **transaction state validation** on execution creation to prevent metadata creation calls from running inside an outer transaction. Depending on configuration, you may receive an error about an existing transaction rather than silently joining it. Never disable that validation merely as a workaround without understanding the consequences.

**Better design:**

1. Finish or commit the business transaction before launching the job.
2. If triggered by a data change, use a **transactional outbox** or durable post-commit event.
3. Ensure the launcher and repository use a transaction manager matching the metadata DataSource.
4. Write integration tests confirming actual isolation/propagation in the target environment.

**Do not slap `REQUIRES_NEW` mechanically**: it can commit job metadata separately while the outer business transaction ultimately rolls back, leaving the job running against nonexistent or invalid data.

## 14. Distinguishing repository isolation from chunk step transactions

This is the most critical boundary when scaling:

```text
Launcher / JobRepository:
  check JobInstance + create JobExecution
  -> metadata transaction (isolationLevelForCreate)

Step processing:
  ItemReader -> ItemProcessor -> ItemWriter
  -> chunk/step transaction
  -> business DB/API

Metadata checkpoint:
  update StepExecution + ExecutionContext
  -> repository transaction per runtime/config

Remote worker / broker:
  separate transaction/ACK if present, not automatically atomic with layers above
```

Spring Batch 5.x example:

```java
@Bean
public Step paymentImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTxManager,
        ItemReader<Payment> reader,
        ItemWriter<Payment> writer) {

    return new StepBuilder("paymentImportStep", jobRepository)
            .<Payment, Payment>chunk(200, businessTxManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

`chunk(200, businessTxManager)` governs **the chunk transaction**. It is not the isolation setting for `createJobExecution`. Conversely, `isolationLevelForCreate = SERIALIZABLE` does not elevate writer SQL statements to serializable.

If using two DataSources (metadata and business), you may have two transaction managers and two databases. In that case, **metadata commits and business commits are not atomic across databases**. Design checkpoints/restarts, idempotency, and reconciliation rather than relying on repository isolation alone for end-to-end exactly-once semantics.

## 15. Repository isolation in multi-threaded steps and parallel steps

When a job runs multiple threads or flows:

- Multiple `StepExecution` objects or threads update counters and contexts.
- Frequent metadata writes may hit the same JobRepository.
- Business writers may contend on locks in their own tables.
- A finishing step and manager aggregation may overlap with other callbacks.

**Pitfall to avoid:** If you see `OptimisticLockingFailureException` or lock waits while updating `StepExecution`, do not assume switching `isolationLevelForCreate` from SERIALIZABLE to READ_COMMITTED will fix it. The issue likely lies in **metadata update concurrency**, reader/writer thread safety, or multiple threads mutating the same StepExecution.

| Signal | What to investigate |
| --- | --- |
| Errors only when two launchers start the same JobInstance | Create isolation, identifying params, unique constraints |
| Errors while multiple StepExecutions update metadata | Version/optimistic locking, transaction manager, update rate |
| Batch runs slowly due to writer DB deadlocks | **Business DB** isolation/locking, chunk size, key partitioning |
| High JobRepository DB CPU, many commits | Number of steps/chunks, commit interval, connection pool, retention |
| Job stuck in old status after process crash | Runtime crash/restart policy, JobExplorer/JobRepository, in-flight workers |

Do not lower isolation to mask an unrelated pipeline problem.

## 16. Remote partitioning: multiple workers sharing JobRepository

In remote partitioning, the manager creates multiple partitions and `StepExecution` records; workers run partition steps and typically read/update metadata in **a shared JobRepository**.

```mermaid
flowchart LR
    JM["Manager: partitioner"] --> JDB["JobRepository DB"]
    JM --> BROKER["Request / reply broker"]
    BROKER --> W1["Worker A: StepExecution 1"]
    BROKER --> W2["Worker B: StepExecution 2"]
    BROKER --> W3["Worker C: StepExecution 3"]
    W1 --> JDB
    W2 --> JDB
    W3 --> JDB
    W1 --> SRC["Data source / sink"]
    W2 --> SRC
    W3 --> SRC
```

**Operational requirements:**

- Workers must see the exact same JobRepository/metadata for the job, with consistent credentials and schema/prefix.
- Each partition has its own StepExecution/ExecutionContext; prevent two workers from **processing the same StepExecution concurrently** without valid recovery/leasing.
- Repository update frequency grows as `gridSize` increases or commit interval shrinks; size database capacity accordingly.
- Create isolation does not make business transactions across partitions atomic or free of duplicate business keys.

If you change create isolation to relieve contention caused by partition metadata updates, you are likely **targeting the wrong bottleneck**, because `createJobExecution` and `StepExecution` updates are separate transaction paths.

### How is remote chunking different?

Remote chunking typically keeps the reader/checkpoint and manager StepExecution on the manager, sending chunk items to workers over a broker. Workers may not need direct access to the manager's repository the way remote partition workers do. Even so, commit–reply gaps and broker redeliveries remain; repository isolation **does not replace** idempotent worker writers.

## 17. How should the JobRepository DB be deployed and protected?

A properly configured JDBC repository needs:

1. **Standard schema matching the exact Spring Batch version** and database vendor.
2. **Metadata unique constraints/indexes** preserved intact.
3. **A shared DataSource** across nodes that coordinate the same logical job.
4. A transaction manager aligned with the metadata DataSource.
5. Connection pools sized for concurrent launches and metadata updates, without over-allocating to saturation.
6. Clear migration, prefix, backup, and retention procedures.
7. Access security on metadata, since JobParameters/ExecutionContext can carry sensitive data.
8. Monitoring for transaction latency, lock waits, deadlock/serialization errors, and pool pending counts.

**Never use independent in-memory repositories on each worker** and expect remote partitioning or restarts to share cluster-wide state. Likewise, if dev/prod environments or tenants share `BATCH_*` tables without logical isolation, metadata can bleed across boundaries.

For multiple namespaces, configure distinct table prefixes or separate schemas/databases per deployment policy. Never change the table prefix on only one node while leaving others unchanged.

## 18. Observing races and contention in the metadata database

Measure both the **Spring Batch layer** and the **database layer**.

| Layer | Metrics / logs | Question answered |
| --- | --- | --- |
| Launcher | `run(...)` request count, normalized jobName & identifying params, outcomes | Are there duplicate triggers? |
| Repository | `createJobExecution` latency, serialization/unique errors, transaction time | Is execution creation contending? |
| JobRepository DB | Active connections, lock waits, deadlocks, transaction aborts, CPU/I/O | Is the DB the bottleneck? |
| JobExplorer | JobExecution counts by status, create/start/end timestamps | Are executions genuinely running or stale? |
| Step metadata | Partition count, commit/rollback counts, status/context updates | Which concurrency pattern drives update load? |
| Business data | Idempotency conflicts, unique operations, output correctness | Is double processing occurring despite valid metadata? |

### SQL to inspect executions of a job

Assuming the default metadata schema:

```sql
SELECT
    ji.JOB_INSTANCE_ID,
    ji.JOB_NAME,
    ji.JOB_KEY,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.CREATE_TIME,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_INSTANCE AS ji
JOIN BATCH_JOB_EXECUTION AS je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = :jobName
ORDER BY ji.JOB_INSTANCE_ID, je.JOB_EXECUTION_ID;
```

One JobInstance having **multiple JobExecutions** is normal when valid retries/restarts occur; do not treat them as duplicate rows. Inspect `JOB_KEY`, identifying parameters, and each execution's status/timing.

### SQL to detect duplicate instance keys in metadata

```sql
SELECT JOB_NAME, JOB_KEY, COUNT(*) AS instance_count
FROM BATCH_JOB_INSTANCE
GROUP BY JOB_NAME, JOB_KEY
HAVING COUNT(*) > 1;
```

With the standard schema and its unique constraints, this query should return zero rows. If duplicates appear, inspect **schema edits, missing unique constraints, or data migrations**—never tweak isolation just to hide the symptom.

### Observing lock waits in PostgreSQL

```sql
SELECT
    a.pid,
    a.application_name,
    a.wait_event_type,
    a.wait_event,
    a.query_start,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start;
```

This is a snapshot of sessions **currently waiting** at query time, not a history of all serialization conflicts. Combine it with PostgreSQL logs, SQLSTATE errors, and client tracing; adjust schema/permissions per system setup.

**Security:** Never put raw JobParameters containing tokens/PII into metric labels or free-form logs. Use job name, hashed/canonical keys, and correlation IDs; restrict metadata read access.

## 19. Race testing: two launchers on the same JobInstance

To verify production readiness, build an integration test against **the real database / same engine**, with two applications or two genuinely separate transactions. Do not rely solely on mocked `JobRepository` or in-memory H2 and assume PostgreSQL/MySQL will behave identically.

**Scenario:**

1. Prepare a job that stays RUNNING long enough during the test (e.g., a tasklet waiting on a latch).
2. Use the same job name and **the same identifying parameters** for both calls.
3. Have two threads/processes wait at a barrier, then call `JobLauncher.run(job, params)` simultaneously.
4. Capture results, exception chains, JobExecution IDs, metadata, and outputs.
5. Release the latch, wait for completion, and reconcile the database.

### Java pseudo-code test example

```java
// PSEUDO-CODE: requires real JobLauncher, Job, params,
// CountDownLatch, ExecutorService, and repository.
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch go = new CountDownLatch(1);

Callable<Object> launch = () -> {
    ready.countDown();
    go.await();
    try {
        return jobLauncher.run(job, identifyingParameters);
    } catch (Exception ex) {
        return ex;
    }
};

var f1 = executor.submit(launch);
var f2 = executor.submit(launch);
ready.await();
go.countDown();

Object first = f1.get();
Object second = f2.get();
// Then query JobRepository/JobExplorer to verify
// one logical JobInstance and a valid execution lifecycle.
```

**The pass criterion is not "node B must always throw `JobExecutionAlreadyRunningException`."** Exact errors depend on DB engine, isolation, and timing. More important criteria:

- No **two JobInstances with identical identity**.
- No two executions running the same JobInstance **concurrently against lifecycle rules**.
- The failing caller receives a handleable status/error without inventing different identifying params to bypass it.
- Business output is neither duplicated nor missing.
- The job can restart cleanly after an intentional failure injected during testing.

### Additional scenarios to test

| Scenario | Purpose |
| --- | --- |
| Two launches with same params in the same millisecond | Catch create race before JobInstance exists |
| Two launches with same params while first execution is RUNNING | Verify already-running protection |
| Relaunch after COMPLETED | Verify completed-instance semantics |
| Relaunch after FAILED | Verify valid restart creating a new execution |
| Launch with different identifying parameter | Verify creating a **different JobInstance** is intentional |
| Launch inside an outer transaction | Verify validation/propagation/isolation |
| Two pods receiving the same scheduler event | Verify real coordination via shared metadata DB |
| DB hits serialization failure / deadlock | Verify caller does not retry blindly or create duplicate instances |
| Remote worker running when manager dies | Inspect metadata, stale executions, and recovery workflow |

When evaluating lower isolation levels, run **the exact same test suite** on the same DB and version. A benchmark measuring only launch throughput without testing concurrent duplicate launches is insufficient evidence for operations.

## 20. Should JobLauncher automatically retry on serialization failures?

In databases using Serializable Snapshot Isolation or locking, a metadata creation transaction can abort due to concurrency. A SQLSTATE `40001` error can be retryable—but **never catch the exception and generate new JobParameters to rerun**.

A safer workflow:

```mermaid
flowchart TD
    A["Scheduler sends launch(jobName, identifying params)"] --> B["JobLauncher.run(...)"]
    B --> C{"Outcome?"}
    C -->|"Valid JobExecution created"| D["Track execution ID and status"]
    C -->|"Already running / complete"| E["Return existing status, do not create new run.id"]
    C -->|"DB conflict / uncertain outcome"| F["Query JobRepository / JobExplorer by original identity"]
    F --> G{"Execution already exists?"}
    G -->|"Yes"| H["Track or handle existing lifecycle"]
    G -->|"No and transient conflict"| I["Bounded retry with backoff keeping same identity"]
    I --> B
```

This diagram is a **conceptual orchestration pattern**; which JobExplorer/JobRepository APIs you call to inspect state depends on whether you have an instance ID or only JobParameters. If the metadata/transaction DB is suffering an outage, immediate lookup may fail; use a durable queue/outbox orchestration and post-incident reconciliation.

Avoid two symmetric errors:

1. **Never retrying** → a transient serialization failure drops a scheduled run.
2. **Retrying infinitely while incrementing `run.id`** → creates multiple metadata-valid JobInstances that double-process the same business work.

An orchestrator handling launch requests and idempotency keys per business event helps suppress duplicate triggers before they reach the repository.

## 21. Case study: 12 pods running the same scheduled job

Suppose an organization deploys 12 Spring Batch pods, all receiving the scheduler event `closing-2026-11-26` at 00:05. Every pod can invoke the launcher and points to **the same PostgreSQL JobRepository**. The business table needs to process 5,000,000 records for that business date.

Assumed design:

- The sole identifying parameter is `businessDate=2026-11-26`.
- JobRepository uses the standard schema and `isolationLevelForCreate = SERIALIZABLE`.
- A JobExecution takes roughly 35 minutes.
- The business writer enforces a unique operation ID to prevent duplicate writes on worker retries/restarts.
- Every node connects to the same repository and metadata uses the proper transaction manager.

**Question 1 — Will there be 12 JobInstances?**

Do not assume so. If all 12 launches use **the same identity**, the repository must resolve contention over creating that JobInstance. Normally only **one logical JobInstance** is created, and overlapping concurrent calls are rejected/errored per lifecycle or DB rules.

**Question 2 — Are all 12 callers guaranteed to see the same exception type?**

No. Depending on timing and how the DB resolves contention, one caller may receive `JobExecutionAlreadyRunningException`, while another receives a serialization/duplicate-key error or another lifecycle-consistent state. Test and handle actual observed outcomes.

**Question 3 — What if each pod appends its own distinct identifying `run.id`?**

Then **12 differently keyed JobInstances** can be created, because they no longer share the same identifying parameters. `SERIALIZABLE` isolation **does not protect against business work running 12 times**; fix the parameter/deduplication strategy.

**Question 4 — If the JobRepository DB hits contention while steps are already running, will lowering SERIALIZABLE fix it?**

Unlikely, and usually not the right bottleneck. `isolationLevelForCreate` applies to create transactions; mid-run contention typically stems from `StepExecution` updates, overly frequent checkpoints, connection pools, or overall DB load. Analyze metrics/traces by operation.

**Question 5 — What if the leader pod crashes while workers have already committed data?**

Repository metadata may lack the final status. Create isolation does not roll back business DB/API changes. Inspect JobExecution/StepExecution and outputs by business key, coordinate restart and idempotency, and never open a new `run.id` just to "run it again."

**Question 6 — If read/write throughput misses the SLA, will raising the isolation level help?**

No. Optimizing readers/processors/writers, partitioning, chunk size, resource contention, and downstream efficiency solves processing throughput. Repository isolation solves **metadata consistency and launch races**, not item-processing speed directly.

## 22. JobRepository isolation configuration and operations checklist

- [ ] Identified exact `JobRepository` bean, DataSource, transaction manager, and schema in use.
- [ ] Documented isolation settings for `create*` methods, specifically `isolationLevelForCreate`.
- [ ] Understood why the default is typically `SERIALIZABLE`; not lowering it on guesswork.
- [ ] Defined identifying JobParameters and JobInstance uniqueness per business rules.
- [ ] Scheduler/launcher deduplicates events and never bumps `run.id` to bypass already-running.
- [ ] `BATCH_*` schema preserves standard unique constraints and version columns unaltered.
- [ ] Separated repository isolation from chunk/data-processing transactions.
- [ ] Do not assume metadata creation uses configured isolation if it joined an outer transaction.
- [ ] Verified repository validation against existing outer transactions.
- [ ] If using Spring Boot, understood the impact of `@EnableBatchProcessing` on auto-configuration.
- [ ] Local/remote partitioning keeps metadata consistent with workers seeing the same JobRepository when required.
- [ ] Do not treat changing create isolation as a fix for writer deadlocks or StepExecution optimistic locking.
- [ ] Measured create latency, pool pending waits, lock waits, serialization/deadlock exceptions, and throughput.
- [ ] Tested concurrent launches with identical identity on the production-equivalent DB engine and version.
- [ ] Tested restarts after FAILED and behavior after COMPLETED/STARTED.
- [ ] Bounded launch retries preserving identity and checking status before replaying.
- [ ] Business outputs have idempotency keys/reconciliation rather than relying on metadata for exactly-once.
- [ ] Runbooks cover repository backup/migration/recovery and restricted metadata access.

## 23. Common mistakes

1. **Confusing `isolationLevelForCreate` with writer transaction isolation**: changing one repository setting and expecting business DB deadlocks to vanish.
2. **Lowering `SERIALIZABLE` blindly to boost batch throughput**: without measuring whether create transactions are an actual bottleneck.
3. **Running separate repositories per pod**: eliminating shared state needed to block duplicate JobInstance execution.
4. **Adding a new `run.id` after an already-running error**: creating another JobInstance and double-processing the same business date.
5. **Dropping the `JOB_INSTANCE` unique index** to silence duplicate-key errors: removing a critical metadata consistency guardrail.
6. **Catching every exception and retrying launches infinitely**: potentially spawning unintended executions or overloading the repository.
7. **Ignoring outer transactions**: expected isolation fails to apply or triggers validation failures.
8. **Mixing `@EnableBatchProcessing` and `DefaultBatchConfiguration` haphazardly**: obscuring which repository bean actually takes effect.
9. **Skipping tests on the real DB engine**: H2 passes in tests while production PostgreSQL/MySQL hits serialization/deadlock errors.
10. **Treating one JobInstance with multiple JobExecutions as duplicate runs**: overlooking legitimate restarts.
11. **Using `LAST_UPDATED` as the sole heartbeat**: an execution may be processing a long chunk or have a crashed worker.
12. **Conflating metadata with target data**: a valid JobExecution does not prevent writer side effects from replaying.
13. **Increasing `gridSize` to fix create contention**: only adds metadata/partition overhead without fixing launch races.
14. **Updating `STATUS`/`VERSION` directly via SQL** on stale executions: breaks optimistic locking and recovery state.

## 24. References

- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): isolation levels for create methods and repository management.
- [Spring Batch Reference — Job and Step Domain](https://docs.spring.io/spring-batch/reference/domain.html): JobInstance, JobExecution, identifying JobParameters, and StepExecution.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata tables, constraints, and versions.
- [Spring Batch 5.2 — EnableBatchProcessing API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/configuration/annotation/EnableBatchProcessing.html): `isolationLevelForCreate` attribute and infrastructure setup.
- [Spring Batch 5.2 — DefaultBatchConfiguration API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/configuration/support/DefaultBatchConfiguration.html): `getIsolationLevelForCreate()` and customization.
- [Spring Batch 5.2 — JobRepositoryFactoryBean API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/repository/support/JobRepositoryFactoryBean.html): JDBC repository and metadata configuration.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): concurrency and partitioning models.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): propagation and joining existing transactions.
- [Spring Framework — Transaction Isolation and @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): isolation attributes and transaction boundaries.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): READ COMMITTED, REPEATABLE READ, and SERIALIZABLE in PostgreSQL.
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATE 40001, 40P01, and conflict classification.

> **Remember:** **JobRepository transaction isolation protects job metadata creation and management decisions, especially when two launchers race on the same JobInstance.** In Spring Batch 5.x, the strict `SERIALIZABLE` level is typically used for `create*` operations, yet it **does not mean every chunk transaction or metadata update is serializable**, nor does it guarantee exactly-once business output. Keep identifying parameters stable, preserve schema constraints, test concurrent launches on your real DB, and handle errors/restarts via the lifecycle—customize isolation only with measured evidence of a bottleneck or database-specific requirements.
