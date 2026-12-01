# Verifying Effective Configuration Before Executing Liquibase

## 1. Why Verify Effective Configuration?

A valid Liquibase changelog can still cause an incident if executed with the wrong configuration. For example, a development team prepares a migration for staging, yet an environment variable in the runner points to production; or the connection hits the right database, yet the default schema belongs to a different tenant. In both cases, the changeset contains zero syntax errors, yet the consequences can be severe.

**Effective configuration** is the set of values that the Liquibase process **actually uses at execution time**, after combining configuration files, command-line arguments, environment variables, Java system properties, default values, and integration mechanisms. The configuration visible in a single file is not necessarily the final configuration.

This lesson belongs to the **Configuration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, where learners master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations and rollbacks; coordinating across multiple environments; and integrating with Spring Boot or CI/CD. The goal here is to confirm **where Liquibase will connect, which changelog it will read, which changesets it will select, and under which privileges it will run** before permitting commands that modify the database.

After this lesson, learners should be able to:

- Distinguish declared values from runtime-resolved values.
- Identify sources that can override configuration when using the Liquibase CLI, Spring Boot, and CI/CD.
- Verify JDBC URL, database/catalog, schema, changelog, context, label, parameters, and migration account.
- Use inspection operations such as <code>validate</code>, <code>status</code>, and <code>update-sql</code> before <code>update</code>.
- Define abort conditions when the configuration or preview SQL differs from the deployment plan.

## 2. How Is Effective Configuration Formed?

Liquibase requires connection details, changelog location, changeset filters, and operational options. These can come from multiple sources:

| Source | Example | Risk to Check |
|---|---|---|
| CLI arguments | URL, username, changelog, context filter passed at invocation | Script passes values differing from the config file |
| Defaults/properties file | File selected via <code>--defaults-file</code> | Wrong environment file used; wrong relative path |
| Environment variables | Liquibase variables or variables mapped into flags by a wrapper | Stale values inherited from shell, build host, or container |
| Java system properties | Properties passed to the JVM | Overrides or supplements values outside the defaults file |
| Spring Boot | <code>spring.liquibase.*</code>, datasource, active profiles | Final Spring-resolved value differs from <code>application.yml</code> |
| Plugin/wrapper | Maven, Gradle, deployment scripts | Plugin has its own config files and precedence rules |
| Secret manager / CI/CD | Credentials and endpoints supplied by the job | Secret provisioned for wrong environment or wrong role |
| Default values | Schema, resource lookup, behavior when no filter is passed | Defaults differ across versions/integration modes |

In common Liquibase CLI versions, command-line arguments can override identically named values from lower-precedence sources. However, **never assume a single universal precedence order across all versions, plugins, and Spring Boot**. Read the help/documentation for the exact tool version packaged by your project and verify the connection target directly.

Example of a scenario requiring vigilance:

| Component | Value |
|---|---|
| Intended defaults file | <code>jdbc:postgresql://staging-db:5432/orders</code> |
| Environment variable held by runner | <code>jdbc:postgresql://prod-db:5432/orders</code> |
| CLI command | No explicit URL passed |
| Risk | If the environment variable beats the defaults file, migration targets production |
| Mandatory evidence | Final value source, actual database/role name, and preview SQL |

Therefore, inspecting a defaults file and seeing the word *staging* is not enough. You must trace the entire path from configuration sources to the actual connection used by the process.

### 2.1. Four Core Questions

1. **Where does it run?** Are hostname, port, database/catalog, business schema, and history-table schema correct?
2. **What does it run?** Do the changelog, include chain, contexts, labels, and changelog parameters select the exact intended changes?
3. **Who runs it?** Does the migration account match the intended role and granted privilege scope?
4. **By which mechanism does it run?** CLI, CI/CD job, or Spring Boot auto-run? Is there any risk of multiple runners executing migrations simultaneously?

If any critical answer remains unverified, do not execute <code>update</code>.

## 3. Values That Must Be Cross-Checked

A reliable preflight compares three layers of information: **expected values**, **values supplied to the process**, and **actual runtime evidence**.

