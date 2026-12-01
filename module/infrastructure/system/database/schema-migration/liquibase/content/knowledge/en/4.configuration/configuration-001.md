# Configuring JDBC Connections and Selecting the Target Database

Liquibase can only inspect and apply migrations when it connects to the exact database that needs to be managed. Therefore, configuring the JDBC connection and selecting the target database is the foundational step of every Liquibase run. A proper configuration must specify the database management system (DBMS), host and port, target database or service, JDBC driver, account credentials, default schema, and the location where Liquibase stores its history tables.

This lesson belongs to the **Configuration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. This module helps you manage schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations and rollbacks; coordinate across multiple environments; and integrate with Spring Boot or CI/CD.

After this lesson, you will be able to read and construct JDBC URLs, select the right target database, distinguish between a database, an application schema, and the Liquibase metadata schema, configure connections in Spring Boot or the Liquibase CLI, manage credentials securely, and verify the connection before running migrations.

## 1. How Does Liquibase Connect to a Database?

Liquibase uses JDBC (Java Database Connectivity) to work with relational databases. JDBC provides a common interface for Java applications to open connections, send SQL statements, and read DBMS metadata. Each DBMS requires a corresponding JDBC driver to translate JDBC calls into the protocol understood by the database server.

A Liquibase connection typically requires the following components:

| Component | Meaning | Example |
|---|---|---|
| DBMS | The database management system running the database | PostgreSQL, MySQL, SQL Server, Oracle |
| JDBC URL | Identifies the target host and database or service | jdbc:postgresql://db-dev:5432/orders |
| JDBC driver | Java library implementing JDBC for the DBMS | PostgreSQL JDBC Driver |
| Username | The account Liquibase uses to log in | liquibase_migrator |
| Password | Authentication secret for the account | Provisioned from a secret store |
| Default schema | Default schema for resolving objects without an explicit schema | app |
| Liquibase schema | Schema storing Liquibase tracking tables, if configured separately | liquibase_meta |

High-level connection flow:

~~~mermaid
flowchart TD
    A[Spring Boot or Liquibase CLI] --> B[JDBC URL and credentials]
    B --> C[JDBC Driver]
    C --> D[Target database]
    D --> E[Read metadata and DATABASECHANGELOG]
    E --> F[Compare changelog and changesets]
    F --> G[Execute migration when requested]
    G --> H[Update deployment history]
~~~

Once connected successfully, Liquibase identifies the database type through the JDBC connection and metadata, then uses the DBMS compatibility layer to generate SQL and manage its internal tables. Thus, the JDBC URL is not merely a configuration string: it determines which database Liquibase operates on.

## 2. Reading JDBC URL Structure

A JDBC URL typically begins with the **jdbc:** prefix and contains the driver or DBMS identifier, followed by the host and target database information. The exact syntax depends on the driver vendor.

Some common formats:

| DBMS | JDBC URL Pattern | Commonly Used Driver Class |
|---|---|---|
| PostgreSQL | jdbc:postgresql://HOST:5432/DATABASE | org.postgresql.Driver |
| MySQL | jdbc:mysql://HOST:3306/DATABASE | com.mysql.cj.jdbc.Driver |
| MariaDB | jdbc:mariadb://HOST:3306/DATABASE | org.mariadb.jdbc.Driver |
| SQL Server | jdbc:sqlserver://HOST:1433;databaseName=DATABASE | com.microsoft.sqlserver.jdbc.SQLServerDriver |
| Oracle | jdbc:oracle:thin:@//HOST:1521/SERVICE_NAME | oracle.jdbc.OracleDriver |
| H2 | jdbc:h2:mem:DATABASE | org.h2.Driver |

The ports in the table are common defaults; real environments may use different ports. The driver class can also be auto-detected by JDBC through driver registration, but declaring it explicitly makes diagnostics and configuration easier to read.

### 2.1. Host and Database Components

For PostgreSQL, the URL:

~~~text
jdbc:postgresql://db-staging.internal:5432/orders
~~~

means connecting to the host db-staging.internal, port 5432, database orders. Schemas such as app or reporting are namespaces inside that database, not a replacement for the database name in the URL.

