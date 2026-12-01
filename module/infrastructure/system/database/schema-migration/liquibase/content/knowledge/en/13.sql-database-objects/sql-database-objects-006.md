# Managing Stored Procedures, Functions, and Triggers

When an application uses Liquibase to manage schemas, changes are not limited to tables, columns, or indexes. **Stored procedures**, **functions**, and **triggers** are also database objects with source code, execution privileges, dependencies, and version lifecycles. If their code is edited only manually via SQL in production, development, staging, and production may run the same application version while executing different business rules.

This lesson belongs to the **SQL and Objects** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The module focuses on managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; verifying migrations and rollbacks, coordinating multiple environments, and integrating Spring Boot or CI/CD. Within that scope, the goal here is **bringing procedure, function, and trigger definitions into auditable, releasable, and verifiable changelogs**, rather than merely knowing the `CREATE` syntax of one DBMS.

## 1. Three object types and how they operate

| Object | Characteristics | Typically invoked via | Use cases |
|---|---|---|---|
| **Stored procedure** | Set of business commands executed in the database; can take parameters and modify multiple tables. | `CALL`, `EXEC`, or DBMS-specific mechanisms. | Batch processing, transactional data operations, administrative tasks. |
| **Function** | Routine accepting parameters and returning a value or result set; some DBMSs support special return types for triggers. | Inside SQL expressions, `SELECT`, or DBMS mechanisms. | Data calculation/normalization, reusable queries, trigger handler functions. |
| **Trigger** | Object automatically fired when table/view events or system events occur per DBMS rules. | Not called directly by the app; fired by the database on events. | Auditing, invariant enforcement, auxiliary data synchronization. |

These boundaries **are not identical across all DBMSs**. Some DBMSs allow procedures to manage transactions within certain limits; some restrict side effects in functions; PostgreSQL requires a trigger function to execute regular trigger logic; SQL Server and Oracle have their own syntax for trigger bodies.

### 1.1. Do not confuse functions with triggers

In PostgreSQL, a trigger typically consists of two objects:

1. A function with `RETURNS trigger` containing the body handling `OLD` and `NEW`.
2. A trigger binding that function to a table and an event such as `AFTER UPDATE`.

Modifying the function can affect **every trigger referencing that function**; conversely, dropping the function can fail if a trigger still depends on it. Creation and rollback order must reflect this relationship.

### 1.2. Why manage them as migrations?

Routine and trigger definitions can alter data write results without changing column structure. Examples include triggers auto-writing audit tables, procedures purging expired records, or fee-calculation functions. Without versioning, diagnosing data discrepancies becomes harder because table schemas look identical.

Liquibase allows placing create/alter/drop statements for these objects inside **changesets** to record identifiers, checksums, and deployment order in `DATABASECHANGELOG`. However, Liquibase does not automatically guarantee correctness, security, or data recoverability caused by routines.

## 2. Choosing the change type in Liquibase

Liquibase provides different mechanisms to define SQL routines:

| Mechanism | Usage | Notes |
|---|---|---|
| `createProcedure` | Dedicated change for stored procedures; typically accepts a procedure body or SQL file path, depending on format and version. | Check DBMS/Liquibase version support and specific procedure syntax. |
| `sql` | Embeds SQL directly inside XML/YAML/JSON changelogs. | Suits short, readable definitions; requires statement-splitting and escaping control. |
| `sqlFile` | Reads SQL from an external file version-controlled alongside the changelog. | Sensible for long bodies; must manage paths, classpath, encoding, delimiters, and checksums. |
| Formatted SQL changelog | Declares `--liquibase formatted sql`, `--changeset` lines, and SQL blocks. | Flexible, though special care is needed for bodies containing semicolons and comments. |
| DBMS-specific extensions/changes | Used when dedicated support is needed for objects, features, or a specific DBMS. | Do not assume all extensions expose identical APIs or match every Core version. |

**Key distinction:** a dedicated change like `createProcedure` may be understood declaratively by Liquibase, yet the routine body remains **DBMS-dependent SQL**. Support for creating or altering triggers via a portable change type is inconsistent across Liquibase versions; use `sql`/`sqlFile` when Core lacks an appropriate change, rather than assuming a universal `createTrigger` exists across all engines.

