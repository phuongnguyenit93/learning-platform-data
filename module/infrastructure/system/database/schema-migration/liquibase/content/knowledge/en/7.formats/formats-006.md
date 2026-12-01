# Distinguishing Plain SQL from Formatted SQL

In the **Formats** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, it is essential to distinguish between two ways of using SQL statements: writing **plain SQL** for direct execution by a database management system, and writing **Liquibase formatted SQL** for Liquibase to parse as a **structured changelog**. Both approaches execute real SQL to alter schemas or data, but they differ in how changesets are declared, how history is recorded, how scope is controlled, how checksums are computed, and how rollbacks are organized.

The goal of the module is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Therefore, choosing between plain SQL and formatted SQL must be driven by **the role of the file in the Liquibase workflow**, not merely by whether the file has a .sql extension.

## 1. What Is Plain SQL?

Plain SQL is a script written in syntax understood by a DBMS such as PostgreSQL, MySQL, SQL Server, or Oracle. A file may contain DDL, DML, or query statements:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);

CREATE UNIQUE INDEX ux_customer_email ON customer(email);

INSERT INTO customer (id, email)
VALUES (1, 'sample@example.test');
~~~

When you send these statements directly through a database SQL tool, the DBMS executes them based on privileges, transactions, order, and current database state. Plain SQL itself **does not declare** a Liquibase id and author; nor does the DBMS **automatically insert a row into the DATABASECHANGELOG table** simply because a file contains a CREATE TABLE statement.

If you re-run that SQL snippet on a database where the customer table already exists, CREATE TABLE can fail. If you run DML commands not designed to be safe on re-execution, running them repeatedly can create duplicate data or cause unintended changes. The operator must manually track whether the script has already run.

Plain SQL can be used in several ways: run manually via a SQL client, executed by a database driver, or **embedded by Liquibase into a changeset** via the sql or sqlFile change type. In the third case, Liquibase still records history, but the changeset identity lives in the **enclosing changelog**, rather than being inferred from the plain SQL file contents.

## 2. What Is Formatted SQL?

**Liquibase formatted SQL** is a SQL file containing special comment lines that Liquibase recognizes as changelog directives. The file still contains normal SQL statements, while the markers instruct Liquibase where each changeset begins, its id, author, execution attributes, and rollback.

Example:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-001-create-customer
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);
--rollback DROP TABLE customer;

--changeset team-db:20261119-002-unique-email
CREATE UNIQUE INDEX ux_customer_email ON customer(email);
--rollback DROP INDEX ux_customer_email;
~~~

How to read this file:

1. **--liquibase formatted sql** declares that this is a formatted SQL changelog.
2. **--changeset team-db:20261119-001-create-customer** starts the first changeset; the part before the colon is the author, and the part after is the id.
3. The CREATE TABLE statement is the SQL Liquibase executes when the changeset is selected.
4. **--rollback DROP TABLE customer;** describes the SQL to roll back the first changeset.
5. The next changeset marker opens a second changeset with an independent identifier and rollback.

The author:id syntax is easy to write backward. In the example above, **the author is team-db**, and **the id is 20261119-001-create-customer**. In YAML or XML, these two properties have separate key names; in formatted SQL, they are combined in one marker.

Lines starting with -- are comments in the SQL syntax of many DBMSs. When Liquibase parses the file in formatted SQL mode, certain comments act as deployment directives. If you pass the same file directly into a regular SQL client, the markers are treated simply as comments while CREATE TABLE and CREATE INDEX are sent straight to the database. In that scenario, the changes **are not recorded as changesets in DATABASECHANGELOG** under the Liquibase workflow.

## 3. Comparison by File Role

| Criterion | Plain SQL Executed Directly | Liquibase Formatted SQL |
|---|---|---|
| Syntax reader | DBMS/SQL client | Liquibase parses markers, then sends SQL to the DBMS |
| Mandatory Liquibase markers | None | Formatted SQL header and changeset markers |
| id, author | None by default | Declared via --changeset author:id |
| History identity | Managed outside Liquibase if at all | Liquibase uses ID + AUTHOR + FILENAME |
| Re-execution | Depends on caller or SQL logic | Liquibase checks history and changeset attributes |
| Liquibase checksum | None when run directly via SQL client | Managed per recorded changeset |
| Liquibase rollback | Must build a manual procedure | Can be declared via --rollback |
| Context, label, dbms | Meaningless to a plain DBMS | Can be declared via changeset attributes |
| Changelog integration | Must be wrapped in a change or separate mechanism | Can be loaded by Liquibase as a changelog |
| DBMS-specific SQL support | Yes | Yes; still requires targeting the right DBMS |