For SQL Server, the database name is commonly passed using the databaseName property:

~~~text
jdbc:sqlserver://sql-staging.internal:1433;databaseName=orders
~~~

For Oracle, the trailing part of the service-name URL format identifies the database service the client connects to:

~~~text
jdbc:oracle:thin:@//oracle-staging.internal:1521/ORDERS_SVC
~~~

Do not copy a JDBC URL directly from one DBMS to another. Each driver has its own rules for host, port, database, service name, encryption parameters, timeouts, and connection options.

### 2.2. Additional Parameters

Some drivers allow appending properties to the JDBC URL to configure TLS, timeouts, encoding, timezone, or connection behavior. For example, the PostgreSQL driver supports URL parameters as a query string; SQL Server uses semicolon-separated property syntax.

Only add parameters according to the documentation for the exact driver and version in use. Do not enable options that bypass TLS certificate verification in real environments to fix connection errors. When a database requires encryption, configure certificate and hostname verification in accordance with your organization's security policy.

Avoid placing usernames or passwords directly in the URL. Separate credentials into dedicated configuration so permissions are easier to manage, secrets can be rotated, and secrets are not leaked in logs.

## 3. Distinguishing DBMS, Database, Catalog, and Schema

These concepts are frequently confused, leading to situations where Liquibase connects successfully but creates objects in the wrong place.

- **DBMS** is the database management software, such as PostgreSQL or SQL Server.
- **Database** is a specific database instance on a server or service.
- **Catalog** is the database-level identifier or object collection in the DBMS's model; its usage varies across management systems.
- **Schema** is a namespace containing tables, views, sequences, procedures, and other objects within a database.
- **Default schema** is the default schema used when a statement does not specify a schema explicitly.
- **Liquibase schema** is the schema chosen to store metadata tables such as DATABASECHANGELOG and DATABASECHANGELOGLOCK.

The relationship between database and schema is not identical across all DBMSs:

| DBMS | Target Database | Schema |
|---|---|---|
| PostgreSQL | Selected in the JDBC URL | Multiple schemas can coexist within a single database |
| SQL Server | Selected via databaseName | Schemas such as dbo, sales, and app reside inside the database |
| Oracle | Service or database selected via connection | Schema is tied to a user; current schema may differ from the login user |
| MySQL | Most operations treat database and schema as nearly synonymous | The database is typically the primary namespace selected in the URL |

For example, in PostgreSQL, the URL selects the orders database, while defaultSchemaName can select the app schema. If Liquibase needs to store history in a separate schema, liquibaseSchemaName can be configured as liquibase_meta.

These two settings serve different purposes:

- **defaultSchemaName**: the default schema for application objects manipulated by the changelog when no schema is explicitly specified.
- **liquibaseSchemaName**: the schema where Liquibase's internal tracking tables are stored.

If no separate metadata schema is configured, the tracking tables are usually created in the default schema used by the connection. Verify the actual schema and account permissions before deploying. Setting defaultSchemaName does not mean you have selected the right database; the target database is still determined by the JDBC URL and connection settings.

## 4. Selecting the Right Target Database

A single server may host multiple databases, clusters, or services. Similar database names across development, test, staging, and production increase the risk of running migrations against the wrong environment.

Before configuring, clearly identify:

1. **Environment**: local, development, test, staging, or production.
2. **Host**: exact hostname or endpoint, port, and permitted network zone.
3. **Database or service**: PostgreSQL/MySQL/SQL Server database name or Oracle service name.
4. **Application schema**: the schema where changesets should create or modify objects.
5. **Metadata schema**: where DATABASECHANGELOG and DATABASECHANGELOGLOCK are stored.
6. **Account**: the principal granted the proper permissions for migrations on that database and schema.

Do not use localhost out of habit in every environment. Inside a container, localhost points to the container running Liquibase or the application itself; a database in another container usually requires its service name or hostname on the container network. In a CI runner, localhost does not automatically point to your development machine's database either.

