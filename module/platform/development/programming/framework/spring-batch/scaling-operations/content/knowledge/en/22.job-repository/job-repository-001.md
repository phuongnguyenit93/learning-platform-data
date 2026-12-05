# JobRepository Metadata

## 1. Why understand metadata before scaling Spring Batch?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed architectures, while controlling bottlenecks, thread safety, retry/restart, and real-world operations. To achieve those goals, you must first understand **`JobRepository` metadata**: how the system records *which job is running, which run succeeded or failed, how far each step has committed, and what checkpoint data is needed for a restart*.

This lesson belongs to the **JobRepository** chapter, covering **JobRepository Metadata**.

Consider an end-of-day revenue settlement system for 20 million transactions:

- At 22:00, the `dailySettlement` job is launched with the parameter `businessDate=2026-11-25`.
- The `readTransactions` step completes; the `aggregate` step fails in one of 16 partitions.
- At 22:30, an operator restarts the job with the same business date. They want to rerun only the incomplete part and inspect the partitions that already succeeded.
- Multiple workers across different JVMs need to read/write state consistently without stepping on the same metadata record.

These requirements depend on data managed by `JobRepository`. If you use a repository that only holds temporary state or accidentally delete metadata, the ability to determine progress and restart properly can be lost.

After this lesson, you will be able to:

1. Distinguish `Job`, `JobInstance`, `JobExecution`, `StepExecution`, `JobParameters`, and `ExecutionContext`.
2. Understand the relationships among Spring Batch's standard **six JDBC metadata tables**, as well as how keys and statuses are read.
3. Trace a failed job execution and its subsequent restart through metadata records.
4. Query metadata with SQL for operations and inspect partition progress, retry, and rollback.
5. Choose and configure an appropriate JobRepository type in Spring Batch 5.x/6.x, avoiding metadata deletion or edits that break recoverability.

## 2. JobRepository and the Spring Batch domain model

`JobRepository` provides operations to store and retrieve batch execution state. This is **technical metadata**, not a business data store. For example, the `BATCH_STEP_EXECUTION` table stores `READ_COUNT=100000`, but it does not store the 100,000 order records that were read. The business system still needs its own data tables and consistency mechanisms.

The objects relate to one another as follows:

| Concept | Meaning | How to distinguish |
| --- | --- | --- |
| `Job` | Definition of a workflow composed of steps | Job name, e.g., `dailySettlement` |
| `JobParameters` | Input parameters for a run | `businessDate`, `region`, `run.id`, etc.; some parameters are **identifying** |
| `JobInstance` | A **logical run** of a job | `Job name + identifying JobParameters` |
| `JobExecution` | An **execution attempt** of a JobInstance | Each run/restart creates a separate execution |
| `StepExecution` | State of a single step execution within a JobExecution | Step name, status, read/write/commit/rollback counts, etc. |
| `ExecutionContext` | Small key/value set used as a checkpoint/recovery state | Job-scoped or step-scoped; serialized and stored in the repository |

Structure of a restart scenario:

```text
Job definition: dailySettlement
    |
    +-- JobInstance #100: identifying {businessDate=2026-11-25}
         |
         +-- JobExecution #500: FAILED (run at 22:00)
         |    +-- StepExecution #700: readTransactions  COMPLETED
         |    +-- StepExecution #701: aggregate:partition0 COMPLETED
         |    +-- StepExecution #702: aggregate:partition1 FAILED
         |        +-- Step ExecutionContext: checkpoint, ID range...
         |
         +-- JobExecution #501: COMPLETED (restarted at 22:30)
              +-- StepExecution #703: aggregate:partition1 COMPLETED
                  +-- Step ExecutionContext: recovered from checkpoint
```

*The IDs and statuses above are illustrative. Which steps/partitions are actually created or skipped depends on the flow configuration, partitioner, and restart policy.*