### 2.1. Boundaries of responsibility

Liquibase is responsible for **loading the changelog, determining which changesets to run, acquiring locks, sending SQL, and recording history**. The DBMS is responsible for **compiling routines, checking object names/privileges, and executing trigger/function behavior**. The JDBC driver transmits SQL commands to the DBMS. Consequently:

- A changelog can pass `validate` while the SQL body is still invalid on the target DBMS.
- The same SQL body may fail to run on another DBMS.
- A routine can be created cleanly yet fail the first time it is invoked or when a trigger fires on edge-case data.
- An error inside a trigger can cause the application's `INSERT`/`UPDATE` statement to fail, depending on the DBMS and transaction setup.

## 3. Ordered example: auditing customer email changes

The illustrative example uses **PostgreSQL**. Assume the database already has a `customer_record` table with `id BIGINT` and `email VARCHAR(255)`. We want to create an email change-history table and a trigger that automatically logs old/new values when the email differs.

Sequence:

```mermaid
flowchart TD
    A["001: Create customer_email_audit table"] --> B["002: Create audit_customer_email_change() function"]
    B --> C["003: Attach trg_customer_email_audit trigger"]
    C --> D["UPDATE customer_record SET email = ..."]
    D --> E["Trigger invokes function"]
    E --> F["Insert OLD.email and NEW.email into audit table"]
```

Object names in the example were chosen for readability, not as a universal naming standard for every organization. If a project uses multiple schemas, carefully account for schemas in definitions, permissions, and `search_path`.

### 3.1. XML changelog usable as a template

The example below contains three PostgreSQL changesets in **one** changelog. It should only run on a test database that already has the assumed `customer_record` table.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="001-create-customer-email-audit" author="db-team"
               dbms="postgresql">
        <preConditions onFail="HALT" onError="HALT">
            <tableExists tableName="customer_record"/>
        </preConditions>
        <createTable tableName="customer_email_audit">
            <column name="audit_id" type="BIGINT" autoIncrement="true">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="customer_id" type="BIGINT">
                <constraints nullable="false"/>
            </column>
            <column name="old_email" type="VARCHAR(255)"/>
            <column name="new_email" type="VARCHAR(255)"/>
            <column name="changed_at" type="TIMESTAMP WITH TIME ZONE">
                <constraints nullable="false"/>
            </column>
        </createTable>
        <rollback>
            <dropTable tableName="customer_email_audit"/>
        </rollback>
    </changeSet>

    <changeSet id="002-create-audit-trigger-function" author="db-team"
               dbms="postgresql" runOnChange="true">
        <sql splitStatements="false" stripComments="false"><![CDATA[
CREATE OR REPLACE FUNCTION audit_customer_email_change()
RETURNS trigger
LANGUAGE plpgsql
AS $audit$
BEGIN
    INSERT INTO customer_email_audit
        (customer_id, old_email, new_email, changed_at)
    VALUES
        (OLD.id, OLD.email, NEW.email, CURRENT_TIMESTAMP);
    RETURN NEW;
END;
$audit$;
        ]]></sql>
        <rollback>
            <sql>DROP FUNCTION IF EXISTS audit_customer_email_change();</sql>
        </rollback>
    </changeSet>

    <changeSet id="003-create-customer-email-trigger" author="db-team"
               dbms="postgresql">
        <sql splitStatements="false"><![CDATA[
CREATE TRIGGER trg_customer_email_audit
AFTER UPDATE OF email ON customer_record
FOR EACH ROW
WHEN (OLD.email IS DISTINCT FROM NEW.email)
EXECUTE FUNCTION audit_customer_email_change();
        ]]></sql>
        <rollback>
            <sql>
                DROP TRIGGER IF EXISTS trg_customer_email_audit
                ON customer_record;
            </sql>
        </rollback>
    </changeSet>

