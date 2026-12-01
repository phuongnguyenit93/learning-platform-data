# Choosing Common Change Types vs. Dialect-Specific SQL

## 1. Objectives and Context

Liquibase supports multiple database management systems (DBMSs), yet not every SQL statement shares identical syntax or behavior across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and H2. A migration that creates a table, adds a column, or defines a foreign key can usually be expressed using Liquibase **change types**. Meanwhile, operations such as online index creation, function declarations, extension configuration, or DBMS-specific syntax may require **raw SQL**.

Making the wrong choice hurts changelog maintainability in two directions. Writing everything in one DBMS's SQL strips the team's ability to deploy on other engines. Forcing every feature into generic change types can fail to express the required behavior or accidentally hide critical differences between DBMSs.

This lesson belongs to the **Multiple Databases** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on how to **choose between common change types and dialect-specific SQL** to balance portability, precision, and control when a product supports multiple DBMSs.

After this lesson, you should be able to:

1. Distinguish common change types, DBMS-limited change types, and dialect-specific SQL.
2. Choose change types for common DDL/DML and recognize when custom SQL is required.
3. Organize changesets by DBMS without corrupting deployment history.
4. Manage SQL in YAML, SQL files, and formatted SQL changelogs.
5. Configure delimiters, splitStatements, and transactions appropriately for functions, procedures, or special DDL.
6. Write preconditions, rollbacks, and test rules for each DBMS.
7. Verify generated SQL on the exact DBMS version, JDBC driver, and Liquibase version.
8. Integrate a DBMS matrix into CI/CD and keep changelogs traceable.

## 2. Principles for Choosing Representation

Choose the **clearest expression of the migration intent** first, and optimize for brevity second.

A practical decision order:

1. **Common change type** if Liquibase expresses the intent accurately and target DBMSs support equivalent behavior.
2. **Change type combined with DBMS attributes** if a change type exists but only fits certain engines or needs customization.
3. **DBMS-specific SQL** if the feature, syntax, or behavior cannot be expressed accurately with a change type.
4. **Platform-managed job/bootstrap** if the operation involves infrastructure accounts, extensions, admin privileges, or database-wide configuration that should not belong to the application schema lifecycle.

Do not pick a change type simply because its name resembles the SQL statement you want. Inspect the SQL Liquibase generates and verify actual behavior on the target DBMS.

### 2.1. A Change Type Does Not Equal a Fixed SQL Statement

For instance, createTable can be translated by Liquibase into DDL syntax suited for each DBMS. Yet the exact result still depends on:

- Liquibase version.
- DBMS and DBMS version.
- JDBC driver.
- Declared data types and attributes.
- Default schema/catalog.
- Engine-supported features and limits.

Therefore, change types **partially abstract differences**; they do not guarantee every DBMS shares identical capabilities or performance.

### 2.2. Dialect-Specific SQL Is Not a Bad Choice

Direct SQL is appropriate when the team needs a vendor-specific feature or exact control over the statement sent to the DBMS. Examples: PostgreSQL CREATE INDEX CONCURRENTLY, SQL Server ONLINE = ON in supported index operations, or Oracle PL/SQL blocks.

What matters is declaring the DBMS scope, documenting the rationale, reviewing generated SQL, testing on the exact version, and planning rollback/failure handling.

## 3. Decision Table: Change Type or SQL?

| Need | Preferred Option | When to Use Custom SQL? |
|---|---|---|
| Create table, columns | createTable, addColumn | Need table options, storage clauses, or custom syntax |
| Add primary/foreign key | addPrimaryKey, addForeignKeyConstraint | DBMS requires special operations or online validation |
| Add unique/check/not-null | addUniqueConstraint, addNotNullConstraint, addCheckConstraint if supported by version | Need custom syntax, validation state, or special constraint options |
| Create index | createIndex | Need concurrent/online, partial index, or specific index method |
| Change data type | modifyDataType or suitable change type | Need custom cast, using expression, collation, or conversion |
| Insert/update data | insert, update, delete, loadData | Need upsert, merge, CTE, or DBMS functions |
| Create sequence | createSequence | Need cache/cycle/order options or custom mechanism |
| Create view | createView or sql | Definition uses custom syntax or requires DBMS options |
| Function/procedure/trigger | Change type if available and suitable; otherwise sql/sqlFile | Usually requires custom SQL/PL/SQL and proper delimiter |
| Grant privileges | sql or SQL file | GRANT/REVOKE models differ across DBMSs |
| Extensions/plugins | Bootstrap process or dialect-specific SQL | Requires admin privileges, server setup, or DBA coordination |

