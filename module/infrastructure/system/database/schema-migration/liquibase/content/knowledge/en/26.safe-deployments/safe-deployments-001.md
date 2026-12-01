# Pre-Change Impact Assessment in Production

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learned how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A syntactically valid changeset can still disrupt service, lock large tables, increase query latency, or render older application versions incompatible. Therefore, before making changes in production, the team must assess **technical, data, application, and operational impacts** against the actual state of the system.

This lesson belongs to the **Safe Deployments** chapter and focuses on how to analyze the scope of impact, identify risks, measure DDL/DML costs, verify compatibility between schema and application, prepare rollout/rollback plans, and establish stop conditions in the Liquibase release workflow. The goal is to turn a change request into a reviewable plan: knowing which objects are affected, who depends on them, how long the change takes, how failures can be detected, and what to do when results differ from expectations.

## 1. What Is an Impact Assessment?

An *impact assessment* is the process of predicting and verifying what can change when applying a migration to a live database serving users. It answers:

1. **What changes?** Tables, columns, constraints, indexes, views, routines, data, or privileges?
2. **Who is affected?** Applications, service versions, background jobs, reports, ETL, consumers, or DBAs?
3. **When does the impact occur?** During lock acquisition, scan/backfill, traffic cutover, or after new code is enabled?
4. **How severe is the impact?** Wait time, latency, write errors, storage growth, replication lag, or loss of compatibility?
5. **How will we detect it?** Metrics, logs, verification queries, alerts, and success criteria?
6. **What do we do if it fails?** Stop, retry, forward-fix, rollback, or restore from backup?

An assessment is not a bureaucratic form filled out after deciding to run a command. Its outcome must be able to influence the design: splitting changesets, batching, adding preconditions, reordering deployments, choosing a different DDL technique, or postponing the release.

A migration can be small in YAML lines yet large in impact. For example, an `ALTER TABLE` adding a column with a default on a table with hundreds of millions of rows can have vastly different costs across PostgreSQL, MySQL, and SQL Server versions. Similarly, adding a unique constraint is just one change type in a changelog, but it may require scanning data, building an index, and rejecting concurrent transactions writing duplicate values.

## 2. Identifying Change Scope Before Estimating Risk

Read the changeset and list every affected database object. Do not list only table names; record columns, constraints, indexes, data types, filter conditions, and related data.

| Category | Investigation Questions | Example Impact |
|---|---|---|
| Table/column | Adding, dropping, renaming, or changing type? How do nullability/defaults change? | Old applications do not recognize the new column or fail to write a required column |
| Keys/constraints | Adding PK, UNIQUE, FK, CHECK, or NOT NULL? | Existing data violates the rule or new transactions are rejected |
| Index | Regular, unique, expression, or partial index? | Consumes CPU/I/O/disk, impacts writes and locks |
| Data | Backfill, update, delete, import, or type conversion? | Long transactions, large logs, deadlocks, corrupted data |
| View/routine/trigger | Do definitions or dependencies change? | Reports, triggers, or stored procedures fail |
| Sequence/identity | Does the ID generator source or current value change? | Key collisions or unexpected sequence jumps |
| Schema/security | Owner, grant, role, policy, or search path? | Service loses privileges or inadvertently gains broader access |
| DB infrastructure | Partitioning, extensions, replication, collation? | Incompatible DDL or operational load spikes |

For each object, document the current state, desired state, target environment, and verification source. If a changeset invokes custom SQL or `sqlFile`, read the actual SQL statements; never assess solely from the ID name or comments.

## 3. Mapping Application and Database Dependencies

The schema is a contract between the database and all consumers. A table may be used by multiple services, batch jobs, and reports that the team authoring the migration does not directly own.

Check the following:

- Entity/ORM mappings, repositories, native SQL, and stored procedure calls.
- Other APIs/services reading tables or views directly.
- Scheduled jobs, schedulers, ETL/import/export pipelines, and operational scripts.
- Dashboards, BI tools, materialized views, and authorized ad hoc queries.
- Triggers, functions, foreign keys, and cascade behaviors.
- CDC, replication, outbox tables, or consumers relying on record structure.
- Older application versions still running during rolling deployments or application rollbacks.

