
# Using Liquibase with Maven and Gradle

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. When working with Java projects, Maven and Gradle provide ways to declare libraries, JDBC drivers, connection settings, and migration commands directly within the build workflow.

The goal of this lesson is to set up Liquibase in a Java project, run and validate changelogs with Maven or Gradle, connect to the right database per environment, and integrate those verification steps into CI/CD. Both tools can run migrations; the choice depends on your existing build system and how your team structures releases.

## 1. Two Ways to Integrate Liquibase in a Java Project

There are two common usage patterns:

1. **Build tool plugin:** The Liquibase Maven Plugin or Liquibase Gradle Plugin provides goals/tasks to validate, check status, generate SQL, and run migrations from the command line. This fits a dedicated migration step in CI/CD or intentional developer execution.
2. **Library embedded with the application:** Add Liquibase Core to the application's classpath. With Spring Boot, auto-configuration can run Liquibase on application startup. This fits when the team wants the schema updated during the startup of a coordinated instance.

Both approaches can coexist in a single repository, but you must clearly define who is responsible for running migrations in each environment. If the pipeline already runs migrations as a separate step, letting every Spring Boot replica also run migrations on startup can cause competing startups and reduce observability. Choose one primary orchestration mechanism per environment.

| Need | Typically Suitable Integration |
|---|---|
| Developer runs `validate`, `status`, or `updateSQL` locally | Maven plugin or Gradle plugin |
| Pipeline runs migrations before deploying the application | Plugin inside a dedicated migration job |
| Spring Boot application updates schema automatically on startup | Liquibase Core and Spring Boot auto-configuration |
| Share the same changelog across local, CI, and runtime | Place changelog in project source/resources, configure each runner to point to the same master changelog |

Build plugins and runtime libraries have different classpaths. A JDBC driver present in the application's dependencies is not guaranteed to exist on the separate classpath of a Maven plugin or Gradle task. This is an important point to verify during setup.

## 2. Preparing the Environment

Before configuring, identify the following components:

- A JDK compatible with the project's Maven/Gradle, Liquibase, and framework versions.
- The repository's Maven or Gradle Wrapper. Prefer the wrapper so all developers and CI run the exact same build tool version.
- Target database management system, database version, JDBC URL, and driver class name.
- An account with permissions appropriate for the planned migrations. Accounts creating tables or indexes typically need DDL privileges; the application runtime account may only need read/write privileges.
- The master changelog and child changelogs, or the intended location to create them.
- A secure way to supply credentials, such as environment variables or a CI secret store.

For example, with PostgreSQL, the commonly used driver is `org.postgresql.Driver` and the URL takes the form:

~~~text
jdbc:postgresql://localhost:5432/appdb
~~~

With MySQL, the commonly used driver is `com.mysql.cj.jdbc.Driver` and the URL takes the form:

~~~text
jdbc:mysql://localhost:3306/appdb
~~~

These are only connection format examples. The driver, URL, SSL parameters, default schema, and data types must match your actual database. Never put production passwords in `pom.xml`, `build.gradle`, committed properties files, or build logs.

Standardize Liquibase Core, build plugin, JDBC driver, and JDK versions according to the project's compatibility matrix. Pinning explicit versions keeps builds reproducible; avoid dynamic versions such as `latest` or unbounded version ranges in release pipelines.

## 3. Preparing a Shared Changelog

You can store the changelog in source resources so both the application and plugin reference it:

~~~text
src/
└── main/
    └── resources/
        └── db/
            └── changelog/
                ├── db.changelog-master.yaml
                └── changes/
                    ├── 001-create-customer.yaml
                    └── 002-add-customer-status.yaml
~~~

The master changelog declares the include order:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

Example changeset creating a table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform-team
      comment: Create customer table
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
                  type: varchar(320)
                  constraints:
                    nullable: false
                    unique: true
      rollback:
        - dropTable:
            tableName: customer
~~~

A subsequent changeset can add a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: platform-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  defaultValue: ACTIVE
                  constraints:
                    nullable: true
~~~

These two examples illustrate how to organize files and declare changes. When applying to a real project, evaluate data types for your DBMS, default values, nullability, existing data, rollback capability, and compatibility with the currently running application version.

