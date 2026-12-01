# Creating a Project and Minimal Migration Directory Structure

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, you learn how to manage schema and data changes with Liquibase, from changelogs, changesets, preconditions, and checksums to deployment history, rollbacks, and multi-environment coordination. This lesson walks through setting up a minimal Liquibase project that can be initialized, validated, and extended, while also showing how to place changelogs inside a Spring Boot application or in a dedicated CI/CD migration step.

After completing this lesson, you will be able to create a clear directory structure, configure a database connection, declare a root changelog, write your first changeset, run pre-apply checks, and verify history. The examples use PostgreSQL and YAML for illustration; you can substitute XML, JSON, SQL, or another database management system once the appropriate JDBC driver and data types are configured.

## 1. Deciding How to Organize the Project

Liquibase can be integrated in two common ways:

- **Embedded in the application:** the changelog is packaged with the application, typically under `resources`. Spring Boot auto-configures Liquibase when the appropriate dependency is present and migration is enabled.
- **As a separate deployment step:** the changelog lives in the application repository or a dedicated database repository; CI/CD runs Liquibase before deploying the application version that requires the new schema.

Both approaches use the same concepts of changelog and changeset. The main difference is which process is responsible for executing migrations and when they run. A single database should have one clearly defined migration execution mechanism. If both the pipeline runs Liquibase and every Spring Boot replica runs the same migration on startup, the release process becomes harder to observe and prone to unnecessary lock contention.

Before creating files, agree on:

1. Target database and schema, for example PostgreSQL with an application schema.
2. Liquibase and Java versions compatible with the build/runtime environment.
3. How the JDBC driver and connection details are supplied.
4. A root changelog path used consistently across personal machines, CI, and deployment environments.
5. The process owning migrations: the Spring Boot application or a dedicated CI/CD job.

You do not need to build a complex setup from day one. One root changelog, one directory for changesets, and one connection configuration are enough to establish the foundation. As the project grows, you can split directories by domain or by release phase.

## 2. Preparing Tools and the Database

A minimal development environment requires:

- **Java:** if using Spring Boot or running Liquibase CLI on the JVM, install a Java version supported by your chosen tools and framework.
- **Database:** a dedicated development database, such as a local PostgreSQL instance or a container used for testing.
- **Liquibase:** you can use the Liquibase CLI, Spring Boot integration, or a build system plugin.
- **JDBC driver:** the driver matching the database. Spring Boot applications typically declare the driver as a dependency; Liquibase CLI needs the driver on the CLI process's classpath.
- **Database privileges:** the migration account needs privileges to create or alter schema objects and to create Liquibase metadata tables on the first run.

Install the Liquibase CLI from the official distribution package or an organization-supported package manager. After installing, check with:

~~~shell
liquibase --version
~~~

The output confirms the CLI can be invoked and shows the version in use. Pin the version in project documentation or CI images so personal machines and pipelines do not accidentally run different versions.

If using the CLI with PostgreSQL, make sure the PostgreSQL JDBC driver is provided to the CLI. You can pass the JAR path using the classpath option according to your CLI installation method. Having a JDBC dependency in the application does not automatically make the driver available in a standalone CLI process.

Create an empty database and a dedicated migration account in advance. Do not use a superuser account for routine deployments. This account must have appropriate privileges for Liquibase to create metadata tables, create business tables, and add columns, indexes, and constraints per the project's changesets. The application's runtime account may only need read/write privileges on business data.

## 3. Minimal Directory Structure

### Spring Boot Project

For a Spring Boot application, a common layout is:

~~~text
customer-service/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/customer/
        │       └── CustomerApplication.java
        └── resources/
            ├── application.yml
            └── db/
                └── changelog/
                    ├── db.changelog-master.yaml
                    └── changes/
                        ├── 001-create-customer.yaml
                        └── 002-add-customer-status.yaml
~~~

The **src/main/resources/db/changelog** directory is packaged onto the application's classpath. The **db.changelog-master.yaml** file is the entry point; it includes child changelogs in the **changes** directory. Each child file contains one or a closely related group of changesets.

If you use Gradle, the `resources` location can remain the same; only the dependency declaration file differs. There is no need to change the changelog structure for the build tool.