| Group | Field or Setting | Why It Must Be Verified |
|---|---|---|
| Connection target | JDBC URL, host, port, database/catalog | Determines which database is modified |
| Role | Username, authentication method, DDL/DML privileges | Determines allowed operations on objects |
| Business schema | Default schema/catalog, schemas written in SQL | Ensures tables, indexes, and constraints are created in the right place |
| Liquibase schema | Liquibase schema/catalog, history and lock table names | Determines where Liquibase reads/writes history |
| Changelog | Root changelog, search path, includes, logicalFilePath | Determines the changeset set and history identity |
| Changeset filtering | Context filter, label filter | Can under-select or over-select migrations |
| Substitution parameters | Changelog parameters, variables used in SQL | Can alter schema/table names or statement content |
| Runtime | Liquibase version, JDBC driver, DBMS version | Affects syntax, feature support, and defaults |
| Execution timing | Auto-run, dedicated job, multiple instances | Affects startup, locking, and deployment control |

**Default schema** is typically the target schema for business objects when a change omits an explicit schema. **Liquibase schema** is the schema storing history tracking tables like <code>DATABASECHANGELOG</code> and <code>DATABASECHANGELOGLOCK</code> when configured separately. These two schemas can be the same or different.

A single database can host multiple schemas or tenants. Therefore, having the right URL alone does not prove objects will be created or updated in the right place.

## 4. Safe Verification Workflow with the Liquibase CLI

The examples below use PostgreSQL and mock values. Learners must check the CLI syntax for their project's pinned version, as option names or argument ordering can vary across versions.

### 4.1. Identify Execution Context

First, record the Liquibase version, JDBC driver, working directory, defaults file path, changelog artifact, and target environment.

~~~bash
liquibase --version
liquibase --help
~~~

Verify which Liquibase binary the job/runner is actually invoking. Do not assume from a developer workstation installation that CI uses the same version. When using relative paths, know which working directory or resource-lookup mechanism resolves them.

### 4.2. Check Defaults File and Override Sources

Example <code>config/liquibase-staging.properties</code> file:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://staging-db:5432/orders
username=liquibase_runner
defaultSchemaName=app
liquibaseSchemaName=liquibase_meta
~~~

The sample file omits passwords. In real projects, passwords and secrets must be provisioned over secure channels, never committed to the repository or passed directly in commands that may be recorded in shell history.

Check in order:

1. Did the command pass the right <code>--defaults-file</code>? What file does the path resolve to on the CI runner?
2. Does any CLI argument or system property override URL, changelog, username, or schema?
3. Are any Liquibase or wrapper-script environment variables inherited unexpectedly?
4. Do the root changelog and included files exist in the artifact along the expected resource-lookup path?
5. Do the values supplied to the process match the environment manifest?

In many modern Liquibase versions, the CLI supports variables such as <code>LIQUIBASE_COMMAND_URL</code> and <code>LIQUIBASE_COMMAND_CHANGELOG_FILE</code>. Check exact variable names for your version, including build-system variables converted into CLI arguments. Not seeing a variable in a properties file does not mean the process isn't using one.

### 4.3. Validate Changelog

~~~bash
liquibase --defaults-file=./config/liquibase-staging.properties validate
~~~

<code>validate</code> detects definition and structural errors in the changelog within the scope checked by your Liquibase version. Inspect both exit codes and errors/warnings.

**A passing validate check does not prove** that the URL points to the right environment, that the account holds privileges for every DDL statement, that all preconditions will pass, or that data changes are safe at production scale.

### 4.4. Inspect Unapplied Changesets

~~~bash
liquibase --defaults-file=./config/liquibase-staging.properties status --verbose
~~~

<code>status</code> compares the changelog against history on the connected database. Ask:

- Do the count and identifiers of pending changesets match the release?
- Are there any changesets outside the release scope?
- Were any expected changes accidentally excluded by contexts/labels or missing includes?
- Are there signs of changed id, author, or changelog path causing Liquibase to treat old changesets as new?

Status does not fully simulate preconditions and does not guarantee SQL will execute successfully. If the environment has never run Liquibase before, the history table may not exist yet; never manually create or edit history to force a check to pass.

### 4.5. Generate Preview SQL

~~~bash
liquibase --defaults-file=./config/liquibase-staging.properties update-sql
~~~

Some older docs/tools use the name <code>updateSQL</code>; use the form supported by your running version. The goal here is previewing SQL without updating the schema yet.

