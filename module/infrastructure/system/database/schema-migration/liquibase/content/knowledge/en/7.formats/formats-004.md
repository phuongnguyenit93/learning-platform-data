# Writing Formatted SQL with Changesets and Liquibase Directives

**Formatted SQL** is a way of writing Liquibase changelogs directly inside SQL files: developers use familiar SQL syntax to change schema or data while embedding **Liquibase directives** as structured comments. Through these directives, Liquibase can identify each changeset, determine applicability conditions, distinguish main SQL from rollback statements, and record deployment history in DATABASECHANGELOG.

This lesson belongs to the **Formats** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to teach how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **how to write and read formatted SQL**, which is one of Liquibase's changelog format options.

After completing this lesson, you will be able to create valid formatted SQL files, explain each key directive, design migrations with rollbacks and preconditions, handle delimiters for complex SQL, and validate changesets before releasing across multiple environments.

## 1. How Does Formatted SQL Differ from Plain SQL?

A plain SQL file might simply contain a statement:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
~~~

If a direct SQL runner executes this file again against the same database, the statement can fail because the table already exists. The file does not describe the migration unit, author, execution history, or rollback steps.

A **Liquibase formatted SQL** file adds a header and changeset markers:

~~~sql
--liquibase formatted sql

--changeset db-team:20261119-001
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

--rollback DROP TABLE customer;
~~~

Lines starting with **two hyphens** are valid SQL comments, but Liquibase recognizes comments formatted with its directive syntax. In this example:

- **--liquibase formatted sql** identifies the file format.
- **--changeset db-team:20261119-001** starts a changeset, with author **db-team** and id **20261119-001**.
- **CREATE TABLE ...** is the SQL applied when the changeset is eligible to run.
- **--rollback DROP TABLE customer;** declares the reversal SQL for the changeset.

When running **update**, Liquibase reads the changelog, compares changesets against DATABASECHANGELOG, and processes the required changes. Upon success, Liquibase records the changeset metadata in the target database. When running **rollback**, Liquibase uses the declared rollback statements or supported rollback mechanism; never assume arbitrary SQL statements have automatic rollback.

### When Should You Use Formatted SQL?

Consider formatted SQL when the team works primarily in SQL, needs exact control over DBMS-specific statements, or wants DBAs to easily review raw SQL code. It works very well for certain indexes, views, procedures, data migrations, and operations best expressed in handwritten SQL.

YAML, XML, and JSON formats shine when you want to use Liquibase's abstract change types, such as **createTable**, **addColumn**, or **createIndex**, so Liquibase can generate more portable SQL across DBMSs. Formatted SQL places more responsibility on the author for SQL syntax, compatibility, transactions, and rollbacks.

| Aspect | Formatted SQL | YAML/XML/JSON Changelog |
|---|---|---|
| Primary change body | Author-controlled SQL statements | Usually Liquibase change types; can also embed SQL |
| Management unit | **--changeset** marker | **changeSet** element or object |
| Execution parameters | Directive comments following the marker | Attributes in the declarative structure |
| Rollback | Usually declared as SQL rollback | Can use change types or SQL rollback |
| Multi-DBMS capability | Depends on the written SQL | Some change types are translated by Liquibase per DBMS |
| Review style | Close to the executed SQL | Easy to focus on change intent and metadata |

Both approaches can coexist within a Liquibase-managed migration system.

## 2. Minimal Structure and Recognition Rules

A formatted SQL file should start directly with the line:

~~~sql
--liquibase formatted sql
~~~

This line must appear at the top of the file for the Liquibase parser to recognize the format correctly. In practice, save as **UTF-8** without a byte order mark (BOM), blank lines, or arbitrary comments before the header unless you have verified how your specific Liquibase version handles them.

Following the header are one or more changesets, typically structured as:

~~~text
--liquibase formatted sql

--changeset AUTHOR:ID [attribute:option ...]
<SQL STATEMENTS>

--rollback <ROLLBACK STATEMENT(S)>
~~~

**AUTHOR:ID** is the required pair in the changeset marker. A colon separates the author and ID. Example:

