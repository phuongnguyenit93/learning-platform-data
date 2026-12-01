# Role and Coordination Mechanism of `DATABASECHANGELOGLOCK`

## 1. The Lock's Place in the Liquibase Execution Model

The `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module covers managing schema and data changes with Liquibase: organizing changelogs and changesets, controlling execution conditions with preconditions, tracking checksums and deployment history, rolling back changes, coordinating across multiple environments, and integrating migrations into Spring Boot or CI/CD. Within that model, `DATABASECHANGELOGLOCK` solves a specific operational problem: **coordinating Liquibase processes operating against the same set of migration tracking tables so they do not execute migrations concurrently**.

A system may launch Liquibase from multiple places: a deployment pipeline, an administrator's CLI command, a Spring Boot application, or multiple application replicas starting simultaneously. If two processes read migration state at the same time and run changesets concurrently, they can contend over DDL, overwrite state, or cause the other process to fail due to a changing database structure. Liquibase uses the `DATABASECHANGELOGLOCK` table as a shared synchronization point inside the target database.

The default table name is typically `DATABASECHANGELOGLOCK`. Liquibase allows configuring the table name and the schema containing the metadata tables; therefore, you must verify the actual location of the table in each system. The lock coordinates only those processes that use the exact same lock table.

## 2. Distinguishing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`

The two tables always appear together yet carry distinct responsibilities:

| Component | Responsibility | Question Answered |
|---|---|---|
| `DATABASECHANGELOG` | Stores the history of changesets Liquibase has recorded as deployed, along with their identity information and checksums | Which changesets have already run on this database? |
| `DATABASECHANGELOGLOCK` | Stores the lock state used to coordinate Liquibase processes | Is any Liquibase process currently holding the right to run lock-protected operations? |

`DATABASECHANGELOG` is not a locking mechanism. It enables Liquibase to determine which changesets have been applied and compare checksums to detect unexpected changes. Likewise, `DATABASECHANGELOGLOCK` does not replace deployment history: this table does not store the list of executed changesets and does not prove which version the schema is at.

You can think of the two tables as complementary halves: one records migration outcomes, while the other coordinates permission to execute migrations. Once a process acquires the lock, it proceeds with processing the changelog; upon completion, the changeset history is updated per Liquibase's rules and the lock is released.

## 3. Table Structure and Column Meanings

A default `DATABASECHANGELOGLOCK` table typically holds a single control row with `ID = 1`:

| Column | Meaning |
|---|---|
| `ID` | Primary key of the lock row. The default control row has value `1`. |
| `LOCKED` | Lock status. `TRUE` means a process holds the lock; `FALSE` means the lock is free. |
| `LOCKGRANTED` | Timestamp when the lock was most recently granted. This value helps investigate abnormally long-lived locks. |
| `LOCKEDBY` | Identifying information for the process or host holding the lock, usually helping locate the corresponding runner, host, or pod. |

Column data types and identifier casing can vary by database management system or Liquibase version. Do not rely on a single fixed table-creation statement for all DBMSs. Liquibase is responsible for creating and initializing the table when needed, using the target database's dialect.

In normal idle state, row `ID = 1` has `LOCKED = FALSE`; timestamp and lock-owner details are cleared or set to null depending on the Liquibase implementation. When a process holds the lock, `LOCKED` becomes `TRUE`, while `LOCKGRANTED` and `LOCKEDBY` identify when it was granted and who currently owns it.

Never delete the control row or manually insert multiple rows into this table. The single row is the shared synchronization point Liquibase processes expect to use. Manually modifying the table structure or data can break coordination.

## 4. How Liquibase Acquires, Holds, and Releases the Lock

### 4.1. Preparing the Lock Table

When a lock-protected operation needs to run, Liquibase checks the lock table and the control row. If this is the first run and the table does not yet exist, Liquibase can create the table along with the initial row according to the metadata schema and table name configuration.

Table placement matters. If one group of processes uses `DATABASECHANGELOGLOCK` in the `migration_meta` schema, while another process points to a table of the same name in a different schema, those two groups are actually using two independent locks. Having the same table name is not enough for coordination; they must point to the exact same table object in the target database.

### 4.2. Acquiring the Lock

Logically, a process requesting the lock can only transition the row from unlocked to locked when the row is still free. The lock acquisition operation must be executed atomically by the database so two contending processes cannot both claim ownership.

The pseudocode below illustrates the lock acquisition condition; this is a conceptual model, not literal SQL used verbatim across all DBMSs or Liquibase versions:

