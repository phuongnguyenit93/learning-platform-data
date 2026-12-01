# Controlling Property Substitution in SQL and Seed Data

## 1. Lesson objectives

Liquibase allows using **changelog properties** to substitute values such as schema names, table names, or certain deployment parameters. As a result, the same migration definition can be executed across multiple environments without duplicating all SQL. However, this mechanism behaves as **text substitution**: an uncontrolled value can break SQL, update the wrong object, or allow seed data to leak into production.

This lesson belongs to the **Parameterization** chapter in the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to build mastery in managing schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on how to **control property substitution in SQL and when generating seed data**, while preserving reliable changeset history.

After this lesson, learners should be able to:

1. Explain how placeholders of the form **${propertyName}** are substituted by Liquibase.
2. Distinguish **changelog properties** from JDBC bind parameters, environment variables, and Spring Boot configuration parameters.
3. Choose properties that can be safely substituted, especially schema names, table names, and data values.
4. Design seed data with clear environment scope, execution preconditions, unique keys, and rollback.
5. Verify post-substitution SQL using validate, update-sql, target database checks, and tests on representative data.
6. Detect risks related to SQL syntax, injection, checksums, changing properties after deployment, and sensitive data leaks.

## 2. Why parameterize migrations?

Suppose an e-commerce application deploys the same **app_setting** table across environments:

| Environment | Example schema | Data |
|---|---|---|
| Development | dev_app | May contain experimental config and sample data |
| Integration test | test_app | Reproducible test data |
| Production | app | Only business data, approved configuration, and reference data |

Writing three separate SQL scripts differing only by schema name forces the team to edit multiple places whenever changing a column or constraint. Liquibase can use one changelog with an **appSchema** parameter and substitute the value when running in each environment.

Example SQL line with a placeholder:

~~~sql
SELECT COUNT(*) FROM ${appSchema}.app_setting;
~~~

If **appSchema = dev_app**, the post-substitution SQL is:

~~~sql
SELECT COUNT(*) FROM dev_app.app_setting;
~~~

If **appSchema = app**, the SQL points to a different schema. Consequently, changing a parameter can change the **affected object**. A small mistake in a configuration file or environment variable can cause a migration to update the wrong database/schema even though the changeset content is unchanged.

Therefore, the purpose of parameterization is **controlled definition reuse**, not turning the changelog into an entry point for arbitrary SQL from users or untrusted sources.

## 3. Liquibase's property substitution mechanism

### 3.1. Placeholder syntax

In changelogs, Liquibase supports expressions of the form:

~~~text
${propertyName}
~~~

When reading and processing the changelog, the tool replaces the expression with the corresponding changelog parameter value at supported positions. Substitution can appear in change type attributes and in SQL content processed by Liquibase, depending on changelog format and SQL loading mechanism.

Example property declaration in YAML:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: dev_app

  - changeSet:
      id: 001-create-app-setting
      author: platform-team
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: app_setting
            columns:
              - column:
                  name: setting_key
                  type: VARCHAR(100)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: setting_value
                  type: VARCHAR(500)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: ${appSchema}
            tableName: app_setting
~~~

**Assumptions:** the dev_app schema already exists and the migration account has privileges to create tables in that schema. The appSchema property is declared right inside the example so learners can see the substitution mechanism; in a real project, this value is typically supplied per runtime environment.

In structured YAML configuration, declaring **schemaName** explicitly is usually easier to control than manually concatenating SQL strings containing schema names in many places. Still, schemaName must be constrained by an allowlist and verified against the target database.

### 3.2. Where do property values come from?

Depending on version and integration, changelog parameters can be supplied through:

- **property** declarations inside the changelog.
- CLI configuration or flags supported by Liquibase.
- Application integration layers, such as **spring.liquibase.parameters** in Spring Boot.
- Pipeline configuration loading mechanisms or Java code calling the Liquibase API.