Available change type names and attributes may vary across Liquibase versions. Before choosing, check documentation for your exact version and test on every officially supported DBMS.

## 4. Common Change Types for Standard Schemas

### 4.1. Example: Creating a Table and Constraints

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform-team
      changes:
        - createTable:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customer
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(150)
                  constraints:
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
      rollback:
        - dropTable:
            schemaName: app
            tableName: customer
~~~

This example expresses the intent to create a table, primary key, and required columns without writing CREATE TABLE for each DBMS. Liquibase generates SQL suitable for the DBMSs and data types supported by the version in use.

However, a dropTable rollback deletes all data in the table. It is suitable for exercises or a brand-new table without data to preserve; production requires evaluating backups and recovery capabilities before using it.

### 4.2. Example: Adding a Column and Index

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-created-at
      author: platform-team
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: created_at
                  type: TIMESTAMP
        - createIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_created_at
            columns:
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_created_at
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: created_at
~~~

Splitting into two changesets may be better if the column and index must be released separately or if the index requires a dedicated online creation technique. Also verify whether the column already exists, default data, lock duration, and rollback feasibility.

### 4.3. Example: Structured DML

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-insert-order-status
      author: platform-team
      changes:
        - insert:
            schemaName: app
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: ACTIVE
              - column:
                  name: display_name
                  value: Active
      rollback:
        - delete:
            schemaName: app
            tableName: order_status
            where: "code = 'ACTIVE'"
~~~

Structured change types let Liquibase inspect the target table and columns while handling some SQL and data type differences. Still, a delete rollback is only safe if the ACTIVE row was created solely by this changeset and has not been modified or referenced in ways where deletion causes data loss.

Do not use generic change types for a complex upsert if DBMS conflict behaviors differ and cannot be expressed accurately. In that case, split SQL per DBMS or use a dedicated data process.

## 5. Choosing Portable Data Types

One of the largest sources of divergence is data types. Liquibase lets you declare types inside change types, yet **a type name does not guarantee identical storage size, rounding behavior, or semantics across all DBMSs**.

| Data Intent | Commonly Considered Types | What to Verify |
|---|---|---|
| Large integer | BIGINT | Range limits, identity/auto-increment |
| Monetary amount | DECIMAL(p,s) or NUMERIC(p,s) | Precision, scale, and arithmetic |
| Short string | VARCHAR(n) | Character vs. byte units, max length limit |
| Long text | CLOB, TEXT, or suitable type | DBMS mapping, indexability |
| Date/time | DATE, TIMESTAMP | Time zone, precision, storage format |
| Boolean | BOOLEAN or equivalent type | Whether DBMS has native boolean or another mapping |
| UUID | UUID or equivalent type | Native support, representation, indexing |
| JSON | JSON, JSONB, or text type | Querying, indexing, validation, and semantics |
| Binary | BLOB, BYTEA, or matching type | Size limits and storage behavior |

For example, BOOLEAN may be natively supported on one DBMS but mapped differently on another. TIMESTAMP may not carry identical time zone semantics. PostgreSQL's JSON and JSONB have different characteristics; they should not be swapped casually just because both store JSON data.

### 5.1. Choose Types by Semantics, Not by Name

Before choosing a type, answer:

- Can values exceed a given integer range?
- Is exact decimal precision required?
- Does a timestamp represent a global instant or local wall-clock time?
- Can strings contain Unicode, and what is the maximum length?
- Is JSON merely stored or queried/indexed by fields?
- How does the Java application map that column type?
- Can every target DBMS uphold the same data invariants?

