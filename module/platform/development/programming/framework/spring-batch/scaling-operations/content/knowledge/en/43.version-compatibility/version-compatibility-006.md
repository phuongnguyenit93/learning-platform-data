# JobRepository Migration in Spring Batch: Upgrading Metadata While Controlling Restarts

> **Chapter:** Version Compatibility  
> **Scope:** SPRING_BATCH_SCALING_OPERATIONS — scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing; prioritizing restartability, concurrency safety, and practical operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish upgrading Spring Batch libraries from migrating the `JobRepository` metadata store.
2. Identify key changes when moving from Spring Batch 4.x → 5.x → 6.x, especially `JobParameters`, `ExecutionContext`, table schemas, and repository configuration.
3. Build a runbook for preflight checks, stopping writes, backups, running database-specific migrations, verification, and cutover without corrupting active job states.
4. Design tests for restart, partitioning, parallel execution, and rollback before letting real workloads run on the new version.
5. Choose how to handle historical metadata based on audit, restart, and recovery requirements.

## 1. Why Is JobRepository at the Center of Migration?

`JobRepository` is where Spring Batch persists job orchestration state. With a JDBC repository, data primarily resides in six tables:

| Table | Role |
|---|---|
| `BATCH_JOB_INSTANCE` | Identifies a logical run: job name combined with `JobParameters` marked `identifying`. |
| `BATCH_JOB_EXECUTION` | Each execution/attempt of a `JobInstance`, along with status and timestamps. |
| `BATCH_JOB_EXECUTION_PARAMS` | Parameters of each `JobExecution`. |
| `BATCH_STEP_EXECUTION` | Status and read/write/skip/commit/rollback counts of step executions. |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-level `ExecutionContext`. |
| `BATCH_STEP_EXECUTION_CONTEXT` | Step-level `ExecutionContext`: cursor, offset, and state needed for restart, including partitions. |

`JobInstance` and `JobExecution` are not synonymous. For example, `dailySettlement` with identifying parameter `businessDate=2026-11-25` is *one* `JobInstance`; if the job fails at chunk 40 and is restarted, it gains another `JobExecution`. To resume properly, the framework must read back the step state and execution context from the prior run.

In partitioning, a manager may create multiple `StepExecution`s such as `workerStep:partition0`, `workerStep:partition1`; on restart, knowing which partitions completed and which failed also depends on metadata. Thus, a schema that looks merely audit-oriented actually determines **whether data is protected against duplicate processing** after a failure.

`JobRepository` also uses the `VERSION` column for optimistic locking. Multiple JVMs/workers updating metadata concurrently can trigger `OptimisticLockingFailureException` if writing against a stale record version. This is a concurrent-update detection mechanism, not an error you can safely fix by manually editing `VERSION`.

**Two migration axes to manage separately:**

- **Structural migration:** tables/columns/sequences, SQL dialect, DB privileges, prefixes, and transaction manager.
- **Semantic migration:** how `JobParameters` are encoded, `ExecutionContext` serializer, historical readability, job identity, and restart behavior.

A successful DDL update is **not enough** to prove historical data can be read back or restarted.

## 2. Version Change Matrix

| Phase | Repository-Related Changes | Operational Risks to Address |
|---|---|---|
| **4.x → 5.0** | Requires Java 17+, removes Map-based repository; JDBC repository requires a `DataSource`. `BATCH_JOB_EXECUTION_PARAMS` switches to `PARAMETER_NAME`, `PARAMETER_TYPE`, `PARAMETER_VALUE`; `BATCH_STEP_EXECUTION` adds `CREATE_TIME` and allows null `START_TIME`; `JOB_CONFIGURATION_LOCATION` is no longer used. | Executions from 4.x may not be interpreted properly by 5.x metadata read APIs; failed 4.x jobs need to be completed or resolved before cutover. |
| **4.x → 5.0** | Default `ExecutionContext` serializer changes from Jackson-based to `DefaultExecutionContextSerializer` (Base64); CLI parameter converter changes. SQL Server switches from sequence-emulation tables to real sequences; Oracle has sequence adjustments. | Old metadata may fail to decode with the new serializer; sequences must continue issuing non-overlapping IDs. |
| **5.x → 6.0** | `@EnableBatchProcessing` no longer implies JDBC automatically; use `@EnableJdbcJobRepository` when a persistent repository is needed. `BATCH_JOB_SEQ` is renamed to `BATCH_JOB_INSTANCE_SEQ`. `JobParameter` types change; 5.x parameter history is not fully compatible with 6.x. | Risk of accidentally running `ResourcelessJobRepository`; **you cannot rely on restarting 5.x-created failed instances on 6.x**. |
| **6.0 → 6.1** | JDBC DAOs use `JdbcClient` and change constructors if apps instantiate DAOs directly; 6.1 adds query optimizations for restarts and monitoring many partitions. | Check custom DAOs/extensions instantiating JDBC DAOs directly, historical metadata loading, and many-partition behavior; standard-configured apps are less impacted by constructor changes. |