Do not assume any environment variable with a matching name automatically becomes a changelog parameter. For instance, the **APP_SCHEMA** environment variable must be mapped explicitly through a configuration source recognized by Liquibase/Spring Boot; how mapping works depends on the execution environment.

Precedence order and first-declaration-wins rules can differ depending on how parameters are passed and the Liquibase version. **An operational rule should select one authoritative source per property**, rather than intentionally declaring the same name in multiple places and relying on override order. To know which value is actually used, inspect the generated SQL on the exact toolset in use.

### 3.3. Properties are not SQL variables or JDBC parameters

Three easily confused concepts:

| Mechanism | Example | Timing/meaning |
|---|---|---|
| Liquibase changelog substitution | ${appSchema} | Liquibase substitutes values when processing the changelog or related SQL |
| JDBC bind parameter | Question mark **?** in PreparedStatement | Driver/database binds data values for an already-formed SQL statement |
| Environment/application variable | APP_SCHEMA, DB_PASSWORD | Operating system or framework supplies configuration to the process |

Liquibase substitution **is not equivalent to PreparedStatement**. It does not automatically guarantee escaping of special characters, does not enforce data types like JDBC binding, does not prevent SQL injection when input values are controlled by untrusted sources, and does not automatically quote SQL identifiers.

Use Liquibase properties for stable configuration elements such as vetted schema names. For data received from users at runtime, use PreparedStatement or the application's data-access API rather than feeding that data into migration SQL.

## 4. Classifying values before allowing substitution

Not every value should be placed in a placeholder.

| Value category | Example | How to control |
|---|---|---|
| Schema identifier | dev_app, app | Select from an allowlist; verify syntax and target database |
| Table/column name | app_setting, setting_value | Prefer fixed names in the changelog; if parameterization is genuinely needed, enforce a strict allowlist |
| Seed data config values | DEMO-001, demo.enabled | Use controlled value sets, unique constraints, and structured change types |
| SQL values with quotes | O'Brien, strings with special characters | Do not concatenate directly into SQL strings; verify escaping and value types |
| Numbers, dates, booleans | 12, 2026-01-01, true | Use typed attributes when supported by the change type |
| Passwords, tokens, API keys | Connection secrets | Never place in changelogs, migration SQL, update-sql, or logs |
| Entire SQL expressions | WHERE ..., ORDER BY ..., function names | Do not let arbitrary sources decide; prefer fixed, reviewable SQL |

**Schema/table names are SQL identifiers.** Standard JDBC binding does not substitute table/column names the way it binds a value in a WHERE clause. If choosing a schema name is allowed, treat that value as a code component: validate it strictly and never accept it directly from requests or untrusted inputs.

An allowlist can be defined at the pipeline layer:

~~~text
environment = dev   => appSchema = dev_app
environment = test  => appSchema = test_app
environment = prod  => appSchema = app
~~~

This mapping table is an **illustrative convention**, not an directly executable configuration file. The pipeline should verify the actual resolved target value rather than trusting job names alone.

## 5. Property substitution in raw SQL

Suppose the app_setting table already exists and you only want to toggle a demo flag in dev. SQL statement with a placeholder:

~~~sql
UPDATE ${appSchema}.app_setting
SET setting_value = 'false'
WHERE setting_key = 'demo.banner.enabled';
~~~

When appSchema is set to dev_app, Liquibase can generate a SQL statement updating **dev_app.app_setting**. Always review post-substitution SQL, as an invalid parameter can cause syntax errors or target the wrong schema.

SQL can be placed inside a YAML changeset:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: dev_app

  - changeSet:
      id: 002-disable-demo-banner
      author: training-team
      contextFilter: "@dev"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: ${appSchema}
            tableName: app_setting
      changes:
        - sql:
            sql: |
              UPDATE ${appSchema}.app_setting
              SET setting_value = 'false'
              WHERE setting_key = 'demo.banner.enabled';
      rollback:
        - sql:
            sql: |
              UPDATE ${appSchema}.app_setting
              SET setting_value = 'true'
              WHERE setting_key = 'demo.banner.enabled';