```sql
UPDATE DATABASECHANGELOGLOCK
SET LOCKED = TRUE,
    LOCKGRANTED = CURRENT_TIMESTAMP,
    LOCKEDBY = :current_runner
WHERE ID = 1
  AND LOCKED = FALSE;
```

If the update claims the row, the process becomes the lock owner. If no row is updated because the lock is already held, the process must wait and retry according to Liquibase's polling mechanism. The database acts as the arbiter of ownership; an in-memory lock variable in a JVM cannot coordinate runners residing on different machines.

### 4.3. Holding the Lock During Execution

After acquiring the lock, the process proceeds to evaluate the changelog and execute changesets for the lock-protected command, such as an `update` or `rollback` run. The lock is held for the execution scope of that command and is released when the command exits under normal control flow. It is neither a JVM-local lock nor an application-wide lock held for the application's entire uptime.

Holding the lock at the metadata-table level serializes Liquibase processes sharing that table. A waiting process must wait until the lock holder finishes before starting its protected execution. This reduces the risk of two concurrent migration runs altering the same schema or the same changeset history simultaneously.

Not every Liquibase command necessarily acquires a lock; the mechanism is used by operations that must protect state or execute migrations. When designing workflows, rely on the behavior of the actual command and Liquibase version rather than assuming every informational read command locks the database.

### 4.4. Releasing the Lock

When the command completes or handles an error under normal control flow, Liquibase releases the lock. The control row is returned to the unlocked state so the next process can proceed.

If a process is killed abruptly, the machine loses connectivity, or a container is terminated before the release step runs, the row may remain at `LOCKED = TRUE`. In that case, the lock becomes a stale lock. This state warrants investigation; you cannot conclude solely from a lock existing for a long time that the owning process is definitely dead.

`LOCKGRANTED` is diagnostic information and should not be treated as an auto-expiring lease timeout. Do not automatically unlock simply because the timestamp looks old: a migration might legitimately still be running due to slow DDL, large data volumes, or a sluggish system.

## 5. How Multiple Processes Coordinate

Suppose two runners, A and B, both run `liquibase update` against the same database and share the same `DATABASECHANGELOGLOCK` table:

```mermaid
sequenceDiagram
    participant A as Runner A
    participant DB as Database / DATABASECHANGELOGLOCK
    participant B as Runner B
    A->>DB: Request lock acquisition
    DB-->>A: Grant lock (LOCKED = TRUE)
    B->>DB: Request lock acquisition
    DB-->>B: Lock is currently held
    Note over B: Wait and retry
    A->>DB: Execute changesets and update history
    A->>DB: Release lock
    DB-->>A: LOCKED = FALSE
    B->>DB: Next lock acquisition attempt
    DB-->>B: Grant lock
    B->>DB: Proceed to check and execute changelog
    B->>DB: Release lock upon completion
```

When B acquires the lock, Liquibase still checks `DATABASECHANGELOG` to determine which changesets have already been applied. Thus, B running after A does not mean B will re-run the changesets A just completed. The lock serializes execution access; history in `DATABASECHANGELOG` determines which changesets still need to run.

If A finishes successfully, B typically proceeds with the latest state. If A fails partway through, B may acquire the lock after A releases it or after an operator clears a stale lock. Before letting B continue, verify the actual schema state and migration history, especially for changesets containing operations that cannot be automatically rolled back.

### Effective Scope of the Lock

`DATABASECHANGELOGLOCK` only coordinates processes sharing the exact same lock table. Distinguish the following cases:

- **Same database, same metadata schema, and same lock table:** Liquibase processes coordinate through the single shared row.
- **Same database, but different schema or different lock table name:** Separate lock domains can form and will not block each other from running concurrently.
- **Environments using separate databases:** Each database has its own lock table; a migration in development does not hold the lock for staging or production.
- **Another tool or a user running direct SQL:** Does not automatically participate in Liquibase's locking mechanism. This table does not lock all DDL/DML across the database.

Therefore, the lock does not replace a schema change control process. Other migration tools, DBA actions, and manual changes still need to be coordinated within the deployment workflow.

## 6. Coordinating Environments, Spring Boot, and CI/CD

### 6.1. Multiple Environments

Each environment typically has its own target database and thus its own `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` state. A migration run on staging does not wait on production's lock if the two environments genuinely use two independent databases.

Within a single environment, every runner that can deploy to that database must agree on connection configuration, metadata catalog/schema, history table name, and lock table name. In particular, verify `liquibaseSchemaName` or equivalent settings when metadata tables live in a dedicated schema. If pipelines inadvertently create lock tables in different locations, synchronization breaks down between those pipelines.