Review:

- Actual schemas and object names referenced.
- DROP statements, type conversions, NOT NULL changes, added constraints, or bulk row updates.
- Creation order of tables, indexes, foreign keys, and data transformations.
- Locking impact, execution duration, transaction behavior, and DBMS privilege requirements.
- SQL dependent on live data or preconditions that might behave differently at update time.

Preview SQL reflects only the configuration and state at generation time. It is **not a guarantee** that the actual update will succeed or that all changes are reversible. If the changelog, filters, connection, or data change after previewing, re-evaluate before proceeding.

### 4.6. Verify Connection Identity on the Database

For PostgreSQL, open a session using the exact same credentials as the migration job to run a read-only check query:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema()   AS active_schema,
    current_user       AS connected_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port;
~~~

Compare the output against the approved database, schema, and role. The server address field may be NULL for connection types such as Unix sockets; in that case, cross-check using other appropriate evidence. Other DBMSs use their corresponding inspection functions—do not copy PostgreSQL queries blindly.

For multi-schema PostgreSQL setups, check additionally:

~~~sql
SHOW search_path;
SELECT current_schema() AS active_schema;
~~~

Distinguish the connection's active schema from the schema explicitly targeted by Liquibase or the SQL statement itself. Combining identity queries with SQL previews yields a reliable conclusion.

## 5. Do Not Overlook Contexts, Labels, and Changelog Parameters

A changelog may contain shared changesets, test-only changesets, or change groups tied to release intent. Context filters and label filters control that selection; changelog parameters can alter SQL content.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-orders
      author: db-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false

  - changeSet:
      id: 011-demo-orders
      author: db-team
      context: test
      changes:
        - insert:
            tableName: orders
            columns:
              - column:
                  name: id
                  valueNumeric: 1
~~~

Changeset 011 carries the <code>test</code> context. Do not assume that merely having a context attribute prevents a changeset from running in production when **no context filter is passed**; selection behavior must be understood and verified for the exact Liquibase syntax and version in use. For test-only changes, enforce explicit filtering rules and verify which changesets are actually selected.

Cross-check five points:

1. What exact expression is passed for context filter and label filter? Could it be empty due to an unset environment variable?
2. Does the expression use AND, OR, negation, parentheses, or required-context markers as intended?
3. Are the filters used during status and preview identical to the filters used for update?
4. Are any changesets unexpectedly included or omitted?
5. Do resolved changelog parameters alter schemas, table names, query predicates, or data?

Before updating, log the filter expression and list of pending changesets; simply labeling a job "production" does not prove the filters took effect.

## 6. When Liquibase Runs Inside Spring Boot

In a Spring Boot application, Liquibase can be auto-activated when the corresponding dependency is present and the feature is enabled. The final configuration is shaped by **Spring Boot's property resolution mechanism**, including profile configurations, environment variables, startup arguments, and external configuration sources.

Example:

~~~yaml
spring:
  datasource:
    url: ${APP_JDBC_URL}
    username: ${APP_JDBC_USER}
    password: ${APP_JDBC_PASSWORD}

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: liquibase_meta
    contexts: staging
~~~

Spring Boot can let Liquibase share the application's datasource or use a dedicated datasource. Therefore, **never infer the migration URL solely from <code>spring.datasource.url</code>** when the application may also have dedicated Liquibase connection settings, a Liquibase-qualified datasource bean, or a custom bean. Verify the actual connection source Liquibase receives.

| Question | What to Verify |
|---|---|
| Is Liquibase enabled? | Effective <code>spring.liquibase.enabled</code> under the active profile |
| Where is the changelog? | <code>spring.liquibase.change-log</code> and actual resources inside the artifact |
| Which connection is used? | <code>spring.datasource.*</code>, <code>spring.liquibase.*</code>, or custom datasource |
| Which changesets are selected? | Context/label filters and rules inside the changelog |
| Where is history recorded? | Default schema, Liquibase schema, and history table name settings |
| Who triggers migrations? | Each application instance or a dedicated CI/CD job |

Never enable auto-run in production merely to "check configuration," because booting the application could trigger real migrations. Instead, use protected/redacted internal diagnostics to inspect bound properties, artifacts, and connections. If a separate pipeline runs Liquibase, set <code>spring.liquibase.enabled=false</code> in the effective configuration of production instances to prevent an unintended extra execution path.