~~~

This example is **only valid if the pre-migration value was genuinely true**; if the original value was different, a rollback hard-coding true can corrupt data. When writing real migrations, know the prior state or provide an appropriate recovery plan. The example also assumes app_setting has already been created, the schema exists, and this SQL is deployed on a training database.

**contextFilter: "@dev"** requires the dev context to be explicitly specified under Liquibase's context rules. This helps reduce the risk of demo SQL running when no filter is passed, yet it is **not an absolute security barrier**: if a production pipeline accidentally passes the dev context or the JDBC URL points to the wrong database, the SQL can still cause unintended effects. Combine it with target checks and database privileges.

## 6. Never concatenate untrusted values into SQL strings

### 6.1. Quote and SQL injection risks

Consider the unsafe SQL:

~~~sql
INSERT INTO app.demo_customer(customer_code, display_name)
VALUES ('${sampleCode}', '${sampleDisplayName}');
~~~

If sampleDisplayName contains a single quote, such as **O'Brien**, post-substitution syntax can break. If the value originates from an untrusted source, it can even inject unwanted SQL expressions. Liquibase does not automatically turn this substitution into a safely bound query.

Do not build a custom escaping mechanism with a few manual string replacements, especially when SQL targets multiple DBMSs. Safer rules are:

1. Accept only validated values with type/length bounds.
2. Prefer **structured change types** for INSERT/UPDATE/DELETE.
3. Avoid placing entire SQL expressions into properties.
4. Use explicit SQL reviewed alongside the changelog when DBMS-specific syntax is needed.
5. Inspect the final SQL before execution; test behavior on a test database.

### 6.2. Use structured change types for seed data

Liquibase provides change types such as **insert**, **update**, and **delete**, allowing tables and columns to be declared in YAML structure rather than concatenating INSERT strings manually. Example:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: dev_app

  - property:
      name: demoDisplayName
      value: "Sample Customer"

  - changeSet:
      id: seed-demo-customer-001
      author: training-team
      contextFilter: "@dev"
      changes:
        - insert:
            schemaName: ${appSchema}
            tableName: demo_customer
            columns:
              - column:
                  name: customer_code
                  value: DEMO-001
              - column:
                  name: display_name
                  value: "${demoDisplayName}"
      rollback:
        - delete:
            schemaName: ${appSchema}
            tableName: demo_customer
            where: "customer_code = 'DEMO-001'"
~~~

Assume table **demo_customer** already exists, column customer_code has a unique constraint, and no DEMO-001 record exists yet. Property demoDisplayName is a **team-controlled value**, not taken from user requests. Declaring data by column gives Liquibase a better basis to generate properly typed SQL than manually concatenating raw SQL strings, though it does not exempt substituted values from validation.

**Rollback delete** is only safe if row DEMO-001 was created by this exact changeset and has not been repurposed as other business data. Deleting every record sharing a code without confirming provenance can cause data loss. For seed data, choose distinct keys and verify before inserting.

## 7. Designing verifiable seed data

Seed data is typically used to help developers and test suites reproduce scenarios. It differs from **mandatory business reference data** such as order status codes or currency catalogs.

| Data category | Example | Recommended migration policy |
|---|---|---|
| Mandatory reference data | Statuses ACTIVE, INACTIVE | Shared changeset, run in environments requiring that data |
| Demo data | Customer DEMO-001 | Create only in dev or explicitly permitted environments |
| Integration test fixtures | Orders used to test a flow | Can be loaded by test tooling and reset |
| Production business data | Customers, real transactions | Transformed via verified migrations; never replaced by demo seeds |

Common problems when seed data is created without proper control:

- Repeated inserts causing duplicate key errors or garbage records.
- Wrong context configuration letting seeds appear in production.
- Changing a property gives the changeset new data while history already records it as executed.
- Rollback deletes records modified by the application or testers.
- Copying production data to dev without anonymization.
- Tests depending on an undocumented execution order of seed data.