If one DBMS lacks the desired type, select a shared representation or split the migration by DBMS. Test type conversions and application reads/writes on every engine.

## 6. Differences That Change Types Cannot Hide

A change type may produce valid SQL without guaranteeing equivalent operational behavior. For example:

- Standard index creation can block writes at different levels.
- DDL may implicitly commit on one DBMS while participating in a transaction on another.
- Adding a foreign key may validate all existing rows immediately or support a non-validated state depending on the engine.
- Changing a column type may require an explicit cast expression.
- Identity/sequence allocation rules differ.
- Schema privileges, roles, and ownership models differ.
- Functions/procedures and triggers have different languages, delimiters, and permission models.

Therefore, distinguish **syntactic portability** from **behavioral equivalence**. A migration only counts as multi-DBMS ready after testing key properties: data, constraints, locking, transactions, performance, and permissions.

## 7. When Dialect-Specific SQL Is Needed: Organizing Changesets by DBMS

Liquibase lets you scope changesets by DBMS type via the dbms attribute or dbms precondition, depending on changelog organization.

Example with the same goal of indexing app.orders, implemented differently:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-orders-index-postgresql
      author: platform-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_orders_created_at
              ON app.orders (created_at);
      rollback:
        - sql:
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS app.ix_orders_created_at;

  - changeSet:
      id: 011-orders-index-mysql
      author: platform-team
      dbms: mysql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_orders_created_at
              ON orders (created_at);
      rollback:
        - sql:
            sql: DROP INDEX ix_orders_created_at ON orders;
~~~

The two changesets use **distinct IDs**, the same author, and the same changelog, yet each database applies only its matching branch. Never reuse the same changeset identity for two different DBMS-specific definitions; a database should have one stable definition for an identified changeset.

The example carries assumptions that must be verified:

- PostgreSQL supports CREATE INDEX CONCURRENTLY; this statement cannot run inside a transaction block, so runInTransaction: false is set on that specific changeset.
- If the PostgreSQL command fails, an invalid index may remain; inspect metadata before retrying and clean up safely.
- MySQL uses DROP INDEX ... ON table syntax; you cannot reuse PostgreSQL's DROP INDEX statement directly.
- MySQL online DDL support depends on storage engine, version, and specific conditions; the example above does not guarantee non-blocking index creation.
- Both branches must be tested on the exact DBMS version and representative data.

**Do not use dbms to hide a mandatory change from an unsupported environment.** If the product declares support for both MySQL and PostgreSQL, each branch must deliver equivalent business outcomes or explicitly document product limitations.

### 7.1. dbms Attribute vs. dbms Precondition

You can use the dbms attribute on a changeset to specify applicable DBMSs. Another option is a precondition:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - dbms:
      type: postgresql
~~~

Differences in usage:

- The dbms attribute fits when a changeset belongs exclusively to a specific engine.
- Preconditions fit when expressing execution conditions alongside other checks and defining explicit onFail/onError policies.
- A changeset containing PostgreSQL SQL should halt clearly on another DBMS if selected for execution; never let incompatible SQL be sent to the engine.
- Syntax, composition rules, and skipped-changeset behavior must be verified against your Liquibase version.

## 8. One Shared Changelog with Multiple DBMS Branches

A multi-DBMS project often keeps one master changelog and branches where needed. Illustrative layout:

~~~text
db/changelog/
  db.changelog-master.yaml
  common/
    001-create-customer.yaml
    002-add-customer-email.yaml
  postgresql/
    010-create-customer-index.yaml
    011-create-customer-function.yaml
  mysql/
    010-create-customer-index.yaml
    011-create-customer-procedure.yaml
~~~

The master changelog can include files in a reviewed order. Each branch file uses dbms-specific changesets or appropriate conditions. This is a conceptual layout; it does not require every DBMS to maintain a full duplicate copy of the entire changelog.

### 8.1. Keep Shared Logic in One Place

Do not duplicate all common changesets into every DBMS folder. Duplication creates multiple sources of truth, causing bug fixes or schema changes to be applied inconsistently.

Keep:

- Common tables, columns, keys, and reference data in common.
- Functions, specialized indexes, or DDL needing custom SQL in DBMS branches.
- Environment settings such as URL, user, and password outside the changelog.
- Intentional differences documented in a reviewed support matrix.

When one requirement needs two implementations, place them side by side in documentation or clear folder groups so reviewers can compare outputs.

### 8.2. Changeset IDs and Deployment History

Each changeset needs a stable ID/author/path. Do not change IDs or move files after deployment without a plan to manage logicalFilePath and history.

A PostgreSQL database will not execute changesets scoped strictly to MySQL, and vice versa. Still, verify DATABASECHANGELOG history for each DBMS and never reuse the same identity for different change content.

When adding a new DBMS to a product, do not merely add SQL branches. Verify that the new database has an appropriate baseline, changeset ordering, and accurate deployment history.

## 9. Use Common Change Types First, Add Custom SQL Only When Needed

An effective strategy is:

1. Create tables with createTable.
2. Create primary/foreign keys with the corresponding change types.
3. Create standard indexes with createIndex if default behavior meets requirements.
4. Add custom SQL only for optimizations or features that cannot be expressed portably.
5. Use preconditions to guard objects and DBMSs.
6. Provide dedicated rollbacks for DBMS branches.
7. Verify the resulting schema carries identical meaning across all DBMSs.

For example, the shared table portion:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-create-order-audit
      author: platform-team
      changes:
        - createTable:
            schemaName: app
            tableName: order_audit
            columns:
              - column:
                  name: audit_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_order_audit
                    nullable: false
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: event_name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
~~~

The custom SQL portion can add a specialized index if a DBMS needs specific options. Do not recreate the table inside the DBMS branch; add only the differing part.

## 10. SQL Inside the sql Change Type

When short custom SQL is needed, the sql change type can be placed directly in YAML:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-create-customer-function
      author: platform-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE FUNCTION app.normalize_code(value text)
              RETURNS text
              LANGUAGE sql
              IMMUTABLE
              AS $body$
                SELECT UPPER(BTRIM(value));
              $body$;
      rollback:
        - sql:
            sql: DROP FUNCTION IF EXISTS app.normalize_code(text);
~~~

This example uses a PostgreSQL function with a dollar-quoted body. splitStatements: false prevents Liquibase from splitting on semicolons inside the function. Test on the exact Liquibase/driver version; splitting and delimiter handling can depend on script type and configuration.

A DROP FUNCTION rollback deletes the function and does not automatically restore its prior definition. If the function is already used by the application, consider maintaining a backward-compatible definition or creating a new function version instead of dropping it outright.

### 10.1. Avoid Concatenating SQL from Untrusted Input

Changelog parameters can substitute schema names or certain configuration values, but they are not prepared statements. Never take arbitrary table names, roles, WHERE clauses, or SQL fragments from user/request input and concatenate them into migration SQL.

- Dynamic identifiers must be constrained by an allowlist.
- Data values should use structured change types when appropriate.
- Never place passwords/tokens in SQL, changelogs, or update-sql output.
- Review resolved SQL after Liquibase substitutes parameters.
- Use least-privilege DBMS permissions for the migration account.

## 11. SQL Files with sqlFile

When SQL is long, contains multiple functions/procedures, or the team wants to review SQL using specialized tools, separate SQL from YAML and reference it via sqlFile.

Changelog example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 031-create-reporting-function
      author: platform-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/postgresql/create-reporting-function.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
      rollback:
        - sql:
            sql: DROP FUNCTION IF EXISTS app.reporting_total(date, date);
~~~

An illustrative SQL file might contain:

~~~sql
CREATE OR REPLACE FUNCTION app.reporting_total(
    start_date date,
    end_date date
)
RETURNS numeric
LANGUAGE sql
STABLE
AS $body$
    SELECT COALESCE(SUM(total_amount), 0)
    FROM app.orders
    WHERE created_at >= start_date
      AND created_at < end_date;
$body$;
~~~

This is a structural example; the file path must exist in the actual deployment artifact. relativeToChangelogFile: true resolves the path relative to the referencing changelog, avoiding reliance on the CLI working directory.

