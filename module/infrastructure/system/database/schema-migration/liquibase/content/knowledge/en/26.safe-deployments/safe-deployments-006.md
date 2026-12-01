# Online DDL Considerations and DBMS-Specific Capabilities

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Safe Deployments** chapter focuses on evaluating **online DDL** and the actual capabilities of each database management system before designing a migration.

Online DDL is a set of mechanisms allowing structural database changes while applications continue reading and writing to a certain degree. Examples include concurrent index builds, staged constraint additions, adding columns via algorithms that avoid full-table copies, or online index rebuilds. However, **online does not mean lock-free, wait-free, resource-free, or outage-proof**. Most DBMSs still require metadata locks or brief locks at certain points; some operations also create data copies, increase I/O, bloat transaction logs, and spike replication lag.

The goal is to evaluate a change by DBMS type, version, engine, object type, and data scale; choose between generic Liquibase change types or DBMS-specific SQL; split migrations into compatible steps; and verify state before, during, and after deployment.

## 1. What Problems Does Online DDL Solve?

**DDL (Data Definition Language)** comprises statements that alter structure such as CREATE, ALTER, DROP, CREATE INDEX, and constraint management operations. On small tables or low-load environments, many DDL statements finish quickly. On tables with millions or billions of rows, the same operation can:

- Hold locks that force write or read queries to wait.
- Scan or rewrite the entire table.
- Build indexes with heavy I/O.
- Spike transaction logs, redo/undo, or WAL.
- Increase replication lag and pressure on replicas.
- Require extra temporary space or disk capacity.
- Exhaust connection pools as requests queue behind locks.
- Prolong deployment duration and exceed CI/CD timeouts.

Online DDL attempts to reduce blocking or divide work into phases so applications remain operational. Specific mechanisms vary by DBMS and operation. One DBMS may support online index builds yet lack online data type changes; the same ALTER TABLE statement may run online in a newer version while copying the table in an older version.

### Online Does Not Equal Zero-Downtime

An operation labeled online may still need to:

1. Acquire a brief initial lock to verify structure and prepare metadata.
2. Scan data while permitting some DML operations.
3. Synchronize changes occurring during the scan.
4. Acquire a brief final lock to swap metadata.
5. Wait for older transactions to finish or wait to acquire a lock.

If a long-running transaction holds a lock or references the table, DDL may wait before starting. Once DDL enters the wait queue, some DBMSs may force subsequent requests to queue behind it. Therefore, monitor lock waits and set appropriate timeout policies.

## 2. Dimensions to Evaluate Before Choosing Online DDL

Do not decide based solely on keywords like ONLINE or CONCURRENTLY in the command name. Evaluate at least the following factors:

| Factor | Questions to Answer |
|---|---|
| DBMS and version | Does the specific server support this operation? |
| Edition/license | Does the online feature depend on edition, license, or configuration? |
| Object type | Regular table, partitioned table, index, view, or constraint? |
| Storage engine | Does the engine support the corresponding online DDL? |
| Algorithm | Metadata-only, in-place, concurrent, or full copy/rebuild? |
| Lock level | How much concurrent read/write is permitted? Are there brief start/end locks? |
| Data | Table size, row count, row width, indexes, and data distribution? |
| Resources | Free disk, temporary space, CPU, I/O, and transaction logs? |
| Replication | Are there replicas, CDC, logical replication, or downstream consumers? |
| Rollback | Is it reversible? Can committed operations be recovered? |
| Application | Are old/new code versions compatible with the schema at each phase? |
| Observability | Can progress, locks, errors, and post-conditions be monitored? |

Distinguish **algorithm**, **lock mode**, and **transaction semantics**. For example, an INPLACE algorithm does not necessarily avoid rebuilding data; LOCK=NONE may still acquire metadata locks; and an online DDL statement may still implicitly commit and not roll back like DML.

## 3. Online DDL Capabilities by DBMS

The following table is directional guidance, not a guarantee for every version. Before production, consult documentation for the exact DBMS/version/edition and test on a clone with production-like scale and workload.