For example: adding `customer.status` might be simple for the new service, but a legacy report using `SELECT *` and mapping results by column position could break. Renaming `customer.code` to `customer.external_code` can break batch jobs or other services even if the primary service has been updated.

### 3.1. Illustrative Dependency Diagram

```mermaid
flowchart TD
    APP[Customer API]
    BATCH[Batch import]
    REPORT[Reporting / BI]
    DB[(customer table)]
    VIEW[customer_summary view]
    CDC[CDC consumer]
    APP --> DB
    BATCH --> DB
    REPORT --> VIEW
    VIEW --> DB
    DB --> CDC
```

This diagram serves as a reminder that a change to one table can propagate across many read/write paths. Real diagrams must be verified against catalogs, source code, query logs, service registries, and data owners. Database metadata alone does not expose every SQL query embedded inside applications.

## 4. Assessing Risk Levels

A practical approach is to evaluate **likelihood**, **severity of impact**, **detectability**, and **recoverability** together. There is no need to pretend a single number accurately captures risk; the purpose is to surface factors that require additional controls on a migration.

| Level | Example | Typical Controls Needed |
|---|---|---|
| Low | Adding a new table with no consumers yet, little data, no impact on current flows | Review, validate, preview, and test on staging |
| Medium | Adding a nullable column to an active table, creating a small index | Check application compatibility, DDL duration, locks, and metrics |
| High | Adding UNIQUE/FK/NOT NULL on a large table, backfilling many rows | Data profiling, rehearsal, batch plan, backup, deployment window, and stop conditions |
| Very High | Dropping/renaming an active column, changing types with data conversion, dropping tables, or broad updates | Multi-phase design, confirmation from all consumers, rehearsed recovery, explicit approval |

### 4.1. Assessing Blast Radius

*Blast radius* is the scope of the system that can be affected if a change fails or performs slowly. Consider:

- One table or multiple schemas/databases?
- One tenant or all tenants?
- One service or multiple consumers?
- Only read queries or write transactions as well?
- Impact lasting a few seconds or throughout the entire backfill?
- Can the change be isolated by batch, tenant, or feature flag?

An index on a table shared across multiple services has a larger blast radius than an index on a job's internal table. An `UPDATE` statement without a bounding condition can affect the entire dataset and carry high risk even though it resides in a single changeset.

### 4.2. Assessing Detectability

Risk is harder to control when the system lacks metrics or queries to observe the impact. Before deploying, determine how to monitor:

- Lock waits, deadlocks, transaction duration, and active sessions.
- Query latency, throughput, timeouts, and application error rates.
- CPU, memory, disk I/O, temporary space, and WAL/redo logs.
- Replication lag/CDC lag and replica status.
- Number of rows inserted/updated, remaining rows, and constraint violations.
- DBMS, Liquibase, and application error logs.

Do not wait for users to report errors before realizing a migration has caused an impact. Choose metrics with clear thresholds and assign a responsible person to monitor them before starting.

## 5. Assessing Data Scale and Execution Cost

Before running DDL/DML in production, estimate the scale:

| Metric | What to Know | Why |
|---|---|---|
| Row count | Current row count and growth rate | Estimate scan/backfill duration |
| Table/index size | Data and index storage size | Predict disk, I/O, and build time |
| Write rate | Write transactions/second and peak | Evaluate lock contention |
| Read workload | Critical queries, frequency, latency | Detect query plan regressions |
| Transaction size | Rows updated per transaction | Evaluate lock duration and rollback cost |
| Replication | Lag, WAL/redo throughput, replica capacity | Prevent replicas from falling too far behind |
| Growth | Growth rate and retention period | Predict post-deployment storage cost |

On PostgreSQL, you can inspect table and index sizes:

```sql
SELECT
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_total_relation_size(
        quote_ident(schemaname) || '.' || quote_ident(relname)
    )) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(
    quote_ident(schemaname) || '.' || quote_ident(relname)
) DESC;
```

