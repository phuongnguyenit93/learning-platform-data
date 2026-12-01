
# Filtering Changesets by Database Management System Using dbms in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. A project may run on PostgreSQL, MySQL, MariaDB, Oracle, SQL Server, or multiple different database management systems. Some migrations can use relatively platform-independent change types, while many operations require SQL syntax or capabilities specific to a single DBMS. The **dbms** attribute on a changeset specifies which database management system is allowed to run that change.

This lesson in the **Execution Filters** chapter focuses on selecting changesets with dbms, combining dbms with other filters, accurately reading DATABASECHANGELOG state, and verifying migrations on each database type. The goal is to write changelogs that can be deployed in a controlled manner across multiple DBMSs without accidentally executing SQL on the wrong DBMS, skipping required schema changes, or introducing hard-to-detect discrepancies across environments.

## 1. The Problem: Same Application, Different SQL per DBMS

Consider a customer management application. The customer table and email column can be created via standard Liquibase change types. However, an operation that creates an index with specialized options might not share the same SQL statement across PostgreSQL and MySQL.

For example, PostgreSQL supports the syntax:

~~~sql
CREATE INDEX IF NOT EXISTS idx_customer_email
ON customer (email);
~~~

A commonly used form on MySQL is:

~~~sql
CREATE INDEX idx_customer_email
ON customer (email);
~~~

The syntax, index existence check conditions, locking behavior, and rollback are not completely identical. Sending a statement understood only by PostgreSQL to MySQL can cause the migration to fail during actual execution. Conversely, skipping the migration entirely on MySQL when the application still needs an equivalent index can cause the system to diverge in performance or functionality.

Liquibase addresses this in two ways:

1. **Prefer generic change types** such as createTable, addColumn, and createIndex when the tool can translate them into appropriate SQL for the target DBMS.
2. **Use dbms to split changesets** when DBMS-specific SQL, features, or deployment approaches are genuinely required.

Importantly, dbms only helps **select the matching changeset**. It does not automatically translate a PostgreSQL statement into a MySQL statement, nor does it prove that two change branches produce equivalent schemas.

## 2. How Does the changeset dbms Attribute Work?

The **dbms** attribute is a changeset selection condition based on the database type that Liquibase identifies from the active connection.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-pg-only
      author: schema-team
      dbms: postgresql
      comment: Run a specialized operation for PostgreSQL
      changes:
        - sql:
            sql: SELECT 1
~~~

In this illustrative example, the changeset is evaluated for execution when the current connection is identified by Liquibase as PostgreSQL. If connected to MySQL, the changeset is not executed because it does not match the dbms filter.

The logic can be illustrated as:

~~~text
Read changeset
      |
      v
Identify DBMS from current database connection
      |
      v
Does dbms value allow this DBMS?
      |                   |
     Yes                 No
      |                   |
      v                   v
Evaluate remaining    Skip changeset
conditions and        on this run
history
      |
      v
If eligible and pending:
execute change, record history
~~~

This diagram is a conceptual model for learning, not an exact description of the internal call order inside Liquibase. A changeset is also affected by context, label, precondition, execution history state, checksum, runOnChange, or runAlways.

**Key takeaway:** the dbms attribute resides in the changelog; the DBMS is determined by Liquibase from the **actual database the process is connecting to**. Application profile names or environment names such as dev, staging, or prod do not directly determine the DBMS type.

## 3. Common dbms Values

DBMS names must match the names supported by the project's Liquibase version and database extensions. Some common values include:

| DBMS | Illustrative Value | Notes |
|---|---|---|
| PostgreSQL | postgresql | Useful for SQL involving JSONB, partial indexes, and PostgreSQL features |
| MySQL | mysql | Distinguished from MariaDB when Liquibase identifies them separately |
| MariaDB | mariadb | Verify capabilities and syntax specific to the MariaDB version |
| Oracle Database | oracle | Pay attention to data types, sequences, DDL, and transaction specifics |
| Microsoft SQL Server | mssql | T-SQL syntax, indexes, and data types have specific differences |
| H2 | h2 | Often used in testing, not representative of all production DBMSs |
| SQLite | sqlite | Many ALTER TABLE operations and constraints have specific limitations |
| DB2 | db2 | Check the DB2 variant and capabilities supported by the Liquibase version |

