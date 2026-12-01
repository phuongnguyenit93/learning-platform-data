# Changeset Transaction Boundaries and Failure Behavior

An important question when running Liquibase is: **if a changeset contains multiple operations and the third operation fails, are the previous two operations rolled back?** You cannot answer this solely based on whether the changelog has a `rollback` block or whether the application uses transactions. The actual outcome also depends on the transaction scope opened by Liquibase, the `runInTransaction` attribute, the DBMS's support for transactional DDL, and when the database commits success.

This lesson belongs to the **Transactions and Locking** chapter of the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module. The module's goal is to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Within that scope, this lesson explains **changeset transaction boundaries**, behavior when a migration encounters an error, and how to inspect state before resuming deployment.

## 1. Easily Confused Concepts

| Concept | Purpose | What Must Not Be Inferred |
|---|---|---|
| **Changeset** | Liquibase's unit of change identified by `id`, `author`, and changelog path. | A changelog is not automatically a single transaction. |
| **Changeset transaction** | Groups eligible statements within a commit/rollback scope if supported by the DBMS and SQL statements. | Does not guarantee that every DDL statement can be rolled back on every DBMS. |
| **`runInTransaction`** | Controls the request for Liquibase to run a changeset inside a transaction when possible. | `true` cannot force MySQL/Oracle to roll back DDL that implicitly commits. |
| **`DATABASECHANGELOG`** | Records changeset history, checksums, and execution status. | Not a full snapshot of the schema or proof that all statements were undone on error. |
| **`DATABASECHANGELOGLOCK`** | Coordinates to prevent multiple Liquibase processes from managing migrations on the same database concurrently. | Does not lock all application read/write operations. |
| **Liquibase rollback SQL** | Reversal operations intentionally invoked by a rollback command. | Does not mean Liquibase automatically invokes the rollback command whenever `update` fails. |
| **Database transaction rollback** | The DBMS discards *uncommitted* operations actually covered by the transaction. | Cannot restore DDL that implicitly committed or effects outside the transaction. |

Distinguishing the two meanings of "rollback" is central:

1. **Transaction rollback on error:** The DBMS discards uncommitted changes when a transaction is rolled back.
2. **Liquibase rollback command:** An operation that intentionally reverses one or more changesets by tag, count, date, or another appropriate mechanism; it requires corresponding rollback definitions and execution conditions.

Both mechanisms may appear in the same operational workflow, but **they do not replace each other**.

## 2. The Default Transaction Unit Is the Changeset, Not the Entire Changelog

In Liquibase, a changeset defaults to `runInTransaction="true"`. If the database and statement types support it, Liquibase executes the changes within the changeset inside a transaction and commits when the changeset completes. When a change inside the changeset fails, Liquibase can roll back the transaction containing the uncommitted operations of **that changeset**.

For example, a changelog containing:

~~~text
master.xml
  changeset 001: create product table
  changeset 002: add column + update data
  changeset 003: create index
~~~

If `001` succeeds and commits, and `002` fails, **you must not assume** `001` will be rolled back just because it is in the same `master.xml`. `003` is normally not executed because `update` stops on error. On a DBMS that supports full transactions for `002`'s statements, the uncommitted operations inside `002` can be rolled back. On a DBMS with auto-committing DDL, partial changes from `002` may persist even though Liquibase reported an error.

### 2.1. High-Level Execution Flow

~~~mermaid
flowchart TD
    A[Read changelog and check configuration] --> B[Acquire DATABASECHANGELOGLOCK lock]
    B --> C[Compare DATABASECHANGELOG and filters]
    C --> D{Changeset needs to run?}
    D -->|No| M[Evaluate next changeset]
    D -->|Yes| E[Check applicable preconditions]
    E --> F{Allowed to execute?}
    F -->|No| N[Apply onFail or onError]
    F -->|Yes| G[Execute changes per transaction config]
    G --> H{All changes succeeded?}
    H -->|Yes| I[Finish transaction and record history per Liquibase mechanism]
    I --> M
    H -->|No| J[Attempt rollback of uncommitted transaction if possible]
    J --> K[Report error and stop, inspect actual state]
    M --> L{More changesets?}
    L -->|Yes| C
    L -->|No| O[Finish and release lock]
    K --> P[Handle error and lock per actual outcome]