This is a PostgreSQL example; catalogs and row count estimation methods differ across other DBMSs. Statistics may not be exact and do not replace measurements on a data clone. When running queries involving large scans in production, align with the DBA on timing and allowable load.

## 6. Assessing DDL and Lock Impact

DDL is often assumed to be instantaneous because it is a single statement. In practice, a change may require metadata locks, table scans, data rewrites, index builds, or waiting for active transactions to finish.

Before adding a column, changing a type, adding a constraint, or creating an index, determine:

1. Does the DBMS and version support online/in-place operations?
2. What type of lock does the statement acquire and how long might it hold it?
3. Does it require scanning/rewriting the entire table?
4. Can it run concurrently with write traffic?
5. Does it require extra temporary disk space or WAL/redo log capacity?
6. If the statement waits too long for a lock, is cancelling it safe?
7. If it fails mid-way, can the object or index be left in an incomplete state?

### 6.1. PostgreSQL: Lock Timeout and Statement Timeout

In an appropriate PostgreSQL scenario, you can bound lock wait time and statement execution time:

```sql
SET lock_timeout = '5s';
SET statement_timeout = '10min';
```

The values above are only examples for a test session, not universal recommended thresholds for all production systems. `lock_timeout` limits how long to wait for a lock; `statement_timeout` limits statement execution duration. Session/transaction scope and how the driver executes multiple statements must be verified.

Do not set timeouts by prepending a `SET` statement in a changeset and assuming it reliably applies to the subsequent DDL across all configurations. Verify whether Liquibase executes them in the same connection/session and transaction as expected.

### 6.2. Creating Indexes on Active Tables

On PostgreSQL, `CREATE INDEX CONCURRENTLY` can reduce write locking compared to standard index creation, but it has its own constraints: it cannot run inside a standard transaction block, can leave an invalid index behind if it fails, and requires a remediation plan. Usage via Liquibase must be tested with `runInTransaction`, the target version, and the actual driver.

On MySQL, SQL Server, Oracle, and other DBMSs, online/in-place DDL has different syntax, limitations, and terminology. Do not copy PostgreSQL SQL verbatim or assume its locking behavior applies to other DBMSs.

### 6.3. Adding Columns with Defaults

Adding a nullable column without a default differs significantly from adding a `NOT NULL` column with a default on a large table. Certain DBMS versions optimize specific cases, but not every default expression or DDL variant avoids a table rewrite. Check the exact DBMS version and generated SQL rather than drawing conclusions from a small test database.

## 7. Assessing Constraint Changes and Data Validity

A new constraint can cause previously accepted transactions to be rejected. Before adding one:

- UNIQUE: search for duplicates matching the exact columns/combinations/expressions, collation, and NULL rules.
- NOT NULL: count NULLs, identify backfill sources, and decide how to handle existing rows.
- FOREIGN KEY: find orphans, check data types and indexes on referenced/referencing columns.
- CHECK: profile values outside the valid domain and verify business rules.
- PRIMARY KEY: ensure a stable, non-null, unique key.

Example duplicate check before adding a unique constraint:

```sql
SELECT tenant_id, email, COUNT(*) AS duplicate_count
FROM customer
WHERE email IS NOT NULL
GROUP BY tenant_id, email
HAVING COUNT(*) > 1;
```

The query must reflect the exact unique key planned. If the business logic is case-insensitive or trims whitespace, check using the same normalized expression as the index/constraint. Do not rely on a plain `GROUP BY` result to guarantee a functional unique index will succeed.

### 7.1. Preconditions Do Not Lock Data

Liquibase can use `preConditions` to halt when data does not meet a condition:

```yaml
databaseChangeLog:
  - changeSet:
      id: "SAFE-2101-add-customer-email-unique"
      author: "customer-platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |-
              SELECT COUNT(*)
              FROM (
                  SELECT tenant_id, email
                  FROM customer
                  WHERE email IS NOT NULL
                  GROUP BY tenant_id, email
                  HAVING COUNT(*) > 1
              ) duplicate_groups
      changes:
        - addUniqueConstraint:
            tableName: customer
            columnNames: tenant_id, email
            constraintName: uq_customer_tenant_email
```