## 7. Enforcing a Mandatory Preflight Step in CI/CD

Pipelines should separate a **non-mutating verification stage** from the update step and proceed only when evidence matches the release plan.

An illustrative evidence manifest:

~~~yaml
release: orders-service-2026.11
environment: staging
expected:
  host: staging-db
  database: orders
  businessSchema: app
  historySchema: liquibase_meta
  changelog: db/changelog/db.changelog-master.yaml
  contexts: staging
  liquibaseVersion: "<pinned-version>"
checks:
  databaseIdentityMatched: pending
  changelogValidated: pending
  pendingChangesetsReviewed: pending
  updateSqlReviewed: pending
~~~

This is an **evidence-recording template**, not a Liquibase configuration format. Statuses must transition from pending to passed only after actual verification—never pre-fill PASS.

Recommended CI/CD sequence:

1. Pin commit, artifact digest, changelog, and Liquibase/driver versions.
2. Load environment-specific secrets via a managed mechanism; never print full environment variables or tokens to logs.
3. Inspect CLI flags, defaults file, environment variables, and override sources.
4. Cross-check database identity, schemas, role, and migration privileges.
5. Validate the changelog, inspect status and SQL preview; review high-risk changes.
6. Compare findings against the manifest. If URL, schema, filters, or changesets differ from expectations, **halt the job**.
7. Only after release gates pass, run update using **the exact same verified artifact and configuration**.
8. Re-verify DATABASECHANGELOG history, deployment logs, and application health.

Avoid scenarios where preview uses staging environment variables while update uses production, or where code/changelogs are rebuilt between the two steps. If any critical value changes after preflight, re-verify all results that depend on it.

### 7.1. Privileges and Secret Protection

The migration account usually requires higher schema-modification privileges than the application's runtime account. Verify the exact role, the schemas granted to that role, and how credentials are provisioned. It is best to restrict privileges to what is needed rather than using a database superuser account for routine operations.

Never store passwords, tokens, or URLs containing credentials inside changelogs, preflight reports, or CI logs. When printing target info for review, log only non-sensitive host, database, schema, and username/role details; always mask secret portions. Verify the source supplying the password without echoing secrets to the screen just to prove a variable exists.

## 8. Practical Scenario: Right Database, Wrong Schema

Suppose the PostgreSQL database <code>orders</code> contains two schemas:

- <code>app</code>: customer-facing business schema.
- <code>app_test</code>: testing-only schema.

The migration requirement is to add an index on <code>app.orders</code>. The pipeline connects to the right database <code>orders</code>, yet the connection has a <code>search_path</code> prioritizing <code>app_test</code> and the index-creation changeset omits an explicit schema.

If preflight checks only the URL, it may report success even though the SQL touches the wrong table or fails. Required steps:

1. Identify <code>defaultSchemaName</code>, <code>liquibaseSchemaName</code>, and explicit schemas declared in the changelog.
2. Query <code>current_schema()</code> and <code>search_path</code> using the exact migration connection.
3. Generate the SQL preview and confirm the target object resides in the <code>app</code> schema.
4. Confirm where DATABASECHANGELOG is stored also matches the expected metadata schema.
5. Run update only once both business target and Liquibase history location are confirmed.

The takeaway is that **verifying the database is not enough to verify the target object**. One database can hold identically named objects across different schemas.

## 9. Practical Scenario: Wrong Context in Production

A changelog contains three changesets:

| Changeset | Purpose | Intended Scope |
|---|---|---|
| 020 | Create product category table | All environments |
| 021 | Load standard catalog reference data | All environments |
| 022 | Load large volume of mock records | Testing only |

In staging, the job may select all three changesets. In production, the release is permitted to run only 020 and 021. If the production job's context filter variable happens to be empty, never assume 022 will be skipped automatically.

Preflight must check the effective context/label expression, pending changeset list, and SQL preview. If INSERT statements for mock data appear in the production preview, halt the release, fix the configuration source or selection logic, and re-run verification. Never edit DATABASECHANGELOG manually to make verification look clean.

## 10. Distinguishing Different Types of Checks

