# Handling Comments, Semicolons, and Multi-Statement SQL Blocks in Liquibase

A seemingly simple migration can fail immediately when Liquibase splits SQL into statements to send to JDBC: a **;** inside a function body is treated as a statement terminator, the keyword **GO** is passed verbatim to the database, or a comment containing an important directive gets stripped unintentionally. With multi-statement SQL, just one wrong split boundary can cause the entire changeset to fail or apply partially.

This lesson belongs to the **SQL and Objects** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's objective is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The content focuses on three tightly coupled topics: **SQL comments**, **statement delimiters**, and **multi-statement SQL blocks**. Examples are presented so learners understand how Liquibase parses and executes SQL; final SQL must be verified on the exact Liquibase version, JDBC driver, and DBMS in use.

**After this lesson, you will be able to:**

1. Distinguish SQL comments from comments serving as Liquibase directives.
2. Explain the effects of the **splitStatements**, **endDelimiter**, and **stripComments** attributes.
3. Write multi-statement SQL using the **sql** change type, **sqlFile**, or **formatted SQL**.
4. Handle semicolons in PostgreSQL functions, Oracle PL/SQL blocks, **GO** in SQL Server, and MySQL scripts.
5. Design changesets with clear boundaries, appropriate rollbacks, and partial-execution risk control.
6. Verify **validate**, **status**, **update-sql**, and executed SQL on a test database prior to deployment.

## 1. Parsing layers to distinguish

In a Liquibase pipeline, multiple processing layers are typically involved:

- **Changelog parser:** reads YAML/XML/JSON/formatted SQL and identifies changesets, attributes, SQL, or SQL file paths.
- **Liquibase SQL analyzer:** may split a SQL string into multiple statements, recognize delimiters, and strip comments depending on configuration.
- **SQL generator or executor:** prepares SQL statements or runs the provided SQL through the corresponding mechanism.
- **JDBC driver or native tool:** receives SQL and sends execution requests to the DBMS.
- **Database:** parses syntax, checks privileges, manages transactions, and applies schema/data changes.

Conceptual diagram:

~~~mermaid
flowchart TD
    A[Liquibase Changelog] --> B[Identify changesets]
    B --> C[Read SQL from sql / sqlFile / formatted SQL]
    C --> D[splitStatements, endDelimiter, stripComments]
    D --> E[Executor or JDBC driver]
    E --> F[DBMS parses and executes]
    F --> G[Verify results and record DATABASECHANGELOG]
~~~

**The boundaries between layers are the source of many bugs.** A statement that runs in psql, SQL*Plus, mysql CLI, or sqlcmd does not necessarily run verbatim over JDBC: those terminal tools may handle directives like **GO**, **DELIMITER**, or slash **/** themselves, whereas the DBMS does not necessarily understand them as ordinary SQL.

One change in Liquibase can contain multiple statements while still belonging to **one changeset**. Never confuse SQL statement boundaries with changeset boundaries in deployment history.

## 2. Three forms of writing SQL in Liquibase

| Form | Where is SQL placed? | Changeset boundary | Suitable scenario |
|---|---|---|---|
| **sql** | Directly in YAML/XML/JSON changelog | Enclosing changeSet | Short SQL or SQL blocks with explicit config |
| **sqlFile** | SQL file referenced by changeSet | Enclosing changeSet; SQL file does not split changesets itself | Longer SQL scripts where separate files are desired |
| **formatted SQL changelog** | SQL file with header and Liquibase directives | **--changeset author:id** marker | Teams wanting to manage migrations directly in SQL |

For example, all three approaches can create an index, but **how changesets are defined** differs.

If using **sqlFile** with plain SQL, multiple statements in the file are still generally managed under the same parent changelog changeset from Liquibase's perspective. Conversely, a formatted SQL file can contain multiple independent changesets with separate IDs and histories.

Choose the form based on review needs, rollback needs, dialect control, and statement count; do not choose it solely to reduce file count.

## 3. Comment syntax in SQL

Two common comment styles:

~~~sql
-- Single-line comment

/* Multi-line
   comment */
~~~

Some DBMSs also support dialect-specific syntax, such as **#** in MySQL. Do not assume every comment style is supported identically by Liquibase's SQL parser and every DBMS.

Example:

~~~sql
-- Table for storing payment history
CREATE TABLE payment_audit (
    id BIGINT PRIMARY KEY,
    payment_id BIGINT NOT NULL
);

/*
  Index to support filtering by payment_id.
  The ; in the comment is just text.
*/
CREATE INDEX idx_payment_audit_payment
ON payment_audit (payment_id);
~~~

When running SQL:

- Comments are normally not data-modifying commands.
- Comments may be retained or stripped by Liquibase depending on **stripComments**.
- A **;** inside a comment should not be treated as a SQL statement boundary.
- Comments may contain symbols or keywords matching a delimiter; test the parser if syntax is complex.

### 3.1. Comments inside string literals are not SQL comments

Example:

~~~sql
INSERT INTO migration_note (id, note_text)
VALUES (100, 'This string contains -- and /* */ and ;');
~~~

The **--**, **/* */**, and **;** tokens inside a validly quoted string are **data**, not comments or statement terminators. However, string literal syntax varies by DBMS; a SQL splitter not configured properly for dialect-specific syntax may misidentify them.

Example with single quotes in PostgreSQL and many DBMSs:

~~~sql
INSERT INTO migration_note (id, note_text)
VALUES (101, 'O''Reilly''s note; not a second SQL statement');
~~~

Two consecutive single quotes represent one single quote inside a string literal. To avoid parser bugs, always inspect **update-sql** and test on the target DBMS when complex strings are involved.

### 3.2. Special comments can affect syntax

Not all comments are written purely as human explanation. For example, Oracle **optimizer hints** often take the form **/*+ ... */** and are processed specially by the DBMS.

~~~sql
SELECT /*+ FULL(c) */ c.id
FROM customer c;
~~~

If **stripComments:true** is enabled, comments/hints may be stripped when Liquibase prepares the statement. When using hints, tool-directive comments, or vendor-specific syntax, do not turn on stripComments mechanically.

## 4. Regular comments and Liquibase directives are two different things

Formatted SQL uses **specially structured SQL comments** to mark changeset metadata.

~~~sql
--liquibase formatted sql

--changeset orders-team:20261119-001
--comment: Add audit table for order changes
CREATE TABLE order_audit (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
);

--rollback DROP TABLE order_audit;
~~~

