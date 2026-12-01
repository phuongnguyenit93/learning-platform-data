# Using sql for Changes Not Convenient with Liquibase Change Types

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The **SQL and Objects** chapter focuses on situations where a database change needs to be expressed using specific SQL statements instead of standard change types.

Liquibase has many change types such as createTable, addColumn, createIndex, addForeignKeyConstraint, or createView. These change types are generally easy to read, can be translated into SQL suitable for multiple DBMSs, and support certain rollback capabilities. However, not every DBMS feature can be fully expressed using abstract attributes. In those cases, the **sql** change type allows placing SQL directly inside a changeset.

The principle is: **use dedicated change types when they accurately express the intent, use sql when there is a clear technical reason, and still adhere to full Liquibase migration discipline**. Writing raw SQL does not mean bypassing history, checksums, preconditions, rollbacks, or environment controls.

## 1. When should you use sql instead of built-in change types?

Evaluate whether an existing change type is capable enough to express the change before using raw SQL.

| Need | Initial priority | When to consider sql |
|---|---|---|
| Create table, add column, declare primary key | createTable, addColumn, addPrimaryKey | When special DBMS syntax is needed that change types cannot describe |
| Create regular index | createIndex | When an index with a predicate, physical options, or specialized syntax is needed that is not fully supported |
| Simple data changes | update, insert, loadData | When multi-table UPDATE, CTEs, window functions, or complex data processing are needed |
| View | createView or supported changes | When specific view creation/replacement syntax and full control over SQL are needed |
| Stored procedure/function | createProcedure or supported deployment approaches | When full control over function/procedure definition, complex body, or specific procedural language is needed |
| Trigger, policy, extension, materialized view | Appropriate change type if available and supporting target DBMS | When no corresponding change type exists or vendor-specific syntax is needed |
| Physical configuration and special operational tasks | Find an appropriate change type or operational tool | When SQL is the DBMS-supported approach and locks, transactions, and rollbacks have been defined |

Do not choose sql simply because you are used to writing SQL. If createTable or addColumn is sufficient and the migration needs to support multiple DBMSs, dedicated change types are usually easier to maintain. Conversely, forcing a PostgreSQL/Oracle/SQL Server-specific feature into a change type lacking the required attributes can generate SQL that does not match requirements.

### 1.1. Advantages of sql

- Proactively use syntax supported by the DBMS, including new features.
- Can use CTEs, window functions, multi-step DML, or specialized DDL.
- Precisely control options for indexes, views, functions, policies, or triggers.
- Conveniently bring SQL scripts reviewed by DBAs into deployment history.
- Still keeps SQL inside a changeset with id, author, precondition, checksum, and DATABASECHANGELOG history.

### 1.2. The Trade-offs

- **Lower portability:** PostgreSQL SQL does not automatically run on MySQL, Oracle, or SQL Server.
- **Rollback may need to be written manually:** Liquibase cannot safely reverse-engineer arbitrary free-form SQL statements.
- **Harder semantic analysis:** Liquibase does not fully understand objects and dependencies inside an arbitrary SQL snippet.
- **Prone to delimiter and statement splitting errors:** especially with functions/procedures containing semicolons in the body.
- **DBMS-dependent transaction impact:** some DDL auto-commits or is forbidden from running inside a transaction.
- **Higher verification responsibility:** requires proactively reviewing SQL, pre/post-conditions, data, and operational safety.

## 2. Declaring sql in a YAML changelog

For example, PostgreSQL needs a **partial index** that only indexes open orders. An index with a WHERE clause like in this example may not be expressible via the attributes of the createIndex change type in the project's current configuration.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-001-partial-index
      author: db-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - sql:
            comment: Index only for open orders
            sql: |
              CREATE INDEX idx_orders_open_created
              ON app.orders (created_at)
              WHERE status = 'OPEN';
      rollback:
        - sql:
            sql: |
              DROP INDEX app.idx_orders_open_created;
~~~

Meaning:

1. **changeSet.id and author:** identify the history. Together with the logical changelog path, they uniquely identify a changeset.
2. **dbms: postgresql:** restricts the change to the appropriate DBMS, avoiding sending PostgreSQL SQL to other database engines.
3. **preConditions:** stops with HALT if the app.orders table does not exist yet. That is only one condition; the actual environment must also have the created_at and status columns.
4. **changes → sql → sql:** contains the verbatim statement for the DBMS to execute.
5. **rollback:** provides the reverse statement to drop the index if a rollback is appropriate.