Use dedicated endpoints for each environment and configure them through Spring profiles, environment variables, or a secret manager. Do not rely on branch names or contexts to automatically infer the target database. Contexts and labels filter which changesets are applied after Liquibase has connected; they do not replace endpoint configuration.

### 4.1. Do Not Confuse Database with Schema

Suppose a PostgreSQL system has a database named orders containing two schemas: app and liquibase_meta.

- The JDBC URL selects the orders database.
- defaultSchemaName: app ensures application objects without an explicit schema resolve to app.
- liquibaseSchemaName: liquibase_meta places Liquibase's history tables into the metadata schema.

If the URL accidentally points to the orders_test database, setting the default schema to app will still not bring the connection back to the orders database. Therefore, verify the URL and database first, and configure the schemas afterward.

### 4.2. Verifying Database Identity After Connecting

Before running update, you can execute a read-only query appropriate for the DBMS to confirm the connection is using the expected database and user.

PostgreSQL:

~~~sql
SELECT current_database(), current_schema(), current_user;
~~~

MySQL:

~~~sql
SELECT DATABASE(), CURRENT_USER();
~~~

SQL Server:

~~~sql
SELECT DB_NAME(), SCHEMA_NAME(), SYSTEM_USER;
~~~

Oracle:

~~~sql
SELECT
    SYS_CONTEXT('USERENV', 'DB_NAME') AS database_name,
    SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') AS current_schema,
    USER AS connected_user
FROM dual;
~~~

Cross-check the output against the expected environment and release details. These queries confirm the current connection session; they do not replace permission checks or migration content reviews.

## 5. JDBC Drivers and Dependencies

Liquibase requires the corresponding driver to be on the classpath where Liquibase runs. Installing a driver for an application does not mean every way of running Liquibase will automatically see that driver.

Examples of common Maven artifacts:

| DBMS | Maven Artifact |
|---|---|
| PostgreSQL | org.postgresql:postgresql |
| MySQL | com.mysql:mysql-connector-j |
| MariaDB | org.mariadb.jdbc:mariadb-java-client |
| SQL Server | com.microsoft.sqlserver:mssql-jdbc |
| Oracle | com.oracle.database.jdbc:ojdbc11 |
| H2 | com.h2database:h2 |

The artifact name and version must be chosen based on the Java runtime, DBMS, and vendor compatibility matrix. For Oracle, how you obtain the dependency may depend on the version and repository used by your organization.

There are three common scenarios:

- **Spring Boot application**: the driver must be on the application's runtime classpath. If Liquibase starts with the application and uses the application's DataSource, that driver is typically shared.
- **Liquibase CLI**: the driver must be on the CLI classpath, such as being provided in a library directory or via the appropriate classpath option. Dependencies of another application are not automatically visible to the CLI.
- **Liquibase Maven/Gradle plugin**: the driver must be configured within the classpath scope used by the plugin. Check the documentation for the plugin and version you are running.

An incompatible driver can cause connection failures even when the JDBC URL looks correct. Check the driver, Java, Liquibase, and DBMS versions together, especially when upgrading any component.

## 6. Configuring Connections in Spring Boot

Spring Boot can auto-configure Liquibase when the application has the Liquibase dependency and configuration is enabled. In the typical setup, Liquibase uses the application's DataSource. The spring.datasource.* properties define the application's primary connection.

PostgreSQL example with a shared DataSource:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-dev.internal:5432/orders
    username: app_migrator
    password: "<inject-at-runtime>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: liquibase_meta
~~~

In this example, Liquibase uses the datasource connection provided by Spring Boot. The app_migrator account needs permissions to execute migrations and manage metadata tables in the selected schemas. If the application's runtime account should not hold DDL privileges, consider configuring a dedicated migration connection.

### 6.1. Using a Separate Connection for Liquibase

In production systems, the application account usually only needs read/write permissions on business data, whereas the migration account needs privileges to create or alter database objects. A separate Liquibase connection can be configured using the spring.liquibase.* properties:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-prod.internal:5432/orders
    username: orders_app
    password: "<inject-app-secret>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: jdbc:postgresql://db-prod.internal:5432/orders
    user: orders_migrator
    password: "<inject-migration-secret>"
    driver-class-name: org.postgresql.Driver
    default-schema: app
    liquibase-schema: liquibase_meta
