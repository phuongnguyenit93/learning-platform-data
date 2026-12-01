# Separating Environment-Specific Values

In the **Parameterization** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to use the same set of Liquibase changelogs and changesets across development, testing, staging, and production, while supplying **environment-appropriate values** at deployment time. Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Proper parameterization is a key part of running verified migrations, preparing rollbacks, and integrating with Spring Boot or CI/CD.

For example, the customer table needs to be created in schema app_dev in development, schema app_stage in staging, and schema app in production. If you duplicate three changelog files just to change schemaName, the team will have to maintain three copies of migration content, risking changeset identifier drift or updating one environment while forgetting another. Instead, the changelog only declares the intent to create the table; the target schema name is passed from deployment configuration.

**Core principle:** keep migration code stable, manage environment differences in the appropriate configuration source, and record the values used during deployment so they can be verified later.

## 1. Distinguishing four types of information

Not every value that looks similar belongs in a changelog parameter.

| Value type | Example | Appropriate management location |
|---|---|---|
| Database connection | JDBC URL, username, password, driver | CLI, application configuration, environment secret store |
| Schema/data change properties | Schema name, a stable reference data code | Changelog parameter if it genuinely must differ across environments |
| Changeset selection filters | Context dev/prod, labels, dbms | Execution scope configuration and changeset attributes |
| Application runtime configuration | API endpoints, logging levels, frequently changed feature flags | Environment variables, config service, or application configuration; avoid freezing into migrations unless necessary |

An easily confused example: the JDBC URL tells Liquibase **which database to connect to**, whereas the appSchema parameter in the changelog tells Liquibase **which schema to create objects in**. Both values may contain the environment name, yet they belong to two different configuration layers.

Similarly, contextFilter on a changeset means selecting or skipping the entire changeset by context. It does not automatically substitute appSchema with app_dev. To run the same changeset with different values, supply changelog parameters explicitly.

## 2. How do changelog parameters work?

Liquibase supports **property substitution**: in supported places within a changelog, an expression of the form ${parameterName} is replaced with a value declared or passed in for the run.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-release-note"
      author: "team-db"
      changes:
        - createTable:
            schemaName: "${appSchema}"
            tableName: release_note
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: title
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: "${appSchema}"
            tableName: release_note
~~~

When Liquibase receives appSchema=app_dev, the changeset is used to create table app_dev.release_note. When it receives appSchema=app, it targets app.release_note. The changelog file content, id, and author remain unchanged.

This differs from **prepared statement parameters** in JDBC. The ${appSchema} expression is a value-substitution mechanism when Liquibase processes the changelog; it is not a `?` marker safely bound by the DBMS like query data. For parameters inserted into SQL, treat them as statement-shaping inputs and validate them strictly before running.

An unsupplied parameter may leave Liquibase unable to resolve the schema name or produce unintended commands, depending on usage position and version. Therefore, pipelines must validate the presence and validity of all required parameters **before** the update command, rather than waiting for a database SQL error to reveal missing configuration.

## 3. Rules for designing parameter names and scope

Name parameters after their business meaning or usage role rather than hard-coding environment names:

- appSchema: schema holding application objects.
- lookupSchema: schema holding shared lookup data, if the system genuinely has such a schema.
- seedRegionCode: reference region code used in a specific migration.
- archiveTableSuffix: archive table suffix if required by the DBMS or architecture.

Do not name a parameter productionSchema if the same parameter will also be used in development and staging. A shared naming scheme lets the same changelog receive per-environment values without altering its structure.

For parameters identifying schemas/tables/indexes, the convention should cover:

1. **Owner:** who is authorized to declare or change the value in the pipeline.
2. **Source:** CLI, Spring Boot, properties file, or secret/config store.
3. **Valid values:** allowlist or DBMS identifier validation rules.
4. **Required status:** whether it may be omitted or left empty.
5. **Impact of change:** whether it affects checksums, rollbacks, and object paths.
6. **Deployment trail:** which logs or metadata record the non-sensitive values used.