| DBMS | Common Mechanisms | Key Caveats |
|---|---|---|
| **PostgreSQL** | CREATE INDEX CONCURRENTLY; NOT VALID/VALIDATE CONSTRAINT; lock modes | Concurrent indexes cannot run inside a transaction block; some ALTER TABLE commands still take strong locks; failed indexes can remain invalid |
| **MySQL (InnoDB)** | Online DDL with ALGORITHM and LOCK; INSTANT/INPLACE/COPY | Support varies by operation/version; metadata locks still apply; DDL implicitly commits |
| **MariaDB** | Online/instant ALTER depending on version and engine | Do not assume identical behavior to MySQL; check syntax, algorithms, and specific limits |
| **SQL Server** | Online index create/rebuild; resumable operations where supported | Depends on version, edition, index/object type; still needs brief locks and disk space |
| **Oracle Database** | Online index operations, online redefinition, and DBMS_REDEFINITION | Features/limits depend on version, objects, and licensing; DDL implicitly commits |
| **SQLite** | Simple ALTER TABLE operations; typically rebuilds table for complex changes | Limited online capability, single writer at a time; plan for locks and downtime |

There is no universal Liquibase attribute that makes DDL online across all DBMSs. Liquibase orchestrates migrations; online behavior comes from the SQL statement and the database engine.

## 4. PostgreSQL: CREATE INDEX CONCURRENTLY

PostgreSQL supports **CREATE INDEX CONCURRENTLY** to build indexes without blocking INSERT, UPDATE, and DELETE operations the way standard CREATE INDEX does. This mechanism still consumes significant resources and may wait for active transactions.

Example:

~~~sql
CREATE INDEX CONCURRENTLY idx_invoice_status_created
ON public.invoice (status, created_at);
~~~

Characteristics to remember:

- Executes in multiple phases and scans the table multiple times.
- May wait for old transactions or snapshots to finish.
- Consumes CPU, I/O, and index disk space.
- Cannot execute inside a transaction block.
- If it fails, it can leave behind an invalid index.
- Not all index types or partitioned tables behave identically; check version and table type.

### Integrating into Liquibase

Because PostgreSQL forbids CREATE INDEX CONCURRENTLY inside a transaction block, the changeset must set **runInTransaction: false**. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 040-create-invoice-status-created-index
      author: billing-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: invoice
        - columnExists:
            schemaName: public
            tableName: invoice
            columnName: status
        - not:
            - indexExists:
                schemaName: public
                tableName: invoice
                indexName: idx_invoice_status_created
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_invoice_status_created
              ON public.invoice (status, created_at);
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS
              public.idx_invoice_status_created;
~~~

Notes:

- **A non-transactional changeset should contain one independent operation.** If there are multiple statements and a later one fails, earlier ones have already taken effect.
- **runInTransaction: false is not an "enable online" flag.** It only prevents wrapping the changeset in a transaction; the CONCURRENTLY keyword itself selects PostgreSQL's concurrent mechanism.
- **indexExists is insufficient to prove an index is valid.** Check metadata after execution.
- **Rollback must also respect transaction semantics.** DROP INDEX CONCURRENTLY has its own constraints and must be tested.
- Never add `MARK_RAN` to skip duplicate-name errors without verifying the index definition and validity state.

Checking status:

~~~sql
SELECT
    ns.nspname AS schema_name,
    idx.relname AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_class AS idx
JOIN pg_namespace AS ns ON ns.oid = idx.relnamespace
JOIN pg_index AS i ON i.indexrelid = idx.oid
WHERE ns.nspname = 'public'
  AND idx.relname = 'idx_invoice_status_created';
~~~

If `indisvalid = false`, the index fails post-conditions. Confirm the build process has stopped, inspect logs and dependencies, and only then decide on drop/recreate or appropriate remediation.

## 5. PostgreSQL: Staged Constraint Addition

On large tables, adding a foreign key or check constraint and validating all existing data in one step can create unwanted load or locks. PostgreSQL allows certain constraints to be added with **NOT VALID**, then verifying existing rows later via **VALIDATE CONSTRAINT**.

Foreign key example:

~~~sql
ALTER TABLE public.invoice
ADD CONSTRAINT fk_invoice_customer
FOREIGN KEY (customer_id)
REFERENCES public.customer(id)
NOT VALID;
~~~

Then, in a separate step:

~~~sql
ALTER TABLE public.invoice
VALIDATE CONSTRAINT fk_invoice_customer;
~~~

Meaning:

- The constraint is created and enforced on new changes per PostgreSQL rules.
- Existing rows are not scanned/validated immediately in the first step.
- VALIDATE CONSTRAINT checks existing rows.
- Separating the two phases lets you control validation timing and window.

However, ADD CONSTRAINT still requires a lock to update metadata; NOT VALID does not mean lock-free. VALIDATE also consumes resources and can wait on or contend with workloads. For check constraints, PostgreSQL likewise supports NOT VALID/VALIDATE in documented cases. Do not apply this pattern to every constraint type: for instance, unique constraints rely on unique index builds and have no equivalent NOT VALID syntax.

Liquibase changesets can manage each step separately using PostgreSQL SQL and `dbms: postgresql`. Keep changesets small so you can pinpoint which step ran if validation fails.

## 6. PostgreSQL: Controlling Locks and Timeouts

DDL requires locks even when online mechanisms exist. In PostgreSQL, session timeout settings include:

- **lock_timeout**: limits how long a statement waits to acquire a lock.
- **statement_timeout**: limits total statement execution time.
- **idle_in_transaction_session_timeout**: terminates sessions holding open idle transactions too long.

Example inspecting configuration:

~~~sql
SHOW lock_timeout;
SHOW statement_timeout;
~~~

Choose timeouts based on SLAs and maintenance windows. Too short a timeout causes repeated migration failures; too long a timeout leaves application requests queued. Plan to abort and retry in another window if locks cannot be acquired, rather than waiting indefinitely.

Monitor waiting sessions:

~~~sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start;
~~~

Visibility of session details varies by role. In production investigations, use approved monitoring tools and authorized roles.

## 7. MySQL InnoDB: ALGORITHM and LOCK

MySQL InnoDB supports online DDL for many operations via algorithms and lock modes:

- **INSTANT**: metadata-only change for supported operations, typically avoiding table rebuilds.
- **INPLACE**: performs changes in place where supported; may still rebuild or scan data.
- **COPY**: creates/copies a new table and migrates data; usually resource-intensive with higher concurrency impact.
- **LOCK=NONE/SHARED/EXCLUSIVE**: specifies the DML concurrency permitted during execution, within operation/version support.

Algorithm names must not be oversimplified. **INPLACE does not mean zero data copying**, and **INSTANT only applies to operations supported in the target version and table format**.

Example adding an index in MySQL InnoDB:

~~~sql
ALTER TABLE invoice
ADD INDEX idx_invoice_status (status),
ALGORITHM=INPLACE,
LOCK=NONE;
~~~

This illustrates a case where MySQL supports online index creation. If the server version, engine, or table structure does not support the requested algorithm/lock, the statement fails. Specifying these clauses explicitly prevents silently falling back to an unintended lock level or copy algorithm; verify syntax and capabilities on the exact version.

### INSTANT Does Not Apply to Every ALTER

Adding columns, changing types, dropping columns, changing defaults, or modifying indexes have varying limits across MySQL versions. An operation that runs INSTANT on a newer version may require INPLACE/COPY on an older version. Engine, row format, generated columns, indexes, and table attributes also affect support.

Before choosing an algorithm:

1. Check server version and InnoDB engine details.
2. Consult online DDL documentation for that exact ALTER type.
3. Test on an equivalent schema with near-production-scale data.
4. Record the accepted algorithm/lock behavior.
5. Configure timeouts and monitor metadata locks.
6. If required online concurrency cannot be met, halt and plan an alternative approach.

### Metadata Locks

Even when DDL supports LOCK=NONE for most of its run, MySQL still requires **metadata locks (MDL)** at certain phases. Long-running transactions touching the table can hold metadata locks and block ALTER. While DDL waits, incoming requests may queue behind it depending on the scenario.