This table highlights major milestones; when upgrading from a specific version, always review the exact changelog and migration scripts of the **target version**. Spring Batch 6.1 was released on 19/11/2026; never assume upgrades within the same major version contain zero API changes.

### 2.1. Parameter Structure Details in Spring Batch 5

Prior to Spring Batch 5, `BATCH_JOB_EXECUTION_PARAMS` stored columns like `TYPE_CD`, `KEY_NAME`, `STRING_VAL`, `DATE_VAL`, `LONG_VAL`, `DOUBLE_VAL`. Since 5.0, each parameter is represented by its name, data type class name, and string-encoded value:

```sql
-- Core shape of the params table in Spring Batch 5/6.
-- For structural recognition only; do not run as a migration script.
CREATE TABLE BATCH_JOB_EXECUTION_PARAMS (
    JOB_EXECUTION_ID BIGINT NOT NULL,
    PARAMETER_NAME   VARCHAR(100) NOT NULL,
    PARAMETER_TYPE   VARCHAR(100) NOT NULL,
    PARAMETER_VALUE  VARCHAR(2500),
    IDENTIFYING      CHAR(1) NOT NULL
    -- Add FOREIGN KEY per the official schema of the target DB.
);
```

`PARAMETER_TYPE` holds a Java type such as `java.lang.String` or `java.lang.Long`; parameter values are converted using Spring's `ConversionService`. For custom types, ensure matching converters still exist and behave consistently when reading historical records.

**Do not simply rename `KEY_NAME` to `PARAMETER_NAME` and drop the old columns.** 4.x rows must be evaluated by source type, `DATE_VAL` conversion (timezone/precision), `IDENTIFYING` flag, and history retention policy. Official migration scripts are the starting point for DDL; converting existing row data requires separate verification.

### 2.2. ExecutionContext Is More Than a String in the DB

`ExecutionContext` holds state needed by `ItemStream`, readers, or partitioners when resuming. For example, a reader saves `current.count=500000` so a restart does not re-read from the first record. If context data was written by a serializer the new version cannot read, having intact tables still will not allow a restart.

In Spring Batch 5, the default serializer switched to `DefaultExecutionContextSerializer`, persisting Base64 data. If the system previously wrote Jackson JSON, make an explicit choice: retain a verified compatible serializer, migrate historical data using tested tooling, or accept read-only audit access without restart. Never manually patch `SERIALIZED_CONTEXT` strings with SQL or use a new serializer to guess old formats.

### 2.3. Special Breaking Point When Upgrading to Spring Batch 6

Spring Batch 6 changes API structures and how job parameters are serialized. The official migration guide explicitly states: **failed job instances created with 5.x cannot be restarted with 6.x**. Therefore, before moving 5.x → 6.x, complete any failed instances still needing restart on 5.x, or mark them `ABANDONED` per business procedure and plan a new instance run. Never tamper with `JOB_KEY` or insert `JobExecution` rows manually to “bypass” this constraint.

Aside from metadata changes, in 6.x `@EnableBatchProcessing` or `DefaultBatchConfiguration` may default to `ResourcelessJobRepository`. This repository persists no metadata, does not support restarts, and is unsuitable for concurrent/partitioned environments. For large-data modules with multiple workers, declare a JDBC repository (or a supported persistent repository designed for the workload), then verify the actual runtime bean.

## 3. Migration Decisions Before Opening the SQL Editor

Answer these questions to avoid “upgrading first and discovering restarts are broken afterward”:

| Question | How to Decide |
|---|---|
| Which Spring Batch version, DB, schema, and prefix does the metadata currently run? | Record artifact versions, JDBC URL, dialect, schema owner, `tablePrefix`, counts of `JobInstance`, `JobExecution`, `StepExecution`, and existing sequences. |
| Are any executions `STARTING`, `STARTED`, `STOPPING`, or `UNKNOWN`? | Pause schedulers and all launchers; wait for completion or formally resolve each execution. `UNKNOWN` requires investigation—never edit to `COMPLETED`. |
| Which failed instances still have restart value? | Restart or conclude them on the source version before upgrading across a major version with parameter changes. |
| Must old data be retained for audit? | Keep a read-only copy with matching version and serializer; distinguish audit retention from restarting on the new version. |
| Do multiple nodes share metadata? | Stop **all** launchers, managers, workers, schedulers, background jobs, and ops tools capable of writing; confirm no old-version writers remain. |
| Does the app use custom table names, custom DAOs, converters, or serializers? | Add custom configs to the test checklist and adapt every script to the actual prefix/dialect. |
| How far back must rollback go? | Prepare a consistent DB backup, snapshot of source configs/binaries, and controls for business side effects already committed outside metadata. |

There is no standard `SCHEMA_VERSION` column in the six metadata tables to auto-detect the schema level. Use Flyway/Liquibase migration history (if present), actual schema definitions, and application versions to confirm.

## 4. Deployable Migration Runbook

```mermaid
flowchart TD
    A["Survey versions, schema, failed jobs"] --> B{"Any active executions remaining?"}
    B -- "Yes" --> C["Stop launchers/schedulers and wait to drain"]
    C --> B
    B -- "No" --> D["Consistent backup and rehearse on clone"]
    D --> E["Run version- and DB-specific migration SQL"]
    E --> F["Verify tables, sequences, data, and serializer"]
    F --> G["Deploy all nodes synchronously on same version"]
    G --> H["Smoke test new job, fail + restart, partitioning"]
    H --> I{"Acceptance criteria met?"}
    I -- "Yes" --> J["Re-enable scheduler, monitor"]
    I -- "No" --> K["Keep launchers closed, restore per runbook"]
```

### Step 1 — Snapshot Current State and Scope

Use a read-only account for discovery. The examples below target PostgreSQL with default `public` schema and `BATCH_` prefix; adjust schema/prefix accordingly:

```sql
-- Execution counts by status: record before and after cutover.
SELECT STATUS, COUNT(*) AS EXECUTIONS
FROM BATCH_JOB_EXECUTION
GROUP BY STATUS
ORDER BY STATUS;

-- Executions requiring investigation before full shutdown.
SELECT JOB_EXECUTION_ID, JOB_INSTANCE_ID, STATUS, START_TIME, END_TIME
FROM BATCH_JOB_EXECUTION
WHERE STATUS IN ('STARTING', 'STARTED', 'STOPPING', 'UNKNOWN')
ORDER BY JOB_EXECUTION_ID;

-- Inspect existing column shapes to confirm old vs. new schema.
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'public'
  AND TABLE_NAME IN ('batch_job_execution_params', 'batch_step_execution')
ORDER BY TABLE_NAME, ORDINAL_POSITION;
```

Seeing zero `STARTED` rows is only *one* signal: confirm message brokers, partition managers, remote workers, and schedulers have genuinely stopped writing. With remote partitioning, a worker can keep executing side effects after the manager disconnects; drain or isolate workers first.

### Step 2 — Close Write Paths and Finish Critical Restarts

Disable schedules, launch APIs, and message-triggered job entry points; do not let the old version create executions while modifying schemas. Check active DB sessions with metadata write privileges and worker states across all nodes. Then:

1. Restart failed jobs that need completion on the **source version**. For **4.x → 5.x** and **5.x → 6.x**, this is an especially critical compatibility prerequisite.
2. For jobs that will not be re-run, transition them to `ABANDONED` via official APIs/operational procedures after verifying business impact. `ABANDONED` does not mean business work finished.
3. Capture pre-upgrade IDs and statuses; record these numbers in the cutover log.

Never update statuses directly in tables or delete rows just to push past a migration step.

### Step 3 — Back Up, Rehearse, and Pick the Right Script

Back up **at a single consistent point in time** all metadata tables, ID sequences/tables, schema DDL, user grants, and related configs. A dump containing the six tables without sequence state can cause duplicate key errors on the very next launch. Test restoring into a clone environment, rather than merely checking that the backup command exited 0.

Resources inside `spring-batch-core` provide:

- `org/springframework/batch/core/schema-*.sql`: creates tables for a **fresh database**.
- `org/springframework/batch/core/migration/5.0/`: migration scripts for Spring Batch 5 changes.
- `org/springframework/batch/core/migration/6.0/`: migration scripts for Spring Batch 6 changes.

Take scripts from the **exact Spring Batch version chosen as the target** and check every statement against your dialect. Fresh schema creation scripts (`schema-*.sql`) must never overwrite existing metadata. Because MySQL uses sequence-emulation tables and SQL Server/Oracle/DB2 each have specifics, never apply a PostgreSQL script across all engines.

**A small PostgreSQL example for 5.x → 6.0:** Spring Batch 6 renames the sequence generating `JOB_INSTANCE_ID` from `BATCH_JOB_SEQ` to `BATCH_JOB_INSTANCE_SEQ`. When using standard PostgreSQL sequences, an illustrative statement is:

```sql
-- Illustrative for PostgreSQL with default sequence names only.
-- Execute inside a versioned migration after verifying the source sequence.
ALTER SEQUENCE BATCH_JOB_SEQ RENAME TO BATCH_JOB_INSTANCE_SEQ;
```

This command preserves the current sequence value since it only renames. Verify ownership, prefix, current value, and absence of the target sequence before applying. For DB2 LUW, do not mechanically apply the sequence rename command from the repository's DB2 variant: the 6.0 migration guide explicitly notes a dedicated sequence strategy is needed for DB2 LUW.

### Step 4 — Reconcile Data After SQL Migration

Verify at least four groups of conditions:

- **Schema:** all tables, columns, FKs, `CREATE_TIME`, `START_TIME` nullability, ID sequences/tables, and names matching configured prefix.
- **Data:** total record counts with no unexpected losses; zero orphan `JobExecution`s without a `JobInstance` or orphan `StepExecution`s without a `JobExecution`.
- **IDs:** next sequence value must exceed existing max IDs to prevent key collisions on new job runs.
- **Semantics:** `JobParameters`, `IDENTIFYING` flags, and contexts of sampled jobs can be read by the target serializer/converter; never treat a passing `SELECT COUNT(*)` as proof of compatibility.

Example orphan checks on PostgreSQL:

```sql
SELECT COUNT(*) AS ORPHAN_JOB_EXECUTIONS
FROM BATCH_JOB_EXECUTION je
LEFT JOIN BATCH_JOB_INSTANCE ji ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID IS NULL;

SELECT COUNT(*) AS ORPHAN_STEP_EXECUTIONS
FROM BATCH_STEP_EXECUTION se
LEFT JOIN BATCH_JOB_EXECUTION je ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID IS NULL;

SELECT MAX(JOB_INSTANCE_ID) AS MAX_JOB_INSTANCE_ID
FROM BATCH_JOB_INSTANCE;

-- Applies only to PostgreSQL when using Spring Batch 6 native sequences.
SELECT last_value, is_called FROM BATCH_JOB_INSTANCE_SEQ;
```

Note that `last_value` reflects the sequence state at query time; `is_called` also affects the next `nextval`. Never call `nextval` during read-only checks because it advances the sequence. With sequence caching or unstopped writers, state comparisons become unreliable.

### Step 5 — Update Application Configuration for the Target Version

The examples below assume two pre-defined beans: `batchDataSource` and `batchTransactionManager`. The code uses **Spring Batch directly**; if running Spring Boot, cross-check Boot's auto-configuration rules for your exact Boot version to avoid creating two batch infrastructure setups.

**Spring Batch 5.x — JDBC repository paired with `@EnableBatchProcessing`:**

```java
@Configuration
@EnableBatchProcessing(
    dataSourceRef = "batchDataSource",
    transactionManagerRef = "batchTransactionManager"
)
class BatchInfrastructureV5 {
    // batchDataSource, batchTransactionManager are configured in another class.
}
```

**Spring Batch 6.x — explicitly declaring a persistent repository:**

```java
@Configuration
@EnableBatchProcessing
@EnableJdbcJobRepository(
    dataSourceRef = "batchDataSource",
    transactionManagerRef = "batchTransactionManager"
)
class BatchInfrastructureV6 {
    // batchDataSource, batchTransactionManager are configured in another class.
}
```

A job definition consuming the injected repository:

```java
@Bean
Job dailySettlement(JobRepository jobRepository, Step settleStep) {
    return new JobBuilder("dailySettlement", jobRepository)
            .start(settleStep)
            .build();
}
```

At startup, verify the actual repository bean is the JDBC repository pointing to the right `DataSource` and `tablePrefix`, and that the transaction manager covers required metadata operations. If a Spring Batch 6 config accidentally selects `ResourcelessJobRepository`, one-shot jobs may succeed while all restart capability and metadata-based partition coordination disappear.

If the application calls `JdbcJobInstanceDao`, `JdbcStepExecutionDao`, or related DAOs directly, review constructors when moving to 6.1 since DAOs switch to `JdbcClient`. When using framework infrastructure, DAOs are normally created for you.

### Step 6 — Cut Over All Processes Sharing the Repository

Never perform a *mixed-version* rollout while two versions with schema/serialization changes write to the same `JobRepository`. This is particularly severe with parallel steps, multi-threaded steps, managers, and remote workers.

A viable cutover schedule:

1. Stop launchers and schedulers, wait for all in-flight jobs/partitions to finish; confirm all old writers have disconnected from the repository.
2. Back up + migrate + verify on the target DB.
3. Synchronously deploy manager, launchers, workers, and operator tools with the compatible library set.
4. Run a controlled smoke-test job suite; only re-enable schedulers after they pass.
5. Monitor SQL errors, optimistic locking, failed/stuck execution counts, restart speed, and incomplete partition counts.

Blue/green also requires write locking. Two environments can coexist for testing, but old and new versions must **never** write concurrently to the same metadata during incompatible transitions. If choosing two separate metadata stores, you must address business data impacts and the fact that restart history does not transfer automatically.

## 5. Mandatory Test Suite Before Opening Production Load

| Scenario | How to Test on Clone or Staging | Pass Criteria |
|---|---|---|
| New job, small input | Run `dailySettlement` with a new `businessDate`. | Creates one `JobInstance`, one `JobExecution`, and accurate step metadata; no SQL/serializer errors. |
| Mid-chunk restart | Intentionally fail reader/writer on a chosen chunk; fix and restart with **identical identifying parameters on the target version**. | No duplicate reads/writes of committed chunks; cursor restored; execution statuses transition as expected. |
| Re-run completed job | Re-launch with the same job name and identifying parameters. | Framework recognizes the completed instance and applies the job's restart policy rather than silently creating a new instance. |
| Partition with one failing worker | Run 8 partitions, force one partition to fail, restart. | Completed partitions are not reprocessed outside policy; failed partition completes accurately. |
| Concurrent launch from two nodes | Two launchers request the same job with identical identifying parameters. | Repository and transaction isolation prevent creating two invalid competing executions. |
| Concurrent load | Run parallel steps/multi-threaded steps under representative workload. | No lost metadata, abnormal optimistic locking failures, or pool/lock contention; speed fits resource limits. |
| Historical data | Read several `JobExecution`, `StepExecution`, and `ExecutionContext` rows originating from the old version. | Read behavior matches history retention policy; incompatible failed instances are not fed into the new restart flow. |
| Recovery on failed cutover | Rehearse snapshot restore and restarting source binaries/configs on a clone. | Metadata state restores cleanly matching the source version and business side effects are reconciled. |

For restart tests to be meaningful, readers must persist state accurately, writers must have proper transactions/idempotency, and tests must inject failure **after at least one chunk has committed**. A test checking only that a job finishes `COMPLETED` on the first run does not prove restartability.

For systems consuming messages or calling external APIs outside the DB transaction, use business keys, idempotency keys, or outbox/inbox patterns to prevent duplicate writes even if metadata rolls back after an external side effect succeeded.

## 6. Failure Symptoms and Troubleshooting Paths

