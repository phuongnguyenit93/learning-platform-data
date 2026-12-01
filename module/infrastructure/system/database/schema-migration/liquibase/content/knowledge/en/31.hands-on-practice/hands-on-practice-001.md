# Building a Spring Boot Project with Your First Changelog

## 1. Practice Objectives

In this hands-on lab, you will build a small Spring Boot application connected to PostgreSQL and use Liquibase to create a schema starting from your very first changelog. When the application starts up, Spring Boot loads the datasource configuration, initializes Liquibase, reads the changelog, creates the required tables, and records the executed changesets. On subsequent startups, Liquibase reads the history so it only applies pending changes.

The exercise uses a simple business domain consisting of customers and orders. The first changelog creates the <code>customer</code> table; the next changelog creates the <code>orders</code> table and a foreign key referencing customer. Through this, you will practice dependency ordering, data types, primary keys, foreign keys, rollback, and how to verify database state.

This lesson belongs to the **Hands-on Practice** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module helps you master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

After this lesson, you will be able to:

1. Prepare a Spring Boot project with the Liquibase dependency and JDBC driver.
2. Configure the datasource and the master changelog path.
3. Write YAML changelogs with changesets that create related tables.
4. Start the application and confirm that Liquibase ran the migration.
5. Read DATABASECHANGELOG, DATABASECHANGELOGLOCK, and understand checksums.
6. Add new changesets properly, inspect the expected SQL, and test rollback in a lab environment.
7. Distinguish the role of Liquibase from Hibernate schema generation.

## 2. Architecture and Execution Flow

In this lab, the application connects to a PostgreSQL database. Liquibase is the component that manages schema changes; Spring Boot automatically runs Liquibase during application context initialization when the appropriate dependencies and configuration are enabled.

~~~text
Spring Boot application
        |
        v
    DataSource  -----------------> PostgreSQL database
        |                                  |
        v                                  |
   SpringLiquibase                         |
        |                                  |
        +---- read master changelog        |
        |                                  |
        +---- read DATABASECHANGELOG <-----+
        |
        +---- acquire DATABASECHANGELOGLOCK
        |
        +---- execute pending changesets
        |
        +---- record history / release lock
        |
        v
Application context completes
~~~

Liquibase manages the schema through version-controlled changelog files. Each changeset describes an identifiable change, typically consisting of an <code>id</code>, an <code>author</code>, and a changelog path. Upon execution, Liquibase stores changeset metadata in <code>DATABASECHANGELOG</code>, including a checksum to detect modifications to historical changeset contents.

<code>DATABASECHANGELOGLOCK</code> coordinates Liquibase processes sharing the same lock table. It prevents two processes from applying migrations to a single history scope at the same time. This lock does not replace DBMS DDL locks and does not coordinate manual changes made by a DBA or other tools.

## 3. Environment Setup

You will need:

- A JDK compatible with the project's Spring Boot version.
- Maven and Maven Wrapper (or the build system chosen by the project).
- A running PostgreSQL instance with a dedicated database for the lab.
- An IDE or editor with support for Java, YAML, and Maven.
- Permission to connect to the database and create tables in the lab schema.

The examples below use Maven and PostgreSQL. You can switch to Gradle if the project standardizes on Gradle; changelog files and Liquibase principles do not depend on Maven.

### 3.1. Create the Lab Database

Create an empty database named <code>liquibase_lab</code> using a PostgreSQL administration tool or Docker. Example command to run a PostgreSQL container for a local environment only:

~~~bash
docker run --name liquibase-lab-db \
  -e POSTGRES_DB=liquibase_lab \
  -e POSTGRES_USER=lab_user \
  -e POSTGRES_PASSWORD=local-only-password \
  -p 5432:5432 \
  -d postgres
~~~

The password in this example is an illustrative value for a local machine only. Do not reuse it in staging/production, do not commit secrets to a repository, and do not use an account with broad administrative privileges for a real application.

Verify the database is reachable:

~~~sql
SELECT current_database(), current_user;
~~~

The result should confirm that you are connected to the right lab database as the expected user. The database must exist before Spring Boot connects; Liquibase typically manages schemas/objects inside a database rather than creating a PostgreSQL database for you by default.