A good seed dataset should have clear identifying codes, fixed value sets, integrity constraints, repeatability, deletion policies, and explicit environment conditions.

## 8. Using preconditions to detect existing data

If the migration must halt when code DEMO-001 already exists, add preconditions to the seed changeset:

~~~yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: ${appSchema}
      tableName: demo_customer
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM ${appSchema}.demo_customer
        WHERE customer_code = 'DEMO-001'
~~~

This is **a configuration snippet placed inside a changeset**, not a standalone changelog. It illustrates checking table existence and the row count for a specific code using a read-only query before INSERT. In practice, attach this block to the corresponding seed changeset, verify the SQL, and use the right schema.

With **onFail: HALT**, if the record already exists, Liquibase halts and does not mark the changeset as successfully executed. Other choices such as MARK_RAN or CONTINUE may help in specifically designed workflows, but should not be used to hide mismatched data states or skip anomalies in production.

Preconditions are not an absolute race-condition lock: between the check and the INSERT, another process could still insert data without synchronization or database constraints. **Unique/primary keys** and controlled migration execution remain essential.

## 9. Idempotency and limits of changeset mechanics

A standard changeset is marked as executed by Liquibase in **DATABASECHANGELOG**. On subsequent updates against the same database, Liquibase typically skips changesets already recorded, unless special attributes request re-execution.

This prevents re-running seed INSERTs in normal workflows, **but it does not mean the SQL statement itself is idempotent**. If an operator deletes a history row, alters changeset identity, runs an external script, or the data already exists from another source, the INSERT can still fail or insert duplicates.

Idempotency is the property that performing the same operation multiple times brings the system to the desired state without invalid side effects. Depending on the DBMS and requirements, there are several ways to achieve it:

- Unique keys and preconditions to halt when data violates expectations.
- DBMS-appropriate upsert statements with explicit update logic.
- Clearing/reloading data in an isolated test database when designing fixtures.
- Reference data migrations with stable keys and reviewed update rules.

For example, PostgreSQL has **INSERT ... ON CONFLICT**; MySQL handles it differently. When using DBMS-specific SQL, test on the exact DBMS and avoid assuming one statement runs identically everywhere.

**Do not enable runAlways or runOnChange on seed data just to "auto-update sample values."** These attributes can cause DML to re-execute unnecessarily, overwrite changes, or create duplicate rows. When seed data logic changes significantly, create a new changeset or manage fixtures separately for test environments.

## 10. Combining contexts and labels to restrict scope

Liquibase supports **contexts** and **labels** to select changesets matching a given run.

**Contexts** typically distinguish environments or execution purposes, such as dev, test, and production. **Labels** typically group business areas or change groups, such as demo-data or reporting. Both mechanisms can be combined, provided a consistent convention is followed.

Example seed data with a mandatory context and a label:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: seed-demo-setting
      author: training-team
      contextFilter: "@dev"
      labels: demo-data
      changes:
        - insert:
            tableName: app_setting
            columns:
              - column:
                  name: setting_key
                  value: demo.banner.enabled
              - column:
                  name: setting_value
                  value: "true"
~~~

This is an illustrative snippet assuming table app_setting already exists in the correct default schema. To use it in a real project, add preconditions, rollback, and explicit schema selection.

**Important note on context:** do not assume a changeset with a context is automatically excluded when no context filter is supplied. The **@dev** syntax requires dev to be specified explicitly, reducing one class of errors. However, if the production pipeline itself accidentally passes dev, Liquibase cannot know that was unintended. Always verify the target database and separate privileges.

**Note on labels:** attaching a label does not automatically shield a changeset from every update command; behavior depends on the label filter supplied. Do not rely on labels as the sole protection for seed data.

When a changeset provides **core schema** needed by the application in every environment, make sure it cannot be accidentally excluded by filters meant for seed/demo changes.