There is a crucial third case: **plain SQL invoked by Liquibase via sqlFile**. In that case, Liquibase still records history and verifies checksums **for the enclosing changeset**, even though the SQL file lacks a formatted SQL header. Thus, the statement "plain SQL is not managed by Liquibase" is only true when the file is executed **outside** a Liquibase changeset.

## 4. Three Ways to Use SQL in Liquibase

### Approach A: Writing the sql Change Type Directly in a YAML Changelog

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - sql:
            sql: |
              CREATE TABLE customer (
                  id BIGINT PRIMARY KEY,
                  email VARCHAR(320) NOT NULL
              );
      rollback:
        - sql:
            sql: DROP TABLE customer;
~~~

**id and author reside in the YAML**. The SQL content inside the sql block is the operation managed by that changeset. This approach fits relatively short SQL snippets when the team wants metadata and rollback side by side in a structured changelog.

### Approach B: Writing Plain SQL in an External File and Calling It via sqlFile

Plain SQL file, e.g., sql/create_customer.sql:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);
~~~

YAML changelog referencing that file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - sqlFile:
            path: sql/create_customer.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
      rollback:
        - sqlFile:
            path: sql/drop_customer.sql
            relativeToChangelogFile: true
~~~

The sql/drop_customer.sql file is prepared separately with the corresponding rollback SQL:

~~~sql
DROP TABLE customer;
~~~

This is still one changeset, even though the change content lives in another file. There is **no need** to add --liquibase formatted sql or --changeset inside sql/create_customer.sql. Liquibase loads it as **the content of the sqlFile change**, while the changeset's history key comes from the id, author, and filename of the YAML changelog.

In this example, relativeToChangelogFile: true resolves relative paths from the directory containing the changelog that declares sqlFile. Never infer paths from whichever folder happens to be open in your editor; verify how Liquibase resolves paths in the runtime environment.

### Approach C: Using a Formatted SQL File Directly as a Changelog

Changelog file, e.g., db/changelog/changes/20261119-customer.sql:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-001-create-customer
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);
--rollback DROP TABLE customer;
~~~

Liquibase can load the formatted SQL file directly as the entry changelog, or include it from a root changelog using the include mechanism supported by your Liquibase version.

Example running it directly as the root changelog:

~~~bash
liquibase --changelog-file=db/changelog/changes/20261119-customer.sql validate
liquibase --changelog-file=db/changelog/changes/20261119-customer.sql status --verbose
liquibase --changelog-file=db/changelog/changes/20261119-customer.sql update-sql
~~~

In this approach, Liquibase reads the markers to construct changesets. Never pass a formatted SQL file into sqlFile expecting Liquibase to parse its markers as a changelog: sqlFile executes **the SQL content** of the enclosing changeset.

## 5. Marker Ordering and Scope of a Changeset

