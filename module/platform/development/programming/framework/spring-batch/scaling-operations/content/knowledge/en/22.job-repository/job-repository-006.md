# Database Schema for Batch Metadata in Spring Batch JobRepository

## 1. Why does Spring Batch need a metadata schema?

Suppose the `importOrders` job processes 10 million orders, running across 16 partitions on four machines. After four hours, one worker loses its database connection. To restart without re-reading all the data, the system needs to know: **which job run is this, which step is running, how many items were read/written, which partitions completed, and where is the latest checkpoint?**

Spring Batch stores this information in **JobRepository**. When using a JDBC-backed repository, data is persisted in a **set of metadata tables** (prefixed with `BATCH_` by default). These are not business data tables like `orders`, `payment`, or `inventory`. They are the ledger recording job/step lifecycles and state required for restarts.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, the goal is to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource limits. **A correct, durable metadata schema accessed consistently by multiple nodes is the foundation that makes scaling strategies safely recoverable.**

After this lesson, you will be able to:

- Diagram the relationships among the six core metadata tables and three ID-generating sequences in Spring Batch 5.x.
- Distinguish `JobInstance`, `JobExecution`, `JobParameters`, `StepExecution`, and both scopes of `ExecutionContext`.
- Understand `VERSION`/optimistic locking, counters, statuses, and checkpoints when multiple workers update the repository.
- Initialize and upgrade the schema accurately by version using SQL scripts or controlled migrations.
- Write SQL queries to inspect failed jobs, stalled partitions, step performance, context, and repository-related errors.
- Recognize when metadata tables alone are insufficient to prove that business effects occurred exactly once.

> **Version note:** examples focus on **Spring Batch 5.2.x** with **JDBC JobRepository**, Spring Boot 3.x, and Java 17+. Spring Batch 6.x may change components/DDL, and some other backends do not use these JDBC tables. Always take the script matching the **exact Spring Batch version + exact database vendor** when deploying.

## 2. Distinguishing three key identities

Before reading the tables, distinguish three concepts often loosely referred to as "job":

| Object | One-sentence description | Example |
| --- | --- | --- |
| `Job` | Workflow definition in code | Bean `importOrders` |
| `JobInstance` | **A logical entity** of a job: job name plus the set of **identifying JobParameters** | `importOrders` with `businessDate=2026-11-26` |
| `JobExecution` | **One run attempt** of a `JobInstance` | First run `FAILED`, restart run `COMPLETED` |
| `StepExecution` | One execution of a step within a `JobExecution` | `workerStep:partition0004`, `READ_COUNT=4500` |

For example, `importOrders(businessDate=2026-11-26)` runs at 01:00 and fails; relaunching with the exact same identifying parameters at 02:00 creates a **new JobExecution** normally belonging to the **existing JobInstance**.

```text
Job definition: importOrders
  JobInstance 501  [businessDate = 2026-11-26, identifying]
    JobExecution 901  -> FAILED
      StepExecution 2010 -> COMPLETED (loadManifest)
      StepExecution 2011 -> FAILED    (workerStep:partition0004)
    JobExecution 902  -> COMPLETED  (restart)
      StepExecution ...  -> steps/partitions that need to rerun
  JobInstance 502  [businessDate = 2026-11-27, identifying]
    JobExecution 903  -> ...
```

A `requestId` or `runTimestamp` marked **identifying** that changes on every launch creates a **different JobInstance**, preventing the system from restarting the previous instance. Conversely, reusing the same identifying parameters for a genuinely new business run may be rejected as an already completed job. Identity rules must come from business semantics rather than picking whatever value is easiest to generate.

## 3. The six core tables and their relationships

The Spring Batch 5.2 JDBC metadata schema has **six core tables**. The names below assume the default `BATCH_` prefix.

```mermaid
erDiagram
    BATCH_JOB_INSTANCE ||--o{ BATCH_JOB_EXECUTION : "one instance has many attempts"
    BATCH_JOB_EXECUTION ||--o{ BATCH_JOB_EXECUTION_PARAMS : "holds parameters"
    BATCH_JOB_EXECUTION ||--o| BATCH_JOB_EXECUTION_CONTEXT : "job context"
    BATCH_JOB_EXECUTION ||--o{ BATCH_STEP_EXECUTION : "runs steps"
    BATCH_STEP_EXECUTION ||--o| BATCH_STEP_EXECUTION_CONTEXT : "step context"

    BATCH_JOB_INSTANCE {
        BIGINT JOB_INSTANCE_ID PK
        BIGINT VERSION
        VARCHAR JOB_NAME
        VARCHAR JOB_KEY
    }
    BATCH_JOB_EXECUTION {
        BIGINT JOB_EXECUTION_ID PK
        BIGINT JOB_INSTANCE_ID FK
        BIGINT VERSION
        VARCHAR STATUS
        TIMESTAMP CREATE_TIME
        TIMESTAMP START_TIME
        TIMESTAMP END_TIME
    }
    BATCH_JOB_EXECUTION_PARAMS {
        BIGINT JOB_EXECUTION_ID FK
        VARCHAR PARAMETER_NAME
        VARCHAR PARAMETER_TYPE
        VARCHAR PARAMETER_VALUE
        CHAR IDENTIFYING
    }
    BATCH_STEP_EXECUTION {
        BIGINT STEP_EXECUTION_ID PK
        BIGINT JOB_EXECUTION_ID FK
        VARCHAR STEP_NAME
        BIGINT VERSION
        BIGINT READ_COUNT
        BIGINT WRITE_COUNT
        BIGINT COMMIT_COUNT
        VARCHAR STATUS
    }
    BATCH_JOB_EXECUTION_CONTEXT {
        BIGINT JOB_EXECUTION_ID PK
        VARCHAR SHORT_CONTEXT
        TEXT SERIALIZED_CONTEXT
    }
    BATCH_STEP_EXECUTION_CONTEXT {
        BIGINT STEP_EXECUTION_ID PK
        VARCHAR SHORT_CONTEXT
        TEXT SERIALIZED_CONTEXT
    }
```

The diagram shows **logical relationships**. The `o|` notation for context indicates that a context row may not exist yet at a given lifecycle moment, while during normal repository persistence there is **one context row per execution**. Some database configurations and versions have minor differences in data types, constraints, and indexes.

| Table | Identifier / link keys | Purpose |
| --- | --- | --- |
| `BATCH_JOB_INSTANCE` | PK `JOB_INSTANCE_ID` | Logical job identity by `JOB_NAME` and `JOB_KEY` |
| `BATCH_JOB_EXECUTION` | PK `JOB_EXECUTION_ID`, FK `JOB_INSTANCE_ID` | Execution attempt, status, timestamps, exit code, and version |
| `BATCH_JOB_EXECUTION_PARAMS` | FK `JOB_EXECUTION_ID`; sample scripts usually declare no separate PK | Parameter names/types/values and `IDENTIFYING` flag |
| `BATCH_STEP_EXECUTION` | PK `STEP_EXECUTION_ID`, FK `JOB_EXECUTION_ID` | Step progress: read/write/filter/skip/commit/rollback/status |
| `BATCH_JOB_EXECUTION_CONTEXT` | PK/FK `JOB_EXECUTION_ID` | State/checkpoint at job execution level |
| `BATCH_STEP_EXECUTION_CONTEXT` | PK/FK `STEP_EXECUTION_ID` | State/checkpoint at step execution level |