Lines carry distinct meanings:

| Line | How does Liquibase interpret it? |
|---|---|
| **--liquibase formatted sql** | Header identifying a formatted SQL changelog |
| **--changeset orders-team:20261119-001** | Starts a changeset with author and id |
| **--comment:** | Metadata describing the changeset |
| **--rollback** | Declares rollback SQL |
| **-- ordinary text** | Regular SQL comment |

**Important rule:** Formatted SQL markers are recognized by the changelog parser **before the main SQL is executed**. Therefore, do not assume **stripComments:true** turns all changelog directives into deleted data; those are two separate processing stages.

Conversely, do not place **--changeset** markers inside a plain SQL file referenced via **sqlFile** and expect Liquibase to automatically create new changesets. If you want changeset boundaries inside the SQL file itself, use a **formatted SQL changelog** properly.

### 4.1. The header must be recognized accurately

With formatted SQL, place the header on the **first line**:

~~~sql
--liquibase formatted sql
~~~

Avoid adding other comment lines, unwanted byte order marks, or arbitrary content before the header without verifying your Liquibase version's reader. Save the file in UTF-8 and verify the parser reads the markers properly before running update.

### 4.2. Do not casually treat comments as directives

Example:

~~~sql
-- This is the second change but has no changeset marker
CREATE INDEX idx_order_audit_order_id
ON order_audit (order_id);
~~~

This may still just be SQL belonging to the current changeset. To give the index an independent ID, declare a new marker:

~~~sql
--changeset orders-team:20261119-002
CREATE INDEX idx_order_audit_order_id
ON order_audit (order_id);
~~~

Changeset boundaries should clearly show which change is recorded separately in DATABASECHANGELOG and has its own rollback.

## 5. Semicolons as statement terminators

In ordinary SQL, **;** terminates statements:

~~~sql
CREATE TABLE migration_example (
    id BIGINT PRIMARY KEY,
    description VARCHAR(100)
);

CREATE INDEX idx_migration_example_description
ON migration_example (description);
~~~

These are **two SQL statements**, yet they can live in **one changeset**. When Liquibase enables statement splitting, it can send two separate SQL statements to the executor.

**A semicolon is not a changeset boundary.** If both statements are in one changeset, Liquibase normally records **one history row**, not two.

### 5.1. How the parser recognizes delimiters

Liquibase supports splitting statements by recognized delimiters, commonly including **;** and in many cases **GO** on its own line. Delimiter detection, end-of-line checks, comments, and SQL dialect handling may vary by version and executor.

Do not formulate a blanket rule that "Liquibase always splits at every ;" in every situation: semicolons can appear in strings, function blocks, comments, or DBMS-specific syntax.

### 5.2. Common mistake when misusing semicolons

Suppose a script contains:

~~~sql
CREATE TABLE sample_a (id BIGINT PRIMARY KEY);
CREATE TABLE sample_b (id BIGINT PRIMARY KEY);
~~~

If executed with **splitStatements:false**, the entire snippet may be sent to the driver as one block. Some drivers or DBMSs accept multiple statements in a single submission, while many reject it or require special configuration modes.

Thus, **splitStatements:false does not mean "run multiple SQL statements more safely"**. It is primarily useful when a block must be sent **intact as a single SQL unit**, such as a function/procedure definition containing internal semicolons.

## 6. The splitStatements attribute

**splitStatements** determines whether Liquibase splits a SQL snippet into independent statements before sending them to the executor.

| Value | Meaning | When to consider |
|---|---|---|
| **true** | Liquibase actively splits by configured/recognized delimiter | Scripts with multiple independent DDL/DML commands |
| **false** | Liquibase does not split the SQL string into multiple statements | Functions/procedures, complex SQL blocks needing to stay intact |

Different versions and changelog formats have different defaults. For migrations with complex delimiters, **declare it explicitly** rather than relying on defaults.

YAML example splitting two independent commands:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-audit"
      author: "db-team"
      changes:
        - sql:
            splitStatements: true
            stripComments: false
            endDelimiter: ";"
            sql: |
              CREATE TABLE audit_log (
                  id BIGINT PRIMARY KEY,
                  actor_id BIGINT NOT NULL
              );
              CREATE INDEX idx_audit_log_actor
              ON audit_log (actor_id);
      rollback:
        - sql:
            splitStatements: true
            endDelimiter: ";"
            sql: |
              DROP INDEX idx_audit_log_actor;
              DROP TABLE audit_log;
~~~

The example illustrates a rollback concept **on a DBMS accepting the DROP INDEX syntax above** (such as PostgreSQL). On DBMSs requiring the table name in DROP INDEX or different syntax, adjust and verify the SQL.

### 6.1. splitStatements:false does not replace transactions

Keeping a SQL block intact before sending it to the driver does not automatically turn multiple statements into an atomic transaction. How the DBMS handles commits, rollbacks, and DDL determines the outcome.

If one SQL statement succeeds and the next fails, the database can end up **partially modified**, especially on DBMSs with auto-committing DDL or changesets running without transactions. Evaluate **runInTransaction** and DBMS behavior separately.

### 6.2. Where does this setting belong?

In **sql** and **sqlFile**, the attribute usually sits on the change type. In **formatted SQL**, the attribute can be placed on the changeset marker, for example:

~~~sql
--changeset db-team:20261119-002 splitStatements:true
~~~

Still, changing how the parser splits SQL after a changeset has been deployed can alter the recorded migration definition. Do not arbitrarily edit old changesets in production just to fix a statement-splitting bug.

## 7. The endDelimiter attribute

**endDelimiter** specifies the string marking statement termination in Liquibase's SQL processing. The common default is **;**, though scripts with nested blocks or client-specific syntax may require another delimiter.

Explicit example:

~~~yaml
- sql:
    splitStatements: true
    endDelimiter: ";"
    sql: |
      INSERT INTO audit_log (id, actor_id) VALUES (1, 100);
      INSERT INTO audit_log (id, actor_id) VALUES (2, 200);
~~~

This illustrates a **sql** change snippet, which must be placed inside the **changes** section of a valid changeset.

Do not pick a delimiter merely because it is rare. Determine:

1. Does the delimiter appear inside string literals or comments?
2. Is it a mark used **in actual SQL** or only a client-tool command?
3. Does Liquibase strip the delimiter before sending to JDBC?
4. Do your changelog format and Liquibase version recognize the delimiter as expected?
5. Does rollback SQL need its own delimiter?

