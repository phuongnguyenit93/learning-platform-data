# Resource Structure and spring.liquibase.change-log Configuration

## 1. Goal and Context

In a Spring Boot application, Liquibase needs an entry point to know which changelog to read, along with rules for locating the migration files referenced from it. File placement, path resolution, include ordering, and connection configuration directly affect whether migrations run properly when the application starts.

A configuration might work in an IDE yet fail once packaged into a JAR or executed inside a container. The master changelog might be found while child files or SQL files are missing. Liquibase might also run against a different database than the application uses if datasource configurations are inconsistent. Therefore, the resources structure and the **spring.liquibase.change-log** property must be designed and tested alongside the deployment artifact.

This lesson belongs to the **Spring Boot** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **resource structure and spring.liquibase.change-log configuration**.

After this lesson, you should be able to:

1. Organize changelogs in resources with a clear and stable structure.
2. Distinguish between classpath paths, file system paths, and relative paths.
3. Configure `spring.liquibase.change-log` in `application.yml` or `application.properties`.
4. Create a master changelog and manage child files using `include`/`includeAll`.
5. Distinguish the application datasource from a dedicated connection for Liquibase.
6. Manage profiles, contexts, labels, and parameters across environments.
7. Ensure changelogs and SQL files are packaged into the JAR/container.
8. Test changelog loading and migrations on the target DBMS.

## 2. Where Does Spring Boot Look for the Changelog?

The **spring.liquibase.change-log** property specifies the root changelog that Spring Boot configures for Liquibase. A commonly used classpath path is:

~~~text
classpath:/db/changelog/db.changelog-master.yaml
~~~

This resource typically resides under:

~~~text
src/main/resources/db/changelog/db.changelog-master.yaml
~~~

An illustrative project structure:

~~~text
src/
  main/
    resources/
      application.yml
      application-dev.yml
      application-prod.yml
      db/
        changelog/
          db.changelog-master.yaml
          changes/
            001-create-customer.yaml
            002-create-order.yaml
            003-add-order-status.yaml
          reference-data/
            001-order-status.yaml
          sql/
            postgresql/
              create-order-summary.sql
~~~

When building the application, resources inside `src/main/resources` are typically placed on the classpath. Inside a JAR, they reside within the archive; they do not necessarily exist as physical files in the working directory.

**Do not include `src/main/resources` in the classpath path.** The correct example is `classpath:/db/changelog/db.changelog-master.yaml`, because the path starts from the root of the packaged resources.

## 3. Classpath vs. File System

| Path Type | Example | When Appropriate |
|---|---|---|
| Classpath | `classpath:/db/changelog/db.changelog-master.yaml` | Changelog ships with the application artifact |
| File system | `file:/opt/orders/migrations/db.changelog-master.yaml` | Changelog is mounted/supplied outside the JAR |
| Relative | `db/changelog/db.changelog-master.yaml` | Only when resolution mechanics and working directory are well understood |

### 3.1. Classpath

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Advantages:

- The changelog travels with the application version.
- Local, test, and production can use the exact same artifact.
- Does not depend on the process's working directory.
- Easy to inspect the packaged migration contents.

This is typically the right choice for Spring Boot applications. If database migrations are released independently of the application, the team can create a dedicated migration artifact while still managing its version and changelog provenance.

### 3.2. File System

~~~yaml
spring:
  liquibase:
    change-log: file:/opt/orders/migrations/db.changelog-master.yaml
~~~

This approach is suitable when infrastructure intentionally mounts changelogs from a volume or provides a migration bundle outside the application. You must verify that the file exists on the right host/container, the process has read permissions, all child files and SQL files are present, and contents cannot be modified outside the release process.

If the file system changes independently of the application image, two runs of the same image may load different migration contents. In that case, external changelogs must also have their own versioning/artifact and review trail.

### 3.3. Master Path and Child Files Are Separate Concerns

`spring.liquibase.change-log` points to the **master changelog**. Child files are loaded by the master via `include` or `includeAll`. Child file paths are resolved according to the include configuration, so set `relativeToChangelogFile` explicitly when you want paths resolved relative to the directory containing the current changelog.

## 4. Master Changelog as a Stable Entry Point

A master changelog identifies exactly which files belong to the application's migration history.

Example structure:

~~~text
db/changelog/
  db.changelog-master.yaml
  001-initial-schema.yaml
  002-reference-data.yaml
  changes/
    003-add-customer-email.yaml
    004-create-order-index.yaml
  reporting/
    005-create-order-summary.yaml
  sql/
    postgresql/
      refresh-reporting-view.sql
~~~

Master contents:

~~~yaml
databaseChangeLog:
  - include:
      file: 001-initial-schema.yaml
      relativeToChangelogFile: true
  - include:
      file: 002-reference-data.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-customer-email.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-create-order-index.yaml
      relativeToChangelogFile: true
  - include:
      file: reporting/005-create-order-summary.yaml
      relativeToChangelogFile: true
~~~

The master keeps Spring Boot configuration stable as the team adds migrations. New files are brought into history by adding an `include` or placing them in a controlled `includeAll` directory.

Benefits of a master changelog:

- Controls include order and dependencies.
- Allows reviewing exactly which files participate in a release.
- Organizes migrations by topic while maintaining a single entry point.
- Reduces the risk of accidentally loading draft files.
- Keeps Spring Boot configuration concise.

Do not create different master files for dev/test/production solely because URLs or database names differ. If environments belong to the same application and share schema history, use the same master and vary connection configurations by environment.

## 5. include and includeAll

### 5.1. include: Explicit File Listing

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true
~~~

`include` is suitable when the team wants the migration list and order reviewed directly in the master. Each new file must be added to the master, and that very step helps reviewers clearly see new changesets entering the release.

### 5.2. includeAll: Loading a Directory

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
~~~

`includeAll` automatically loads changelogs in a directory according to Liquibase's sorting and filtering rules. It is useful when the team has naming conventions and ensures every file in the directory is authorized for deployment.

Things to keep in mind:

- Do not place drafts, backups, or documentation in an `includeAll` directory.
- Use stable ordered names, such as `001`, `002`, `003`.
- Check the resource comparator and filters if customized by the project.
- Avoid having a file both explicitly included and located inside an `includeAll` directory.
- Any file added to the directory can participate in the next migration, so reviewing directory changes is critical.

### 5.3. Which One to Choose?

| Criterion | include | includeAll |
|---|---|---|
| File list | Explicit | Directory-based |
| Ordering | Declared in master | By sorting rules |
| Accidental loading | Easier to control | Requires strict folder governance |
| Adding files | Update master | Add to directory |
| Best fit | Releases requiring strict review | Folders with clear, stable conventions |

Both approaches can be combined as long as files are not loaded twice and reviewers know the exact set of changesets that will run.

## 6. Organizing Files by Lifecycle and Responsibility

Another structure can organize files by object type:

~~~text
db/changelog/
  db.changelog-master.yaml
  schema/
    001-create-customer.yaml
    002-create-order.yaml
  data/
    101-insert-reference-status.yaml
  indexes/
    201-create-order-index.yaml
  views/
    301-create-order-summary.yaml
  sql/
    postgresql/
      create-order-summary.sql
    oracle/
      create-order-summary.sql
~~~

You can organize by business domain instead of object type; what matters is that reviewers can locate changes and dependencies.

Principles:

- Unique filenames describing purpose.
- Each changeset has a stable id/author.
- Do not edit deployed changesets to add new changes.
- Referenced SQL files must be committed and packaged.
- DBMS-specific SQL belongs in a clear branch.
- The master changelog is the configured entry point for the application.

File paths affect changeset identification in Liquibase history. Moving or renaming files after deployment can alter how the tool recognizes `FILENAME`; evaluate `logicalFilePath` and test against a database with existing history before changing directory structures.

## 7. Configuring spring.liquibase.change-log in application.yml

Minimal configuration:

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Configuration with metadata schema settings:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: platform
    database-change-log-table: DATABASECHANGELOG
    database-change-log-lock-table: DATABASECHANGELOGLOCK
~~~

Meaning:

- **enabled**: enables/disables Spring Boot's Liquibase auto-configuration.
- **change-log**: path to the master changelog.
- **default-schema**: default schema for objects in changesets when no schema is specified, depending on DBMS.
- **liquibase-schema**: schema storing Liquibase metadata tables if configured and supported by the DBMS.
- **database-change-log-table**: name of the changeset history table.
- **database-change-log-lock-table**: name of the changelog lock coordination table.