For example, schemaName is a SQL object name. Different DBMSs have different case-sensitivity rules, identifier quoting requirements, or character limits. If the team only permits app_dev, app_stage, and app, enforce an allowlist in the pipeline. Never arbitrarily concatenate user-supplied values into schema names or SQL strings.

## 4. Separating changelogs from environment configuration

Sample project layout:

~~~text
db/
  changelog/
    db.changelog-master.yaml
    changes/
      20261119-001-create-release-note.yaml
config/
  liquibase-dev.properties
  liquibase-stage.properties
  liquibase-prod.properties
~~~

This is an **illustrative layout**; creating three properties files is not mandatory. A pipeline can also use one shared configuration file while per-environment values are supplied via CI/CD variables or secrets.

Root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/20261119-001-create-release-note.yaml
      relativeToChangelogFile: true
~~~

The child changeset file uses appSchema as shown in section 2. When promoting from staging to production, **do not duplicate or edit the changeset file**; switch the appSchema configuration and connection details, then verify the target database.

You can use the property element in a changelog to define a value:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: app_dev
~~~

However, a hard-coded value like app_dev inside a shared changelog weakens environment separation. Moreover, duplicate property names or declarations across multiple sources follow precedence/registration rules that depend on configuration. To avoid ambiguity, choose **one authoritative source** for each environment parameter and avoid declaring competing values in the changelog.

If a default value is genuinely needed for local environments, make clear how that default applies and verify that production **cannot** accidentally use it. For parameters selecting production databases/schemas, failing fast on missing configuration is usually safer than silently falling back to a development value.

## 5. Passing parameters when running Liquibase CLI

Liquibase CLI supports supplying changelog parameters via options of the form **-DparameterName=value**. Illustrative example when URL, username, password, and driver are configured separately:

~~~bash
liquibase -DappSchema=app_dev   --changelog-file=db/changelog/db.changelog-master.yaml   validate

liquibase -DappSchema=app_dev   --changelog-file=db/changelog/db.changelog-master.yaml   status --verbose

liquibase -DappSchema=app_dev   --changelog-file=db/changelog/db.changelog-master.yaml   update-sql
~~~

After reviewing the generated SQL and confirming the target database is indeed development, you can run:

~~~bash
liquibase -DappSchema=app_dev   --changelog-file=db/changelog/db.changelog-master.yaml   update
~~~

The examples above use Bash line wrapping. On PowerShell, write them on a single line to avoid differences in line-continuation rules:

~~~powershell
liquibase -DappSchema=app_dev --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
~~~

How `-D` is passed and how parameters are configured can vary by CLI version; confirm the syntax against your Liquibase version before finalizing a pipeline. In automated workflows, parameters for validate, status, update-sql, and update must be consistent. If you review update-sql with appSchema=app_stage but run update with appSchema=app, the actual deployed SQL can differ substantially from what was reviewed.

Liquibase also supports configuration through defaults files like liquibase.properties. In versions supporting **parameter.** in properties files, for example:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
parameter.appSchema=app_dev
~~~

This example contains only non-sensitive values. Property names and precedence between files, CLI, JVM, and environment must be checked against your version. More important than memorizing the entire precedence table is avoiding declaring the same parameter in multiple sources without a clear reason, and inspecting the resolved values before update.

## 6. Distinguishing CLI environment variables from changelog parameters

A common mistake is thinking that setting an OS environment variable APP_SCHEMA will cause Liquibase to automatically substitute ${appSchema} in every changelog. Do not assume that: **OS environment variables** and **Liquibase changelog parameters** are two separate concepts requiring an explicit passing or mapping mechanism.

Shell example:

~~~bash
export APP_SCHEMA=app_dev

liquibase -DappSchema="$APP_SCHEMA"   --changelog-file=db/changelog/db.changelog-master.yaml   status --verbose
~~~