Never edit the contents of an already-deployed changeset just to make the build pass. Liquibase stores changeset identifiers and checksums in DATABASECHANGELOG. When you need to alter an already-deployed outcome, create a new changeset. The changelog must be packaged or provided on the classpath/file path exactly as configured for the plugin.

## 4. Installing and Configuring with Maven

### 4.1. Distinguishing Application Dependencies and the Maven Plugin

If the application or Spring Boot needs to run Liquibase on startup, add Liquibase Core to the application's dependencies. For example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>LIQUIBASE_VERSION</version>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>POSTGRESQL_DRIVER_VERSION</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

If the project uses Spring Boot dependency management, you can let the BOM manage compatible versions and omit `<version>` on dependencies managed by the BOM. Do not arbitrarily force a Liquibase Core version that diverges from what your Spring Boot release supports.

To run Liquibase commands with Maven, declare the plugin under `build/plugins`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.liquibase</groupId>
            <artifactId>liquibase-maven-plugin</artifactId>
            <version>LIQUIBASE_VERSION</version>
            <configuration>
                <changeLogFile>
                    src/main/resources/db/changelog/db.changelog-master.yaml
                </changeLogFile>
                <url>${env.DB_URL}</url>
                <username>${env.DB_USER}</username>
                <password>${env.DB_PASSWORD}</password>
                <driver>org.postgresql.Driver</driver>
                <logLevel>info</logLevel>
            </configuration>
            <dependencies>
                <dependency>
                    <groupId>org.postgresql</groupId>
                    <artifactId>postgresql</artifactId>
                    <version>POSTGRESQL_DRIVER_VERSION</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

Replace the placeholder version strings with specific versions verified by your team. The plugin uses its own classloader, so declaring the PostgreSQL driver in the application's dependencies is not necessarily enough for the plugin. Declaring the driver in the plugin's `<dependencies>` section allows the plugin to load the driver when connecting to the database.

If using another DBMS, substitute the JDBC driver artifact, driver class name, and URL. For internal drivers or changelogs that depend on additional libraries, also verify those dependencies are present on the plugin's classpath.

Not every project needs both the Liquibase Core dependency in the application and the Maven plugin. If migrations are only run from a dedicated job, the plugin can handle execution without the application needing to launch Liquibase itself. If Spring Boot also runs migrations, the runtime dependency is required.

### 4.2. Supplying Configuration per Environment

The example above uses environment variables `DB_URL`, `DB_USER`, and `DB_PASSWORD`. Locally, developers supply connection values for a development database; CI pulls corresponding values from a secret store. Never hardcode sensitive values directly in the POM.

Maven profiles can be used for non-sensitive differences such as context names, labels, or environment-specific options. However, profiles are not a secret store. Credentials should always be passed via environment variables or a secret management mechanism.

A helpful rule is to keep the changelog path identical across all environments while varying the URL and credentials per deployment target. That way, the exact same revision can run on local, test, staging, and production without editing changelog contents.

### 4.3. Running Liquibase Goals with Maven

Use the project's Maven Wrapper:

~~~bash
./mvnw liquibase:validate
./mvnw liquibase:status
./mvnw liquibase:updateSQL
./mvnw liquibase:update
~~~

On Windows, you can use `mvnw.cmd` instead of `./mvnw`. If Maven does not recognize a goal, verify the plugin declaration in the POM, plugin version, and goal names in the documentation for the exact version in use.

Purpose of the main goals:

| Goal | Purpose | Does It Modify the Database? |
|---|---|---|
| `liquibase:validate` | Checks changelog structure and references | Does not execute changesets |
| `liquibase:status` | Lists pending changesets on the target database | No |
| `liquibase:updateSQL` | Generates the SQL that `update` plans to execute | Does not execute SQL |
| `liquibase:update` | Applies missing changesets | Yes |
| `liquibase:rollback` | Rolls back by count, tag, or configured point | Yes |
| `liquibase:rollbackSQL` | Generates rollback SQL for review | Does not execute rollback SQL |

Goal names and parameters can vary by plugin version; check the documentation for the plugin version pinned in your project. For example, a count-based rollback command typically looks like:

~~~bash
./mvnw liquibase:rollback -Dliquibase.rollbackCount=1
~~~

Only execute a rollback after confirming the target database, rollback target, data impact, and application compatibility. For critical environments, generate rollback SQL, review it, and test it on a representative database before executing.