Properties and default values may vary by Spring Boot/Liquibase version. Verify that metadata schemas exist, the account has appropriate privileges, and the DBMS supports the chosen configuration.

### 7.1. application.properties Configuration

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
spring.liquibase.default-schema=app
spring.liquibase.liquibase-schema=platform
spring.liquibase.database-change-log-table=DATABASECHANGELOG
spring.liquibase.database-change-log-lock-table=DATABASECHANGELOGLOCK
~~~

Do not declare the same property across multiple configuration sources without understanding Spring Boot's precedence rules. Profiles, environment variables, command-line arguments, or a config server can override values in `application.yml`.

## 8. The Master Name Can Vary, the Entry Point Must Be Stable

The filename does not have to be `db.changelog-master.yaml`. For example:

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/master.yaml
~~~

The requirements are that the file exists, is valid, child files resolve properly, changesets have stable identities, and the artifact contains all required resources.

Do not change the property every time you add a migration file. New files should be linked into the master via `include`/`includeAll`. If there are genuinely multiple independent products or schemas, each master must have its own clearly defined scope, owner, and history.

## 9. Application Datasource and Liquibase Connection

Spring Boot can use the application datasource to run Liquibase if no dedicated connection is configured. Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: app_runtime
    password: ${APP_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

This configuration uses the primary datasource via auto-configuration. However, the runtime role usually only needs business privileges, whereas migrations may require DDL privileges. Many systems separate the migration account from the runtime account.

### 9.1. Dedicated Connection for Liquibase

Spring Boot supports dedicated properties such as `url`, `user`, and `password` under the `spring.liquibase` prefix:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: app_runtime
    password: ${APP_DB_PASSWORD}

  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: jdbc:postgresql://localhost:5432/orders
    user: migration_owner
    password: ${MIGRATION_DB_PASSWORD}
~~~

When using a dedicated connection, verify:

- Liquibase and the application point to the right database/cluster.
- Default schema and metadata schema are properly configured.
- The migration role has required privileges, avoiding superuser unless mandatory.
- The runtime role does not inherit unintended DDL privileges.
- Secrets are supplied via a secure configuration source.
- CI/CD and the application do not both run migrations without coordination.

If Liquibase migrates database A while the application reads database B, the application may start up but fail due to missing tables/columns. Verify database identity on both connections.

### 9.2. Custom DataSource Beans

If the project defines multiple `DataSource` beans, explicitly specify which bean is for Liquibase using the qualifier/annotation mechanism supported by your Spring Boot version. Do not assume that simply naming a bean `liquibaseDataSource` causes every configuration to select it correctly.

Ensure the bean is created before Liquibase runs, has no circular dependency on tables not yet created, and integration tests use the right datasource.

## 10. Environment-Specific Profiles

Spring Boot can use:

~~~text
application.yml
application-dev.yml
application-test.yml
application-staging.yml
application-prod.yml
~~~

Example:

~~~yaml
# application.yml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

~~~yaml
# application-dev.yml
spring:
  liquibase:
    contexts: dev
~~~

~~~yaml
# application-prod.yml
spring:
  liquibase:
    contexts: prod
~~~

The example only illustrates contexts. If the changelog has no changesets tagged with matching contexts, this configuration produces no changes on its own.

Typically, all environments for the same application should share the same master changelog and migration history; URL, user, password, and parameters are supplied per environment. Only create separate masters when databases/schemas genuinely belong to independent products.

## 11. Contexts and Labels

Spring Boot can pass `contexts` and `labels` to Liquibase. They filter changesets by purpose or feature group—they do not replace profiles and are not a way to hide drift.

Example demo data changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 101-insert-demo-customer
      author: platform-team
      context: dev
      changes:
        - insert:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: display_name
                  value: Demo Customer
~~~

Configuration:

~~~yaml
spring:
  liquibase:
    contexts: dev
~~~

Demo changesets should only run in selected environments. Verify how contexts/labels combine and check defaults for your Liquibase version. Do not use contexts to exclude a mandatory schema change from production.

Labels can group migrations by feature or release scope, such as `reporting`. The pipeline must inspect the selected changeset list after applying labels.

## 12. Liquibase Parameters

Changelogs can reference parameters configured from Spring Boot:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 110-create-app-table
      author: platform-team
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: customer_note
            columns:
              - column:
                  name: note_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Configuration:

~~~yaml
spring:
  liquibase:
    parameters:
      appSchema: app
~~~

Parameters are substituted via Liquibase's mechanism. Inspect the resolved changelog and avoid conflicts with Spring placeholders or build-tool resource filtering.

### 12.1. String Substitution Is Not a Prepared Statement

Placeholder substitution is not equivalent to JDBC bind parameters. In particular, schema, table, and role names are SQL identifiers.

- Only take identifiers from an allowlist.
- Never take schema/role names from user requests.
- Never concatenate arbitrary SQL from untrusted input.
- Use structured change types where appropriate.
- Review `update-sql` after parameters are resolved.

### 12.2. Secrets Must Stay Outside Changelogs

Never store passwords, tokens, private keys, or connection strings in migration files. Supply secrets via environment variables, a secret manager, or a secure configuration system.

~~~yaml
spring:
  datasource:
    password: ${APP_DB_PASSWORD}
  liquibase:
    password: ${MIGRATION_DB_PASSWORD}
~~~

Never print secrets to logs or embed them in public artifacts.

## 13. Child File Path Resolution

Suppose the master is located at:

~~~text
db/changelog/db.changelog-master.yaml
~~~

and the child file is at:

~~~text
db/changelog/changes/001-create-customer.yaml
~~~

You can declare:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
~~~

When `relativeToChangelogFile` is `true`, the child file path is resolved relative to the changelog containing the include. If omitted or set to `false`, resolution may rely on the resource accessor/classpath root and other settings.

A common mistake is having the master in `db/changelog` while writing `db/changelog/changes/...` in the include with `relativeToChangelogFile: true`. The path can double up into `db/changelog/db/changelog/changes`. Always verify paths relative to the file containing the include.

## 14. includeAll and File Ordering

Example folder:

~~~text
changes/
  001-create-customer.yaml
  002-create-order.yaml
  003-add-order-status.yaml
  010-create-reporting-view.yaml
~~~

Numeric prefixes help readers see the order. However, rely on Liquibase's sorting mechanism/resource comparator, not the display order in a file explorer.

Do not place backup files, drafts, documentation, unreferenced SQL, or changelogs from other modules inside an `includeAll` directory. If filtering is needed, verify configuration and extension/path handling for your exact tool version.

For production migrations with sensitive dependencies, explicit `include` is usually easier to review. If using `includeAll`, treat every new file in the folder as a change eligible for the release.

## 15. Packaging Resources into the JAR

Classpath loading only works if files are packaged into the artifact. An IDE may read files from `src/main/resources` even when the JAR is missing them due to misconfigured resource settings.

Check when the project:

- Modifies `sourceSets`/`resources`.
- Uses resource filtering.
- Splits the application into multiple modules.
- Packages an executable JAR or layered container.
- Places changelogs in a separate dependency JAR.
- Excludes certain file extensions from the artifact.

You can list JAR contents:

~~~bash
jar tf build/libs/orders-service.jar
~~~

With Maven, the artifact may be in `target` instead of `build/libs`. Verify the JAR contains the master, child files, and referenced SQL files. Having the master present while child files are missing will still cause Liquibase to fail.

### 15.1. Resource Filtering and Placeholders

Some build tools can substitute placeholders in resources during packaging; Liquibase also has its own placeholder syntax. If Maven filtering or a resource plugin alters `${...}` strings, the contents inside the JAR may differ from the source files.

Clarify:

- Are changelogs filtered during build?
- Does a placeholder belong to Spring or Liquibase?
- Is the value resolved at build time or runtime?
- Do placeholders need escaping during build?
- Does the artifact contain secrets after filtering?

It is generally best to avoid unnecessary build-time filtering and supply parameters cleanly at runtime.

## 16. spring.liquibase.enabled and Migration Ownership

~~~yaml
spring:
  liquibase:
    enabled: true
~~~

When enabled, Spring Boot auto-configures Liquibase during the startup lifecycle. If set to `false`, Liquibase auto-configuration is disabled.

### 16.1. Application Runs Migrations Itself

Suitable for small systems or simple deployments. Ensure multiple replicas do not cause unnecessary contention, `DATABASECHANGELOGLOCK` is monitored, migrations are compatible with the application version, and the account has required permissions.

When multiple replicas start simultaneously, Liquibase uses locking to coordinate, but other replicas may wait and be impacted by startup/readiness timeouts.

### 16.2. Dedicated CI/CD Migration Job

Suitable when migrations are long, require approvals, or DDL privileges are separated from runtime. The pipeline runs Liquibase once, verifies the result, and then starts the application.

Example production profile:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Only use this when the pipeline or another component truly owns migrations. Disabling auto-migration without a replacement job leaves the database un-updated when the application runs.

Never allow both a CI/CD job and every replica to act as migration owners without coordination rules.

## 17. Common Properties

| Property | Purpose | Notes |
|---|---|---|
| spring.liquibase.enabled | Enable/disable auto-configuration | Does not replace governance of a separate job |
| spring.liquibase.change-log | Path to master changelog | Prefer a stable classpath path for packaged resources |
| spring.liquibase.url | Dedicated URL for Liquibase | Verify it matches the intended database/cluster |
| spring.liquibase.user | Migration account | Can be separated from runtime |
| spring.liquibase.password | Migration password | Retrieve from secret manager/environment |
| spring.liquibase.default-schema | Default schema for changesets | Distinct from metadata schema |
| spring.liquibase.liquibase-schema | Schema storing metadata tables | Requires appropriate permissions and existing schema |
| spring.liquibase.contexts | Select changesets by context | Do not exclude mandatory schema changes |
| spring.liquibase.labels | Select changesets by label | Inspect the selected changeset set |
| spring.liquibase.parameters | Parameters for changelog | Never construct identifiers from untrusted input |
| spring.liquibase.drop-first | Drop objects before migration | Very dangerous if enabled in the wrong environment |
| spring.liquibase.clear-checksums | Clear stored checksums | Not a standard pipeline step |

Property lists and binding behavior can change across Spring Boot versions. Check the configuration metadata for your project's version.

In particular, `drop-first` is not a safe way to reset production; `clear-checksums` does not fix schema drift. Administrative properties must be strictly controlled.

## 18. Profile-Based Configuration Example

Shared configuration:

~~~yaml
# application.yml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: platform
    user: ${MIGRATION_DB_USER}
    password: ${MIGRATION_DB_PASSWORD}
~~~

Dev configuration:

~~~yaml
# application-dev.yml
spring:
  liquibase:
    contexts: dev
~~~

Production configuration when CI/CD owns migrations:

~~~yaml
# application-prod.yml
spring:
  liquibase:
    enabled: false
~~~

Placeholders must be supplied from configuration sources or a secret store. If Liquibase uses a separate URL, verify it points to the exact database the application will use.

## 19. Startup Diagnostics

When Liquibase does not run as expected, check in order:

1. Which profile is active?
2. Is `spring.liquibase.enabled` set to true?
3. Does `spring.liquibase.change-log` resolve to the right path?
4. Does the master exist on the classpath/file system?
5. Are `include`/`includeAll` files and SQL files packaged?
6. Are Liquibase's JDBC URL, database, schema, and user correct?
7. Does the account have read/write permissions on `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`?
8. Is the changelog valid, and are changesets selected by context/label?
9. Is there a checksum mismatch or failed precondition?
10. Is another job holding the changelog lock or is the DBMS waiting on a lock?

Read the logs to pinpoint whether failure occurred at configuration, resource lookup, connection, lock acquisition, validation, or changeset execution. Do not simply increase startup timeouts before knowing the root cause.

## 20. Integration Testing with a Real Database

A Spring Boot startup test can verify Liquibase runs against a test database. Use the same DBMS type as production if the application depends on engine-specific SQL or features.

Testcontainers PostgreSQL example:

~~~java
@SpringBootTest
@Testcontainers
class LiquibaseStartupTest {

    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
        registry.add(
            "spring.liquibase.change-log",
            () -> "classpath:/db/changelog/db.changelog-master.yaml"
        );
    }

    @Test
    void applicationStartsAfterLiquibaseMigration() {
        // Spring context starts successfully after migration.
    }
}
~~~