### 7.1. endDelimiter does not convert full DBMS syntax

Choosing **endDelimiter:GO** does not turn PostgreSQL syntax into SQL Server. It only adjusts how Liquibase identifies statement boundaries. Table names, data types, function bodies, and transactions must still be valid for the target DBMS.

### 7.2. Avoid delimiters that collide with content

If a script contains many **/** or **$$** symbols, using that exact symbol as a delimiter can create unintended boundaries. With PostgreSQL dollar-quoted functions, it is usually easier to control by keeping **the entire CREATE FUNCTION** in a non-split changeset rather than choosing **$$** as endDelimiter.

## 8. The stripComments attribute

**stripComments** indicates whether Liquibase removes SQL comments before sending statements to the database.

Example:

~~~yaml
- sql:
    splitStatements: true
    stripComments: true
    sql: |
      -- This index supports order lookups
      CREATE INDEX idx_orders_created_at
      ON orders (created_at);
~~~

With **stripComments:true**, explanatory comments may be removed from the outgoing SQL. With **false**, comments can be preserved in the corresponding SQL statement.

**Do not confuse stripComments with removing changeset directives** in formatted SQL. Liquibase directives belong to the changelog parser layer, whereas stripComments affects executable SQL per the change type/parser implementation.

### 8.1. Why not always enable stripComments:true?

Some comments carry information needed by the DBMS or executor:

- Oracle optimizer hints formatted as **/*+ ... */**.
- Comments carrying meaning for specific tools or analyzers.
- Certain annotations in complex scripts tied to syntax or delimiter placement.

Example:

~~~sql
SELECT /*+ INDEX(o idx_orders_created_at) */ o.id
FROM orders o
WHERE o.created_at >= CURRENT_DATE;
~~~

If Liquibase strips the hint, the SQL may still run while the query plan changes. Distinguish human-readable comments from comments interpreted by the DBMS.

### 8.2. stripComments is not a fix for invalid SQL

If a script contains **GO** or **DELIMITER** client-tool directives, enabling stripComments will not solve the issue because those keywords are not SQL comments. Properly identify the delimiter's role and configure/refactor the script for Liquibase.

## 9. Multi-statement SQL changes with sql in YAML

The **sql** change embeds SQL directly inside the changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-order-status"
      author: "orders-team"
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: orders
      changes:
        - sql:
            splitStatements: true
            stripComments: false
            endDelimiter: ";"
            sql: |
              -- Record new metadata before running data transition steps
              ALTER TABLE public.orders
              ADD COLUMN lifecycle_status VARCHAR(24);

              UPDATE public.orders
              SET lifecycle_status = 'NEW'
              WHERE lifecycle_status IS NULL;
      rollback:
        - sql:
            splitStatements: true
            endDelimiter: ";"
            sql: |
              ALTER TABLE public.orders
              DROP COLUMN lifecycle_status;
~~~

The example has two SQL statements separated by a semicolon, yet only **one changeset**. This offers logical grouping benefits, but also introduces risks:

- If UPDATE fails after ALTER TABLE, transactional rollback depends on the DBMS and Liquibase configuration.
- Dropping the column during rollback deletes newly populated data in that column.
- Updating an entire large table can hold locks for a long time; consider separating DDL and backfill.
- If the column already exists, the changeset may fail; add appropriate preconditions if the migration must handle databases in inconsistent states.

**Better practice when risk is high:** split **adding the column**, **backfilling**, and **adding constraints** into separate changesets with dedicated purposes and recovery plans; do not merge them just because the file is short.

### 9.1. YAML block scalars and newlines

The **sql: |** syntax in YAML preserves newlines of the SQL block per YAML rules. Wrong indentation can prevent the parser from reading SQL properly or cause another attribute to be treated as string content.

Therefore:

- Indent consistently.
- Do not insert arbitrary tabs in YAML structure.
- Use an editor capable of displaying whitespace when needed.
- Run **validate** before **update-sql**.
- Read the output to ensure SQL content and statement order match intent.

## 10. Using sqlFile for long scripts

For multi-line scripts or scripts prepared separately by DBAs, the **sqlFile** change type references a SQL file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-004-import-reference"
      author: "data-team"
      changes:
        - sqlFile:
            path: sql/20261119-004-import-reference.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            stripComments: false
            endDelimiter: ";"
~~~

Illustrative layout:

~~~text
db/changelog/
  db.changelog-master.yaml
  sql/
    20261119-004-import-reference.sql
~~~

Assumed content of the SQL file:

~~~sql
-- Shared status catalog
INSERT INTO reference_status (code, label)
VALUES ('NEW', 'Newly created');

INSERT INTO reference_status (code, label)
VALUES ('DONE', 'Completed');
~~~

These are two statements inside **one sqlFile change**, residing in **one changeset**. Liquibase does not automatically create two DATABASECHANGELOG entries just because the script has two **;** marks.

### 10.1. Important attributes

| Attribute | Role |
|---|---|
| **path** | Path to the SQL file |
| **relativeToChangelogFile** | Resolves the path relative to the changelog containing the declaration |
| **encoding** | Character reading encoding, e.g., UTF-8 |
| **splitStatements** | Whether to split SQL into statements |
| **endDelimiter** | Statement terminator |
| **stripComments** | Whether to strip SQL comments before running |

Verify that the SQL file is actually packaged in the artifact running Liquibase. In Spring Boot, the packaged application's classpath/resource path can differ from running the CLI from a working directory.

### 10.2. Do not rely on comment markers in plain SQL files

If a file referenced via **sqlFile** contains:

~~~sql
--changeset data-team:second-statement
~~~

do not expect that marker to automatically spawn a second changeset. **Changeset boundaries** are defined by the outer YAML/XML/JSON. To put multiple changesets in one SQL file, use formatted SQL properly and include it in the changelog via the appropriate mechanism.

### 10.3. When should you avoid bundling many SQL operations into one sqlFile?

If a script creates tables, migrates data, builds indexes, and drops old tables all inside one long changeset, mid-way failures become hard to recover from and hard to trace. Consider:

- Splitting by dependency and rollback feasibility.
- Using one changeset per critical operation.
- Adding preconditions to verify schema and data.
- Avoiding non-idempotent scripts being re-executed unintentionally.

## 11. Formatted SQL with multiple changesets and comment directives

Full example:

~~~sql
--liquibase formatted sql

--changeset audit-team:20261119-005 splitStatements:true stripComments:false
--comment: Create order event table
CREATE TABLE order_event (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL
);
--rollback DROP TABLE order_event;

