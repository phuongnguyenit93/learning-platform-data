# Managing Tool, JDBC, and Extension Versions

A Liquibase deployment depends on multiple components running together: the Liquibase version, Java runtime, JDBC driver, extension libraries, and sometimes Maven or Gradle plugins. These components each have their own release lifecycles and compatibility matrices. Updating just one JAR or swapping a driver on a deployment host can cause results to differ across developer machines, CI, and production even when the changelog has not changed.

Within the scope of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`, version management means clearly identifying which component is responsible for running migrations, pinning the version of each dependency, verifying compatibility with Java and the database, and promoting the exact same verified toolset across environments. This supports managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history, while keeping migrations repeatable, rollbacks planned, and integration with Spring Boot or CI/CD stable.

## 1. Component and Responsibility Map

| Component | Role | Compatibility Questions to Answer |
|---|---|---|
| Liquibase CLI | Runs migrations standalone from a terminal or pipeline. | Which Java version does the CLI use, which databases does it support, and from which classpath does it load libraries? |
| Liquibase Core | Engine that parses changelogs, checks history, and executes changesets. | Is the Core version compatible with Java, extensions, and the chosen integration? |
| Maven/Gradle plugin | Invokes Liquibase from the build process. | Which Core version does the plugin use, and from which classloader are plugin dependencies loaded? |
| Spring Boot integration | Automatically launches Liquibase during the application lifecycle. | Are the Spring Boot, Liquibase Core, Java, and `DataSource` configurations compatible? |
| JDBC driver | Provides JDBC communication between Liquibase and the database. | Does the driver support the Java runtime, server version, protocol, and required authentication method? |
| Liquibase extension | Adds database types, change types, parsers, snapshot support, or specialized features. | Which Core version was the extension built for, and does it support the target database? |
| Java runtime | Executes the CLI, plugin, or application hosting Liquibase. | Does the Java version satisfy the requirements of every component in the same process? |

These components do not necessarily reside in the same process. For instance, a pipeline might run the Liquibase CLI on a dedicated JDK while a Spring Boot application uses another runtime. However, each process must have a consistent set of dependencies tested against the target database.

## 2. Choosing an Installation Method and Where Versions Are Managed

There are three common organizational models:

1. **Standalone Liquibase CLI:** install the CLI on developer machines or pipeline images, then invoke `liquibase update`. This fits when a platform team manages migrations as a separate release step.
2. **Integration via build plugin:** Maven or Gradle invokes Liquibase in a build task. The plugin has its own configuration and classpath, convenient when standardizing migration commands inside the repository.
3. **In-application integration:** add Liquibase Core to the application, typically via Spring Boot auto-configuration. Migrations can run during application startup.

Choose one deployment mechanism with clear ownership per environment. If both a pipeline and every application instance run migrations, they may contend for locks, slow down startup, or make the timing of schema updates unpredictable. `DATABASECHANGELOGLOCK` coordinates concurrent runs against the same database, but it is no substitute for release design.

### 2.1. Installing the CLI

The CLI fits pipelines with a dedicated migration step. After installing a Java version meeting the requirements of your chosen Liquibase release and installing the Liquibase package per official instructions, verify which binary is being invoked:

```bash
liquibase --version
liquibase --help
```

The `--version` output confirms the actual executable resolved on `PATH`. On machines with multiple installations, inspect the executable path to avoid accidentally running an older version. In CI, use a version-pinned image or package instead of unpinned latest installs on every run.

The CLI needs access to the JDBC driver and any required extensions. Depending on packaging, extra JARs can be placed in Liquibase's library directory or passed via the classpath option. Example:

```bash
liquibase --classpath="drivers/postgresql-driver.jar:extensions/custom-extension.jar" --driver="org.postgresql.Driver" --url="jdbc:postgresql://db.example.internal:5432/app" --changelog-file="db/changelog/db.changelog-master.yaml" validate
```

The example above illustrates passing a classpath on Unix-like operating systems; the classpath separator on Windows is typically a semicolon. JAR names and paths must point to version-pinned artifacts in your workflow. In multi-database environments, avoid dumping every driver and extension ever tested into one shared directory if they carry conflicting dependencies.

### 2.2. Using Maven or Gradle

When using a build plugin, distinguish the plugin version from the Liquibase Core version used by the plugin. The plugin orchestrates tasks; Core is the execution engine. The JDBC driver usually must be declared in the plugin's dependencies or migration classpath in the exact way the plugin supports.

Minimal Maven example:

```xml
<properties>
    <liquibase.plugin.version>PINNED_LIQUIBASE_PLUGIN_VERSION</liquibase.plugin.version>
    <liquibase.core.version>PINNED_LIQUIBASE_CORE_VERSION</liquibase.core.version>
    <postgresql.version>PINNED_POSTGRESQL_DRIVER_VERSION</postgresql.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.liquibase</groupId>
            <artifactId>liquibase-maven-plugin</artifactId>
            <version>${liquibase.plugin.version}</version>
            <dependencies>
                <dependency>
                    <groupId>org.liquibase</groupId>
                    <artifactId>liquibase-core</artifactId>
                    <version>${liquibase.core.version}</version>
                </dependency>
                <dependency>
                    <groupId>org.postgresql</groupId>
                    <artifactId>postgresql</artifactId>
                    <version>${postgresql.version}</version>
                </dependency>
            </dependencies>
            <configuration>
                <propertyFile>liquibase.properties</propertyFile>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an illustrative layout; check the exact plugin version you select for accurate dependency declarations and configuration properties. Never put production passwords into a committed `liquibase.properties` file. Supply connection details from CI secrets or environment variables.