Monitor processlist, performance_schema metadata_locks, or approved observability tools. Before deploying, check for long transactions and idle-in-transaction connections.

## 8. MariaDB: Not Identical to MySQL

MariaDB offers various online and instant DDL mechanisms, but its evolution and support matrix differ from MySQL. Never assume:

- Identical ALGORITHM names cover identical operations.
- Identical ALTER TABLE statements take the same execution path.
- An INSTANT feature in MySQL exists identically in MariaDB.
- Same engine/version yields identical locking behavior.
- Drivers or Liquibase change types emit identical SQL.

For MariaDB, identify the exact **server version**, **storage engine**, change type, and supported algorithms/locks. Test the statement on the exact version and table definition, and inspect output/warnings to confirm which algorithm the DBMS used. When strict failure on fallback is required, specify explicit algorithm/lock clauses supported by that version rather than accepting unreviewed fallbacks.

In Liquibase, scope changesets with `dbms: mariadb` separately from MySQL changesets. Do not tag everything with `dbms: mysql` across MySQL-compatible systems without verifying how your Liquibase version detects MariaDB.

## 9. SQL Server: Online Index Operations

SQL Server supports online index creation/rebuilds for certain index types and operations, but availability depends on **version, edition, index type, and table attributes**. Some online features require specific editions/licensing or preconditions.

Example statement form:

~~~sql
CREATE INDEX IX_Invoice_Status
ON dbo.Invoice(Status)
WITH (ONLINE = ON);
~~~

This is a syntax example; check ONLINE support for the target version/edition and index type before using. Online operations may still acquire brief locks at start/end, use extra disk space, and generate CPU/I/O load. If unsupported, SQL Server rejects the statement.

Certain versions and operations support **RESUMABLE** index operations. This enables pausing/resuming eligible builds, though not every CREATE/ALTER INDEX supports it and specific limitations must be checked.

For operations supporting low-priority waits, you can configure lock wait behavior to reduce workload disruption. Verify syntax and applicability; do not copy WAIT_AT_LOW_PRIORITY clauses to unsupported commands or versions.

In Liquibase, SQL Server-specific online DDL can be scoped using `dbms: mssql` and custom SQL. Provide corresponding rollbacks, test on the target edition/version, and verify results via catalogs such as sys.indexes, sys.index_columns, and related metadata.

## 10. Oracle Database: Online DDL and Redefinition

Oracle supports numerous online DDL operations, such as certain index creates/rebuilds and table alterations. For complex structural changes or data transformations requiring continuous availability, **DBMS_REDEFINITION** can be a suitable tool under supported conditions.

However:

- Online capabilities depend on version, object type, operation, and licensing/options.
- Online does not eliminate all locks; start/completion phases may still lock.
- Oracle DDL performs implicit commits; do not expect Liquibase transaction rollback to revert committed DDL.
- Reorganization/redefinition may require extra storage, change synchronization, and a finalization step.
- Check privileges, dependencies, triggers, constraints, grants, and invalid objects afterward.

Example online index command:

~~~sql
CREATE INDEX idx_invoice_status
ON invoice(status)
ONLINE;
~~~

This illustrates Oracle syntax in supported environments. Do not treat it as cross-DBMS SQL. In Liquibase, scope changesets to the target DBMS and review rollback SQL; when an operation cannot be safely reversed, document a forward-fix/restore plan.

For major changes, evaluate DBMS_REDEFINITION or DBA-approved online reorganization workflows instead of assuming a single ALTER TABLE meets SLAs.

## 11. SQLite: Online DDL Limitations

SQLite has a locking and concurrency model distinct from large server DBMSs. It supports a subset of schema changes via ALTER TABLE, while many complex changes require **creating a new table, copying data, dropping the old table, and renaming the new table**.

A table rebuild workflow typically involves:

1. Creating a new table with the target definition.
2. Copying data from the old table and transforming values.
3. Verifying row counts, constraints, and indexes.
4. Swapping the old table with the new table via a tested procedure.
5. Recreating dependent indexes, triggers, and views.
6. Checking foreign keys and application health.

