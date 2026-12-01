# Integrating Liquibase via the Java API for Specialized Needs

## 1. When Should You Invoke Liquibase via the Java API?

In Java applications, Liquibase is typically launched via the CLI, build plugins, CI/CD jobs, or Spring Boot auto-configuration. Those options fit most migration workflows because they decouple database changes from business logic and keep deployment configuration easy to control.

There are cases that require direct integration via the Java API: a multi-tenant database platform needing to select target databases from verified configuration; a provisioning tool needing to initialize schemas immediately after creating a database; an internal admin app running `validate`/`status`/`update` under a custom approval workflow; or a system requiring programmatically controlled `ResourceAccessor`, parameters, and callbacks.

The Java API lets a program construct a `Database` object, connect Liquibase to a changelog, set contexts/labels/parameters, and invoke operations such as `validate`, `update`, or `rollback`. The API does not waive Liquibase's core principles: changesets still carry identities, checksums, preconditions, `DATABASECHANGELOG` history, and `DATABASECHANGELOGLOCK` locking; transactions and DDL still obey DBMS behavior.

This lesson belongs to the **Extensions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's objective is mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **integrating Liquibase via the Java API for specialized needs**.

After this lesson, you should be able to:

1. Distinguish cases that genuinely require the Java API from cases suited to CLI/CI/CD or Spring Boot auto-configuration.
2. Create a `Database` from a JDBC `Connection` and let Liquibase detect the DBMS.
3. Choose an appropriate `ResourceAccessor` for classpath, filesystem, or custom resource sources.
4. Invoke `validate`, `update`, and `rollback` with appropriate contexts/labels.
5. Pass changelog parameters safely.
6. Manage the lifecycle of connections, `Database`, `Liquibase`, and exceptions.
7. Prevent duplicate migrations across the Java API, Spring Boot, and pipelines.
8. Test API integration on real DBMS engines, inspecting history, locks, and schema results.

## 2. Appropriate Use Cases

The Java API is valuable when orchestration logic must reside inside a controlled Java program:

- **Database provisioning:** after the platform creates a new database/tenant, a service bootstraps the initial schema.
- **Database-per-tenant multi-tenancy:** an orchestrator iterates over an authorized tenant registry and runs migrations per database.
- **Internal administration tools:** exposing `validate`, pending changeset inspection, or migration execution behind an approval workflow.
- **Custom changelog sources:** changelogs packaged inside bundles, custom classloaders, or a controlled `ResourceAccessor`.
- **Specialized application integration:** passing parameters or selecting contexts/labels from verified configuration.
- **Testing/diagnostics:** a test harness initializes a database, applies changelogs, and verifies schemas.

Do not invoke the API merely to replace a simple `update` command in a pipeline. If the CLI or a migration job already satisfies requirements, using the Java API adds responsibility for connection lifecycles, exceptions, logging, version compatibility, and access control.

### 2.1. Never Run Migrations Per Business Request

Never invoke Liquibase `update` when a user logs in, places an order, or calls a normal request endpoint. Migrations are broad structural/data operations capable of locking databases. Run them at provisioning time, release time, or inside an orchestrated admin workflow.

If a system has hundreds of tenants, never launch hundreds of concurrent migrations simply because the Java API lets you spawn threads. Enforce concurrency limits, timeouts, retry policies, and per-tenant status observability.

## 3. Core Classes in the API

A typical JDBC integration uses the following components:

| Component | Role |
|---|---|
| `DataSource` / JDBC `Connection` | Provides a connection to the target database |
| `JdbcConnection` | Wraps a JDBC `Connection` for Liquibase |
| `DatabaseFactory` | Selects the `Database` implementation matching the DBMS |
| `Database` | Represents the database and engine-specific capabilities |
| `ResourceAccessor` | Locates master changelogs, included files, and SQL files |
| `Liquibase` | Coordinates changelogs, changesets, history, locks, and migration commands |
| `Contexts` | Filters changesets by context |
| `LabelExpression` | Filters changesets by label |
| `ChangeLogParameter` | Provides placeholder substitution values in changelogs |

Package names, constructors, and overloads may vary across Liquibase versions. The examples below illustrate common Liquibase 4.x Java APIs; align library versions and consult Javadoc for your exact version before integrating into production.