A safe local workflow is to run `validate`, inspect `status`, generate `updateSQL`, read the generated SQL, and only then run `update` against a development database. `updateSQL` is helpful for review, though it does not prove statements will succeed on the real DBMS; still test migrations on the actual database type.

## 5. Installing and Configuring with Gradle

### 5.1. Adding the Plugin and Required Dependencies

With the Gradle Groovy DSL, declare the plugin in `build.gradle`:

~~~groovy
plugins {
    id 'java'
    id 'org.liquibase.gradle' version 'LIQUIBASE_GRADLE_PLUGIN_VERSION'
}
~~~

Declare dedicated dependencies for Liquibase tasks:

~~~groovy
dependencies {
    liquibaseRuntime 'org.liquibase:liquibase-core:LIQUIBASE_VERSION'
    liquibaseRuntime 'org.postgresql:postgresql:POSTGRESQL_DRIVER_VERSION'
    liquibaseRuntime 'info.picocli:picocli:PICOCLI_VERSION'

    runtimeOnly 'org.postgresql:postgresql:POSTGRESQL_DRIVER_VERSION'
}
~~~

The Liquibase Gradle Plugin uses the `liquibaseRuntime` configuration to build the classpath when running tasks. Therefore, the JDBC driver must be declared in `liquibaseRuntime`. The driver in `runtimeOnly` serves the application; it does not automatically populate the Liquibase task classpath.

Different plugin versions or integration setups may manage CLI dependencies differently. Check the documentation for your exact plugin version before adding or removing dependencies like `picocli`. Never mix configuration examples across different plugin versions.

### 5.2. Declaring Activities

A reference Groovy DSL configuration:

~~~groovy
liquibase {
    activities {
        main {
            changeLogFile 'src/main/resources/db/changelog/db.changelog-master.yaml'
            url System.getenv('DB_URL')
            username System.getenv('DB_USER')
            password System.getenv('DB_PASSWORD')
            driver 'org.postgresql.Driver'
            logLevel 'info'
        }
    }
    runList = 'main'
}
~~~

The `main` activity defines the configuration Liquibase tasks will use. If the project needs multiple databases or multiple configuration sets, you can declare multiple named activities and select the right one via `runList`. Never create an activity just to embed passwords in source control.

With Kotlin DSL, the syntax for declaring plugins, dependencies, and extensions differs from Groovy DSL. Use the exact API syntax supported by your plugin version; do not copy a Groovy DSL block verbatim into `build.gradle.kts`.

If environment variables are unset, connection values may be empty and the task will fail at runtime. You can add input validation in the build script or pipeline to fail early rather than letting a task connect to an undefined target.

### 5.3. Running Liquibase Tasks with Gradle

Use the Gradle Wrapper:

~~~bash
./gradlew tasks --all
./gradlew validate
./gradlew status
./gradlew updateSQL
./gradlew update
~~~

`tasks --all` lets you inspect which tasks the plugin actually registers in the project. Task names and parameter passing depend on the plugin version. Rollback tasks such as `rollbackCount` or `rollbackToDate` should only be run after verifying how parameters are passed for your version and confirming the target database.

Operational rules when running Gradle:

- Run tasks from the exact module containing the plugin and Liquibase configuration.
- Use the Gradle Wrapper to avoid Gradle version mismatches between local machines and CI.
- Ensure `liquibaseRuntime` includes Liquibase Core, the JDBC driver, and required CLI dependencies.
- Select the right activity if the build script declares multiple activities.
- Do not attach `update` to every regular build if builds may run where no database exists or schema changes are prohibited.
- Separate SQL generation tasks from execution tasks so reviewers can inspect changes before updating the database.

## 6. Maven vs. Gradle: Which Should You Choose?

Both plugins can execute the exact same Liquibase changelogs. The choice should primarily follow your existing build tool and how your team manages pipelines.

| Criterion | Maven | Gradle |
|---|---|---|
| Plugin declaration | POM under `build/plugins` | Plugin DSL in `build.gradle` or `build.gradle.kts` |
| Execution unit | Goal | Task |
| Per-environment config | Properties, profiles, environment variables | Project properties, activities, environment variables |
| Migration classpath | Maven plugin `<dependencies>` | `liquibaseRuntime` configuration |
| Wrapper | `mvnw` / `mvnw.cmd` | `gradlew` / `gradlew.bat` |
| Build integration | Lifecycle and plugin executions | Task graph and task dependencies |
| Best fit | Projects standardized on Maven | Projects already using Gradle needing flexible task orchestration |