The example assumes the app schema and orders table already exist, the created_at/status columns have compatible types, no index with the same name exists, and the migration account has the required privileges. Before running, verify actual conditions and review the SQL against the exact PostgreSQL version in use.

Do not mechanically add IF NOT EXISTS to avoid errors. If an index with the same name but a different definition already exists, that statement could skip the change and cause Liquibase history to record an unintended state. Inspect the actual index structure and decide on a clear transition plan.

## 3. Organizing sql in XML and formatted SQL

### 3.1. XML changelog

In XML, SQL is placed inside the sql element within a changeSet:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="orders-2026-001-partial-index"
               author="db-team"
               dbms="postgresql">
        <sql>
            CREATE INDEX idx_orders_open_created
            ON app.orders (created_at)
            WHERE status = 'OPEN';
        </sql>
        <rollback>
            <sql>DROP INDEX app.idx_orders_open_created;</sql>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

Choose the schemaLocation/XSD appropriate for your Liquibase version and project XML rules. In this example, special XML characters must be escaped if the SQL statement contains content that conflicts with XML syntax, such as less-than signs or ampersands.

### 3.2. Formatted SQL changelog

A .sql file can serve as a changelog read directly by Liquibase if it uses the **formatted SQL** format:

~~~sql
--liquibase formatted sql

--changeset db-team:orders-2026-001-partial-index dbms:postgresql
CREATE INDEX idx_orders_open_created
ON app.orders (created_at)
WHERE status = 'OPEN';

--rollback DROP INDEX app.idx_orders_open_created;
~~~

Lines starting with Liquibase special markers such as --liquibase formatted sql, --changeset, and --rollback are changelog control syntax; they are not merely normal SQL comments when Liquibase recognizes the file as formatted SQL.

**Distinction:** a SQL file used as a *formatted SQL changelog* contains its own changeset boundaries; whereas a SQL file embedded using the sqlFile change type is typically the SQL body of a changeset already defined in YAML/XML/JSON. Do not arbitrarily switch file loading methods if doing so alters the identity and history of already-executed changesets.

## 4. How do sql, sqlFile, and formatted SQL differ?

| Approach | Where changeset is defined | Where SQL is stored | Best suited when |
|---|---|---|---|
| sql | YAML/XML/JSON changelog | Directly inside the sql block | Short or medium SQL, wanting to see SQL immediately when reviewing the changeset |
| sqlFile | YAML/XML/JSON changelog | Referenced external SQL file | Long SQL, needing dedicated syntax highlighting or scripts handed over by a DBA |
| Formatted SQL | The .sql file itself | Immediately after the changeset marker in the file | Teams wanting to manage the entire changelog in SQL with Liquibase markers |

Example referencing sqlFile in a YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-002-create-trigger
      author: db-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/postgresql/create_orders_trigger.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
      rollback:
        - sqlFile:
            path: sql/postgresql/drop_orders_trigger.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
~~~

This is an **illustrative path example** and does not require creating additional files in this lesson. In a real project, referenced files must exist and be packaged into the same deployment artifact.

Important attributes:

- **path:** location of the SQL file.
- **relativeToChangelogFile:** how to resolve the path relative to the current changelog file.
- **encoding:** content encoding; UTF-8 should be standardized where appropriate.
- **splitStatements:** whether Liquibase splits the content into multiple statements.
- **rollback:** should be explicitly declared if the change has a reversal plan.

Whether using sql or sqlFile, once released, the file/changelog must still be treated as immutable history. Do not modify an external SQL file of an already-deployed changeset and ignore the checksum or deployment logic impact.

## 5. Important attributes when using sql

Raw SQL may contain specialized syntax requiring Liquibase to know how to process the string before sending it to JDBC/the database. Several frequently used options:

| Attribute | Common configuration level | Effect |
|---|---|---|
| sql | sql change type | SQL statement content |
| dbms | changeset or sql change in supported formats | Restricts which DBMS can receive the SQL |
| splitStatements | sql/sqlFile | Controls whether Liquibase splits the SQL block into separate statements |
| endDelimiter | sql/sqlFile | Specifies the statement terminator when Liquibase splits SQL |
| stripComments | sql/sqlFile | Controls stripping comments before sending SQL |
| runInTransaction | changeset | Determines whether Liquibase attempts to run the changeset inside a transaction |
| runOnChange / runAlways | changeset | Controls scenarios where a changeset re-runs intentionally |
| preConditions | changeset/changelog per allowed locations | Checks conditions prior to execution |
| rollback | changeset | Defines how to reverse the change |