## 4. Declaring Dependencies and Managing Versions

In Java projects, the core library is typically `liquibase-core`. With Spring Boot, prefer the BOM/dependency management aligned with your Boot version to avoid mixing an incompatible Liquibase version with auto-configuration or extensions.

Minimal Maven example:

~~~xml
<dependency>
    <groupId>org.liquibase</groupId>
    <artifactId>liquibase-core</artifactId>
</dependency>
~~~

If the project does not use a BOM or dependency management, declare an explicit, tested version. Never copy an arbitrary version across projects.

Additional checks:

- Java runtime version.
- JDBC driver version.
- Minimum DBMS version.
- Liquibase extensions in use.
- How changelogs and SQL resources are packaged.
- Ensure two versions of `liquibase-core` do not appear via transitive dependencies.

In Spring Boot environments, inspect the dependency tree to see the actually resolved version rather than looking only at one build file declaration.

## 5. Basic JDBC Integration Flow

A Java API workflow typically follows these steps:

1. Obtain a JDBC `Connection` from a `DataSource` configured for migrations.
2. Wrap it with `JdbcConnection`.
3. Call `DatabaseFactory` to detect the DBMS and construct the appropriate `Database` implementation.
4. Create a `ResourceAccessor` to locate changelogs.
5. Instantiate `Liquibase` with the master changelog path, `ResourceAccessor`, and `Database`.
6. Set parameters, contexts, and labels if needed.
7. Run `validate` prior to `update` when required by workflow.
8. Run `update` or another approved operation.
9. Log results, close resources, and return status to the caller.

Diagram:

~~~text
Provisioning / Release Orchestrator
              |
              v
       Select tenant/database
              |
              v
       DataSource gets JDBC
              |
              v
       JdbcConnection wrapper
              |
              v
       DatabaseFactory
              |
              v
      Database implementation
              |
              +------ ResourceAccessor
              |               |
              v               v
          Liquibase <---- Master changelog
              |
       parameters / contexts / labels
              |
       validate -> update/rollback
              |
              v
 DATABASECHANGELOG + DATABASECHANGELOGLOCK
              |
              v
     Post-check schema and data
~~~

Liquibase must receive the exact target database and exact changelog artifact. Never select a tenant solely from a raw client-supplied string; resolve tenant/database mappings from a trusted configuration or registry.

## 6. Example: Calling `update` via the Java API

The example below shows a method receiving a `DataSource` configured for migrations, with the master changelog located on the classpath:

~~~java
import java.sql.Connection;
import java.sql.SQLException;

import javax.sql.DataSource;

import liquibase.Contexts;
import liquibase.LabelExpression;
import liquibase.Liquibase;
import liquibase.database.Database;
import liquibase.database.DatabaseFactory;
import liquibase.database.jvm.JdbcConnection;
import liquibase.exception.LiquibaseException;
import liquibase.resource.ClassLoaderResourceAccessor;

public final class LiquibaseRunner {

    private static final String CHANGELOG =
        "db/changelog/db.changelog-master.yaml";

    private LiquibaseRunner() {
    }

    public static void update(DataSource migrationDataSource)
            throws SQLException, LiquibaseException {

        try (Connection connection = migrationDataSource.getConnection()) {
            Database database =
                DatabaseFactory.getInstance()
                    .findCorrectDatabaseImplementation(
                        new JdbcConnection(connection)
                    );

            try (Liquibase liquibase = new Liquibase(
                    CHANGELOG,
                    new ClassLoaderResourceAccessor(),
                    database)) {

                liquibase.validate();

                Contexts contexts = new Contexts("production");
                LabelExpression labels = new LabelExpression("release");

                liquibase.update(contexts, labels);
            }
        }
    }
}
~~~

Key points to understand:

- `CHANGELOG` is relative to the classpath resource accessor; do not prepend `src/main/resources`.
- `ClassLoaderResourceAccessor` locates the changelog and child files on the classpath. Referenced SQL files must also be packaged.
- `DatabaseFactory` detects the DBMS from the JDBC connection and selects the matching implementation.
- `validate` checks changelog structure and Liquibase-supported checks; it does not prove every SQL statement will succeed or run with safe performance.
- `update` applies pending changesets matching the contexts/labels.
- This example uses one connection per run. Never share a single JDBC `Connection` or `Liquibase` instance across multiple threads.
- `Liquibase` closes the `Database` on close; the outer `try-with-resources` also closes the `Connection`. JDBC `close` is usually idempotent, but in real integrations verify the exact ownership and lifecycle rules of your pinned version.