--changeset audit-team:20261119-006 splitStatements:true
--comment: Add index to search events by order
CREATE INDEX idx_order_event_order_id
ON order_event (order_id);
--rollback DROP INDEX idx_order_event_order_id;
~~~

These are **two changesets** inside one formatted SQL file. Each changeset has its own author, id, SQL content, and rollback.

The **--comment:** line is a metadata directive. Other SQL comment lines may just be regular annotations:

~~~sql
-- Do not delete pre-existing data in the old table
~~~

If a SQL block contains multiple statements that need splitting, set **splitStatements:true**; if it contains a function/procedure definition that must remain intact, consider **splitStatements:false**.

### 11.1. Changeset markers do not depend on semicolons

If there is only one marker followed by three SQL statements:

~~~sql
--liquibase formatted sql
--changeset db-team:20261119-007
INSERT INTO audit_settings (id, enabled) VALUES (1, TRUE);
INSERT INTO audit_settings (id, enabled) VALUES (2, TRUE);
INSERT INTO audit_settings (id, enabled) VALUES (3, FALSE);
~~~

that is still **one changeset**. To manage rollback or history separately per part, add new changeset markers rather than relying on semicolons.

### 11.2. Rollback comments in formatted SQL

Example:

~~~sql
--rollback DELETE FROM audit_settings WHERE id = 3;
--rollback DELETE FROM audit_settings WHERE id = 2;
--rollback DELETE FROM audit_settings WHERE id = 1;
~~~

These lines describe rollback for the corresponding changeset when supported by the parser. However, DELETE can erase rows modified after deployment. Design rollbacks with explicit keys, data scopes, and business rules—do not treat multi-statement rollbacks as safe by default.

## 12. PostgreSQL: semicolons in PL/pgSQL functions

PostgreSQL function definitions commonly contain internal semicolons:

~~~sql
CREATE OR REPLACE FUNCTION normalize_email(input_email TEXT)
RETURNS TEXT
LANGUAGE plpgsql
AS $func$
BEGIN
    RETURN lower(trim(input_email));
END;
$func$;
~~~

There are multiple semicolons:

- The mark after **RETURN ...;** ends the statement inside PL/pgSQL.
- The mark after **END;** ends the PL/pgSQL block.
- The mark after **$func$;** ends the outer CREATE FUNCTION SQL command.

If a splitter breaks mechanically at every **;**, the CREATE FUNCTION command will be sliced wrongly and the database may report an unclosed dollar-quoted string or syntax error.

### 12.1. Use splitStatements:false for a single function

Example in formatted SQL:

~~~sql
--liquibase formatted sql

--changeset reporting-team:20261119-008 dbms:postgresql splitStatements:false
CREATE OR REPLACE FUNCTION normalize_email(input_email TEXT)
RETURNS TEXT
LANGUAGE plpgsql
AS $func$
BEGIN
    RETURN lower(trim(input_email));
END;
$func$;

--rollback DROP FUNCTION normalize_email(TEXT);
~~~

Here **splitStatements:false** keeps the entire CREATE FUNCTION intact as one block for the executor/JDBC to process. Test on real PostgreSQL, because driver behavior and trailing-delimiter handling depend on version.

**In particular:** do not combine extra CREATE INDEX or UPDATE statements outside the function into the same block when using splitStatements:false, unless you have verified the executor accepts multiple statements and handles them properly. Normally create another changeset for subsequent statements.

### 12.2. Dollar-quoted strings are not Liquibase delimiters

PostgreSQL uses **$tag$ ... $tag$** or **$$ ... $$** pairs to wrap string content, commonly function bodies. Here **$$** is part of PostgreSQL syntax, not automatically Liquibase's statement separator.

If you choose **endDelimiter:$$** while the function also uses **$$**, the parser may misidentify the ending position. Design configuration around actual SQL structure, not merely delimiter length.

### 12.3. runOnChange for functions has a distinct meaning

Functions can be written using **CREATE OR REPLACE FUNCTION** and sometimes use **runOnChange:true** if the migration is designed to re-run when content changes. This is a separate changeset-lifecycle decision, not a fix for splitStatements errors. Do not use runOnChange to patch arbitrary old changesets or evade checksum mismatches.

## 13. Oracle: PL/SQL blocks and forward slashes

In SQL*Plus or some Oracle tools, a **/** on its own line can tell the client to execute the entered PL/SQL block. That slash **is not an ordinary SQL statement** accepted by every JDBC driver.

Oracle client script style example:

~~~sql
CREATE OR REPLACE PROCEDURE record_audit_message AS
BEGIN
    INSERT INTO audit_message (message_text)
    VALUES ('migration complete');
END;
/
~~~

Semicolons inside BEGIN/END belong to PL/SQL, while the trailing slash is a client-tool symbol.

### 13.1. Options when writing Liquibase

Approaches to verify:

1. Use a **sql** change or formatted SQL with **splitStatements:false** to send the entire procedure definition appropriately over JDBC.
2. Use **endDelimiter:"/"** with trailing-slash line placement supported by your Liquibase version.
3. Use Liquibase-supported change types/formats for specialized SQL objects or an appropriate native executor.

**Conceptual configuration** example (not guaranteed compatible with every Oracle/Liquibase version):

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-009-create-audit-procedure"
      author: "oracle-team"
      dbms: oracle
      changes:
        - sql:
            splitStatements: true
            endDelimiter: "/"
            sql: |
              CREATE OR REPLACE PROCEDURE record_audit_message AS
              BEGIN
                INSERT INTO audit_message (message_text)
                VALUES ('migration complete');
              END;
              /
~~~

**You must verify** how slashes are recognized in your specific Liquibase version. Some versions differ in newline/trailing-slash requirements. If the parser sends a bare **/** to JDBC as an invalid statement, the migration will fail.

### 13.2. Oracle optimizer hint and comment risks

Oracle can use hint comments, e.g., **/*+ ... */**. Do not pick **stripComments:true** just to make SQL look "clean" if hints matter for performance. Inspect the planned SQL directly, then test on the target Oracle version and driver.

## 14. SQL Server: GO is a client batch boundary

In many SQL Server tools, **GO** marks the end of a **batch**, handled by clients like sqlcmd/SSMS. SQL Server itself does not treat GO as a T-SQL command that can be sent verbatim over JDBC as an independent statement.

Familiar SSMS script example:

~~~sql
CREATE TABLE dbo.audit_event (
    id BIGINT PRIMARY KEY,
    event_type NVARCHAR(80) NOT NULL
);
GO

CREATE VIEW dbo.v_audit_event AS
SELECT id, event_type
FROM dbo.audit_event;
GO
~~~

Certain T-SQL definitions must begin a batch according to SQL Server rules. GO helps client tools split valid batches.

### 14.1. Handling in Liquibase

If you want Liquibase to split at **GO**, confirm your parser version supports that recognition or configure an explicit delimiter:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-sqlserver-view"
      author: "sqlserver-team"
      dbms: mssql
      changes:
        - sql:
            splitStatements: true
            endDelimiter: "GO"
            sql: |
              CREATE TABLE dbo.audit_event (
                  id BIGINT PRIMARY KEY,
                  event_type NVARCHAR(80) NOT NULL
              );
              GO
              CREATE VIEW dbo.v_audit_event AS
              SELECT id, event_type
              FROM dbo.audit_event;
              GO
~~~

This example requires real testing because SQL Server has specific batch rules, and how Liquibase handles semicolons/GO and DDL support varies by version. In real migrations, **splitting CREATE TABLE and CREATE VIEW into two clear changesets** is usually easier to review and roll back.

If **update-sql** still shows **GO** being sent as a statement to JDBC in an unsuitable mode, adjust batch splitting or executor; never pass an SSMS script verbatim assuming the driver recognizes GO automatically.

### 14.2. GO in comments and strings

Example:

~~~sql
PRINT 'GO';
-- GO on this line is a comment; not a batch separator
~~~

A parser must distinguish a configured delimiter from the word appearing in literals/comments. When scripts are complex, verify with SQL preview and test execution instead of relying on visual inspection.

## 15. MySQL/MariaDB: DELIMITER is a client command

In the MySQL CLI, you commonly see:

~~~sql
DELIMITER //
CREATE PROCEDURE update_example()
BEGIN
    UPDATE example_table SET processed = 1 WHERE processed = 0;
END//
DELIMITER ;
~~~

**DELIMITER** here is a client-tool directive that stops the client from breaking CREATE PROCEDURE at internal semicolons. It is not a generic SQL statement to send verbatim over JDBC.

### 15.1. Do not copy CLI scripts verbatim

If you copy **DELIMITER //** into a **sqlFile** and ask JDBC to run it, you may get syntax errors. Instead:

- Remove client-specific DELIMITER commands.
- Choose **splitStatements:false** when sending a single procedure definition as one block.
- Or configure a Liquibase-supported endDelimiter to split the script properly.
- Test with the corresponding MySQL/MariaDB JDBC driver.

Conceptual example of a changeset containing only a procedure:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-mysql-procedure"
      author: "mysql-team"
      dbms: mysql
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE PROCEDURE mark_pending()
              BEGIN
                  UPDATE payment
                  SET processed = 0
                  WHERE processed IS NULL;
              END
~~~

Syntax/driver behavior and stored procedure semantics must be checked in your specific MySQL version. The example's goal is to show **keeping one CREATE PROCEDURE statement intact**, not to claim the SQL suits every server variant.

### 15.2. MySQL SQL comments have unique traits

MySQL supports **#** comments and has specific rules around **--**. Scripts that work in mysql CLI may not be parsed identically by external parsers. To minimize surprises, use standard, simple comment styles, or inspect the SQL directly after Liquibase processes it.

## 16. How do the JDBC executor and native executor differ?

Liquibase can execute SQL via the standard JDBC mechanism or, in supported solutions/versions, via a **native executor** using the DBMS's CLI tool.

Key differences:

| Aspect | Standard JDBC | Native executor |
|---|---|---|
| Where SQL is sent | JDBC driver | DBMS tool such as psql/sqlcmd/SQL*Plus where supported |
| Role of delimiter | Liquibase and JDBC must receive valid SQL | The native tool may own statement/batch splitting |
| Client directives (GO, /, DELIMITER) | Not understood by drivers by default | May be part of the corresponding client's mechanism |
| Risk | Mis-splitting or driver rejecting multiple statements | Two layers inconsistently splitting/filtering SQL |
| Verification | SQL preview and test execution via JDBC | Must test with the exact chosen native executor |

With a native executor, settings like **splitStatements**, **endDelimiter**, or **stripComments** may be unsuitable or discouraged because the native tool handles them itself. Do not mechanically apply JDBC settings to a native executor.

**Operational principle:** the same changelog can exhibit different execution behavior if you switch executor types. Therefore, use the exact executor and version planned for production in verification CI/CD.

## 17. One SQL block and one changeset are not an absolute transaction

This is a dangerous misconception:

> "If I group three SQL statements into one changeset, either all succeed or none take effect."

In reality:

- Liquibase generally tries to run a changeset inside a transaction when the DBMS allows it.
- Some DBMSs auto-commit certain DDL commands.
- Some operations must run outside a transaction.
- **runInTransaction:false** can lead to a partially applied state.
- Some drivers/executors handle multi-statement strings using their own mechanisms.

Example:

~~~sql
ALTER TABLE orders ADD COLUMN status VARCHAR(24);
UPDATE orders SET status = 'NEW' WHERE status IS NULL;
CREATE INDEX idx_orders_status ON orders (status);
~~~

If the update fails after ALTER has executed, the resulting database state depends on transactions and the DBMS. If the schema changed while Liquibase did not record the changeset as EXECUTED, re-running the same script may fail with **column already exists** or produce repeated side effects.

### 17.1. Choose changeset boundaries by recoverability

It is usually better to separate:

1. Adding the column.
2. Backfilling data.
3. Creating indexes or constraints once the state is ready.

Each changeset can have:

- Appropriate preconditions.
- Dedicated rollback or forward fix.
- Post-execution data checks.
- Clear id, author, and description metadata.

Splitting changesets does not create distributed transactions, but it makes step-by-step tracking and operations much cleaner.

## 18. Rollback of multi-statement SQL

If a changeset contains multiple operations, rollback must handle dependencies **in logical reverse order**.

Example creating a table then creating an index:

~~~sql
--liquibase formatted sql

--changeset db-team:20261119-012 splitStatements:true
CREATE TABLE sample_note (
    id BIGINT PRIMARY KEY,
    note_text VARCHAR(200)
);
CREATE INDEX idx_sample_note_text ON sample_note (note_text);

--rollback DROP INDEX idx_sample_note_text;
--rollback DROP TABLE sample_note;
~~~