**There is no default `BATCH_CHUNK` table** recording every processed chunk. Spring Batch stores **aggregated progress and checkpoints** per `StepExecution`, not a standard metadata row for every item, chunk, or message.

## 4. `BATCH_JOB_INSTANCE`: the same job can have multiple instances

Important columns:

- `JOB_INSTANCE_ID`: primary key, assigned by the repository from a sequence/incrementer.
- `JOB_NAME`: name of the `Job`.
- `JOB_KEY`: key computed by `JobKeyGenerator` from **identifying JobParameters**; not a hand-concatenated job name.
- `VERSION`: supports optimistic locking when the framework updates the entity.

Logical identity is typically looked up via **`JOB_NAME` + `JOB_KEY`**. This is why designing `JobParameters` properly is critical for restarts.

### 4.1. Identifying vs. non-identifying parameters

Suppose the `settleInvoices` job has:

| Parameter | Value | `IDENTIFYING` | Effect |
| --- | --- | --- | --- |
| `businessDate` | `2026-11-26` | `Y` | Distinguishes business date |
| `tenantId` | `7` | `Y` | Distinguishes tenant to process |
| `traceId` | `abc123` | `N` | Traces the execution, does not change JobInstance |
| `requestedBy` | `scheduler` | `N` | Operational metadata, does not change identity |

Two runs with different `traceId` values but the same identifying parameters do not automatically create a new JobInstance. If the job is already `COMPLETED` and completed instances are not re-runnable, the launcher may reject a launch with the same identity. **JobInstance is not something whose `JOB_KEY` you should arbitrarily edit to force a rerun.**

### 4.2. Risks around identifying keys

Never manually edit `JOB_KEY` in the DB to "unlock" a job. Doing so breaks consistency across the instance table, parameters table, and execution history. If you need to reprocess a business operation for the same business date, use an intentional policy: restart a failed instance, create a new instance with an explicit valid version parameter, or manage reruns/compensation at the application layer.

When multiple schedulers/nodes launch the exact same instance concurrently, `JobRepository` transactions/isolation and database constraints prevent conflicting launches. Do not solve this with an in-memory mutex on a single node, because a multi-node cluster does not share that mutex.

## 5. `BATCH_JOB_EXECUTION`: history of execution attempts

Every time a job is launched or restarted, a `JobExecution` row is created linked to `JOB_INSTANCE_ID`. One JobInstance can have multiple JobExecutions.

| Column group | Typical columns | Meaning |
| --- | --- | --- |
| Identity | `JOB_EXECUTION_ID`, `JOB_INSTANCE_ID` | PK/FK linking to the job instance |
| Concurrency | `VERSION` | Optimistic locking version |
| Timestamps | `CREATE_TIME`, `START_TIME`, `END_TIME`, `LAST_UPDATED` | Lifecycle milestones |
| Status | `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE` | `BatchStatus` and exit outcome |

`STATUS` can be `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPING`, `STOPPED`, or other lifecycle states. `EXIT_CODE` comes from `ExitStatus`; it does not always match `STATUS`, because applications can set custom business exit codes.

`END_TIME IS NULL` while a job is actively running **is completely normal**. However, if the worker/manager crashed long ago while `STATUS` remains `STARTED` and `END_TIME` is null, investigate a **stale execution**. Never declare an execution stale from one column alone: combine heartbeat/host/process checks, `LAST_UPDATED` age, step progress, and broker/DB activity.

### 5.1. Example job history query

```sql
SELECT ji.JOB_NAME,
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
WHERE ji.JOB_NAME = :jobName
ORDER BY je.CREATE_TIME DESC, je.JOB_EXECUTION_ID DESC;
```

This is a **read-only observation query**, not metadata intervention. Use parameter binding for `:jobName`; never concatenate SQL strings from user input.

## 6. `BATCH_JOB_EXECUTION_PARAMS`: describing a run

In **Spring Batch 5.x**, the parameters table contains:

```text
JOB_EXECUTION_ID
PARAMETER_NAME
PARAMETER_TYPE
PARAMETER_VALUE
IDENTIFYING
```

`PARAMETER_TYPE` stores the fully qualified Java type name such as `java.lang.String` or `java.lang.Long`; `PARAMETER_VALUE` stores the converted string representation. The `IDENTIFYING` flag indicates whether the parameter contributes to `JobInstance` identity. A JobExecution has **0..n** parameter rows; Spring Batch 5.2 sample scripts do not require a separate PK on each parameter row.

**4.x → 5.x migration warning:** do not treat old documentation describing `TYPE_CD`, `KEY_NAME`, `STRING_VAL`, `DATE_VAL`, `LONG_VAL`, or `DOUBLE_VAL` as the current Batch 5 schema. Spring Batch 5 changed how job parameters are stored, so **you must run DDL migrations along the actual upgrade path** before starting the new application.

### 6.1. Reading parameters of a job execution

```sql
SELECT PARAMETER_NAME,
       PARAMETER_TYPE,
       PARAMETER_VALUE,
       IDENTIFYING
FROM BATCH_JOB_EXECUTION_PARAMS
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY PARAMETER_NAME;
```

Never manually change `IDENTIFYING` or `PARAMETER_VALUE` on historical rows to "move an instance to another job." `JOB_KEY` in `BATCH_JOB_INSTANCE` was already computed from the identifying parameters; editing one table in isolation creates inconsistencies unsupported by the framework.

## 7. `BATCH_STEP_EXECUTION`: per-step status and counters

`StepExecution` is the single most important object when investigating why a job is slow, rolling back, or failing to restart properly.

Common columns:

| Group | Columns | Meaning |
| --- | --- | --- |
| Identity | `STEP_EXECUTION_ID`, `STEP_NAME`, `JOB_EXECUTION_ID` | Step execution ID, step name, link to JobExecution |
| Optimistic lock | `VERSION` | Increments on update; detects conflicting metadata writes |
| Status | `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE` | Running, completed, or failed |
| Timestamps | `CREATE_TIME`, `START_TIME`, `END_TIME`, `LAST_UPDATED` | Lifecycle milestones and latest update time |
| Transaction counts | `COMMIT_COUNT`, `ROLLBACK_COUNT` | Commits/rollbacks recorded by Spring Batch |
| Item counts | `READ_COUNT`, `WRITE_COUNT`, `FILTER_COUNT` | Items read, written, and filtered |
| Skips | `READ_SKIP_COUNT`, `PROCESS_SKIP_COUNT`, `WRITE_SKIP_COUNT` | Items skipped at each stage |

`STEP_NAME` is the step name **within a JobExecution**; with partitioning you may see `workerStep:partition0003`. Many distinct partition/worker step executions can belong to the same job execution and share the repository schema.

