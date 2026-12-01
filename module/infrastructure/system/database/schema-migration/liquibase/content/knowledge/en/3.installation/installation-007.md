# Setting Up Your First Connection and Running a Sample Changeset with Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, you learn how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history, followed by practicing verified migrations, rollbacks, and multi-environment coordination with Spring Boot or CI/CD. The first setup step is connecting a Liquibase setup to a test database, running a small changeset, and verifying the outcome in both the database and Liquibase history.

This lesson uses PostgreSQL throughout. The principles regarding JDBC URLs, drivers, database accounts, changelogs, and the `validate` → preview SQL → `update` workflow apply to other DBMSs as well; when switching DBMSs, adjust the driver, URL, data types, and administrative statements according to that DBMS's documentation.

## 1. Expected Outcomes and Execution Flow

After completing this lesson, you will be able to:

- Identify compatible Liquibase, Java, DBMS, and JDBC driver versions.
- Install and run the Liquibase CLI, or integrate Liquibase into a Spring Boot application.
- Configure a connection using a JDBC URL and securely managed credentials.
- Create a YAML changelog containing a changeset that creates a table and inserts sample data.
- Validate the changelog, inspect preview SQL, apply the migration, and read execution history.
- Test a rollback on a dedicated learning database and understand the impact of subsequent runs.

Basic operation flow:

```text
Liquibase CLI or Spring Boot
          |
          v
      JDBC driver
          |
          v
       Database
          |
          +---- reads changelog
          |
          +---- validates and generates SQL preview
          |
          +---- executes unexecuted changesets
          |
          +---- records DATABASECHANGELOG / DATABASECHANGELOGLOCK
```

Liquibase does not install or initialize a database server for you. You need a running database, an account granted appropriate privileges, and a JDBC network path from the machine running Liquibase to that database.

## 2. Preparing the Environment

Before installing, identify and record the following components:

| Component | What to Prepare | How to Verify |
|---|---|---|
| Java | Java version supported by the selected Liquibase version | `java -version` |
| Liquibase | Select a specific version and pin it across the team | `liquibase --version` after installation |
| Database | Running PostgreSQL instance with host, port, and database name | Connect using an admin tool or `psql` |
| JDBC driver | PostgreSQL driver compatible with Java and the DBMS | Check dependency or loaded JAR file |
| Account | User with privileges to connect and modify the target schema | Test logging in as the migration account itself |
| Changelog | Path to the changelog file Liquibase will read | Verify the path from the command execution directory |

Liquibase, Java, the driver, and the DBMS form a compatibility set. Do not assume the latest Liquibase release matches an older Java runtime or existing driver. Select versions based on the Liquibase and DBMS support matrices, then lock those versions across developer machines, containers, and pipelines so results are reproducible.

The account running migrations needs privileges to create and alter objects in the target schema, as well as privileges to create, read, and update Liquibase's metadata tables. In PostgreSQL, required privileges typically involve `CONNECT` on the database, `USAGE` and `CREATE` on the schema, plus necessary data manipulation rights. Administrative accounts should only be used for initial database, schema, or user provisioning; deployments should use a migration account with appropriately scoped privileges.

## 3. Installing Liquibase and the JDBC Driver

### 3.1. Choosing How to Run

There are two common ways to get started:

| Run Method | When It Fits | Required Components |
|---|---|---|
| Liquibase CLI | Want to run migrations independently of application startup lifecycle, or deploy from CI/CD | Liquibase CLI, compatible Java runtime, and JDBC driver on the classpath |
| Spring Boot | Application manages migrations on startup or uses an integrated deployment task | `liquibase-core`, JDBC driver, and Spring Boot configuration |

Choose one primary execution mechanism per deployment. If Spring Boot runs Liquibase automatically at startup, avoid letting another pipeline run migrations concurrently against the same database. If the organization chooses the CLI as an independent deployment step, configure the application not to launch a competing migration run.