</databaseChangeLog>
```

**Explanation:**

1. `001` creates the audit table; the precondition requires the source table to exist. `onFail="HALT"` catches state mismatches instead of arbitrarily recording `MARK_RAN`.
2. `002` defines a PostgreSQL function returning `trigger` in PL/pgSQL. `OLD` and `NEW` hold row values before/after update; `RETURN NEW` is valid syntax for a trigger function.
3. `003` creates the trigger solely for updates to the `email` column. The `IS DISTINCT FROM` condition handles `NULL` cases cleanly during comparison.
4. `splitStatements="false"` prevents Liquibase from splitting the function definition on `;` marks inside the block. It is one complete `CREATE FUNCTION` statement sent to JDBC.
5. `runOnChange="true"` on changeset `002` is an intentional choice for routine code updatable via `CREATE OR REPLACE`. When checksum-affecting content changes, Liquibase can re-run that changeset under the `runOnChange` policy.
6. Reverse-order rollback **drops the trigger first, drops the function next, and drops the audit table last**, avoiding normal dependency conflicts. However, dropping the audit table deletes data; never execute this rollback on live data without a preservation/recovery plan.

Practical note: on PostgreSQL, a function body can be replaced with `CREATE OR REPLACE FUNCTION` when signature and compatible attributes remain unchanged. Changes unsupported by `OR REPLACE`, such as certain return-type changes, may require creating a new function and migrating dependent objects.

### 3.2. Testing behavior, not just checking object existence

In the test database, after applying the changelog:

```sql
-- Run only on test data with known id.
UPDATE customer_record
SET email = 'new@example.test'
WHERE id = 1001;

SELECT customer_id, old_email, new_email, changed_at
FROM customer_email_audit
WHERE customer_id = 1001
ORDER BY changed_at DESC;
```

Before running `UPDATE`, prepare a `customer_record.id = 1001` row and note its initial email value. Also test updating to the **same** email value, updating from/to `NULL` if schema allows, multi-row updates, and failure when lacking audit write privileges. Triggers normally execute within the transaction bound to the firing DML statement; verify your DBMS's actual rollback behavior.

Do not assume triggers only fire from the Java application: any SQL command matching the configured event can fire them, including batch jobs or manual operations by authorized users.

## 4. Stored procedures: deploying and managing signatures

A procedure can accept parameters, execute internal SQL, and be called explicitly with `CALL` or DBMS-specific syntax. PostgreSQL example for purging old audit logs in a **test environment**:

```xml
<changeSet id="004-create-audit-retention-procedure"
           author="db-team" dbms="postgresql"
           runOnChange="true">
    <sql splitStatements="false"><![CDATA[
CREATE OR REPLACE PROCEDURE purge_customer_email_audit(p_before timestamptz)
LANGUAGE plpgsql
AS $proc$
BEGIN
    DELETE FROM customer_email_audit WHERE changed_at < p_before;
END;
$proc$;
    ]]></sql>
    <rollback>
        <sql>
            DROP PROCEDURE IF EXISTS
                purge_customer_email_audit(timestamptz);
        </sql>
    </rollback>
</changeSet>
```

This is **a separate changeset**, which can be placed after the audit-table creation changeset in the example changelog. Creating a procedure **does not invoke** the procedure. A test invocation must be controlled, for example:

```sql
-- Test only on mock audit data; this command deletes data.
CALL purge_customer_email_audit(
    CURRENT_TIMESTAMP - INTERVAL '180 days'
);
```

Purging audit data may be governed by retention, audit, and legal requirements. Do not treat the purge example as a recommendation to automatically delete production logs.

### 4.1. Procedure/function signatures matter

DBMSs may identify routines by **name + parameter type list** and may support overloading. For instance, `purge_customer_email_audit(timestamptz)` differs from a procedure of the same name taking `date`. When writing `DROP PROCEDURE` or `DROP FUNCTION` rollbacks, specify the signature when required by the DBMS to avoid dropping the wrong object or failing resolution.

Changing parameter types, schema name, return type, or parameter order can break application/JDBC calls and dependent triggers. Upgrading a routine must be treated like upgrading an API:

1. Identify which clients and objects call it.
2. Create a new version or signature if backward compatibility is needed.
3. Migrate clients/triggers in release order.
4. Drop the old version only when zero callers remain.

## 5. Using sqlFile for long bodies

For routines spanning hundreds of lines, separating the SQL body out of XML/YAML gives editor syntax highlighting, cleaner diff reviews, and standalone testing. **Illustrative** YAML changelog config (do not create files outside this assignment):

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-install-customer-routine
      author: db-team
      dbms: postgresql
      runOnChange: true
      changes:
        - sqlFile:
            path: routines/postgresql/customer_routine.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
            stripComments: false
      rollback:
        - sql:
            sql: DROP FUNCTION IF EXISTS customer_routine(bigint);
```