~~~

Here, the application and Liquibase connect to the same database using different principals. The orders_migrator account is granted DDL privileges and permissions required for the tracking tables; the orders_app account receives only the runtime permissions it needs.

If multiple DataSources are configured in Spring Boot, explicitly designate the DataSource for Liquibase, such as with a bean annotated with **@LiquibaseDataSource**, or configure dedicated Liquibase URL/user/password settings in a manner appropriate for your Spring Boot version. Avoid letting Liquibase accidentally pick up a DataSource that does not point to the database requiring migration.

### 6.2. Configuring by Profile and Environment

Profiles can be used to separate development, staging, and production endpoints:

~~~yaml
# application-dev.yml
spring:
  datasource:
    url: jdbc:postgresql://db-dev.internal:5432/orders_dev
    username: orders_app_dev
  liquibase:
    url: jdbc:postgresql://db-dev.internal:5432/orders_dev
    user: orders_migrator_dev
~~~

~~~yaml
# application-staging.yml
spring:
  datasource:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    username: orders_app_staging
  liquibase:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    user: orders_migrator_staging
~~~

These examples only illustrate how to separate endpoints and usernames; passwords should be injected from a secret manager or runtime configuration system. Do not put real passwords into profile files committed to Git.

Verify the active profile in the deployment environment. A wrong profile can cause the application to start and run migrations against an unintended database.

## 7. Configuring with the Liquibase CLI

When running Liquibase standalone, configuration is typically placed in a liquibase.properties file or passed via command-line arguments. A properties file helps store non-sensitive values and reuse configurations.

Example:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://localhost:5432/orders_dev
username=orders_migrator
driver=org.postgresql.Driver
defaultSchemaName=app
liquibaseSchemaName=liquibase_meta
~~~

Do not store real passwords in configuration files committed to a repository. Supply passwords at runtime via a secret store, CI/CD secret injection, or an organization-approved secret input method. Be cautious with command-line arguments because some operating systems and monitoring tools may log the command line.

Example status check command:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  --url=jdbc:postgresql://localhost:5432/orders_dev \
  --username=orders_migrator \
  --driver=org.postgresql.Driver \
  status --verbose
~~~

Option syntax and configuration file loading behavior may differ between Liquibase versions. Check liquibase --help and the documentation for the version you are using before adding commands to a pipeline.

A shared configuration should retain the changelog path and stable settings. URLs, usernames, and secrets that vary by environment should be supplied from the deployment configuration of each respective environment.

## 8. Database Permissions for Liquibase

The connection account needs sufficient permissions to execute the changesets in the changelog and manage the metadata tables. Exact permissions depend on the DBMS, schemas, change types, and security policies.

Typically, the migration account may need:

- Permission to connect to the target database or service.
- Permission to read metadata required to inspect schemas.
- Permission to create, alter, or drop objects within the approved migration scope.
- Permission to create and update DATABASECHANGELOG and DATABASECHANGELOGLOCK in the metadata schema.
- Permission to operate on sequences, procedures, views, triggers, or data if the changelog contains such changes.

Do not grant full database server administrator privileges if migrations only need to manage a single database and specific schemas. The Liquibase account should follow the principle of least privilege.

Two account groups should be distinguished:

| Account | Purpose | Typical Permissions |
|---|---|---|
| Migration user | Runs Liquibase during startup or a controlled pipeline | DDL/DML privileges needed for changesets and permissions to manage history tables |
| Application runtime user | Serves application queries after deployment | Business read/write permissions as required, usually without DDL privileges |

If Liquibase runs every time the application starts, evaluate whether the application account and deployment mechanism are appropriate to carry migration privileges. Many systems opt for a dedicated migration step in the pipeline to control permissions and execution timing.

## 9. Verifying the Connection Before Running Migrations

Do not start directly with update immediately after editing a URL. Verify step by step from configuration to database state.

Recommended verification workflow:

1. Confirm the JDBC URL points to the right hostname, port, and database/service.
2. Confirm the driver is on the classpath and compatible with the DBMS.
3. Verify DNS, routing, firewall, VPN, or container networking.
4. Confirm username/password are sourced from the right environment's secret store.
5. Confirm the user can log in and see the expected database/schema.
6. Confirm permissions to create or update objects and Liquibase metadata tables.
7. Run status check and changelog validation commands.
8. Generate the preview SQL, review its contents, and only then run update.

Commonly used Liquibase commands:

~~~bash
liquibase status --verbose
liquibase validate
liquibase update-sql
liquibase update
~~~

- **status --verbose** shows which changesets are pending based on the current history and conditions.
- **validate** checks the changelog for validity against Liquibase rules; this command does not execute migrations.
- **update-sql** generates the preview SQL for eligible changesets without applying them to the database.
- **update** executes the selected changes against the target database.

status and update-sql still require valid connection configuration to compare against the database. validate does not replace endpoint verification. Only run update after the environment, permissions, and preview SQL have been verified.

In pipelines, record the environment, non-sensitive database identifier, changelog artifact version, and review outcome. Avoid logging passwords, tokens, or full JDBC URLs if the URL contains secrets.

## 10. Separating Connection Configuration from Changelog Logic

The changelog should describe schema and data changes. Endpoints, usernames, and passwords should be supplied by deployment configuration. That way, the same changelog artifact can move through development, test, staging, and production under a controlled workflow.

Do not create separate changelogs just to swap URLs or passwords for each environment. Genuine differences in DBMS or environment structure can be expressed with appropriate attributes such as dbms, context, label, or precondition; however, target database selection must remain in the connection configuration.

For example, if a changeset is intended only for PostgreSQL, you can restrict the DBMS in the changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: db-team
      dbms: postgresql
      changes:
        - createTable:
            schemaName: app
            tableName: migration_audit
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

The dbms attribute helps Liquibase decide whether the changeset applies to the DBMS of the current connection. It does not switch the connection to PostgreSQL, nor does it protect against misconfiguring a different PostgreSQL database.

Preconditions can verify certain assumptions about the database, schema, or objects before execution. This is an additional safeguard; preconditions should not replace configuring the right URL and verifying the environment.

## 11. Protecting Connection Information

Connection information often includes internal endpoints, usernames, passwords, and TLS parameters. Manage them as controlled operational configuration.

- Do not commit passwords, tokens, or private keys to Git.
- Retrieve secrets from a secret manager, vault, deployment platform, or equivalent security mechanism.
- Use separate accounts per environment to limit blast radius if credentials are exposed.
- Rotate credentials on schedule and re-verify pipelines after rotation.
- Restrict read permissions on configuration files and logs that contain connection details.
- Do not enable certificate verification bypass modes in production.
- Avoid passing passwords directly on the command line if tools may log arguments.
- Do not write secrets into changelogs, preconditions, comments, or migration parameters.

Some drivers support passing credentials through dedicated properties or a DataSource. Choose a mechanism supported by your framework and secret manager, and ensure secrets never appear in error logs or deployment reports.

## 12. Common Connection Errors

| Error or Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| No suitable driver | Missing JDBC driver or URL not supported by the driver | Check dependencies, classpath, and JDBC URL prefix. |
| ClassNotFoundException for driver | Driver class declared but corresponding JAR is missing | Add the correct artifact and check the classpath where Liquibase actually runs. |
| Connection refused | Wrong host/port, database not listening, or blocked by firewall | Check endpoint, service status, port, and network route. |
| Unknown host | Incorrect DNS or hostname cannot be resolved from runtime | Check DNS from the exact host/container/runner executing Liquibase. |
| Authentication failed | Wrong username/password, locked user, or mismatched auth method | Check secrets for the right environment and DBMS authentication policy. |
| Database or service does not exist | Wrong database name, catalog, or Oracle service name | Check the JDBC URL and the database/service catalog on the server. |
| Permission denied | User lacks connect, schema, or DDL/metadata privileges | Check grants on the target database and metadata schema. |
| SSL handshake or certificate error | TLS misconfigured or certificate not trusted | Check truststore, certificate chain, hostname, and driver parameters. |
| Migration creates tables in the wrong schema | Incorrect default schema or Liquibase schema | Verify current schema, defaultSchemaName, and liquibaseSchemaName. |
| App connects to the right DB but Liquibase connects to the wrong one | Liquibase has separate URL/user or is bound to the wrong DataSource | Check spring.datasource.*, spring.liquibase.*, and the selected DataSource. |
| Works locally but fails in CI | Differences in DNS, network, secrets, driver classpath, or profile | Check configuration and permissions from the CI runner itself. |