splitStatements and endDelimiter must be chosen according to the content:

- Simple SQL scripts with multiple semicolon-terminated statements may need splitStatements true.
- Functions/procedures containing internal semicolons usually need statement splitting disabled or a properly designed delimiter.
- Oracle PL/SQL scripts or SQL Server batches may require special delimiters; verify your Liquibase version and how the executor handles delimiters.
- Never assume all SQL files work under a single configuration.

### 11.1. Managing Paths and Artifacts

SQL files are part of the migration and must be committed and packaged alongside the changelog. If a file is missing from the deployment artifact, the pipeline may pass locally on a developer's machine and fail on the CI runner.

When moving files, account for recorded paths and changeset logicalFilePath values. Never edit already-deployed SQL files without following immutability policies.

## 12. Formatted SQL Changelogs

Liquibase supports **formatted SQL changelogs**, allowing changeset metadata to be declared inside special comments:

~~~sql
--liquibase formatted sql

--changeset platform-team:040-create-audit-view dbms:postgresql
CREATE OR REPLACE VIEW app.audit_summary AS
SELECT status, COUNT(*) AS total
FROM app.orders
GROUP BY status;

--rollback DROP VIEW IF EXISTS app.audit_summary;
~~~

This approach fits when the team wants SQL as the primary format without YAML/XML wrappers. Pay attention to:

- The formatted SQL header must match Liquibase's exact format.
- Changeset/rollback comments must use valid syntax.
- Attributes like dbms, runInTransaction, splitStatements, and endDelimiter must be verified against your version.
- Do not confuse ordinary SQL comments with Liquibase directives.
- Ensure the SQL file is properly included in the master changelog.

Formatted SQL does not make SQL portable. If it contains PostgreSQL syntax, scope the DBMS and provide equivalent branches for other supported DBMSs.

## 13. Delimiters and Stored Procedures/Functions

DBMSs have different rules for defining functions, procedures, triggers, or blocks:

- PostgreSQL supports dollar-quoted bodies like $body$ ... $body$.
- Oracle PL/SQL often uses BEGIN ... END; blocks, and SQL clients may use a standalone `/` line as a delimiter.
- SQL Server uses the GO batch separator in some client scripts, though GO is not an SQL statement sent directly to the server.
- MySQL uses DELIMITER in CLI clients to change statement terminators, though DELIMITER is not a server-side SQL statement.

Liquibase must know how to split statements properly for the script type and version. Never copy a raw script from an interactive SQL client and assume DELIMITER or GO will execute over JDBC.

### 13.1. Attributes to Review

| Attribute | Role | Notes |
|---|---|---|
| splitStatements | Allows Liquibase to split content into multiple statements | Function bodies with internal semicolons can be split incorrectly |
| endDelimiter | Specifies statement-ending delimiter for certain SQL runners | Do not apply arbitrarily across all DBMSs/scripts |
| runInTransaction | Controls running the changeset in a transaction when supported | Some DDL cannot run in transactions; false raises partial-state risk |
| stripComments | Controls SQL comment stripping where supported | Do not strip comments solely to alter checksums without review |
| relativeToChangelogFile | Resolves sqlFile path relative to the changelog | Ensure the file is packaged properly |

A statement that succeeds in psql, sqlplus, or SSMS is not guaranteed to run unchanged over JDBC. Testing must use the exact mechanism Liquibase uses to send SQL.

## 14. Transactions and DDL Differ Across DBMSs

Liquibase can manage transactions at the changeset level based on DBMS support. Yet DDL behavior varies:

- PostgreSQL supports transactional DDL for many operations, with exceptions such as CREATE INDEX CONCURRENTLY.
- MySQL has DDL statements that trigger implicit commits or atomic DDL limitations depending on version/engine.
- Oracle follows implicit commit rules for many DDL statements.
- SQL Server supports transactional DDL for many statements, though not every operation/option behaves identically.

Therefore:

1. Do not assume automatic transaction rollback will undo all DDL on every DBMS.
2. Do not set runInTransaction: false merely to bypass errors.
3. Isolate operations that cannot run in a transaction into their own changesets.
4. If a changeset contains multiple non-atomic SQL statements, plan state checks after each step.
5. Have a cleanup/forward-fix plan for partially failed DDL.
6. Test lock duration and resource usage against representative data.

A changeset containing PostgreSQL CREATE INDEX CONCURRENTLY is an example requiring runInTransaction: false; never assume MySQL/Oracle need the same setting.

## 15. Rollbacks for Dialect-Specific SQL

Raw SQL usually requires the team to define rollbacks manually. Ask yourself:

- Can the operation be reversed without losing data?
- Can the previous view/function definition be restored?
- Does the command affect dependent objects or permissions?
- If the first statement succeeds and the second fails, what state remains?
- Does the DBMS roll back DDL inside the current transaction?
- Is manual cleanup or a forward fix needed?

Example modifying a view:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 050-replace-order-summary
      author: platform-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE VIEW app.order_summary AS
              SELECT status, COUNT(*) AS total
              FROM app.orders
              GROUP BY status;
      rollback:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE VIEW app.order_summary AS
              SELECT status, COUNT(*) AS total
              FROM app.orders
              GROUP BY status;
~~~

The rollback above only illustrates structure—it is **not a meaningful rollback** because it repeats the new definition. In practice, save/know the previous definition and place the old body inside the rollback, or design a forward-compatible migration. You cannot write a reliable rollback if the team does not know the prior state.

For data, rollback may need to restore prior values instead of deleting rows. For indexes/constraints, rollback can affect performance or integrity. For permissions, check whether privileges existed beforehand. Document rollback limitations in the release plan.

## 16. Preconditions for Dialect-Specific SQL Branches

Preconditions prevent dialect-specific SQL from running on the wrong DBMS or wrong object state.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 060-create-postgresql-extension
      author: platform-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - sqlCheck:
            expectedResult: "1"
            sql: |
              SELECT COUNT(*)
              FROM pg_database
              WHERE datname = current_database()
      changes:
        - sql:
            sql: CREATE EXTENSION IF NOT EXISTS pgcrypto;
~~~

This example only illustrates a DBMS condition and a query checking database context; access to pg_database metadata may be restricted and this check does not prove the user has privileges to install extensions. Extension operations typically require admin/owner privileges and may belong in a platform bootstrap step rather than application migrations.

A dbms precondition does not verify whether a database is dev or production. For high-risk SQL, verify host/database/schema/role at the pipeline layer and DBMS permissions. onFail: HALT and onError: HALT halt cleanly when conditions fail or error out; never use MARK_RAN to mask an unapplied mandatory branch.

## 17. Splitting SQL by DBMS While Preserving Business Equivalence

When two implementations exist, build a comparison table:

| Business Intent | PostgreSQL | MySQL | What to Verify |
|---|---|---|---|
| Create index | CREATE INDEX / CONCURRENTLY | CREATE INDEX, online options per version | Locks, duration, index state on failure |
| Create sequence | CREATE SEQUENCE or identity | Auto-increment commonly used in many cases | ID generation semantics and permissions |
| JSON | JSON/JSONB | JSON | Comparison, indexing, validation, representation |
| Function | SQL/PLpgSQL | Stored function with custom syntax | Language, delimiter, privileges, determinism |
| Grant schema permissions | GRANT on schema | Database/table permissions follow a different model | Access scope and owner |
| Upsert | ON CONFLICT | ON DUPLICATE KEY UPDATE | Unique conflicts, updated columns, affected rows |

This table is only a directional guide, not an exhaustive mapping. Each statement must be verified against the exact DBMS version and driver.

A key criterion is **business-level equivalence**. For example, two upsert branches must enforce identical rules on key collision: which columns update, which remain untouched, whether auditing is written, and how concurrency is handled.

If equivalence cannot be maintained, explicitly document that a DBMS has functional limitations or sits outside the support matrix rather than masking differences inside the changelog.

## 18. Managing Context, Label, and dbms Separately

These three concepts answer three distinct questions:

- **DBMS**: which database engine is the change for?
- **Context**: in which deployment context/purpose does the change apply?
- **Label**: which functional group or scope does the change belong to?