This is an illustrative example; Testcontainers/JUnit dependencies must match your project's versions. A test that merely confirms the context starts is not enough. You should also verify tables/columns/indexes/constraints, reference data, `DATABASECHANGELOG`, runtime permissions, a second update pass, and rollback/forward-fix plans.

### 20.1. Do Not Rely Only on H2 When Production Uses Another DBMS

H2 is convenient for quick tests but does not prove compatibility with PostgreSQL, MySQL, SQL Server, or Oracle. Differences in data types, functions, DDL transactions, locks, and dialect-specific SQL may only surface on the real DBMS.

Test migrations on each DBMS/version in your product's support matrix.

## 21. Checking Container Artifacts

A classpath configuration that works in the IDE but fails in a container may be caused by:

- Resources not being packaged.
- Changelogs residing in another module whose dependency excludes resources.
- Referenced SQL files not being copied.
- Filename casing mismatches; Linux filesystems are case-sensitive.
- Relative include paths resolving differently than expected.
- Resource filtering altering placeholders.
- Volume mounts shadowing resource directories in the container.

Inspect the JAR contents inside the image or run an artifact verification step before deployment. Do not rely on files existing on a developer's workstation.

If using an external file system, explicitly track volume mounts and migration bundle versions. Do not mount directories that can be arbitrarily modified after an artifact is approved.