~~~

This is a **conceptual diagram** and does not depict every exact JDBC call or metadata write order for each version. In practice, Liquibase also handles checksums, change execution listeners, contexts/labels, DBMS filters, validation, and lock cleanup. Crucially, **an "update failed" outcome does not prove the database has returned to its previous state**.

### 2.2. Where Is `runInTransaction` Placed?

It is a **changeset attribute**. XML example:

~~~xml
<changeSet id="2026-11-add-status" author="db-team"
           runInTransaction="true">
    <addColumn tableName="customer_record">
        <column name="status" type="VARCHAR(20)"/>
    </addColumn>
    <sql>
        UPDATE customer_record
        SET status = 'ACTIVE'
        WHERE status IS NULL
    </sql>
</changeSet>
~~~

This snippet sits inside a valid `databaseChangeLog` and assumes the `customer_record` table already exists. Liquibase requests execution within a transaction by default, but **whether the `addColumn` DDL can be undone depends on the DBMS**. On some systems, adding the column may commit independently before the `UPDATE` statement fails.

Do not confuse `runInTransaction` with an application transaction like Spring's `@Transactional`. Liquibase typically runs through its own connection management mechanism during migration startup; a service method annotated with `@Transactional` does not automatically turn the entire changelog into that service's transaction.

## 3. The Database Decides Whether DDL Can Be Rolled Back

SQL is broadly divided into:

- **DML**: `INSERT`, `UPDATE`, `DELETE`. On tables and storage engines that support transactions, uncommitted DML can be rolled back.
- **DDL**: `CREATE TABLE`, `ALTER TABLE`, `DROP INDEX`, etc. Transactional capability varies significantly by DBMS and operation type.
- **Special statements**: for example, PostgreSQL's `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block.

| DBMS | Typical DDL Behavior | Consequence When a Changeset Fails |
|---|---|---|
| **PostgreSQL** | Many common DDL statements can run in a transaction; exceptions exist such as `CREATE INDEX CONCURRENTLY`. | For transaction-supported DDL, uncommitted changes in the changeset are typically discarded on rollback. |
| **MySQL/MariaDB** | Many DDL statements such as `CREATE TABLE` and `ALTER TABLE` cause an implicit commit, depending on the statement/engine. | Tables/columns may already exist even if a subsequent statement in the same changeset fails. |
| **Oracle Database** | Many DDL statements perform an implicit commit before/after execution. | DDL that already succeeded is usually not rolled back by a subsequent transaction failure. |
| **Microsoft SQL Server** | Many DDL statements support transactions, though exceptions, limitations, and heavy locking operations exist. | You must check the specific DDL type, transaction settings, and database version. |

**Note:** "Atomic DDL" in some DBMS documentation may refer to the **atomicity/crash-recovery capability of a single DDL statement itself**, not necessarily the user's ability to roll back that statement together with other DML in a transaction. Do not conflate the two concepts.

### 3.1. MySQL/Oracle Illustration

Suppose a changeset has the sequence:

~~~sql
CREATE TABLE migration_tmp (id BIGINT PRIMARY KEY);
INSERT INTO migration_tmp(id) VALUES (1);
INSERT INTO migration_tmp(id) VALUES (1); -- Duplicate key, expected to fail
~~~

With PostgreSQL inside an appropriate transaction, the primary key error prevents the transaction from committing; the new table and data in the changeset can be rolled back completely. With a DBMS where `CREATE TABLE` auto-commits, **the table may still exist** after the error. The `INSERT` statements may be rolled back depending on the actual DML transaction, but the already-created table does not necessarily disappear.