~~~sql
--changeset billing-team:add-payment-reference-001
~~~

Do not replace the marker with a regular comment like:

~~~sql
-- migration 001: create payment table
~~~

Liquibase will not treat such descriptive comments as a changeset marker.

### 2.1. A Single File Can Contain Multiple Changesets

Example with two sequential changes:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-001
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
--rollback DROP TABLE customer;

--changeset customer-team:20261119-002
CREATE INDEX idx_customer_email ON customer (email);
--rollback DROP INDEX idx_customer_email;
~~~

Liquibase processes changesets in the order they appear in the loaded changelog stream, while evaluating history, contexts, labels, DBMS filters, and conditions. If the first changeset has not created the table, the index-creation changeset cannot succeed; ordering is part of migration design.

### 2.2. Why Must Markers Be Placed Carefully?

Changeset boundaries are detected from one **--changeset** marker to the next marker or the end of the file. Rollback directives belong to their corresponding changeset. Placing a marker accidentally in the middle of a multi-line SQL statement can cause Liquibase to split the content into unintended changesets. Omitting a marker leaves SQL unmanaged without a distinct changeset identity.

Use each changeset for a single purposeful, independently verifiable operation. You do not need to force every statement into its own file, but avoid mixing independent changes that make rollbacks and incident investigation harder.

## 3. Changeset Identity: Author, ID, and File Path

Liquibase typically identifies a changeset by the combination:

**ID + AUTHOR + FILENAME**

In formatted SQL:

- **ID** is the part after the colon in the marker.
- **AUTHOR** is the part before the colon.
- **FILENAME** is the changelog path Liquibase uses when recording history, or a configured logical path.

Example:

~~~text
ID       : 20261119-001
AUTHOR   : db-team
FILENAME : db/changelog/releases/2026/11/001-create-customer.sql
~~~

These three values let Liquibase match against records in DATABASECHANGELOG. If a file keeps the same id and author but is moved to a new path, Liquibase may treat it as a different changeset.

### ID and File Naming Conventions

A practical naming structure:

~~~text
db/changelog/releases/2026/11/
  001-create-customer.sql
  002-add-customer-status.sql
  003-backfill-customer-status.sql
~~~

Correspondingly:

~~~sql
--changeset customer-team:20261119-001
~~~

File names help humans search and review, while the changeset identifier lets Liquibase track history. The ID does not have to match the numeric prefix on the file name, though a clear convention aids traceability.

Once a changeset is deployed, treat its ID, author, logical path, and executable content as immutable. When further schema changes are needed, add a new changeset. Never rename files or edit old changesets to mask checksum errors.

### logicalFilePath

Liquibase supports **logicalFilePath** to keep the logical path used for changeset identification stable when file layout changes. Direct declaration support inside formatted SQL versus in an enclosing changelog varies by version. If moving an already-released file is necessary, inspect the actual FILENAME value in DATABASECHANGELOG, check how logicalFilePath is configured in your version, and test on a database with production-like history.

Do not rely on manually editing DATABASECHANGELOG as a way to rename executed files.

## 4. Key Directives in Formatted SQL

The table below collects commonly used components. Exact attribute names and support levels must be verified against your deployed Liquibase version.

| Directive or Attribute | Role | Pattern |
|---|---|---|
| **--liquibase formatted sql** | Identifies the changelog format | First line of file |
| **--changeset** | Starts a changeset and specifies author:id | **--changeset db-team:001** |
| **--comment:** | Adds a changeset description for readers/history | **--comment: Create orders table** |
| **--rollback** | Declares reversal SQL | **--rollback DROP TABLE orders;** |
| **dbms:** | Restricts changeset by DBMS | **dbms:postgresql** |
| **contextFilter:** or **context:** | Filters by context depending on version/syntax | **contextFilter:dev** |
| **labels:** | Attaches labels for filtering changesets | **labels:reference-data** |
| **runOnChange:** | Re-runs when checksum changes per Liquibase rules | **runOnChange:true** |
| **runAlways:** | Re-runs on every eligible update | **runAlways:true** |
| **runInTransaction:** | Controls whether Liquibase wraps changeset in a transaction | **runInTransaction:false** |
| **splitStatements:** | Controls splitting of SQL statements | **splitStatements:false** |
| **endDelimiter:** | Defines the statement terminator | **endDelimiter:GO** |
| **stripComments:** | Controls stripping SQL comments during execution | **stripComments:true** |
| **--preconditions** | Declares precondition handling policy | **--preconditions onFail:HALT** |
| **--precondition-sql-check** | Checks a single scalar value returned by SQL | **--precondition-sql-check expectedResult:0 SELECT ...** |

