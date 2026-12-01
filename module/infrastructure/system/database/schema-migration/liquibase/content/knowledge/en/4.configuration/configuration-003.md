# Configuring via Environment Variables and Value Precedence

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, configuration determines which database Liquibase connects to, which changelog it loads, which account it uses, and which changesets belong to the deployment scope. When promoting migrations across multiple environments, these values must vary by environment without forcing engineering teams to edit changelog content or build different artifacts.

Environment variables are a common way to pass configuration from the operating system, containers, or CI/CD pipelines into the Liquibase process. Using them correctly requires understanding variable naming conventions, configuration sources, and the precedence order when a property appears in multiple places. It is also essential to distinguish Liquibase CLI configuration from Spring Boot configuration: they have separate binding mechanisms and namespaces, even though both can receive values from environment variables.

## 1. What Groups of Values Does Configuration Cover?

A Liquibase run typically involves the following configuration groups:

| Group | Examples | Purpose |
|---|---|---|
| Connection | JDBC URL, driver, username, password | Selects the target database and authenticates |
| Changelog | Root changelog file, search path | Identifies the set of changesets to read |
| Execution scope | Context, label, dbms | Selects changesets appropriate for the deployment |
| Schema | Default schema, Liquibase schema | Determines where application objects and history tables reside |
| Command behavior | Log level, timeout, output | Controls how commands execute and report |
| Security | Migration account, secret, certificate | Limits privileges and protects connection details |

For example, the same artifact can be deployed to three different databases:

- Development uses the test database and the dev context.
- Staging uses the integration-test database and the staging context.
- Production uses the operational database and a migration account with controlled permissions.

Changes to URLs, credentials, and execution scope should be supplied by each environment's configuration. Released changelogs should remain immutable so the exact same artifact progresses through each deployment stage.

## 2. Liquibase CLI Configuration Sources

Liquibase can receive a property from multiple sources. For standard CLI configuration, the precedence order from highest to lowest is:

| Precedence | Source | Example |
|---:|---|---|
| 1 — highest | Command-line arguments | --url=jdbc:postgresql://... |
| 2 | JVM system properties | -Dliquibase.command.url=... |
| 3 | Environment variables | LIQUIBASE_COMMAND_URL |
| 4 | Liquibase properties file | url=jdbc:postgresql://... |
| 5 — lowest | Default values | Liquibase or driver built-in defaults |

If the same property is declared in multiple sources, the higher-precedence source determines the effective value. For instance, a URL passed as a CLI argument overrides a URL from an environment variable; an environment variable overrides a URL in liquibase.properties.

This order establishes a clear separation of responsibilities: a properties file can hold stable values, the environment supplies deployment-specific settings, and CLI arguments handle intentional per-run overrides. However, temporary overrides can also cause a command to target an unintended database. Before running update, confirm the effective connection values and the command being invoked.

The precedence order above applies to Liquibase CLI configuration. When running Liquibase through Spring Boot, Spring Boot manages application configuration sources under its own rules; do not use this table to infer Spring's full binding order.

## 3. Setting Environment Variables for the Liquibase CLI

Liquibase environment variable names are generally derived from configuration property names by uppercasing and replacing dots or hyphens with underscores. For command-scoped properties, variable names typically carry the LIQUIBASE_COMMAND_ prefix.

Commonly used variables:

| Property to Configure | Commonly Used Environment Variable |
|---|---|
| Connection URL | LIQUIBASE_COMMAND_URL |
| Username | LIQUIBASE_COMMAND_USERNAME |
| Password | LIQUIBASE_COMMAND_PASSWORD |
| Changelog file | LIQUIBASE_COMMAND_CHANGELOG_FILE |
| Driver | LIQUIBASE_COMMAND_DRIVER |
| Default schema | LIQUIBASE_COMMAND_DEFAULT_SCHEMA_NAME |
| Liquibase schema | LIQUIBASE_COMMAND_LIQUIBASE_SCHEMA_NAME |
| Contexts | LIQUIBASE_COMMAND_CONTEXTS |
| Labels | LIQUIBASE_COMMAND_LABELS |
| Log level | LIQUIBASE_LOG_LEVEL |