## 11. Controlling property lifecycles across environments

A property used for a schema name can differ across dev/test/prod. That is reasonable when each environment has its own database or isolated schema. However, keep the value stable **throughout each database's migration lifecycle**, unless the team intentionally executes a schema-migration plan.

Example:

~~~text
DEV  -> database devdb,  appSchema = dev_app
TEST -> database testdb, appSchema = test_app
PROD -> database proddb, appSchema = app
~~~

These are example values. For each environment, Liquibase reads its own DATABASECHANGELOG table and records checksums of applied changesets. If appSchema changes between two update runs on **the same database**, do not assume Liquibase will automatically move tables or re-run all changesets in the new schema.

Depending on substitution mechanics and Liquibase version, changing a property can affect the SQL hashed for checksums or changeset matching. Even without a checksum error, "already ran" history on the old schema still does not reflect the new schema. Therefore:

1. Determine target schemas and databases upfront.
2. Set properties from a trusted configuration source.
3. Verify resolved values before the update command.
4. Never silently rename historical schemas via properties.
5. When performing an actual schema move, use dedicated migrations and a data plan.

Even a single mapping error like **prod → dev_app** can cause a migration to run against an unintended schema despite a properly reviewed changelog file.

## 12. Managing properties in Spring Boot

In a Spring Boot application integrated with Liquibase, changelog parameters can be mapped via **spring.liquibase.parameters**. Conceptual example:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    parameters:
      appSchema: "${APP_SCHEMA}"
~~~

In this example, there are **two distinct substitution layers**:

1. Spring Boot reads **APP_SCHEMA** from application configuration or environment variables and resolves the **${APP_SCHEMA}** placeholder.
2. The Liquibase layer receives changelog parameter **appSchema** and uses it to resolve **${appSchema}** inside the changelog.

The two names **APP_SCHEMA** and **appSchema** can differ. Casing, mapping rules, and precedence must be verified on your actual Spring Boot version. Avoid defining a conflicting appSchema value inside the changelog when the application is already the primary configuration source.

If APP_SCHEMA is not provided, the application should **fail early** rather than silently defaulting to a dangerous schema. In production, avoid falling back to a dev or public value if doing so could point migrations at the wrong target.

Spring Boot profiles can also control whether Liquibase runs or which contexts apply, for example:

~~~yaml
# application-dev.yaml
spring:
  liquibase:
    contexts: dev
~~~

If a CI/CD pipeline is responsible for running production migrations, consider disabling Liquibase on production application startup:

~~~yaml
# application-prod.yaml
spring:
  liquibase:
    enabled: false
~~~

These YAML snippets belong to **two different profile files** in an illustrative project. The profile must actually be activated. The DATABASECHANGELOGLOCK table coordinates concurrent runs, but it does not replace deciding who owns migrations in a release.

## 13. Configuring Liquibase CLI and CI/CD

With Liquibase CLI, the changelog path and JDBC URL can be supplied in release configuration. Changelog parameters are passed via mechanisms supported by your CLI version; exact syntax can differ across versions, so verify against CLI documentation for the same version and inspect generated SQL rather than guessing precedence order.

A CI/CD workflow can use a controlled configuration matrix:

| Job | Target database | appSchema | Context used for seed |
|---|---|---|---|
| migration-dev | devdb | dev_app | dev |
| migration-test | testdb | test_app | test, only when needed |
| migration-prod | proddb | app | prod; never supply dev |

In the pipeline, restrict appSchema to an allowed value set and verify resolved database, schema, and account names. **Job names alone do not prove the connection points to the right environment**: a wrong environment variable or wrong secret can still point the migration elsewhere.

Typical verification steps include:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

Across different Liquibase versions, the SQL preview command may be spelled update-sql or updateSQL. Use the exact syntax for your installed version. Before running, ensure required changelog parameters are supplied via the integration configuration.