### Standalone Migration Project

If migrations are executed separately by the CLI or a pipeline, you can organize the repository like this:

~~~text
database-migrations/
├── liquibase.properties
├── db/
│   └── changelog/
│       ├── db.changelog-master.yaml
│       └── changes/
│           ├── 001-create-customer.yaml
│           └── 002-add-customer-status.yaml
└── README.md
~~~

The README can describe the Liquibase version, supported database, how to configure connections, and verification commands. The configuration file should only hold non-secret details or development defaults; never commit real passwords or tokens to the repository.

Avoid maintaining two independent root changelogs managing the same schema if they might overlap. If both the application and pipeline use the same set of migrations, share a single master file and standardize its path.

## 4. Creating the Root Changelog

The root changelog lists child changelogs in order. Example **db.changelog-master.yaml**:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

The **relativeToChangelogFile: true** attribute tells Liquibase to locate included files relative to the master file. As a result, paths stay stable even when the repository is checked out to a different directory.

You can use **includeAll** to load all files in a directory, though that approach requires strict file naming and ordering conventions. For new projects or small teams, listing each file explicitly with **include** usually makes reviewing migration order easier. When using `includeAll`, verify file sorting rules and keep temporary or scratch files out of the scanned directory.

The master changelog is not the place for every SQL statement. It serves as an ordered table of contents, helping reviewers see the sequence of changes the database will receive.

## 5. Writing the First Changeset

A changeset has a stable identity based on **id**, **author**, and changelog path. Example file **changes/001-create-customer.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: team
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: customer
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(255)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: timestamp
      rollback:
        - dropTable:
            tableName: customer
~~~

This example illustrates creating a `customer` table with a primary key, a required `email`, and a creation timestamp. The precondition halts the migration if the table already exists. That check is useful for detecting when the database is not in the expected state; it does not by itself prove that an existing table matches the structure the changeset intends to create.

The rollback drops the table, which can destroy data written after the migration ran. Only use such a rollback when the data is disposable or a verified recovery plan exists. For production schemas, evaluate the impact before running a rollback.

A second changeset can add a `status` column in **changes/002-add-customer-status.yaml**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            - columnExists:
                tableName: customer
                columnName: status
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

The second change depends on the `customer` table created previously. Liquibase executes in include order and records each executed changeset. When the schema needs further changes, create a new changeset rather than editing the contents of a changeset already deployed to shared environments.

These examples use common data types; data types, auto-increment behavior, timestamps, and rollback behavior must be verified on your target DBMS. For databases other than PostgreSQL, you may need to adjust data types or use appropriate change types.

## 6. Defining Connection Configuration

### CLI Configuration

For a standalone migration project, you can create **liquibase.properties**:

~~~properties
changeLogFile: db/changelog/db.changelog-master.yaml
url: jdbc:postgresql://localhost:5432/customer_db
username: customer_migrator
driver: org.postgresql.Driver
classpath: drivers/postgresql.jar
~~~

The classpath above is only an example; replace it with the actual location of the JDBC driver readable by the CLI. Never put real passwords into committed configuration files. Supply the password via CI/CD secrets or environment variables at runtime.

For example, in PowerShell, if the CLI is configured to read the properties file:

~~~powershell
$env:DB_PASSWORD = Read-Host "Enter database password"
liquibase --defaults-file=liquibase.properties --password="$env:DB_PASSWORD" validate
liquibase --defaults-file=liquibase.properties --password="$env:DB_PASSWORD" update-sql
liquibase --defaults-file=liquibase.properties --password="$env:DB_PASSWORD" update
~~~

In real environments, retrieve the value from your organization's secret store or secure authentication mechanism. Do not leave sample passwords in shared shell history or pipeline logs. Flag names and driver distribution methods should be checked against your installed Liquibase CLI version.

### Spring Boot Configuration

With Spring Boot, declare the Liquibase and JDBC driver dependencies. If the project uses Spring Boot dependency management, compatible library versions are typically managed via Spring Boot's BOM:

~~~xml
<dependencies>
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

If the project does not use Spring Boot dependency management, declare library versions according to the project's compatibility matrix. Do not arbitrarily pair the latest Liquibase release with an older Spring Boot version without checking compatibility.