There is no need to switch build tools just to use Liquibase. If your project already uses Maven, declaring the Maven plugin keeps the migration workflow consistent with the POM. If your project uses Gradle, the Gradle plugin leverages your existing dependency and task setup.

What must remain consistent across both tools are the master changelog, changeset conventions, Liquibase version, JDBC driver, credential injection method, and verification workflow. If developers run Maven while CI runs Gradle, ensure both runners use the same Liquibase version and execution parameters.

## 7. Combining with Spring Boot

Spring Boot can auto-configure Liquibase when Liquibase Core is on the application classpath and a suitable datasource is configured. A reference `application.yaml` configuration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
    contexts: ${LIQUIBASE_CONTEXTS:}
    labels: ${LIQUIBASE_LABELS:}
~~~

Spring Boot typically runs Liquibase during application context startup before components that depend on the schema are initialized. Exact behavior depends on the Spring Boot version, datasource configuration, and deployment topology.

If Liquibase needs a different connection from the primary datasource, you can configure dedicated Liquibase properties such as URL, username, password, and driver-class-name as supported by your Spring Boot version. This is useful when the migration account holds DDL privileges while the application account has more restricted runtime privileges.

There are two common patterns:

**Pattern A — Application runs migrations itself**

- Package Liquibase Core and the JDBC driver inside the application.
- Enable `spring.liquibase.enabled`.
- Ensure only one process coordinates migrations at the right time, especially when deploying multiple replicas.
- Monitor startup logs, lock wait times, and migration outcomes.

**Pattern B — Pipeline runs migrations separately**

- A Maven or Gradle job runs `validate`, `status`, `updateSQL`, and `update`.
- The application is deployed after the migration meets requirements.
- Set `spring.liquibase.enabled=false` at runtime if the pipeline is the sole owner of migration execution.
- Ensure both the pipeline and the application use the exact same verified changelog revision.

Do not unintentionally leave multiple execution mechanisms active simultaneously. DATABASECHANGELOGLOCK coordinates concurrent Liquibase runs against the same database, but it is no substitute for designing deployment ordering and controlling job concurrency.

## 8. Managing Configuration and Secrets per Environment

The same changelog can run across multiple environments when connection settings are decoupled from migration contents.

| Parameter | Local | Test/QA | Staging | Production |
|---|---|---|---|---|
| DB_URL | Local or container database | Test database | Production-like database | Production endpoint |
| DB_USER | Development account | Test account | Staging account | Authorized migration account |
| DB_PASSWORD | Local secret | CI/test secret | Staging secret | Production secret |
| LIQUIBASE_CONTEXTS | Contexts needed locally | Intentional test contexts | Approved contexts | Only authorized contexts |
| ChangeLogFile | Repository master changelog | Same master changelog | Same revision | Same released revision |

Principles to uphold:

1. Never commit passwords, tokens, or URLs containing credentials to the repository.
2. Never print credentials in debug logs, pipeline logs, or artifacts.
3. Use a migration account with privileges scoped to the planned changes.
4. Confirm database host, database name, and schema before every `update` or `rollback`.
5. Keep changelogs and revisions consistent when promoting across environments.
6. Pass contexts/labels explicitly. Do not assume a changeset with a context will automatically be excluded when no context filter is supplied; verify behavior for your Liquibase version and plugin invocation.

For test-only sample data, you can require a dedicated context or clearly defined label, then verify generated SQL against production settings. Changeset filtering is part of release configuration and should be reviewed just like code.

## 9. Bringing Maven or Gradle into CI/CD

A migration pipeline can be divided into independent steps:

~~~text
Pull request
    |
    v
Check code and changelog
    |
    v
Resolve dependencies via Wrapper
    |
    v
Liquibase validate
    |
    v
Check status and generate updateSQL
    |
    v
Review SQL + test on test database
    |
    v
Create immutable artifact/revision
    |
    v
Deploy migration to next environment
    |
    v
Verify DATABASECHANGELOG and schema
    |
    v
Deploy compatible application
~~~

A CI job should:

- Use the exact JDK and Wrapper pinned in the repository.
- Restore dependencies from a trusted repository and verify the plugin version.
- Retrieve the JDBC URL and credentials from a secret store.
- Run `validate` before executing migrations.
- Generate preview SQL and store review artifacts per project policy while avoiding sensitive data exposure.
- Test migrations on a database of the same type and close in version to the target environment.
- Run `update` only for the intended environment, verified revision, and required approval conditions.
- Verify that changesets were recorded and the application operates against the new schema.

Do not attach `update` to the default lifecycle of every package/build step if builds run on pull requests, developer laptops, or environments lacking database modification authorization. An explicit migration step gives control over timing, target environment, and execution privileges.

For production, the pipeline needs a confirmation gate for the target environment and execution authorization. You can split the migration job and application deployment job into two stages so the team can verify migration results before bringing the new application version online.

## 10. Verifying SQL, Status, and Migration Outcomes

The `validate`, `status`, `updateSQL`, and `update` commands serve distinct purposes:

- `validate` confirms the changelog can be parsed under current configuration; it does not guarantee every DDL statement will succeed on a live database.
- `status` reports pending changesets based on history and active filters; it is not a complete schema drift check.
- `updateSQL` lets you review planned statements; it does not execute them and does not prove transactions or locks will behave as expected.
- `update` executes changes and updates Liquibase history in the target database.

A thorough verification process should test two database states:

**Fresh database:** create an empty database/schema and run the entire master changelog. The result must produce the exact structure the application needs.

**Existing database:** restore a database snapshot from the prior version with representative data, then run the new changesets. Confirm data is preserved accurately, necessary constraints/indexes are created, and the application queries succeed.

After `update`, check:

- DATABASECHANGELOG recorded the expected changesets.
- The actual schema has the right tables, columns, indexes, and constraints.
- Backfilled or default data holds valid values.
- The application starts up and executes relevant read/write flows.
- Logs contain no migration errors, lock issues, or newly introduced query failures.

If a migration fails partway through, never delete history rows or edit DATABASECHANGELOG to force the task to re-run. First determine which changesets ran, the DBMS transaction state, the actual schema, and the logs. DBMSs vary in their support for transactional DDL rollback; never assume every change rolls back automatically.

## 11. Rollback and Troubleshooting When Running via Build Tools

Maven and Gradle are simply invocation layers for Liquibase commands. Rollback rules are still governed by Liquibase, changesets, and the DBMS.

Before rolling back:

1. Confirm the exact database and deployed revision.
2. Verify the target tag, changeset count, or timestamp to roll back to.
3. Generate rollback SQL if supported by the plugin and corresponding goal.
4. Check whether the rollback will destroy data generated after the migration.
5. Test on a representative database and confirm the older application version is compatible with the post-rollback schema.
6. Ensure a backup or data recovery plan exists when operations are irreversible.

If a table-creation changeset specifies a `dropTable` rollback, rolling back may erase all data written to that table by the application since the migration ran. For data changes or destructive migrations, a forward fix is often safer than rolling back.

When encountering a checksum error, compare the current changeset with the deployed version. Never edit old changesets or run `clearCheckSums` just to bypass the error. If an adjustment is required, create a new changeset and handle checksums through a reviewed procedure.

## 12. Common Errors When Installing and Running Plugins

| Symptom | Common Cause | How to Check and Resolve |
|---|---|---|
| Maven cannot find `liquibase` goal | Plugin not declared or configured in the wrong module | Check module POM, `groupId`/`artifactId`/`version`, and invoke the exact goal |
| Gradle lacks `update` task | Plugin not applied or task not registered in the current module | Check `plugins` block, Gradle Wrapper, and task list |
| JDBC driver not found | Driver missing from the plugin/task's dedicated classpath | Maven: check plugin `<dependencies>`; Gradle: check `liquibaseRuntime` |
| Changelog not found | Wrong relative path or file not packaged/copied | Verify `changeLogFile`, working directory, and resource paths |
| Cannot connect to database | Incorrect URL, host, port, credentials, SSL, or network | Check environment variables and connectivity from the exact runner |
| `validate` passes but `update` fails | DBMS-incompatible SQL, missing DDL privileges, failed precondition, or lock | Read DBMS error, generated SQL, precondition, and lock state |
| Works locally but fails in CI | Different JDK, plugin, driver, env vars, or working directory | Use Wrapper, pin dependencies, and inspect job configuration |
| Ran against wrong database | Environment variable or profile pointing to wrong target | Print non-sensitive DB identifiers before `update` and add per-environment guards |
| Build hangs during migration | Waiting connection, active lock held, or interactive prompt | Check logs, timeouts, active Liquibase processes, and non-interactive settings |
| Application runs migrations again | Both pipeline and Spring Boot have `update` enabled | Designate one primary migration owner and configure enable/disable flags explicitly |