This table is not an exhaustive list. For a new database, an uncommon JDBC-compatible database, or an additional extension, you must confirm the recognized identifier supported by the Liquibase version in use.

Do not assume that MySQL, MariaDB, and a MySQL-compatible database management system share the same dbms value. Always verify against the **exact product and version** that the environment will run.

## 4. dbms Syntax in YAML

### Single DBMS

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-02-pg-index
      author: schema-team
      dbms: postgresql
      comment: Use index syntax suitable for PostgreSQL
      changes:
        - sql:
            sql: >-
              CREATE INDEX IF NOT EXISTS idx_customer_email
              ON customer (email)
      rollback:
        - sql:
            sql: DROP INDEX IF EXISTS idx_customer_email
~~~

The dbms attribute is at the same level as id, author, and changes. It applies to the **entire changeset**. If only one step in a changeset uses specialized SQL, consider splitting that step into a separate changeset rather than forcing an entire group of generic operations to run on only one DBMS.

### Multiple DBMSs in One Expression

If the same operation is suitable for both PostgreSQL and MySQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-pg-or-mysql
      author: schema-team
      dbms: "postgresql,mysql"
      comment: Operation applies only to PostgreSQL or MySQL
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: external_code
                  type: varchar(64)
~~~

A comma-separated list means the changeset can be selected when the DBMS matches any of the listed values. In YAML, enclose the string in quotes to ensure consistent parsing.

**Design note:** this example only illustrates filter syntax. If external_code is a core column needed by the application on every DBMS, restricting the change to two DBMSs without a plan for the other DBMSs will create an inconsistent schema.

### Negation

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-04-except-oracle
      author: schema-team
      dbms: "!oracle"
      comment: Run on supported DBMSs, except Oracle
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: source_system
                  type: varchar(40)
~~~

An exclamation mark prefix indicates negation. In YAML, wrap values like **"!oracle"** in quotes; an unquoted exclamation mark can be interpreted by YAML as a tag directive.

**Negation is not a safe allowlist:** writing !oracle allows the changeset to be selected even on a new DBMS the team has never tested. For product-specific SQL, prefer an **explicit allowlist** such as postgresql,mysql when the team has a clearly defined set of supported DBMSs.

### all and none

Two common special values are:

- **all**: allows every DBMS type that Liquibase is working with; in normal cases, dbms can also be omitted completely.
- **none**: does not select the changeset for execution on any DBMS.

Do not misuse none to hide unready migrations in a production changelog. A disabled changeset can cause confusion about release status. If a change is not ready, keep it out of the release branch or clearly manage the plan for bringing it into the master changelog.

## 5. dbms Syntax in XML and Formatted SQL

The DBMS selection principle does not depend on whether a project uses YAML, XML, or formatted SQL, though the attribute placement differs.

### XML changelog

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261119-05-pg" author="schema-team" dbms="postgresql">
        <comment>Create index using PostgreSQL-compatible syntax.</comment>
        <sql>
            CREATE INDEX IF NOT EXISTS idx_customer_email
            ON customer (email);
        </sql>
        <rollback>
            <sql>DROP INDEX IF EXISTS idx_customer_email;</sql>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

In XML, dbms is an attribute of the changeSet element. The structure must be validated against the active Liquibase version and XSD; the example above does not replace testing actual DBMS compatibility.

### Formatted SQL

~~~sql
--liquibase formatted sql

--changeset schema-team:20261119-06-pg dbms:postgresql
--comment: Create email index when deploying on PostgreSQL.
CREATE INDEX IF NOT EXISTS idx_customer_email
ON customer (email);

--rollback DROP INDEX IF EXISTS idx_customer_email;
~~~

In formatted SQL, the dbms condition is placed on the **--changeset** line. When using dialect-specific SQL, declare a rollback appropriate for that DBMS and verify marker syntax against the Liquibase version.