Therefore, the exact same changelog can produce **two different post-failure states** between PostgreSQL and MySQL/Oracle.

## 4. Complete Lab: An Intentionally Failing Changeset

The following example uses PostgreSQL to directly observe transaction boundaries. **Run only on a disposable test database**, never on a shared or production database.

### 4.1. XML Changelog

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <!-- Changeset 001 is committed independently upon success -->
    <changeSet id="001-create-lab-control" author="db-team"
               runInTransaction="true">
        <createTable tableName="migration_lab_control">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
        </createTable>
        <rollback>
            <dropTable tableName="migration_lab_control"/>
        </rollback>
    </changeSet>

    <!-- Changeset 002 intentionally inserts a duplicate key within the same transaction -->
    <changeSet id="002-demonstrate-failure" author="db-team"
               runInTransaction="true">
        <createTable tableName="migration_lab_event">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="description" type="VARCHAR(100)"/>
        </createTable>

        <insert tableName="migration_lab_event">
            <column name="id" valueNumeric="1"/>
            <column name="description" value="first"/>
        </insert>
        <insert tableName="migration_lab_event">
            <column name="id" valueNumeric="1"/>
            <column name="description" value="duplicate"/>
        </insert>

        <rollback>
            <dropTable tableName="migration_lab_event"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

Save the sample changelog to a test location of your choice. The commands below assume the file is `db/changelog/transaction-lab.xml`. You do not need to and must not create any additional lesson files in this Knowledge section; the filename is only guidance for independent hands-on practice.

### 4.2. Predicting the Outcome Before Running

1. `001` creates the `migration_lab_control` table, completes, and is recorded in history.
2. `002` creates the `migration_lab_event` table and inserts `id = 1` successfully the first time.
3. The second `INSERT` with `id = 1` violates the primary key, causing `002` to fail.
4. On PostgreSQL with transactions and rollback-capable statements, the uncommitted changes of `002` are discarded: **the `migration_lab_event` table no longer exists**.
5. The `migration_lab_control` table from changeset `001` still exists; `DATABASECHANGELOG` has a success record for `001` but no successful execution record for `002`.

If you run the same experiment on a DBMS with auto-committing DDL, the outcome at step 4 **may differ**. That is something to observe, not a discrepancy to ignore.

### 4.3. Running and Verifying

Illustrative Liquibase CLI commands; you must configure the connection to the **test database**, JDBC driver, and appropriate credentials:

~~~bash
liquibase --changelog-file=db/changelog/transaction-lab.xml validate
liquibase --changelog-file=db/changelog/transaction-lab.xml update
~~~

The `update` command is expected to **fail** at changeset `002`. After the failure, run read-only queries on PostgreSQL:

~~~sql
SELECT to_regclass('public.migration_lab_control') AS control_table,
       to_regclass('public.migration_lab_event') AS event_table;

SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
WHERE ID IN ('001-create-lab-control', '002-demonstrate-failure')
ORDER BY ORDEREXECUTED;
~~~

Expected result: `control_table` returns the table name, `event_table` returns `NULL`, and history only records `001`. The test assumes the `public` schema; if a different default schema is configured, adjust the query accordingly.

### 4.4. Should You Re-run Immediately After the Error?

**No.** Because the example code still intentionally inserts a duplicate key, re-running will continue to fail. On a database with auto-committing DDL, a retry could fail even earlier because the `migration_lab_event` table already exists.

In the lab, after observing and recording the state, you can edit the changeset that **has never succeeded** so the second record uses `id = 2`, then retry on the test database. In a real project, before making any content changes, you must cross-check all environments: if another environment has already executed the same changeset, you must not modify it arbitrarily because checksums and history are involved.

## 5. When Setting runInTransaction=false

`runInTransaction="false"` instructs Liquibase not to wrap the changeset in a conventionally managed transaction. This attribute is required for certain statements that **are not allowed to run inside a transaction block**, at the trade-off of losing automatic multi-step rollback.