### 3.2. Create the Spring Boot Project

Create a Spring Boot project with Java and Maven. You can use Spring Initializr or an internal project template. Select the following components:

- Spring Boot.
- Spring JDBC (or Spring Data JPA if the exercise requires an ORM).
- PostgreSQL Driver.
- Liquibase.

A minimal directory structure:

~~~text
orders-service/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/orders/
        │       └── OrdersApplication.java
        └── resources/
            ├── application.yaml
            └── db/
                └── changelog/
                    ├── db.changelog-master.yaml
                    └── changes/
                        ├── 001-create-customer.yaml
                        └── 002-create-orders.yaml
~~~

The changelog path is a resource on the classpath, not an arbitrary file path on a developer's machine. Keep filenames and structure stable so all environments use the same artifact.

## 4. Add Dependencies

If the project uses Spring Boot dependency management, compatible dependency versions are typically managed via the Spring Boot parent or BOM. Example of required Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

If the application uses JPA, you can replace or add the appropriate starter. Do not combine multiple schema management mechanisms simultaneously—such as Liquibase, Hibernate <code>create</code>, and ad-hoc scripts—without clearly designating the DDL owner. Use a single, consistent source of truth for schema management.

### 4.1. Verify Effective Dependencies

Before running, confirm:

- Exactly one version of Liquibase is resolved on the runtime classpath.
- The JDBC driver matches the DBMS.
- The Spring Boot version and Liquibase version are compatible.
- Dependencies are not excluded from the runnable package.
- If using JPA, Hibernate is not configured to auto-create or auto-update the schema in parallel.

You do not need to manually specify versions for each dependency if the BOM already manages them. If the project does not use a BOM, choose compatible versions according to the support matrix for Spring Boot, Liquibase, and the driver.

## 5. Configure Datasource and Liquibase