Simply adding a plain SQL comment such as **-- PostgreSQL only** does not create a filter. Liquibase must receive a valid dbms attribute in the changeset definition.

## 6. Prefer Generic Change Types Before Using dbms

If a migration can be expressed using an abstract Liquibase change type, that approach is usually easier to maintain than maintaining two similar SQL snippets.

For example, creating a simple index:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-07-customer-email-index
      author: schema-team
      comment: Speed up customer lookup queries by email
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
      rollback:
        - dropIndex:
            tableName: customer
            indexName: idx_customer_email
~~~

In this example, there is no dbms attribute. Liquibase can generate suitable DDL for supported DBMSs for the createIndex change type. However, change type compatibility does not mean performance, locking, or rollback behavior are identical across database management systems. You must still inspect the generated SQL.

When is dbms needed? Some reasonable scenarios include:

- Creating a specialized index type such as a partial index or using DBMS-dependent online/concurrent options.
- Using specific data types or features such as JSONB, custom functions, or dialect-specific stored procedures.
- Running a data step using a specific SQL dialect to optimize on one DBMS.
- Implementing different DDL options to achieve the same schema goal.
- Skipping an operation that one DBMS does not support, **after** identifying an alternative and verifying equivalence.

If an operation changes data semantics or core constraints, you should not simply skip it on one DBMS and treat the outcomes as identical.

## 7. Designing PostgreSQL and MySQL Branches for the Same Goal

Suppose the customer table already has an email column and the team wants to add an index with the same name on PostgreSQL and MySQL. The two SQL statements differ slightly, so they can be separated into two changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-08-create-email-index-pg
      author: schema-team
      dbms: postgresql
      comment: Create email index on PostgreSQL, using IF NOT EXISTS
      changes:
        - sql:
            sql: >-
              CREATE INDEX IF NOT EXISTS idx_customer_email
              ON customer (email)
      rollback:
        - sql:
            sql: DROP INDEX IF EXISTS idx_customer_email

  - changeSet:
      id: 20261119-09-create-email-index-mysql
      author: schema-team
      dbms: mysql
      comment: Create email index using MySQL syntax
      changes:
        - sql:
            sql: >-
              CREATE INDEX idx_customer_email
              ON customer (email)
      rollback:
        - sql:
            sql: DROP INDEX idx_customer_email ON customer
~~~

On PostgreSQL, only the changeset with dbms: postgresql is selected. On MySQL, only the changeset with dbms: mysql is selected. Although the two changesets have different ids, they express the same **design goal**: creating the idx_customer_email index.

| DBMS | Changeset Evaluated to Run | Filtered-Out Changeset |
|---|---|---|
| PostgreSQL | 20261119-08-create-email-index-pg | 20261119-09-create-email-index-mysql |
| MySQL | 20261119-09-create-email-index-mysql | 20261119-08-create-email-index-pg |
| MariaDB | Supported branch must be declared and verified | Do not assume the MySQL branch is selected automatically |
| Oracle | No corresponding branch in the example | Neither is sufficient for the index goal |

This approach separates SQL, preconditions, and rollback per DBMS. However, it also introduces **maintenance cost**: one logical goal has multiple changesets and each branch must be tested. If the generic createIndex already meets requirements, prefer the generic version from the previous section.

For example, using PostgreSQL **IF NOT EXISTS** does not guarantee that an existing index has the exact desired columns or options: if an index with the same name already exists with a different definition, the migration may not fix that structure. You must inspect the actual schema after running.

## 8. How Does the dbms Filter Differ from the dbms Precondition?

Liquibase can check the DBMS via the **changeset dbms attribute** or via a **dbms precondition**. These two mechanisms are not completely equivalent.

### Approach A: Changeset dbms Attribute

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-10-pg-only
      author: schema-team
      dbms: postgresql
      changes:
        - sql:
            sql: SELECT 1
~~~

When the DBMS does not match, the changeset is excluded from the execution set for that update run. Typically, it is **not recorded as an executed changeset** in DATABASECHANGELOG on the excluded DBMS solely because the dbms attribute did not match.