Specifically supported attributes may vary by changelog format, Liquibase version, and executor. In particular, when using Liquibase Pro's **native executor** for tools like psql, SQLcl, or sqlcmd, statement splitting is handled by the native tool; do not mechanically apply splitStatements/endDelimiter intended for JDBC.

### 5.1. splitStatements: split or keep SQL block intact

When splitStatements is enabled, Liquibase can split a SQL block based on delimiters such as semicolons or GO lines according to parser rules. This is convenient for scripts consisting of simple statements:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: demo-001-basic-sql
      author: db-team
      changes:
        - sql:
            splitStatements: true
            sql: |
              UPDATE app.orders SET status = 'OPEN'
              WHERE status IS NULL;

              UPDATE app.orders SET reviewed = FALSE
              WHERE reviewed IS NULL;
~~~

The snippet above is only an illustration in a database that already has the relevant columns. The two UPDATE statements can acquire locks and modify many rows; evaluate data volume and transactions before using in production.

**Do not treat Liquibase's parser as a complete SQL parser for every dialect.** A function block with BEGIN/END and multiple semicolons inside may be split incorrectly if an inappropriate configuration is used.

When the entire body is **one complex statement** whose internal semicolons the DBMS handles itself, consider splitStatements: false.

### 5.2. endDelimiter: an appropriate terminator for the script

endDelimiter helps define the terminator for splitting SQL. Some DBMSs use delimiters other than semicolons when running scripts; some CLI tools also allow changing the delimiter at the client layer.

Keep in mind:

- A delimiter used in a SQL client tool is not necessarily syntax accepted by the DBMS over JDBC.
- Do not put an arbitrary delimiter into the SQL body and expect the database to understand it.
- For PostgreSQL functions with dollar-quoted bodies, it is usually more helpful to keep them as a single statement using splitStatements: false.
- With a native executor, prefer letting the native tool split statements according to its own rules.
- Configuration should be tested with update-sql and executed on a test database running the exact target DBMS.

### 5.3. stripComments: comments can carry meaning

Some SQL comments are purely explanatory, but some database engines use hint-style comments to influence the execution plan. If stripComments is enabled, comments may be removed before sending the SQL.

Therefore, inspect the script content and DBMS before deciding. Do not assume comments are completely harmless or always need removal. With formatted SQL, Liquibase markers must be handled according to changelog format rules; do not confuse them with regular application comments.

### 5.4. runInTransaction: controlling transaction boundaries

runInTransaction is a changeset attribute, not an attribute of an individual SQL statement. Normally Liquibase attempts to run a changeset inside a transaction on DBMSs that support it; however, many types of DDL have their own commit rules and certain operations are not permitted inside a transaction.

When you must set runInTransaction: false, prefer **one verifiable operation per changeset**. If it contains multiple SQL statements and the last one fails, earlier statements may have already modified the database while history has not recorded completion, making recovery difficult.

## 6. PostgreSQL Example: creating an index CONCURRENTLY

In a high-write-traffic system, creating a regular index can cause unexpected locking impacts. PostgreSQL supports CREATE INDEX CONCURRENTLY to reduce certain lock types against write operations, but this command **cannot run inside a transaction block**. This is a fitting scenario for sql with runInTransaction: false.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-003-index-online
      author: db-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_orders_open_created
              ON app.orders (created_at)
              WHERE status = 'OPEN';
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY app.idx_orders_open_created;
~~~

**This is an alternative approach** to the non-CONCURRENTLY partial index example in section 2; do not put both changesets creating the same index into an actual changelog.

### 6.1. Remaining risks

CREATE INDEX CONCURRENTLY does not mean the operation has zero operational impact. It can run for a long time, consume I/O, wait on other transactions, and fail due to data or session issues. If interrupted, PostgreSQL may leave behind an **invalid index**; a retry relying solely on IF NOT EXISTS could skip an index with the same name that is invalid.

The process requires:

1. Confirming table, column, predicate structure, and index name.
2. Checking load levels and the deployment window; ensuring sufficient resources and wait time.
3. Verifying no equivalent index or invalid index exists that needs cleanup.
4. Reviewing update-sql with the exact transaction configuration.
5. Running a dedicated migration, monitoring progress and logs.
6. After execution, verifying the index is truly valid via the PostgreSQL catalog.
7. If it fails, diagnosing any remaining index and Liquibase history before retrying.
8. Testing rollback in a test environment; DROP INDEX CONCURRENTLY also has transaction restrictions.

Because runInTransaction: false is set, do not add UPDATE statements or multiple DDL commands to the same changeset without a plan for intermediate states. Liquibase's locking mechanism does not turn all non-transactional changes into an atomic transaction.