In formatted SQL, changeset markers split SQL blocks into independent history-tracked units:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-001-create-department
CREATE TABLE department (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
--rollback DROP TABLE department;

--changeset team-db:20261119-002-add-department-code
ALTER TABLE department ADD COLUMN code VARCHAR(20);
--rollback ALTER TABLE department DROP COLUMN code;
~~~

The first and second changesets receive two separate history rows when executed/recorded. If the first changeset has already run and the second has not, Liquibase can select only the second changeset on the next update.

Common marker placement errors:

- Missing file header: Liquibase may not recognize the file as a formatted SQL changelog.
- Missing --changeset marker: SQL is not attached to a valid changeset in the expected format.
- Writing --changeset id:author instead of author:id: history is recorded with swapped identity fields.
- Placing SQL belonging to changeset A after marker B: the statement gets assigned to changeset B.
- Placing A's rollback after marker B: the rollback may be interpreted as B's rollback.
- Repeating id and author within the same file: causes an identifier collision.

A changeset can contain multiple SQL statements, but grouping or splitting should be guided by independence, rollback safety, and DBMS transaction behavior. Never dump an entire release's migrations into one giant changeset just because the format allows it.

## 6. How Liquibase Identifies Formatted SQL Changesets

Liquibase uses the triplet **ID + AUTHOR + FILENAME** to distinguish recorded changesets from pending ones. In formatted SQL, ID and AUTHOR come from the --changeset marker; FILENAME is the changelog path recorded by Liquibase, which can be influenced by logicalFilePath when configured and supported in the applicable scope.

Example of two files with the same marker:

~~~text
db/changelog/customer.sql  -> author=team-db, id=001
db/changelog/order.sql     -> author=team-db, id=001
~~~

These can be two distinct identifiers because FILENAME differs. However, using meaningful, module-wide unique IDs makes logs easier to read and reduces mistakes during refactoring.

**Never alter the id, author, or identifying path of a deployed changeset** without a verified migration procedure. Renaming or moving a formatted SQL file can make Liquibase treat an old changeset as new, leading to unintended re-execution of CREATE TABLE/ALTER TABLE.

DATABASECHANGELOG stores executed/recorded history; a SQL client does not update it automatically when SQL is run outside Liquibase. Inspect history with:

~~~sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

MD5SUM detects changes in changeset content. Editing the SQL of an already-deployed changeset causes Liquibase to report a checksum error. The default rule is to **keep old changesets immutable and create a new changeset** for adjustments; never clear history or bypass checksums just to force update through.

## 7. Additional Attributes in the Changeset Marker

Formatted SQL allows declaring multiple attributes directly on the changeset marker. Example:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-003-add-customer-note contextFilter:dev labels:demo dbms:postgresql
ALTER TABLE customer ADD COLUMN note VARCHAR(200);
--rollback ALTER TABLE customer DROP COLUMN note;
~~~

Meaning:

- **contextFilter:dev** selects the changeset when the context filter matches.
- **labels:demo** allows selection by the deployment command's label filter.
- **dbms:postgresql** indicates the SQL targets PostgreSQL.
- **--rollback** provides SQL to restore prior state during a controlled rollback.

Additional attributes belong to the **changeset**, not to the SQL syntax understood by the DBMS itself. Context or label filters do not replace database privileges; the account running the job must still be restricted with appropriate credentials and deployment permissions.

Other notable attributes include runInTransaction, runOnChange, runAlways, splitStatements, endDelimiter, and stripComments. Not every attribute suits every statement. Consult documentation for your Liquibase version and DBMS when applying them.

## 8. Statement Splitting, Delimiters, and Complex SQL

A plain SQL file may contain multiple statements separated by semicolons. However, procedures, functions, triggers, or PL/SQL blocks can contain semicolons **inside a single logical statement**. If Liquibase splits them incorrectly, the DBMS receives incomplete SQL fragments.

For both sqlFile and formatted SQL, understand three options:

| Option | Meaning | When to Pay Attention |
|---|---|---|
| splitStatements | Whether to split content into multiple statements before sending | File contains multiple statements, or special SQL blocks that must not be split arbitrarily |
| endDelimiter | Separator/terminator used by Liquibase when splitting statements | DBMS uses procedures, triggers, or custom delimiters |
| stripComments | Whether to strip SQL comments before execution | File contains comments important to the DBMS or required to be preserved |

Illustrative example with custom marker attributes:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-004-multi-statement splitStatements:true endDelimiter:;
UPDATE customer SET note = 'verified' WHERE id = 1;
UPDATE customer SET note = 'reviewed' WHERE id = 2;
--rollback UPDATE customer SET note = NULL WHERE id IN (1, 2);
~~~

This is a simple example using semicolons. For stored procedures or SQL with special delimiter syntax, verify how Liquibase and the JDBC executor/driver handle statement blocks; never copy endDelimiter or splitStatements blindly from one DBMS to another.

Depending on usage, Liquibase may split statements by semicolons or tokens like GO, and change-level or changeset-level options adjust that behavior. Some native SQL executors have their own splitting rules. The fact that SQL runs inside a SQL client **does not guarantee** Liquibase splits statements identically.

When using sqlFile, set splitStatements and related options on the **sqlFile change** in the changelog for clarity; when using formatted SQL, place supported attributes on the changeset marker per your format and version syntax.

## 9. Rollback: Differences Between Plain SQL and Formatted SQL

The DBMS has no concept of Liquibase rollback markers. When an operator runs plain SQL directly, reversing changes requires manually executing compensating SQL, restoring from backup, or applying a forward-fix plan.

In formatted SQL, rollback can be declared alongside the changeset:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-005-add-status
ALTER TABLE customer ADD COLUMN status VARCHAR(20);
--rollback ALTER TABLE customer DROP COLUMN status;
~~~

The --rollback line is a directive for Liquibase. During a normal update, rollback SQL is not executed; it is used when running an appropriate rollback command.

For plain SQL invoked via sqlFile, rollback is defined on the enclosing changeset, such as with another sqlFile as shown in section 4. If rollback is omitted, it may need to be written manually; never assume Liquibase auto-generates rollbacks for arbitrary SQL changes.

**Technical rollback does not guarantee safe data recovery.** DROP TABLE, DROP COLUMN, or DELETE can erase data generated after the migration ran. Test rollbacks on representative data, and consider foreign key dependencies, application compatibility, and backup restore procedures. For complex data changes, a forward fix is often more practical than automated rollback.

When designing a changeset with multiple statements, evaluate actual DBMS transaction support. Although runInTransaction is enabled by default in most cases, not all DDL supports transactions equally; a mid-execution error can leave partial changes depending on the platform.

## 10. Preconditions: Guarding Execution

Formatted SQL supports certain preconditions via comment directives; check supported precondition types and syntax against your Liquibase version. A common SQL check example:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-006-add-note
--preconditions onFail:HALT
--precondition-sql-check expectedResult:1 SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'customer';
ALTER TABLE customer ADD COLUMN note VARCHAR(200);
--rollback ALTER TABLE customer DROP COLUMN note;
~~~

This example queries information_schema to verify a condition; SQL syntax, schemas, and case sensitivity depend on the DBMS. In real environments, qualify the condition precisely for the target deployment schema.

With onFail:HALT, if the condition is not met, Liquibase halts instead of risking an ALTER TABLE. Other options like WARN, CONTINUE, or MARK_RAN behave differently and must be weighed carefully; in particular, MARK_RAN can record a changeset as executed without running the SQL.

Do not rely solely on preconditions to make every migration idempotent. Account for schema state, data, filters, history, and changeset ordering. When complex preconditions are needed or unsupported by formatted SQL in your version, move the metadata into a YAML/XML changelog and reference the SQL via sqlFile.

## 11. Integrating into the Root Changelog and Directory Structure

A project can be structured as follows:

~~~text
db/
  changelog/
    db.changelog-master.yaml
    changes/
      20261119-customer.sql       # formatted SQL changelog
      20261120-order.sql          # formatted SQL changelog
  sql/
    create-legacy-index.sql       # plain SQL for sqlFile change
~~~

The root changelog can include the child changelogs:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/20261119-customer.sql
      relativeToChangelogFile: true
  - include:
      file: changes/20261120-order.sql
      relativeToChangelogFile: true
~~~

Formatted SQL files are loaded as **child changelogs**; plain SQL files should be invoked via an appropriate **sqlFile change**. For SQL format includes, exact support depends on the Liquibase version; verify with validate in your target CLI or application runtime.

When using includeAll, understand file loading and sorting rules before deploying. Execution order is determined by changelog structure, **not** by timestamp-looking IDs you invent. Avoid altering the order or paths of already-deployed changelogs without evaluating history impact.

## 12. Integrating with Spring Boot and CI/CD

In Spring Boot, configure the root changelog as follows:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When the application starts, Liquibase reads the root changelog, loads included files, and checks changesets against DATABASECHANGELOG in the target database. Liquibase can process formatted SQL once the file is properly loaded as a changelog. If using sqlFile, id and author still live in the enclosing YAML/XML changelog.

With the Liquibase CLI or CI/CD, the baseline verification workflow is:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

Only after reviewing the planned SQL and verifying connection details, target schema, and changeset scope should the pipeline run:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

After update, verify history, DATABASECHANGELOG, and actual schema state. The same formatted SQL file may have already run in development while remaining pending in staging/production because each database has its own history. Never edit marker id/author values to "tag an environment"; manage environment differences via connection config, contexts, labels, and reviewed changeset selection.

In pipelines, promote one validated changelog/artifact across environments; avoid editing old SQL between staging and production. Plain SQL executed outside Liquibase will not be recorded in the history table automatically, which can lead to drift between the schema and DATABASECHANGELOG.

## 13. Format Selection Scenarios

### Scenario A: An Existing SQL Migration Already in the Repository

You are handed legacy_update.sql containing multiple complex SQL statements. If you want Liquibase management while keeping plain SQL intact so SQL clients or other tools can still read it, consider a **sqlFile change inside YAML/XML**. Identifiers, preconditions, rollbacks, and other attributes are managed in the enclosing changelog.

### Scenario B: Team Writes Primarily SQL but Wants History Managed by Liquibase

If the team is comfortable reviewing raw SQL and each change needs explicit markers, **formatted SQL** is a natural fit. One file can contain multiple changesets, each with its own id, author, rollback, and metadata. Carefully review markers and statement-splitting rules.

### Scenario C: Migration Needs Abstract Change Types or Rich Metadata

When you want createTable, addColumn, loadData, diverse preconditions, or multi-DBMS portability, a **YAML/XML/JSON** changelog is usually easier to express and better supported by IDEs and tooling. Combine with sql or sqlFile changes for specialized SQL segments when needed.

### Scenario D: One-Off Script Run by a DBA Tool Outside Liquibase

A manually run plain SQL script may fit an isolated operational task under a separate workflow. However, if the schema change belongs to the application lifecycle, plan to bring it into migration history so other environments can deploy consistently and verifiably. Never manually insert rows into DATABASECHANGELOG without reconciling the actual schema and designing a proper baseline.

No file format automatically guarantees data safety. Formats express changes and manage history; SQL review, testing on representative data, transaction management, and access control remain mandatory.

## 14. Common Troubleshooting

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Liquibase does not recognize SQL file as a changelog | Missing or malformed formatted SQL header; file called as sqlFile | Verify the file's role and first-line marker |
| Only one changeset appears despite multiple statements | SQL invoked via one sqlFile change or missing --changeset markers | Distinguish sqlFile from formatted SQL; split changesets if needed |
| Changeset has swapped author/id | author:id written in reverse order | Fix before release; if already run, handle history with verified procedure |
| Old changeset gets re-selected | Changed id, author, or FILENAME | Check DATABASECHANGELOG and logicalFilePath |
| Checksum error after editing script | Content of an executed changeset was altered | Preserve history; create a new changeset for adjustments |
| SQL runs in SQL client but throws syntax error in Liquibase | Liquibase split statements wrongly or lacked proper delimiter | Check splitStatements, endDelimiter, DBMS/driver, and generated SQL |
| Rollback does not work | Missing rollback declaration or invalid rollback SQL | Write and test rollback in a test environment |
| Changeset does not run in production | Context, label, dbms, precondition, or already recorded in history | Check filters and DATABASECHANGELOG on the exact database |
| Running SQL directly leaves Liquibase showing pending | SQL client does not update Liquibase history | Compare schema with changelog; use a verified sync/baseline procedure |

When errors occur, distinguish among **changelog parsing errors**, **identity and state errors**, **SQL statement-splitting errors**, **privilege or DBMS errors**, and **existing data conflicts**. Never solve everything by clearing checksums or manually editing DATABASECHANGELOG.

## 15. Verified Hands-on Exercise

**Scenario:** Add a loyalty_level column to the customer table on a test database. The objective is to try two ways of expressing the same change, see where id/author live, and demonstrate the difference in history.

### Part A: Plain SQL + sqlFile

File sql/add_loyalty_level.sql:

~~~sql
ALTER TABLE customer ADD COLUMN loyalty_level VARCHAR(20);
~~~

YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-101-add-loyalty-level"
      author: "team-db"
      changes:
        - sqlFile:
            path: sql/add_loyalty_level.sql
            relativeToChangelogFile: true
      rollback:
        - sql:
            sql: ALTER TABLE customer DROP COLUMN loyalty_level;
~~~

Observation: The SQL file contains no markers; id and author are supplied by the YAML.

### Part B: Formatted SQL

On a **separate** test database, or after reverting the schema back to the pre-change state, use the following changelog:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-101-add-loyalty-level
ALTER TABLE customer ADD COLUMN loyalty_level VARCHAR(20);
--rollback ALTER TABLE customer DROP COLUMN loyalty_level;
~~~

Observation: id and author are supplied directly inside the SQL file in the changeset marker. Do not run Part B on the same database where Part A already ran without resetting state; both examples try to create the exact same column.

### Verification Steps

1. Prepare two test databases with identical initial schemas where the customer table exists without the loyalty_level column.
2. Verify paths and select the changelog for each exercise.
3. Run validate and status --verbose; confirm the changeset is pending on each database.
4. Run update-sql and compare the generated ALTER TABLE statements.
5. Run update on each database separately and confirm the column exists.
6. Query DATABASECHANGELOG. In Part A, FILENAME points to the YAML changelog; in Part B, FILENAME points to the formatted SQL changelog. ID and AUTHOR are recorded from their respective declaration sites.
7. Re-run status to confirm normal changesets are no longer pending.
8. Inspect rollback-sql or practice rollback on a test database using the appropriate Liquibase command for your version; evaluate the impact of dropping the column.
9. **Only in a learning environment**, try editing an already-executed changeset, run validate/status per your version's checksum checks to observe the error, and then revert. Never test history tampering on shared databases.

### Self-Check Questions

- If a SQL file only contains CREATE TABLE and has no markers, can it be used in Liquibase? **Yes**, through a sqlFile or sql change inside a changeset identified in an enclosing changelog.
- If a file contains --liquibase formatted sql but is executed via psql or a standard SQL client, does Liquibase update DATABASECHANGELOG? **No**, because the markers are just comments to a SQL client; that execution bypasses Liquibase.
- Can two --changeset markers be placed in one formatted SQL file? **Yes**, they become two changesets with distinct id/author values, managed independently by Liquibase.
- What is the risk of changing the file path of a deployed formatted SQL file? **The ID + AUTHOR + FILENAME key changes**, causing Liquibase to potentially treat the old changeset as a new one.
- Does using --rollback guarantee zero data loss? **No**; rollback SQL must be designed and tested against real schemas and data.

## 16. Pre-Selection and Pre-Execution Checklist

- [ ] Determined whether the SQL file serves as **plain SQL inside sqlFile** or a **formatted SQL changelog**.
- [ ] If formatted SQL, header and --changeset author:id markers follow exact syntax.
- [ ] id, author, and FILENAME are stable and do not collide with deployed history.
- [ ] If using sqlFile, path and relativeToChangelogFile are accurately verified.
- [ ] Statement splitting, delimiter, and comment handling are verified for the target DBMS.
- [ ] Contexts, labels, dbms, preconditions, and re-run attributes have been reviewed where needed.
- [ ] A rollback or forward-fix plan exists and data loss risk has been evaluated.
- [ ] Executed changeset contents are not edited merely for cosmetic formatting or format conversion.
- [ ] validate, status --verbose, and update-sql review have all been performed.
- [ ] Target database/schema and migration account privileges are verified.
- [ ] Post-update, DATABASECHANGELOG and actual schema/data state have been verified.
- [ ] The same artifact/changelog is promoted across environments, with differences managed via configuration.

The core distinction lies in **who manages changeset boundaries and history**. Plain SQL is commands for the DBMS; formatted SQL is a changelog that Liquibase parses to manage those commands changeset by changeset. Plain SQL can still participate fully in the migration workflow when declared inside a Liquibase sqlFile change. Understanding all three patterns helps teams pick a maintainable format, keep checksums and rollbacks in the right place, and run verifiable deployments across Spring Boot, CI/CD, and multiple target databases.