### Approach B: Precondition Checking DBMS

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-11-require-pg
      author: schema-team
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - sql:
            sql: SELECT 1
~~~

If the precondition fails, **onFail** dictates the response. With HALT, Liquibase stops the update rather than silently skipping the changeset. Other options such as WARN, CONTINUE, or MARK_RAN carry different operational meanings and must be reviewed carefully according to precondition scope and Liquibase version.

| Criterion | changeset dbms | preConditions dbms |
|---|---|---|
| Question | Which DBMS is this changeset intended for? | Does the DBMS state satisfy a mandatory condition? |
| DBMS mismatch | Changeset is not selected to run | Executes behavior according to onFail |
| Can actively halt migration? | Not a mandatory error-reporting mechanism on mismatch | Yes, for example onFail: HALT |
| When to use? | Selecting change branches per DBMS | Proving safety conditions or halting if the environment is incompatible |
| History | A mismatch is not equivalent to an execution | MARK_RAN can record status as an explicit choice |

If an application **must** run on PostgreSQL and has no alternative for other DBMSs, using dbms: postgresql alone could cause all operations to be skipped on a misconfigured MySQL database. When that scenario should fail the deployment, a precondition at the appropriate scope with HALT or a pipeline guard should be considered.

Do not use MARK_RAN just to make the status appear deployed when the database does not actually have the expected schema.

## 9. Distinguishing dbms from context and label

A changeset can use multiple selection mechanisms:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-12-pg-reporting
      author: reporting-team
      dbms: postgresql
      context: "@reporting"
      labels: report-index
      comment: Optimize reporting queries only when running on PostgreSQL with matching context
      changes:
        - sql:
            sql: >-
              CREATE INDEX IF NOT EXISTS idx_customer_email_report
              ON customer (email)
~~~

Each attribute has a different responsibility:

| Attribute | Question It Addresses |
|---|---|
| dbms | Which database type is the current connection using? |
| context or contextFilter | Which execution contexts are allowed to select this change? |
| labels | Which labels belong to this changeset for label filter selection? |
| preConditions | Does the actual database satisfy safety conditions? |
| runOnChange/runAlways | Once recorded, under what rules can/should the changeset run again? |

All selection conditions must be **satisfied together** for a changeset to execute under the configuration of a given run. They must not be used interchangeably: dbms cannot replace environment context, context does not prove the DBMS is correct, and preconditions do not replace valid migration dependency design.

In particular, a normal context **does not automatically ensure a changeset is skipped when no context filter is passed**; in some ways of running Liquibase, if no filter is supplied, changesets with a context are still evaluated. Context syntax requiring the @ prefix is an organizational convention that must be verified against the Liquibase version. For production, pipelines must pass explicit filters and review the planned SQL set.

## 10. dbms Does Not Replace Database Version Control

The postgresql filter identifies the **PostgreSQL DBMS family**, but it does not mean every PostgreSQL version supports the exact same syntax or options.

For instance, a statement might use a feature introduced only in a specific PostgreSQL version. Setting dbms: postgresql only resolves the DBMS type; it **does not automatically check the minimum version**.

When a version-dependent feature is required:

1. Identify the minimum supported DBMS version in product documentation.
2. Provision test environments with both the lowest supported version and the target version.
3. Generate the planned SQL, then test-run the migration on the real DBMS.
4. If needed, add a precondition or verify the database version during release preparation, using mechanisms supported by your Liquibase version and DBMS.
5. Have an alternative SQL plan or enforce a constraint requiring a database upgrade before deployment.
6. Document compatibility conditions clearly in the release record.

This also applies to MariaDB versus MySQL, Oracle versions, SQL Server, and database-specific extensions. Do not treat dbms as a complete compatibility test matrix.

## 11. DBMS-Specific SQL and Transaction/Rollback Behavior

Different DBMSs may provide different lock management or DDL-in-transaction capabilities. When using custom SQL, changesets must be designed around the behavior of the target DBMS.