## 7. PL/pgSQL Example: function containing multiple semicolons

A PostgreSQL function has semicolons in its body, so you cannot rely on every semicolon to split it into independent SQL statements.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-004-normalize-code-function
      author: db-team
      dbms: postgresql
      runOnChange: true
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE FUNCTION app.normalize_order_code(input_code TEXT)
              RETURNS TEXT
              LANGUAGE plpgsql
              AS $$
              BEGIN
                  RETURN UPPER(TRIM(input_code));
              END;
              $$;
~~~

Key points to understand:

- splitStatements: false sends **the entire function creation statement** for the database to process.
- AS $$ ... $$ is PostgreSQL's dollar-quoted string syntax.
- CREATE OR REPLACE FUNCTION is used when updating the definition conforms to PostgreSQL's rules.
- runOnChange: true allows Liquibase to re-execute the changeset when a change in definition is detected, suitable for certain objects that can be replaced wholesale.
- Do not apply runOnChange to arbitrary raw SQL, especially non-idempotent INSERT/UPDATE statements or one-time ALTER TABLE statements.

### 7.1. Rollback for rerunnable functions

The example above intentionally omits an automatic rollback declaration. If the function is updated from version A to version B, a DROP FUNCTION operation does not restore definition A. To roll back properly, you must preserve or reconstruct the **previous function definition**, check dependencies, and implement a verified reversal plan.

For functions that can be replaced wholesale, some teams choose to deploy new versions via separate changesets rather than editing a runOnChange changeset. Choose a consistent strategy aligned with audit and rollback goals; a rerunnable changeset has a different history than a sequence of immutable one-time changesets.

### 7.2. Procedures and scripts with special batch delimiters

For SQL Server, the batch separator GO is client-tool syntax, not a standard SQL statement sent directly through every JDBC driver. For Oracle, the forward slash used after PL/SQL blocks in some clients must also be distinguished from the actual statement content.

Before putting a DBA's script into Liquibase, determine which SQL client the script was written for, whether a special endDelimiter is needed, whether it contains multiple statements or procedural blocks, and whether the executor in use is JDBC or native. Do not copy a client-tool script verbatim into a sql change assuming Liquibase will parse it correctly.

## 8. Complex DML Example: controlled backfill

Suppose the app.orders table had a priority column added in an earlier changeset, and values need to be assigned to rows without a priority based on total amount. An UPDATE statement with a CASE expression can be written using sql:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-005-backfill-priority
      author: db-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: priority
      changes:
        - sql:
            sql: |
              UPDATE app.orders
              SET priority = CASE
                  WHEN total_amount >= 1000000 THEN 'HIGH'
                  ELSE 'NORMAL'
              END
              WHERE priority IS NULL;
~~~

The example assumes the total_amount column exists and the data supports comparison types. Do not define a rollback by simply setting all priority values back to NULL: that operation does not distinguish data created by this migration from pre-existing data and could erase valid information.

For production data:

- Check the number of rows to be updated before running.
- Review indexes, locks, transaction log/WAL, and execution duration.
- Choose batched/staged backfill via a separate process if the table is very large; a long SQL changeset does not automatically have resume capability.
- Define handling for NULLs and out-of-domain business values.
- Prepare post-check queries for remaining NULL row counts, HIGH/NORMAL distribution, and business invariants.
- Document actual rollback feasibility: snapshot/audit table, backup, or forward-fix if data reversal is not safe.
- Do not re-run using runAlways or runOnChange unless intent and idempotency have been proven.

Raw SQL provides flexibility, but it does not replace designing auditable data changes with post-condition checks.

## 9. Preconditions, context, label, and dbms when using sql

Free-form SQL still resides inside a Liquibase changeset, so it can be combined with execution control mechanisms.

### 9.1. Preconditions protect assumptions

For example, only creating an index if the table exists is a basic check. You can add checks using sqlCheck when built-in preconditions are not expressive enough:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-2026-006-guarded-update
      author: db-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders
              WHERE total_amount < 0;
      changes:
        - sql:
            sql: |
              UPDATE app.orders
              SET reviewed = TRUE
              WHERE status = 'CLOSED'
                AND reviewed IS DISTINCT FROM TRUE;
~~~

Here sqlCheck only verifies the written condition; it does not by itself prove the entire database is valid. The example assumes the total_amount, status, and reviewed columns already exist. Verify data types, updated row counts, and application impact.

On precondition failure, onFail: HALT is usually appropriate when continuing could cause corrupted data. Using onFail: MARK_RAN requires extreme caution: Liquibase may record the changeset as processed even though the SQL never ran. Do not use MARK_RAN to mask schema errors or skip unexecuted migrations.