This example checks the count of duplicate groups per tenant/email pair before creating the unique constraint. Syntax and return types must be verified on the specific DBMS/Liquibase version.

Preconditions are a useful guardrail, but they **do not eliminate race conditions**: another process can write duplicates after the check query runs and before the DDL executes. The database constraint remains the true invariant enforcer; writers must be controlled and tested under realistic workloads.

## 8. Assessing Data Migration and Backfill Impact

Data migrations are often riskier than small schema changes because they directly modify live business data.

Before running a backfill, determine:

- Row scope: entire table, by tenant, by date, or by status?
- Transformation rules: is there any data loss, rounding, normalization, or semantic change?
- Volume and rate: how many rows total, batch size, and estimated duration?
- Idempotency: can re-running a batch produce corrupted data or duplicate updates?
- Concurrent writes: will applications continue modifying the same rows during backfill?
- Transactions: commit per batch or everything in one transaction?
- Logs and replication: WAL/redo volume, binlog, CDC events, and replica lag?
- Verification: row counts, business checksums, null/invalid counts, and spot-check samples?

### 8.1. Avoiding Giant Transactions

Example of a full-table update statement:

```sql
UPDATE customer
SET normalized_email = lower(trim(email))
WHERE normalized_email IS NULL;
```

On a small table, this statement may be acceptable. On a very large table, it can hold locks for a long time, generate massive WAL volume, slow down replicas, and make rollbacks expensive. Evaluate batching by a stable key or partition, throttling throughput, and tracking progress.

A batch must have clear termination criteria to avoid infinite reprocessing. For example, use an ascending key or a processing status column; however, pagination must account for newly inserted rows during execution and key ordering. Do not use `OFFSET` on a continuously changing table without evaluating cost and stability.

### 8.2. Recording Before-and-After Metrics

Establish a baseline:

| Metric | Before Migration | After Migration | Pass Criteria |
|---|---:|---:|---|
| Total rows in scope | Recorded | Recorded | No unexpected row loss |
| Rows needing backfill | Recorded | Recorded | 0 remaining or explained remainder |
| Error/unconvertible rows | Recorded | Recorded | Handled per policy |
| Rows modified | Recorded | Recorded | Matches approved scope |
| Replication lag | Recorded | Recorded | Returns within operational threshold |
| Duration/lock wait | Recorded | Recorded | Within set limits |

If changing financial data, balances, order statuses, or access permissions, business reconciliation is required—not just row counts.

## 9. Checking Application-Schema Compatibility

A safe migration must account for multiple application versions running simultaneously. Rolling deployments typically do not replace all instances instantaneously; old and new versions may read/write to the database at the same time.

Ask:

- Does the old version ignore the new column?
- Can the new version run before the new column exists?
- When renaming/dropping a column, do any consumers still access the old name?
- When adding NOT NULL, do all writers already supply a value?
- When changing enums/statuses, does old code understand the new values?
- When changing data formats, have batch jobs/CDC/BI been updated?
- If the application rolls back, will the new schema remain compatible?

### 9.1. Expand–Migrate–Contract Strategy

For breaking changes, split into phases:

1. **Expand:** add new columns/tables in a backwards-compatible way; keep old structures intact.
2. **Deploy compatible code:** new application reads both old and new structures; writers are updated to maintain necessary data.
3. **Migrate:** backfill historical data in batches, reconcile, and switch reads to the new structure.
4. **Observe:** monitor legacy instances, jobs, and consumers; confirm no remaining access to old structures.
5. **Contract:** in a subsequent release, remove old columns/constraints once zero dependencies are confirmed.

For example, renaming `customer.name` to `customer.display_name`: add `display_name`, backfill from `name`, deploy code reading/writing the new structure, observe, and only then drop `name`. Do not rename/drop directly in the same release if older application versions are still running.