A marker can combine multiple attributes:

~~~sql
--changeset db-team:create-audit-view dbms:postgresql runOnChange:true labels:reporting
~~~

Syntax notes:

- Attributes are usually written on the changeset marker line, separated by spaces.
- Some attributes and aliases evolved across Liquibase versions; for example, older docs use **context:** while newer docs use **contextFilter:**.
- Directives must match the exact spelling and delimiters recognized by your version's parser. Ordinary SQL comments do not become directives merely by containing words matching attribute names.
- Label, context, and filter expressions follow specific syntax rules; do not assume arbitrary whitespace inside values works without quoting or proper syntax.

## 5. Writing a Complete DDL Changeset

Example using PostgreSQL syntax to add a payment tracking table:

~~~sql
--liquibase formatted sql

--changeset billing-team:20261119-001 dbms:postgresql labels:payments
--comment: Create payment table for customer orders
CREATE TABLE payment (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_payment_amount_nonnegative CHECK (amount >= 0)
);

--rollback DROP TABLE payment;
~~~

In this example:

1. The **Header** identifies formatted SQL.
2. **Author and ID** identify the changeset; the file path supplies FILENAME when Liquibase logs history.
3. **dbms:postgresql** limits the changeset to PostgreSQL.
4. **labels:payments** allows filtering changes by deployment policy; labels alone do not alter the target database.
5. **--comment:** documents the reason and scope of the change.
6. The **CREATE TABLE** statement is the main change.
7. **--rollback** describes the reversal operation.

This rollback is only appropriate when dropping the table will not destroy needed data or break dependent objects. In production, DROP TABLE can destroy live data; carefully evaluate safety before permitting such a rollback.

### 5.1. Ensuring Cross-DBMS Compatibility

The SQL in this example uses **GENERATED BY DEFAULT AS IDENTITY** and **TIMESTAMPTZ**, so you must verify compatibility with your target PostgreSQL version. On MySQL, SQL Server, or Oracle, data types and identity mechanisms differ.

The **dbms:** directive prevents the changeset from running on non-matching DBMSs. It does **not** translate PostgreSQL SQL into another DBMS's dialect, nor does it guarantee validity across every PostgreSQL version.

If an application must support multiple DBMSs, you can:

- Use YAML/XML/JSON change types so Liquibase generates DBMS-appropriate SQL where suitable.
- Split changesets by DBMS and filter with **dbms:**.
- Write sufficiently portable SQL and verify separately on every supported DBMS.

## 6. Rollbacks in Formatted SQL

Formatted SQL lets you declare rollback statements right alongside the main SQL. The standard way is using one or more **--rollback** lines.

Example adding a column:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-002
ALTER TABLE customer ADD COLUMN status VARCHAR(24);

--rollback ALTER TABLE customer DROP COLUMN status;
~~~

A changeset may require multiple reversal steps:

~~~sql
--liquibase formatted sql

--changeset db-team:20261119-003
CREATE TABLE migration_example (
    id BIGINT PRIMARY KEY
);
CREATE INDEX idx_migration_example_id ON migration_example (id);

--rollback DROP INDEX idx_migration_example_id;
--rollback DROP TABLE migration_example;
~~~

Verify that the rollback order matches the DBMS and dependent objects. Some DBMSs use different **DROP INDEX** syntax; for example, some require specifying the table name or schema.

### 6.1. Rollback Is Not a Universal Data Recovery Mechanism

Consider a data migration SQL:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-004
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