### 6.2. Spring Boot with Multiple Replicas

Spring Boot can run Liquibase automatically on application startup. In a multi-replica deployment, multiple instances may start together and request migrations concurrently. If all share the same database and lock table, Liquibase serializes lock-requiring runs; remaining instances may have to wait.

Example configuration for running migrations from Spring Boot:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    liquibase-schema: migration_meta
```

In the example above, `liquibase-schema` specifies the schema housing Liquibase metadata; the schema name must already exist or have creation privileges granted per system design. Ensure every instance uses the exact same metadata configuration. If metadata is placed in the default schema, standardize the default schema across all instances.

For multi-replica systems, an often more predictable operational choice is running migrations in a dedicated deployment step before rolling out the application. If startup migrations remain enabled, account for lock wait times, startup timeouts, readiness probes, and the scenario where multiple instances restart simultaneously after an outage.

### 6.3. CI/CD and Parallel Runners

Pipelines may trigger migrations from multiple jobs or closely spaced deployments. For the lock to coordinate effectively, jobs targeting the same database must share the same lock table. You can allow jobs to wait on one another, or design the pipeline with a single migration stage executing prior to deploying application versions.

A CI/CD workflow should clearly define:

1. Target database and authentication credentials per environment.
2. Schema containing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
3. Root changelog, contexts/labels, and required parameters for selecting changesets.
4. Lock wait duration matched to expected migration runtime.
5. How runner, pipeline/job, and environment details are logged to cross-reference `LOCKEDBY` values.
6. The owner or procedure responsible for handling stale locks and verifying the schema after incidents.

Liquibase provides an option to configure lock wait time, commonly expressed as `changelogLockWaitTimeInMinutes` or the corresponding CLI flag `--changelog-lock-wait-time-in-minutes` depending on how it is configured. Increasing the wait time only makes a runner wait longer; it does not fix a hung lock-holding process and will not automatically release the lock.

## 7. Inspecting and Resolving a Held Lock

When a Liquibase command reports waiting on a lock, first determine whether the lock belongs to a legitimately running migration.

### 7.1. Reading Lock State

You can query the metadata table with the following read-only SQL, substituting the schema name if your system stores the table in a dedicated schema:

```sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM migration_meta.DATABASECHANGELOGLOCK;
```

Adjust schema names and table identifiers for your DBMS. On some systems, quotes or specific uppercase/lowercase casing rules matching how the table was created are required.

Interpreting the results:

- `LOCKED = FALSE`: the row does not show a process holding the lock; if a runner still reports waiting, verify the exact database, schema, and table name the runner is using.
- `LOCKED = TRUE`: inspect `LOCKGRANTED` for when the lock was issued and `LOCKEDBY` to locate the associated process.
- Missing table or missing control row: check access permissions, metadata schema configuration, and Liquibase initialization status; do not assume the database has never run migrations.

### 7.2. Verifying Ownership Before Unlocking

Correlate `LOCKEDBY` and `LOCKGRANTED` with Liquibase logs, application logs, pipeline history, pods/containers, and active sessions inside the database. Answer these questions:

- Which pipeline or instance initiated the migration?
- Is that process still alive and actively executing SQL?
- Is the migration taking long because of large data volume, slow DDL, or because it is stuck?
- Were any changes written to `DATABASECHANGELOG` or the schema before the process stopped?

If the process is still active, let it complete or address the slowdown according to operational procedures. Never run a lock-release command while the owner is still executing a migration: another process could acquire the lock and run concurrently, defeating synchronization.

### 7.3. Releasing a Stale Lock

Only after verifying that the lock-holding process is no longer running and no migration operation remains active should an operator release the lock. Liquibase provides the `release-locks` command to do this using the environment's own connection and metadata configuration:

```bash
liquibase \
  --url="jdbc:..." \
  --username="..." \
  --password="..." \
  --liquibase-schema-name=migration_meta \
  release-locks