With Gradle, the Liquibase plugin and migration runtime dependencies must also be pinned explicitly. Configuration can use a version catalog or dependency constraints to avoid scattered declarations. Never let a migration task resolve dynamic versions such as `latest.release`, because the same commit could run against different engines at two points in time.

## 3. Pinning Liquibase Versions in a Controlled Way

### 3.1. Selecting a Baseline Version

Before choosing a Liquibase release, determine:

- Java versions permitted on developer machines, CI agents, and deployment environments.
- Database engine and server versions used in each environment.
- Migration execution method: CLI, Maven/Gradle plugin, or Spring Boot integration.
- Required extensions and their matching versions.
- Compatibility changes or upgrade requirements noted in release notes.

Then cross-check the support matrix and release documentation for that exact Liquibase version. Do not infer compatibility simply because the application compiles cleanly: a driver might not support an older server, an extension might be incompatible with Core, or the CLI might require a newer Java runtime than currently installed.

### 3.2. Pinning Exact Versions

Declare specific versions in a centralized place, such as Maven properties, a Gradle version catalog, dependency management, or container image tags. Avoid dynamic declarations like `+`, `latest`, or `latest.release` on critical dependencies.

A version set can be documented in an internal compatibility table:

| Component | Values to Record |
|---|---|
| Java | Vendor, runtime version, and architecture if special requirements apply. |
| Liquibase CLI/Core | Exact version and distribution source. |
| Maven/Gradle plugin | Plugin version and actual Core version loaded by the plugin. |
| JDBC driver | Artifact coordinates and exact version. |
| Extension | Artifact name, version, and supported Core version. |
| Database | Database type, server version, and key connection settings. |
| Application | Spring Boot version and migration launch mechanism. |

Dependency lockfiles or image digests help make environments reproducible. When using container images, pin immutable tags or digests rather than relying solely on generic tags like `latest`. Record artifact sources and package checksums when required by software supply-chain policies.

### 3.3. Avoiding Mixing Multiple Core Versions