If your Liquibase version differs in constructors or `AutoCloseable` support, adapt to the exact version's API/Javadoc. Do not mix examples across major versions.

## 7. `DataSource` and Connection Privileges

Configure a dedicated `DataSource` for the migration role if the runtime role lacks DDL privileges. For example, a `DataSource` provisioned from a secret store or release config:

~~~java
DataSource migrationDataSource = migrationDataSourceProvider
    .forEnvironment(environmentId);
~~~

This snippet represents an internal provider; exact `DataSource` construction depends on your project's framework and secret manager.

Principles:

- The URL must point to the exact target database/cluster.
- Credentials should only be granted to processes authorized to run migrations.
- TLS and database authentication must comply with platform policy.
- A small pool size is usually sufficient because migration is an orchestration task, not user traffic.
- Connection timeouts and socket/query timeouts must be configured.
- Never log passwords or URLs containing secrets.
- Never reuse the runtime `DataSource` if the runtime principal lacks DDL rights.
- Never grant superuser solely to make a changeset run.

In multi-tenant systems, each `DataSource` must map to a verified tenant. Never construct URLs from arbitrary input or allow callers to supply arbitrary hostnames/databases.

## 8. `DatabaseFactory` and DBMS Detection

Do not parse URLs yourself to pick a `Database` implementation manually when Liquibase can detect it via JDBC metadata.

~~~java
Database database =
    DatabaseFactory.getInstance()
        .findCorrectDatabaseImplementation(
            new JdbcConnection(connection)
        );
~~~

The `Database` implementation handles differences in syntax, data types, transactions, and metadata per DBMS.

After creating `Database`, you can log non-sensitive details like DBMS name and version for auditing. Before running `update`, confirm the database/catalog/schema matches the intended environment.

If using a custom `Database` implementation or extension, register it using your Liquibase version's service discovery mechanism and test it against the real JDBC driver. Never force misidentification of a DBMS just to bypass a compatibility check.

## 9. `ResourceAccessor` and Locating Changelogs

`ResourceAccessor` abstracts how Liquibase reads changelogs, SQL files, and related resources.

Common options:

| `ResourceAccessor` | Resource Source | When Appropriate |
|---|---|---|
| `ClassLoaderResourceAccessor` | Classpath/classloader | Java apps packaging changelogs inside JARs |
| `DirectoryResourceAccessor` | Filesystem directory | Migration bundles mounted or extracted on disk |
| `CompositeResourceAccessor` | Combines multiple accessors | Changelogs and SQL reside across controlled sources |
| Custom accessor | Application-supplied source | Internal artifact stores or verified bundles |

Classpath example:

~~~java
ResourceAccessor accessor = new ClassLoaderResourceAccessor();
~~~

Filesystem example:

~~~java
ResourceAccessor accessor =
    new DirectoryResourceAccessor(
        Path.of("/opt/orders/migrations")
    );
~~~

Exact `DirectoryResourceAccessor` constructors may vary by version. On filesystems, control read permissions, bundle versioning, and prevent untrusted users from modifying contents after release approval.

### 9.1. Include Paths

If the master changelog lives at `db/changelog/db.changelog-master.yaml` and includes `changes/001-create-table.yaml`, use `relativeToChangelogFile` appropriately so paths resolve relative to the including changelog.

Never manually prepend prefixes multiple times. A common mistake is using the classpath root while adding `db/changelog` to both the master path and child paths in a way that duplicates the prefix.

### 9.2. Custom `ResourceAccessor`

Only write a custom accessor when the resource source is genuinely specialized. An accessor must:

- Return exact contents for the path Liquibase requests.
- Handle encoding consistently, typically UTF-8.
- Provide deterministic lookup order without relying on random ordering.
- Block path traversal or out-of-scope access.
- Return immutable resources throughout an entire `update` run.
- Be tested for `include`, `includeAll`, and SQL files.
- Guarantee an artifact's contents do not change between `validate` and `update`.