### 9.2. Context and label partition intent

Contexts and labels help select sets of changesets by environment or release purpose. For example, a demo data seed script may be intended solely for the development environment. However, filtering changesets does not make SQL safe: you still need the right DBMS, privileges, preconditions, and target data.

Avoid using contexts or labels to make the same id/author/file path carry different SQL definitions across environments. If structures genuinely differ by DBMS, manage changesets with explicit dbms attributes and test on each engine.

### 9.3. DBMS-specific does not mean all DBMSs are supported

In the PostgreSQL example, dbms: postgresql ensures Liquibase only selects the changeset for that DBMS according to filtering rules. However, if the same application supports both PostgreSQL and Oracle, a valid alternative must exist for Oracle; merely skipping the PostgreSQL changeset does not prove the business feature was created on Oracle.

You can use separate changesets per DBMS with distinct identifiers, or adjust the design to use common change types. Document the compatibility matrix and verify the resulting schema on each DBMS.

## 10. SQL and changelog properties

Some changes use environment-specific schemas or object names. Liquibase supports **property substitution** in changelogs, but property substitution is string processing, not safe SQL bind parameters.

Concept example: a job runs with appSchema = commerce_test and the SQL uses that value in a schema name. Configuration sources must be strictly controlled. If an unvalidated property is interpolated verbatim into SQL, it can cause syntax errors, target the wrong schema, or introduce SQL injection risks.

Specifically:

- Do not pass values received directly from user requests into table/schema names in migrations.
- Use an allowlist of schema/object names; do not concatenate SQL from arbitrary strings.
- Distinguish Liquibase configuration parameters from Spring Boot placeholders in application.yml.
- Inspect the resolved SQL with update-sql before running.
- Do not embed secrets/passwords in SQL where they get saved in logs or pipeline reports.
- Retain the non-sensitive configuration set alongside the release for reproducibility.

Changing a property does not automatically create a new migration for an already-executed changeset. If an actual structural change is needed, create an additional changeset rather than editing a parameter value and hoping Liquibase re-runs history.

## 11. Transactions, locks, and non-transactional operations

For changesets containing SQL:

1. **Desired default:** a small, clearly scoped changeset capable of atomic execution where the DBMS supports it.
2. **DDL with auto-commit:** some DBMSs auto-commit when running DDL; Liquibase cannot roll them back via transactions like ordinary DML.
3. **Operations forbidden in transactions:** CREATE INDEX CONCURRENTLY on PostgreSQL is an example requiring evaluation of runInTransaction: false.
4. **Long-running operations:** can hold locks, consume transaction log space and I/O, and impact application transactions.
5. **Multi-statement changesets:** if non-transactional and one statement fails, the database may be left partially modified.
6. **Liquibase history:** DATABASECHANGELOG records Liquibase's processing state, but it does not automatically repair a half-finished schema if the DBMS has partially committed.

Do not bundle multiple complex dependent commands into the same changeset just because you can write them in one sql block. Splitting into multiple changesets with clear post-conditions generally makes re-running, diagnosing, and recovering easier.

### 11.1. Do not arbitrarily set failOnError: false

If an important change fails, silently continuing can make a pipeline falsely succeed while leaving the database in an unexpected state. For mandatory DDL/DML, let errors surface clearly, use preconditions to stop early, and deploy a verified fix.

Only use error-ignoring behavior in deliberate scenarios that have been thoroughly reviewed and have independent post-checks; do not treat ignoring errors as "idempotency".

## 12. Rollback for raw SQL: must be explicitly designed

For many dedicated change types, Liquibase knows common reversal methods. With **raw SQL**, automatic rollback generation is very limited; you must proactively write rollbacks or define an alternative recovery procedure.

### 12.1. Easily reversible cases

Creating a new index without affecting primary data can be rolled back with DROP INDEX if DBMS requirements are met and no unhandled dependencies exist.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: demo-010-create-index
      author: db-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX idx_orders_created_at
              ON app.orders (created_at);
      rollback:
        - sql:
            sql: |
              DROP INDEX app.idx_orders_created_at;
~~~

Rollback must target the exact index/schema. If an old index already existed and the changeset accidentally created a duplicate or used IF NOT EXISTS, the rollback DROP INDEX could drop an object not created by the changeset; therefore, preconditions must be verified.

### 12.2. Cases not easily reversible