A single process should load only one well-defined version of Liquibase Core. If the classpath contains multiple `liquibase-core` versions, classloading order can decide which classes win, causing hard-to-reproduce errors such as `NoSuchMethodError`, `ClassNotFoundException`, or behavioral differences between local machines and CI.

When investigating dependencies, inspect the dependency tree of the exact configuration running migrations. For example, `mvn dependency:tree` or `./gradlew dependencies` helps uncover transitive dependencies and resolved versions. Note that application dependencies, plugin dependencies, and CLI libraries may live in separate classloaders; inspect the exact running process rather than only checking application dependencies.

## 4. Managing the JDBC Driver

The JDBC driver is the bridge between Liquibase and the database. The driver accepts the JDBC URL, opens the connection, exposes metadata, and forwards SQL commands to the server. Liquibase does not replace the driver; a valid changelog still cannot execute if the driver is missing, does not recognize the URL, or is incompatible with the server.

### 4.1. Choosing the Right Driver

| Database | Common Artifact | Commonly Used Driver Class |
|---|---|---|
| PostgreSQL | `org.postgresql:postgresql` | `org.postgresql.Driver` |
| MySQL | `com.mysql:mysql-connector-j` | `com.mysql.cj.jdbc.Driver` |
| MariaDB | `org.mariadb.jdbc:mariadb-java-client` | `org.mariadb.jdbc.Driver` |
| Oracle Database | `com.oracle.database.jdbc:ojdbc11` or Java-appropriate artifact | `oracle.jdbc.OracleDriver` |
| Microsoft SQL Server | `com.microsoft.sqlserver:mssql-jdbc` | `com.microsoft.sqlserver.jdbc.SQLServerDriver` |

Illustrative artifact and class names may change across release lines. Always consult the driver vendor's official guidance to choose a version supporting your Java runtime and database server version. For Oracle, select the right driver variant for your Java version and deployment needs; for SQL Server, also verify TLS and authentication requirements.

### 4.2. JDBC URLs and Driver Auto-Registration

A JDBC URL typically takes the form `jdbc:<vendor>://<host>:<port>/<database>`, though specifics depend on the vendor. The URL must match the installed driver. PostgreSQL example:

```properties
url=jdbc:postgresql://localhost:5432/customer_db
username=liquibase_user
driver=org.postgresql.Driver
```

The password is supplied separately to the process from a secret store or pipeline security mechanism; never store real passwords in configuration files.

Many modern drivers self-register via the JDBC service provider mechanism when the JAR is on the classpath, so declaring the driver class name is not always mandatory. However, the CLI or an integration configuration may still require the `driver` property; follow the documentation for your Liquibase and driver versions.

Connection checks should cover hostname, port, database/service name, default schema, user privileges, SSL/TLS, truststores, and authentication method. Connection failures are not necessarily changelog errors. Distinguish DNS/network errors, authentication failures, missing drivers on the classpath, malformed URLs, and database permission denials.

### 4.3. Separating Migration Drivers from Application Drivers

The application and Liquibase may use the same driver, yet their classpaths are not necessarily identical. In Spring Boot, the driver is typically declared as an application runtime dependency and the `DataSource` is used to run Liquibase. With the standalone CLI, the driver must be on the CLI's classpath. With a Maven/Gradle plugin, the driver must be loaded into the plugin's execution environment.

If the CLI works while the Spring Boot application reports a missing driver, inspect the application's runtime dependencies. If the application runs fine while the Maven plugin fails to connect, inspect the plugin's dependencies. Dropping a JAR into an arbitrary folder does not guarantee a process will automatically find it.

## 5. Managing Liquibase Extensions

Extensions add capabilities beyond the change types and database support built into Core. Depending on the project, extensions can provide support for additional databases, change types, parsers, snapshots, or integrations with different schema models. Some libraries are released separately, while certain features may have been folded into Core in newer versions.

Before adding an extension, define the exact problem to solve and verify whether Core already supports it natively. Then check:

1. Is the extension compatible with the intended Liquibase Core version?
2. Which Java and database server versions does the extension support?
3. Does the extension pull in transitive dependencies or duplicate library versions?
4. Does the extension require special configuration, service registration, or privileges?
5. Can you run `validate`, generate SQL, and test on a representative database to prove the extension works?

Never assume every extension follows the exact same release cadence as Liquibase Core. An extension may lag behind Core or support only a narrow version range. Read the extension's own release notes and compatibility details before upgrading.

### 5.1. Placing Extensions on the Right Classpath

For the CLI, the extension JAR must be loaded alongside Core in the Liquibase process. For plugins, the dependency must be on the classpath used by the plugin. For Spring Boot, the extension must be present on the application's runtime classpath when Liquibase starts. Placing an extension on the compile classpath without making it available at runtime will cause errors when Liquibase looks up services or extension classes.

Avoid dropping a new extension build into a shared installation directory without updating the version manifest. When upgrading, replace the JAR bundle as a tested unit and ensure no older JAR with the same classes is loaded first.

### 5.2. Controlling Transitive Dependencies

Extensions can depend on logging, parser, JDBC, Hibernate, or other API libraries. If two extensions require incompatible versions of the same library, the application may fail to start or errors may surface only when executing a specific change type.

Keep the extension list short, with clear ownership and justification. Inspect dependency trees, security advisories, and licenses per organizational policy. Never manually drop in JARs to silence missing-class errors without first determining the exact dependency and version the extension truly requires.

## 6. Aligning Versions with Spring Boot

In Spring Boot, Liquibase is typically added via the `org.liquibase:liquibase-core` dependency, while the JDBC driver is declared separately for your database. Spring Boot manages many dependency versions through its dependency management/BOM. If your project uses the Spring Boot BOM, prefer letting the BOM manage tested versions, overriding only when justified and compatibility-tested.

Maven example with centrally managed versions:

```xml
<properties>
    <liquibase.core.version>PINNED_LIQUIBASE_CORE_VERSION</liquibase.core.version>
    <postgresql.version>PINNED_POSTGRESQL_DRIVER_VERSION</postgresql.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>${liquibase.core.version}</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

In a project using the Spring Boot BOM, consider omitting explicit versions when the BOM already manages the artifact properly; do not add overrides merely to make all dependencies share the same version number. Liquibase Core and JDBC drivers are independent products, so their version numbers do not need to match.

Spring Boot configuration example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
```

URL and credential details are usually configured under `spring.datasource` or a dedicated `DataSource` for Liquibase. If the migration account needs broader privileges than the runtime account, configure `spring.liquibase.url`, `user`, `password`, and related properties as supported by your Spring Boot version. Never share passwords through the repository.

When upgrading Spring Boot, check the Liquibase Core version managed by the new BOM, minimum Java requirements, auto-configuration changes, and the JDBC driver. Never bump Core independently to an arbitrary version without reviewing the dependencies and APIs that Spring Boot integration relies upon.

## 7. Verifying a Version Set Before Release

A version set is only considered ready once both library loading and migration behavior have been tested against a representative database. Verification can follow these steps:

1. **Confirm runtime:** log the actual Java and Liquibase versions in pipeline logs.
2. **Confirm dependencies:** verify Core, plugins, JDBC drivers, and extensions load at the expected versions with no unintended duplicates.
3. **Check connectivity:** connect to a test database using the same URL scheme, TLS, and authentication as the target environment.
4. **Run `validate`:** catch changelog structural errors and checksum issues before execution.
5. **Run `status`:** identify pending changesets awaiting deployment.
6. **Generate SQL:** use `updateSQL` to review the SQL the new version set plans to emit.
7. **Run a trial migration:** deploy onto a database whose data and schema closely match the real environment.
8. **Inspect history:** verify `DATABASECHANGELOG`, checksums, execution order, and actual database outcome.
9. **Test recovery:** verify rollback or an appropriate data recovery plan for the migration type.
10. **Promote the exact artifact set:** carry the exact tested CLI/image/dependencies across environments.