SQLite allows only one writer at a time; journal/WAL mode affects reader/writer concurrency but does not make all DDL online. During table rebuilds, account for copy duration, disk space, locks, and application wait times.

With SQLite, verify the exact version, foreign_keys pragma, and how the migration framework handles table rebuilds. Liquibase change types may emit different SQL than manual rebuild scripts; inspect update-sql and test on a clone.

## 12. Online DDL vs Transaction Semantics

Online DDL and transactional DDL are two separate properties:

- **Online** describes how much concurrent workload is permitted during the change.
- **Transactional** describes whether changes can commit/roll back atomically within a transaction.
- **Atomic DDL** describes atomicity of a DDL operation under DBMS recovery mechanisms; it does not necessarily allow users to undo DDL with ROLLBACK.

Examples:

| DBMS/Operation | Online? | Transaction/Rollback |
|---|---|---|
| PostgreSQL CREATE INDEX CONCURRENTLY | Permits concurrent DML as designed | Cannot run in a transaction block; does not roll back as a changeset transaction |
| PostgreSQL standard ALTER TABLE | Depends on statement and lock | Many DDLs are transactional, though check exact statement |
| MySQL InnoDB online ALTER | Depends on algorithm/lock/version | DDL typically commits implicitly; not treated like DML transactions |
| SQL Server ONLINE index | Depends on operation/edition/version | Distinct transaction semantics and resumable operations |
| Oracle online DDL | Depends on operation/version/object | DDL commits implicitly; needs separate rollback/forward-fix |
| SQLite schema changes | Limited online capability | DDL can be transactional, but single-writer concurrency |

Do not switch a changeset to `runInTransaction: false` merely hoping to make DDL run online. On PostgreSQL, this setting is required for CREATE INDEX CONCURRENTLY because transaction blocks are forbidden. On MySQL or Oracle, DDL implicitly commits even if Liquibase requests a transaction; setting false does not make the operation online or reversible.

## 13. Integrating Online DDL with Liquibase

Liquibase provides generic change types like `createIndex`, `addColumn`, `addForeignKeyConstraint`, and `addNotNullConstraint`. These make changelogs readable and portable across DBMSs. However, they do not automatically guarantee the DBMS selects an online algorithm.

When specific syntax is needed:

- Use generic change types if generated SQL meets requirements.
- Use `sql` or `sqlFile` when you must specify ONLINE, CONCURRENTLY, ALGORITHM, LOCK, or custom syntax.
- Use the **dbms** attribute to scope changesets per DBMS.
- Split changesets by phase and by operation.
- Use preconditions to check required tables/columns/indexes/constraints.
- Write rollbacks or explicitly document irreversibility limits.
- Inspect `update-sql` to verify actual generated SQL.

PostgreSQL changeset example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 050-pg-invoice-index-concurrently
      author: platform-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_invoice_created_at
              ON public.invoice(created_at);
~~~

MySQL changeset example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 051-mysql-invoice-index-online
      author: platform-team
      dbms: mysql
      changes:
        - sql:
            sql: |
              ALTER TABLE invoice
              ADD INDEX idx_invoice_created_at(created_at),
              ALGORITHM=INPLACE,
              LOCK=NONE;
~~~

The MySQL statement must be tested on the exact version/engine. If the DBMS cannot satisfy the requested algorithm/lock, the changeset should fail so the team re-evaluates rather than silently accepting a different execution path.

For MariaDB, SQL Server, and Oracle, author separate changesets scoped by DBMS/version/capability. Do not cram multiple SQL branches with different semantics and rollback behaviors into one hard-to-review changeset.

### runInTransaction: false Has Narrow Scope

Only set false when the command or executor requires running outside a transaction block, or for a verified reason. Never use false as a general "online" flag. For non-transactional changesets:

- Keep to one standalone operation whenever possible.
- Preview SQL and plan for partial failure.
- Include explicit post-check queries.
- Inspect object state before retrying.
- Never assume DATABASECHANGELOG and schema always update atomically together.

## 14. Expand–Migrate–Contract Pattern to Reduce Downtime

A risky change can often be broken into multiple small releases instead of one massive ALTER. The **expand–migrate–contract** pattern:

~~~text
EXPAND
  Add new column/table/index compatibly
       |
       v
DEPLOY COMPATIBLE APP
  Code reads/writes both old and new states
       |
       v
MIGRATE DATA
  Batched backfill with checkpoints
       |
       v
VERIFY
  Check data, constraints, indexes, and app
       |
       v
CONTRACT
  Drop old column/access path once zero consumers remain
~~~

Example renaming `customer.full_name` to `display_name`:

1. Add nullable `display_name`.
2. Deploy code writing both columns during compatibility phase.
3. Backfill display_name in batches from full_name.
4. Verify NULL counts and mismatch counts.
5. Switch code to read display_name.
6. Only after all legacy consumers are retired, consider dropping full_name in a later release.

This reduces pressure to execute a destructive migration inside a tight window. However, it requires managing dual structures temporarily and preventing conflicting data sources.

## 15. Large Data Backfills Are Not Online DDL

An UPDATE across tens of millions of rows can cause locks, massive transaction logs/WAL, and replication lag even though it is not DDL. Never treat adding `runInTransaction: false` as a batching mechanism.

A safe backfill typically has:

- Clear scope, such as tenant or ID range.
- Tunable batch size and rate limit.
- Idempotent conditions so retries never corrupt data.
- Checkpoints tracking completed batches.
- Bounded retries and deadlock handling.
- Monitoring of replication lag, transaction age, and log volume.
- Post-checks for row counts and data rules.
- Ability to pause/resume without locking the whole table for long periods.

Conceptual batch example:

~~~sql
UPDATE invoice
SET status = 'OPEN'
WHERE id > :last_id
  AND id <= :next_id
  AND status IS NULL;
~~~

This illustrates SQL executed by a batch-orchestrating worker; bind parameter syntax depends on the application. Liquibase can manage changesets creating supporting schema, while prolonged backfills may better fit dedicated checkpointed data jobs. If placed in a changeset, evaluate duration, transactions, and retry behavior.

## 16. Preflight Checks Before Online DDL

An online migration still requires pre-execution gates. Preflight checklist:

**Database identity**
- Confirm target host/database/schema/role.
- Confirm DBMS, version, edition, and storage engine.
- Confirm Liquibase/JDBC versions and changelog commit.

**Schema/data**
- Existing tables/columns/constraints match assumptions.
- Same-named index does not exist or has been categorized.
- Data satisfies conditions for adding constraints.
- Dependencies across views, triggers, FKs, and apps checked.

**Workload**
- Estimate table size and duration.
- Check long transactions, lock waits, and background jobs.
- Review connection pools, traffic peaks, and maintenance windows.
- Check replica lag/CDC/downstream consumers.

**Resources**
- Disk free space and temporary space.
- CPU, I/O, and transaction log/WAL/redo headroom.
- Reserve space for index builds or table copies.
- Backup speed and restore readiness.

**Operations**
- Single migration owner designated.
- Lock/timeout policy configured.
- Stop or retry plan ready.
- Appropriate rollback/forward-fix and backup/PITR ready.
- Postflight queries and PASS/FAIL criteria defined.

If any critical condition cannot be confirmed, halt before running DDL. Never use online options to compensate for not understanding data scale or dependencies.

## 17. Monitoring While DDL Runs

During migration, monitor:

- Elapsed time and progress status.
- Waiting locks, held locks, and old transactions.
- CPU, I/O, disk growth, and temporary space.
- WAL/redo/binlog/transaction log growth.
- Replication lag and CDC delay.
- Request latency, timeouts, deadlocks, and error rates.
- Status of indexes/constraints being built or validated.

Set explicit stop thresholds, such as replication lag exceeding SLA limits, free disk dropping below safety margins, or request errors spiking. Thresholds must fit the specific system—never apply one fixed number across all databases.

Do not kill a session or release the Liquibase lock merely because a migration runs long. Verify which session is executing DDL, its transaction state, and the consequences of cancelling that command on that DBMS. Some operations take a long time to roll back/clean up or leave intermediate objects behind.

## 18. Postflight: Proving the Change Succeeded