You cannot write a universally accurate rollback by simply setting status back to NULL: after the update, there is no way to distinguish newly set ACTIVE values from pre-existing ACTIVE rows without extra state.

For data migrations, practical options include:

- Recording prior state in a managed audit or backup table before modifying rows.
- Designing reversals scoped strictly to an explicitly marked row set.
- Taking database backups and testing recovery according to operational policy.
- Accepting a controlled **forward fix** when data rollback is infeasible.

Because rollback is a core part of the Liquibase model, every migration should have a deliberate decision: handwritten rollback, confirmed automatic rollback capability, or an alternative recovery plan.

### 6.2. Rollback SQL May Need Its Own Delimiter

If the rollback is a complex SQL block or stored procedure, statement splitting may differ from the forward update SQL. Support for **rollbackEndDelimiter** or related attributes depends on the version. Verify the rollback SQL Liquibase generates in the target environment; do not assume the update delimiter always applies to rollback.

## 7. Preconditions: Checking State Before Running SQL

Preconditions catch violated assumptions before executing a migration. With formatted SQL, a common example is **sqlCheck**.

Suppose we only want to create the **customer** table if it does not yet exist in PostgreSQL's **public** schema:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-005 dbms:postgresql
--preconditions onFail:HALT onError:HALT
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'customer';
CREATE TABLE public.customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

--rollback DROP TABLE public.customer;
~~~

Meaning:

- **--preconditions** configures how to respond when the check fails or throws an error.
- **--precondition-sql-check expectedResult:0** requires the SQL query to return a single value matching **0**. Here, 0 means no matching table was found.
- **onFail:HALT** stops execution if the precondition returns an unexpected value.
- **onError:HALT** stops execution if evaluating the check itself errors out.

**Note:** In practice you would not reuse the name **customer** if another changeset already created it. Each example in this lesson is an independent illustration; do not concatenate all of them into one sequential changelog.

### 7.1. onFail: HALT, MARK_RAN, and CONTINUE

Precondition handling policies should be chosen deliberately:

| Policy | General Meaning | When to Be Cautious |
|---|---|---|
| **HALT** | Stops the update when the condition fails | Appropriate when unexpected DB state requires investigation |
| **MARK_RAN** | Marks the changeset as ran without executing the change | Can mask missing schema objects if misused |
| **CONTINUE** | Skips the changeset during this run per the corresponding rule | The changeset may remain pending on future updates |
| **WARN** | Logs a warning per policy and continues execution | May fail to block dangerous changes |

Availability depends on precondition scope and Liquibase version. Never choose MARK_RAN just to turn a pipeline "green": an EXECTYPE=MARK_RAN row in DATABASECHANGELOG does not prove the DDL/DML ever executed.

### 7.2. Limitations of Preconditions

A precondition evaluates a condition at execution time. It does not make every migration safe for concurrent execution, does not guarantee data remains static mid-run, and does not replace Liquibase locking or DBMS transaction controls.

Some precondition types differ in support between formatted SQL and YAML/XML/JSON, especially in older versions. If a check is too complex or unsupported by the formatted SQL parser, place the precondition in another changelog format or use an approach supported by your deployed version.

## 8. Context, Label, and DBMS: Selecting Changesets to Apply

These attributes determine **which changesets** Liquibase considers on the configured connection. They do not alter the JDBC URL or choose the target database by themselves.

Example illustrating a changeset meant only for loading test data:

~~~sql
--liquibase formatted sql

--changeset seed-team:dev-customer-001 contextFilter:dev labels:test-data
INSERT INTO customer (id, email)
VALUES (900001, 'example.dev@invalid.test');

--rollback DELETE FROM customer WHERE id = 900001;
~~~

In the update configuration, the deployment team can pass context and label filters. If a filter does not match, the changeset is skipped for that run; this does not record it as EXECUTED.

**contextFilter** is the attribute name in newer Liquibase versions; many older examples use **context**. Verify how your version parses this attribute in formatted SQL. For labels, specify **labels** on the changeset and configure the label filter at runtime.

### When to Use dbms:

~~~sql
--liquibase formatted sql

--changeset db-team:pg-index-001 dbms:postgresql labels:performance
CREATE INDEX idx_customer_email ON customer (email);