If contents come from object storage or an internal repository, fetch/resolve a verified immutable bundle before running migrations instead of reading a mutable file that could change mid-run.

## 10. Passing Changelog Parameters

Liquibase allows passing parameters to substitute placeholders in changelogs. With the Java API, you can set parameters on the `Liquibase` object before `validate`/`update`.

Changelog example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 501-create-tenant-table
      author: platform-team
      changes:
        - createTable:
            schemaName: \${appSchema}
            tableName: tenant_note
            columns:
              - column:
                  name: note_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Java example:

~~~java
liquibase.setChangeLogParameter("appSchema", "app");
liquibase.validate();
liquibase.update(new Contexts("production"), new LabelExpression());
~~~

Verify method names and parameter types against your active API version. Parameters must be set before Liquibase parses/validates the changelog.

Parameter substitution is textual replacement, not prepared-statement binding. For schema/table/role identifiers:

- Accept values only from an allowlist.
- Validate identifier formatting per DBMS.
- Never source values directly from requests or headers.
- Never accept raw SQL fragments from callers.
- Review resolved SQL before running in production.

Never use parameters to inject passwords/tokens into changelogs. Connection secrets must come from the `DataSource` or secret manager.

## 11. Contexts and Labels

Contexts and labels select which changesets run per environment or purpose. The Java API accepts them via `Contexts` and `LabelExpression`.

Example:

~~~java
Contexts contexts = new Contexts("production");
LabelExpression labels = new LabelExpression("release");

liquibase.update(contexts, labels);
~~~

Ensure changesets are tagged with consistent context/label conventions. Passing too narrow a filter can skip mandatory schema changesets; passing too broad a filter can apply demo data or changes meant only for other environments.

Before production:

1. Explicitly log which contexts and labels the orchestrator passes.
2. Inspect the list of selected changesets.
3. Compare against the release manifest.
4. Review planned SQL.
5. Archive filters alongside run logs.

Never construct filters from arbitrary end-user strings. Filtering is a deployment decision owned by the release orchestrator.

## 12. Calling `validate`, `update`, and `rollback`

### 12.1. `validate`

`validate` checks the changelog against rules supported by Liquibase, such as structure, resource references, and checksums in the execution context. It is valuable prior to `update`, though it does not replace testing on a real DBMS.

~~~java
liquibase.validate();
~~~

### 12.2. `update`

`update` applies pending changesets matching contexts/labels:

~~~java
liquibase.update(
    new Contexts("production"),
    new LabelExpression("release")
);
~~~

This command can alter schema and data. Call it only after verifying target database, artifact, permissions, filters, and release state.

### 12.3. `rollback`

Rollback requires an explicit policy and tested rollback logic. Several Java API overloads accept changeset counts, tags, or timestamps alongside contexts/labels; exact signatures depend on version.

Never expose a public endpoint letting callers pass arbitrary changeset counts or tags to roll back production. Wrap rollback operations in an approved workflow with tag verification and data checks.

Rollback cannot automatically invert all DDL or recover deleted data if changesets lack appropriate rollback logic. Once the application has started using a migration, a forward fix may be safer.

### 12.4. Previewing SQL

In release workflows, review SQL before execution. You can run the Liquibase CLI `update-sql` command with the exact same artifact, DBMS, contexts, labels, and parameters. If previewing from Java, use the version-supported API/command and output writer; never build SQL previews by stringifying change objects manually.

Previews must use identical runtime configuration. If contexts/parameters differ between preview and `update`, the reviewed output is no longer representative.

## 13. The `Liquibase` Java API vs. `CommandScope`

Liquibase has evolved multiple API layers over time:

- The direct `Liquibase` object API is commonly used for JDBC integration and changelog operations.
- The `CommandScope`-based Command API provides a structured way to invoke commands like `validate`, `update`, and `rollback`, and may suit newer workflows or tooling standardizing command arguments.

Never mix `CommandScope` examples from different versions. Command argument names, helper classes, and output types can change across releases. Consult Javadoc/reference documentation for your exact `liquibase-core` version.

When building a Java wrapper, isolate `CommandScope` construction inside a small adapter layer that maps validated domain configuration into command arguments and tests outputs/errors. Never pass arbitrary command names or arguments from requests directly into the API.

