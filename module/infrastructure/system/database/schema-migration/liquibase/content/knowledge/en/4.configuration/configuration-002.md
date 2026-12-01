# Role of `liquibase.properties` and Command-Line Arguments

## 1. Where Does Configuration Fit in the Liquibase Workflow?

The `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module teaches how to manage schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history. Practitioners need to verify migrations, prepare rollbacks, coordinate across multiple environments, and integrate Liquibase with Spring Boot or CI/CD. For a changelog to run properly in each environment, you must provide both the migration content and the appropriate connection configuration and execution parameters.

Two common configuration mechanisms when using the Liquibase CLI are the `liquibase.properties` file and command-line arguments. They separate environment-specific details from the changelog: the same changelog can run against development, testing, or production databases with different URLs, schemas, contexts, labels, and operational options.

`liquibase.properties` stores reusable defaults for an environment or a group of commands. Command-line arguments pass values for the current invocation, which is useful when overriding a setting, running a specific command, or injecting values from a pipeline into the Liquibase process. The two mechanisms complement each other: the file standardizes configuration, while the CLI controls each run explicitly.

These configurations do not replace the changelog and do not describe schema changes themselves. The changelog still defines the changesets to execute; configuration determines where Liquibase connects, which changelog it reads, and which execution conditions apply.

## 2. What Is `liquibase.properties` Responsible For?

`liquibase.properties` is a file in Java Properties format, commonly used by the Liquibase CLI as its default configuration source. The file can contain the following groups of settings:

| Group | Example Properties | Role |
|---|---|---|
| Changelog | `changeLogFile` | Specifies the root changelog file that the command will use. |
| Connection | `url`, `username`, `password`, `driver` | Identifies the target database and connection details. |
| Schema | `defaultSchemaName`, `liquibaseSchemaName` | Distinguishes the default application schema from the schema storing Liquibase metadata tables. |
| Changeset scope | `contexts`, `labels` | Filters changesets by the contexts and labels declared in the changelog. |
| Operations | `logLevel`, `logFile`, `changelogLockWaitTimeInMinutes` | Adjusts logging verbosity, log destination, or lock wait duration as needed. |
| Supporting resources | `classpath`, `searchPath` | Helps Liquibase locate drivers, changelogs, or referenced resources when needed. |

Property names and support may vary depending on the Liquibase version, command, and integration method. Check the documentation for the exact version in use before adding a property to a shared configuration.

### 2.1. Configuration File Example

The example below shows a development configuration for PostgreSQL. The URL, schema, and context values are illustrative only; replace them with your actual system details.

```properties
# Root changelog
changeLogFile=db/changelog/db.changelog-master.yaml

# Target database
url=jdbc:postgresql://localhost:5432/orders
driver=org.postgresql.Driver

# Application schema and Liquibase metadata schema
defaultSchemaName=public
liquibaseSchemaName=migration_meta

# Changeset scope applied to the development environment
contexts=development
labels=local

# Logging and lock wait configuration
logLevel=info
changelogLockWaitTimeInMinutes=5
```

Properties files accept key/value pairs written as `key=value` or `key: value`. Each property should be on its own line. A `#` at the beginning of a line denotes a comment. For paths or values containing spaces, follow Java Properties escaping rules or place paths where spaces are not needed.

This example omits `username` and `password` from the sample file. In real environments, credentials should be supplied from a secret manager or environment variables using a mechanism supported by your Liquibase version and pipeline. If secrets must be stored in a file, restrict read permissions, exclude the secret-bearing file from Git, and maintain a credential rotation process.

### 2.2. Default File vs. Explicitly Specified File

The Liquibase CLI can look up `liquibase.properties` using runtime conventions, typically tied to the current working directory. To avoid depending on whichever directory the user happens to be in, explicitly specify the configuration file with the `--defaults-file` option:

```bash
liquibase --defaults-file=conf/liquibase-dev.properties status --verbose
```

This option tells Liquibase which defaults file to read for that invocation. You can maintain separate files such as `liquibase-dev.properties`, `liquibase-test.properties`, and `liquibase-prod.properties`, but you must strictly control which file each pipeline uses. Relative paths are generally resolved from the process working directory; in CI/CD, set a stable `working-directory` or use absolute paths.

Do not create multiple configuration files with nearly identical contents without a clear convention. Whenever a value changes, operations teams must know which file is authoritative and which pipelines reference it.