### 5.1. PostgreSQL CREATE INDEX CONCURRENTLY Example

On PostgreSQL, `CREATE INDEX CONCURRENTLY` helps reduce write blocking compared to regular index creation in some scenarios, but cannot be executed inside a transaction block. A dedicated changeset can declare:

~~~xml
<changeSet id="003-create-payment-event-index"
           author="db-team" dbms="postgresql"
           runInTransaction="false">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="payment_event"/>
    </preConditions>
    <sql splitStatements="false">
        CREATE INDEX CONCURRENTLY idx_payment_event_created_at
        ON payment_event (created_at)
    </sql>
    <rollback>
        <sql splitStatements="false">
            DROP INDEX CONCURRENTLY IF EXISTS
                idx_payment_event_created_at
        </sql>
    </rollback>
</changeSet>
~~~

This snippet is just a sample XML changeset; **do not append it directly** to the lab in section 4 if the database does not have a `payment_event(created_at)` table. To test it, prepare this table in a separate database. The rollback statement must also be tested in non-transactional execution mode with the Liquibase version in use; do not assume the SQL is compatible with the executor just because a rollback block is declared.

### 5.2. Why You Should Put Only One Logical Operation

If `runInTransaction=false` and a changeset contains multiple statements:

~~~text
Change A: completed
Change B: completed
Change C: failed
~~~

`A` and `B` **may have already committed**, while changeset `C` did not finish successfully and the history record may not reflect the database state. This is how a "schema changed, yet Liquibase thinks the changeset hasn't run" state arises.

Safety rules:

- Isolate mandatory non-transactional operations into a **separate**, small, easily verifiable changeset.
- Do not mix `CREATE INDEX CONCURRENTLY` with multiple other DDL/DML statements in the same changeset.
- Prepare post-failure status-check SQL and **controlled** cleanup SQL.
- Test re-running on a representative database, especially with partially created objects.
- Only choose `runInTransaction=false` when there is a clear technical reason.

### 5.3. Partially Created Indexes

On PostgreSQL, a failed `CREATE INDEX CONCURRENTLY` can leave behind an **invalid index**. Do not merely check whether the index name exists: you must check the `indisvalid` status. Example:

~~~sql
SELECT idx.relname AS index_name, i.indisvalid
FROM pg_index i
JOIN pg_class idx ON idx.oid = i.indexrelid
JOIN pg_namespace n ON n.oid = idx.relnamespace
WHERE n.nspname = 'public'
  AND idx.relname = 'idx_payment_event_created_at';
~~~

If the index is invalid, you must assess the root cause and plan remediation, such as cleaning up the index in the DBMS-supported way before redeploying. **`IF NOT EXISTS` does not prove that an index with the same name is valid**. Avoid blind retries.

## 6. Where the Error Occurs Determines the State

Not all migration errors happen at the same point:

| Failure Point | Possible Resulting State | Approach |
|---|---|---|
| **Changelog parse/validate** before execution | No changes sent to the DBMS in that run. | Fix syntax, structure, checksum, or configuration, then re-validate. |
| **Precondition fail** with `HALT` | Changeset does not execute its changes; command halts. | Inspect conditions and schema; do not manually mark as ran. |
| **Precondition fail** with `CONTINUE` | Changeset is temporarily skipped when policy allows. | Check whether it should be re-evaluated in a later deployment. |
| **Precondition fail** with `MARK_RAN` | Changes are not applied, but `EXECTYPE=MARK_RAN` may be recorded. | Only use when you have verified the actual state matches the target. |
| **DML fails inside an active transaction** | Uncommitted DML may be rolled back. | Verify both data and history records. |
| **DDL auto-commits and subsequent statement fails** | Schema partially changed even though update failed. | Compare metadata, SQL preview, and history; build remediation. |
| **Statement running outside a transaction fails** | Partial operations or invalid objects may remain. | Inspect DBMS details and handle leftover state before retrying. |
| **Connection lost during commit/history write** | Client cannot be sure which step the DB committed. | Investigate from the DBMS side and `DATABASECHANGELOG` before deciding. |
| **Error during a rollback command** | Earlier rollback steps may have executed; partial state. | Inspect schema/data and recorded changesets; do not re-run arbitrarily. |