```

This is an illustrative command template; replace the URL, credentials, and schema with actual configuration, and pass secrets using your system's secure mechanism. You can use the same configuration file or parameter-passing mechanism that the pipeline uses to avoid accidentally unlocking the lock table in another database.

After running it, query `DATABASECHANGELOGLOCK` again to confirm the lock was released. If the lock remains, recheck the target database/schema, metadata update permissions, and command logs. Do not blindly repeat the command without understanding the cause.

### 7.4. Checking Migration State Before Re-running

Releasing the lock only restores the ability to acquire execution rights; it does not repair schema state or undo an interrupted changeset. Before re-running `update`, do the following:

1. Inspect the most recent rows in `DATABASECHANGELOG` and compare them against the planned changesets.
2. Inspect the schema objects and data touched by the last changeset.
3. Determine whether the DBMS could roll back that DDL transaction and whether the changeset used `runInTransaction: false`.
4. If operations were partially applied without being recorded as complete, establish a controlled recovery or remediation plan before re-running.
5. Once verified, re-run the command in the proper environment and monitor logs until completion.

Especially with changesets containing multiple operations that cannot roll back atomically, unlocking and immediately re-running can cause statements to hit already-existing objects, partially transformed data, or broken preconditions. Address the actual database state first.

Do not manually update `LOCKED = FALSE`, delete rows, or drop the table as routine handling. Those actions bypass Liquibase's mechanisms, risk corrupting metadata, and can leave runners unable to coordinate consistently. Consider direct SQL intervention only within a controlled incident-remediation procedure after thoroughly understanding the version, table structure, and process state.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Having `DATABASECHANGELOGLOCK` means all database queries are locked | The lock coordinates Liquibase processes sharing that lock table; it does not block general application queries or direct SQL. |
| Old locks expire automatically based on `LOCKGRANTED` | The timestamp is for diagnostics. Do not treat it as a TTL to auto-unlock a migration that might still be running. |
| Two processes on the same database are always synchronized | They are only synchronized if they use the exact same lock table. Different schemas or table names create separate lock domains. |
| Clearing the lock is enough for migrations to continue safely | You must also inspect `DATABASECHANGELOG` and the schema because the prior command may have stopped mid-way. |
| The lock replaces `DATABASECHANGELOG` | The lock only coordinates execution; changeset history is still managed by `DATABASECHANGELOG`. |
| Increasing the wait timeout fixes a hung lock | Increasing wait time only extends how long a waiting runner polls. You still need to investigate and handle the lock owner. |

## 9. Sample Operational Scenario

**Scenario:** Two Spring Boot pods start at almost the same time. Both have Liquibase enabled and share the `orders` database and `migration_meta` metadata schema.

1. Pod A claims row `ID = 1`, sets `LOCKED = TRUE`, and begins executing the changelog.
2. Pod B checks the same table, sees the lock is held, and waits according to its polling configuration.
3. Pod A finishes the changesets and releases the lock.
4. Pod B subsequently acquires the lock, reads `DATABASECHANGELOG`, recognizes that A's changesets are already recorded, and does not re-run them.
5. Pod B releases the lock and continues starting up.

In this scenario, the lock prevents both pods from running migrations concurrently. However, both pods can still be affected by migration duration; therefore, operators need appropriate timeouts and readiness configurations. For multi-replica systems, running migrations in a separate deployment step can make rollouts more predictable.

**Incident variant:** Pod A is force-killed after acquiring the lock. Pod B keeps waiting and times out. The operator checks `LOCKEDBY`, locates Pod A and confirms it has stopped, inspects DB sessions and changeset state, and then runs `release-locks`. Next, they verify the schema and `DATABASECHANGELOG` before allowing the pipeline to run `update`. Thus, releasing the lock and recovering migration state are two distinct steps.

## 10. Design and Operations Checklist

- [ ] Runners targeting the same database share the same metadata schema and the same `DATABASECHANGELOGLOCK` table.
- [ ] The Liquibase account has the required privileges to read, create, and update metadata tables.
- [ ] The pipeline logs sufficient job/runner metadata to correlate with `LOCKEDBY`.
- [ ] Lock wait duration aligns with expected migration runtime and application/pipeline timeouts.
- [ ] For multi-replica Spring Boot apps, the team has explicitly decided between startup migrations and a dedicated deployment step.
- [ ] The stale-lock runbook requires verifying the lock-holding process before running `release-locks`.
- [ ] After releasing a lock due to an incident, the team inspects both `DATABASECHANGELOG` and actual schema state before re-running.
- [ ] Manual migration actions and external tools are also coordinated to avoid schema changes outside Liquibase's mechanism.

`DATABASECHANGELOGLOCK` is a metadata-layer coordination lock backed by state stored in the database, allowing it to synchronize processes across multiple machines. Its effectiveness depends on runners sharing a single lock table and operators handling stale locks properly. When properly combined with `DATABASECHANGELOG`, disciplined changelog/changeset workflows, and deployment pipelines, Liquibase can serialize migration runs to reduce contention and maintain consistent change history.