## 3. Command-Line Arguments Controlling a Run

Command-line arguments are option-value pairs passed directly when invoking the `liquibase` executable. They can select a command, supply connection details, or override specific values from the defaults file.

Commonly used arguments:

| CLI Argument | Purpose |
|---|---|
| `--defaults-file` | Selects the defaults configuration file for the run. |
| `--url` | Specifies the JDBC URL of the target database. |
| `--username` | Specifies the connection account. |
| `--password` | Passes the password; weigh the risk of secret exposure on the command line. |
| `--changelog-file` | Selects the root changelog. |
| `--default-schema-name` | Specifies the default database schema. |
| `--liquibase-schema-name` | Specifies the schema holding Liquibase metadata tables. |
| `--contexts` | Selects the contexts to apply. |
| `--labels` | Selects the labels to apply. |
| `--log-level` | Adjusts log verbosity. |

Option names may vary by version and command. Use `liquibase --help` or the command-specific help to confirm the syntax supported by the installed version.

### 3.1. Combining Configuration Files and CLI Arguments

Example using a development configuration file while overriding the context for a single run:

```bash
liquibase --defaults-file=conf/liquibase-dev.properties --contexts=development,seed update
```

In this example, the URL, driver, and changelog can come from the defaults file; `--contexts` provides the specific value for this invocation. For overlapping settings, an explicitly passed CLI argument generally takes precedence over the default value in the file. However, Liquibase supports multiple configuration sources and property mapping has evolved across versions; when combining files, environment variables, system properties, and command-scoped arguments, verify the precedence rules for your deployed version rather than assuming a single universal order for all properties.

You can pass a URL directly to test a connection against another database without editing the defaults file:

```bash
liquibase --defaults-file=conf/liquibase-dev.properties --url=jdbc:postgresql://localhost:5432/orders_test status --verbose
```

This is a useful way to inspect or run once against a test database. Before running any write command, confirm that the URL, schema, and context point to the intended environment. A wrong URL can cause a valid migration to execute against an unintended database.

### 3.2. Structure of a CLI Invocation

An invocation typically follows this pattern:

```text
liquibase [global-options] [command] [command-options]
```

Where:

- `global-options` contains options applying to the CLI session, such as the defaults file or connection settings.
- `command` specifies the action such as `validate`, `status`, `update`, `update-sql`, `rollback`, or `release-locks`.
- `command-options` provides additional parameters specific to that command if supported.

The order and scope of certain options can depend on the CLI version. If a command reports an invalid or ignored argument, check `--help` for that exact command. Do not copy syntax from another version without verifying it.

## 4. Separation of Responsibilities Between File and CLI

The two mechanisms serve distinct needs:

| Criterion | `liquibase.properties` | Command-Line Arguments |
|---|---|---|
| Primary purpose | Store reusable default settings | Control or override for the current invocation |
| Shareability | Can be versioned in the repository if free of secrets | Recorded in scripts, pipelines, or execution commands |
| Explicitness | Requires knowing which defaults file is being loaded | Values appear directly in the invocation |
| Per-environment variation | Use separate defaults files or environment variable sources | Pass pipeline variable values when invoking the CLI |
| Main risks | Wrong file used, stale config, or secrets leaked in files | Long, hard-to-maintain commands and potential secret exposure in history/process lists |

An operationally clean approach is to keep non-secret, infrequently changing values in defaults files, while per-run values are passed by the pipeline. Avoid repeating the entire configuration in every command if it is already centrally managed; likewise, do not obscure critical parameters so much that reviewers cannot tell which database and changeset scope are targeted.

## 5. Distinguishing CLI Configuration from Spring Boot Configuration

When running the Liquibase CLI, `liquibase.properties` and command-line arguments are the standard configuration methods. When Liquibase is auto-run by Spring Boot at application startup, configuration is typically declared in `application.yml`, `application.properties`, or Spring Boot profiles under the `spring.liquibase` prefix.

Spring Boot configuration example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
    liquibase-schema: migration_meta
    contexts: production
    labels: release