### 3.2. Installing the Liquibase CLI

Download the Liquibase package from the official distribution channel, choose the exact version verified against your Java runtime, and extract/install according to your OS. Add the directory containing the `liquibase` executable to `PATH` if you want to invoke commands from any directory. Then open a new terminal and verify:

```bash
java -version
liquibase --version
```

The output should confirm both Java and Liquibase can start. If `liquibase` is not recognized, check `PATH` and the executable location. If Liquibase fails to start, check the Java version against the requirements of your installed Liquibase release.

### 3.3. Adding the JDBC Driver to the Classpath

Liquibase communicates with the database over JDBC. The CLI must be able to locate the driver matching the connection URL. For PostgreSQL, the driver class is:

```text
org.postgresql.Driver
```

Download the PostgreSQL JDBC driver JAR compatible with your Java version and PostgreSQL server. You can place the JAR in a project `drivers` directory or a separately managed location, then declare the path in `liquibase.properties`:

```properties
driver=org.postgresql.Driver
classpath=drivers/postgresql-<driver-version>.jar
```

Relative paths are resolved from the working directory when running Liquibase. Replace `<driver-version>` with the actual JAR version and verify the file exists on the machine running the CLI. Do not download arbitrary JARs from untrusted sources. In pipelines, pin the driver version and download source; in Spring Boot, declare the driver as an application dependency so the build tool manages the classpath.

A `No suitable driver` or `Cannot find database driver` error typically indicates the driver is missing from the classpath, the driver version is incompatible, or the URL format is not recognized by the driver. Check all three factors together: the JAR, driver class name, and JDBC URL.

## 4. Preparing a Test PostgreSQL Database

Assume PostgreSQL is running at `localhost:5432`. This example uses the `appdb` database and a dedicated user `liquibase_app`. Create the user and database using an administrative account or your database service's management UI:

```sql
CREATE USER liquibase_app WITH PASSWORD '<set-a-secret-outside-source-control>';
CREATE DATABASE appdb OWNER liquibase_app;
```

Replace the password placeholder with an actual secret supplied via a secret manager or your environment's secret management mechanism. Never store real passwords in changelogs, committed configuration files, terminal history, or CI/CD logs. If using a managed database provider, create the user/database via the provider's workflow and confirm corresponding schema privileges.

Basic JDBC URL for this example:

```text
jdbc:postgresql://localhost:5432/appdb
```

Meaning of each part:

- `jdbc:postgresql`: selects the PostgreSQL JDBC driver.
- `localhost`: database host reachable from the machine running Liquibase.
- `5432`: PostgreSQL port; change this if the server uses another port.
- `appdb`: database to connect to.

If Liquibase runs inside a container, `localhost` usually refers to that container itself, not the database server on the host machine. In that case, use a hostname or service name resolvable by the container. For remote databases, check DNS, firewalls, IP allowlists, TLS, and network rules before diagnosing Liquibase issues.

Before running migrations, test logging in as `liquibase_app` and confirm the user can access the target database and schema. For example with `psql`:

```bash
psql "postgresql://liquibase_app@localhost:5432/appdb" -c "select current_database(), current_user;"
```

The command above may prompt interactively for a password depending on `psql` configuration. If login fails, resolve credentials, privileges, or connectivity first; Liquibase cannot fix a broken underlying JDBC connection.

## 5. Configuring the Connection for Liquibase CLI

Create a `liquibase.properties` file in the project working directory. This is an example configuration file; only place non-secret values in version control:

```properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://localhost:5432/appdb
username=liquibase_app
driver=org.postgresql.Driver
classpath=drivers/postgresql-<driver-version>.jar
```

Do not put real passwords into this file. Supply the password to the process via the `LIQUIBASE_COMMAND_PASSWORD` environment variable, fetched from a secret store or the host's security mechanism. Example in PowerShell when `DB_PASSWORD` has already been securely loaded:

```powershell
$env:LIQUIBASE_COMMAND_PASSWORD = $env:DB_PASSWORD
liquibase --defaults-file=liquibase.properties validate
```

In Bash:

```bash
export LIQUIBASE_COMMAND_PASSWORD="$DB_PASSWORD"
liquibase --defaults-file=liquibase.properties validate
```

When finished, unset the environment variable from the terminal session if it is no longer needed. In CI/CD, configure secrets at the job/runner level and restrict secret access to only the deployment step. Never print the variable value to logs to verify it.

`--defaults-file` specifies the configuration file Liquibase reads. Parameters passed directly on the command line or via environment variables may override values in the file according to the configuration precedence of your Liquibase version. If a command runs with an unexpected URL or user, inspect command-line flags, environment variables, and the defaults file together.

Verify the connection configuration with a read-only status command:

```bash
liquibase --defaults-file=liquibase.properties status
```

The `status` command reports which changesets still need to be deployed based on the changelog and existing Liquibase history. If metadata tables do not yet exist, it may report changesets as pending; that alone does not prove the database already has the application tables or expected schema.

## 6. Creating a Sample Changelog and Changeset

Create the example directory layout:

```text
project/
├── liquibase.properties
├── drivers/
│   └── postgresql-<driver-version>.jar
└── db/
    └── changelog/
        └── db.changelog-master.yaml
```

In `db/changelog/db.changelog-master.yaml`, declare a changeset that creates a table and inserts one row of data:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-liquibase-demo
      author: training
      comment: Create sample table and data to verify Liquibase connection
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - createTable:
            tableName: liquibase_demo
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: message
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
        - insert:
            tableName: liquibase_demo
            columns:
              - column:
                  name: message
                  value: Hello Liquibase
      rollback:
        - dropTable:
            tableName: liquibase_demo
```

In the changeset above:

- `id` and `author`, together with the changelog file identifier, form part of the changeset identity in Liquibase history. Keep these values stable.
- `preConditions` verifies the target database is PostgreSQL before making changes; `onFail: HALT` stops deployment if the condition fails, preventing this example from running against the wrong DBMS.
- `createTable` describes the table structure; Liquibase translates the change type into SQL suitable for the connected DBMS.
- `autoIncrement` requests that the `id` column auto-generate incrementing values in the manner supported by the DBMS.
- `insert` adds one row so you can verify that both schema changes and data changes executed.
- `rollback` declares how to reverse the sample changeset by dropping the table. This deletes all data in the table as well, so only use it in a recoverable test database.

Never edit a changeset's contents after it has been deployed to a shared environment. Liquibase stores checksums in `DATABASECHANGELOG` to detect changeset modifications. If you need to add a column or modify data, create a new changeset with a new `id`. For real projects, break changes into small, focused changesets and consider preconditions to verify database state before execution.

## 7. Validating and Running the Changeset

Run the steps below from the directory containing `liquibase.properties`, where `db/changelog/...` and `drivers/...` paths are resolved relatively.

### Step 1: Validate the Changelog

```bash
liquibase --defaults-file=liquibase.properties validate
```

`validate` verifies that the changelog can be read and parsed and performs validation checks related to Liquibase history. If there are YAML errors, missing required attributes, missing includes, or checksum mismatches, resolve the root cause before updating the database. This command is no substitute for reviewing SQL or inspecting actual database structure.

### Step 2: Preview Planned SQL

```bash
liquibase --defaults-file=liquibase.properties update-sql
```

`update-sql` generates the SQL Liquibase plans to run for pending changesets. This command is for review; it does not execute changes against the database. Read the generated SQL and check schema/table names, data types, primary keys, default values, insert statements, and any operations that could affect data. If the SQL differs from expectations, double-check the URL, DBMS, Liquibase version, driver, and changelog content.

### Step 3: Apply the Migration

```bash
liquibase --defaults-file=liquibase.properties update
```

`update` finds changesets not yet recorded as executed and applies them in changelog order. On the first run, Liquibase typically creates two metadata tables in the default or configured schema:

- `DATABASECHANGELOG` stores changeset identifiers, authors, file paths, execution timestamps, execution status, and checksums.
- `DATABASECHANGELOGLOCK` locks the update process to prevent multiple Liquibase processes from running migrations concurrently against the same database.

Next, Liquibase creates the `liquibase_demo` table and inserts the `Hello Liquibase` row. If the migration fails, inspect the SQL error and database state before re-running. Depending on the DBMS and operation type, not every statement rolls back automatically within a single transaction.

### Step 4: Verify Results in the Database

Connect with a SQL client and run:

```sql
SELECT id, message FROM liquibase_demo;