Examples:

- PostgreSQL-specific index: use dbms: postgresql.
- Dev-only demo data: use an explicitly selected context.
- Reporting migration group: can use label reporting.

Do not use context prod in place of a DBMS check, or use labels while assuming SQL is automatically compatible. A PostgreSQL changeset must never run on MySQL just because the pipeline passed a matching context.

When combining multiple filters, verify how Liquibase evaluates them in your version and run status/update-sql for each environment combination.

## 19. Inspecting Generated SQL on Every DBMS

Never run validate once and conclude the changelog supports multiple DBMSs. Execute checks against every database engine:

1. Pin the Liquibase and JDBC driver versions.
2. Use the exact changelog from the release artifact.
3. Connect to test databases for each DBMS.
4. Run validate to verify changelog structure and checksums.
5. Run status --verbose to confirm which changesets are selected.
6. Run update-sql to review the SQL Liquibase plans to generate.
7. Test update on a disposable database or clone.
8. Inspect schema, data, permissions, transactions, and execution time.
9. Test rollback or forward-fix procedures.
10. Document supported DBMS/versions and remaining exceptions.

Command example:

~~~bash
liquibase --defaults-file=liquibase-postgresql.properties validate
liquibase --defaults-file=liquibase-postgresql.properties status --verbose
liquibase --defaults-file=liquibase-postgresql.properties update-sql
~~~

For MySQL, use a dedicated connection configuration and repeat the steps. CLI syntax and passing multiple defaults files depend on version; the snippet above illustrates using per-DBMS configuration.

**validate does not prove dialect-specific SQL will execute**, and update-sql does not prove statements can acquire locks or finish within production time budgets. Only testing on real DBMS/versions yields execution proof.

## 20. Multi-DBMS Test Matrix

Maintain a minimum matrix aligned with product support commitments:

| Test Category | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle |
|---|---|---|---|---|
| Create table/column/PK/FK | Test | Test | Test | Test |
| Data types and defaults | Test | Test | Test | Test |
| Index and online/concurrent | Test separately | Test separately | Test separately | Test separately |
| Sequence/identity | Test | Test | Test | Test |
| View/function/procedure | Test syntax | Test syntax | Test syntax | Test PL/SQL |
| GRANT/REVOKE/owner | Test effective permissions | Test effective permissions | Test effective permissions | Test effective permissions |
| Transaction/DDL rollback | Test | Test | Test | Test |
| Re-runs and checksums | Test | Test | Test | Test |
| NULL/duplicates/constraints | Test | Test | Test | Test |

Not every product needs to support all four DBMSs. The matrix must reflect actual commitments, minimum versions, allowed change types, and permitted custom SQL.

Testcontainers or ephemeral databases can be used in CI when matching images/drivers exist. However, passing tests on H2 does not prove production compatibility with PostgreSQL/MySQL: H2 has its own semantics and syntax, even when running in a compatibility mode.

## 21. Diagnosing Common Change Type Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| createTable works on DBMS A but fails on B | Unsupported data type, identifier name, default, or attribute | Inspect generated SQL, verify type mapping and version |
| addForeignKeyConstraint rejected | Orphaned rows or differing constraint rules | Inspect data and migration ordering |
| Index created successfully but app is slow | Different index plan, stale statistics, or locking | Measure query plans and workload on real DBMS |
| SQL function split into multiple statements | Incorrect splitStatements/delimiter settings | Use sqlFile, set delimiter, or disable splitStatements |
| runInTransaction: false leaves partial objects | First statement succeeded, later statement failed | Inspect catalog and clean up/forward-fix before retry |
| Changeset runs on the wrong DBMS | Missing or wrong dbms condition | Check changeset attributes, preconditions, and status |
| SQL file not found | Path not packaged in artifact | Verify relative paths and artifact contents |
| Checksum mismatch in one environment | Different changelog/path/parameter or version | Compare Git, ID/author/FILENAME, and configuration |
| DDL partially committed on one DBMS | Transaction/implicit commit differences | Inspect actual state; never assume automatic rollback |
| Valid SQL rejected for permissions | Migration account is not owner or lacks grants | Check roles and privileges; avoid granting superuser arbitrarily |