### 9.2. Compatibility During Application Rollback

Rolling back an application does not necessarily entail rolling back the database. An old application version may run fine on an expanded schema, but fail if the schema has already been contracted. Therefore, design migrations to preserve backwards compatibility during the window when application rollback may occur.

## 10. Evaluating Changes by DBMS and Version

Liquibase provides abstractions across many DBMSs, but it does not make all DDL behave identically.

| Topic | DBMS-Specific Questions |
|---|---|
| DDL transactions | Does the statement commit implicitly? Can it roll back atomically? |
| Locks | What lock type is acquired and for how long? |
| Indexes | Is online/concurrent build supported? Can an invalid index remain after failure? |
| Type conversion | Does it rewrite the table, truncate, or fail on existing values? |
| Default/identity | How do default and sequence behaviors differ? |
| Constraints | Does it validate immediately or support unvalidated/not-trusted states? |
| Collation | Do string comparisons, uniqueness, and indexes differ across environments? |
| Partitions | Does DDL propagate automatically to partitions or require per-partition handling? |
| Replication | How are DDL/DML replicated? Does it affect replicas/CDC? |

Record the exact DBMS, version, and driver used in staging. Do not use a successful PostgreSQL run to approve SQL for MySQL or SQL Server. When a changelog contains DBMS-specific SQL, scope it appropriately with `dbms`/context/label and test all deployment branches.

## 11. Reviewing Liquibase Changesets Before Release

For each changeset, review at minimum:

- Are `id`, `author`, filename, and `logicalFilePath` stable?
- Does the change type match the intended goal?
- Do `preConditions` block invalid states?
- Do `contextFilter`, labels, and `dbms` route changes to the intended environments?
- Are SQL/SQL files packaged and resolvable at runtime?
- Is `runInTransaction` appropriate for the DBMS/change type?
- Does the rollback actually restore data or only revert schema?
- Should the changeset be split to bound transactions and blast radius?
- Can it be safely retried if the process is interrupted?

### 11.1. Safe Expand Example: Adding a Nullable Column

An initial step of the expand strategy:

```yaml
databaseChangeLog:
  - changeSet:
      id: "SAFE-2102-expand-customer-display-name"
      author: "customer-platform"
      comment: "Add new column for phased display name migration"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: display_name
                  type: VARCHAR(150)
                  constraints:
                    nullable: true
      rollback:
        - dropColumn:
            tableName: customer
            columnName: display_name
```

This changeset only adds a nullable column if the table already exists. It illustrates separating the expand step; it does not automatically backfill data, does not prove all consumers are compatible, and does not make a `dropColumn` rollback safe once new data has been written to that column.

### 11.2. Scoping Execution Boundaries

Contexts/labels can filter changesets, but they are not an authorization mechanism or proof of the target database. Verify that:

- Identical filters are passed across `status`, `update-sql`, and `update`.
- Changesets only run on supported DBMSs.
- Seed/test data is never applied to production.
- No unexpected master changelog is auto-executed by Spring Boot.

### 11.3. Never Modify Already-Deployed Changesets

Liquibase stores identifiers and checksums in `DATABASECHANGELOG`. Once deployed, keep `id`, `author`, logical path, and changeset content unchanged. New requirements must be expressed as new changesets. Never edit checksums or delete history rows to bypass warnings during release preparation.

## 12. Validation, Preview, and Rehearsal Workflow

A typical verification sequence includes:

```bash
# Validate changelog structure
liquibase --defaults-file=liquibase.properties validate

# Check pending changesets with selected filters
liquibase --defaults-file=liquibase.properties status

# Generate expected SQL before execution
liquibase --defaults-file=liquibase.properties update-sql
```

After reviewing the SQL and test database state:

```bash
liquibase --defaults-file=liquibase.properties update
```

`validate` does not prove the SQL will succeed against production data. `status` does not verify full safety. `update-sql` shows generated SQL but does not simulate load, locks, replication, or all runtime conditions. Only a rehearsal on an equivalent database measures actual duration and runtime behavior.