The `customer_routine.sql` file is **assumed to exist in the real repository** at the path relative to the changelog. The file should contain a complete `CREATE OR REPLACE FUNCTION` statement with valid PostgreSQL syntax. Do not mix multiple independent SQL statements into a `sqlFile` with `splitStatements: false` if JDBC/DBMS does not process them as a single command.

Distinguish clearly:

- `path` and `relativeToChangelogFile` help Liquibase **locate the right file**.
- `encoding` loads content with the proper charset, especially for Unicode comments or strings.
- `splitStatements` governs whether Liquibase splits content on SQL statement delimiters.
- `stripComments` controls comment handling; evaluate carefully because some DBMS syntax, directives, or hints carry meaning.
- `runOnChange` controls re-running the changeset when content changes per checksum rules.

With `createProcedure`, your Liquibase version may allow referencing a body file via `path` or declaring the body inline. Choose based on actual version support rather than assuming that change type works uniformly for all functions and triggers.

## 6. Hard problems: semicolons, delimiters, and command blocks

Procedure/function bodies typically contain multiple internal SQL statements ending with `;`. If Liquibase splits the script at every semicolon, it can send a truncated piece of the routine to JDBC and trigger a syntax error.

### 6.1. PostgreSQL and dollar quoting

PostgreSQL commonly uses `$$...$$` or labeled pairs like `$body$...$body$` to wrap the PL/pgSQL body. The body may contain many `;` marks:

```sql
CREATE OR REPLACE FUNCTION customer_state_label(p_enabled boolean)
RETURNS text
LANGUAGE plpgsql
AS $body$
BEGIN
    IF p_enabled THEN
        RETURN 'ACTIVE';
    ELSE
        RETURN 'INACTIVE';
    END IF;
END;
$body$;
```

With `sql` or `sqlFile` containing **one** intact `CREATE FUNCTION` statement like this, `splitStatements="false"` is usually the simplest way to avoid mis-splitting inside the body. If the script also includes independent statements like `GRANT`, place them in another change, or use a tested statement-splitting strategy.

### 6.2. MySQL/MariaDB and DELIMITER

In MySQL client tools, you may see:

```sql
DELIMITER $$
CREATE PROCEDURE example_proc()
BEGIN
    SELECT 1;
    SELECT 2;
END$$
DELIMITER ;
```

`DELIMITER` is **a directive for certain SQL clients**, not a `CREATE PROCEDURE` SQL statement automatically understood by JDBC. Do not copy a script written for the `mysql` CLI verbatim into a Liquibase `sqlFile` expecting JDBC to understand `DELIMITER`. Instead, keep the body and configure `splitStatements`/`endDelimiter` appropriate for how Liquibase executes it after checking your driver and DBMS version. One practical solution is sending a single `CREATE PROCEDURE ... BEGIN ... END` statement as one unit.

### 6.3. SQL Server and GO; Oracle and /

`GO` is typically a batch separator in SQL Server tools like sqlcmd/SSMS, **not a standard T-SQL command**. Similarly, a standalone `/` on its own line may be used by Oracle tools to terminate a PL/SQL block. When moving scripts from interactive tools into Liquibase, determine who handles the separator: Liquibase, a native executor, or a client tool.

Never guess that every `GO` or `/` should be sent verbatim to JDBC. Options like `endDelimiter` and `splitStatements` play specific roles, yet exact behavior depends on Liquibase version and executor. Inspect the SQL preview and test on the target database before deploying.

### 6.4. When to use endDelimiter?

`endDelimiter` defines how Liquibase detects SQL statement endings when **Liquibase is the party splitting statements**. For a single routine body, `splitStatements=false` usually avoids many pitfalls. For multi-statement scripts with a custom delimiter, ensure the delimiter never appears accidentally inside the body/comments and is stripped/retained properly when sent to the DBMS.