Supported property and environment variable names can depend on the Liquibase version and CLI packaging. Cross-check the documentation for your installed version and command help before putting variable names into shared pipelines. Do not guess a variable name solely by concatenating words; confirm that your version recognizes it.

### PowerShell Example

The variables below apply only to the current PowerShell session and child processes launched from it:

~~~powershell
$env:LIQUIBASE_COMMAND_URL = "jdbc:postgresql://localhost:5432/customer_db"
$env:LIQUIBASE_COMMAND_USERNAME = "liquibase_runner"
$env:LIQUIBASE_COMMAND_PASSWORD = "<secret-from-secure-store>"
$env:LIQUIBASE_COMMAND_CHANGELOG_FILE = "db/changelog/db.changelog-master.yaml"
$env:LIQUIBASE_COMMAND_CONTEXTS = "dev"
$env:LIQUIBASE_LOG_LEVEL = "info"

liquibase status --verbose
liquibase validate
liquibase update-sql
~~~

After reviewing the preview SQL and deciding to deploy, you can run:

~~~powershell
liquibase update
~~~

When finished, remove sensitive variables from the current session:

~~~powershell
Remove-Item Env:LIQUIBASE_COMMAND_PASSWORD
~~~

Do not use setx for an ordinary run. setx persists variables in the user or system environment so future processes inherit them; this can keep configuration around longer than intended and cause later runs to reuse stale values accidentally.

### Linux or macOS Example

~~~bash
export LIQUIBASE_COMMAND_URL="jdbc:postgresql://localhost:5432/customer_db"
export LIQUIBASE_COMMAND_USERNAME="liquibase_runner"
export LIQUIBASE_COMMAND_PASSWORD="<secret-from-secure-store>"
export LIQUIBASE_COMMAND_CHANGELOG_FILE="db/changelog/db.changelog-master.yaml"
export LIQUIBASE_COMMAND_CONTEXTS="dev"
export LIQUIBASE_LOG_LEVEL="info"

liquibase status --verbose
liquibase validate
liquibase update-sql
~~~

You can remove the variable from the current shell with:

~~~bash
unset LIQUIBASE_COMMAND_PASSWORD
~~~

Environment variables are case-sensitive on many Unix operating systems. Use the exact names specified by the Liquibase documentation. When a URL or value contains special characters, quote it appropriately for your shell to avoid unintended word splitting or character interpretation.

## 4. Combining Environment Variables with liquibase.properties

The liquibase.properties file is suited for storing non-sensitive configuration shared across a project, such as the default changelog, driver, or schemas. Example:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
driver=org.postgresql.Driver
defaultSchemaName=app
liquibaseSchemaName=liquibase
logLevel=info
~~~

URL, username, and password can be supplied from the deployment environment so the file is neither tied to a single database nor stores secrets. For example, the properties file supplies the changelog and default schemas, while the pipeline sets LIQUIBASE_COMMAND_URL, LIQUIBASE_COMMAND_USERNAME, and LIQUIBASE_COMMAND_PASSWORD before invoking Liquibase.

You can specify a particular configuration file when running the CLI:

~~~bash
liquibase --defaults-file=./config/liquibase.properties status --verbose
~~~

Relative paths are typically resolved from the process working directory. In CI/CD, define the working directory explicitly or use paths aligned with the job workspace. If multiple properties files exist for different purposes, specify explicitly which file each command uses instead of relying on an arbitrarily discovered default file.

Do not put real passwords into properties files committed to Git. If the project includes a template file, include only variable names or placeholder values; actual secrets must be provisioned from a secret vault or the runtime platform's security mechanism.

## 5. Precedence Mechanism in Spring Boot

When Liquibase runs alongside a Spring Boot application, configuration is typically declared under the spring.liquibase namespace and the application's datasource resides under spring.datasource. Spring Boot uses externalized configuration to merge values from application.yml, profile-specific files, environment variables, JVM properties, and command-line arguments.