DROP INDEX syntax varies by DBMS, and on some DBMSs dropping the table also drops its indexes. Adapt the example to your target database.

### 18.1. Do not merely count rollback statements

The number of rollback statements does not have to equal the number of update statements. One rollback action can undo multiple changes, or conversely require multiple steps.

Ask:

- Could data created after the migration be lost?
- Are there dependent foreign keys, views, triggers, or indexes?
- Does the rollback SQL run with the configured delimiter and parser?
- Does the DBMS allow DDL rollback?
- Would backup/restore or a forward fix be safer?

### 18.2. Rollback delimiters

When rolling back functions or procedures, the reversal SQL sometimes has a different structure than the forward SQL. Some Liquibase versions support a **rollbackEndDelimiter** attribute in specific contexts. Check availability for your format and version and inspect **rollback-sql** where possible, rather than assuming update delimiters always work for rollback.

### 18.3. SQL data migrations are not always reversible

Example:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

Using a rollback that sets all ACTIVE rows back to NULL can corrupt rows that were already ACTIVE beforehand. If rollback is needed, you must record identifiers of modified rows or maintain a separate recovery plan.

## 19. Combining with context, label, dbms, and preconditions

A changeset using DBMS-specific SQL should have clear environment-targeting and applicability checks.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-013-add-reporting-index"
      author: "reporting-team"
      dbms: postgresql
      labels: "reporting"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: orders
        - columnExists:
            schemaName: public
            tableName: orders
            columnName: created_at
      changes:
        - sql:
            splitStatements: true
            endDelimiter: ";"
            sql: |
              CREATE INDEX idx_orders_created_at
              ON public.orders (created_at);
      rollback:
        - sql:
            sql: |
              DROP INDEX idx_orders_created_at;
~~~

In this example:

- **dbms** restricts the changeset by database engine.
- **labels** classifies changes for runtime filtering.
- **preConditions** checks the table and column.
- **sql** holds the specific SQL statement.
- **rollback** describes the reversal operation.

However, contexts/labels/filters **do not choose the target database**. The database is determined by the JDBC URL, schema, and connection account. If pointed accidentally at another PostgreSQL database, the dbms condition will still pass. Therefore, verify endpoints and permissions separately from SQL syntax checks.

## 20. Checksums and changing delimiters after deployment

Liquibase tracks changesets in **DATABASECHANGELOG** via ID, author, FILENAME/logicalFilePath, and checksum according to its mechanism.

Suppose a changeset has already run, and later you change:

~~~yaml
splitStatements: true
~~~

to:

~~~yaml
splitStatements: false
~~~

or change delimiters, add/remove comments, or edit SQL in a released changeset. This modifies the migration definition and can cause checksum mismatches or execution differences if re-evaluated. Checksum rules for metadata, whitespace, and comments depend on changelog format and version.

**Maintenance rule:** once a changeset has run in a long-lived environment, do not edit it simply to "make the parser stop erroring" without reconciling history. For new migrations or corrective steps, create a new changeset; for a migration that failed mid-way, verify actual DB state and execute a controlled remediation.

Do not rename or relocate deployed SQL files without checking how **FILENAME/logicalFilePath** affects changeset identity. Identical SQL at a different path can be treated as an unexecuted changeset.

## 21. Verifying generated SQL: validate, status, update-sql

A pre-**update** review workflow:

### Step 1: Confirm connection configuration

Verify:

- URL, host, port, and database/service.
- Target schema or catalog.
- Username and appropriate DDL/DML privileges.
- Driver, DBMS version, and Liquibase version.
- Context/label filters and executor type.

Do not infer the target database from your terminal's working directory.

### Step 2: Validate the changelog

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
~~~

**validate** catches changelog structural errors, invalid attributes, and checks within Liquibase's scope. It **does not prove** the SQL inside will run cleanly on every DBMS, nor guarantee delimiters or transactions are right in every situation.

### Step 3: Check pending changesets

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
~~~

Changesets already recorded in DATABASECHANGELOG generally do not re-run unless governed by mechanisms like runAlways/runOnChange. If a changeset does not appear in the pending list, check history, filters, or whether the changelog actually includes the file as expected.

### Step 4: Generate planned SQL

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

Review the output at **statement boundaries**:

- Is CREATE FUNCTION split after **RETURN ...;**?
- Are **GO**, **/**, or **DELIMITER** marks being sent as invalid statements?
- Are there any DDL/DML commands outside the expected changeset scope?
- Are optimizer hint comments preserved if needed?
- Are schema and object names accurate?
- Do SQL statements appear in the right dependency order?
- Is rollback appropriately designed?

This is a SQL preview, not final proof that the driver or DBMS will succeed.

### Step 5: Run on a representative database

Execute on development or a copy with the same DBMS, driver version, and representative schema. Inspect logs, metadata, and data after the migration finishes. Specifically test procedure/function scripts because SQL output does not always reflect full native executor behavior.

### Step 6: Update only after review

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

CLI flag syntax may vary by Liquibase version; consult the docs for your deployed version. Never place passwords directly on the command line or in CI/CD logs when secret managers and secure configuration mechanisms are available.

## 22. Failure Scenario 1: function split mid-body

**Context:** A PostgreSQL function runs fine in psql, but Liquibase reports a syntax error near **RETURN** or **END**.

Example:

~~~sql
CREATE OR REPLACE FUNCTION is_positive(n INTEGER)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN n > 0;
END;
$$;
~~~

**Possible cause:** Liquibase is splitting SQL on semicolons inside the function body.

**Verified resolution:**

1. Check whether the function is declared in **sql**, **sqlFile**, or formatted SQL.
2. Set **splitStatements:false** for a changeset containing solely the function definition.
3. Confirm the script does not bundle independent DDL into the same block.
4. Run validate/update-sql.
5. Test on PostgreSQL of the same version.
6. Verify the function exists and is callable.
7. Only update unreleased code; if the changeset already ran somewhere, handle history and recovery separately.

**Avoid:** picking **$$** as endDelimiter without considering that **$$** is also the opening/closing dollar-quoted string marker.

## 23. Failure Scenario 2: GO sent to JDBC

**Context:** A script from SSMS contains GO lines. Liquibase runs with JDBC and reports a syntax error near GO.

**Possible cause:** GO is a client batch separator, not a T-SQL statement understood by the database server when sent raw.

**Resolution approach:**

- Split batches into separate changesets if sensible.
- Configure delimiters/processing paths matching your Liquibase version.
- Confirm output does not send bare GO to JDBC as a statement.
- Check that statements required to begin a batch remain valid.
- Test on real SQL Server and the matching driver.

If switching to the sqlcmd native executor, handling may differ; never switch executors without re-verifying migrations.

## 24. Failure Scenario 3: comments stripped or kept unintentionally

**Context:** A script contains an optimizer hint, yet after passing through Liquibase the hint disappears.

**Possible cause:** **stripComments:true** removed comments per parser behavior.

**Resolution approach:**

1. Determine whether the comment is purely explanatory or affects execution.
2. If it is a critical hint, set **stripComments:false** in the supported context.
3. Inspect the SQL preview.
4. Check the execution plan or performance when needed.
5. Do not arbitrarily edit already-executed changesets; create a properly reviewed change.

Conversely, if a script retains comments containing delimiter symbols or vendor-specific syntax, keeping comments can expose parser bugs. Test on the target DBMS rather than choosing one global setting for every migration.

## 25. Failure Scenario 4: multi-statement SQL script stops midway

**Context:** A sqlFile contains 20 statements; the first 15 modified the database and the 16th failed. Subsequent runs report duplicate column or duplicate table.

**What to investigate:**

1. Check which statement Liquibase reported the error on.
2. Check transaction logs and whether the DBMS auto-commits DDL.
3. Inspect which objects or data actually changed.
4. Verify whether the changeset was recorded in DATABASECHANGELOG.
5. Identify transaction boundaries and **runInTransaction**.
6. Build a corrective migration or verified recovery plan.
7. Never delete DATABASECHANGELOG rows or manually edit checksums to force a rerun.

With long scripts, this risk is why you should divide by business change and rollback capability rather than bundling everything into one file for convenience.

## 26. Quick troubleshooting table

| Symptom | Common cause | Action |
|---|---|---|
| Error at ; inside function | SQL was split inside procedure/function body | Consider splitStatements:false; one function/changeset |
| Error near GO | GO is a client directive not handled properly | Split batches/set endDelimiter and test JDBC |
| Error near DELIMITER | Copied mysql CLI directive into JDBC | Remove DELIMITER, choose appropriate SQL splitting |
| Error near / after END; | Oracle slash sent wrongly or misparsed | Check version/endDelimiter and line breaks |
| Multi-SQL block fails to run | splitStatements:false sent multiple statements at once | Enable splitStatements or split changesets |
| Comments/hints vanish | stripComments:true | Review configuration and generated SQL |
| SQL ignores --changeset | Using plain sqlFile or wrong header | Use formatted SQL changelog properly |
| ; inside string causes bad split | Dialect/escaping or parser missed quotes | Check quotes, SQL dialect, and preview |
| Runs in IDE but fails in Liquibase | IDE handles batches/client directives differently | Compare the actual SQL sent over JDBC |
| Changeset missing from update-sql | Already ran, filtered out, missing include, or wrong context | Check status, DATABASECHANGELOG, and root changelog |
| SQL syntax valid but permission denied | Liquibase user differs from IDE user | Verify username/privileges and schema |
| Rollback fails on delimiter | Rollback has different parser/DBMS behavior than update | Check rollback SQL and supported config |
| Checksum mismatch after editing SQL | Modified an already-deployed changeset | Compare old artifacts, add a new changeset |
| DDL partially executed | DBMS auto-committed or transaction didn't cover it | Investigate schema/data, choose recovery plan |

Do not fix errors by blindly switching all SQL to **splitStatements:false** or **stripComments:true**. A setting that fixes one script can break another.

## 27. Hands-on Lab 1: distinguishing multiple statements from multiple changesets

**Context:** An order service uses PostgreSQL. It needs an event table and a lookup index.

### 27.1. Approach A: one changeset containing two statements

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "practice-001"
      author: "training-team"
      dbms: postgresql
      changes:
        - sql:
            splitStatements: true
            endDelimiter: ";"
            sql: |
              -- Create event table
              CREATE TABLE training_event (
                  id BIGINT PRIMARY KEY,
                  order_id BIGINT NOT NULL
              );
              -- Add index for order_id
              CREATE INDEX idx_training_event_order
              ON training_event (order_id);
      rollback:
        - sql:
            splitStatements: true
            sql: |
              DROP INDEX idx_training_event_order;
              DROP TABLE training_event;
~~~

**Question:** How many statements are sent if Liquibase splits properly? How many changesets are tracked in DATABASECHANGELOG?

**Expected answer:** Two DDL statements, yet only **one changeset**. This does not imply absolute atomicity across every DBMS.

### 27.2. Approach B: two separate changesets

~~~sql
--liquibase formatted sql

--changeset training-team:practice-002
CREATE TABLE training_event (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
);
--rollback DROP TABLE training_event;

--changeset training-team:practice-003
CREATE INDEX idx_training_event_order
ON training_event (order_id);
--rollback DROP INDEX idx_training_event_order;
~~~

**Question:** If the table is created successfully but the index fails, how does history recording differ from Approach A?

**Answer:** In Approach B, the table-creation changeset can be recorded as succeeded independently before the index changeset errors. In Approach A, both operations share one changeset and post-error state depends on DBMS/transactions. Thus, how you split changesets is part of recovery design.

**Do not run A and B consecutively on the same database without resetting the schema**, since both try to create a table with the same name. These are two independent alternatives for comparison.

## 28. Hands-on Lab 2: fixing a script containing a function

**Context:** A learner receives a misconfigured PostgreSQL formatted SQL file:

~~~sql
--liquibase formatted sql

--changeset training-team:practice-004 splitStatements:true
CREATE OR REPLACE FUNCTION has_text(input_value TEXT)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $body$
BEGIN
    RETURN input_value IS NOT NULL
       AND length(trim(input_value)) > 0;
END;
$body$;
~~~

### Requirements

1. Explain why splitStatements:true can wrongly split the PL/pgSQL section.
2. Rewrite the changeset marker so Liquibase keeps CREATE FUNCTION intact.
3. Propose a reasonable rollback.
4. Describe the pre-production verification sequence.

### Reference answer

~~~sql
--liquibase formatted sql

--changeset training-team:practice-004 dbms:postgresql splitStatements:false
CREATE OR REPLACE FUNCTION has_text(input_value TEXT)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $body$
BEGIN
    RETURN input_value IS NOT NULL
       AND length(trim(input_value)) > 0;
END;
$body$;

--rollback DROP FUNCTION has_text(TEXT);
~~~

Analysis:

- The function body contains **;** marks, yet is a single function definition.
- **splitStatements:false** keeps the function definition intact when sent to PostgreSQL.
- DROP FUNCTION matching the parameter signature is an example rollback if this changeset created the function from scratch.
- If the function already existed before CREATE OR REPLACE, rolling back with DROP FUNCTION can erase the previous definition. To roll back accurately, save and restore the old definition or plan a forward fix.

Before updating: **validate → status → update-sql → test on PostgreSQL → call function to verify behavior → reconcile DATABASECHANGELOG**.

## 29. Spring Boot and CI/CD integration

Spring Boot can run Liquibase automatically at startup, or a project can isolate migration as a separate pipeline step.

Example configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    username: orders_migrator
    password: "<inject-secret-at-runtime>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

This is an example configuration without real secrets. For migrations with procedures/functions or specialized native SQL, the pipeline must ensure SQL files reside in the application artifact and that the JDBC driver or native executor matches configuration.

### 29.1. Suggested control chain

1. Require code review for all changelog and SQL file changes.
2. Run validate on the deployment environment's Liquibase version.
3. Run status with the exact database and context/label filters.
4. Generate **update-sql** and review delimiters, comments, and statement boundaries.
5. Test on a DBMS and driver representative of production.
6. Test rollback or recovery procedures on test data.
7. Verify SQL object outcomes, e.g., calling functions or querying views.
8. Run update using an immutable artifact after approval.
9. Archive logs and deployment ID for history reconciliation.

Do not create per-environment SQL variants by editing previously executed changesets. Keep the same changelog artifact, varying connection configs and filters through each environment's mechanisms.

### 29.2. When SQL preview differs from reality

The **update-sql** command previews planned SQL, yet does not prove every interaction among executor, JDBC, and DBMS will succeed. Discrepancies can arise from:

- Different Liquibase or driver versions between preview and update.
- Different filters or database history.
- Special DDL/procedures handled differently by a native executor.
- Schema/data changes occurring between preview and execution.
- Different transactions and privileges from the test environment.

Therefore, real execution testing in a representative environment remains essential.

## 30. Self-check questions

**Q1. Does a ; in SQL create a new changeset?**  
No. It normally terminates a statement, whereas changesets are defined by the changelog or **--changeset** markers in formatted SQL.

**Q2. Why shouldn't a comment containing ; cause SQL to split?**  
Because comments are not executable statements. Still, specific parsers/formats must be verified when syntax is unusual.

**Q3. Can splitStatements:false be used for a script with 10 independent SQL commands?**  
It can be configured, though there is no guarantee JDBC/DBMS will accept multiple statements in one block. For independent commands, usually split explicitly or separate changesets.

**Q4. When is splitStatements:false needed?**  
Typically when a procedure/function definition or SQL block must be sent intact and contains internal semicolons.

**Q5. Does endDelimiter make PostgreSQL SQL run on SQL Server?**  
No. It only alters how Liquibase splits SQL; DBMS syntax must still be valid.

**Q6. Why is GO different from ordinary SQL?**  
It is a batch separator processed by certain SQL Server clients, not an independent T-SQL statement always understood by JDBC.

**Q7. Should mysql CLI's DELIMITER // be sent verbatim over JDBC?**  
No. It is a client directive and should be translated into Liquibase SQL-splitting configuration or equivalent structure.

**Q8. Is stripComments:true always safe?**  
No. Some comments carry execution significance, such as optimizer hints, and removing them can change SQL behavior.

**Q9. How many changesets does a sqlFile containing three INSERT statements represent?**  
If invoked from one changeSet in YAML/XML/JSON, it is still typically **one changeset**, unless the changelog is structured differently.

**Q10. Why must DATABASECHANGELOG be inspected after a failed script?**  
To learn what state the changeset was recorded under, combined with checking whether the database was partially modified before deciding to rerun or remediate.

**Q11. Can you edit splitStatements on an already-executed changeset and redeploy?**  
Do not do this casually. Reconcile history, checksums, and DB state; normally write a new changeset for corrective steps.

**Q12. Can validate alone prove a SQL function runs correctly?**  
No. You must inspect SQL preview and test-run against the target DBMS/driver; validate does not replace execution testing.

## 31. Checklist before releasing complex SQL

- [ ] Identified SQL form: sql, sqlFile, or formatted SQL.
- [ ] Changeset boundaries are explicitly declared and aligned with rollback feasibility.
- [ ] Formatted SQL header and markers follow valid syntax when using that format.
- [ ] Did not confuse SQL comments with Liquibase directives.
- [ ] Special comments or optimizer hints are preserved when needed.
- [ ] **stripComments** is chosen intentionally.
- [ ] **splitStatements** matches the actual SQL structure.
- [ ] **endDelimiter** does not collide with strings, comments, or procedure bodies.
- [ ] Semicolons inside functions/procedures do not cause mis-splitting.
- [ ] GO, /, and DELIMITER symbols are handled properly for the DBMS and executor.
- [ ] No client directives sent verbatim as invalid SQL statements over JDBC.
- [ ] SQL files are read with the right encoding and path inside the artifact.
- [ ] Avoided bundling multiple risky operations into one hard-to-recover changeset.
- [ ] Analyzed transactions, DDL auto-commit, and runInTransaction.
- [ ] Rollback/forward fix suits existing dependencies and data.
- [ ] Released changesets have not had their IDs, paths, or SQL arbitrarily altered.
- [ ] Verified target DBMS, driver, user, schema, and database.
- [ ] Ran validate, status, and update-sql using exact target filters and artifact.
- [ ] Reviewed generated SQL, delimiters, and statement boundaries.
- [ ] Tested execution on a representative database, checking objects and data.
- [ ] Saved deployment logs and reconciled DATABASECHANGELOG.
- [ ] No secrets or sensitive data placed in comments/logs.
- [ ] Recovery plan ready in case a script halts midway.

**Conclusion:** Comments, semicolons, and delimiters are not mere formatting details in SQL when using Liquibase. They determine **which statements SQL is split into, what gets sent to the executor, and which changes are governed under the same changeset**. Good design requires distinguishing SQL comments from Liquibase directives, applying **splitStatements/endDelimiter/stripComments** properly for each SQL type and DBMS, and always verifying both planned SQL and real execution results. That is the foundation for managing views, functions, procedures, multi-statement SQL scripts, and data migrations reliably with auditability, rollback readiness, and consistency across environments.