Example **application.yml**:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Spring Boot reads the datasource configuration to connect to the database. When Liquibase is enabled, Spring Boot runs the changelog at the configured path during application startup. Hibernate in **validate** mode verifies entity mappings against the schema without modifying the schema itself.

If Liquibase is the source of truth for schema management, do not configure Hibernate **update** to modify the schema concurrently. If a pipeline runs migrations separately, configure the application process so it does not unintentionally re-run migrations—for example, by setting **spring.liquibase.enabled=false** in the runtime application profile while the migration job uses its own configuration. Choose only one owner responsible for applying changesets per deployment.

## 7. Running Checks Before Applying

When using the CLI, the basic sequence of operations is:

1. **Verify version and connection.** Confirm Liquibase CLI, JDBC driver, URL, account, and target database.
2. **Validate the changelog.** Run the check for changelog structure, file references, and definition errors detectable prior to execution.
3. **Preview generated SQL.** Generate SQL to review table creation, column additions, constraints, and data operations.
4. **Apply to a test database.** Run `update` on a disposable database or development environment.
5. **Verify results.** Inspect the schema, data, and Liquibase history tables.

Commonly used commands:

~~~shell
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties update-sql
liquibase --defaults-file=liquibase.properties update
liquibase --defaults-file=liquibase.properties status --verbose
~~~

**validate** checks the changelog and verifiable references; it does not prove a migration will succeed against a live database. **update-sql** prints the planned SQL without applying changes. **update** is the command that actually executes changesets. **status --verbose** lets you view pending changesets against the current database state.

After the first run, Liquibase creates metadata tables such as **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK** if they do not already exist and the account has sufficient privileges. The DATABASECHANGELOG table records executed changesets, checksums, and deployment metadata. DATABASECHANGELOGLOCK coordinates access so concurrent Liquibase processes do not modify the schema simultaneously.

Do not manually create or edit metadata tables during normal workflows. If Liquibase reports that a lock is still held, inspect active migration processes and logs before handling the lock; never clear a lock merely because a run is taking a long time.

## 8. Integrating the Structure into CI/CD

In a pipeline, migration should be a step with observable inputs and outputs:

~~~text
Checkout source
      |
      v
Resolve Liquibase version and JDBC driver
      |
      v
Validate changelog
      |
      v
Generate and review update SQL
      |
      v
Run migration against target environment
      |
      v
Verify DATABASECHANGELOG and application compatibility
      |
      v
Deploy application
~~~

The pipeline should promote the exact same reviewed changelog from test to staging and production. Do not edit changeset contents per environment; supply connection settings, target schema, and secrets per environment.

A solid workflow might include:

- A job that validates the changelog on pull requests and runs migrations against a test database.
- A migration deployment job authorized to connect to the exact target environment's database.
- A review or approval gate before production according to release policy.
- An application deployment step after the migration achieves the expected outcome.
- Verification of logs, DATABASECHANGELOG, runtime duration, and application behavior.

If the application runs Liquibase on startup, account for the fact that all instances may start nearly simultaneously. Liquibase has a database locking mechanism, but a dedicated migration job gives the pipeline clear control over timing, account identity, and the outcome of the schema change step.

The migration account should have the necessary DDL privileges. The application runtime account does not need privileges to create or drop tables. Separating the two accounts reduces the privileges of request-serving processes and clarifies schema ownership.

## 9. Handling a Database with an Existing Schema Before Installing Liquibase

Never run table-creation changesets against a database that already has business tables without first establishing its current state. First, inventory the schema, indexes, constraints, and data; compare them against the state the initial changelog intends to create.

If the database already exists and its current structure matches the exact result of one or more initial changesets, you can plan a baseline. Liquibase provides the **changelog-sync** command to mark selected changesets as already executed without running their change SQL. Use this only after independently verifying that the database truly matches the state after those changesets.

If you run `changelog-sync` just to bypass table-already-exists errors or make a pipeline green, Liquibase history will no longer accurately reflect the schema. Test baselining on a database copy first, save reconciliation evidence, and review the scope of synchronized changesets.