**Core rule:** A `JobInstance` is identified by the job name and **identifying parameters**. If the first execution fails, rerunning with the same identifying parameters creates a new `JobExecution` for the **same** `JobInstance`. If you change an identifying parameter (such as changing `businessDate`), it becomes a **different JobInstance** and does not inherit the previous instance's checkpoint.

Examples:

| Job | JobParameters | Same JobInstance? |
| --- | --- | --- |
| `dailySettlement` | `businessDate=2026-11-25` (identifying) | Instance A |
| `dailySettlement` | `businessDate=2026-11-25` (identifying), `requestedBy=operator1` (non-identifying) | Still A |
| `dailySettlement` | `businessDate=2026-11-26` (identifying) | Instance B |
| `dailySettlement` | `businessDate=2026-11-25` + `run.id=2` (**identifying**) | Instance C |

If every job invocation passes a new `run.id` and leaves it as identifying, the framework treats it as a new instance; that is **not a restart** of the previous run. For jobs that must recover progress, design the identifying key around a stable data period or business unit.

## 3. The six metadata tables of JDBC JobRepository

With a **JDBC-backed JobRepository**, Spring Batch uses six relational metadata tables, prefixed with `BATCH_` by default.

| Table | Object / purpose | Important columns |
| --- | --- | --- |
| `BATCH_JOB_INSTANCE` | A logical JobInstance | `JOB_INSTANCE_ID` (PK), `JOB_NAME`, `JOB_KEY`, `VERSION` |
| `BATCH_JOB_EXECUTION` | Each execution attempt of a JobInstance | `JOB_EXECUTION_ID` (PK), `JOB_INSTANCE_ID` (FK), `STATUS`, `EXIT_CODE`, `CREATE_TIME`, `START_TIME`, `END_TIME`, `LAST_UPDATED`, `VERSION` |
| `BATCH_JOB_EXECUTION_PARAMS` | Parameters of each JobExecution | `JOB_EXECUTION_ID` (FK), `PARAMETER_NAME`, `PARAMETER_TYPE`, `PARAMETER_VALUE`, `IDENTIFYING` |
| `BATCH_STEP_EXECUTION` | Each StepExecution | `STEP_EXECUTION_ID` (PK), `JOB_EXECUTION_ID` (FK), `STEP_NAME`, `STATUS`, `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, `VERSION` |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-scoped ExecutionContext | `JOB_EXECUTION_ID` (PK, FK), `SHORT_CONTEXT`, `SERIALIZED_CONTEXT` |
| `BATCH_STEP_EXECUTION_CONTEXT` | Step-scoped ExecutionContext | `STEP_EXECUTION_ID` (PK, FK), `SHORT_CONTEXT`, `SERIALIZED_CONTEXT` |

### Relationship diagram

```mermaid
erDiagram
    BATCH_JOB_INSTANCE ||--o{ BATCH_JOB_EXECUTION : "one-to-many"
    BATCH_JOB_EXECUTION ||--o{ BATCH_STEP_EXECUTION : "one-to-many"
    BATCH_JOB_EXECUTION ||--o{ BATCH_JOB_EXECUTION_PARAMS : "parameters"
    BATCH_JOB_EXECUTION ||--|| BATCH_JOB_EXECUTION_CONTEXT : "job context"
    BATCH_STEP_EXECUTION ||--|| BATCH_STEP_EXECUTION_CONTEXT : "step context"
```

**Commonly confused details:**

- `BATCH_JOB_INSTANCE.JOB_KEY` is a key generated from the identifying parameters, used together with `JOB_NAME` to distinguish instances. Do not compute or modify `JOB_KEY` based on application guesswork.
- `BATCH_JOB_EXECUTION_PARAMS.IDENTIFYING` distinguishes parameters that contribute to identifying the instance from parameters used only at runtime. In Spring Batch 5.x/6.x, the schema uses `PARAMETER_NAME`, `PARAMETER_TYPE`, `PARAMETER_VALUE`; **do not apply SQL from older schemas containing `TYPE_CD`, `KEY_NAME`, or `DATE_VAL`** without checking the version.
- `JOB_EXECUTION_ID` resides in the execution and params tables, not as the instance key; one instance can have multiple executions.
- A `JobExecution` can have multiple `StepExecution` records, but a step that was not executed because an earlier step failed might **not have** a `StepExecution` row in that execution.
- `BATCH_JOB_EXECUTION_CONTEXT` and `BATCH_STEP_EXECUTION_CONTEXT` typically have one record corresponding to that scope's execution, not one row per checkpoint key.
- Auto-incrementing keys for `JOB_INSTANCE`, `JOB_EXECUTION`, and `STEP_EXECUTION` are allocated by sequences or vendor-equivalent mechanisms. **A larger ID does not guarantee a later wall-clock start or end time** in every scenario.
- Not every `JobRepository` implementation uses these six tables; `ResourcelessJobRepository` does not persist metadata, while `MongoJobRepository` uses MongoDB collections.

The detailed schema and exact column names must come from the `schema-*.sql` script matching the **exact Spring Batch version and database vendor** being deployed.

## 4. How metadata is written during a job lifecycle

Consider the `dailySettlement` job with `businessDate=2026-11-25`, consisting of a data-reading step and an aggregation step. Suppose the first run fails and is then restarted:

| Time / action | Related metadata | What the operator can observe |
| --- | --- | --- |
| First start | Creates `JobInstance #100`, `JobExecution #500`; stores JobParameters | `STATUS=STARTING/STARTED` according to progress |
| Reading step completes | Inserts/updates `StepExecution`, context, and counters | `readTransactions=COMPLETED` |
| Aggregation step commits several chunks then errors | Updates `StepExecution`, checkpoint, rollback/skip counts; marks failure | `aggregate=FAILED`, with `EXIT_MESSAGE` or error code |
| Restart with same identifying params | Creates `JobExecution #501` under `JobInstance #100` | History shows **two executions** for the same instance |
| Already completed step not required to rerun | Framework may skip that step | Do not assume a new StepExecution will exist for a skipped step |
| Failed step recovers, job finishes | New execution receives appropriate state and updates status | `JobExecution #501=COMPLETED` |

Spring Batch relies on metadata to decide whether a job can restart, which steps are eligible to rerun, and what state to restore. However, metadata **does not automatically make external side effects exactly-once**. For example, writing a non-transactional file or calling a payment API may have already completed before the job errored; restarting may invoke that work again. You need to add a **business idempotency key**, unique constraints, an outbox, or deduplication at the data layer.

### How do BatchStatus and ExitStatus differ?

- **`BatchStatus` / `STATUS` column:** lifecycle control status such as `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPED`, `ABANDONED`.
- **`ExitStatus` / `EXIT_CODE` and `EXIT_MESSAGE`:** business/technical outcome used to drive flow control and explain termination; exit codes can be customized.

`COMPLETED` indicates that the framework considers the execution successfully finished per the job configuration; it does not replace auditing the output data. Similarly, `STARTED` remaining in the database after a JVM crash does not prove the process is still alive.

## 5. Detailed data in StepExecution and operational significance

The statistics columns of `BATCH_STEP_EXECUTION` are especially useful for large workloads:

| Column | Common meaning | Things to be careful about |
| --- | --- | --- |
| `READ_COUNT` | Number of items successfully read in the step execution | Not necessarily equal to output rows or the total across restarts |
| `WRITE_COUNT` | Number of items written and committed in the step execution | May differ from read count due to filtering/skipping or mapping multiple items to one business record |
| `FILTER_COUNT` | Number of items filtered out by the processor | Not an error; usually caused by the processor returning `null` |
| `READ_SKIP_COUNT` | Number of items skipped during reading | Must align with the skip policy |
| `PROCESS_SKIP_COUNT` | Number of items skipped during processing | Inspect failed records and retry policy |
| `WRITE_SKIP_COUNT` | Number of items skipped during writing | Check data constraints and batch write errors |
| `COMMIT_COUNT` | Number of committed transactions | Not necessarily equal to `WRITE_COUNT / chunkSize` |
| `ROLLBACK_COUNT` | Number of rollbacks | May include rollbacks from retries and skip recovery |
| `START_TIME` / `END_TIME` | Time when the StepExecution started and ended | Distinguish wait time from the JobExecution |
| `STATUS` / `EXIT_CODE` | Status and exit code | May serve different purposes: lifecycle vs. flow |
| `VERSION` | Version number for optimistic locking | Managed by the framework; do not modify manually |

For example: `READ_COUNT=100000`, `FILTER_COUNT=5000`, `WRITE_COUNT=95000` can be a valid, error-free run. But when a job involves retries, chunk rollbacks, skips, multi-step data, and restarts, **do not treat a simple subtraction between counters as complete proof of final data accuracy**. Also reconcile against business keys and the target tables.

### VERSION ensures safety during concurrent updates

Spring Batch uses **optimistic locking** on metadata tables that have a `VERSION` column. Each valid update increments the version; if two threads/processes update the same record from an old version, one operation can fail with `OptimisticLockingFailureException`.

This mechanism is especially important when multiple workers/JVMs share the repository. It helps detect metadata write conflicts; **it does not replace thread safety in the reader/processor/writer and does not prevent duplicate business data writes**.

If frequent optimistic locking errors occur, first check whether multiple actors are updating the same `StepExecution`, whether the partition configuration creates separate states, and whether metadata is being modified outside the framework. Do not solve it by manually incrementing `VERSION` with SQL.

## 6. ExecutionContext: checkpoint for restart

`ExecutionContext` holds key/value pairs that the framework serializes to support restarts. There are two scopes:

| Aspect | Step ExecutionContext | Job ExecutionContext |
| --- | --- | --- |
| Belongs to | One `StepExecution` | One `JobExecution` |
| Storage table | `BATCH_STEP_EXECUTION_CONTEXT` | `BATCH_JOB_EXECUTION_CONTEXT` |
| Examples | `lastProcessedId`, file position, partition ID range | Generated file name, total transaction count for use in the next step |
| When saved in a chunk step | Typically saved before each commit | Typically saved between steps |
| Purpose | Resume at the exact step position | Pass state across steps and manage job-wide state |

An example of saving a checkpoint at step scope:

```java
// Illustrative example of storing small data into the Step ExecutionContext.
// In real code, place recovery logic in ItemStream.open/update/close
// or a listener aligned with the reader/writer lifecycle.
ExecutionContext stepContext = stepExecution.getExecutionContext();
stepContext.putLong("lastCommittedTransactionId", 120_000L);
```

Calling `putLong(...)` only modifies the in-memory object; **it does not mean it is immediately written to the database**. The framework persists the context at appropriate lifecycle points. In particular, do not set `lastCommittedTransactionId` based on an item that was just *read* or is currently being *processed* and mistakenly assume that item is guaranteed to commit. For reader checkpoints, it is best to let `ItemStream.update(...)` manage the value representing recoverable progress in sync with commits.

Scenario: a job reads up to item 150,000, but the transaction currently being processed rolls back. If the checkpoint is saved past the committed position, a restart may **skip** items. Conversely, a lagging checkpoint may cause some items to be re-read; in that case, the output must be idempotent so duplicate records are not created.

**Rules for storing state:**

1. Store **small, stable, serializable** information: offset positions, last committed ID, source name, partition ID.
2. Do not store entire batch items, JDBC connections, HTTP clients, file handles, or unnecessary sensitive data.
3. Namespace your keys, e.g., `reader.orders.currentId`, to avoid key collisions among components in the same context.
4. Ensure serializer compatibility across version upgrades, package renames, or Java class changes. Custom objects must remain deserializable after redeployment.
5. If you need to pass data from one step to another, use `ExecutionContextPromotionListener` or an equivalent mechanism to promote keys from the Step Context to the Job Context **after the step completes appropriately**.
6. In partitioning, each partition should maintain its own state and input key; do not let workers mutate a shared mutable map as a checkpoint.

**Key takeaway:** Job-level context is not continuously persisted while a step is executing in the way step-level context is. If you use job context as a per-chunk checkpoint, a power loss mid-step can leave that progress unpersisted.

## 7. Relationship of metadata to retry, restart, and parallelism

### 7.1 Restarting the right instance

- An execution with `FAILED` or `STOPPED` can be restarted when job/step conditions are met; `JobOperator` can be used to restart by execution ID.
- A `COMPLETED` JobInstance normally cannot be rerun with the same identifying parameters; configuring `allowStartIfComplete` on a step is different from creating a new instance.
- Context is restored according to the framework's restart policy, while writers and external services must still handle side effects that occurred before the failure.
- Losing or deleting `JobInstance`, `StepExecution`, or context records can cause the framework to treat a run as new or fail to recover the previous point.

### 7.2 Multi-threaded step

In Spring Batch 5.x patterns that run multiple chunks concurrently, StepExecution metadata is updated frequently throughout the step lifecycle. An unsafe shared reader/writer can corrupt checkpoint positions or metrics. In Spring Batch 6.x's new chunk-oriented Step model, a `TaskExecutor` typically runs the processor in parallel while reading/writing remain sequential. Whichever model you use, verify transactions, checkpoints, and thread safety for your specific version.

### 7.3 Parallel steps

When independent steps run concurrently, each step has its own `StepExecution` and `ExecutionContext`. They can compete for the connection pool and write metadata frequently. Use the same reliable repository if the steps belong to the same job infrastructure, and verify whether the steps contend on business data.

### 7.4 Partitioning

A partitioner creates multiple step executions with distinct names, such as:

```text
aggregate:partition0
aggregate:partition1
aggregate:partition2
...
aggregate:partition15
```

Each partition carries a context describing the data range/file to process. Metadata helps the manager recognize which partitions have run and their status so it can coordinate restarts. To prevent duplicate business processing, data partitions must be **non-overlapping** or the writer must be idempotent; do not assume metadata automatically provides exactly-once guarantees for all writes and side effects.

### 7.5 Distributed processing

If multiple JVMs manage a workload together, the instances need the ability to read/write metadata in a **shared, durable** store with appropriate transactions and locking. An in-memory repository per JVM does not provide a consistent view of runs. You must design the connection pool, transaction isolation, network reliability, and recovery policy after DB disconnects. With remote partitioning, job dispatch, worker results, and metadata all need to be operated cohesively.

## 8. Choosing a JobRepository implementation and configuring by version

### 8.1 Spring Batch 5.2

In Spring Batch 5.2 Java configuration using `@EnableBatchProcessing`, batch infrastructure relies on a JDBC `JobRepository` and requires an appropriate `DataSource` and `PlatformTransactionManager`.

```java
@Configuration
@EnableBatchProcessing(
    dataSourceRef = "batchDataSource",
    transactionManagerRef = "batchTransactionManager",
    tablePrefix = "BATCH_"
)
public class BatchInfrastructureConfig {
    // Define batchDataSource, batchTransactionManager beans
    // or provide them from the application's Spring configuration.
}
```

### 8.2 Spring Batch 6.x

Starting with **Spring Batch 6.0**, when using `@EnableBatchProcessing` or `DefaultBatchConfiguration` by default, the infrastructure may use **`ResourcelessJobRepository`**. This implementation does not persist metadata, does not support checkpoint-based restarts, and is **not thread-safe**; it is intended for simple, single-run, single-JVM jobs.

To deploy a JDBC-backed JobRepository in Spring Batch 6.x annotation configuration, select it explicitly:

```java
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.configuration.annotation.EnableJdbcJobRepository;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableBatchProcessing
@EnableJdbcJobRepository(
    dataSourceRef = "batchDataSource",
    transactionManagerRef = "batchTransactionManager",
    tablePrefix = "BATCH_"
)
public class JdbcBatchMetadataConfiguration {
    // Requires batchDataSource and batchTransactionManager beans.
    // Create the metadata schema for the target database before running jobs.
}
```

Spring Batch 6.x also provides `MongoJobRepository` using MongoDB collections. When using Mongo, do not expect the `BATCH_*` SQL queries shown later to apply.

**Spring Boot note:** Spring Boot auto-configuration depends on the version and the presence of application-declared annotations/configurations. Verify the **actual JobRepository bean created** and choose one consistent way to configure the infrastructure; do not stack multiple Batch configurations without knowing which bean wins.

### 8.3 Preparing schema and keys

- Create tables using the `schema-*.sql` script bundled with the **exact Spring Batch library** and database vendor before running jobs. Do not guess column names from guides for other versions.
- Some ID keys use database sequences, or sequence-emulation tables on vendors that do not support sequences. Do not drop or reset sequences while old metadata still exists.
- If you change `tablePrefix`, update **both the JobRepository configuration and physical table names** together; this property only changes the prefix, not column names or structure.
- For Spring Batch upgrades, review metadata migration scripts and test restarting a failed job in staging. Also verify that `ExecutionContext` can still be deserialized after the version upgrade.

## 9. Querying metadata with SQL for operations

The following queries target a **JDBC JobRepository** with the default `BATCH_` prefix and the corresponding Spring Batch 5.x/6.x schema. Examples use standard SQL syntax; row limits and pagination may need adjustments per database vendor.

### 9.1 Viewing recent runs of a job

```sql
SELECT
    ji.JOB_NAME,
    ji.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.CREATE_TIME,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = 'dailySettlement'
ORDER BY je.CREATE_TIME DESC, je.JOB_EXECUTION_ID DESC;
```

**How to read:** if the same `JOB_INSTANCE_ID` appears in two rows with different `JOB_EXECUTION_ID` values, those are two executions of the same instance. To trace the **reason** for the restart, inspect `EXIT_CODE`, `EXIT_MESSAGE`, and `StepExecution`.

### 9.2 Viewing steps and partitions of an execution

```sql
SELECT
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
    END_TIME,
    EXIT_CODE
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = 500
ORDER BY STEP_NAME, STEP_EXECUTION_ID;
```

Replace `500` with the execution ID under investigation. With partitioning, look for `STEP_NAME` suffixes such as `:partition0`, `:partition1` to identify which partition is slow or failing frequently. If a job has multiple `JobExecution` records, inspect executions belonging to the **same instance** to see the complete restart history.

### 9.3 Checking identifying parameters

```sql
SELECT
    je.JOB_EXECUTION_ID,
    p.PARAMETER_NAME,
    p.PARAMETER_TYPE,
    p.PARAMETER_VALUE,
    p.IDENTIFYING
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_EXECUTION_PARAMS p
    ON p.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID = 500
ORDER BY p.PARAMETER_NAME;
```

This query checks whether `run.id` or `businessDate` was accidentally marked as identifying. Parameter values may contain sensitive business information; grant read access only to the operations team that needs it and never put access keys or passwords into JobParameters.

### 9.4 Detecting executions reported as running too long

```sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    STATUS,
    START_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY START_TIME;
```

Cross-check this list against the scheduler, live processes/JVMs/pods, logs, and monitoring. `LAST_UPDATED` reflects **when metadata was persisted**, not a reliable fixed-interval heartbeat. A job waiting on I/O may not update frequently; conversely, a job that died abruptly may still show `STARTED`. Never automatically change statuses in the DB based solely on one query.

### 9.5 Reading ExecutionContext in a controlled manner

`BATCH_JOB_EXECUTION_CONTEXT` and `BATCH_STEP_EXECUTION_CONTEXT` store serialized context; the representation depends on the serializer, version, and configuration. When you need to inspect a checkpoint, prefer the Spring Batch API or operational tools that understand the corresponding serializer. Do not assume `SERIALIZED_CONTEXT` is JSON that can be hand-edited, and do not attempt arbitrary decoding of data that may contain secrets.

## 10. JobRepository performance as workload grows

As the number of jobs, steps, and partitions increases, metadata can become a source of **DB writes, contention, table growth, and commit latency**. Monitor business data throughput alongside metadata latency.

| Scenario | Symptom | What to check |
| --- | --- | --- |
| Chunk too small | High commit rate, frequent `StepExecution` and context updates | Transactions/sec, commit latency, feasibility of increasing chunk size |
| Large partition count | Sharp growth in `StepExecution` and context rows | Reasonable partition count, execution creation rate, scheduler limits |
| Many jobs starting concurrently | Contention when creating JobInstance/JobExecution | Isolation level of `create*` operations, indexes, transaction locks |
| DB pool exhausted | Jobs wait for connections even when workers are idle | Pool usage, pending, timeouts; separate business and metadata pools if applicable |
| History queries slow | Metadata tables grow over time | Indexes, DB statistics, pagination, retention/archival |
| Optimistic locking errors | Update conflicts on a metadata row | Components concurrently writing `StepExecution`, parallel/partition config |
| Slow metadata writes while business DB is fast | Batch metadata stored on an overloaded or distant DB | Network latency, transaction logs, redundant indexes, lock waits |

### Indexing based on actual queries

Spring Batch documentation lists common search predicates:

- `BATCH_JOB_INSTANCE(JOB_NAME, JOB_KEY)` when creating or finding an instance.
- `BATCH_JOB_EXECUTION(JOB_INSTANCE_ID)` when looking up execution history for an instance.
- `BATCH_STEP_EXECUTION(STEP_NAME, JOB_EXECUTION_ID)` when looking up a step execution.
- Custom dashboard indexes, such as filtering by status/time, should only be added after measuring actual need.

Check existing indexes for your schema/vendor before creating new ones. Indexes speed up reads but increase write overhead; there is no single index set optimal for every workload.

### Transaction isolation and concurrency

When two schedulers launch **the same JobInstance** concurrently, the repository needs a control mechanism to prevent both from creating running executions. JDBC JobRepository configuration supports `isolationLevelForCreate` for creation operations; the documented default is `SERIALIZABLE`. Do not arbitrarily lower isolation just to improve benchmarks; if you adjust it, test the case where two launchers submit **the same identifying params** under realistic conditions.

### Capacity and retention

A pipeline running 100 times/day, each creating hundreds of partitions, can generate a huge volume of `BATCH_STEP_EXECUTION` and context rows. Therefore, a retention policy is needed:

1. Define retention durations for audit, investigation, and job recovery.
2. Do not delete job/step/context/params rows piecemeal and break foreign relationships; archive and delete **the entire record graph** using supported ordering and mechanisms.
3. Do not purge metadata of still-running jobs or instances that still need to be restarted.
4. Back up metadata alongside your business data backup strategy; rehearse restore and restart in staging.
5. When upgrading schemas, combine DDL migration with serializer testing rather than merely checking that all tables exist.

## 11. Common operational failures

| Symptom | Possible cause | Investigation direction |
| --- | --- | --- |
| Job restarts from the beginning | New `run.id` created a different JobInstance; reader did not save checkpoint; context was deleted | Compare identifying params, instance ID, and context of the previous execution |
| `BadSqlGrammarException` or "table not found" | Missing schema, wrong prefix/vendor, migration not run | Check `schema-*.sql`, DB permissions/schema, and repository configuration |
| No `BATCH_*` rows visible after job runs | Using `ResourcelessJobRepository` or Mongo repository | Check the actual bean implementation and storage in use |
| Two launchers run the same data period concurrently | Repository config not shared or lock/transaction contention | Verify shared DB/schema, identifying params, and create isolation |
| `STARTED` remains after pod is killed | Metadata never received final status update | Verify the process is dead and follow the system's defined recovery procedure |
| `OptimisticLockingFailureException` | Multiple actors updating a row with a stale version | Inspect update paths, partition metadata, and rollback logs |
| Context fails to deserialize after deploy | Changed serializer, package/class, or format | Check version compatibility, migration, and data backups |
| Read/write statistics do not match | Filter, skip, rollback, retry, aggregated writes, or incomplete run | Inspect per-step/per-execution counters and reconcile target data |
| Job slows down with many partitions | DB metadata contention, business DB locks, connection pool | Measure `BATCH_*` writes, active connections, lock waits, commit latency |

## 12. Hands-on exercise and self-check questions

### Exercise: investigating a failed JobInstance

Suppose the database contains:

```text
BATCH_JOB_INSTANCE
  100 | dailySettlement | <JOB_KEY of businessDate=2026-11-25>

BATCH_JOB_EXECUTION
  500 | JOB_INSTANCE_ID=100 | FAILED
  501 | JOB_INSTANCE_ID=100 | COMPLETED

BATCH_STEP_EXECUTION
  700 | JOB_EXECUTION_ID=500 | readTransactions       | COMPLETED
  701 | JOB_EXECUTION_ID=500 | aggregate:partition0   | COMPLETED
  702 | JOB_EXECUTION_ID=500 | aggregate:partition1   | FAILED
  703 | JOB_EXECUTION_ID=501 | aggregate:partition1   | COMPLETED
```

Answer the following:

1. How many JobInstances and how many JobExecutions are there?
2. Which record indicates the failed partition? Which fields help investigate the root cause?
3. On restart, why is there not necessarily a new StepExecution for `readTransactions`?
4. If `businessDate` stays the same but an identifying `run.id=987` is added, does it still belong to instance 100?
5. If a worker succeeds in sending an HTTP request and then hits a rollback, does metadata guarantee no duplicate send on the next run?
6. Can you conclude a job is alive solely from `STATUS=STARTED` and `LAST_UPDATED`?

**Guided answers:** (1) One instance, two executions; (2) `702`, inspect `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE`, and logs; (3) An already completed step may be skipped per the flow/restart policy; (4) No, those are different identifying params; (5) No, idempotency is required; (6) No, you must check processes and monitoring.

### Interview questions

- Why is `JobInstance = Job name + identifying JobParameters` important for restarts?
- Distinguish `ExecutionContext` of JobExecution vs. StepExecution in terms of when they are persisted.
- Why is `BATCH_JOB_EXECUTION_PARAMS` tied to execution while `JOB_KEY` resides on instance?
- What concurrency case does `VERSION` protect against, and what does it **not** protect against?
- Why is `ResourcelessJobRepository` unsuitable for multi-threaded partitioning or multi-machine jobs?
- When should you increase chunk size, when should you add metadata indexes, and when should you reduce the number of partitions?
- What should you check before deleting metadata of completed jobs?

## Official references

1. [Spring Batch 6.0 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html): six-table structure, `VERSION`, counters, indexes, and schema scripts.
2. [Spring Batch 6.0 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/6.0/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, `JobParameters`, and `ExecutionContext`.
3. [Spring Batch 6.0 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/6.0/job/configuring-repository.html): JDBC, MongoDB, resourceless, prefix, and transaction isolation.
4. [Spring Batch 6.0 — Batch Infrastructure Configuration](https://docs.spring.io/spring-batch/reference/6.0/job/configuring-infrastructure.html): resourceless default and infrastructure configuration.
5. [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): metadata in parallel steps, partitioning, and remote processing.
6. [Spring Batch 6.0 — Common Batch Patterns](https://docs.spring.io/spring-batch/reference/6.0/common-patterns.html): saving and promoting `ExecutionContext` across steps.
7. [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): configuring JDBC metadata in Spring Batch 5.x.

**Mindset to keep during implementation:** metadata is *technical evidence of progress and run history*, enabling Spring Batch to coordinate restarts and parallel units of work. Architectural quality still depends on defining proper JobInstances, consistent checkpoints, durable storage, and business data that can be safely reprocessed.