Some native executors or alternative mechanisms have their own splitting rules; do not mechanically apply Liquibase's JDBC options to them. Use a test pipeline to confirm the input actually compiles on the DBMS as a complete routine.

## 7. Versioning strategy: immutable or runOnChange?

Liquibase typically identifies changesets by the tuple **`id`, `author`, and changelog path**, stores state in `DATABASECHANGELOG`, and uses checksums to detect content edits. There are two valid strategies for routines:

| Strategy | Approach | Advantages | Limitations |
|---|---|---|---|
| **Immutable changesets** | Every time a routine is modified, add a new changeset with `CREATE OR REPLACE` or a compatible transition plan. | Clear history per release; easy to correlate with commits. | May accumulate multiple routine definitions over time. |
| **runOnChange** | Keep the routine-defining changeset, declare `runOnChange=true`, and edit the body when updates are needed. | Convenient for views/functions/procedures defined by one current source file. | History does not automatically keep all past bodies; harder to restore prior versions without version control and dedicated workflows. |

### 7.1. When runOnChange fits

`runOnChange` usually fits **replaceable routine definitions** updated via `CREATE OR REPLACE` without breaking signatures or dependent objects. When Liquibase detects a checksum change, the changeset can re-execute. Do not confuse it with `runAlways`, which requests execution on every qualifying update run.

Do not use `runAlways` for routines that only need updating when code changes unless there is a concrete reason: re-running DDL every time can acquire locks, alter grants/metadata, or cause unwanted operational impacts.

### 7.2. Changes that OR REPLACE cannot handle safely

Not every DBMS or object supports `CREATE OR REPLACE` identically. Changing a function's return type, altering signatures, changing trigger timing, changing event sets, or altering privilege bindings may require **creating a new object, migrating dependencies, and dropping the old object**. For such changes, write explicit versioned migrations and test real upgrade paths.

**Strictly avoid:** dropping an active routine or trigger and recreating it in production without evaluating the downtime window, dependencies, and `GRANT` permissions. Even a brief gap can break application queries or writes.

### 7.3. Avoid editing executed files without a policy

Editing a `sqlFile` or body in an already `EXECUTED` changeset without `runOnChange` or a valid mechanism causes **checksum validation errors**. Never use `clearCheckSums` as a default fix, as it can mask unverified modifications. First check the changeset and repository maintenance policy.

If moving a changelog file, preserve identity path using `logicalFilePath` where needed. `sqlFile.path`, by contrast, is the physical resource path Liquibase must read. Verify both independently.

## 8. Dependencies and deployment ordering

Routines and triggers commonly depend on tables, data types, extensions, other functions, schemas, and privileges. A deployment plan must map dependency relationships before writing changesets.

Example:

```text
schema + required privileges
    ↓
target table and audit table
    ↓
trigger handler function
    ↓
trigger referencing function
    ↓
application issues INSERT/UPDATE/DELETE
```

Normal rollback moves in the reverse direction:

```text
drop trigger
    ↓
drop or restore function
    ↓
drop auxiliary structures if truly safe
```

Do not place `DROP TABLE` before `DROP TRIGGER` or `DROP FUNCTION` while dependencies remain, unless you have verified exact DBMS support and cascade effects. **Avoid careless `CASCADE`**, because it can drop additional objects not listed in the changelog.

### 8.1. Coordinating with the application

A new trigger can increase write latency or alter legacy API behavior. A procedure signature change can break the previous application version. During rolling deployments, apply the **expand–migrate–contract** pattern:

1. Add the new routine or signature while keeping the old database API intact.
2. Deploy the application version that knows how to call the new routine.
3. Monitor logs/metrics and confirm zero old callers remain.
4. Only then create a changeset to drop the unused routine or trigger.

For triggers writing data automatically, ensure compatibility with both old and new application versions while both run concurrently.

## 9. Rollback: dropping objects does not restore data

When rolling back, there are at least three distinct categories of actions:

1. **Removing a new object:** `DROP TRIGGER`, `DROP PROCEDURE`, `DROP FUNCTION`. Suitable when the object was created for the first time and nothing else depends on it.
2. **Restoring the old body:** when a routine was updated via `CREATE OR REPLACE`, merely `DROP`ping the routine does not restore the prior version. Keep the old definition to re-apply in reverse or use a verified recovery changeset.
3. **Restoring data:** if a procedure/trigger deleted, overwrote, or generated data, dropping the routine **does not undo** data modifications already made.

Therefore, a routine rollback script must clearly answer: "Do we want to drop the object, restore the old body, or restore affected data too?" If the answer includes data, you may need backups, compensating transactions, or a dedicated business recovery procedure.

### 9.1. Data history differs from object history

`DATABASECHANGELOG` records changesets processed by Liquibase. It does not retain copies of every historical procedure SQL body, nor does it log every trigger execution. For full change auditing:

- Version control stores SQL source and commit IDs.
- The pipeline records Liquibase/driver versions, target schema, and release artifacts.
- `DATABASECHANGELOG` confirms migration history.
- Application logs/metrics and audit tables reflect **business runtime behavior**, not migration history.

## 10. Security and performance of routines/triggers

### 10.1. Privileges and security context

Routines may execute under the caller's privileges or the owner's privileges depending on DBMS and declaration—for example `SECURITY DEFINER` in PostgreSQL or `SQL SECURITY DEFINER` in some engines. When elevated privileges are used, restrict tightly:

- Who can `CREATE`, `ALTER`, `DROP`, or `EXECUTE` the routine?
- Does the routine read/write sensitive tables beyond the caller's direct privileges?
- Is dynamic SQL used with unvalidated parameters?
- Could schema and `search_path` cause calling an object created by someone else by mistake?
- After `CREATE OR REPLACE` or `DROP/CREATE`, do `GRANT` permissions and ownership remain intact?

Never put database passwords or sensitive data inside committed SQL bodies. A poorly written `SECURITY DEFINER` routine can become a privilege escalation vector; review execution privileges, schema qualification, and dynamic SQL before production.

### 10.2. Performance and transactions

A `FOR EACH ROW` trigger can fire a million times during a one-million-row batch update. If each trigger invocation runs extra queries or network calls, total overhead can be massive. Check:

- Whether the trigger runs `BEFORE` or `AFTER`, and at row or statement level.
- Whether nested trigger calls or recursion loops can occur.
- Whether locks or audit-table updates cause contention.
- Which transaction a procedure runs in—does the DBMS allow commit/rollback inside routines in the current context?
- Whether an error inside the routine rolls back the originating DML statement.

DBMSs differ on transactional behavior of DDL and routines. PostgreSQL generally supports transactional DDL for many object types; MySQL auto-commits many DDL statements; SQL Server/Oracle have their own rules. **Never assume a transactional changeset rolls back all DDL the same way across every DBMS.**

### 10.3. Preconditions cannot test routine logic

`tableExists` or `sqlCheck` can verify required environment state, yet they do not prove a function returns correct results on `NULL`, boundary values, or specific permissions. Before deploying, include tests that **actually invoke** the procedure/function or fire the trigger on representative data.

## 11. Verification in CLI, Spring Boot, and CI/CD

### 11.1. Pre-update verification steps

Example using `db/changelog/master.xml` and securely configured connection details:

```bash
liquibase --changelog-file=db/changelog/master.xml validate
liquibase --changelog-file=db/changelog/master.xml status --verbose
liquibase --changelog-file=db/changelog/master.xml update-sql
```

Command names and SQL preview flags may differ in older Liquibase versions (e.g., `updateSQL`). Use the exact pinned version of your deployment environment. `validate` checks the changelog and related rules; `status` shows unrecorded changesets; `update-sql` lets you review planned SQL. **None of these steps proves a trigger/function SQL body works correctly on all data.**

### 11.2. Testing on PostgreSQL

After running `update` on a test database, verify object existence and actual definitions:

```sql
-- List routines in the public schema.
SELECT p.proname, p.prokind, pg_get_functiondef(p.oid)
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public'
  AND p.proname IN (
      'audit_customer_email_change',
      'purge_customer_email_audit'
  );

-- Triggers attached to source table (excluding internal triggers).
SELECT t.tgname, pg_get_triggerdef(t.oid)
FROM pg_trigger t
WHERE t.tgrelid = 'public.customer_record'::regclass
  AND NOT t.tgisinternal;
```