When one branch fails, never edit an already-deployed changeset on another branch and reuse its ID. Create a new fix changeset and keep each database's history consistent.

## 22. Hands-On Scenario: One Feature, Two DBMSs

**Requirement:** table app.orders needs an index to support queries by created_at. The product supports PostgreSQL and MySQL. The team wants concurrent indexing on PostgreSQL to minimize write blocking; the MySQL branch uses DDL appropriate for its deployed version.

### Step 1. Shared Schema Portion

Use createTable or createIndex for baseline structures whose behavior satisfies requirements. If a standard index suffices for all DBMSs, there is no need to split SQL.

### Step 2. Identify Operational Requirements

If production PostgreSQL requires CREATE INDEX CONCURRENTLY, that is a distinct requirement: it cannot run in a standard transaction block, may require runInTransaction: false on the changeset, and must handle invalid indexes on failure.

For MySQL, verify version, storage engine, and online DDL capabilities. Never assume CREATE INDEX is always non-blocking.

### Step 3. Write DBMS Branches

Create two changesets with separate IDs, explicit dbms attributes, matching rollbacks, and comments explaining why. Do not copy one generic SQL statement and rely on each DBMS interpreting it differently.

### Step 4. Test Both

- Run validate/status/update-sql for PostgreSQL.
- Test update on a disposable PostgreSQL database.
- Repeat for MySQL.
- Verify index existence, column definitions, query plans, and duration.
- Intentionally fail the PostgreSQL branch in a test environment to observe invalid-index handling.
- Test rollback or cleanup per the runbook.

### Step 5. Publish Support Scope

Document tested DBMS/versions, any online-DDL limitations, expected duration, and recovery procedures. Never claim support for a DBMS simply because validate passed.

## 23. Checklist Before Choosing Dialect-Specific SQL

- [ ] Common change types were evaluated and do not fully meet requirements.
- [ ] Reason for custom SQL is documented in changeset comments/docs.
- [ ] Changeset is scoped with appropriate dbms attributes or preconditions.
- [ ] Each DBMS branch has a stable ID/author/path without sharing identities for different content.
- [ ] Data types, identifiers, schema/catalog, and defaults were verified.
- [ ] SQL was tested with the exact Liquibase, JDBC driver, and DBMS version.
- [ ] splitStatements, endDelimiter, relativeToChangelogFile, and runInTransaction match the content.
- [ ] Functions/procedures/triggers are not split incorrectly by delimiters.
- [ ] Rollback reflects prior state and does not assume automatic data recovery.
- [ ] Preconditions halt cleanly on wrong DBMS or missing required objects.
- [ ] No SQL/identifiers concatenated from untrusted input.
- [ ] SQL preview reviewed for every DBMS, not just one environment.
- [ ] Test matrix covers representative data plus permission/transaction checks.
- [ ] Behavior on partial DDL failure and cleanup/forward-fix procedure are defined.
- [ ] Artifact contains the master changelog and all referenced SQL files.
- [ ] Deployed changelogs remain immutable; later fixes use new changesets.

## 24. Conclusion

**Common change types** are the right choice for standard schema/data changes when Liquibase can express the intent and generate SQL meeting requirements across target DBMSs. **Dialect-specific SQL** is necessary when an engine has unique features, syntax, or behaviors that generic change types cannot accurately describe.

A solid multi-DBMS changelog keeps shared changes in one place, branches intentionally using dbms, manages SQL via sql/sqlFile/formatted SQL when needed, controls delimiters and transactions, and provides rollbacks or recovery procedures per branch. Never equate parsing/validation with safe execution: verify generated SQL, data, permissions, locking, and real behavior on every supported DBMS/version.

This approach fulfills the goal of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module: managing verifiable changelogs, changesets, preconditions, checksums, and deployment history; coordinating multiple environments and integrating with Spring Boot or CI/CD while preserving clarity, portability where appropriate, and precise control over dialect-specific SQL.