In many cases, when Liquibase reports a failure for a changeset, a new `EXECUTED` record has **not** been written for that changeset. However, do not treat this as an absolute invariant for every change type, DBMS, or failure mode: you must inspect the actual history.

### 6.1. Does failOnError=false Help Continue Safely?

The `failOnError` attribute can alter how Liquibase reacts when a change reports an error inside a changeset. **Do not set `failOnError="false"` just to make the pipeline green**. Allowing execution to continue does not mean data is consistent, does not guarantee the failed operation was safely skipped, and can make history hard to interpret.

If a change is **allowed not to run** in certain situations, express the valid condition using a precondition, split the changeset, or adjust the design. If the change is mandatory, prefer letting the error halt deployment and investigating the root cause.

### 6.2. runOnChange and runAlways Are Not Error-Retry Mechanisms

`runOnChange` allows re-evaluating a changeset for execution when its content changes per the checksum mechanism; `runAlways` serves cases that need to run on every eligible update. They **do not self-heal** a database partially altered by a DDL failure.

A changeset without a recorded execution may be reconsidered on the next run, but you must check schema state first. Trying to use `runAlways` or altering checksums to force a re-run can corrupt data.

## 7. Distinguishing DATABASECHANGELOGLOCK from Transaction Locks

Liquibase uses the `DATABASECHANGELOGLOCK` table to coordinate migration execution: normally only one Liquibase process holds the changelog lock for a database at a time. Meanwhile, **DBMS transaction/DDL locks** protect the tables, rows, indexes, or metadata that SQL statements are modifying.

| Lock Type | Purpose | What It Cannot Protect Against |
|---|---|---|
| **Liquibase changelog lock** | Prevents two Liquibase processes from concurrently updating history and applying migrations to the same database. | Does not automatically block `INSERT`/`UPDATE` statements from applications. |
| **DBMS transaction/row lock** | Protects data operation consistency according to isolation level and transactions. | Does not ensure only one Liquibase instance runs if changelog coordination is bypassed. |
| **DBMS DDL/schema lock** | Coordinates structural changes and related queries. | Does not guarantee every DDL statement can be rolled back after commit. |

### 7.1. Checking Liquibase Lock Status

Read-only query:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

`LOCKED` indicates the lock state, while `LOCKGRANTED` and `LOCKEDBY` can help investigate which process holds the lock. If a process terminated abruptly, the lock may remain recorded and subsequent runs will wait or time out according to configuration.

**Do not arbitrarily run `releaseLocks` or edit the lock table** simply because you see `LOCKED=true`. First verify that **no other Liquibase process is still running** against that database; releasing a lock prematurely can allow two migration processes to overlap.

### 7.2. The Liquibase Lock Does Not Prevent Schema Changes by Other Systems

Even when only one Liquibase process holds the lock, another account can still run SQL outside Liquibase if it has privileges; applications can still send DML while the migration runs, unless blocked by DBMS locks or operational traffic controls.

For migrations affecting large tables, plan lock duration, timeout settings, table size, transaction isolation, application deployment order, and user impact. `DATABASECHANGELOGLOCK` is not an automatic "maintenance mode".

## 8. Declarative Rollback vs. Transaction Rollback

In XML:

~~~xml
<changeSet id="add-customer-flag" author="db-team">
    <addColumn tableName="customer_record">
        <column name="verified" type="BOOLEAN"/>
    </addColumn>
    <rollback>
        <dropColumn tableName="customer_record"
                    columnName="verified"/>
    </rollback>
</changeSet>
~~~

This is an element within a valid changelog, not a standalone XML document. `rollback` defines how to **remove the column** when an appropriate rollback command is executed. It is not a callback guaranteed to be automatically invoked by Liquibase if `addColumn` succeeds and a later step in the same changeset fails.