Here, the shell expands APP_SCHEMA first; the -D argument passes that value into Liquibase's appSchema parameter. Because the mapping is written **explicitly**, it is easy to understand and test.

Environment variables such as LIQUIBASE_COMMAND_URL and LIQUIBASE_COMMAND_USERNAME configure **Liquibase CLI connections/commands**; they do not automatically become arbitrary property substitutions inside the changelog.

Specific versions or wrappers may support passing changelog parameters directly from the environment. When choosing such an approach, confirm the variable naming, scope, precedence, and type conversion in the documentation for the version being run. Avoid setting a variable that looks plausible and assuming Liquibase picked it up.

## 7. Passing parameters from Spring Boot

When Liquibase is integrated into Spring Boot, Spring Boot manages application configuration sources. Besides the URL and datasource details, it provides properties to forward parameters to Liquibase.

Example application.yml using environment placeholders:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    parameters:
      appSchema: ${APP_SCHEMA}
~~~

With this configuration:

- DB_URL/DB_USERNAME/DB_PASSWORD select the application's database and connection details.
- APP_SCHEMA is resolved by Spring and then passed into the spring.liquibase.parameters map.
- Inside the changelog, ${appSchema} is replaced by Liquibase with the corresponding value.

Spring Boot uses its own externalized configuration and relaxed binding rules. Do not apply Liquibase CLI precedence rules directly to a Spring Boot application. If spring.liquibase.url or separate Liquibase credentials are configured, the migration connection can differ from the runtime datasource; verify both accurately.

Example variables on Linux:

~~~bash
export DB_URL="jdbc:postgresql://localhost:5432/customer_dev"
export DB_USERNAME="app_runner"
export DB_PASSWORD="<provided-by-secret-store>"
export APP_SCHEMA="app_dev"
~~~

In real deployment projects, passwords should be injected from a secret manager, not written directly into scripts or committed to Git. In production, consider using a dedicated migration account with appropriate DDL privileges, separated from the application runtime account with narrower privileges.

Spring profiles can be used to manage non-sensitive configuration:

~~~yaml
# application-staging.yml
spring:
  liquibase:
    parameters:
      appSchema: app_stage
~~~

However, if environment variables or command-line options also override the same property, check which source has higher precedence. For values that determine the target environment, inspect the active profile and resolved values rather than reading only one YAML file.

## 8. Configuration matrix for deploying the same artifact

Suppose the same changelog creates the release_note table. An illustrative configuration:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| Target database | customer_dev | customer_stage | customer_prod |
| appSchema | app_dev | app_stage | app |
| Migration account | migrator_dev | migrator_stage | migrator_prod |
| Context | dev | staging | prod |
| Label filter | test | release-candidate | release |
| Changelog | Same artifact A | Same artifact A | Same artifact A |
| Password | Dev secret | Staging secret | Prod secret |

This table illustrates four kinds of differences:

1. **Connection**: URL and migration account vary by environment.
2. **Value substitution**: appSchema differs while the changeset remains the same.
3. **Scope selection**: contexts or labels can select different sets of changesets.
4. **Security**: each environment has its own secrets and privileges.

Contexts and labels are not direct substitutes for appSchema. You can combine contextFilter=prod and appSchema=app, but the two attributes solve different problems. Selecting the right context also does not compensate for a URL pointing to the wrong database.

To ensure a verified release, the artifact from build/test should be promoted intact across environments with the same reviewed set of schema changes. Only per-environment configuration changes, while the id, author, filename, and content of released changesets must remain stable.

## 9. When to parameterize vs. when to split changesets?

**Parameterize** when the migration intent is identical across every environment and the difference is designed upfront:

- Target schema name for the same object.
- An object identifier that varies under a controlled architecture.
- Stable reference data whose value legitimately differs by environment and belongs in the database.

**Split or filter changesets** when the *nature of the change* differs:

- Development needs mock data that must not be created in production.
- Different DBMSs require non-equivalent SQL features.
- An environment has an unreleased feature requiring scope control.
- The migration must follow different intermediate steps with different dependencies.

For example, seeding test data can use contextFilter:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-seed-demo-customer"
      author: "team-db"
      contextFilter: "dev"
      changes:
        - insert:
            schemaName: "${appSchema}"
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 999999
              - column:
                  name: email
                  value: "demo@example.test"
~~~

This changeset is meant for development; do not simply swap the email via a parameter and let it run in production if the data is intended only for testing.

Across different DBMSs, a dbms attribute or separate changesets are often clearer and safer to review than a ${sqlStatement} string holding an entire SQL statement. Parameterizing full SQL obscures change intent, increases SQL injection risk, and creates deployment drift.

## 10. Parameterizing reference data and key limitations

Liquibase can substitute properties in change type values; however, not every environment value belongs in a migration.

For example, an existing app_setting table needs to store a fixed public endpoint for initial setup:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-seed-public-endpoint"
      author: "team-db"
      changes:
        - insert:
            schemaName: "${appSchema}"
            tableName: app_setting
            columns:
              - column:
                  name: setting_key
                  value: PUBLIC_API_BASE_URL
              - column:
                  name: setting_value
                  value: "${publicApiBaseUrl}"
      rollback:
        - delete:
            schemaName: "${appSchema}"
            tableName: app_setting
            where: "setting_key = 'PUBLIC_API_BASE_URL'"
~~~

This makes sense only if the data is designed as **initial seed data tied to the migration lifecycle**. If the URL needs to change frequently during application operations, application configuration or a config service is more appropriate. Do not create a new changeset every time a runtime URL changes just because property substitution is available.

Another limitation: DATABASECHANGELOG stores changeset history, checksums, and standard deployment metadata, but it should not be treated as a store of **all resolved parameter values**. For accurate auditing, pipelines should record the **non-sensitive** values used—such as appSchema and artifact ID—in a separate deployment record.

Never write passwords, tokens, private keys, or secrets into data columns merely for the convenience of substituting them with ${...}. If a maintenance operation truly needs a secret, use a secure provisioning mechanism, restrict privileges, and strictly prevent the secret from appearing in generated SQL or logs.

## 11. Checksums and risks when changing parameters after deployment

Liquibase identifies a changeset by **ID + AUTHOR + FILENAME**. Property substitution does not change the declared id or author, but resolved values can affect the content Liquibase uses for checksum validation and execution, depending on change type and version.

Two cases must be distinguished:

**Different values on two independent databases.** If staging first deploys with appSchema=app_stage and production first deploys with appSchema=app, that can be a normal design. Each database has its own DATABASECHANGELOG and history; test changeset suitability in each environment.

**Changing the value on a database where it already ran.** If a changeset previously created app_stage.release_note and is then run again with appSchema=app_archive, Liquibase does not automatically infer that you want to move the table. It may report a checksum mismatch or act according to changeset rules, and even if undetected, the history state still does not prove the new table exists. The safe approach is to treat deployed changesets as immutable and create a **new changeset** to change schemas, rename objects, or migrate data.

Do not use clear-checksums, validCheckSum, runOnChange, or runAlways as a default way to legitimize changing environment values after deployment. Those mechanisms serve distinct purposes and can cause DDL/DML operations to re-run. When a value change affects already-deployed behavior, clarify whether it is configuration for a **new deployment** or an **incremental migration**.

A practical rule: **any parameter that could alter SQL or objects already created by an older changeset must be governed by a verified schema-change process**, not merely by updating an environment variable.

## 12. Parameters and rollbacks can diverge

In section 2, the rollback uses the same ${appSchema} as createTable. This is sound if the value is always guaranteed to match during rollback. However, suppose the initial migration ran with appSchema=app_dev, and later an operator changes it to app_test before running rollback; Liquibase may resolve the rollback using the **current value**, not the value you assumed was used during update.