Do not test solely against an empty database. Live databases may contain data violating precondition assumptions, large indexes, long-held locks, or historical schema differences from past deployments. Maintain test coverage representative of real upgrade states.

## 8. Upgrade Procedure for Liquibase, JDBC, and Extensions

Upgrading tools is not the same as upgrading the schema. Manage these two changes intentionally so that when an error occurs, the team knows whether it stems from the engine, driver, extension, or changelog.

### 8.1. Preparation

- Read release notes for Liquibase, the driver, and every extension within upgrade scope.
- Verify Java requirements and supported database server versions.
- Review changes to parsers, syntax, checksums, SQL generators, snapshots, and extension APIs.
- Record the current version set and the planned target version set.
- Provision a test environment from a schema/history closely matching the target environment.

### 8.2. Controlled Testing

First update the toolset in development and run validation and migrations on a test database. Next, run the exact same artifacts in staging, checking execution duration, generated SQL, locks, logs, and history. Once results stabilize, promote that exact artifact set to production following change-control procedures.

If Liquibase Core, the JDBC driver, and extensions must be changed together, document the rationale and test the full combination. Whenever possible, separate changes to isolate root causes if failures appear. Never rewrite already-deployed changelogs just to work around a new tool's error without first determining the cause.

### 8.3. Post-Upgrade Monitoring

Watch for connection errors, lock acquisition times, changeset execution times, SQL statements, checksum warnings, and changes in `DATABASECHANGELOG`. Pay close attention to SQL differences across newer database engines or driver versions. If an incident occurs, halt subsequent rollouts, identify committed changesets, and choose tool or database recovery based on the actual state.

Downgrading the CLI or driver does not automatically undo migrations that already ran. If a migration already altered the schema, reverting to an older binary only restores the execution environment; it does not return the database to its prior state. Evaluate application backward compatibility and apply appropriate rollbacks or restores.

## 9. Managing Differences Across Environments

Development, staging, and production should use the exact same Liquibase, JDBC driver, and extension versions for a release. Each environment may vary in URL, credentials, schema, or operational parameters, but should never automatically pick a different Liquibase version per environment.

A release matrix helps surface configuration drift:

| Component | Development | Staging | Production |
|---|---|---|---|
| Liquibase | Same pinned version | Same version | Same version |
| Java runtime | Per pipeline standard | Per pipeline standard | Per pipeline standard |
| JDBC driver | Same artifact/version | Same artifact/version | Same artifact/version |
| Extension | Same list and versions | Same list and versions | Same list and versions |
| Database | Data may differ; must be compatible | Close to production config | Actual production database |
| Credential | Separate secret | Separate secret | Separate production secret |

If production runs a different database engine or server version than staging, conduct dedicated compatibility testing. Using the same JDBC driver does not guarantee every DDL feature behaves identically across all server versions.

Store a toolset manifest alongside release artifacts or pipeline metadata: Java, Liquibase, plugin, driver, extension, database server versions, and changelog commit. When investigating a migration, this metadata lets you reproduce the exact environment that generated the SQL and deployment history.

## 10. Common Errors and Diagnostics

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `No suitable driver` or driver not found | JAR is not on the executing process's classpath, or JDBC URL does not match the driver. | Inspect CLI/plugin/app classpath, artifact, and URL. |
| `ClassNotFoundException` for driver or extension | JAR missing at runtime or misconfigured classloader. | Inspect dependencies of the exact process and runtime scope. |
| `NoSuchMethodError` / `NoClassDefFoundError` | Core and extension are incompatible or duplicate dependency versions exist. | Inspect dependency tree, classpath, and compatibility matrix. |
| Connection fails after driver upgrade | Changes in TLS, authentication, URL, Java baseline, or server compatibility. | Read driver release notes and test connection standalone. |
| CLI works but Spring Boot fails | CLI and application use different classpaths or configurations. | Check application runtime dependencies and `DataSource`. |
| Maven/Gradle task runs a different Core than app | Plugin has its own dependencies/classloader. | Identify the actual Core version loaded by the plugin. |
| Generated SQL differs after upgrade | SQL generator, driver, extension, or database metadata changed. | Compare `updateSQL`, versions, and test database output. |
| Checksum validation failed | Executed changeset was modified, or version/checksum computation changed. | Identify the changeset and history; do not rush to clear checksums. |