After baselining, new changesets continue to follow the standard workflow. Do not edit already-recorded changesets just to match legacy state; if schema adjustments are needed, create a new changeset describing the next transition step.

## 10. Naming and Organization Conventions as the Project Grows

A good structure is easy to search, easy to review, and preserves stable identifiers. You can apply these conventions:

- Name files by sequence and purpose, such as **001-create-customer.yaml**, **002-add-customer-status.yaml**.
- Choose an **id** that describes the action and scope, such as **001-create-customer**; for **author**, use a team name or stable owner identifier.
- Keep each changeset focused on a single meaningful change; avoid bundling unrelated changes into one changeset.
- Keep deployed changelog paths stable. File paths participate in changeset identity; renaming or moving old files can cause Liquibase to treat them as different changesets unless logical paths are intentionally managed.
- Never modify the contents of changesets already run in shared environments. Create a new changeset to add or fix behavior.
- Use explicit `include` when strict ordering control is needed; if using `includeAll`, enforce clear file naming and sorting rules.
- Split changelogs by domain as the number of changes grows, while retaining one clear master changelog per managed database or schema.

Example larger structure:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── customer/
│   ├── 001-create-customer.yaml
│   └── 002-add-customer-status.yaml
├── order/
│   ├── 001-create-order.yaml
│   └── 002-add-order-index.yaml
└── reference-data/
    └── 001-load-customer-types.yaml
~~~

This layout is a source-code organization convention. Make sure the master file includes child files in a meaningful order and avoid having two groups create or alter the same object without an explicit dependency relationship.

## 11. Common Initialization Errors

| Symptom | Common Cause | How to Check and Resolve |
|---|---|---|
| CLI does not recognize driver | JDBC JAR is not on the CLI classpath | Confirm the driver class and classpath configuration of the CLI process |
| Cannot connect to database | Incorrect URL, port, credentials, or access permissions | Check endpoint, secrets, and privileges in a test environment |
| Changelog not found | Wrong path, case mismatch, or non-relative include | Verify `changeLogFile` and include paths from the master file |
| Invalid YAML | Indentation syntax error or invalid change type name | Run `validate` and inspect the reported error location |
| Already-executed changeset modified | Current checksum differs from the recorded value | Create a new changeset; only handle checksums via a justified procedure |
| Table already exists on initial creation | Database is not empty or has not been baselined | Compare schemas, determine appropriate baseline or migration |
| Application fails on startup during migration | Missing DDL privileges, invalid changelog, or unexpected schema state | Read Liquibase logs, check preconditions and migration account privileges |
| Multiple processes waiting on lock | Concurrent instances running migration or a prior process still active | Verify the lock-holding process and duration before intervening |

Do not use **MARK_RAN**, **clear-checksums**, or manual edits to DATABASECHANGELOG as a blanket fix for setup errors. These actions alter migration history and are only appropriate with a reviewed state-recovery plan.

## 12. Minimal Project Completion Checklist

Before considering the initial setup ready, confirm:

- [ ] Compatible Java, Liquibase, and JDBC driver versions are selected and pinned in project documentation.
- [ ] A development database and a migration account with necessary privileges exist.
- [ ] There is a single master changelog for the managed schema.
- [ ] The master file properly includes child files using stable paths.
- [ ] The first changeset has a clear `id`, `author`, change content, and appropriate preconditions.
- [ ] Rollbacks are evaluated against data-loss risks rather than assumed safe by default.
- [ ] Credentials are never committed to the repository.
- [ ] `validate` and `update-sql` are reviewed before running `update`.
- [ ] Migrations have been test-run against a compatible database and the resulting schema has been verified.
- [ ] Whether Spring Boot or CI/CD owns migration execution is clearly decided.
- [ ] There is an evidence-based procedure for inspecting DATABASECHANGELOG and handling lock incidents.

Once these points are clear, the project has a minimal Liquibase foundation for building data migrations, complex preconditions, rollbacks, per-environment configurations, and release workflows. With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, the changelog serves as a reviewable change history, the changeset is an identifiable deployment unit, and Spring Boot or CI/CD provides a consistent execution point. Establishing a stable directory structure early helps the team track schema and data changes across every application release.