### 12.1. Rehearsal on a Production-Like Clone

A meaningful rehearsal should closely match real conditions:

- Same DBMS/version, extensions, collation, and relevant configuration.
- Schema and `DATABASECHANGELOG` history from the current release.
- Data scale and distribution close to production; sensitive data protected/anonymized.
- Representative read/write load and background processes for the workload being evaluated.
- Exact same artifact, Liquibase version, driver, changelog, and CSV/SQL resources to be deployed.

Measure step durations, lock waits, query latency, WAL/redo, disk usage, replication lag, and processed row counts. If the rehearsal uses a much smaller database, explicitly document its limitations and do not extrapolate timing linearly without justification.

## 13. Planning a Phased Rollout

For high-risk changes, divide the plan into gated phases with checkpoints:

| Phase | Tasks | Gate to Proceed |
|---|---|---|
| Preparation | Backup, verify URL/schema, privileges, version, locks, and metrics | Correct database, recoverable backup |
| Expand | Add compatible structures, keep old columns | Old application continues operating normally |
| Migrate | Batched backfill/conversion | Reconciliation passes, lag/latency within thresholds |
| Switch | Enable code reading/writing new structures or toggle feature flag | Error rate and data consistency verified |
| Observe | Monitor services, jobs, CDC, reports, and queries | Zero remaining legacy dependencies |
| Contract | Remove old structures in a separate release | Confirmed zero active consumers |

Not every change requires all six phases. For minor changes, the process can be streamlined. However, when breaking compatibility or touching large datasets, checkpoints must be explicitly defined.

### 13.1. Choosing a Deployment Window

Select timing based on workload and support availability:

- Avoid peak hours if DDL/DML may contend for resources.
- Avoid overlapping with heavy batch jobs, ETL, backups, or maintenance.
- Ensure database and application engineers are actively monitoring throughout the change.
- Allow enough time for post-deployment observation, not just command execution.
- Have a stop plan ready if lock, latency, lag, or error thresholds are exceeded.

"Running at night" is not automatically safe: nightly batch jobs may represent the heaviest workload, and support staff may not be readily available.

## 14. Backup, Restore, and Recovery Planning

Before any change with potential for data loss, identify:

1. Latest backup/snapshot and its timestamp.
2. DBMS point-in-time recovery (PITR) or log archiving mechanisms.
3. Acceptable RPO/RTO for the service.
4. Person responsible for initiating and verifying a restore.
5. Target environment for test restores and data validation methods post-restore.
6. Impact on replication, CDC, privileges, and application connections.

An untested backup does not prove recoverability. For critical changes, rehearse restores according to operational procedures and record timing/limitations.

## 15. Rollback or Forward-Fix?

Not every incident should trigger a database rollback.

| Scenario | Potentially Suitable Option | Why |
|---|---|---|
| Added nullable column, no consumers writing data yet | Rollback may be feasible after verification | Little new data to preserve |
| Backfill overwrote old values | Snapshot restore or forward-fix may be safer | Rollback does not know previous values |
| New application errors while expanded schema stays compatible | Rollback application, keep schema | Avoids unnecessary DDL operations |
| New index degrades queries or fails build | Evaluate drop/rebuild based on index state and DBMS | May only require index remediation |
| Already contracted and dropped old column | Restore/PITR or forward migration | Old data may already be lost |

Liquibase rollback executes the reverse operations declared/generated for a changeset; it does not automatically restore deleted data or overwritten values. Before choosing rollback, inspect `rollback-sql`, check data written after deploy, and ensure the target application version is compatible with the rolled-back schema.

When safe reversal is impossible, a forward-fix via a new changeset is often easier to control: fixing the issue from the current state, preserving history, and avoiding loss of valid data.

## 16. Setting Stop Criteria and Success Conditions

Before running, clearly define what triggers a halt:

| Monitored Signal | Example Stop Criteria (Must Be Tuned to Real SLOs) |
|---|---|
| Lock wait | Exceeds approved wait threshold or disrupts online transactions |
| Query latency | p95/p99 exceeds budget continuously |
| Error rate | DB/application error rate rises above baseline |
| Replication lag | Exceeds threshold impacting read replicas/CDC |
| Backfill | Abnormally low throughput, deadlocks, or out-of-scope row counts |
| Disk/WAL/redo | Usage approaches safety threshold |
| Data validation | Unexpected counts of invalid, null, duplicate, or orphan rows |
| Liquibase lock | Another process holds the lock or job status is unclear |

Thresholds must come from SLOs, baselines, and system capacity—never copy example numbers as production standards. Clearly specify who holds authority to proceed/stop, how to cancel the job, and conditions for resuming.

Success criteria must also be measurable: migration completed, metadata recorded accurately, schema matches desired state, data reconciliation passed, applications healthy, metrics back within thresholds, and zero failing consumers.

## 17. Sample Production Runbook

A runbook can be structured sequentially:

**Before Starting**

- Confirm ticket/release, approvers, and on-call operator.
- Verify JDBC URL, database, schema, DBMS/version, and migration account.
- Confirm backup/restore point, replication health, and Liquibase lock status.
- Record baseline metrics and confirm no competing deployments.
- Run `validate`, `status`, `update-sql`; archive review output.
- Review preconditions, SQL, data scope, and rollback/forward-fix plans.

**During Execution**

- Start the exact job/artifact with the exact filters.
- Monitor locks, active sessions, latency, error rates, disk, WAL/redo, and lag.
- Track batches/rows processed, not just CLI progress output.
- Stop if defined thresholds are breached; capture actual state before taking next actions.

**After Execution**

- Inspect `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Verify schema, constraints, indexes, and data.
- Check applications, jobs, reports, CDC, and critical queries.
- Monitor metrics throughout the designated observation window.
- Document results, discrepancies, decisions, and accountable owners.

## 18. Integration with Spring Boot and CI/CD

Spring Boot can run Liquibase automatically on application startup:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

For risky production migrations, the team must explicitly decide whether to run Liquibase via a dedicated CLI/job or via application startup. Avoid having multiple application instances carrying different artifacts/changelogs concurrently attempting schema changes during a rolling deployment.

A controlled pipeline:

```text
Pull request
    |
    v
Review changeset + dependency + impact assessment
    |
    v
Validate + status + update-sql
    |
    v
Rehearsal on equivalent database
    |
    v
Reconcile timing, locks, data, and metrics
    |
    v
Approval + backup/restore readiness
    |
    v
Phased deploy + monitoring
    |
    v