Do not use `clearCheckSums` as a default post-upgrade fix. First determine whether the checksum changed due to changeset edits, Liquibase version changes, or another cause. Clear and recompute checksums only after understanding the impact, following an approval process, and verifying history across environments.

## 11. Example Team Versioning Convention

A team can maintain a manifest table in release documentation or pipeline metadata with fields such as:

```text
java.runtime=PINNED_JAVA_VERSION
liquibase.cli=PINNED_LIQUIBASE_CLI_VERSION
liquibase.core=PINNED_LIQUIBASE_CORE_VERSION
liquibase.maven-plugin=PINNED_PLUGIN_VERSION
jdbc.postgresql=PINNED_POSTGRESQL_DRIVER_VERSION
extension.custom=PINNED_EXTENSION_VERSION
database.postgresql=SUPPORTED_SERVER_VERSION_RANGE
changelog.commit=GIT_COMMIT_ID
```

The `PINNED_*` values are placeholders for versions selected by the team after checking compatibility documentation; they are not default versions to copy verbatim into production. If using only the CLI, omit the Maven plugin entry. If no extensions are used, omit the extension line.

Dependency change review guidelines can require the author to state the reason for upgrading, release notes reviewed, compatibility matrix checks, `validate`/`updateSQL` results, databases tested, and recovery plans. This turns upgrades into reviewable, reproducible changes rather than untracked updates on a migration runner host.

## 12. Checklist Before Bringing the Toolset to Production

- [ ] Java version meets requirements for Liquibase, plugins, drivers, and extensions.
- [ ] Liquibase CLI/Core and plugin versions are pinned with clear installation sources.
- [ ] JDBC driver matches the database, is server-compatible, and is on the execution classpath.
- [ ] Extensions have clear justification, Core-compatible versions, and no dependency conflicts.
- [ ] Spring Boot BOM or dependency management does not silently override chosen versions.
- [ ] No unexpected duplicate Core or driver versions exist in the same process.
- [ ] CI uses the exact same tested artifact set for staging and production.
- [ ] `validate`, `status`, and `updateSQL` have been verified on the exact changelog.
- [ ] Migrations have been tested on a representative database considering data and locks.
- [ ] `DATABASECHANGELOG` history, checksums, and rollback/restore plans are verified.
- [ ] Secrets, database privileges, and TLS are configured separately per environment.

## 13. Self-Check Questions

1. How do Liquibase CLI, Core, and Maven/Gradle plugins differ in responsibility? Why should each component's version be recorded?
2. Why can a migration plugin still report a missing driver even when the driver is listed in the application's dependencies?
3. When selecting a JDBC driver, what factors should be checked besides the database name?
4. Why can't you assume the latest version of an extension is always compatible with the Core version in use?
5. What classpath and transitive-dependency issues can a `NoSuchMethodError` indicate?
6. Why does downgrading Liquibase after a failed deployment not automatically revert already-applied schema changes?
7. What should you inspect during a Liquibase upgrade that could affect checksums or the SQL generator?
8. How can you ensure development, staging, and production use the exact same verified toolset?

Managing tool, JDBC, and extension versions is part of migration reliability. When a team locks its dependency set, understands the classpath of each integration method, and tests compatibility against a representative database, the same changelog executes far more consistently across environments. This forms the foundation for running Liquibase reliably in Java projects and CI/CD pipelines.