Broadly speaking, higher-precedence sources include command-line arguments, JVM system properties, OS environment variables, profile-specific application configuration, default application configuration, and application defaults. Sources such as test properties, imported configurations, or custom property sources can introduce additional ordering; when exact resolution matters, check the documentation for the specific Spring Boot version and runtime environment in use.

Example application.yml configuration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: ${LIQUIBASE_CONTEXTS:dev}
    labels: ${LIQUIBASE_LABELS:}
~~~

Spring can resolve placeholders from environment variables or other property sources. The syntax ${LIQUIBASE_CONTEXTS:dev} means use the value of LIQUIBASE_CONTEXTS if provided, otherwise fall back to dev. This is a placeholder fallback; a variable that is set to an empty value can behave differently from an unset variable.

Commonly used environment variables for Spring Boot:

~~~bash
export SPRING_DATASOURCE_URL="jdbc:postgresql://localhost:5432/customer_db"
export SPRING_DATASOURCE_USERNAME="app_runner"
export SPRING_DATASOURCE_PASSWORD="<secret-from-secure-store>"
export SPRING_LIQUIBASE_ENABLED="true"
export SPRING_LIQUIBASE_CONTEXTS="dev"
~~~

Spring Boot uses relaxed binding to map environment variable names to properties. The common rule is to uppercase, replace dots with underscores, and strip hyphens from property names. For example, spring.liquibase.change-log maps to SPRING_LIQUIBASE_CHANGELOG. Verify the exact mapping for your project's Spring Boot version, especially for multi-word properties or nested structures.

If no separate connection configuration is set for Liquibase, Spring Boot typically uses the datasource configured for the application. When spring.liquibase.url or separate Liquibase credentials are declared, migrations can use a dedicated connection separate from the application datasource. This is helpful when the migration account requires higher DDL privileges than the application account, though both sets of credentials and permissions must be managed clearly.

Common properties under spring.liquibase include enabled, change-log, url, user, password, contexts, labels, default-schema, liquibase-schema, drop-first, and clear-checksums. Some properties can have major impact on the database; enable them only in reviewed configurations. In particular, never enable drop-first in environments with data that must be preserved.

## 6. Distinguishing the Two Environment Variable Systems

A project may run the Liquibase CLI in a pipeline while also running Spring Boot-integrated Liquibase at application startup. Both runners may target the same database, yet their configuration names differ:

| Purpose | Liquibase CLI | Spring Boot |
|---|---|---|
| URL | LIQUIBASE_COMMAND_URL | SPRING_LIQUIBASE_URL or SPRING_DATASOURCE_URL |
| Username | LIQUIBASE_COMMAND_USERNAME | SPRING_LIQUIBASE_USER or SPRING_DATASOURCE_USERNAME |
| Password | LIQUIBASE_COMMAND_PASSWORD | SPRING_LIQUIBASE_PASSWORD or SPRING_DATASOURCE_PASSWORD |
| Changelog | LIQUIBASE_COMMAND_CHANGELOG_FILE | SPRING_LIQUIBASE_CHANGELOG |
| Context | LIQUIBASE_COMMAND_CONTEXTS | SPRING_LIQUIBASE_CONTEXTS |
| Labels | LIQUIBASE_COMMAND_LABELS | SPRING_LIQUIBASE_LABELS |

The table above shows common naming conventions; exact names must be verified against the Liquibase version, Spring Boot version, and how the project binds configuration. LIQUIBASE_COMMAND_URL does not automatically replace SPRING_DATASOURCE_URL in a Spring Boot application, and SPRING_LIQUIBASE_URL is not by default a Liquibase CLI configuration variable.

Choose the right namespace for the executing process. If CI/CD invokes the Liquibase CLI, provide the corresponding LIQUIBASE_COMMAND_ variables. If the pipeline boots a Spring Boot application so migrations run at startup, configure spring.liquibase.* and the corresponding datasource. Avoid setting both sets of variables with different values without explicitly documenting which step uses which set.

## 7. Designing Configuration for Multiple Environments

A solid deployment configuration separates three categories of data:

1. **Shared configuration:** default changelog, driver, and rarely changing options; can live in liquibase.properties or application.yml.
2. **Environment-specific configuration:** URL, schema, context, label, and connection parameters; supplied via environment variables or profile configuration files.
3. **Secrets:** passwords, tokens, private keys, and credentials; retrieved from a secret manager or CI/CD secret vault.

Example environment matrix:

| Property | Development | Staging | Production |
|---|---|---|---|
| JDBC URL | Dev database | Staging database | Production database |
| Migration account | liquibase_dev | liquibase_stage | liquibase_prod |
| Context | dev | staging | prod |
| Label | dev-test | release-candidate | release |
| Password source | Dev secret | Staging secret | Controlled production secret |

The values in the table are illustrative examples. Actual database names, accounts, and context rules must follow your project architecture.

Keep the artifact and changelog identical when promoting from staging to production. The pipeline changes only the approved connection configuration and environment scope. If you modify the changelog between deployments, staging test results no longer represent what will execute in production.

Contexts and labels are filters for selecting changesets, not database authorization mechanisms. Anyone able to alter context or label variables can alter which changesets get selected. Therefore, migration execution rights and database access must be controlled independently via accounts, pipeline permissions, and approval workflows.

## 8. Protecting Credentials

Environment variables avoid writing passwords directly inside changelogs or committed configuration files, but they do not automatically make secrets completely safe. A process can read its own environment; host admin privileges, diagnostic logs, process dumps, or misconfigured CI can expose values.

Apply the following practices:

- Never commit passwords, tokens, or private keys to Git, liquibase.properties, application.yml, or scripts.
- Use a secret manager, CI/CD secret store, or short-lived credential issuance mechanisms.
- Grant secrets only to jobs that need to run migrations and restrict who can view or edit pipeline configurations.
- Never print the full environment to logs; avoid debug commands that may expose passwords.
- Do not embed secrets in JDBC URLs if URLs may be written to logs or error messages.
- Avoid passing passwords directly as command-line arguments since process lists or execution logs may expose arguments.
- Use a dedicated migration account granted only the privileges needed for schema and data changes within its assigned scope.
- Rotate secrets per operational policy and revoke immediately upon suspected exposure.

For production, separate the migration account from the application runtime account. The migration account runs in release jobs with necessary DDL privileges; the runtime account receives only the data access privileges the application needs. This separation limits impact if application credentials are compromised.

## 9. Verifying Effective Configuration Before Update

A common issue is setting an environment variable while the Liquibase process still uses a different value. Possible causes include a misspelled variable name, a variable set in a different shell, the pipeline failing to pass the variable into a container, the wrong Spring Boot profile, or a CLI argument overriding the environment variable.

Before running migrations:

1. Confirm the Liquibase or Spring Boot version being executed.
2. Confirm the right working directory and the right liquibase.properties file if using the CLI.
3. Verify variable names against version documentation; confirm the variable exists in the executing process's environment.
4. Check whether any CLI argument or JVM system property overrides the value.
5. Confirm URL, database, schema, and account by inspecting non-sensitive configuration; never print passwords.
6. Confirm root changelog, context, label, and dbms.
7. Run status --verbose and validate.
8. Generate SQL with update-sql, read the contents carefully, and confirm the target environment before running update.

You can inspect non-sensitive variables in PowerShell:

~~~powershell
$env:LIQUIBASE_COMMAND_URL
$env:LIQUIBASE_COMMAND_CHANGELOG_FILE
$env:LIQUIBASE_COMMAND_CONTEXTS
~~~

On Linux or macOS:

~~~bash
printf '%s\n' "$LIQUIBASE_COMMAND_URL"
printf '%s\n' "$LIQUIBASE_COMMAND_CHANGELOG_FILE"
printf '%s\n' "$LIQUIBASE_COMMAND_CONTEXTS"
~~~

Do not use similar commands to print passwords or the entire environment. Verifying the URL still requires checking the expected host, port, database, and schema; a syntactically valid URL can still point to the wrong environment.