**validate** catches certain changelog errors; **status** helps inspect history/pending changesets; **update-sql** lets you review expected SQL after property resolution. None of these three commands replaces testing on representative data or verifying production privileges/schemas.

When ready to execute, run **update** only after passing appropriate checks and approvals. For demo seeds, use a separate step or an explicitly selected context with target verification.

## 14. How to verify post-substitution SQL

Do not only ask "does the property exist?"; verify that the **final** SQL statement is genuinely correct.

Suppose the changelog contains:

~~~sql
UPDATE ${appSchema}.app_setting
SET setting_value = 'true'
WHERE setting_key = 'demo.banner.enabled';
~~~

In dev, the reviewer expects:

~~~sql
UPDATE dev_app.app_setting
SET setting_value = 'true'
WHERE setting_key = 'demo.banner.enabled';
~~~

In production, if this is a demo changeset, the expected result is usually that **the changeset is not selected to run**. If for any reason the demo SQL still appears in the output planned for production, the pipeline must halt and investigate context, properties, schema, and configuration order.

Checks that can be automated in the pipeline:

1. Required properties are non-empty and belong to the allowlist.
2. Post-substitution SQL contains no unresolved placeholders.
3. Database/schema names in SQL belong to the permitted list for the environment.
4. No demo statements appear in the production job.
5. DELETE/UPDATE statements have clearly reviewed WHERE clauses.
6. Sensitive data does not appear in expected SQL files or logs.
7. The migration has been test-run on the corresponding DBMS and version.

**Warning about unresolved placeholders:** depending on version and usage location, Liquibase may throw an error, leave the unreplaced expression intact, or cause a SQL error at execution time. Do not rely on unverified default behavior. The pipeline should proactively detect and reject unresolved placeholders before update.

## 15. SQL identifiers, casing, and quoting

Schema and table names can be sensitive to each engine's identifier rules. For example, PostgreSQL folds unquoted identifiers to lowercase. If appSchema contains uppercase letters, spaces, or special characters, directly concatenated SQL may point to the wrong schema or become invalid.

Wrapping parameter values in double quotes must not be viewed as SQL injection protection. Double quotes are DBMS-specific SQL syntax with their own escaping rules. Rather than allowing arbitrary schema names, a project should choose simple technical names (e.g., lowercase letters and underscores) paired with a clear allowlist.

If an organization requires special schema names, use the change type's schemaName attribute, inspect generated SQL on the target DBMS, and restrict values to trusted configuration sources.

## 16. Checksums and changing properties after deployment

Liquibase stores information about executed changesets in **DATABASECHANGELOG**, including checksums. A property's value can affect the SQL or objects a changeset touches; how checksum verification behaves with substituted values depends on the change type and Liquibase version.

A key design rule is **do not use property changes as an implicit way to force old changesets to re-run**. For instance, changing demoDisplayName from "Sample Customer" to "Test Customer" in configuration will not necessarily update the DEMO-001 record already seeded earlier.

If previously deployed reference data must be updated, create a **new changeset** describing the transition from old state to new state with an appropriate rollback plan. Never arbitrarily edit historical changesets or invoke clear-checksums to mask changes.

Similarly, **runOnChange** is primarily suited for replaceable definitions such as views/functions, not as the default way to update seed data. Re-running DML can lose data or create duplicate rows. If runOnChange is used for any data, prove safety under repeated runs and assess impact across every environment.

## 17. Avoiding secrets in substitution mechanisms

Properties in a changelog can appear in generated SQL, debug logs, CI artifacts, or migration review tools. Using them to hold passwords, API keys, or application secrets risks writing sensitive data outside the secret store.

Distinguish:

- **Liquibase connection details**: JDBC URL, username, password supplied by the execution environment; the password is needed by the driver/database for authentication.
- **Changelog parameters**: values shaping the changeset, such as appSchema, object schema names, or reviewed parameters.
- **Seed data**: test or seed values permitted in designated environments.