SELECT id, author, filename, exectype, md5sum
FROM databasechangelog
WHERE id = '001-create-liquibase-demo';
```

The first query should return the `Hello Liquibase` row. The second query confirms the changeset appears in history. Column names in metadata tables may be case-folded by the DBMS; in PostgreSQL, unquoted identifiers are stored and queried in lowercase.

Run again:

```bash
liquibase --defaults-file=liquibase.properties update
```

The expected outcome is that no new changesets need to be applied. Liquibase relies on history and checksums to recognize already-executed changesets; the `insert` statement in the sample changeset is not executed repeatedly just because you invoke `update` again. This is migration history tracking, not a deduplication mechanism for arbitrary SQL statements executed outside Liquibase.

## 8. Testing Rollback in an Isolated Database

Only practice rollbacks on a test database or one that can be restored. Because the sample changeset's rollback uses `dropTable`, it deletes both the table and the sample data.

With CLI versions supporting `rollback-count`, you can reverse the most recent changeset with:

```bash
liquibase --defaults-file=liquibase.properties rollback-count --count=1
```

After this command, verify that the `liquibase_demo` table was dropped and the corresponding changeset was removed from deployed status in history per the rollback mechanism. Running `update` again will re-execute the changeset and recreate the table along with the sample row.

Before using rollback commands in a real project, confirm exact syntax for your running Liquibase version, inspect planned rollback SQL if previewing is supported, and evaluate data impact. Structural rollbacks cannot automatically restore deleted or overwritten data without backups or compensating actions. For critical data changes, design explicit rollbacks or a forward-fix strategy.

## 9. Integrating with Spring Boot

If the Spring Boot application is responsible for running migrations at startup, add `liquibase-core` and your DBMS JDBC driver to the application dependencies. Maven example with centrally managed versions:

```xml
<properties>
    <liquibase.version>4.x.y</liquibase.version>
    <postgresql.version>42.x.y</postgresql.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>${liquibase.version}</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Replace `4.x.y` and `42.x.y` with actual versions tested for compatibility; if your project uses Spring Boot dependency management, you can let the BOM manage versions per project convention.

Place the changelog at `src/main/resources/db/changelog/db.changelog-master.yaml`, then configure `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/appdb
    username: liquibase_app
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
```

`DB_PASSWORD` must be supplied from the runtime environment or a secret manager. Never put real passwords into a committed `application.yml`. When the application starts, Spring Boot configures the `DataSource` and Liquibase; Liquibase reads the changelog, connects to the database, and applies pending changesets before the application completes startup, according to application configuration and initialization order.

Do not accidentally allow both Spring Boot and the Liquibase CLI to execute migrations for the same release. Choose one owner for the migration step, align `liquibase-core`/CLI versions, and ensure both runners use the exact same changelog, schema, and DBMS configuration. If the CLI is used in the pipeline, the application may need auto-run disabled via environment-appropriate configuration.

## 10. Bringing the Workflow into CI/CD and Multiple Environments

When moving from a personal machine to a pipeline, keep the reviewed changelog unchanged and vary connection settings per environment:

| Environment | Connection Configuration | Required Controls |
|---|---|---|
| Local | Development database | Dedicated user, test data, easy to recreate |
| Test/CI | Ephemeral database or controlled shared test database | Automated `validate`, SQL preview, and migration; collect logs without secrets |
| Staging | DBMS and version close to production | Test runtime duration, data, rollbacks, and access privileges |
| Production | Operations-managed endpoints and secrets | Deployment approval, backup/recovery, change window, and outcome monitoring |

The pipeline should pin Liquibase and JDBC driver versions, load passwords from a secret manager, run `validate`, generate preview SQL for review, and execute `update` only after release conditions are satisfied. Never pass passwords in flags that get logged or store them inside changelogs. For production databases, the migration account needs privileges for approved changes, while the application runtime account should generally hold lower privileges.

Environments must deploy the exact same sequence of changesets in order. Never edit a changeset already executed in an earlier environment to make a later environment "match"; create an additional changeset instead. Monitor `DATABASECHANGELOG` to detect missing or divergent history across environments, and handle `DATABASECHANGELOGLOCK` states only after confirming no migration process is still running.

## 11. Diagnosing Initial Connection and Deployment Errors

| Symptom | Common Cause | Where to Check |
|---|---|---|
| Connection refused or timeout | Wrong host/port, database stopped, firewall, or container networking | Check server status, DNS, port, routing, and allowlists |
| Password authentication failed | Wrong user, password, or authentication policy | Check secret, user, and PostgreSQL authentication method |
| No suitable driver | Missing or incompatible JDBC JAR; malformed URL | Check classpath, driver version, and `jdbc:postgresql:` prefix |
| Database does not exist | Wrong database name or database not yet created | Verify URL and existing databases on the server |
| Permission denied for schema/table | User lacks privileges on schema or object | Check `CONNECT`, `USAGE`, `CREATE`, and necessary manipulation rights |
| Changelog file not found | Relative path resolved from an unexpected working directory | Check `changeLogFile`, `--defaults-file`, and working directory |
| Checksum validation failed | Executed changeset was modified or loaded content differs | Compare history, files, and versions; do not delete checksums to bypass errors |
| Liquibase lock is held | Another update process is running or prior run ended abnormally | Verify running processes and database state before handling the lock |

When an error occurs, save the error message with secrets stripped, the exact command executed, and the Liquibase, DBMS, and environment versions. Distinguish JDBC connection failures from changeset SQL errors: a successful connection does not guarantee migration statements will be accepted by the DBMS.

Never delete `DATABASECHANGELOG` or `DATABASECHANGELOGLOCK` to "reset" a failed deployment. These tables are Liquibase's history ledger and locking mechanism. Manual tampering can cause Liquibase to re-run already-applied changes, duplicating data or skewing history across environments. Handle locks only after verifying no active update process remains and understanding why the lock persisted.

## 12. Setup Completion Checklist

Before considering the first connection ready, verify:

- [ ] Java, Liquibase, and JDBC driver versions are identified and compatible.
- [ ] CLI locates the driver or Spring Boot has loaded the right dependency.
- [ ] Database is running and reachable from the machine executing migrations.
- [ ] JDBC URL, database, user, and target schema are verified.
- [ ] Migration account has sufficient scoped privileges; secrets come from environment/secret manager.
- [ ] Liquibase reads the right defaults file and changelog.
- [ ] `validate` succeeds and SQL from `update-sql` has been reviewed.
- [ ] `update` creates the sample table and one data row as expected.
- [ ] `DATABASECHANGELOG` records the changeset; a subsequent `update` does not re-run it.
- [ ] Rollback has been tested on a recoverable database and data impact is understood.
- [ ] Migration ownership in Spring Boot or CI/CD is agreed upon to avoid concurrent runs.

Once all criteria above pass, you have a verifiable Liquibase connection and a sample changeset recorded in history. From this foundation, grow the changelog with small changesets, use preconditions to verify required database state, keep deployed changesets immutable for stable checksums, and promote the exact same validated workflow across development, test, staging, and production.