**Do not interpret `WRITE_COUNT` as the number of SQL rows modified.** An `ItemWriter` may write to multiple tables, modify zero rows if data already exists, or trigger side effects outside the DB. `WRITE_COUNT` is a logical Batch metric; reconciling target data requires a separate check.

### 7.1. Inspecting steps of a run

```sql
SELECT STEP_EXECUTION_ID,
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
       LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY START_TIME, STEP_EXECUTION_ID;
```

In **remote partitioning**, the manager can create many worker `StepExecution` records; metadata shows which partitions completed, failed, or are still running. In **remote chunking**, the manager owns the primary step and receives `ChunkResponse` messages from workers; there is not a separate JDBC `StepExecution` per message or worker process by default.

### 7.2. Calculating per-step throughput

For a completed step, you can estimate items/sec from the metrics:

\[
\operatorname{itemPerSecond} \approx
\frac{\operatorname{WRITE\_COUNT}}
{\operatorname{END\_TIME}-\operatorname{START\_TIME}}
\]

In PostgreSQL, you can query:

```sql
SELECT STEP_NAME,
       READ_COUNT,
       WRITE_COUNT,
       EXTRACT(
         EPOCH FROM (END_TIME - START_TIME)
       ) AS elapsed_seconds,
       ROUND(
         WRITE_COUNT::numeric
         / NULLIF(
             EXTRACT(EPOCH FROM (END_TIME - START_TIME)), 0
           ),
         2
       ) AS written_items_per_second
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND END_TIME IS NOT NULL
  AND START_TIME IS NOT NULL;
```

This is **average throughput over elapsed time**, not an isolated measure of CPU, serialization, database commits, or network latency. With `parallel steps` or concurrent partitions, summing all worker durations to deduce job wall-clock duration is wrong because execution windows overlap.

### 7.3. When counters and status do not reflect the latest write

Metadata is normally updated at checkpoint/chunk-commit points or step state transitions, **not after every individual business SQL statement**. A process crash between a business commit and metadata persistence can leave discrepancies. On retry/restart, never rely solely on `WRITE_COUNT` to decide whether a payment was debited once: you need business idempotency/auditing.

## 8. The two `ExecutionContext` tables: foundation for checkpoints and restarts

### 8.1. Job context vs. step context

| Table | Primary key / FK | What state does it hold? |
| --- | --- | --- |
| `BATCH_JOB_EXECUTION_CONTEXT` | `JOB_EXECUTION_ID` | Per-job-execution data, e.g., manifest ID, watermark, or inter-step state |
| `BATCH_STEP_EXECUTION_CONTEXT` | `STEP_EXECUTION_ID` | Reader position, writer state, partition bounds, or cursors/checkpoints needed for restart |

Each table normally has three key columns:

```text
<JOB_EXECUTION_ID or STEP_EXECUTION_ID>
SHORT_CONTEXT       -- short representation
SERIALIZED_CONTEXT  -- full serialized context payload, LOB/TEXT depending on DB
```

**`ExecutionContext` is not a per-key-per-row table** in the default JDBC schema. It is a map serialized by Spring Batch and stored in the context row of the corresponding execution. Consequently, do not treat `SHORT_CONTEXT` as universal JSON and edit individual keys with ad-hoc SQL.

### 8.2. How are reader checkpoints stored?

Suppose a reader processes a file chunk-by-chunk:

```java
@Bean
@StepScope
public FlatFileItemReader<OrderLine> reader(
        @Value("#{jobParameters['sourceFile']}") Resource resource) {
    return new FlatFileItemReaderBuilder<OrderLine>()
            .name("orderLineReader")
            .resource(resource)
            .delimited()
            .names("orderId", "amount")
            .fieldSetMapper(fs -> new OrderLine(
                    fs.readLong("orderId"),
                    fs.readBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

Required classes/imports for this example: `org.springframework.batch.item.file.FlatFileItemReader`, `FlatFileItemReaderBuilder`, `org.springframework.core.io.Resource`, `org.springframework.batch.core.configuration.annotation.StepScope`, and `@Value`/`@Bean`. `OrderLine` is an application-defined DTO record.

When a step uses an `ItemStream` reader, Spring Batch can write the reader position into `StepExecutionContext` at checkpoints; when restarting **the same JobInstance** with the same input source, the reader restores its position per framework policy.

**Two conditions determine restart accuracy:**

1. State is persisted to metadata and remains compatible with the reader/serializer on restart.
2. **The input set and ordering remain stable.** If the file was overwritten, re-sorted, or had rows deleted, the old positional checkpoint can point to different records.

`saveState(true)` alone does not guarantee accurate results if the source mutated. In a multi-threaded step, a stateful reader used concurrently also requires evaluating **thread safety and checkpoint correctness**—never assume `@StepScope` automatically eliminates shared-state races within the same step execution.

### 8.3. Context in partitioning

The manager can populate a partition's context such as:

```java
ExecutionContext partitionContext = new ExecutionContext();
partitionContext.putLong("tenantId", 7L);
partitionContext.putLong("startInclusive", 2501L);
partitionContext.putLong("endExclusive", 5001L);
partitionContext.putString("snapshotId", "orders-2026-11-26-v1");
```

The `@StepScope` worker retrieves those values from `stepExecutionContext` and reads the assigned range. On job restart, if `partition0001` is suddenly assigned a different range, that partition's checkpoint/state becomes invalid. Therefore, **partition names, bounds, and snapshot ID must remain stable for a JobInstance**, or there must be a valid migration plan.

```java
@Bean
@StepScope
public JdbcCursorItemReader<Long> scopedIdReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['tenantId']}") Long tenantId,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {
    if (tenantId == null || start == null || end == null || end <= start) {
        throw new IllegalArgumentException("Invalid partition context");
    }
    return new JdbcCursorItemReaderBuilder<Long>()
            .name("scopedIdReader")
            .dataSource(dataSource)
            .sql("SELECT id FROM orders WHERE tenant_id = ? " +
                 "AND id >= ? AND id < ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, tenantId);
                ps.setLong(2, start);
                ps.setLong(3, end);
            })
            .rowMapper((rs, rowNum) -> rs.getLong(1))
            .saveState(true)
            .build();
}
```

This example shows how context is **consumed by a worker**; it does not define the manager `PartitionStep`, `Partitioner`, or business database schema. Metadata tables store the context, while querying the `orders` source remains the application's responsibility.

### 8.4. Serialized context should not hold large payloads or secrets

In Spring Batch 5.x, `DefaultExecutionContextSerializer` defaults to a **Base64** representation of serialized data. This is **not security encryption**. Do not store passwords, API tokens, PII, or lists of millions of items in `ExecutionContext`. Store **small, stable references** such as `manifestId` or `checkpointOffset`, keeping large payloads in separately managed storage.

When changing Java classes stored in the context, switching from Java serialization to JSON, or upgrading Spring Batch across major versions, **old contexts may fail to deserialize**. Always test restarting from old metadata in staging before upgrading.

Additionally, `SHORT_CONTEXT` has a character limit (sample schemas typically use ~2500). With multi-byte character sets, whether length is measured in **bytes or characters** depends on the DB/collation; align the JobRepository's `maxVarCharLength` with the actual column length. Do not widen the SQL column alone while forgetting serializer/DAO configuration and storage conventions.

### 8.5. Context is mutable state requiring consistency

`ExecutionContext` belongs to `StepExecution`/`JobExecution`; multiple workers must not treat it as an arbitrary shared global mutable map. In partitioning, each worker step owns its own context; when the manager aggregates results, Spring Batch coordinates via partitioning and repository contracts.

If two threads/processes edit the same execution context or step execution outside a designed concurrency protocol, updates can race, overwrite state, or trigger `OptimisticLockingFailureException`. Do not "fix" this by disabling optimistic locking.

## 9. Sequences and ID generation mechanisms

Three tables have numeric primary keys:

- `BATCH_JOB_INSTANCE.JOB_INSTANCE_ID`
- `BATCH_JOB_EXECUTION.JOB_EXECUTION_ID`
- `BATCH_STEP_EXECUTION.STEP_EXECUTION_ID`

In the Spring Batch 5.x JDBC schema, the framework uses **sequences/incrementers** to generate IDs. On DBs with native sequences like PostgreSQL, standard default names are:

```sql
-- PostgreSQL example: standard sequence names in the default JDBC schema.
SELECT nextval('BATCH_JOB_SEQ');
SELECT nextval('BATCH_JOB_EXECUTION_SEQ');
SELECT nextval('BATCH_STEP_EXECUTION_SEQ');
```

**This illustrates the ID allocation mechanism—never run it in production just to "check"** because `nextval` mutates sequence state. Use catalog queries or admin tools to verify existence/permissions when needed. PostgreSQL folds unquoted identifiers to lowercase by default, so account for case folding when querying system catalogs.

On MySQL and systems without native sequences, sample scripts may use **sequence-emulation tables** such as `BATCH_JOB_SEQ`, `BATCH_JOB_EXECUTION_SEQ`, and `BATCH_STEP_EXECUTION_SEQ`, each holding a counter value. These tables are **ID-generation infrastructure**, distinct from the six Batch domain metadata tables.

### 9.1. Why not replace them with auto-increment manually?

Spring Batch DAOs expect a `DataFieldMaxValueIncrementer` strategy matching the database and repository configuration. Changing the DDL to auto-increment/identity without adjusting DAO/incrementer configuration can cause duplicate-key errors, wrong ID retrieval, or missing-sequence errors.

**Never edit sequence values manually while jobs are running.** If restoring a database from backup where metadata tables exist but sequences are out of sync, plan a check/migration **while no writers are active**, then verify new IDs do not collide with existing PKs.

### 9.2. Common sequence errors

| Symptom | Possible cause |
| --- | --- |
| `relation "batch_job_seq" does not exist` | Schema/sequences not created, wrong `search_path`/prefix, different schema |
| `permission denied for sequence ...` | DB user granted table privileges but missing `USAGE`/`UPDATE` on sequences |
| `duplicate key value violates unique constraint` | Sequence restored below existing IDs, wrong incrementer config, manual metadata edits |
| Repository looks for `BATCH_*` despite `APP_*` DDL | Repository prefix and table creation script out of sync |
| MySQL missing counter row in sequence table | Initialization script incomplete or row deleted |

Never "fix" this by dropping and recreating metadata tables while jobs still need restarts.

## 10. `VERSION` and optimistic locking when multiple workers run concurrently

The `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, and `BATCH_STEP_EXECUTION` tables have a `VERSION` column. Spring Batch uses **optimistic locking** to detect two processes concurrently updating the same metadata object from stale state.