Limitations:

- `DROP COLUMN` loses any data written to the column after deployment.
- Some changes have auto-rollback supported by Liquibase, while many others require explicit rollback; you must verify the change type and DBMS.
- DDL outside a transaction can leave objects behind even when the changeset is not recorded in history; a history-based rollback command may **not find the failed changeset to reverse**.
- For schemas holding critical data, code rollback and **restoring from backup** are two distinct capabilities; sometimes only a restore can recover all data.

### 8.1. Multi-Changeset Boundaries

Suppose:

~~~text
001: Create customer_status table        -> SUCCESS, committed
002: Backfill 1 million rows             -> SUCCESS, committed
003: Add NOT NULL constraint             -> FAILED
~~~

Even on a DBMS with transactional DDL, a failure in `003` normally **does not automatically reverse** `001` and `002`. If you decide to cancel the entire release, you must have a plan to roll back the succeeded changesets in the right order and verify data recoverability. In some scenarios, deploying a follow-up fix changeset is preferable to rolling back massive data changes.

## 9. Incident Troubleshooting Workflow After a Failed Update

The goal is not "get Liquibase running again at any cost," but rather to **reconcile the database state, changelog, and history into a single verifiable truth**.

### Step 1: Stop Automatic Retries

Halt retry loops if changes might be non-idempotent or contain auto-committing DDL. Identify the environment, target JDBC URL, default schema, Liquibase version, failed changeset's id/author/filename, and the final SQL statement/exception.

### Step 2: Confirm No Other Migration Is Running

Check deployment processes, logs, and `DATABASECHANGELOGLOCK`. If the lock is still held, distinguish an actively running process from a genuinely stuck lock. Do not break the lock based solely on wait time.

### Step 3: Reconcile History

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

Find the last changeset with a successful status, check whether the failed changeset has any row, and look for unexpected `MARK_RAN` or `RERAN` entries. The `FILENAME` path also matters if a changelog was recently moved; `logicalFilePath` can keep identities stable when moving files.

### Step 4: Inspect the **Actual** Schema and Data

Compare against the changeset's intended outcome:

- Was the table created? Does the column exist with the expected type and constraints?
- Is the index complete and valid?
- Was backfill data applied partially or completely?
- Are any row counts or business invariants violated?
- Are there active locks, unfinished transactions, or hung connections?

Do not look solely at `DATABASECHANGELOG`: data may have changed even without a success record.

### Step 5: Choose a Recovery Option

| Observed State | Recommended Remediation Path |
|---|---|
| No changes were committed and changeset is not in history | Fix the root cause, review SQL, then retry in a controlled manner. |
| DDL partially committed, no history record | Design cleanup or supplemental migration based on current state; verify before retrying. |
| Earlier changeset succeeded, later changeset failed | Keep the successful history record intact; address only the failed changeset or plan an intentional release rollback. |
| Changeset recorded as `MARK_RAN` but actual object is missing | Investigate precondition policy and schema drift; do not delete metadata arbitrarily. |
| PostgreSQL index created in invalid state | Check `pg_index.indisvalid`, clean up/recreate the index per DBMS procedure. |
| DML caused data loss | Use backup, recovery, or an approved compensating migration; do not treat `DROP/CREATE` as data recovery. |
| Unclear whether commit happened before connection drop | Gather evidence on the database side, correlate logs/timestamps and history before acting. |

### Step 6: Verify After Recovery

Run `validate`, `status`, and SQL preview against the target database; then test the changes on a representative data copy. Only allow the pipeline to proceed once verified safe. Record incident evidence and remediation steps in the deployment log.

**Avoid shortcuts:** do not arbitrarily delete rows in `DATABASECHANGELOG`, do not use `clearCheckSums`, `changelogSync`, or `MARK_RAN` to mask schema drift, and do not run `releaseLocks` without confirming the old process has terminated. These tools have legitimate uses, but they do not replace state investigation.