--rollback DROP INDEX idx_customer_email;
~~~

The **dbms:postgresql** filter prevents the SQL from executing on SQL Server or MySQL when a changelog is shared across DBMSs. However, if you accidentally connect to the **wrong PostgreSQL database**, the DBMS condition still matches; always verify the target endpoint and schema separately.

### Multi-Environment Practice

Across development, staging, and production, deploy the exact same changelog artifact. Differences in host, database, credentials, and intentional filters should come from environment or pipeline configuration. Avoid editing old changesets when promoting to a new environment, as doing so can alter checksums.

## 9. runOnChange and runAlways Directives

By default, a changeset recorded in DATABASECHANGELOG will not execute again simply because the pipeline runs update another time. Two attributes change this behavior:

- **runOnChange:true**: lets Liquibase re-run the changeset when its checksum changes according to your version's rules.
- **runAlways:true**: runs the changeset on every eligible update.

Example with a PostgreSQL view:

~~~sql
--liquibase formatted sql

--changeset reporting-team:customer-summary-view runOnChange:true dbms:postgresql
CREATE OR REPLACE VIEW customer_summary AS
SELECT id, email
FROM customer;

--rollback DROP VIEW customer_summary;
~~~

**runOnChange** is useful for views or stored procedures designed to replace their entire definition. Never use it for non-idempotent data mutations such as debiting account balances or incrementing counters.

**runAlways** fits tasks intentionally meant to repeat, but requires analyzing impact, runtime, transactions, and idempotency. Never use it to avoid assigning new changeset IDs.

### How Do Checksums Relate?

Liquibase stores a changeset's checksum in the MD5SUM column of DATABASECHANGELOG. Editing an already-deployed changeset without an allowed change policy causes validate/update to report a checksum mismatch.

Modifying descriptive comments or whitespace can follow different checksum rules than executable SQL, depending on format and version. Never assume "only editing a comment won't change the checksum"; verify with the actual tool. The safest general rule is to treat deployed changesets as immutable and create a new changeset for new schema/data changes.

## 10. Splitting SQL Statements: splitStatements and endDelimiter

A formatted SQL changeset can contain multiple statements. Liquibase must determine where each statement ends before sending it to the JDBC driver. For simple SQL, semicolons usually suffice. For procedures, functions, triggers, or SQL with semicolons inside the body, splitting rules can be trickier.

Two commonly used attributes:

- **splitStatements:true/false** controls whether Liquibase splits the SQL into multiple statements.
- **endDelimiter:** specifies a custom statement terminator instead of the default delimiter when needed.

Example with multiple separate SQL statements:

~~~sql
--liquibase formatted sql

--changeset audit-team:20261119-006 splitStatements:true
CREATE TABLE audit_event (
    id BIGINT PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL
);
CREATE INDEX idx_audit_event_type ON audit_event (event_type);

--rollback DROP INDEX idx_audit_event_type;
--rollback DROP TABLE audit_event;
~~~

When two statements must run separately, verify that the parser splits them properly and that the driver supports each statement. Statement splitting can rely on semicolons or delimiters recognized by Liquibase.

### 10.1. PostgreSQL Function Containing Semicolons

Example PL/pgSQL containing multiple semicolons inside the function body:

~~~sql
--liquibase formatted sql

--changeset reporting-team:20261119-007 dbms:postgresql splitStatements:false runOnChange:true
CREATE OR REPLACE FUNCTION normalize_customer_email(input_email TEXT)
RETURNS TEXT
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN lower(trim(input_email));
END;
$$;

--rollback DROP FUNCTION normalize_customer_email(TEXT);
~~~

Here, **splitStatements:false** stops Liquibase from splitting the function on internal semicolons. Inspect the final SQL sent to the JDBC driver and verify syntax against your PostgreSQL version.

Some DBMSs or CLI tools use keywords like **GO**, slashes, or client-specific delimiters. Those tokens are not always valid SQL understood by JDBC drivers. If a project sets **endDelimiter:GO**, verify how Liquibase handles or strips the delimiter; never assume you can copy a script verbatim from a database console into Liquibase without adjustments.