```

Spring Boot binds `spring.liquibase.*` properties to the application's Liquibase configuration. If the application uses a shared `DataSource`, Liquibase typically uses that datasource; if a separate migration datasource is needed, configure the corresponding Liquibase connection properties according to your Spring Boot version. `spring.liquibase.enabled` enables or disables automatic migration at startup.

Do not assume Spring Boot automatically reads `liquibase.properties` using the same rules as the Liquibase CLI. The two mechanisms have separate configuration systems. If a pipeline runs the CLI before deploying the application, the pipeline must provide its own defaults file and CLI arguments for its command; the Spring Boot application still receives configuration from the Spring Environment and `spring.liquibase.*` properties.

In multi-replica systems, align metadata configuration and explicitly decide whether migrations run during startup or in a dedicated deployment job. If both the pipeline and the application can run migrations, both must target the exact same database and the same metadata tables so `DATABASECHANGELOGLOCK` can coordinate runs.

## 6. Managing Configuration by Environment

A system typically has at least development, test/staging, and production environments. Each environment may differ in URL, account, schema, context, or label. Do not modify the changelog just to switch environments; supply the appropriate configuration for the same changelog instead.

Example file layout:

```text
config/
  liquibase-dev.properties
  liquibase-test.properties
  liquibase-prod.properties
db/
  changelog/
    db.changelog-master.yaml
    changes/