For example, PostgreSQL allows creating an index **CONCURRENTLY** in many scenarios to reduce certain types of blocking, but this statement **cannot run inside a transaction block**. For a specialized changeset, an illustrative configuration is:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-13-pg-concurrent-index
      author: schema-team
      dbms: postgresql
      runInTransaction: false
      comment: >-
        Create index concurrently to reduce impact on actively queried table.
        Run only on PostgreSQL, outside a transaction.
      changes:
        - sql:
            sql: >-
              CREATE INDEX CONCURRENTLY IF NOT EXISTS
              idx_customer_email_online ON customer (email)
      rollback:
        - sql:
            sql: >-
              DROP INDEX CONCURRENTLY IF EXISTS
              idx_customer_email_online
~~~

This example requires testing on an appropriate PostgreSQL version and verifying syntax support in Liquibase and the driver. **runInTransaction: false** alters atomicity: if a changeset contains multiple statements and only some succeed, the database can be left in a partial state. For operations of this kind, keep changesets small, plan for detecting invalid index objects, and maintain a recovery runbook.

Rollback is not merely having a rollback section in YAML; it must actually be tested against the DBMS and data. Some DDL statements auto-commit or do not roll back as desired. Do not equate Liquibase's ability to generate rollback statements with the ability to fully restore all data after deployment.

When there are two SQL branches serving the same goal across different DBMSs, write a dedicated rollback tailored to each branch. A PostgreSQL rollback SQL statement may be meaningless on MySQL, or vice versa.

## 12. DBMS Filter and DATABASECHANGELOG History

Each database has its own Liquibase history table, defaulting to **DATABASECHANGELOG**, which records executed changesets or changesets recorded under special mechanisms. The current changelog is compared against the history in the exact connected database.

Consider a master changelog with three changesets:

| ID | dbms Condition | Role |
|---|---|---|
| 001-create-customer | No dbms declared | Create shared table |
| 002-pg-index | postgresql | Optimize PostgreSQL index |
| 003-mysql-index | mysql | Optimize MySQL index |

After running on PostgreSQL, the history may contain 001 and 002. Changeset 003 is filtered out due to DBMS mismatch and therefore **does not necessarily have a record in DATABASECHANGELOG**. On MySQL, the history may contain 001 and 003.

This means:

- You must not expect every database to have an **identical list of IDs in DATABASECHANGELOG** when a changelog intentionally branches by DBMS.
- You must reconcile the changesets **expected on each DBMS** against the history and actual schema.
- A filter mismatch is neither equivalent to a rollback nor equivalent to a successful execution.
- If a system later switches DBMS, you cannot rely on the old history to assume that changesets specific to the new DBMS have already been applied.
- A real database can be modified outside Liquibase, so the history alone does not prove the schema has zero drift.

Commonly seen columns such as ID, AUTHOR, FILENAME, MD5SUM, DATEEXECUTED, and EXECTYPE help trace recorded content. However, history also depends on the **id + author + filename/logicalFilePath** identifier. Do not edit the id or author or move already-deployed changelog files without preserving the logical identifier and verifying against a database with existing history.

## 13. Does the dbms Filter Prevent Checksum Mismatches?

Do not use dbms as a way to bypass changeset immutability rules. Liquibase calculates checksums from changeset content according to the tool version and compares them against recorded history.

Suppose 002-pg-index has already run on PostgreSQL. After production has recorded the changeset, editing the SQL in 002 and re-running can trigger a checksum mismatch even though dbms: postgresql still matches. The standard solution is to create a new changeset to adjust the index or fix the bug.

Similarly, if a changeset has already run on PostgreSQL and a developer later adds dbms: mysql to the old changeset, unexpected history and behavior can result. Changing the execution scope of an already-released migration must be evaluated separately rather than assumed to be a harmless metadata edit.

The runOnChange and runAlways attributes allow certain changesets to be designed to re-run according to Liquibase rules. They serve use cases like view or stored procedure definitions, and are **not** a general mechanism for silently editing table-creation or data-migration changesets that have already run.

Safe convention: **once a changeset has been applied in a shared environment, treat it as immutable; create an additional changeset for any new functional or schema change**.