In that case, rollback risks targeting the wrong schema or failing to find the object. Key lessons:

1. Record the non-sensitive parameters used for each deployment.
2. When preparing a rollback, confirm the exact database, changelog revision, and parameter values matching the update.
3. Preview rollback SQL using the tool/command appropriate for your Liquibase version.
4. Inspect the actual schema, dependencies, and data before running rollback.
5. Do not assume a technical rollback can always recover data: dropTable or dropColumn can erase newly created data.

Some change types have automatic rollback, but hand-written SQL, complex data changes, or irreversible operations generally require explicit rollback and a recovery plan. When production already holds critical data, a forward fix or a controlled backup/restore may be needed.

## 13. Changelog parameters with raw SQL and formatted SQL

When using the sql or sqlFile change types, you may need to substitute values inside SQL content, though support level and syntax depend on file-loading context and Liquibase version. Example SQL containing a schema identifier:

~~~sql
CREATE TABLE ${appSchema}.audit_event (
    id BIGINT PRIMARY KEY,
    event_name VARCHAR(100) NOT NULL
);
~~~

This is **text substitution into SQL**. The appSchema value must be checked against an allowlist or DBMS identifier rules before entering the SQL statement. Never let external users or requests directly control this parameter.

With a formatted SQL changelog:

~~~sql
--liquibase formatted sql

--changeset team-db:20261119-004-create-audit-event
CREATE TABLE ${appSchema}.audit_event (
    id BIGINT PRIMARY KEY,
    event_name VARCHAR(100) NOT NULL
);
--rollback DROP TABLE ${appSchema}.audit_event;
~~~

In real projects, verify your Liquibase version and property substitution support for your changelog format using validate, status, and update-sql. Do not assume that because the DBMS accepts a SQL string, Liquibase substituted the right parameter.

If completely different SQL statements are needed on PostgreSQL and Oracle, declaring changesets with dbms filters or separate SQL files is clearer to review and safer than stuffing an entire SQL statement into a parameter. Do not use parameterization to obscure changes in migration logic.

## 14. Controlling precedence across multiple value sources

Parameter sources may include CLI flags, properties files, application configuration, changelog properties, and wrapper or CI/CD environment mechanisms. **Do not assume the precedence order of connection settings and the precedence order of changelog parameters are always identical.** Exact behavior can depend on Liquibase version and invocation method (CLI or Spring Boot).

A controllable design includes:

- Giving each environment parameter one authoritative source per job.
- For CLI, explicitly mapping pipeline variables to -DparameterName=value or a version-supported configuration mechanism.
- For Spring Boot, passing values into spring.liquibase.parameters via Spring property sources.
- Avoiding sensitive production defaults inside the changelog.
- Not adding duplicate property names in child changelogs expecting them to override existing properties.
- Recording the job's effective non-sensitive configuration for incident investigation.

If two competing values for appSchema are found, resolve the conflict in configuration before proceeding. Never pick a value merely because status runs cleanly: status may connect successfully while checking a different schema than expected.

Also pay attention to **substitution timing**. Parameters are resolved when Liquibase processes the changelog, not as runtime variables mutable while a changeset is running. Changing an environment variable after a Liquibase process has started is not a way to update an in-flight migration.

## 15. Security and parameter value validation

Property substitution is not a safe SQL parameter binding mechanism. For schema names, table names, or SQL fragments, ensure inputs are validated. Example pipeline check for three valid schema values:

~~~bash
case "$APP_SCHEMA" in
  app_dev|app_stage|app) ;;
  *)
    echo "Invalid APP_SCHEMA" >&2
    exit 1
    ;;
esac
~~~

This pattern only illustrates a schema allowlist. In real systems, it is even better to map environment -> schema in controlled administrative configuration, restricting operators from entering arbitrary strings.

Never pass strings taken directly from URLs, forms, or untrusted input into parameters. Never dump all environment variables to logs since they may contain secrets. For credentials such as passwords, configure connections via a secret manager and dedicated properties rather than putting them into changelog parameters.