- Multi-row DELETE or UPDATE without saving originals.
- Transforming data from an old structure to a new one via a non-bijective mapping.
- DROP COLUMN/TABLE that causes data loss.
- Complex permission/policy changes that may depend on prior state.
- Modifying a function with CREATE OR REPLACE without preserving the previous definition.
- Non-transactional operations that make partial changes before failing.

In these cases, a simple "reverse" SQL statement may fail to restore the prior state. Backups, data copies, a forward-fix strategy, or a multi-step rollback plan are required. Review rollback-sql on a test database at the exact target rollback version; do not treat rollback as a guarantee of restoring all data.

### 12.3. Running rollback over a selected scope

Only roll back when you know the exact set of changesets to be reversed. Scope can be managed via tags or Liquibase-supported rollback mechanisms. Before executing for real, review the reverse SQL, locks, dependencies, and compatibility with still-running application versions.

Do not manually delete rows from DATABASECHANGELOG to force Liquibase to re-run a change. Manually editing the history table can create drift between history and schema.

## 13. Checksums and the immutability principle of deployed SQL

Once a changeset containing sql or sqlFile is deployed, Liquibase records its identifier and checksum in DATABASECHANGELOG. After running in a shared environment, **do not edit historical SQL content as though it had never been deployed**.

For example, changeset A creates a partial index. A few weeks later, you want to change the predicate from status = 'OPEN' to status IN ('OPEN', 'PENDING'). You should not edit the SQL inside A so that different environments share the same identifier while having two different index definitions.

The usually appropriate approach:

1. Keep changeset A and the released SQL file intact.
2. Create changeset B to replace the index in an order suitable for the DBMS; you can create the new index, switch over, and then drop the old index when safe.
3. Verify SQL, lock duration, post-conditions, and rollback/forward-fix.
4. Include B in a new release and reconcile history across environments.

### 13.1. When to use runOnChange?

For functions or views designed from the start to be **replaced completely** when content changes, runOnChange may be suitable. The SQL must be safe to re-run and the DBMS must support replacement syntax. Changes to comments or whitespace alone might not trigger re-execution, depending on checksum handling.

Do not enable runOnChange broadly to bypass checksum errors. One-time DDL, data backfills, ALTER TABLE, or non-idempotent INSERTs should not casually become rerunnable changes.

### 13.2. Do not use clear-checksums to mask errors

When a checksum mismatch is reported, compare the deployed file/commit, the current definition, the history, and the actual schema. The clear-checksums command affects stored checksums; **it does not fix the schema and does not turn an incorrect change into a correct one**.

Similarly, validCheckSum only permits accepting a known checksum in appropriate cases; it does not automatically execute new content. Only use these mechanisms after verifying the root cause and making a clear engineering decision.

## 14. Verifying SQL before and after migration

Before running custom SQL on a target database, there should be a process at least as follows:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

After confirming the right database, schema, context/label filters, and that the changes have been reviewed:

~~~bash
liquibase update
liquibase history
~~~

**Command limitations:**

- validate checks changelog validity and conditions within Liquibase's scope; it does not prove the SQL will work against real data.
- status shows which changesets are pending under the current configuration; it does not automatically detect all schema drift.
- update-sql displays the planned SQL; it does not guarantee the DBMS will accept the SQL and does not always reflect every runtime impact, lock, or native executor behavior.
- history shows the history recorded by Liquibase; it must be combined with metadata and real data queries to confirm post-conditions.

### 14.1. PostgreSQL index verification example

After creating an index, you can check catalog information:

~~~sql
SELECT ns.nspname AS schema_name,
       tbl.relname AS table_name,
       idx.relname AS index_name,
       pg_index.indisvalid AS is_valid,
       pg_index.indisready AS is_ready
FROM pg_index
JOIN pg_class idx ON idx.oid = pg_index.indexrelid
JOIN pg_class tbl ON tbl.oid = pg_index.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'app'
  AND tbl.relname = 'orders'
  AND idx.relname = 'idx_orders_open_created';
~~~

For partial indexes, also inspect the actual definition/predicate; you can refer to PostgreSQL's pg_get_indexdef:

~~~sql
SELECT pg_get_indexdef(indexrelid) AS index_definition
FROM pg_index
WHERE indexrelid = 'app.idx_orders_open_created'::regclass;
~~~

These are metadata verification queries. For other DBMSs, use their corresponding catalogs. Do not assume that because an index name exists, the index is valid after a failed CREATE INDEX CONCURRENTLY attempt.

### 14.2. Verifying data after UPDATE

If raw SQL backfills a status column, establish post-conditions such as:

- Count of remaining NULL rows after update.
- Row count classified by each status.
- Count of rows violating constraints or business invariants.
- Updated row count matching expected scale.
- Application smoke test able to read and write data after migration.