Logical concept (*illustrative* SQL, not a fixed DAO statement):

```sql
UPDATE BATCH_STEP_EXECUTION
SET STATUS = :newStatus,
    VERSION = VERSION + 1,
    LAST_UPDATED = :updatedAt
WHERE STEP_EXECUTION_ID = :stepExecutionId
  AND VERSION = :expectedVersion;
```

If the update affects **0 rows because the version changed**, the repository can throw `OptimisticLockingFailureException`. In a cluster, this signals a conflict or execution ownership bug; do not drop `VERSION` or run unguarded updates just to silence the exception.

### 10.1. One `JobExecution` or `StepExecution` must not have two arbitrary writers

Two workers processing **two distinct partition `StepExecution` records** is a valid pattern. Letting two workers edit the same `StepExecution` and `ExecutionContext` outside a framework-supported concurrency mechanism creates races.

For multi-threaded steps, verify thread safety of stateful readers/writers and checkpoints. For remote partitioning, manager and workers must clearly define who owns `StepExecution` status updates per contract. For remote chunking, the manager aggregates `ChunkResponse`; workers should not write directly into the manager's step metadata row unless the architecture explicitly specifies it.

### 10.2. Isolation when creating JobExecution

`JobRepository` executes metadata creation operations inside transactions. Spring Batch 5.2 lets you configure `isolationLevelForCreate`; the documented default is **`SERIALIZABLE`** to reduce collisions when two processes try to launch the same JobInstance.

This isolation level **is distinct from** the isolation of business transactions processing items. If you lower it to `READ_COMMITTED` or another level, test **two schedulers concurrently launching a job with identical identifying parameters** against your actual database.

Do not use a custom distributed lock as an unconditional substitute for JobRepository's constraints/transactions; if an additional coordinator is needed, preserve framework semantics.

## 11. Initializing the schema: use the right database and version script

The Spring Batch Core JAR bundles database-specific `schema-*.sql` scripts under `org/springframework/batch/core/`. These scripts set up tables, keys/constraints, and sequences/incrementers; official documentation also publishes **migration DDL** for changes across versions.

Do not copy DDL from an old blog post and adapt it for Batch 5.2 on PostgreSQL, MySQL, or Oracle merely by renaming column types. Differences can involve **sequences, timestamps, LOBs, collations, indexes, key generation**, and migration parameters.

### 11.1. Two common approaches

**Local/demo environments:** let Spring Boot initialize the metadata schema, e.g.:

```yaml
spring:
  batch:
    jdbc:
      initialize-schema: always
```

This assumes **Spring Boot** can auto-initialize the Spring Batch schema for the detected database. For embedded databases, Boot typically initializes by default; for real DBs, `always` can create tables at startup.

**Production:** typically set Boot's schema init to `never` and use **a controlled migration tool** (Flyway/Liquibase or a DBA deployment pipeline):

```yaml
spring:
  batch:
    jdbc:
      initialize-schema: never
```

Reason: if multiple manager/worker instances start simultaneously and run DDL themselves, they can race creating tables/sequences, fail with "already exists", or inadvertently modify the production schema. Migrations should run **once under control before rollout**, with backups, versioning, and post-upgrade verification.

`spring.batch.jdbc.initialize-schema` controls **Spring Batch metadata** initialization, distinct from `spring.sql.init.mode` for general SQL scripts. Never enable multiple initializers/Flyway/Liquibase targeting **the same** schema without explicit ordering and ownership.

### 11.2. Procedure with Flyway/Liquibase

A practical workflow:

1. **Pin versions** of Spring Batch, Spring Boot, and the database engine.
2. Extract the matching `schema-*.sql` script from the **exact Spring Batch Core version** and place required DDL into an initial migration (or use a baseline/migration if the DB already has data).
3. If upgrading from an older version, use the **migration scripts** in `org/springframework/batch/core/migration` and verify dependencies across steps.
4. Run the migration on staging containing a copy of **real metadata**, not just an empty DB.
5. Verify all six tables, sequences/incrementers, FKs/indexes, permissions, and readability of **old `ExecutionContext` rows**.
6. Stop or coordinate rollout so no node runs on **the old schema** while another node writes incompatible new-schema rows.
7. Only after migration succeeds should you start manager/worker nodes and test launches/restarts.

Never write a migration like `DROP TABLE BATCH_...; CREATE TABLE ...` when upgrading a schema with historical data. That wipes out identities and checkpoints of jobs needing restarts.

### 11.3. Checking schema existence in PostgreSQL

A read-only check:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name IN (
    'batch_job_instance',
    'batch_job_execution',
    'batch_job_execution_params',
    'batch_job_execution_context',
    'batch_step_execution',
    'batch_step_execution_context'
)
ORDER BY table_schema, table_name;
```

This example targets PostgreSQL, where unquoted identifiers are normalized to lowercase. Adjust if using another schema or quoted identifiers. If a table is missing, **do not recreate individual tables from memory**; inspect migration history and scripts for your exact version.

To inspect native sequences:

```sql
SELECT sequence_schema, sequence_name
FROM information_schema.sequences
WHERE sequence_name IN (
    'batch_job_seq',
    'batch_job_execution_seq',
    'batch_step_execution_seq'
)
ORDER BY sequence_schema, sequence_name;
```

This query does not invoke `nextval`, so it does not alter sequence state.

### 11.4. Items to confirm with the DBA

| Item | Verification question |
| --- | --- |
| Database/schema | Is the app connecting to the right metadata schema or using the wrong `search_path`? |
| DDL version | Which Spring Batch release did the script come from, and were all migrations applied? |
| Owner/grants | Does the job user have appropriate `SELECT/INSERT/UPDATE` on tables and sequence usage privileges? |
| Isolation/locks | Can the DB sustain the concurrent manager and partition count? |
| Charset/LOB | Can `EXIT_MESSAGE` and `SERIALIZED_CONTEXT` store UTF-8 / long text cleanly? |
| Backup/restore | Are both metadata and business data backed up consistently for recovery? |
| Retention | Which JobInstances have been verified safe to delete/archive? |

## 12. Configuring JobRepository, prefix, and DataSource

In Spring Batch 5.2, the repository can be configured with `@EnableBatchProcessing`:

```java
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableBatchProcessing(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTransactionManager",
        tablePrefix = "BATCH_",
        isolationLevelForCreate = "SERIALIZABLE"
)
public class BatchInfrastructureConfiguration {
    // batchDataSource and batchTransactionManager beans
    // are configured separately in the application.
}
```

This is an example of **direct Spring Batch configuration**; `batchDataSource`/`batchTransactionManager` must actually exist. In Spring Boot 3.x, if you rely on Boot's Batch auto-configuration, **do not blindly add `@EnableBatchProcessing` just to "enable batch"**: the annotation can make Boot back off from parts of Batch auto-configuration. Pick **one configuration strategy** and verify the actual beans.

### 12.1. Prefix is configurable, column names are not

The default prefix is `BATCH_`. When configuring `tablePrefix = "APP_"`, the repository looks for `APP_JOB_INSTANCE`, `APP_JOB_EXECUTION`, `APP_STEP_EXECUTION`, etc. **Only the prefix is configurable in standard naming**; you cannot rename `STEP_EXECUTION_ID` to `ID` and expect framework DAOs to adapt automatically.

If targeting a specific PostgreSQL schema, the prefix can be `app_batch.BATCH_` in the corresponding configuration so the repository queries `app_batch.BATCH_JOB_EXECUTION`. However, DDL, sequences, permissions, and JDBC `search_path` must all align. **Changing the prefix in app config without creating matching tables/sequences causes runtime failures.**

### 12.2. Metadata DB and business DB can be separate

A common architecture:

```text
Manager / workers
    |
    +-- JobRepository DataSource --> database batch_metadata
    |
    +-- Business DataSource -----> database order_service
```

This separates load and privileges, but the metadata write transaction and business data update transaction **are not automatically atomic across separate resources**. A worker can commit to the business DB and crash before updating the repository. On restart, a chunk may rerun. You need **idempotency per logical operation**, not merely trusting commit counts from `BATCH_STEP_EXECUTION`.

With remote partitioning, processes must share and see **the same logical JobRepository** (or a supported consistent metadata mechanism). If each worker uses its own in-memory H2 metadata DB, the manager cannot rely on a shared repository to coordinate/restart distributed steps.

In remote chunking, the manager normally holds job/step metadata; workers receive `ChunkRequest` and return `ChunkResponse`, without each worker getting its own JDBC `StepExecution` by default. Even so, **request/reply handling and business transactions** still need their own durability outside metadata.

### 12.3. Do not use H2 in-memory for distributed production metadata

In-memory H2 is convenient for tests. However, two JVMs with separate `jdbc:h2:mem:...` databases do not share repository data. For multi-node workloads and crash recovery, metadata must live in **durable, backed-up storage suited for concurrency** and genuinely accessible to every participating node by design.

## 13. Designing indexes for lookup and concurrency

Spring Batch JDBC metadata DAOs typically query by:

- `JOB_NAME` and `JOB_KEY` to find a JobInstance at launch;
- `JOB_INSTANCE_ID` to look up JobExecutions;
- `JOB_EXECUTION_ID` and `STEP_NAME` to find a StepExecution;
- primary key and `VERSION` when updating an execution.

The 5.2 schema documentation notes that **sample DDL does not pre-select every index suitable for every workload**. A real DB may already have unique constraints/indexes from scripts or custom migrations. Check `EXPLAIN`, existing indexes, query frequency, and write overhead before adding new ones.

### 13.1. Candidate indexes for PostgreSQL

```sql
-- Example potentially helpful indexes; apply only after
-- checking existing constraints/indexes and query plans.
CREATE INDEX IF NOT EXISTS IDX_BJI_JOBNAME_JOBKEY
  ON BATCH_JOB_INSTANCE (JOB_NAME, JOB_KEY);

CREATE INDEX IF NOT EXISTS IDX_BJE_JOB_INSTANCE
  ON BATCH_JOB_EXECUTION (JOB_INSTANCE_ID);

CREATE INDEX IF NOT EXISTS IDX_BSE_JOB_EXEC_STEP
  ON BATCH_STEP_EXECUTION (JOB_EXECUTION_ID, STEP_NAME);

CREATE INDEX IF NOT EXISTS IDX_BJEP_JOB_EXECUTION
  ON BATCH_JOB_EXECUTION_PARAMS (JOB_EXECUTION_ID);