When reviewing generated SQL, check both **identifiers** and **literals**:

- Identifiers: schemas, tables, and indexes must follow DBMS quoting/casing rules.
- Data values: literals may contain quotes or special characters that must be handled properly by the tool/DBMS.
- Privileges: the migration account should be granted only necessary permissions.
- Environment: URL, host, database, schema, and context must match the intended environment.

A syntactically valid parameter value can still cause a business error, such as pointing to another tenant's schema. Validation must therefore verify both syntactic validity **and** environmental intent.

## 16. Verified CI/CD pipeline

A typical pipeline receives appSchema from a controlled deployment variable, fetches the URL and credentials from a secret store, and invokes Liquibase:

~~~bash
# URL, USERNAME, and PASSWORD must be injected by the pipeline's secret store.
export APP_SCHEMA="$DEPLOY_APP_SCHEMA"

case "$APP_SCHEMA" in
  app_dev|app_stage|app) ;;
  *) echo "Schema is not in allowlist" >&2; exit 1 ;;
esac

liquibase -DappSchema="$APP_SCHEMA"   --changelog-file=db/changelog/db.changelog-master.yaml   validate

liquibase -DappSchema="$APP_SCHEMA"   --changelog-file=db/changelog/db.changelog-master.yaml   status --verbose

liquibase -DappSchema="$APP_SCHEMA"   --changelog-file=db/changelog/db.changelog-master.yaml   update-sql
~~~

After reviewing the SQL, confirming the target database, and clearing release gates, run:

~~~bash
liquibase -DappSchema="$APP_SCHEMA"   --changelog-file=db/changelog/db.changelog-master.yaml   update
~~~

In a real pipeline, ensure all four commands use **the same artifact, the same changelog revision, the same target database, and the same parameter values**. Steps running in separate jobs or containers must re-receive variables and secrets through official mechanisms; exporting a variable in one job does not automatically persist it into another.

After update:

1. Query DATABASECHANGELOG on the target database to confirm the changeset was recorded.
2. Verify objects in the exact target schema, e.g., app_stage.release_note in staging.
3. Record artifact ID, changelog version, appSchema, context/label, and execution timestamp (without secrets).
4. Reconcile results against the reviewed SQL.
5. Prepare necessary information for rollback or a forward-fix plan.

Liquibase uses DATABASECHANGELOGLOCK to coordinate concurrent migration processes against the same database. Locking helps limit concurrent execution, but it does not replace pipeline governance and per-environment value verification.

## 17. Diagnosing environment-separation errors

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Table created in an unexpected schema | Wrong appSchema, overridden value, or inappropriate default value | Inspect effective parameters, generated SQL, default schema, and target database |
| Expression ${appSchema} is not replaced | Missing parameter, wrong name/casing, or unsupported syntax/format | Check parameter source, exact spelling, and generated SQL |
| Works in development, permission denied in staging | Staging migration account lacks privileges on target schema | Check user, schema, and actual DDL privileges |
| Changed APP_SCHEMA but old table did not move | Changing a parameter does not create a migration to move objects | Design a new migration; reconcile history and actual schema |
| Checking with update-sql shows a different schema than update | The two commands received different config/parameters | Compare inputs and artifacts of each job; pin values across steps |
| Checksum changes after changing parameter | Resolved value affects recorded changeset content | Inspect the exact change; keep old changeset and create a new one if needed |
| Rollback targets wrong schema | Used a different parameter than original deployment | Restore original parameters; review rollback SQL and target database |
| Only one environment has demo data | Context/label caused changeset to run only in that environment | Check filter scope; do not confuse with parameter substitution |
| Spring Boot reads APP_SCHEMA but Liquibase does not receive it | Missing spring.liquibase.parameters binding or overridden property source | Check Spring Boot config, profiles, and mapped parameters |
| Generated SQL has strange schema name or unusual characters | Unvalidated parameter or untrusted string injected | Halt deployment; check allowlist and configuration source |