Create <code>src/main/resources/application.yaml</code>:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/liquibase_lab}
    username: ${DB_USERNAME:lab_user}
    password: ${DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
    drop-first: false

logging:
  level:
    liquibase: INFO
~~~

The placeholders above represent configuration values supplied by the environment. For local runs, you can use the URL <code>jdbc:postgresql://localhost:5432/liquibase_lab</code>, the lab database username, and a securely provided secret. Never commit real passwords to Git.

Explanation:

| Property | Meaning |
|---|---|
| <code>spring.datasource.url</code> | Database JDBC URL |
| <code>spring.datasource.username</code> | Connection user |
| <code>spring.datasource.password</code> | Environment-supplied credential |
| <code>spring.liquibase.enabled</code> | Enables Liquibase auto-run |
| <code>spring.liquibase.change-log</code> | Master changelog |
| <code>spring.liquibase.default-schema</code> | Default schema for objects when a change does not specify a schema |
| <code>spring.liquibase.drop-first</code> | Whether to drop objects before running; must stay false for a normal lab |

In PostgreSQL, the <code>public</code> schema usually exists by default, though real projects may use a dedicated schema. If using a dedicated schema, you must create/provision the schema and grant appropriate permissions before Liquibase creates objects.

### 5.1. If Using Spring Data JPA

In a Liquibase-managed environment, configure Hibernate to only validate or avoid interfering with DDL. For example:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

<code>validate</code> instructs Hibernate to check mappings against the existing schema; it does not create tables in place of Liquibase. Depending on the application, <code>none</code> may also be used. Avoid <code>update</code>, <code>create</code>, or <code>create-drop</code> in environments where Liquibase is the primary schema manager.

## 6. Create the Master Changelog

Create the file <code>src/main/resources/db/changelog/db.changelog-master.yaml</code>:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true

  - include:
      file: changes/002-create-orders.yaml
      relativeToChangelogFile: true
~~~

The master changelog is Liquibase's entry point. Files are included in order. In this example, the customer table is created before the orders table because orders has a foreign key referencing customer.

Notes:

- Included paths must exist on the classpath.
- Maintain dependency order.
- Do not include the same changelog multiple times unintentionally.
- Do not arbitrarily rename paths or logical file paths of already-deployed changesets, as the filename is part of the historical identity.
- When adding new migrations, prefer adding a new file/changelog and including it in the appropriate position.

## 7. Write the First Changeset: Create the customer Table

Create the file <code>changes/001-create-customer.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: orders-team
      comment: Create customer table for the first orders-service schema
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customer
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(254)
                  constraints:
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(160)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer
~~~

A changeset has three key identity components:

- <code>id</code>: unique identifier within the author and changelog scope.
- <code>author</code>: person/team responsible.
- Filename/logical file path: location of the changelog containing the changeset.

Liquibase uses this identity to determine whether a changeset has already run. Never reuse the same identity tuple for a different change.

### 7.1. Column Details

| Column | Design | Rationale |
|---|---|---|
| id | BIGINT, auto increment, primary key | Customer identifier key |
| email | VARCHAR(254), NOT NULL | Example contact data; uniqueness should be decided by business rules |
| display_name | VARCHAR(160), NOT NULL | Display name |
| created_at | TIMESTAMP, default current timestamp | Database-side creation timestamp |

Not every system should use email as a unique key. If business requirements demand uniqueness, add the constraint/index in a separate changeset after checking existing data. Timestamp types and timezone semantics should be aligned with the application.

### 7.2. Rollback of the First Changeset

The rollback block demonstrates dropping the newly created table. This is a destructive operation if the table has already been used. Only test rollback on a lab database or an authorized environment; do not treat a dropTable rollback as a way to recover production data.

Some Liquibase change types can generate rollbacks automatically, but declaring an explicit rollback makes intent clear to readers. For data changes or irreversible operations, you must design a separate backup/forward-fix strategy.

## 8. Write the Second Changeset: Create the orders Table

Create the file <code>changes/002-create-orders.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-orders
      author: orders-team
      comment: Create orders table and reference customer
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_orders
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: order_number
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
              - column:
                  name: total_amount
                  type: DECIMAL(14,2)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
                  constraints:
                    nullable: false

        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_orders_customer

        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_id
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropTable:
            tableName: orders
~~~

Because <code>customer</code> was created in the previous changeset, the foreign key can reference its primary key. The master changelog must include file 001 before file 002. Reversing the order may cause the migration to fail because the referenced table does not yet exist.

### 8.1. Why Create an Index on customer_id?

An index helps queries that filter orders by customer and can assist certain foreign key checks depending on the DBMS. However, indexes add write overhead and storage cost. Index design must be based on actual query patterns; this lab uses a single illustrative index.

### 8.2. Constraints and Data

The foreign key ensures every <code>customer_id</code> in orders references an existing customer. NOT NULL ensures an order is always associated with a customer. When deploying against a table that already contains data, check for orphan records before adding an FK. In this lab, the database is empty, so there is no legacy data to migrate.

## 9. Run the Application for the First Time

From the project directory, run:

~~~bash
./mvnw spring-boot:run
~~~

On Windows you can use:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

During startup:

1. Spring Boot loads application.yaml.
2. DataSource connects to PostgreSQL.
3. Liquibase reads the master changelog.
4. Liquibase checks the history and lock tables.
5. Liquibase executes changeset 001, followed by changeset 002.
6. Liquibase records the results in DATABASECHANGELOG.
7. The application context completes if there are no other errors.

If the database is unreachable or the changelog is invalid, the application may fail to start. This fail-fast behavior is generally desirable when the application cannot operate without its required schema.

### 9.1. Reading Startup Logs

Logs typically show that Liquibase initialized, checked the lock, executed changesets, and completed the update. Exact log message formatting varies by version. Do not rely on matching an exact log line; verify using database state instead.

Do not leave DEBUG/TRACE logging enabled indefinitely just to watch migrations. Production logs must avoid exposing credentials, sensitive URLs, and business data.

## 10. Verify the Schema After the First Run

Connect to the lab database and check the tables:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name IN ('customer', 'orders')
ORDER BY table_name;
~~~

Check the columns:

~~~sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('customer', 'orders')
ORDER BY table_name, ordinal_position;
~~~

Check the constraints:

~~~sql
SELECT
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type
FROM information_schema.table_constraints AS tc
WHERE tc.table_schema = 'public'
  AND tc.table_name IN ('customer', 'orders')
ORDER BY tc.table_name, tc.constraint_type;
~~~

Check the indexes:

~~~sql
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN ('customer', 'orders')
ORDER BY tablename, indexname;
~~~

The last query uses a PostgreSQL catalog view. If using another DBMS, substitute the corresponding catalog view. The expected result includes both tables, a primary key for each table, the foreign key orders.customer_id referencing customer.id, and the customer_id index.

## 11. Inspect DATABASECHANGELOG and DATABASECHANGELOGLOCK

Liquibase typically creates two metadata tables in the configured schema or default schema depending on the DBMS and integration.

### 11.1. View Executed Changesets

~~~sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    md5sum
FROM databasechangelog
ORDER BY orderexecuted;
~~~

You will see changesets such as <code>001-create-customer</code> and <code>002-create-orders</code> if both succeeded. Column casing may vary depending on the DBMS and configuration.

Column meanings:

- <code>ID</code>, <code>AUTHOR</code>, <code>FILENAME</code>: changeset identity.
- <code>DATEEXECUTED</code>: timestamp when Liquibase recorded execution.
- <code>ORDEREXECUTED</code>: application order in history.
- <code>EXECTYPE</code>: execution status, such as EXECUTED or other statuses depending on the case.
- <code>MD5SUM</code>: checksum of the changeset contents computed by Liquibase.

### 11.2. View the Lock

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

After a migration completes normally, the lock is released. If the lock remains held, identify the process and migration state before intervening. Do not blindly drop the lock table or update <code>locked=false</code> simply because an application reports an error; improper intervention can allow two processes to modify the schema concurrently.

### 11.3. History Does Not Replace Object Verification

DATABASECHANGELOG indicates that Liquibase recorded the changeset. It does not prove the object was not later dropped or altered by a DBA. When investigating drift, reconcile history against actual catalog/DDL state.

## 12. Restart the Application and Verify Idempotency

Stop the application and restart it:

~~~bash
./mvnw spring-boot:run
~~~

Liquibase reads DATABASECHANGELOG, recognizes that both changesets have already run, and does not recreate the tables. This is a key benefit of history-tracked migrations: the same artifact can start across multiple environments without re-running already-applied changesets.

Verify:

- Both tables still exist.
- The row count for those two changesets in DATABASECHANGELOG did not increase on restart.
- No "table already exists" error occurred from old changesets.
- The lock is released after Liquibase finishes.

## 13. Add a New Change Properly

Suppose a business requirement needs a <code>phone</code> column on customer. Do not edit changeset 001, which has already run. Create a new changeset instead, for example <code>003-add-customer-phone.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-customer-phone
      author: orders-team
      comment: Add optional phone number to customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(32)
                  constraints:
                    nullable: true
~~~

Add the file to the master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-customer-phone.yaml
      relativeToChangelogFile: true
~~~

Restart the application. Liquibase skips the two existing changesets and executes only the new one.

### 13.1. Key Rules

- Every new change gets a new changeset.
- Do not modify changesets already deployed to any shared environment.
- Do not reuse an id/author for a different change within the same file identity.
- Preserve dependency ordering in the master changelog.
- Use preconditions when you need to guard assumptions about database state.
- Review SQL and impact before running in production.

If you need to fix a previously deployed change, create a new corrective changeset. Do not delete history rows or manually edit checksums to hide discrepancies.

## 14. Understanding Checksums Through a Hands-on Scenario

Checksums help Liquibase detect when a changeset's contents have been modified after being recorded. In a lab environment, you can observe this mechanism by:

1. Running changeset 003 successfully.
2. Saving/noting the history state.
3. Changing an attribute inside the already-executed changeset 003, such as column length.
4. Restarting the application and observing the checksum validation warning/error.
5. Restoring the file to its deployed content or creating a new changeset for the desired change.

This is an experiment for a lab project and database only. Do not modify historical changesets on released branches or shared databases.

A checksum is not a checksum of the entire physical schema. It protects the immutability of changeset definitions under Liquibase's mechanism; it does not detect arbitrary manual changes outside Liquibase and does not prove data correctness.

## 15. Adding a Precondition for a Change with Assumptions

Preconditions allow checking conditions before a changeset runs. For example, only add the phone column if the customer table exists and the column does not already exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-add-customer-phone-guarded
      author: orders-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - not:
            - columnExists:
                tableName: customer
                columnName: phone
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(32)
                  constraints:
                    nullable: true
~~~

This example illustrates the syntax and how to specify conditions. Do not add changeset 004 in the lab if changeset 003 already created the same phone column; the two changesets would conflict. In practice, choose one of the two designs and use a single changeset for that change.

<code>HALT</code> stops the migration if the condition is not met. This is usually the safest choice when database state violates assumptions. Do not use <code>MARK_RAN</code> just to silence errors before understanding why an object already exists or is missing.

## 16. Preview Expected SQL Before Updating

With the Liquibase CLI configured with the same changelog and datasource, you can generate expected SQL using the command appropriate for your version, typically <code>update-sql</code> or <code>updateSQL</code>.

~~~bash
liquibase --defaults-file=./liquibase-lab.properties validate
liquibase --defaults-file=./liquibase-lab.properties status --verbose
liquibase --defaults-file=./liquibase-lab.properties update-sql
~~~

These are CLI examples; exact command names and configuration options depend on the version. When using Spring Boot auto-run, generating a preview via CLI still requires matching the same changelog, parameters, context/label, DBMS, and database state as the actual run.

When reviewing SQL:

- Confirm the target schema and table.
- Check CREATE/ALTER/DROP statements.
- Inspect table and constraint creation order.
- Verify defaults, nullability, precision, and indexes.
- Look for operations that could delete or transform data.
- Identify DDL that might hold locks for a long time.

Do not put passwords on the command line, in changelogs, or in preview files. SQL previews may contain literals from changesets and should be protected with appropriate access controls and retention policies.

## 17. Testing Rollback in the Lab Database

For simple table-creation changesets, you can test rollback using the Liquibase command appropriate for your version, such as rolling back by tag or changeset count. Before rolling back, inspect the expected SQL and confirm the database only holds lab data.

A practical approach is to create a tag after a deployment milestone, then test rolling back to that tag on a disposable database. Exact tag/rollback syntax depends on the Liquibase version and the team's release management workflow.

Principles:

- Rollback can only undo operations that have valid inverse logic.
- Dropping a table or column can cause data loss.
- DDL rollback does not automatically restore backups.
- Some DDL statements have DBMS-specific transaction behavior.
- For irreversible data changes, use a forward fix or backup restore.

Never test destructive rollbacks on a shared or production database without an approved recovery plan.

## 18. Common Errors in This Lab

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Spring Boot fails to connect to database | Wrong URL, port, database, or credentials | Test connection with a client and check runtime configuration |
| Master changelog not found | Wrong classpath or filename | Check location under src/main/resources and change-log property |
| YAML parse error | Incorrect indentation or data type | Inspect YAML indentation and structure |
| Orders table fails to create | Changeset ran before customer or wrong FK | Check include order and referenced key |
| Table already exists | Object created outside Liquibase or history out of sync | Inspect catalog and DATABASECHANGELOG before fixing |
| Checksum validation failed | An already-executed changeset was modified | Restore historical content or create a new changeset |
| Liquibase waiting for lock | Another process holds DATABASECHANGELOGLOCK | Identify the process and migration status |
| Hibernate reports schema mismatch | Mapping does not match schema or ddl-auto misconfigured | Check changelog and Hibernate validation |
| App fails to start despite migration success | Error in another bean or dependency | Read root cause after Liquibase logs |
| Re-running shows no new changes | New file not included or changeset already in history | Check master changelog and status |

Do not delete DATABASECHANGELOG, DATABASECHANGELOGLOCK, or changeset rows to "clean up" errors. First determine physical and historical state; fix the root cause with controlled changesets.

## 19. Integrating into a Team Workflow

When the lab transitions into a real project:

1. Changelogs live in source control alongside the application or in a migration repository with clear ownership.
2. Every schema change is added via a new changeset.
3. Pull requests review the changelog, SQL preview, and data impact.
4. CI runs validate and appropriate checks.
5. Staging runs migrations on a matching DBMS/version.
6. Production uses a migration job or a clearly decided startup strategy.
7. After deployment, verify the schema, data, and DATABASECHANGELOG.

### 19.1. Distinguishing Local and Production Environments

Local development can use startup auto-run to create schemas quickly. Production may require a separate migration job to isolate DDL privileges, approvals, and deployment timing from individual replica lifecycles.

Whichever approach you choose, ensure:

- Only the designated principal executes migrations.
- The artifact containing changelogs is the exact artifact that was reviewed.
- The target datasource and schema are accurate.
- Secrets are supplied through a secure mechanism.
- Logs/SQL previews do not leak sensitive data.
- A plan exists to handle partial migration failures.

### 19.2. Do Not Let Both Hibernate and Liquibase Own DDL

If Liquibase is the source of truth, Hibernate should validate or refrain from auto-creating the schema. Having two tools alter DDL concurrently can make outcomes dependent on startup order and leave migration history incomplete.

## 20. Extension Exercises

After completing the first two tables, perform the following tasks in the lab database:

### Exercise 1 — Add Unique Email

Profile the data first, then add a unique constraint or unique index for customer.email in a new changeset. Explain why duplicates must be checked before enforcing uniqueness.

### Exercise 2 — Add an Order Status Column

Add a nullable <code>status</code> column, determine whether a default value fits business rules, and describe how to backfill if the table already contains data.

### Exercise 3 — Create a Reporting View

Add a view joining orders with customer. Identify dependencies and how to modify the view in a new changeset.

### Exercise 4 — Simulate a Checksum Mismatch

Run a changeset in the lab, modify its content afterward to observe the error, then restore the file. Write an explanation of why subsequent changes must go into a new changeset.

### Exercise 5 — Simulate a Second Environment

Create a second lab database, run the same artifact, and confirm the same changelog creates the same structure. Compare DATABASECHANGELOG between the two databases.

### Exercise 6 — Prepare a Migration Job

Disable auto-run in a test application profile and configure a standalone Liquibase job. Determine the order in which the pipeline should run validate, status, SQL preview, update, and verify.

## 21. Lab Completion Checklist

- [ ] Spring Boot project has Liquibase and the PostgreSQL driver.
- [ ] Lab database exists and the user has appropriate privileges.
- [ ] Datasource URL, username, and password are securely configured.
- [ ] <code>spring.liquibase.enabled</code> and master changelog are correct.
- [ ] Master changelog includes files in the right order.
- [ ] Customer changeset creates the table and primary key properly.
- [ ] Orders changeset creates the table, foreign key, and index properly.
- [ ] Initial startup executes all changesets.
- [ ] DATABASECHANGELOG has the corresponding records.
- [ ] DATABASECHANGELOGLOCK is released after execution.
- [ ] Restarting does not re-execute old changesets.
- [ ] New schema changes are added via new changesets.
- [ ] Understands checksums and does not edit deployed changesets.
- [ ] Reviewed SQL preview and tested rollback only on the lab database.
- [ ] Hibernate does not alter schema in parallel if Liquibase is the owner.
- [ ] Startup or migration job strategy is defined for deployment environments.

## 22. Conclusion

A Spring Boot project integrated with Liquibase starts from three components: a datasource pointing to the right database, a master changelog defining order, and changesets describing identifiable changes. When the application starts, Liquibase compares the changelog against DATABASECHANGELOG, acquires the lock, runs pending changesets, and records history. As a result, restarts do not recreate objects, and every environment can advance to the exact same schema version from the same artifact.

Keep deployed changesets immutable, add changes via new changesets, review SQL before applying, and verify both catalog state and history after execution. Preconditions guard assumptions, checksums detect historical edits, and rollbacks must be evaluated against data recoverability and DBMS behavior. When moving from lab to production, explicitly choose between startup migration and a dedicated job, and manage credentials, DDL privileges, logs, and partial-failure handling. That forms the foundation for using Liquibase reliably in Spring Boot applications and CI/CD pipelines.