## 14. Strategies for Managing One Changelog Across Multiple DBMSs

Teams can choose from three common organizational approaches.

### Strategy A: Shared Changelog with Platform-Independent Change Types

Use only change types supported by Liquibase across all project DBMSs, avoiding dbms unless truly necessary. This is the preferred approach when the logical schema is identical.

~~~text
master changelog
  - create-customer.yaml
  - add-customer-status.yaml
  - create-customer-index.yaml
~~~

Pros: fewer branches, simpler reviews, easy to verify schema equivalence. Cons: some DBMS-specific features cannot be fully expressed.

### Strategy B: One Changelog with Shared Changes and Explicit dbms Branches

~~~text
master changelog
  - 001-common-create-customer.yaml
  - 002-postgresql-create-special-index.yaml  (dbms: postgresql)
  - 003-mysql-create-index.yaml               (dbms: mysql)
  - 004-common-add-status.yaml
~~~

Pros: unified source history, specialized branches have clear goals. Cons: increased changeset count, requires a test matrix and verification of logical schema equivalence per DBMS.

### Strategy C: Changelogs Split by DBMS, Coordinated at Entry Point

You can maintain a separate group of changelogs for PostgreSQL and another for MySQL, then organize a master or pipeline selection based on a reviewed design. This approach requires a very clear contract on the source of truth, execution order, and schema target to avoid drifting into two inconsistent migration systems.

Do not choose a strategy merely because it makes files shorter to write. Consider the number of supported DBMSs, amount of dialect-specific SQL, rollback complexity, maintenance overhead, and automated testing capability.

## 15. Verifying dbms in Spring Boot and CI/CD

A Spring Boot application can configure Liquibase as follows:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

The connection URL selects the target database, and Liquibase identifies the DBMS type through that connection. If staging uses PostgreSQL but production is misconfigured to point to MySQL, the dbms filter may choose an entirely different branch. Therefore, do not check only the environment name; verify the actual DBMS type, host, database/schema, and version.

Migrations can be separated into a dedicated job using the CLI, Maven plugin, or Gradle plugin in the pipeline. Regardless of how it runs, CI/CD should:

1. Pin compatible versions of Liquibase, JDBC drivers, and JDK.
2. Use the exact same master changelog from a reviewed artifact or revision.
3. Retrieve URLs and credentials from a secret store; never write passwords into changelogs or logs.
4. Verify that the current DBMS matches the DBMS declared in the environment configuration.
5. Run validate, inspect status, and generate updateSQL using the exact target DBMS configuration.
6. Verify the presence of mandatory changesets and the absence of SQL from other branches.
7. Run update on a test database with the matching DBMS and version.
8. Verify schema, data, and DATABASECHANGELOG after execution.
9. Promote only verified artifacts to the next environment.

**H2 does not replace PostgreSQL/MySQL testing.** An integration test suite using H2 may skip changesets marked dbms: postgresql and fail to catch PostgreSQL SQL syntax errors. If the system supports multiple DBMSs, a real test database is needed for each critical branch.

## 16. Workflow for Confirming Which Changesets Will Run

To catch misconfigured filters before execution, you can use the Liquibase commands appropriate to your project version:

~~~text
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

Command names and how connection options are passed may vary across CLI or plugin versions; what matters is that **validate/status/update-sql must run against the same connection, changelog, and filters** as the intended update.

A review workflow:

**Step 1 — Check the connection.** Confirm DBMS type, database, and schema. Avoid logging credentials.

**Step 2 — Read the changelog.** List changesets without dbms and changesets restricted to each DBMS. Identify mandatory changesets for the application's logical schema.

**Step 3 — Validate.** Check structure and how Liquibase parses the changelog; this is not yet proof that the SQL will execute cleanly.

**Step 4 — Status.** Inspect pending changesets for the connection and filters. Do not assume all changesets absent from status have already run; they may also have been excluded by a filter.

**Step 5 — update-sql.** Generate the planned SQL. For example, on PostgreSQL there must be no DDL intended only for MySQL. Check index names, data types, and change order as well.