| Check | What It Proves | What It Does Not Guarantee |
|---|---|---|
| Reading defaults file | Values declared in the file | Final values after overrides |
| Inspecting CLI/environment variables | Process inputs | Actual database identity before connecting |
| Querying the database | Database, schema, and role on the active session | That every changeset will succeed |
| <code>validate</code> | Changelog structure is valid within the tool's check scope | Safe DDL, sufficient privileges, or zero data impact |
| <code>status --verbose</code> | Unrecorded changesets for current connection/changelog | Runtime SQL execution and precondition outcomes |
| <code>update-sql</code> | Preview SQL at generation time | Runtime duration, locking, rollback viability, or live data state |
| Testing on a test database | Migration applies on the tested dataset and DBMS | All production conditions |
| Post-update verification | Deployment history and resulting state | Data recoverability without a backup plan |

No single command replaces the full preflight. A "validate passed" badge is one piece of evidence, not complete approval.

## 11. Common Errors

| Symptom | Possible Cause | Required Check |
|---|---|---|
| Migration runs against another database | URL overridden by env/CLI | Identify winning source and check live connection |
| Objects created in wrong schema | Incorrect default schema, search path, or explicit SQL | Compare effective schema and SQL preview |
| Many changesets unexpectedly treated as new | History table in another schema or changelog path changed | Inspect DATABASECHANGELOG and id/author/path identity |
| Expected changeset missing | Missing include, filtered out by context/label, wrong parameter | Inspect artifact, filters, and status |
| Test data appears in production preview | Context/label empty or wrong | Review filter expression and SQL preview |
| Checksum mismatch | Deployed changeset edited or content resolution changed | Compare changelog against released version; do not clear checksums rashly |
| Changelog/driver not found | Wrong working directory, classpath/search path, or missing dependency | Check artifact and runtime paths |
| Insufficient DDL privileges | Role lacks privileges on target schema | Verify exact account and required grants |
| DATABASECHANGELOGLOCK busy | Another job running or process crashed mid-run | Check running processes, logs, and lock state before acting |
| App startup runs unintended migrations | Spring Boot auto-run still enabled | Check effective properties and CI/CD workflow |
| Preview differs from actual SQL executed | Artifact, filter, config, or DB state changed | Verify artifact digest and preflight manifest |
| Secret printed to logs | Dumping full env or passing password on CLI | Redact/scrub logs and fix credential provisioning |

## 12. Preflight Record and Pre-Deployment Abort Conditions

A minimal preflight record should capture:

| Item | Evidence to Retain |
|---|---|
| Release / artifact digest | Exact identifier of the changelog to be executed |
| Environment, pipeline, owner | Which job is authorized to run against which environment |
| Liquibase, driver, DBMS versions | Exact versions used during verification |
| Connection | Host/port, database/catalog, role, business schema |
| Liquibase history | Schema holding DATABASECHANGELOG and DATABASECHANGELOGLOCK |
| Changelog | Effective path inside the artifact |
| Filters and parameters | Resolved context/label filters and changelog parameters, without secrets |
| Checks | Validate; pending changeset list; SQL preview review |
| Risks | Destructive DDL, locks, runtime duration, required backup/rollback |
| Decision | APPROVE or STOP, justification, and confirmation timestamp |

**You must stop before <code>update</code>** if database/schema/role has not been verified, the changelog or artifact differs from the reviewed version, an unexplained override source exists, filters select wrong changesets, validate fails, preview SQL contains out-of-scope operations, or update settings changed since preflight.

When discrepancies appear, fix the configuration source or deployment plan and re-run the relevant checks. Avoid editing Liquibase history, clearing checksums, or disabling preconditions merely to turn a check status to "success."

## 13. Key Takeaways

Verifying effective configuration means confirming **what Liquibase will actually do to the target database**, not merely glancing at a properties file. Cross-check every source capable of overriding values, verify connection identity, distinguish business schemas from history schemas, verify the changelog and changeset filters, and keep the artifact and configuration identical from preview through update.

A reliable sequence is: **inspect configuration sources → verify connection and privileges → validate → status → review update-sql → approve → update → verify history**. This workflow keeps migrations verifiable, traceable, and consistently governed across local, test, staging, production, and Spring Boot or CI/CD integrations.