When debugging, record the JDK, Maven/Gradle Wrapper, Liquibase, plugin, and JDBC driver versions. This information usually separates configuration errors from compatibility bugs. Never enable logging that exposes credentials; if deep debugging is needed, mask sensitive values before sharing logs.

## 13. Upgrading Versions and Keeping Builds Reproducible

Liquibase Core, the Maven plugin, the Gradle plugin, JDBC drivers, and Spring Boot each have independent release lifecycles. Upgrading one component can affect changelog parsing, SQL generation, DBMS support, checksums, or task/goal behavior.

When upgrading:

- Choose versions aligned with the JDK, DBMS, and Spring Boot versions in use.
- Read release notes and document compatibility changes.
- Upgrade the plugin and Liquibase Core intentionally to avoid different environments resolving different versions.
- Run `validate`, `status`, and `updateSQL` against the existing changelog.
- Test both fresh databases and upgrades from previous versions.
- Test rollbacks and DBMS-specific SQL changes if they are part of your recovery workflow.
- Update the Wrapper and dependency locking/verification if used by your project.

Never run a sweeping dependency upgrade during a production incident without testing. Maintain a verified set of versions in your build so developers and CI produce consistent results.

## 14. Exercise: Running the Same Changelog with Maven and Gradle

Suppose a project has a master changelog that creates a `customer` table and adds a `status` column. You can practice in this order:

1. Create a dedicated development database and provide `DB_URL`, `DB_USER`, and `DB_PASSWORD` locally.
2. Place the master changelog and changesets in `src/main/resources/db/changelog`.
3. Configure the Maven plugin or Gradle plugin according to your project's build tool, ensuring the JDBC driver is on the plugin classpath.
4. Run `validate` and `status`. With a fresh database, `status` should list the pending changesets.
5. Run `updateSQL` and read the generated statements; inspect the schema, data types, constraints, change order, and rollback definitions.
6. Run `update` against the test database.
7. Query the schema and DATABASECHANGELOG to confirm the changesets were recorded.
8. Run `status` again to verify no pending changesets remain under the same filters.
9. Start the Spring Boot application or run integration tests to confirm application code works with the new schema.
10. If your project supports both Maven and Gradle across different modules, confirm both configurations point to the same changelog and the same Liquibase version set.

You do not need to run both Maven and Gradle against the same database on every release. The goal of the exercise is to understand each plugin's classpath and configuration while ensuring they produce the exact same migration history if your project organization requires supporting both.

## 15. Pre-Production Checklist

- [ ] Decided whether to use a build plugin, Spring Boot runtime, or a dedicated migration job.
- [ ] Pinned JDK, Maven/Gradle Wrapper, Liquibase, and plugin versions.
- [ ] Liquibase Core added to the application if runtime self-migration is required.
- [ ] JDBC driver present on the Maven plugin classpath or Gradle `liquibaseRuntime`.
- [ ] Master changelog and child files exist at the configured paths.
- [ ] URL, username, and password are supplied per environment from a secure source.
- [ ] Migration account has required privileges without overly broad permissions.
- [ ] `validate`, `status`, and `updateSQL` have been executed prior to `update`.
- [ ] Migrations tested on both a fresh database and a database containing data.
- [ ] Contexts/labels and preconditions reviewed for each environment.
- [ ] Pipeline uses the verified Wrapper, revision, and artifacts.
- [ ] Rollback/forward-fix plan, backups, and post-deployment monitoring are in place.
- [ ] Only one primary migration orchestration mechanism is active per environment.
- [ ] DATABASECHANGELOG and the actual schema verified after `update`.

Maven and Gradle bring Liquibase into Java development workflows in a repeatable way. When the plugin, JDBC driver, changelog, and environment configuration are clearly declared, developers can inspect SQL before execution, CI can apply migrations from reviewed revisions, and operations teams can trace the state of every database. Process quality depends on verifying against a realistic target database, keeping changesets immutable, and strictly controlling when migrations execute.