**Step 6 — Execute on a test instance.** Run update on the corresponding DBMS, confirm the final schema, and test application behavior.

**Step 7 — Reconcile history.** Query DATABASECHANGELOG to verify that changesets for the right DBMS have been recorded.

**Step 8 — Test upgrades.** In addition to a fresh database, use a database with prior migration history to ensure there are no issues from already-executed changesets and incremental changes.

Do not run the update command on production merely to test whether the dbms filter works.

## 17. Example History Query by DBMS Branch

Suppose a changelog has two index-creation changesets for PostgreSQL/MySQL. After updating on PostgreSQL, you can query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
WHERE ID IN (
    '20261119-08-create-email-index-pg',
    '20261119-09-create-email-index-mysql'
)
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

The expected result on PostgreSQL is that the PostgreSQL changeset is recorded if it actually executed or was recorded via an intentional mechanism; the MySQL changeset has no record due to the DBMS filter. On MySQL, the opposite is expected.

A missing row in DATABASECHANGELOG alone does not prove a changeset was excluded by dbms. It might also not have been included, might have been filtered by context/label, might have a precondition, or the update might not have happened yet. Reconcile Liquibase logs, changelog revision, and planned SQL.

If an organization has multiple databases and schemas, connect to the exact DB containing the history table; Liquibase can be configured with a table name or schema different from the default.

## 18. Common Mistakes with dbms

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| PostgreSQL changeset does not run | Connection is not actually PostgreSQL or dbms value does not match | Check URL, actual DBMS product, logs, and filters |
| Changelog validates, but schema is missing a column | Core column placed inside a single-DBMS changeset | Move shared operation to a common changeset or create equivalent branches for remaining DBMSs |
| Running on MariaDB, but mysql branch does not run | DBMS is identified differently or version is incompatible | Verify how Liquibase identifies MariaDB and declare the proper branch |
| Wrong SQL dialect executes | Changeset lacks dbms, uses an overly broad DBMS list, or uses uncontrolled negation | Explicitly restrict supported DBMSs and test update-sql on each type |
| PostgreSQL error on CREATE INDEX CONCURRENTLY | Executed inside a transaction block | Check runInTransaction, statement count, and recovery mechanism |
| Index exists, but definition is wrong | SQL IF NOT EXISTS only checks whether the object name exists | Inspect actual schema and create an intentional corrective migration |
| dbms mismatch mistaken for already executed | Confusing a filter with MARK_RAN | Reconcile DATABASECHANGELOG and filter behavior |
| Works on H2, fails on production | SQL specific to PostgreSQL/MySQL was not executed by H2 | Test on the exact target DBMS type |
| Checksum mismatch after editing SQL | Modifying an already-deployed changeset | Create a new changeset and preserve history identifiers |
| Staging and production execute different branches | Two environments use different DBMS types or misconfigured connections | Verify configuration, support matrix, and artifacts |
| Switching DB from MySQL to PostgreSQL shows different pending migrations | Changelog has separate branches and history does not correspond | Plan a dedicated data migration/DBMS switch and verify the full schema |
| Rollback fails to run properly | Rollback SQL incompatible with DBMS or DDL cannot be reversed | Design rollback per branch and test on the real DBMS |

The hardest situation is usually not a syntax error, but a **migration legitimately skipped by a filter that is nonetheless required by the application**. Therefore, integration checks must prove the application has the necessary schema, not merely that Liquibase update returned exit code 0.

## 19. Hands-On Exercise: Supporting PostgreSQL and MySQL

Suppose the application needs a shared customer table and an email index on both DBMSs. Practice on **two independent test databases**, one PostgreSQL and one MySQL.

### Step 1 — Create the Shared Migration

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: schema-team
      comment: Create shared customer table for supported DBMSs
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
~~~

In this exercise, id is supplied by the application or an external mechanism, with autoIncrement not yet declared. For a real product, design appropriate key generation strategies, unique constraints, indexes, and data types; those elements are not automatically decided by this minimal example.