```

Environment files can share the same property structure while holding different values. For instance, `url` points to a dedicated database, `liquibaseSchemaName` standardizes the metadata schema, and `contexts` selects the appropriate changeset group. Only use contexts to distinguish intentional differences such as seed data or environment-specific configuration; do not use contexts to hide mandatory migrations that must run in production.

Corresponding invocations can be declared in different jobs:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

Before promoting to production, the pipeline selects the production configuration file and secrets provisioned specifically for that environment. Ensure the changelog artifact has been reviewed and remains identical across environments; changing connection settings must never alter migration content.

### 6.1. Separating Regular Configuration from Secrets

Values such as changelog path, default schema, or log level are generally not secrets. URLs may contain internal hostnames and database names and should still be protected per organizational policy. Usernames, passwords, tokens, and private keys are sensitive information.

Practical guidelines:

1. Never commit real passwords or tokens to Git, even in a file named `liquibase.properties`.
2. Supply credentials from a secret manager or runner environment variables; use variable names and mapping mechanisms supported by your current Liquibase version.
3. Restrict read permissions on secret files and never print secret values to logs.
4. Avoid passing passwords via `--password` in commands that may be captured in shell history, CI logs, or process lists.
5. If a secret is committed or appears in logs, treat it as a credential exposure incident: revoke/rotate it and audit where it spread.

Some Liquibase versions support configuration via environment variables, such as variables following the `LIQUIBASE_COMMAND_...` convention. Check the version documentation for exact variable names and mapped properties; do not assume variable names for every property simply by uppercasing and adding a prefix. Also check how the runner injects variables to avoid printing them when debug mode is enabled.

## 7. Paths, Working Directory, and Reproducibility

A common configuration mistake is a command that works locally on a developer machine but fails in CI/CD because relative paths resolve from a different working directory. Separately verify:

- The location of the defaults file passed via `--defaults-file`.
- The location of the changelog specified by `changeLogFile` or `--changelog-file`.
- Any SQL, YAML, XML, JSON, or included files referenced by the changelog.
- The JDBC driver and additional libraries required on the classpath.

Liquibase has resource lookup and search path mechanisms; path resolution depends on invocation method, configuration, and version. Do not assume all paths are relative to the location of `liquibase.properties`. Set the working directory explicitly in scripts or pipelines, configure the search path intentionally, and test in the actual target runtime environment.

For a command to be reproducible, keep the Liquibase version, database driver, changelog artifact, selected defaults file, and input variables consistent. Logging non-secret configuration values in deployment logs helps investigate differences between runs; never log passwords or tokens.

## 8. Verifying Configuration Before Migration

Incorrect configuration can cause Liquibase to connect to the wrong database, read the wrong changelog, or select the wrong changesets. Before running a write command, check in the following order:

1. **Verify version and syntax:** run `liquibase --version`, `liquibase --help`, and command-specific help to know which CLI is running.
2. **Verify configuration sources:** check the exact `--defaults-file`, working directory, and injected environment variables.
3. **Verify the target database:** confirm URL, catalog/database, schema, and account identity using a method appropriate for your DBMS.
4. **Check the changelog:** run `validate` to catch structural or reference errors that Liquibase can detect.
5. **Check pending changesets:** use `status --verbose` to inspect which changesets are pending under the current configuration.
6. **Inspect preview SQL:** run `update-sql` and review the SQL, affected objects, and execution order.
7. **Run migration:** only run `update` after verifying the target environment and obtaining approval per your deployment process.
8. **Cross-check results:** inspect logs, `DATABASECHANGELOG`, actual schema state, and deployment status.

Example verification sequence in a test environment:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

`validate` and `status` do not replace SQL review. `update-sql` displays the SQL Liquibase expects to generate given the current state and configuration; the actual outcome can differ if database state, permissions, DBMS, or inputs change. After reviewing, the `update` command actually executes the migration.

### 8.1. Common Configuration Errors

| Symptom | Cause to Check | Resolution |
|---|---|---|
| `liquibase.properties` not found | CLI runs from a different directory or file is not in the default lookup location | Specify `--defaults-file` with an explicit path. |
| Changelog not found | Wrong `changeLogFile` or path/search path differs between local and CI | Check working directory, paths, and included files. |
| Unable to connect to database | Wrong URL, driver, network permissions, or credentials | Cross-check configuration for the right environment and test connectivity independently. |
| Unexpected changesets executed | Overridden context/label or configuration source | Inspect effective values and changeset conditions. |
| Wrong metadata schema used | `defaultSchemaName` and `liquibaseSchemaName` confused or inconsistently configured | Clarify application schema vs. metadata schema, then standardize across runners. |
| Works locally but fails in pipeline | Differences in Liquibase version, driver, classpath, working directory, or environment variables | Standardize versions and runner inputs. |
| Pipeline reports waiting for lock | Another process holds `DATABASECHANGELOGLOCK` or runners use different metadata schemas | Verify the lock owner and metadata configuration before taking action. |

Do not troubleshoot by adding CLI flags via trial-and-error. Identify which source supplies each value, which value the command actually receives, and whether the target database is correct.

## 9. Example of a Controlled Deployment Workflow

Suppose a team develops an order management service. The root changelog is packaged with the artifact and shared across environments. `liquibase-test.properties` holds the test URL, driver, schema, and test context; credentials are supplied by the pipeline from a secret store. When the job runs, it calls `validate`, `status --verbose`, and `update-sql` in sequence to check the changelog and preview the SQL. Reviewers confirm the target database, changesets, and SQL, and then the job executes `update`.

When releasing to production, the pipeline selects `liquibase-prod.properties`, injects production credentials via the secrets mechanism, and uses the exact same Liquibase version and tested changelog artifact. The job logs the environment, tool version, changelog, and non-secret parameters. If another job is migrating the same database concurrently, `DATABASECHANGELOGLOCK` coordinates execution rights across runners sharing the lock table.

If production encounters a connection error, the team inspects the URL, access permissions, driver, and metadata schema before touching the changelog. If a migration has already started and failed, the team compares `DATABASECHANGELOG` against the actual schema to determine changeset states. Editing connection configuration does not automatically roll back executed changes; rollback or forward-fix must still be planned based on the migration content and DBMS capabilities.

## 10. Checklist for Managing `liquibase.properties` and CLI

- [ ] Defaults file is explicitly specified in local scripts and pipelines via `--defaults-file` where needed.
- [ ] Each environment has appropriate, reviewed URL, schema, and context/label configuration.
- [ ] `defaultSchemaName` and `liquibaseSchemaName` are understood correctly and consistent across runners.
- [ ] CLI arguments override only intentional values; reviewers can determine which values apply to a run.
- [ ] Syntax and property names are verified against the exact Liquibase version.
- [ ] Paths for defaults files, changelogs, includes, and classpath work under the CI/CD working directory.
- [ ] Passwords, tokens, and credentials are absent from Git, shell history, and pipeline logs.
- [ ] Spring Boot uses appropriate `spring.liquibase.*` configuration; the team does not confuse it with CLI defaults files.
- [ ] Before `update`, the pipeline checks target configuration, runs validate/status, and reviews preview SQL.
- [ ] After migration, outcomes are verified against logs, `DATABASECHANGELOG`, and the actual schema.

`liquibase.properties` provides a manageable, reusable set of defaults; command-line arguments give explicit control over individual executions. By separating configuration per environment, protecting credentials, controlling override sources, and verifying before `update`, teams can share a single Liquibase changelog across development, staging, and production while preserving traceability and controlled deployments.