After DDL finishes, verify **structure, validity, data, and application behavior**.

PostgreSQL index verification example:

~~~sql
SELECT
    indexrelid::regclass AS index_name,
    indisready,
    indisvalid
FROM pg_index
WHERE indexrelid = 'public.idx_invoice_status_created'::regclass;
~~~

Expect the index to exist, be ready, and be valid. If the query finds no object or shows it invalid, the migration has not passed.

For MySQL, check information_schema.statistics and relevant metadata to confirm index/column state. For SQL Server, inspect sys.indexes and sys.index_columns; for Oracle, inspect ALL_INDEXES/ALL_IND_COLUMNS and their status columns. Write metadata queries tailored to each DBMS.

For constraints:

- Verify name, columns, and validation status.
- Verify no violating data exists.
- Test valid and invalid DML in a test database.
- Confirm runtime application roles can operate properly.

Then inspect DATABASECHANGELOG to confirm the changeset was recorded with the expected id/author/path and checksum. Liquibase history does not replace physical object post-checks; reconcile both.

## 19. Rollback and Recovery with Online DDL

Online execution does not imply easy rollback. An operation may run concurrently well yet be impossible to reverse automatically or require specialized recovery steps.

| Change Type | Recovery Approach to Consider |
|---|---|
| Create index | Drop index if safe; check invalid/active indexes and dependencies |
| Add nullable column | Can retain for forward-fix; drop only if zero code/data dependencies |
| Data backfill | Needs saved old values or reversal logic; otherwise forward-fix/restore |
| Add FK NOT VALID then VALIDATE | Can drop constraint if rollback approved without breaking integrity |
| Change data type | Reversing may lose precision/truncate; check data carefully |
| Rebuild/copy table | Needs backup/restore and verification of triggers/indexes/permissions/dependencies |

On DBMSs with implicit commits, Liquibase transaction rollback cannot undo committed DDL. With `runInTransaction: false` changesets, partial changes may persist if a command fails. Never retry blindly; reconcile object metadata and DATABASECHANGELOG first.

If rollback introduces data or compatibility risks, consider a **forward-fix** to move the schema to a healthy state. For destructive changes, ensure tested backups/PITR and clear RPO/RTO.

## 20. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Thinking ONLINE/CONCURRENTLY means zero locks | Requests can still wait on metadata/DDL locks | Check lock modes and timeouts |
| Treating INPLACE as zero table rebuild | Table may still be rebuilt/scanned | Read exact algorithm for operation/version |
| Using runInTransaction=false to enable online | DDL follows DBMS semantics; loses changeset atomicity | Use false only when required by statement |
| Running online DDL on unsupported versions | Errors or unintended fallback | Pin versions and test in matching environment |
| Adding constraints before cleaning data | DDL fails or prolongs validation | Preflight data and stage phases |
| Full-table backfill in one long transaction | Spikes locks/logs/replication lag | Batch, checkpoint, and rate-limit |
| Retrying CREATE INDEX CONCURRENTLY after failure | Collides with leftover invalid index | Inspect metadata before retrying |
| Checking only DATABASECHANGELOG | History may pass while objects drifted | Postflight metadata and data |
| Not testing on near-production-scale data | Timing/locks differ vastly from estimates | Test on clones or equivalent datasets |
| Having no recovery plan | Committed DDL cannot roll back | Forward-fix/backup/PITR and runbook |

## 21. Selection Matrix for Common Changes

| Change | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Create index on large table | Consider CONCURRENTLY | Consider online DDL/algorithm | Consider ONLINE if supported | Consider ONLINE if supported | Usually needs lock/write window |
| Add nullable column | ALTER with appropriate lock; check default | May be INSTANT per operation/version | Usually fast, still check locks | Can be online depending on operation | Limited ALTER support by version |
| Add FK on large table | NOT VALID then VALIDATE | Online capability depends on version/engine | Check locks/validation and options | Check validation/online options | May require rebuild/separate checks |
| Change large column type | May rewrite or lock depending on type | May be INPLACE/COPY/INSTANT by type | May take schema modification lock | Depends on datatype and online op | Typically rebuilds table |
| Drop column | ALTER acquires lock; check dependencies | INSTANT/INPLACE depending on version | Check dependencies/locks | Check dependencies/DDL | Supported or rebuild depending on version |