Post-check queries and results can be recorded in release logs. Do not rely solely on the update command returning exit code 0.

## 15. Spring Boot and CI/CD integration

In Spring Boot, Liquibase can be configured to run the changelog on application startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

If the YAML changelog contains sql changes, Spring Boot does not "re-interpret" them into another change type; Liquibase still processes the SQL according to its configuration and DBMS. If the application runs multiple instances, all instances must use the same changelog set and metadata tables so locking works consistently.

For SQL changes that could block the application or require runInTransaction: false, it is often easier to control if the pipeline runs a dedicated migration job before routing traffic to the new application version. In that case, whether runtime automatic Liquibase execution is enabled must be designed and configured consistently.

### 15.1. Essential CI/CD quality gates

| Step | Check |
|---|---|
| Pull request review | Is raw SQL truly needed? Which DBMS is the SQL targeting? |
| Validate | Does the changelog parse, are id/author/paths stable, are checksums normal |
| Static review | Are there DDL/DML side effects, secrets, injection risks, or syntax errors? |
| Database test | Test on both a fresh database and one with existing history, with sufficiently large/representative data |
| SQL preview | Review update-sql using the exact config to be used during update |
| Transaction review | Determine runInTransaction, DDL auto-commit, locks, and timeouts |
| Recovery review | Is there a practical rollback, backup, or verified forward-fix |
| Deploy | Single responsible process, using appropriate privileges and monitoring |
| Post-deploy | Verify DATABASECHANGELOG, schema, data, and application |
| Audit | Archive commit, artifact, SQL changes, check results, and approvers |

Do not let CI/CD run arbitrary raw SQL with global DBA privileges if only limited privileges on a single schema are required. For specialized DDL and security objects, grant least privilege and coordinate with DBAs per organizational procedures.

## 16. Common errors and diagnosis

| Symptom | Possible cause | What to check |
|---|---|---|
| SQL split in the middle of function/procedure body | Inappropriate splitStatements or delimiter | Check semicolons in body, sql/sqlFile configuration, and executor |
| PostgreSQL reports CREATE INDEX CONCURRENTLY cannot run inside a transaction block | Changeset is still running in a transaction | Check runInTransaction, move to a dedicated changeset if needed |
| Re-running index creation reports already exists | Changelog partially ran or index pre-existed | Check catalog, index state, and DATABASECHANGELOG |
| Index has the right name but is not used by planner | Invalid index, mismatched predicate, or statistics/planner | Check pg_index and pg_get_indexdef, test actual queries |
| SQL runs in dev but fails in production | Different DBMS/version/schema/permissions | Compare environments and review dialect-specific syntax |
| Function/view not found after update | Changeset filtered out by dbms/context/label or SQL ran in wrong schema | Check status, history, schema, and filters |
| DML updates too many rows | Missing/wrong WHERE/filter or unexpected data | Pause, check backup, row counts, and transaction logs |
| Rollback runs but loses data | Reverse statement cannot restore original values | Use planned backup/audit/forward-fix |
| Checksum mismatch | SQL in old changeset was edited or parser/format changed | Compare deployed artifacts, restore history, create new changeset |
| SQL contains unresolved placeholders | Unconfigured property or wrong name | Check input parameters and generated SQL |
| External SQL file not found | Wrong path or relativeToChangelogFile | Check artifact packaging and file location |
| Rollback causes syntax error | Rollback SQL uses wrong DBMS syntax or wrong transaction boundary | Test rollback-sql, review on actual DBMS |

### 16.1. Distinguishing parser, permission, and state errors

When an error occurs, do not randomly toggle splitStatements or run clear-checksums.

1. **Parser/syntax error:** inspect submitted SQL, delimiter, quotes, XML escaping, and DBMS version.
2. **Permission error:** inspect migration user, schema, roles, object creation/alter privileges, and dependency privileges.
3. **State error:** inspect pre-existing objects, partially migrated data, active locks, and Liquibase history.
4. **Configuration error:** inspect URL, catalog/schema, context/label/dbms, sqlFile paths, and property values.
5. **Operational error:** inspect long transactions, lock waits, timeouts, deadlocks, logs, and resource pressure.

Do not manually edit or delete rows in DATABASECHANGELOG or DATABASECHANGELOGLOCK to "clear the error" before knowing which migrations have run and where the actual database stands.

## 17. Hands-on Lab: using sql to create a partial index

**Objective:** learn how to choose raw SQL when a change type cannot adequately express a feature, write a rollback, preview SQL before deployment, and verify the actual index. Use only a test PostgreSQL instance; do not run on production.