### 10.2. Checking SQL When Changing Delimiters

Before running update:

1. Determine how many actual statements must be sent to the driver.
2. Check whether the delimiter appears inside string literals, comments, or procedure bodies.
3. Choose splitStatements and endDelimiter appropriate for the driver and DBMS.
4. Run **update-sql** to inspect the SQL Liquibase produces.
5. Test on a development database running the same DBMS version.
6. Check rollback SQL as well if the changeset has a complex rollback.

Changing the delimiter on an already-deployed changeset can also affect how Liquibase parses SQL; do not casually modify settings on released files.

## 11. Transactions and the runInTransaction Directive

By default, Liquibase attempts to execute each changeset within a transaction when supported by the DBMS. However, not all DDL across all DBMSs can be rolled back by a transaction, and some operations must execute outside a transaction.

For example, PostgreSQL requires **CREATE INDEX CONCURRENTLY** to run outside a transaction block:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-008 dbms:postgresql runInTransaction:false
CREATE INDEX CONCURRENTLY idx_customer_email_concurrent
ON customer (email);

--rollback DROP INDEX CONCURRENTLY idx_customer_email_concurrent;
~~~

This example illustrates a case requiring DBMS-specific transaction settings; verify your Liquibase version, PostgreSQL version, and specific rollback behavior before applying.

**Risks of runInTransaction:false:** if a changeset contains multiple statements and a later statement fails after an earlier one succeeded, the database can be left in a partially applied state while Liquibase metadata is not recorded as expected. Therefore:

- Prefer a single verifiable operation per non-transactional changeset.
- Understand the DBMS's auto-rollback behavior for that specific operation.
- Prepare checks to inspect object state after failures.
- Design controlled recovery steps or corrective migrations.
- Never assume DATABASECHANGELOG always reflects half-completed work when transactions are disabled or DDL auto-commits.

## 12. Including Formatted SQL in a Root Changelog

A project can use a YAML/XML/JSON file as its root changelog and include formatted SQL files. This keeps execution ordering explicit while letting the database team write SQL directly.

Illustrative layout:

~~~text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      releases/
        2026/
          11/
            001-create-customer.sql
            002-create-customer-summary-view.sql
~~~

Root changelog content:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/11/001-create-customer.sql
      relativeToChangelogFile: true

  - include:
      file: releases/2026/11/002-create-customer-summary-view.sql
      relativeToChangelogFile: true
~~~

Each child SQL file must have a valid header and changeset markers. A `.sql` file without markers does not automatically become formatted SQL just because of the **.sql** extension.

Some Liquibase versions also support include/includeAll directly inside formatted SQL changelogs; support and syntax vary across versions. To avoid surprises across heterogeneous environments, a YAML/XML/JSON root changelog with explicit includes is easier to review.

### Why Do Include Paths Matter?

The path recorded in FILENAME of DATABASECHANGELOG can depend on how Liquibase resolves the source file and logicalFilePath. Changing the path of a released file, altering how an include path is written, or changing classpath layout requires checking whether changeset identity still matches existing history.

For already-deployed files, keeping verified paths unchanged is the most controllable maintenance practice.

## 13. Running Formatted SQL via Liquibase CLI

Suppose the root changelog is **db/changelog/db.changelog-master.yaml** and connection settings are supplied via CLI properties or deployment environment.

Core commands:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

Meaning:

- **validate** checks the changelog against supported parser/validator rules.
- **status --verbose** shows which changesets have not yet been recorded on the target database under the current configuration.
- **update-sql** previews the planned SQL before applying.
- **update** applies the pending changesets and records history upon success.

CLI flag syntax may differ across Liquibase versions; consult documentation for the exact running version. Commands connecting to the target database must use the proper URL, user, password, driver, and schema. In production, never pass secrets in ways that get captured in shell history or CI logs.

### 13.1. Checking History After update

You can run a read-only SQL query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

If using a dedicated metadata schema, add the appropriate schema prefix when querying. Rows in this table show which changesets Liquibase has recorded. This is historical evidence, though it does not prove the database was never altered manually afterward.