Do not put passwords into an INSERT changeset just for convenience when initializing demo accounts. If business logic genuinely requires secret data, design provisioning and storage through a dedicated secret management system rather than generating SQL files containing secrets.

When reviewing update-sql, remember that expected SQL may contain data values. Artifact viewing permissions and log retention policies must match the sensitivity of the recorded data.

## 18. Seed data rollback and consistency

For seed data, rollback is not merely writing a DELETE statement. Consider:

- Is the deleted row definitely the row created by this changeset?
- Do foreign keys or other test data depend on that row?
- Has the row been modified by tests or users since being seeded?
- Is part of the data needed to reproduce an issue?
- Is resetting the entire test database via a dedicated mechanism safer than rolling back individual seeds?

Example rollback deleting only code DEMO-001:

~~~yaml
rollback:
  - delete:
      schemaName: ${appSchema}
      tableName: demo_customer
      where: "customer_code = 'DEMO-001'"
~~~

If DEMO-001 has already been used by another task and has dependent relationships, the delete statement can fail due to foreign keys or cause unintended loss. For automated tests, a reliable pattern is creating an isolated test database/schema and loading consistent fixtures before each test suite. In production, real data must never be deleted by rolling back a demo changeset.

## 19. Common errors and fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| SQL still literally contains ${appSchema} | Parameter not supplied or misspelled name | Check configuration sources, spelling, and resolved SQL |
| Changelog succeeds, but table is in another schema | Wrong appSchema or default schema | Verify current database/schema, allowlist, and update-sql output |
| SQL error when value contains quotes | Direct concatenation of values into SQL strings | Use structured change types, controlled data, and escaping tests |
| Demo data appears in production | Wrong context/label filter or wrong target connection | Enforce required contexts, verify database, separate privileges and jobs |
| Seed insert hits duplicate key | Data already exists, history altered, or seed ran from another flow | Use unique keys, preconditions, and pre-INSERT data checks |
| Changed property, but seed row did not update | Changeset already recorded as executed | Create a new changeset or manage fixtures appropriately |
| Rollback deletes unintended data | Broad DELETE condition or non-exclusive seed key | Use distinct identifiers, check provenance and dependencies |
| Validate succeeds, but update fails | Invalid post-substitution SQL or mismatched data state | Inspect update-sql, test on real DBMS, check preconditions |
| Checksum mismatch | Historical changeset edited or parameter substitution affected result | Compare history/commits; avoid modifying deployed changesets |
| Password leaked in logs | Secret placed in property or command line/logs | Move secret to dedicated store; restrict logs and artifact retention |

When errors occur, identify **the value source** and **the generated SQL**. Never directly edit DATABASECHANGELOG or use clear-checksums as a default workaround for configuration errors. History-administration operations should only be performed after thoroughly assessing their impact.

## 20. Verified hands-on workflow

### Step 1. Prepare a safe environment

Create or use a dedicated learning database, such as **labdb**, with schema **dev_app** already present. Use a migration account with minimal sufficient privileges. Never run seed data examples on production.

### Step 2. Create the sample structure

Use a changeset to create table demo_customer with unique key **customer_code** and column **display_name**. Apply only on the learning database, verifying the table is created in the dev_app schema.

### Step 3. Create properties and seed

Declare appSchema = dev_app, demoDisplayName = "Sample Customer"; use an insert changeset with **contextFilter: "@dev"**, explicit id/author, and a rollback deleting only code DEMO-001. You can add sqlCheck to halt if data already exists.

### Step 4. Inspect substitution output

Run validate and update-sql with the dev context. Verify the schema name in SQL is dev_app, no unresolved placeholders remain, and no operations target out-of-scope tables.

### Step 5. Execute and verify

Run update on labdb and query:

~~~sql
SELECT customer_code, display_name
FROM dev_app.demo_customer
WHERE customer_code = 'DEMO-001';
~~~

Expected result: exactly one row with display_name equal to the supplied value. Also check the changeset history row in DATABASECHANGELOG.

### Step 6. Test re-running