When troubleshooting, identify **the exact layer where the error occurred**: connection, parameter binding, changelog parsing, changeset filtering, checksum, or SQL execution. Do not rush to run clear-checksums, edit DATABASECHANGELOG, or retry update repeatedly before confirming the target schema and root cause.

## 18. Practice exercise: same changeset across two test environments

**Prompt:** Create table release_note in two independent test databases. Database A uses schema app_dev, and database B uses schema app_stage. Both use the same YAML changelog with id "20261119-001-create-release-note" and author "team-db".

### Preparation

- Two test databases with corresponding schemas already existing or created by a separate setup step.
- Migration accounts granted appropriate privileges on each database.
- Identical shared changelog across both runs.
- Separate connection settings; appSchema set to app_dev and app_stage respectively.

### Execution on database A

1. Configure connection to A and supply appSchema=app_dev.
2. Run validate and status --verbose.
3. Run update-sql; verify SQL targets app_dev.release_note.
4. Run update on A.
5. Query DATABASECHANGELOG and inspect the actual table in app_dev.

### Execution on database B

1. Configure connection to B and supply appSchema=app_stage.
2. Run validate and status --verbose.
3. Run update-sql; verify SQL targets app_stage.release_note.
4. Run update on B.
5. Query DATABASECHANGELOG and inspect the actual table in app_stage.

### Comparing results

| Comparison point | Database A | Database B |
|---|---|---|
| Changelog source | Same | Same |
| id/author | Same | Same |
| appSchema | app_dev | app_stage |
| Expected object | app_dev.release_note | app_stage.release_note |
| DATABASECHANGELOG | A's separate history | B's separate history |

Question: If after completion you change to appSchema=app_test and re-run update on database A, will the table automatically move to app_test? **No.** Changelog parameters only substitute values when resolving the changelog; moving an existing object requires a specifically designed migration.

Question: If you need to add column published_at to release_note in both environments, should you edit the table-creation changeset or add a new changeset? **Add a new changeset** and continue using appSchema as a parameter, then test on each database.

Question: If you roll back on A while the current configuration happens to have appSchema=app_stage, what is the risk? The rollback SQL may target the wrong schema or fail. Re-verify the parameter value and generated rollback SQL before executing.

## 19. Checklist for designing parameterization

- [ ] Distinguished connection configuration, changelog parameters, filters, and runtime configuration.
- [ ] Parameterized only values that genuinely must differ across environments.
- [ ] Shared changelog preserves id, author, filename, and released content.
- [ ] Parameters are named consistently, with clear purpose and ownership.
- [ ] Each parameter has one authoritative source and validation rule.
- [ ] Production does not rely on development default values.
- [ ] Environment variables are explicitly mapped to changelog parameters.
- [ ] Spring Boot uses spring.liquibase.parameters properly when integrated with the application.
- [ ] Schema/table/SQL values are validated against an allowlist or DBMS rules.
- [ ] Secrets are never placed in changelogs, Git, generated SQL, or logs.
- [ ] Contexts/labels are used to select changesets, not confused with value substitution.
- [ ] Checked checksum impact when changing parameters of recorded changesets.
- [ ] Update and rollback SQL are reviewed with the exact environment parameters.
- [ ] Same artifact, database, schema, and parameters are used consistently across CI/CD steps.
- [ ] Verified DATABASECHANGELOG and actual schema after deployment.
- [ ] Saved non-sensitive values used for update to support auditing and rollback.

Separating environment-specific values is not just about reducing the number of configuration files. It allows **a schema or data change with the same meaning** to be deployed consistently across different databases, while URLs, schemas, accounts, and execution scopes are supplied under control for each environment. When Liquibase property substitution is used in the right places—combined with SQL review, checksum management, history verification, and rollback planning—teams can operate migrations via Spring Boot or CI/CD while keeping changelogs clear and maintainable.