This table is directional guidance, not an official support matrix. Before each release, verify exact DBMS version documentation and test the actual statements. Especially for data type changes, collations, partitions, generated columns, or constraints, results can vary significantly.

## 22. Online DDL Changeset Design Process

A consistent workflow:

1. **Define objective:** which schema change, why online is needed, SLA, and acceptable disruption.
2. **Identify platform:** DBMS, version, edition, engine, Liquibase/JDBC.
3. **Evaluate operation:** algorithm, lock mode, copy/rebuild, metadata locks, and transaction semantics.
4. **Stage phases:** expand, migrate, verify, contract as needed.
5. **Author changesets:** DBMS-specific when needed, preconditions, accurate runInTransaction, one clear operation.
6. **Plan rollback/forward-fix:** assess recoverability of both data and objects.
7. **Preview:** validate and update-sql, review actual generated SQL.
8. **Test:** run on scale/workload-equivalent database and test failure paths.
9. **Production preflight:** identity, backups, locks, resources, replication, maintenance window.
10. **Deploy:** single migration owner, monitor progress and stop thresholds.
11. **Postflight:** schema/data/history/application smoke tests.
12. **Record:** archive release, changelog commit, DBMS/version, results, and evidence snapshots if available.

Pseudocode gate example:

~~~text
assert target_identity == approved_target
assert dbms_version in tested_matrix
assert changelog_validate == PASS
assert online_ddl_capability == VERIFIED
assert data_preconditions == PASS
assert backup_or_forward_fix == READY
assert sql_preview == REVIEWED

run_liquibase_update()

assert object_metadata == EXPECTED
assert data_postconditions == PASS
assert databasechangelog == EXPECTED
assert application_smoke_test == PASS
~~~

If any mandatory gate FAILS, halt rollout and triage the incident. Never bypass preconditions automatically or mark MARK_RAN just to keep the pipeline moving.

## 23. Pre-Release Checklist

**Design and Compatibility**

- [ ] DBMS/version/edition/engine identified.
- [ ] Specific online operation verified, not just feature name.
- [ ] Algorithm, lock mode, metadata locks, and copy/rebuild behavior understood.
- [ ] Table size, data, indexes, and dependencies assessed.
- [ ] Transaction/implicit commit behavior and runInTransaction determined.
- [ ] DDL separated from long backfills where needed.
- [ ] Old/new application compatibility ensured across every phase.

**Operations**

- [ ] Preflight confirms target identity, privileges, backups, and resources.
- [ ] Lock/statement timeouts and stop thresholds configured.
- [ ] Plan in place to monitor CPU, I/O, disk, logs, and replication lag.
- [ ] Single migration owner process and DATABASECHANGELOGLOCK controlled.
- [ ] Migration tested on matching DBMS/version and near-production scale.
- [ ] update-sql inspected and changeset/rollback reviewed.

**Verification and Recovery**

- [ ] Postflight queries prepared for indexes/constraints/tables/objects.
- [ ] Data and runtime privileges verified.
- [ ] DATABASECHANGELOG/checksums reconciled against physical objects.
- [ ] Partial failure handling and retry procedures defined.
- [ ] Rollback or forward-fix evaluated.
- [ ] Backup/PITR verified for changes risking data loss.
- [ ] Release evidence and operational outcomes archived.

With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, safe DDL deployment begins by accurately understanding the target DBMS and version's capabilities. PostgreSQL CONCURRENTLY, MySQL/MariaDB ALGORITHM/LOCK, SQL Server ONLINE/RESUMABLE, Oracle online DDL, and SQLite table rebuilds differ in locking, resources, and recovery semantics. Liquibase manages changes via changesets, preconditions, checksums, and history; it cannot turn unsupported DDL into online DDL. Combining platform-appropriate SQL, expand–migrate–contract rollouts, pre/post checks, monitoring, and forward-fix/restore plans lets teams minimize disruption while keeping database state under control in every release.