## 10. Troubleshooting Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Liquibase connects to the wrong database | Wrong URL variable, CLI override, or shell/container not receiving the variable | Inspect configuration sources in precedence order and verify effective URL |
| Missing URL or driver error | Wrong variable name, not exported, wrong namespace, or defaults file not loaded | Match property names against environment variables for your installed version |
| Password rejected | Wrong/expired secret, wrong user, or secret not passed into the job | Check secret reference and account; do not log passwords |
| Wrong changelog executed | Unexpected working directory, wrong relative path, or different profile | Use explicit paths and confirm root changelog and artifact |
| Changesets do not run as expected | Context, label, or dbms filtered changesets out of the run | Inspect effective filters and preconditions |
| Values in application.yml have no effect | Overridden by environment variable, JVM property, or command-line argument | Check Spring Boot config sources and relaxed-binding variable names |
| Works in development but fails in production | Differences in permissions, extensions, schema, DBMS version, or config values | Compare non-sensitive configs and verify database compatibility |
| Migration job uses stale configuration | Runner or container reuses an old environment, secret not refreshed | Provision job/container with fresh variables and verify input configuration |

When diagnosing, distinguish configuration-binding errors from connection errors and changeset-execution errors. If Liquibase does not receive the URL, fix the configuration source. If the connection succeeds but changesets are not selected, examine the changelog, context, label, and preconditions. If changesets are selected but SQL fails, investigate permissions, schema state, data, and database compatibility.

## 11. CI/CD Workflow Example

A migration job in a pipeline can receive the URL and account from a secret store, while the changelog and non-sensitive values come from the artifact or a config file:

~~~bash
# Secret variables injected by the pipeline from the secret store.
export LIQUIBASE_COMMAND_URL="$MIGRATION_JDBC_URL"
export LIQUIBASE_COMMAND_USERNAME="$MIGRATION_DB_USER"
export LIQUIBASE_COMMAND_PASSWORD="$MIGRATION_DB_PASSWORD"

# Environment-specific values configured explicitly.
export LIQUIBASE_COMMAND_CHANGELOG_FILE="db/changelog/db.changelog-master.yaml"
export LIQUIBASE_COMMAND_CONTEXTS="$DEPLOY_CONTEXT"
export LIQUIBASE_LOG_LEVEL="info"

liquibase status --verbose
liquibase validate
liquibase update-sql
~~~

After reviewing the SQL and release gates, the pipeline executes update in a controlled job:

~~~bash
liquibase update
~~~

The job must ensure variables are injected into the exact container or runner executing Liquibase. Do not assume a variable declared in one stage automatically exists in another stage; many platforms create independent processes or containers per job. Pass data through variables, secrets, or artifacts properly while respecting access boundaries.

After execution, the pipeline should archive status, validate results, reviewed SQL, and deployment logs per retention policy. Never place passwords or secrets inside artifacts. You can verify history in DATABASECHANGELOG and inspect the schema after update as evidence that the migration completed.

## 12. Pre-Deployment Configuration Checklist

- [ ] Confirmed whether the executing process is the Liquibase CLI or Spring Boot.
- [ ] Verified tool version and supported environment variable names.
- [ ] Identified which configuration sources can override others.
- [ ] Verified target URL, database, schema, and account.
- [ ] Loaded the right liquibase.properties or application profile.
- [ ] Verified root changelog and working directory.
- [ ] Context, label, and dbms match the target deployment environment.
- [ ] Secrets are provisioned from a secure store and absent from Git and logs.
- [ ] Migration account holds the exact permissions required.
- [ ] Ran status, validate, and reviewed update-sql.
- [ ] Confirmed the pipeline passes configuration into the right job/container.
- [ ] After update, verified DATABASECHANGELOG and the actual schema.

The precedence mechanism lets Liquibase merge configuration from multiple sources, but it is only safe when operations teams know clearly which namespace the process uses and which value wins. Keep shared settings in the appropriate file, supply environment-specific values via environment variables or profiles, provision secrets through a secret store, and verify the effective configuration before running migrations. Applied consistently, the same changelog can be deployed with verification across development, staging, and production while integrating cleanly with Spring Boot and CI/CD.