## 10. How Preconditions, Contexts, Checksums, and History Relate

A changeset executes in the context of several mechanisms:

- **Context/label/DBMS filters:** determine which changesets fall within a run's scope; they do not prove the SQL inside can be rolled back.
- **Preconditions:** check assumptions about schema/data before execution; `onFail="HALT"` is usually appropriate for mandatory conditions. They do not eliminate race conditions between the check and the DDL.
- **Checksums:** detect when an already-executed changeset definition has been modified outside policy; they do not reflect how many rows were committed when a changeset fails.
- **`runInTransaction`:** controls the transaction scope requested by Liquibase; it does not override the DBMS's implicit commit rules.
- **Rollback:** an intentional reversal plan executed once decided; it is not automatically triggered when `update` fails.

For example, a `not(tableExists)` precondition with `onFail="MARK_RAN"` can prevent duplicate table creation, but **mere table existence does not prove schema equivalence**. Using it to mask an error caused by a changeset re-running after a file move can severely corrupt history. First inspect the identifier triplet and `DATABASECHANGELOG.FILENAME`.

## 11. Spring Boot and CI/CD: Avoiding Concurrent Migrations

A Spring Boot application can enable Liquibase on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/master.xml
~~~

If multiple instances are deployed simultaneously, they may all attempt to run migrations at the same time. `DATABASECHANGELOGLOCK` typically serializes Liquibase activity, but it does not replace a deployment strategy. Scenarios to watch for:

1. Instance A holds the lock and runs a long DDL statement; instance B waits for the lock or times out.
2. Instance A fails after an auto-committing DDL; instance B may encounter a partially altered schema if it immediately retries.
3. Application instances running a different version continue writing data while the schema changes; errors can stem from application contract mismatches rather than Liquibase alone.
4. The CI/CD pipeline runs Liquibase before release, yet the application still leaves `spring.liquibase.enabled=true`; ownership of migration execution must be clearly defined.

Operational principles:

- Pin versions of Liquibase Core/CLI, JDBC drivers, extensions, and changelog artifacts across environments.
- Designate **one clear process that owns migrations**; if startup migration remains enabled, understand lock-wait and timeout behavior.
- Review SQL preview and lock impact before modifying large tables, especially `ALTER TABLE` or index creation.
- Use an expand–migrate–contract strategy when old and new application versions must coexist.
- Monitor lock hold times, migration failures, schema state, and query impact.
- Use a staging database with representative history and data volume; an empty database is insufficient to expose all transaction/lock issues.

### 11.1. Verification Commands

~~~bash
liquibase --changelog-file=db/changelog/master.xml validate
liquibase --changelog-file=db/changelog/master.xml status --verbose
liquibase --changelog-file=db/changelog/master.xml update-sql
~~~

Syntax may vary by CLI version (especially SQL-generation command names in older versions). Connections and credentials must come from securely managed configuration/secrets. SQL preview does not execute the migration, so **it cannot verify** transaction rollback behavior or lock hold duration in a live run.

## 12. Verified Hands-On Practice

### Exercise A — Two Changesets and an Intentional Failure

Using a test PostgreSQL database and the changelog in section 4:

1. Predict the state of the tables and `DATABASECHANGELOG` after `002` fails.
2. Run `validate`, `update`, then inspect using `to_regclass` and the history query.
3. Confirm `001` was retained and `002` was rolled back by the transaction.
4. Fix the root cause in the changeset that never succeeded (on your lab copy), re-run, and verify both changesets are recorded.
5. Run `update` once more and check that Liquibase does not re-execute normal completed changesets.

### Exercise B — Comparing Transactional DDL and Implicit Commit

On a second test database running another DBMS supported by the project:

1. Predict whether `CREATE TABLE` can be rolled back when a subsequent `INSERT` fails.
2. Execute the same sequence of operations in a single changeset on mock data.
3. Compare table existence, row counts, history, and error logs against PostgreSQL.
4. Document the transaction/DDL rules of that exact DBMS version rather than inferring from Liquibase's `runInTransaction=true` name.
5. Design a verified cleanup plan for the state where DDL exists but the changeset has no history record.

### Exercise C — Nontransactional Index

Only on a test PostgreSQL database that has `payment_event(created_at)`:

1. Write a dedicated changeset with `runInTransaction=false` for `CREATE INDEX CONCURRENTLY`.
2. Inspect the SQL preview and run it on the test table.
3. Query `pg_index` and verify the index has `indisvalid=true`.
4. Discuss the scenario where the statement is interrupted mid-flight and how to detect an invalid index.
5. Independently test rolling back with `DROP INDEX CONCURRENTLY` using your actual Liquibase execution setup.

**Completion criteria:** ability to explain transaction boundaries at the changeset level, demonstrate differences across DBMSs, detect post-failure schema drift, distinguish the two types of rollback, and check Liquibase locks before retrying.

## 13. Transaction and Error Handling Checklist

- [ ] Identified what operations **a single changeset** contains and why.
- [ ] Checked the changeset's `runInTransaction` setting and understood its default value.
- [ ] Verified whether the DBMS/DDL types can roll back within a transaction.
- [ ] Isolated statements disallowed inside transactions into separate changesets with recovery plans.
- [ ] Avoided packing multiple non-transactional DDL/DML statements into one changeset.
- [ ] Distinguished transaction rollback from the Liquibase rollback command.
- [ ] Prepared an explicit rollback or restore plan if the migration can destroy data.
- [ ] Selected appropriate preconditions/filters; did not use `MARK_RAN` to mask drift.
- [ ] After an update failure, inspected `DATABASECHANGELOG` and schema/data before retrying.
- [ ] Checked `DATABASECHANGELOGLOCK` and running migration processes before releasing a lock.
- [ ] Accounted for DBMS DDL/schema locks, timeouts, and impact on application traffic.
- [ ] Clearly assigned migration ownership between the pipeline and Spring Boot.
- [ ] Tested against both an empty database and a database with realistic history/data.
- [ ] Reviewed SQL preview, rollback, and recovery plans on the target DBMS.

## 14. Self-Check Questions

1. Why is a changelog containing three changesets not treated as a single transaction?
2. Does `runInTransaction=true` guarantee rolling back all DDL on Oracle and MySQL? Why?
3. How can table change outcomes differ between PostgreSQL and MySQL if a changeset fails after `CREATE TABLE`?
4. If changeset `002` fails, is the already-committed changeset `001` automatically undone?
5. When should `runInTransaction=false` be used with `CREATE INDEX CONCURRENTLY`?
6. Why should a single changeset not contain multiple non-transactional SQL statements?
7. After a failed `CREATE INDEX CONCURRENTLY`, why is checking only that the index name exists insufficient?
8. How does `DATABASECHANGELOGLOCK` differ in purpose from DBMS DDL locks and row locks?
9. What must be verified before running `releaseLocks`?
10. How does the Liquibase rollback command differ from a transaction rollback on failure?
11. Why is `DATABASECHANGELOG` alone insufficient to conclude that a DDL statement was undone?
12. Why are `failOnError=false` or `MARK_RAN` not default fixes for a failed migration?
13. What data and logs should be collected before retrying on production?
14. How should the deployment process change if multiple Spring Boot instances start simultaneously with Liquibase enabled?

## Conclusion

**Liquibase's transaction boundary is primarily tied to each changeset, but the actual level of protection is determined by the DBMS and SQL statement types.** A changeset reporting an error may roll back completely, roll back partially, or leave committed objects behind. Effective migration management therefore requires understanding `runInTransaction`, DDL transaction support, `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK`, and the difference between transaction rollback and the rollback command. By thoroughly verifying on a representative database and inspecting actual state before retrying, teams can deploy schemas more safely, maintain auditability, and recover systematically when incidents occur.