### 13.2. Checking Rollback

In a test environment, verify that the rollback directive generates valid SQL per your Liquibase version and DBMS rules. If using tags, you can preview rollback to a tag with the corresponding command, then test against representative data. Never execute a rollback solely because a **--rollback** line exists without understanding what data may be deleted or how dependent state will change.

## 14. Integration with Spring Boot

When Spring Boot includes the Liquibase dependency, the application can execute changelogs during startup if Liquibase is enabled.

Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-dev.internal:5432/orders_dev
    username: orders_migrator
    password: "<inject-at-runtime>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
~~~

The root changelog includes the formatted SQL files. Spring Boot can reuse the application datasource or configure a dedicated Liquibase connection depending on architecture. If the migration account differs from the runtime account, thoroughly verify Liquibase's connection configuration and privileges.

In CI/CD, a release workflow can:

1. Pull the exact changelog artifact from a reviewed source commit.
2. Verify the target environment's driver, URL, schema, contexts, and labels.
3. Run validate and export the expected SQL.
4. Assess data, transaction, and rollback risks.
5. Run update via the approved deployment mechanism.
6. Verify objects, data, and DATABASECHANGELOG post-migration.
7. Retain logs and deployment IDs for auditing if needed.

Never edit already-executed formatted SQL between staging and production. Instead, release an immutable artifact and supply environment-specific endpoints and intentional filters per environment.

## 15. Common Errors When Writing Formatted SQL

| Symptom | Common Cause | How to Investigate |
|---|---|---|
| Liquibase does not recognize file as formatted SQL | Missing, misspelled, or misplaced header | Check line 1, encoding, and exact header syntax |
| SQL not recorded as expected | Missing or malformed --changeset marker | Check author:id pair and marker boundaries |
| Update reports checksum mismatch | Content of an executed changeset was modified | Compare with previously deployed artifact; prefer a new changeset |
| Old migration appears pending after file rename | FILENAME in changeset identifier changed | Compare ID, AUTHOR, FILENAME, and logicalFilePath |
| Stored procedure split incorrectly at semicolons | Inappropriate splitStatements/delimiter | Inspect update-sql; fix on a new changeset or before release |
| SQL runs in console but fails over JDBC | Console handles custom delimiters or client commands | Separate genuine SQL from client-tool commands |
| Changeset does not run in staging | Context, label, or dbms filter mismatch | Verify filter values and runtime environment |
| Table already exists yet changeset tries to create it | Changelog moved, history mismatch, or missing precondition | Compare DATABASECHANGELOG with actual schema |
| EXECTYPE is MARK_RAN yet no new table exists | Precondition allowed marking ran without running SQL | Inspect onFail/onError and initial state |
| Rollback fails or loses data | Incompatible rollback SQL or missing data strategy | Check rollback-sql, dependencies, and test on a DB copy |
| Non-transactional changeset fails midway | One statement applied while another failed | Review logs, compare schema/data, and design recovery steps |
| Password appears in logs | Secret passed via command line or SQL statement | Move secret to a proper secret management mechanism |

When errors occur, avoid editing DATABASECHANGELOG directly or clearing checksums just to pass checks. Identify what Liquibase recorded, the actual database state, how the released file differs from current files, and whether a corrective changeset or recovery procedure is needed.

## 16. Hands-on Exercise: Creating Two Formatted SQL Changesets

**Scenario:** An ordering system uses PostgreSQL, Spring Boot, and Liquibase. You need to create the **order_note** table and add an index for querying by **order_id**. Both changes must have clear identifiers, descriptions, and rollback SQL.

Create a formatted SQL changelog file, such as **20261119-001-order-note.sql**, with the following content:

~~~sql
--liquibase formatted sql