## 22. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Changelog not found | Wrong classpath or filename | Check resources and `change-log` |
| Works in IDE, fails in JAR | Files not packaged or altered by filtering | Inspect JAR/container |
| Master found, include fails | Wrong path or `relativeToChangelogFile` | Verify path from the file containing the include |
| Changesets run out of order | Unclear `includeAll`/naming | Use ordered names or explicit `include` |
| SQL file not found | File missing from artifact | Check `sqlFile` path and packaging |
| Migration runs on wrong DB | Liquibase URL differs from datasource or wrong profile | Verify database identity on both connections |
| App permission error at startup | Runtime user used for DDL lacks privileges | Separate migration user or grant proper permissions |
| App missing tables after deploy | Liquibase disabled or ran on another DB | Check `enabled`, URL, and deploy order |
| File loaded twice | Overlapping `include` and `includeAll` | Choose one loading method per file |
| Changeset did not run | Context/label mismatch | Inspect `contexts`/`labels` and `status` |
| Checksum mismatch after build | Filtering or historical changeset modified | Compare source, artifact, and Git |
| Multiple replicas migrate together | No clear migration owner | Use a dedicated job or startup coordination |
| Secret exposed in logs | Credentials in changelog/command | Use a secret store and masking |

Do not manually edit `DATABASECHANGELOG` or run `clear-checksums` simply because the application cannot find a changelog. First determine whether the error lies in resources, configuration, connections, or history.