When troubleshooting, collect full error details while masking passwords, tokens, and secret parameters. A Connection refused message is usually a network or service issue; Permission denied typically points to grants; and No suitable driver usually involves the classpath or URL.

## 13. Hands-On Exercise: Configuring Liquibase for Development PostgreSQL

The goal is to configure Liquibase to connect to the orders_dev database, using the application schema app and the metadata schema liquibase_meta.

### Step 1: Prepare the Database and Account

Have an administrator or your local environment create the orders_dev database, the required schemas, and the migration account. The account must have connect permission, the necessary privileges on the application schema, and permission to manage history tables in the metadata schema.

Do not assume that because the database exists, the schemas already exist or the user has sufficient privileges.

### Step 2: Check the JDBC Driver

Ensure the PostgreSQL JDBC Driver is on the application's runtime classpath or the Liquibase CLI classpath. Verify the driver version is compatible with your Java runtime and PostgreSQL server.

### Step 3: Declare the Connection

Spring Boot configuration example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders_dev
    username: orders_app
    password: "<inject-app-secret>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: jdbc:postgresql://localhost:5432/orders_dev
    user: orders_migrator
    password: "<inject-migration-secret>"
    driver-class-name: org.postgresql.Driver
    default-schema: app
    liquibase-schema: liquibase_meta
~~~

Replace endpoints and secrets according to your actual environment. Do not use this local configuration for production without changing the endpoint, principals, secrets, and network policies.

### Step 4: Confirm Connection Identity

Run the read-only query:

~~~sql
SELECT current_database(), current_schema(), current_user;
~~~

Ensure the database is orders_dev and the user is the expected account. Separately verify that the metadata schema already exists or can be created under the granted permissions.

### Step 5: Inspect Status and Preview SQL

Run status --verbose, validate, and update-sql using the same connection configuration. Review the generated SQL to confirm changesets target the intended schema and contain no unexpected operations.

### Step 6: Execute and Verify

Only after reviewing, run update against the development database. Then verify:

- Application objects appear in the app schema.
- DATABASECHANGELOG and DATABASECHANGELOGLOCK reside in the expected metadata schema.
- History records the correct changesets, authors, files, and execution results.
- The application can connect using its separate runtime account.
- Logs do not expose credentials.

Repeat this process on staging using the staging environment configuration. Do not copy DATABASECHANGELOG history data from development to staging.

## 14. Pre-Run Liquibase Checklist

- [ ] The JDBC URL specifies the correct host, port, and database/service.
- [ ] The DBMS and JDBC driver are compatible with the Java, Liquibase, and database versions.
- [ ] The driver is on the classpath of the exact process running Liquibase.
- [ ] Username/password are pulled from the secret source of the correct environment.
- [ ] The account has connect permission, migration privileges, and history table management privileges.
- [ ] Database, default schema, and Liquibase schema are clearly distinguished.
- [ ] Current database/user has been verified via a read-only query or equivalent tool.
- [ ] The expected Spring profile, DataSource, or Liquibase CLI configuration is active.
- [ ] Status has been checked, the changelog validated, and the preview SQL reviewed.
- [ ] Endpoints and secrets are not written into logs or repositories.
- [ ] update is run only after the environment and changes have been confirmed.

Good connection configuration ensures Liquibase executes migrations against the right database, the right schema, and with the right permissions. By clearly separating the JDBC URL, DBMS, application schema, metadata schema, and migration account, engineering teams can reuse the same changelog across environments while maintaining strict control over where changes are applied.