```

These statements are **optimization candidates**, not mandatory migrations or a universal standard index set. In particular, if a unique index already exists on `(JOB_NAME, JOB_KEY)`, adding a duplicate index wastes disk space and write overhead. On high-traffic production tables, `CREATE INDEX` can lock or stall writes; PostgreSQL offers `CREATE INDEX CONCURRENTLY` where appropriate, though it must run outside normal transactional migrations and have a rollback plan.

An index on `VERSION` alone rarely helps `STEP_EXECUTION_ID = ? AND VERSION = ?` updates, because looking up by primary key `STEP_EXECUTION_ID` already narrows to at most one row. Avoid blindly indexing every column that appears in a `WHERE` clause.

### 13.2. Do not turn the metadata DB into a bottleneck

If a job creates hundreds of thousands of partitions or uses an overly small chunk size, `StepExecution` creation/updates, metadata transactions, and index writes can surge. Before increasing `gridSize` or worker count, measure:

- Step executions created per minute and metadata commit rate;
- `INSERT/UPDATE` latency on `BATCH_STEP_EXECUTION`;
- Lock waits, deadlocks, and optimistic locking conflicts;
- Connection pools for both batch metadata and business DBs;
- Table/context growth, I/O, and backup duration;
- Dashboard/monitoring queries competing with DAOs.

Never scale concurrency unboundedly and assume every `OptimisticLockingFailureException` stems from a missing index. Often the root cause is ownership conflict on the same StepExecution, reader thread-safety bugs, or duplicate processes running the same JobInstance.

## 14. Diagnostic queries when jobs fail or run distributed

Queries in this section are **read-only**, assuming the default `BATCH_` schema. Adjust for your system's prefix/schema and DB vendor.

### 14.1. Finding JobExecutions stuck in `STARTED`

PostgreSQL example with a 30-minute threshold:

```sql
SELECT ji.JOB_NAME,
       je.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.START_TIME,
       je.LAST_UPDATED,
       CURRENT_TIMESTAMP - je.LAST_UPDATED AS metadata_age
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
  AND je.LAST_UPDATED < CURRENT_TIMESTAMP - INTERVAL '30 minutes'
ORDER BY je.LAST_UPDATED;
```

**Never manually set `STATUS = 'FAILED'` on returned rows.** A job without recent updates may be executing a long tasklet, reading a huge chunk, or timing out before transaction completion; the repository is not a per-second heartbeat. Cross-check the scheduler, logs, processes/containers, DB/broker activity, and Batch control APIs before executing any recovery procedure.

### 14.2. Finding failed steps/partitions in a run

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       LEFT(EXIT_MESSAGE, 500) AS exit_preview,
       READ_COUNT,
       WRITE_COUNT,
       ROLLBACK_COUNT,
       LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STATUS IN ('FAILED', 'STOPPING', 'STOPPED', 'UNKNOWN')
ORDER BY STEP_NAME;
```

`LEFT` is supported in PostgreSQL and several other DBs; adjust string truncation per vendor. With partitioning, names like `workerStep:partition0001` pinpoint the failed partition. However, **partition counts can be large**, so use pagination/limits and add monitoring indexes if needed.

### 14.3. Load distribution across partitions

```sql
SELECT STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       EXTRACT(
         EPOCH FROM (COALESCE(END_TIME, CURRENT_TIMESTAMP) - START_TIME)
       ) AS elapsed_seconds
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STEP_NAME LIKE 'workerStep:%'
ORDER BY READ_COUNT DESC, STEP_NAME;
```

For example, partitions showing wildly uneven `READ_COUNT` values despite an even `gridSize` may indicate sparse ID ranges, data skew, worker timeouts, or varying item complexity. Metadata reveals **symptoms**, not a replacement for measuring CPU, DB lock waits, or I/O per worker.

### 14.4. Analyzing restart history of a JobInstance

```sql
SELECT JOB_EXECUTION_ID,
       CREATE_TIME,
       START_TIME,
       END_TIME,
       STATUS,
       EXIT_CODE
FROM BATCH_JOB_EXECUTION
WHERE JOB_INSTANCE_ID = :jobInstanceId
ORDER BY JOB_EXECUTION_ID;
```

If an instance shows `FAILED` followed by `COMPLETED` in a later execution, that history matches a proper restart. If each attempt creates a **new JobInstance**, inspect `BATCH_JOB_EXECUTION_PARAMS` and how the application sets identifying JobParameters; never try to "merge" instances by editing FKs in the DB.

### 14.5. Checking referential integrity when manual edits are suspected

Official schemas normally enforce FKs, but if a legacy DB dropped constraints or had an incomplete migration, you can check:

```sql
-- JobExecution missing parent JobInstance:
SELECT je.JOB_EXECUTION_ID, je.JOB_INSTANCE_ID
FROM BATCH_JOB_EXECUTION je
LEFT JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID IS NULL;

-- StepExecution missing parent JobExecution:
SELECT se.STEP_EXECUTION_ID, se.JOB_EXECUTION_ID
FROM BATCH_STEP_EXECUTION se
LEFT JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID IS NULL;
```

Expected result is **empty**. If orphan rows exist, investigate backups/migrations/direct DB access before fixing. Never delete child rows while jobs are still running, as that can destroy checkpoints and corrupt restarts.

## 15. The metadata schema is not a business transaction log

A dangerous misconception is: "`STATUS=COMPLETED` or `WRITE_COUNT=1000` means 1,000 payments were recorded exactly once." In reality:

- `WRITE_COUNT` measures items the Batch writer reported writing under step semantics.
- A worker can commit to the business DB and crash **before metadata/reply is persisted**.
- JMS can redeliver the same request, re-executing business logic.
- A completed step can still produce wrong target data if the writer has a bug, SQL omits a tenant filter, or an out-of-transaction side effect fires twice.

Therefore, proving **exactly-once business effects** requires an idempotency/operation ledger table, unique keys, an outbox, or proper business reconciliation. JobRepository stores Batch state and aids recovery; it does not replace business database constraints.

### 15.1. Example failure window between business DB and metadata

```text
T1  Worker receives chunk of 100 items.
T2  Worker COMMITS 100 changes to business DB.
T3  Process crashes before checkpoint/ChunkResponse completes.
T4  JobRepository does not yet reflect all 100 items.
T5  Job restarts and may reprocess the work.
T6  If the writer is not idempotent, the business effect applies twice.
```

Every metadata table can be **accurate** given what it received; the discrepancy still arises because the business DB and repository live in different transactions. The fix is proper transaction/idempotency design and recovery, **not setting `WRITE_COUNT=100` with manual SQL**.

### 15.2. Shared DataSource case

If the worker step uses **the same DataSource and one transaction manager** so business writes + metadata updates genuinely participate in the same local transaction, certain failure windows shrink. Even then, verify repository configuration, propagation, connections, transaction boundaries, skip/retry behavior, and reader state. Never infer from "same JDBC URL" that every action automatically lives in the same database transaction.

### 15.3. Separate DataSource case

If the metadata DB and business DB are separate, **idempotent retry** is usually required. Key operations by stable logical work identity rather than just `STEP_EXECUTION_ID`, because a partition can receive a new StepExecution on restart. For external APIs, combine an idempotency token/ledger or saga/compensation when atomic transactions are impossible.