Run update a second time with an unchanged changelog. A standard seed changeset should be skipped because it is already recorded in history. No additional DEMO-001 row should be created.

### Step 7. Test failure scenarios

Choose another lab environment or a clean copy to test: missing appSchema, appSchema pointing to the wrong schema, missing dev context, or code DEMO-001 already existing. Observe validate, update-sql, preconditions, and DBMS errors. The goal is to confirm the workflow **halts before affecting wrong data**.

### Step 8. Test conditional rollback

Roll back only after confirming DEMO-001 has no dependent data and verifying it is the sample row created by the changeset. Verify the row is deleted within scope and the history table is updated by Liquibase according to your version's rollback behavior.

## 21. Analysis scenarios

**Scenario A — Changing a property after seeding:** Dev already has DEMO-001 with display_name = "Sample Customer". Someone changes demoDisplayName to "Demo Customer 2026" and runs update. Does the data change automatically?

**Analysis:** Do not expect that. The executed changeset has its own history; changing a property is not a reliable mechanism for updating data. If data needs to change, create a new changeset or manage independent test fixtures. Check checksums and outcomes on your exact Liquibase version.

**Scenario B — Production receives the dev context:** A production pipeline accidentally passes context dev and property appSchema = app. Is a seed with contextFilter "@dev" protected?

**Analysis:** If the dev context is explicitly selected, the changeset can qualify to run. Additional guardrails are required: production accounts must not grant seed job privileges, plus database verification, allowlist checks, and SQL review. Context does not replace access control.

**Scenario C — Using unfamiliar data in SQL:** Property displayName is read from an externally supplied CSV. Values contain quotes and special characters, and the team concatenates them directly into a SQL INSERT.

**Analysis:** This is untrusted input. Never place it in migration SQL via string concatenation. Use a data-import tool with validation, type checking, proper escaping/bound values, output verification, and authorization. Liquibase property substitution is not a safe data-ingestion API.

**Scenario D — Changing schema in the same database:** The changelog already ran in dev_app, and later the team changes appSchema to public and runs update.

**Analysis:** You cannot assume Liquibase automatically moves the table to public. History of applied changesets still exists and may not reflect the new schema state. A dedicated schema-change migration is needed, verifying dependencies and history.

## 22. Pre-deployment checklist

- [ ] Each property has a clear purpose and one trusted configuration source.
- [ ] Dynamic schema/table names are constrained by an allowlist; never sourced from user input.
- [ ] Post-substitution SQL contains no unresolved placeholders.
- [ ] Passwords, tokens, or secret data are never placed in changelogs or update-sql.
- [ ] Seed data has stable codes, unique keys, and explicit environment conditions.
- [ ] Demo context must be selected explicitly; production pipelines lack privileges to run demo seeds.
- [ ] Preconditions and database constraints work together to protect data from duplicates or invalid states.
- [ ] runOnChange/runAlways are not misused to update seed or business data.
- [ ] Expected SQL has been reviewed and tested on the target DBMS and representative data.
- [ ] Rollback affects only the exact objects/rows owned by the changeset.
- [ ] Deployed changelogs and changesets remain immutable; subsequent changes use new changesets.
- [ ] JDBC URL, actual database/schema, and account privileges have been verified before update.

## 23. Conclusion

Property substitution lets Liquibase reuse changelogs across multiple environments, but **${propertyName} is a value-substitution mechanism during changelog processing**, not JDBC's safe data-binding mechanism. The biggest risk is that a single wrong value can directly alter the schema or SQL content targeted by a migration.

For sound control, keep schema names and dynamic values within an **allowlist**, use **structured change types** for seed data, restrict seeds with contexts and privileges, inspect **post-substitution SQL**, keep historical changesets stable, and verify with preconditions, database constraints, and execution checks. Done this way, parameterization serves the core goal of the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module: deploying schema and data predictably, traceably, and verifiably across dev, test, production, as well as in Spring Boot or CI/CD.