| Symptom | First Suspect | How to Check |
|---|---|---|
| `BadSqlGrammarException` or “column does not exist” | New schema missing columns/sequences or app pointing to wrong schema/prefix. | Compare actual DDL against `schema-*.sql` of the running version and check `DataSource` config. |
| `ClassCastException`/`ClassNotFoundException` reading context | Old serializer, converter, or class no longer compatible. | Identify which version/serializer wrote the context; test deserialization on a copy. |
| Restart fails on old job parameters | Pre-major-upgrade 4.x/5.x parameter format incompatible with new version. | Check instance history; complete/abandon on source version or decide to start a new business instance. |
| Duplicate key on `JOB_INSTANCE_ID`/`JOB_EXECUTION_ID` | ID sequence/table not advanced past old data or multiple writers active. | Check max IDs and sequence generator state; audit cutover timeline. |
| Job runs without writing metadata tables | Wrongly selected `ResourcelessJobRepository` or wrong DB target. | Print/inspect actual runtime `JobRepository` bean and JDBC connection. |
| Multiple workers stuck or locking errors | Old version still writing concurrently, improper transaction isolation/pool/locks. | Compare running versions across all nodes, query active transactions/locks and pool metrics. |
| Sharp query spike on large restarts/partitions | Bloated historical metadata, heavy repository queries. | Profile queries/heap, consider upgrading to a maintenance release with fixes; Spring Batch 6.1 optimizes this area. |

Never fix restart errors by deleting `BATCH_STEP_EXECUTION_CONTEXT`, inserting test rows, setting `VERSION=0`, or changing `STARTED` to `COMPLETED` via SQL. Such edits can fool the system into believing business data was committed when it was not.

## 7. Rollback and History Policies

**Rolling back the application does not automatically roll back the schema.** If 6.x has written parameters or contexts in the new format, reverting to 5.x JARs against the same DB can make metadata unreadable. A real rollback plan must specify:

- A consistent **pre-migration** backup point, permissions, and restore procedure.
- Stopping launchers, workers, and side effects so no new external data is produced while metadata DB reverts to an earlier snapshot.
- Ability to replay post-restore work using business keys/idempotency; business data committed after the backup does not automatically revert with metadata.
- Decision owner for recovery, test abort criteria, and post-restore smoke test suite.

If history is very large, archive completed audit data into a read-only store with appropriate retention and access policies; never purge history still needed by the system for restarts. Archiving must preserve relationships among instance, execution, step, and context, plus version/serializer metadata, so data remains interpretable later. Creating a brand-new repository gives a clean start but **carries no old restart state**: treat that as a controlled business decision.

## 8. Case Study Exercise

A system on Spring Batch 5.2 runs `customerExport` nightly. Each run splits into 16 partitions by customer range, writing files to object storage. Current state:

- 1 `COMPLETED` job from the previous day.
- 1 `FAILED` job from today; 14 partitions completed, 2 partitions failed after writing partial files.
- 3 launcher/worker nodes sharing a PostgreSQL repository.
- Plan to upgrade to Spring Batch 6.1 before tonight's run.

**Propose a plan:**

1. Prioritize restarting the `FAILED` job **on 5.2** after ensuring file writes by path/idempotency key avoid duplicate data; if unresolvable in time, defer cutover or issue a business-approved abandon.
2. Stop schedulers, wait for active partitions to finish, and confirm all three nodes stop writing metadata.
3. Back up the DB, test the 5.x → 6.x migration on a clone, verify renaming `BATCH_JOB_SEQ` → `BATCH_JOB_INSTANCE_SEQ` and ID generators.
4. Configure `@EnableJdbcJobRepository`, deploy all nodes synchronously to 6.1, test a new job, same-version fail/restart, partition failure, and reconcile output files.
5. Only re-enable production schedules once reconciliation results, SQL metrics, pools, and execution statuses meet acceptance thresholds.

**Self-check question:** If you keep the 5.2 `FAILED` job and try restarting it on 6.1, why do renaming the sequence and having all six tables still fail to guarantee success? Because parameter formatting and historical recovery behavior changed across major versions; DDL only solves storage structure, not semantic compatibility.

## Official Reference Documentation

- [Spring Batch 5.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-5.0-Migration-Guide) — params schema, `CREATE_TIME`, serializers, JDBC repository, and historical data limits.
- [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide) — `@EnableJdbcJobRepository`, sequence rename, and restartability from 5.x.
- [Spring Batch 6 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html) — table relationships, optimistic locking, ID generators, and SQL migrations.
- [Spring Batch 6 — What's New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html) — default `ResourcelessJobRepository` and infrastructure impact.
- [Spring Batch 6.1 GA (19/11/2026)](https://spring.io/blog/2026/11/19/spring-batch-6-1-0-available-now/) — JDBC DAO changes and job restart/partitioning optimizations.

> **Operational principle:** Consider a migration complete only when a new job runs cleanly, a failed job *in the target version* restarts cleanly, post-run metadata can be read back, all nodes run compatible configs, and the rollback path has been rehearsed.