## 16. Long-term retention, archiving, and metadata cleanup

Batch metadata grows with every JobExecution and StepExecution, especially when partitioning creates many partitions. If a job creates 10,000 partitions per day, after 100 days there can be **one million step execution rows** excluding context, parameters, and restart history.

Metadata should not grow without bound, yet **it must not be deleted recklessly** because:

1. `JobRepository` uses `JobInstance` to tell whether a job has run and its completion status.
2. `ExecutionContext` is needed to restore cursors/partitions after failures.
3. `JobExecution`/`StepExecution` history is needed for audits, SLAs, incident support, and tracing.
4. Tables have FKs: deleting parents before children fails constraint checks.
5. Purging running or restart-eligible instances prevents Batch from recognizing prior progress.

### 16.1. Retention by status and regulatory requirements

Sample policy:

| Category | Retention approach |
| --- | --- |
| Jobs currently `STARTING`/`STARTED`/`STOPPING` | Do not archive/delete |
| Jobs `FAILED` or `STOPPED` within restart window | Keep full instance, executions, contexts, and parameters |
| Jobs `COMPLETED`, business-reconciled | Eligible for archiving per retention and history policy |
| Instances needed for audit/compliance | Retain per dedicated policy even after completion |
| Test/dev environments | Can be purged more frequently, strictly isolated from production |

**There is no single default retention period for every system.** If schedulers, dashboards, or reporting pipelines still read historical metadata, align the archiving policy accordingly.

### 16.2. How to archive safely

1. Select **JobInstances approved** for archiving (do not merely filter executions by old `END_TIME`).
2. Confirm no jobs/steps are still running and no requests/replies/partitions remain unreconciled.
3. Back up or copy all related tables into a verified archive store.
4. When deleting from the active DB, respect FKs and order: **contexts/parameters/step rows first, job executions next, job instances last**; design batch transactions suited to DB and volume.
5. Verify JobRepository continues working after cleanup and restartable jobs remain unaffected.

Never run a raw `DELETE FROM BATCH_JOB_INSTANCE WHERE ...` script directly against production. Deleting a JobInstance erases its identity, causing a subsequent run of an old period to look like a **brand-new job** and re-trigger business effects.

### 16.3. Restoring from backup must be consistent

Restoring only the metadata database to an earlier point while the business DB holds newer data can rewind checkpoints and trigger replays. Restoring both systems requires a **consistency point** or protective reconciliation/idempotency procedures.

If restoring tables whose primary keys come from sequences/incrementers, verify the next sequence value does not collide with restored IDs. Adjust sequences only while metadata writers are stopped and with a migration/rollback plan.

## 17. Metadata security and access control

Job parameters, `EXIT_MESSAGE`, and `ExecutionContext` can contain **customer names, file paths, internal URLs, exception stack traces, or sensitive data** if applications log carelessly.

Recommendations:

- Never store secrets, API tokens, passwords, or large PII payloads in `JobParameters` or `ExecutionContext`. If referencing a secret, store a secret-store reference ID.
- Grant DB privileges by role: the application needs repository write access, observability tools normally only need `SELECT`, and migrations hold DDL rights in a separate pipeline.
- Use TLS to the DB, encryption-at-rest/backup encryption matching sensitivity, and audit access to metadata tables.
- Do not expose full `EXIT_MESSAGE`/serialized context to every dashboard user, as stack traces can leak internal details.
- Check charset/encoding and column lengths for `EXIT_MESSAGE` and `SHORT_CONTEXT` with Vietnamese/Unicode text.
- Never expose admin endpoints that directly edit `BATCH_*` tables to "requeue" jobs without controls.

The six tables are not an authorization boundary. If multiple tenants share a repository, `JOB_NAME`/JobParameters can filter reports, but an explicit **access control** layer is still required; do not treat a `tenantId` parameter as automatic query isolation.

## 18. Schema and JobRepository troubleshooting table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `relation "batch_job_instance" does not exist` | Script not run, wrong DB/schema/`search_path`, prefix mismatch | Verify actual DataSource, schema, migration history, and `tablePrefix` |
| `Table '...BATCH_JOB_EXECUTION' doesn't exist` | MySQL metadata not initialized or wrong catalog | Apply compatible `schema-mysql.sql`/migration |
| `relation "batch_job_seq" does not exist` | Missing sequence or prefix/schema mismatch | Check sequence catalog and naming/incrementer config |
| `permission denied for sequence` | Job DB user lacks sequence privileges | DBA grants least-privilege access on schema/sequences |
| Duplicate `JOB_INSTANCE_ID`/`STEP_EXECUTION_ID` | Sequence restored wrongly, wrong incrementer, or manual ID insert | Stop writers, compare max ID vs. sequence, run controlled migration |
| `BadSqlGrammarException` on `BATCH_JOB_EXECUTION_PARAMS` | 4.x schema with Batch 5.x runtime | Run 4→5 migration; verify `PARAMETER_NAME/TYPE/VALUE` columns |
| `JobInstanceAlreadyCompleteException` | Relaunching same identifying parameters of a completed instance | Decide whether this is a restart or business rerun; never edit `JOB_KEY` directly |
| `JobExecutionAlreadyRunningException` | Unfinished execution exists or launch collision | Verify live processes, real status, and restart policy |
| `OptimisticLockingFailureException` | Two threads/nodes updating same execution or stale version | Check ownership, thread safety, duplicate workers/launches, transaction boundaries |
| `Cannot deserialize ExecutionContext` or class error | Serializer/classpath/context format changed since save | Check versions/serializer; test in staging on old metadata snapshot |
| `Data too long for column EXIT_MESSAGE` | VARCHAR too short or multi-byte encoding | Check schema charset, `maxVarCharLength`, message logging strategy |
| Job resumes at wrong line after restart | Input mutated, checkpoint missing/wrong, or new JobInstance | Check input snapshot, identifying params, context, and reader state |
| Job stays `STARTED` with null `END_TIME` | Process crashed or long tasklet has not updated metadata | Cross-check health/DB/broker/logs; follow controlled recovery runbook |
| Throughput drops with many partitions | Metadata DB/pool/indexes/business DB bottlenecked | Measure commit latency, lock waits, indexes, gridSize/chunk size, and workers |
| Dashboard shows fewer steps than expected | Query filtering wrong JobExecution ID, partition not started or skipped | Verify step names, flow status, and exact JobExecution |
| Job history lost after cleanup | Deleted metadata still needed for restart or purged by timestamp indiscriminately | Restore backup, reconcile business data; design retention by JobInstance |

### 18.1. Non-destructive investigation method

When an error involving `BATCH_*` occurs:

1. **Confirm the right DB:** connection URL, schema/catalog, user, prefix, and running Spring Batch version.
2. **Read metadata:** inspect `JobInstance`, `JobExecution`, `StepExecution` rows, needed contexts, and log time windows.
3. **Check infrastructure:** schema/sequences/permissions, migrations, indexes, transaction isolation, and pools.
4. **Determine business state:** target data, operation ledger/idempotency, in-flight broker requests/replies.
5. **Choose recovery:** restart the proper JobInstance if valid, or follow a defined rerun/compensation workflow.