--changeset orders-team:create-order-note-001 dbms:postgresql
--comment: Create order note table
CREATE TABLE order_note (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    note_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

--rollback DROP TABLE order_note;

--changeset orders-team:create-order-note-index-002 dbms:postgresql
--comment: Add index to search notes by order
CREATE INDEX idx_order_note_order_id ON order_note (order_id);

--rollback DROP INDEX idx_order_note_order_id;
~~~

### 16.1. Explaining the Order

The table-creation changeset must precede the index-creation changeset because the index depends on the table. When rolling back multiple changesets, ensure rollback scope and order align with dependent objects. If the deployed migration already holds real data in **order_note**, rolling back table creation drops the table and data; evaluate this risk according to release policy.

### 16.2. Registering in the Root Changelog

YAML example:

~~~yaml
databaseChangeLog:
  - include:
      file: releases/2026/11/20261119-001-order-note.sql
      relativeToChangelogFile: true
~~~

The include path must match the actual file location and remain stable after deployment. This root changelog is a standalone example; learners should not modify the root file of an existing production system to complete the exercise.

### 16.3. Verification Steps

On a development database:

1. Verify the connection targets the right database and schema.
2. Run validate to check changelog syntax.
3. Run status --verbose to observe two pending changesets.
4. Run update-sql and verify the CREATE TABLE, CREATE INDEX sequence.
5. Run update after review.
6. Query DATABASECHANGELOG to confirm two rows with expected ID, AUTHOR, and FILENAME.
7. Re-run status to confirm they are no longer pending when no other changes exist.
8. Inspect rollback SQL or test rollback on a disposable test database and verify data impact.

This exercise demonstrates how one SQL file can hold multiple independent changesets, each with its own history and rollback.

## 17. Self-Check Questions

**Question 1.** Can **--liquibase formatted sql** be replaced with a comment like **-- file SQL migration**?

No. The header uses specific syntax so Liquibase recognizes formatted SQL. Ordinary comments only convey information to human readers.

**Question 2.** Are two changesets with the same ID and author in two different files necessarily the same changeset?

No. Identity also depends on FILENAME or logicalFilePath. If the same file is loaded through a different path, history discrepancies can occur.

**Question 3.** Why might a stored procedure containing internal semicolons require splitStatements:false?

Because a naive semicolon-based statement splitter can break the procedure/function body apart. Always verify output with update-sql and test on the actual DBMS.

**Question 4.** Do contexts and labels select which database Liquibase connects to?

No. They filter changesets after the connection is configured. The target database is selected via the JDBC URL and connection properties.

**Question 5.** Can runOnChange:true be treated as a blanket permission to edit any old changeset?

No. This attribute is meant for changes safely designed to re-run per Liquibase rules, such as replacing views or procedures. For one-time table creations, column additions, or data migrations, write a new changeset.

**Question 6.** Does having a --rollback directive guarantee data rollback is safe?

No. Liquibase only knows the declared reversal statement. The author must still verify correctness, potential data loss, and dependencies on the actual DBMS.

## 18. Checklist When Reviewing Formatted SQL

- [ ] File begins with a valid **--liquibase formatted sql** header.
- [ ] Every change has a clear **--changeset author:id** marker.
- [ ] ID, author, file name, and path follow a stable convention.
- [ ] SQL syntax matches the target DBMS version.
- [ ] Each changeset has a clear enough scope for independent review.
- [ ] dbms, contextFilter/context, and labels attributes are properly used.
- [ ] runOnChange or runAlways is only used for analyzed repeatable behavior.
- [ ] Preconditions verify assumptions and have appropriate onFail/onError settings.
- [ ] splitStatements, endDelimiter, and runInTransaction are verified when SQL is complex.
- [ ] Rollback or recovery plan matches schema and data realities.
- [ ] Released changesets are not arbitrarily renamed, moved, or edited.
- [ ] validate and update-sql succeed on the representative tooling/DBMS.
- [ ] Pending changesets and DATABASECHANGELOG history have been checked.
- [ ] Pipeline uses the right endpoint, privileges, and secrets per environment.
- [ ] The changelog artifact remains immutable across staging and production deployments.

Formatted SQL combines direct control over SQL statements with Liquibase's changeset management mechanism. By using proper headers, markers, directives, and history discipline, development teams can integrate raw SQL into verified migration pipelines while retaining traceability over who authored each change, which changes have run, which remain pending, and how to respond if deployment fails.