### Step 1. Prepare the test table

Use a separate changeset to create the table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-orders
      author: learner
      changes:
        - createTable:
            schemaName: app
            tableName: lab_orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
~~~

The app schema must be pre-created using your lab environment's standard procedure.

### Step 2. Add the partial index using sql

Add a new changeset below the table creation changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-002-create-partial-index
      author: learner
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX idx_lab_orders_open_created
              ON app.lab_orders (created_at)
              WHERE status = 'OPEN';
      rollback:
        - sql:
            sql: |
              DROP INDEX app.idx_lab_orders_open_created;
~~~

This is an **illustrative changeset snippet to append to the same databaseChangeLog**; do not create a second databaseChangeLog inside the same file. Note the clear id/author, PostgreSQL-restricted dbms, index-creation SQL, and index-dropping rollback.

### Step 3. Validate and review SQL

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Check:

- No syntax errors when parsing YAML.
- Table creation SQL appears before index creation SQL on a fresh database.
- Index creation SQL targets the right app schema, lab_orders table, and predicate status = 'OPEN'.
- No SQL targets business tables outside the lab scope.
- The changelog points to the correct test database.

### Step 4. Execute and verify

Run update on the lab environment, then inspect history:

~~~bash
liquibase update
liquibase history
~~~

Verify the index via the PostgreSQL catalog:

~~~sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'app'
  AND tablename = 'lab_orders'
ORDER BY indexname;
~~~

Compare the idx_lab_orders_open_created definition with your design goal. You can insert test data to observe the execution plan of a query with the matching predicate; however, whether the planner chooses the index also depends on statistics, data distribution, and table size.

### Step 5. Discuss rollback and transactions

In an isolated lab environment, preview the planned rollback SQL using your project's Liquibase mechanism and execute it only after confirming the rollback scope. Verify the index is dropped while the data table remains intact.

Then compare with the CREATE INDEX CONCURRENTLY option: why runInTransaction: false is required, why failure can leave an invalid index, and why a changeset containing only a single operation is easier to recover.

### Step 6. Extension: function containing semicolons

Read the function example in section 7 and explain why splitStatements: false prevents mis-splitting semicolons inside BEGIN/END. If practicing on a lab database, add a separate changeset with a new id; do not modify an already-executed changeset to change its purpose. Record the planned SQL, verification results, and recovery plan.

## 18. Pre-release checklist for raw SQL

- [ ] Verified that a dedicated change type cannot express the requirement or is unsuitable.
- [ ] Documented which DBMS/version the SQL targets and applied an appropriate dbms filter.
- [ ] Placed SQL in a changeset with stable id, author, and changelog path.
- [ ] Checked whether splitStatements, endDelimiter, and stripComments fit the SQL content.
- [ ] If SQL contains functions/procedures, checked semicolons, quotes, and executor.
- [ ] If operations forbidden in transactions exist, designed controlled runInTransaction: false.
- [ ] Verified tables/columns/schemas, privileges, dependencies, object names, and existing data.
- [ ] Reviewed preconditions and avoided using MARK_RAN to mask errors.
- [ ] Avoided using property substitution from untrusted sources to assemble raw SQL.
- [ ] Avoided recording passwords, tokens, or sensitive data in changelogs/pipeline logs.
- [ ] Included an accurate rollback or a backup/forward-fix plan for irreversible changes.
- [ ] Avoided editing raw SQL in already-deployed changesets; new requirements get new changes unless rerunnability was designed from the start.
- [ ] Tested against the corresponding production DBMS, covering both fresh installs and upgrades from prior history.
- [ ] Executed validate, status, update-sql, and reviewed SQL prior to update.
- [ ] Verified DATABASECHANGELOG, database objects, and data after update.
- [ ] Recorded commit, artifact, non-sensitive config, and post-check results.

## 19. Conclusion

The **sql** change type is a controlled escape hatch when abstract change types cannot sufficiently express a DBMS-specific feature or operation. It is especially useful for partial indexes, complex DML SQL, functions/procedures, triggers, policies, and DDL operations with special operational requirements. Choose among sql, sqlFile, and formatted SQL based on ease of review, packaging, and history stability.

Using SQL directly does not remove Liquibase's migration management responsibilities: identifiers and checksums still matter, preconditions and dbms restrict execution, rollbacks/forward-fixes must be explicitly designed, and transactions and delimiters must match the actual SQL. Combining pre/post-deployment verification, consistent Spring Boot or CI/CD configuration management, and changeset immutability keeps specialized changes safe, auditable, and reproducible across environments.