Never manually alter `STATUS`, `VERSION`, `WRITE_COUNT`, or serialized context to "get past an error" before understanding real state. These fields are interdependent, and isolated edits usually mask the root cause.

## 19. Practicing schema tests in a scale-out environment

The following tests require **a dedicated test database**—never run them against production metadata.

### 19.1. Fresh schema initialization test

On an empty PostgreSQL instance:

1. Run the exact Spring Batch 5.2 schema script via your migration pipeline.
2. Verify all six tables, three native sequences, PKs/FKs, and ID allocation permissions.
3. Launch a small single-step job to populate `JobInstance`, `JobExecution`, `StepExecution`, and context.
4. Query the tables and verify valid IDs/FKs; `JobRepository` should require zero custom SQL inserts outside the framework.
5. Relaunch with the same identifying parameters after the instance is `COMPLETED`; observe Spring Batch's enforced behavior rather than expecting a new instance.

### 19.2. Checkpointed restart test

Prepare a fixed file/manifest of 250 records, chunk size 100, reader `saveState(true)`, and an idempotent writer:

| Phase | Action | What to verify |
| --- | --- | --- |
| Initial run | Let one chunk succeed, fail the next chunk | JobExecution/StepExecution statuses are right, context is persisted |
| DB inspection | Read `BATCH_STEP_EXECUTION_CONTEXT` and counters | Context row exists; do not manually decode/edit |
| Restart | Relaunch **the same JobInstance** after fixing the error | New JobExecution created and checkpoint restored per contract |
| Reconciliation | Compare source/target IDs and operation keys | No missed or duplicated business effects |
| History check | Inspect both JobExecutions for the JobInstance | First failed, second finished as expected |

Never test restart only against a freshly wiped DB: that effectively tests a fresh run, not recovery of prior state.

### 19.3. Dual-scheduler concurrent launch test

Use **two JVMs/processes** pointing to one JDBC JobRepository. Launch the job concurrently with the same identifying parameters. Verify:

- The repository does not create two distinct logical JobInstances for the same identity due to a race.
- Returned conflict/error statuses can be handled cleanly by the scheduler.
- Two managers do not accidentally run the same StepExecution without ownership.
- No `OptimisticLockingFailureException` is swallowed or looped endlessly with blind retries.

This test validates transaction isolation during **JobExecution creation**; it does not mean every business side effect is safe if application code ignores idempotency.

### 19.4. Remote partitioning and shared metadata test

Create four partitions `[1,2501)`, `[2501,5001)`, `[5001,7501)`, `[7501,10001)`:

1. Manager creates `StepExecution`/`ExecutionContext` per range.
2. Workers in separate processes read their assigned context and commit in local transactions.
3. Kill one worker mid-chunk. Compare `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT` before and after the crash.
4. Restart the job and verify completed partitions are not unexpectedly reprocessed while the failed partition recovers cleanly at its boundary.
5. Reconcile row-level business data; metadata counters alone do not prove absence of duplicates.

**Note:** if workers and manager use separate JobRepositories, the test does not measure the intended remote partitioning architecture; verify the shared logical metadata backend first.

### 19.5. Schema upgrade test

Using a metadata snapshot from an older Spring Batch 4.x or 5.x environment:

- Record failed job statuses and contexts needing recovery.
- Run DDL migrations along Spring Batch's provided upgrade path.
- Verify `BATCH_JOB_EXECUTION_PARAMS` and compatible sequences/constraints.
- Use compatible serializer/reader classes when loading old contexts; if changing serializers, have an explicit plan.
- Restart a failed JobInstance from the migrated metadata.
- Do not check only "service startup succeeded": the ability to **reload and resume old jobs** is what proves the migration works for the business.

## 20. Pre-production metadata schema checklist

- [ ] Pinned **Spring Batch version, database vendor, and matching `schema-*.sql` script**.
- [ ] Schema has all six core metadata tables and vendor-appropriate ID/sequence mechanisms.
- [ ] `BATCH_JOB_EXECUTION_PARAMS` matches Spring Batch 5.x format, with no 4.x assumptions remaining.
- [ ] `JobInstance`, `JobExecution`, and `StepExecution` are understood/queried by proper IDs, FKs, and parameters.
- [ ] JobRepository transactions and `isolationLevelForCreate` are tested under concurrent multi-node launches.
- [ ] `VERSION`/optimistic locking is intact; no direct metadata edits are used to mask races.
- [ ] `ExecutionContext` has compatible serializer/charset/LOB settings and holds no secrets or oversized payloads.
- [ ] Restartable readers/writers have stateful persistence, stable input snapshots, and stable identifying parameters.
- [ ] Production uses **one controlled migration mechanism**, not concurrent DDL auto-init across nodes.
- [ ] App, DDL, and DBA agree on table prefix, schema/`search_path`, and sequence names.
- [ ] DB users have least-privilege rights on tables/sequences; dashboard accounts are read-only.
- [ ] Critical lookup indexes are chosen via `EXPLAIN` and realistic load, avoiding duplicates.
- [ ] Metadata DB and business DB connection pools are sized sufficiently without causing saturation.
- [ ] Distributed manager/workers see the architecturally required repository; no isolated H2 in-memory DBs.
- [ ] Backup/restore and archiving policies follow **JobInstance and restart status**, never deleting history blindly.
- [ ] Tested job crashes, restarts, remote partition failures, and concurrent launches.
- [ ] Reconciled business data/idempotency; never treating `WRITE_COUNT` as proof of exactly-once delivery.
- [ ] Monitoring covers long-running jobs, stale executions, `ROLLBACK_COUNT`, optimistic lock errors, DB latency, and metadata growth.

## 21. Summary

Spring Batch 5.2's JDBC `JobRepository` uses **six metadata tables** to represent JobInstance, JobExecution, JobParameters, StepExecution, and ExecutionContexts. **Three sequences/incrementers** provide IDs; `VERSION` guards concurrent updates; contexts enable checkpoints and restarts. This is essential infrastructure whenever a job runs across multiple threads, partitions, or processes.

These tables store **coordination history and state**, not a full journal of every item or business transaction. Safe scaling requires combining **a version-matched schema, controlled migrations, proper transactions/locking, stable inputs, idempotency, and target data reconciliation**. When incidents occur, inspect metadata and business state before modifying any repository data.

### Official references

- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — six tables, vendor DDL, sequences, indexing, archiving.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html) — transactions, `isolationLevelForCreate`, table prefix, and DataSource.
- [Spring Batch 5.2 — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html) — JobInstance, JobExecution, StepExecution, ExecutionContext.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/how-to/data-initialization.html) — `spring.batch.jdbc.initialize-schema` and migration tools.
- [Spring Batch 5.0 — What's New](https://docs.spring.io/spring-batch/docs/5.0.2/reference/html/whatsnew.html) — JobParameters schema and ExecutionContext serialization changes since v5.
- [Spring Batch 5.2 — DefaultExecutionContextSerializer API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/repository/dao/DefaultExecutionContextSerializer.html).