Whether using the `Liquibase` object API or `CommandScope`, all database, changelog, locking, checksum, and transaction rules still apply.

## 14. Connection and Transaction Management

Connection lifecycles are a common source of bugs in direct integrations:

- Never share one JDBC `Connection` across multiple threads.
- Never close the connection before Liquibase completes.
- Never hold connections open longer than needed after migration.
- Clarify whether Liquibase or the caller owns closing the connection.
- Never wrap `update` in an outer transaction unless the DBMS/driver and Liquibase support that nesting.
- Never assume all DDL can roll back.
- Use a bounded connection pool with appropriate timeouts.

Liquibase manages transactions at changeset scope according to DBMS capabilities and settings. If an application opens an external transaction and then calls `update`, commit/rollback behavior may diverge from expectations. In particular, some DDL statements commit implicitly or cannot run inside transaction blocks.

If non-transactional operations are needed, isolate them in dedicated changesets, understand failure states, and perform post-checks. Never manually commit/rollback the JDBC connection mid-run while Liquibase is orchestrating changesets.

## 15. Locking and Concurrency

Liquibase uses `DATABASECHANGELOGLOCK` to coordinate updates sharing the same history. The Java API also goes through Liquibase's locking mechanism when invoking standard commands.

That does not mean you can ignore application-level concurrency control:

- Never let two threads in the same process run `update` against the same database without coordination.
- Never run a CI/CD migration job concurrently with a Spring Boot startup migration on the same database.
- Run multi-tenant migrations in parallel across independent databases only within infrastructure load limits.
- A single tenant/database should have only one migration owner at any point in time.
- Monitor lock wait times and identify the holder before handling stale locks.

Never update `DATABASECHANGELOGLOCK` directly with SQL to force progress. If a stale lock must be cleared, verify the prior process/session is truly dead and follow approved Liquibase procedures.

## 16. Integrating in Spring Boot

There are two main approaches:

### 16.1. Using Spring Boot Auto-Configuration

This is the simplest option for most applications:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Spring Boot creates and runs Liquibase during startup lifecycle. When using this mode, do not also build a `LiquibaseRunner` to invoke `update` a second time.

### 16.2. Orchestrating Manually via the Java API

You can disable auto-configuration:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Then a dedicated service/job acquires the `DataSource` and calls the Java API under a designed workflow. Choose this option only for specialized needs and when migration ownership is explicitly defined.

Never leave auto-configuration enabled while also calling `update` manually against the same database at startup. Even if `DATABASECHANGELOGLOCK` serializes one run, having two competing owners creates confusing logs and slows startup.

### 16.3. Never Run Migrations in Arbitrary Constructors or Beans

Do not place `update` inside a business service constructor or a bean instantiated multiple times. If migrations must launch after the Spring context is ready, use a controlled single-execution lifecycle component/job with explicit timeouts, status tracking, and logging.

In production, separating the migration job from the application runtime usually simplifies privilege management and release approvals.

## 17. Multi-Tenancy and Multiple Databases

A strong use case for the Java API is provisioning per-tenant databases. However, distinguish the models carefully:

- Tenants sharing a single database/schema.
- Tenants using separate schemas within one database.
- Each tenant having a dedicated database.
- Tenants distributed across different clusters/DBMS instances.

With dedicated databases, an orchestrator can iterate over a verified tenant registry, obtain each tenant's `DataSource`, and run changelogs per database. Each database maintains its own `DATABASECHANGELOG` history and lock.

Design requirements:

1. The tenant registry is the source of truth for database mapping.
2. Each tenant uses scoped credentials/roles.
3. Enforce concurrency limits and connection pool bounds.
4. Record status per tenant and per changeset.
5. Support independent retries while reconciling per-database state.
6. Never ignore a failing tenant and report the entire release successful.
7. Support resuming across the remaining pending tenants.
8. Maintain an application/schema compatibility policy during rolling rollouts.

Do not let an error in tenant A obscure the fact that tenants B and C succeeded. Per-database reporting keeps operations controlled.

## 18. Exception Handling and Result Reporting

The API can throw `LiquibaseException` and JDBC/SQL errors. Never catch all exceptions and log only a single line saying `"migration failed"`.

Useful execution records should include:

- Environment and non-sensitive database identifier.
- Verified tenant ID, if applicable.
- DBMS/version.
- Artifact/changelog version.
- Contexts/labels.
- Start/end timestamps.
- Command invoked.
- Last recorded changeset, if determinable.
- `SQLState`/vendor error code when present.
- Pipeline/provisioning job correlation ID.

Never include passwords, tokens, raw JDBC URLs containing secrets, or business payloads in exception logs.

Caller-side handling example:

~~~java
try {
    liquibase.validate();
    liquibase.update(contexts, labels);
} catch (LiquibaseException ex) {
    logger.error(
        "Liquibase migration failed for environment {}",
        environmentId,
        ex
    );
    throw new MigrationExecutionException(
        "Database migration failed",
        ex
    );
}
~~~

`MigrationExecutionException` is an illustrative application-defined exception. Never swallow errors and return success to the orchestrator.

### 18.1. A Timeout Does Not Prove SQL Stopped

If a caller times out or a process is canceled, the DBMS may still be executing the statement or may have already committed changes. Before retrying, inspect active sessions, `DATABASECHANGELOGLOCK`, `DATABASECHANGELOG`, actual schema, and data. Never auto-retry `update` blindly just because a Java future/promise timed out.

## 19. API Integration Testing

Tests should verify both API wiring and resulting database state:

- `ResourceAccessor` locates master and child files.
- `DatabaseFactory` detects the DBMS accurately.
- Contexts/labels select the intended changesets.
- Parameters resolve properly and cannot be injected.
- `validate` passes on valid changelogs.
- `update` produces the expected schema/data.
- `DATABASECHANGELOG` records exact ID/author/filename/checksum.
- `DATABASECHANGELOGLOCK` is released after normal runs.
- Re-running `update` does not re-execute completed changesets.
- SQL errors propagate to the caller without being swallowed.
- Connections are closed or returned to the pool per lifecycle rules.
- The runtime role cannot execute out-of-scope DDL.

Use the same DBMS type as production—such as Testcontainers for PostgreSQL/MySQL—whenever migrations rely on DBMS-specific behavior. H2 cannot replace production-DBMS testing when engine-specific SQL is involved.

### 19.1. Conceptual Test Example

~~~java
@Test
void updateCreatesExpectedTable() throws Exception {
    liquibaseRunner.update(testMigrationDataSource);

    try (Connection connection = testDataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT COUNT(*) FROM information_schema.tables " +
             "WHERE table_name = ?")) {

        statement.setString(1, "customer");
        try (ResultSet result = statement.executeQuery()) {
            assertTrue(result.next());
            assertEquals(1, result.getInt(1));
        }
    }
}
~~~

`information_schema` queries and identifier casing depend on the DBMS. This is an illustrative snippet; real tests should use metadata queries or assertions matching the running database.

## 20. Security Checks for the Java API

Integrating the API places database privileges inside a Java process. Enforce controls:

- Only authorized services/jobs may invoke `update`.
- Callers cannot arbitrarily supply JDBC URLs, hostnames, schemas, or changelog paths.
- Contexts/labels are allowlisted.
- Parameters are validated by data type and identifier format.
- Migration credentials are never shared with runtime request handlers.
- `ResourceAccessor` never reads files outside approved bundles.
- Changelog bundles are immutable with verifiable provenance.
- Logs never contain secrets.
- Audits link runs to operator/approver/job/commit.
- Rollback is a privileged operation requiring approval.

Never expose an endpoint like `POST /migrate` accepting arbitrary paths, URLs, and commands. If an administrative interface is needed, accept a registered release identifier and resolve it internally to an approved artifact and target database.