Post-deploy verification
```

The pipeline should use the exact same Liquibase version, JDBC driver, extensions, changelog, and CSV/SQL resources as the release. Secrets must be retrieved from a secret manager and never printed to logs. Deployment jobs must halt if validation/rehearsal fails; never treat `update-sql` successfully generating SQL as sufficient for automatic production approval.

## 19. Impact Assessment Template for a Changeset

Before review, fill out the following table for each change:

| Item | Details to Record |
|---|---|
| Goal | Why does the business need this change? |
| Changeset | ID, author, file, and release |
| Database | DBMS/version, database/schema, environment |
| Objects | Affected tables/columns/indexes/constraints/views/routines |
| Consumers | Dependent services, ORMs, jobs, ETL, BI, CDC |
| Data | Row count, duplicates/nulls/orphans, backfill scope |
| Performance | Locks, scan/rewrite, index build, I/O, WAL/redo |
| Compatibility | Old/new application versions, rolling deployment |
| Plan | Expand/migrate/switch/contract phases and execution window |
| Verification | Validate, SQL preview, rehearsal, reconciliation queries |
| Observability | Metrics, logs, alerts, stop thresholds, and owner |
| Recovery | Rollback, forward-fix, snapshot/PITR, and limitations |
| Approval | Technical reviewer, DBA, business owner, release manager |

Do not leave critical cells marked simply as "checked" without evidence. Attach links to SQL previews, rehearsal results, reconciliation queries, or approval tickets according to internal standards.

## 20. Common Impact Assessment Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Reading only YAML, ignoring actual SQL | Missing dangerous DML/DDL inside sql or sqlFile | Review all referenced resources |
| Testing only on a small database | Misestimating duration, locks, and disk usage | Rehearse on a production-scale clone |
| Checking schema only, ignoring data | Constraint creation fails or data converts incorrectly | Profile duplicates/nulls/orphans/domains beforehand |
| Forgetting consumers outside the primary service | Reports, batches, or CDC break | Build a dependency map and confirm with owners |
| Assuming DDL is always fast/transactional | Prolonged locks or partial states | Verify DBMS/version and per-change-type behavior |
| Using preconditions instead of data locking | Race condition between check and DDL | DB constraints, writer coordination, and rehearsal |
| Ignoring old application versions | Rolling deployment breaks compatibility | Expand–migrate–contract |
| Treating rollback as data recovery | Loss of new data or overwritten values | Backup/PITR, snapshots, and forward-fix |
| Having no stop criteria | Migration continues while system degrades | Set thresholds and decision owner beforehand |
| Multiple mechanisms running migrations | Competing changesets or re-execution | Designate a single migration flow with an owner |

## 21. Practice Exercise: Assessing a Change Before Production

Suppose we need to add `customer.display_name`, backfill it from `customer.name`, migrate applications to the new column, and later drop the old column. Practice on a test database:

1. List consumers of `customer.name`: APIs, ORMs, batches, reports, CDC, and jobs.
2. Measure row count, table size, NULL ratio, string lengths, and write rate.
3. Identify DBMS/version, locks, transactions, and the lowest-impact way to add the column.
4. Write the expand changeset adding nullable `display_name`; review preconditions and rollback.
5. Run `validate`, `status`, `update-sql`; save the SQL preview.
6. Rehearse on a suitably scaled clone; measure duration, locks, WAL/redo, and replication lag.
7. Design a checkpointed batched backfill; define retry/idempotency conditions and reconciliation queries.
8. Deploy code capable of compatible reads/writes; verify older versions still run.
9. Run backfill, verify row counts, and compare `name`/`display_name` values.
10. Monitor consumers and only contract once zero access to the old column is confirmed.
11. Rehearse application rollback, forward-fix, and restore on a test database.
12. Write a runbook containing stop thresholds, responsible owners, and post-deployment checks.

### Pre-Production Approval Checklist

- [ ] Goal, changeset, and database/schema scope are clearly defined.
- [ ] All affected tables/columns/constraints/indexes/views/routines and related SQL resources are listed.
- [ ] Consumers and dependencies outside the primary application are identified.
- [ ] DBMS/version, locks, transactions, online DDL, and environment differences are verified.
- [ ] Row counts, sizes, write rates, and data quality have been measured.
- [ ] UNIQUE/FK/NOT NULL/CHECK have pre-check data validation queries.
- [ ] Data migrations have a batch plan, retry/idempotency, and reconciliation.
- [ ] Compatibility between old/new application versions is ensured during rolling deployment.
- [ ] `validate`, `status`, `update-sql`, and rehearsal on an equivalent database pass requirements.
- [ ] Backup/snapshot/PITR exists and restore procedures have been appropriately tested.
- [ ] Rollback/forward-fix is evaluated against real data, not just YAML.
- [ ] Metrics, alerts, stop thresholds, and decision makers are defined.
- [ ] No competing migrations/jobs exist; deployment flow owner is clear.
- [ ] Approvals, runbook, and post-deployment verification criteria are in place.

**Conclusion:** pre-change impact assessment in production is the bridge between a valid changelog and a controlled deployment. Teams must understand dependencies, data, scale, locks, DBMS behavior, application compatibility, and recoverability; then verify via `validate`, SQL previews, rehearsals, and metrics. When risks are measured, rollouts are phased, and stop criteria are explicit, Liquibase helps manage changes in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` with transparent history and coordination across development, DBAs, operations, Spring Boot, and CI/CD.