## 23. Pre-Release Checklist

- [ ] `spring.liquibase.change-log` points to the right master changelog.
- [ ] Master and child files reside in resources or a managed file system.
- [ ] Classpath paths do not contain the `src/main/resources` prefix.
- [ ] `include`/`includeAll` have clear ordering, scope, and no duplicate loading.
- [ ] Referenced SQL files are packaged.
- [ ] The actual JAR/container includes all changelogs.
- [ ] Resource filtering does not unexpectedly alter placeholders.
- [ ] Profiles, contexts, labels, and parameters are clearly defined.
- [ ] Liquibase and the application point to the right database/cluster.
- [ ] Migration role is separated from runtime role when needed.
- [ ] No secrets in changelogs, artifacts, or logs.
- [ ] `drop-first`/`clear-checksums` are not arbitrarily enabled in production.
- [ ] Ran `validate`, `status`, and `update-sql`.
- [ ] Tested migrations on the real DBMS with representative data.
- [ ] One clear migration owner exists: Spring Boot startup or CI/CD job.
- [ ] Post-verification checks schema, `DATABASECHANGELOG`, and application functionality.

## 24. Conclusion

**spring.liquibase.change-log** is the configuration entry point Spring Boot uses to locate the master changelog. Good resource structure starts with a stable location under resources, a clear master file, controlled loading of child files via `include`/`includeAll`, and SQL files packaged alongside the artifact.

Configuration must distinguish classpath from file system, application datasource from migration connection, default schema from metadata schema, and profiles from contexts/labels. Using the same reviewed changelog across environments keeps history consistent while URLs, accounts, and secrets are supplied per environment.

Within the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a reliable workflow must also verify SQL, preconditions, checksums, `DATABASECHANGELOG`, migration privileges, JAR/container packaging, and results on the real DBMS. When paths, configurations, and migration ownership are clearly defined, schema deployments become reproducible and traceable across dev, test, staging, and production.