The example queries assume objects live in the `public` schema. In other environments, substitute the right schema and verify metadata read permissions. Next:

1. Create test data in a known state.
2. Call the function/procedure in a valid context or execute `UPDATE` to fire the trigger.
3. Verify audit data, behavior on unchanged values, `NULL`, and multi-row updates.
4. Test a failure scenario to observe transaction rollback of the originating operation.
5. Re-run `update`: normal changesets do not re-run; `runOnChange` changesets are only reconsidered when content changes per Liquibase checksum rules.
6. Query `DATABASECHANGELOG` to reconcile ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, and MD5SUM.
7. Test rollback on an isolated database and verify object and data state.

### 11.3. Spring Boot and pipelines

A Spring Boot application can point to a changelog containing SQL routines:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/master.xml
```

To run successfully, the application artifact must contain both the changelog and included `sqlFile` files, and the Java runtime must have compatible Liquibase Core and JDBC drivers. If a pipeline runs migrations separately before app startup, establish clearly who owns the `update` step. Avoid having multiple places inadvertently run different version sets.

In CI/CD, the minimum flow should be: syntax and dependency checks, `validate`, SQL preview inspection, running on a test database with representative schema/history, invoking routines/firing triggers via tests, verifying rollback/restore, and only then releasing the verified artifact.

## 12. Common errors and handling

| Symptom | Possible cause | Resolution |
|---|---|---|
| Syntax error at `BEGIN`/`END` or mid-body | Liquibase split at `;`, sending a truncated body to DBMS. | Check `splitStatements`, `endDelimiter`, and final SQL. |
| MySQL errors at `DELIMITER` | Copied SQL-client directive into JDBC. | Remove client directives and configure Liquibase SQL splitting properly. |
| SQL Server errors near `GO` | `GO` not processed as a batch separator. | Check executor configuration and batch submission handling. |
| PostgreSQL reports unterminated dollar-quoted string | Lost or broken `$body$` pair during splitting/escaping. | Inspect dollar quoting and send `CREATE FUNCTION` intact. |
| Trigger reports function not found | Function not created yet, wrong schema/signature, or missing privileges. | Check changeset ordering and actual routine metadata. |
| `CREATE OR REPLACE` fails | Return type/signature change or properties not replaceable in place. | Create a new version, migrate dependencies, then drop old version. |
| Liquibase reports checksum mismatch | Edited body of an executed changeset without a compatible policy. | Clarify `runOnChange`/versioning; avoid arbitrary `clearCheckSums`. |
| Routine exists but calling gives permission denied | Missing `GRANT EXECUTE` or related object permissions. | Check owner, security context, caller, and schema. |
| Trigger causes timeouts on bulk updates | Row-level trigger causes locks or excessive queries. | Benchmark at realistic batch sizes, optimize queries, review transactions. |
| Rollback fails to drop function | Triggers or other objects still depend on it. | Drop dependencies in order; avoid careless `CASCADE`. |
| Works in dev, fails in production | Different DBMS/version, SQL file classpath, permissions, or schema. | Compare artifacts, drivers, changelog paths, SQL preview, and schemas. |
| Routine dropped but data remains skewed | Dropping code does not undo data modified/deleted by the routine. | Use a data recovery plan or compensating migration. |

## 13. Verified hands-on lab

**Context:** using a test PostgreSQL instance with `customer_record(id, email)`. The team needs auditing when email changes plus an audit-data maintenance procedure.

### Phase A — Design and deployment

1. Prepare the test database, source table, and at least two mock customers.
2. Build the changelog from section 3's example, ensuring changesets follow the order: audit table → trigger function → trigger.
3. If adding the procedure from section 4, place it after the audit table; do not call the data-purge procedure yet.
4. Run `validate`, `status`, and inspect SQL preview. Verify dollar-quoted strings remain intact and changeset IDs do not collide.
5. Run `update`, then inspect objects in PostgreSQL metadata and `DATABASECHANGELOG`.

### Phase B — Behavioral testing

1. Update one row's email and confirm one audit record with accurate `OLD`/`NEW` values.
2. Update to the same email value and verify the trigger `WHEN` clause prevents unwanted audit rows.
3. Update multiple rows, measuring latency and audit record count.
4. Trigger a failing operation inside a transaction and observe whether both the originating change and audit row roll back.
5. Verify application account permissions: allowed to run required DML without necessarily having `CREATE`/`DROP` routine privileges.

### Phase C — Versioning the function

1. Modify `audit_customer_email_change()` body for a new verified requirement, such as adding formatting logic per business rules.
2. Run `validate` and SQL preview, checking whether `runOnChange` picks up the function changeset as designed.
3. Run on the test database, confirming the trigger still references a valid function and new data matches expectations.
4. Test reverting to the old body: confirm `DROP FUNCTION` is not a suitable rollback while the function serves an active trigger.

### Phase D — Rollback and risk assessment

1. On an **isolated test database**, roll back the trigger-creation changeset and verify the trigger is gone.
2. Roll back the function after removing dependent objects.
3. Drop the audit table only if mock data can be discarded; confirm dropping the table loses audit history.
4. Document the alternative production plan: preserving data, restoring old body, and re-enabling functionality if errors arise.

**Completion criteria:** the same changelog creates all three objects cleanly, real behavior is verified, Liquibase history is accurate, rollback follows dependency order, and the learner distinguishes object rollback from data recovery.

## 14. Production deployment checklist

- [ ] Clear need for routine/trigger and version-controlled alongside changelog.
- [ ] Distinguished procedure, function, and trigger rules for the target DBMS.
- [ ] Selected `createProcedure`, `sql`, or `sqlFile` deliberately; checked Liquibase version support.
- [ ] Tested handling of `;`, dollar quotes, `GO`, `/`, or special delimiters.
- [ ] Clear body-change policy: immutable new changeset or `runOnChange`.
- [ ] Evaluated signature, schema name, caller/owner privileges, and all dependent objects.
- [ ] Object creation/removal order is correct; avoided uncontrolled `DROP ... CASCADE`.
- [ ] Did not rely on `DROP` rollback assuming it restores old logic or data.
- [ ] Preconditions verify required state; did not mask errors with arbitrary `MARK_RAN`.
- [ ] Tested function/procedure/trigger on representative real data, including boundary and error cases.
- [ ] Measured per-row trigger overhead and lock risk during batch updates.
- [ ] Reviewed `SECURITY DEFINER`, dynamic SQL, `search_path`, and `EXECUTE` privileges.
- [ ] `validate`, SQL preview, representative environment tests, and recovery plan all pass.
- [ ] Spring Boot/CI/CD loads all SQL resources and uses the exact verified toolchain.

## 15. Self-check questions

1. How do stored procedures, functions, and triggers differ in invocation method and execution timing?
2. Why does PostgreSQL typically require both a trigger function and a trigger object?
3. Why can Liquibase pass `validate` while `CREATE FUNCTION` still fails?
4. What problem does `splitStatements=false` solve for PL/pgSQL bodies containing multiple `;` marks?
5. Why shouldn't MySQL CLI's `DELIMITER` command be pasted verbatim into a JDBC script?
6. When should you use `sqlFile` instead of embedding `sql` directly inside the changelog?
7. How does `runOnChange` differ from `runAlways` and an immutable changeset strategy?
8. Which signature or return-type changes can make `CREATE OR REPLACE` unsafe?
9. Why must the trigger be dropped before the function when rolling back the audit example?
10. Why does dropping a procedure/trigger not equate to restoring data they modified?
11. What security risks does a `SECURITY DEFINER` function carry?
12. To verify a trigger logs audit records properly, what data cases must be tested beyond checking that the trigger exists?

## Conclusion

Managing stored procedures, functions, and triggers with Liquibase means governing **executable code residing inside the database** as a versioned part of the system. Changelogs preserve order, identity, checksums, and deployment history; meanwhile, designers remain responsible for DBMS-specific SQL, delimiters, signatures, dependencies, privileges, performance, data integrity, and rollbacks. With verification covering both definitions and runtime behavior, these SQL objects can be released consistently across development, staging, production, and Java/Spring Boot/CI/CD workflows.