## 21. Common Issues in Java API Integrations

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Master changelog not found | Wrong resource path or accessor | Check classpath and packaged artifact |
| Master found, includes fail | Wrong relative paths | Verify `relativeToChangelogFile` and file locations |
| DBMS not recognized | Incompatible JDBC driver/metadata or `Database` implementation | Check driver and `DatabaseFactory` |
| Permission error creating metadata | Missing schema/history table privileges | Bootstrap metadata and grant least privilege |
| `update` hangs waiting on lock | Another Liquibase run holds the lock | Locate holder and coordinate; do not edit lock directly |
| Changesets do not run | Context/label filter excludes them | Check filters and pending list |
| Parameters unresolved | Parameters set too late or misspelled | Set parameters before `validate`/`update` |
| SQL file missing from JAR | Resource excluded from packaging | Inspect full packaged artifact |
| Connection closed prematurely | Caller closed before Liquibase finished | Fix connection lifecycle/ownership |
| Pool exhausted after migration | Connections leaked or excessive parallelism | Close resources and bound concurrency |
| Migration runs twice on startup | Both auto-configuration and manual API run | Designate a single owner |
| Timeout yet schema changed | DBMS kept running after caller timed out | Reconcile history/schema/session before retrying |
| Checksum mismatch | Deployed changelog edited or wrong artifact | Compare artifacts and add a new changeset |
| Rollback loses data | Rollback logic unfit for current state | Test rollback and evaluate forward fix |

## 22. Controlled Java API Deployment Workflow

A sound workflow for provisioning or release orchestration:

1. Authenticate the provisioning/release request and caller permissions.
2. Resolve the target database from a trusted registry.
3. Resolve an immutable changelog artifact and verify its version/checksum.
4. Fetch migration credentials from a secret manager.
5. Create a `DataSource`/`Connection` with timeouts and bounded pooling.
6. Construct `Database` via `DatabaseFactory`.
7. Construct `ResourceAccessor` and `Liquibase`.
8. Apply allowlisted parameters, contexts, and labels.
9. Run `validate` and inspect pending status.
10. Review/archive SQL preview if required by workflow.
11. Run `update` under a single migration owner.
12. Post-check schema, data, `DATABASECHANGELOG`, and locks.
13. Record outcomes per environment/tenant.
14. Close resources, return connections to the pool, and revoke temporary credentials.

If `update` fails, do not auto-retry indefinitely. Inspect active sessions, locks, history, and schema/data to determine how far execution progressed. Retry only once database state is clearly understood.

## 23. Pre-Production Checklist for Java API Usage

- [ ] Specialized need confirmed where CLI/CI or Spring Boot auto-configuration is insufficient.
- [ ] `liquibase-core`, Java, and JDBC driver versions are aligned.
- [ ] `DataSource`/credentials point solely to verified databases.
- [ ] `DatabaseFactory` accurately identifies the DBMS.
- [ ] `ResourceAccessor` reads only approved changelog bundles.
- [ ] Master, includes, and SQL files are all present in the artifact.
- [ ] Parameters, contexts, and labels are allowlisted and reviewed.
- [ ] `validate` runs before `update` per workflow.
- [ ] Single migration owner enforced per database.
- [ ] `Connection`/`Liquibase` instances are never shared across threads.
- [ ] Connection lifecycle, timeouts, and exceptions are properly handled.
- [ ] `DATABASECHANGELOG`/`LOCK` are monitored and never modified directly.
- [ ] Rollback/forward-fix paths are designed and tested.
- [ ] Admin APIs do not accept arbitrary caller paths/URLs/SQL.
- [ ] Logs exclude secrets and include correlation/audit IDs.
- [ ] Tested on production-matching DBMS/version, including a second `update`.
- [ ] Runbooks exist for timeouts, stale locks, and partial migrations.

## 24. Conclusion

The Liquibase Java API fits when a Java program must orchestrate migrations with specialized logic such as database provisioning, multi-tenancy, custom resource accessors, or controlled admin workflows. The core integration flow creates a JDBC connection, detects `Database` via `DatabaseFactory`, selects a `ResourceAccessor`, constructs `Liquibase`, applies parameters/contexts/labels, and invokes `validate`/`update`/`rollback` per policy.

The API does not alter Liquibase's foundational guarantees. `DATABASECHANGELOG` remains the changeset history, `DATABASECHANGELOGLOCK` still coordinates concurrent runs, checksums still bind artifacts to deployed content, and transactions/DDL still depend on the DBMS. Therefore, manage connection lifecycles, migration privileges, timeouts, concurrency, exceptions, and post-checks carefully.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Java API integration should belong to a verifiable workflow: immutable changelog artifacts, verified target databases, single migration ownership, testing on real DBMS engines, and clear post-run reporting. When these boundaries hold, the Java API extends automation without sacrificing history, consistency, or recoverability in your schema migration process.