### Step 2 — Add Two Separate Migrations

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-email-index-postgresql
      author: schema-team
      dbms: postgresql
      comment: Create email index with PostgreSQL syntax
      changes:
        - sql:
            sql: CREATE INDEX IF NOT EXISTS idx_customer_email ON customer (email)
      rollback:
        - sql:
            sql: DROP INDEX IF EXISTS idx_customer_email

  - changeSet:
      id: 003-create-email-index-mysql
      author: schema-team
      dbms: mysql
      comment: Create email index with MySQL syntax
      changes:
        - sql:
            sql: CREATE INDEX idx_customer_email ON customer (email)
      rollback:
        - sql:
            sql: DROP INDEX idx_customer_email ON customer
~~~

Include the changeset files in the master changelog in the right order: create the table first, then create the index. This exercise simulates two dialect-specific approaches; in a simple project, generic createIndex remains the preferred option.

### Step 3 — Verify on PostgreSQL

Run validate, status, update-sql, and run update only on the test PostgreSQL DB after reviewing the SQL. Expected results:

- Changeset 001 is executed.
- Changeset 002 is selected and executed.
- Changeset 003 is filtered out due to dbms mismatch.
- The customer table and idx_customer_email index exist with the expected structure.
- DATABASECHANGELOG records 001 and 002 after they have executed.

### Step 4 — Verify on MySQL

Repeat on a fresh MySQL database. Expected results:

- Changeset 001 is executed.
- Changeset 002 is filtered out.
- Changeset 003 is selected and executed.
- The logical schema has the table and index serving the application matching the goal on PostgreSQL.
- DATABASECHANGELOG records 001 and 003.

### Step 5 — Test a Misconfigured dbms Declaration

On a new test database, intentionally set dbms: oracle for changeset 002 while connecting to PostgreSQL. Run status and update-sql, and observe that the PostgreSQL index-creation SQL does not appear from changeset 002. Reconcile against the required schema and note: **Liquibase does not report an error merely because a changeset is intentionally filtered out of the current DBMS**. A schema verification suite or mandatory changes checklist is how you catch the omission.

Afterward, restore the correct declaration before finishing the exercise. Do not modify files already deployed on shared databases; perform these experiments only on test databases and unreleased changelogs.

### Step 6 — Test Upgrading from an Existing State

Create a database at the previous version, run the shared changeset, then add the index changesets and run update. Compare the final state with a database built from scratch. This check catches ordering or data differences that testing only on a clean database might miss.

## 20. Checklist When Using dbms in a Release

- [ ] Accurately identified the set of DBMSs and versions supported by the product.
- [ ] Shared schema changes are expressed using generic change types where appropriate.
- [ ] Each specialized SQL change is scoped with dbms to the right DBMS type.
- [ ] Every mandatory schema target has an implementation for each supported DBMS.
- [ ] Broad DBMS negation is not used for syntax tested on only a few products.
- [ ] YAML/XML/formatted SQL syntax for dbms has been validated.
- [ ] Did not confuse the dbms filter with preconditions, contexts, or labels.
- [ ] Evaluated DBMS version compatibility and dependencies/extensions.
- [ ] Special DDL changesets have appropriate transaction/lock plans and rollbacks.
- [ ] Previously deployed changelogs have not had their content or identifiers modified.
- [ ] CI/CD verifies the actual DBMS, correct URL/schema, correct artifact, and secrets.
- [ ] Generated planned SQL on each target DBMS and reviewed execution branches.
- [ ] Tested on both an empty database and a database upgraded from the previous release.
- [ ] Inspected structure, data, and application behavior after migration.
- [ ] Reconciled DATABASECHANGELOG and accounted for intentionally filtered changesets.
- [ ] Have per-DBMS rollback or forward-fix plans when needed.

**Remember:** dbms helps Liquibase select changesets based on the database management system recognized from the current connection. It is useful when DBMS-specific SQL or features are needed, but it does not automatically check DBMS versions, guarantee schema equivalence, or replace migration testing on real databases. A reliable design combines shared change types whenever possible, explicit dbms branches when necessary, environment-specific DATABASECHANGELOG history, and verification workflows through Spring Boot or CI/CD.
