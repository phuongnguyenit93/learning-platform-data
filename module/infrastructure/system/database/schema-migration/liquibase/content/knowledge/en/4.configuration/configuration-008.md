# Separating Development, Testing, and Production Configurations

## 1. Why Separate Configurations by Environment?

Across the software lifecycle, the exact same set of schema changes is applied multiple times: on a developer's workstation, on an integration testing database, and finally on the production database. The goal of these runs is the same—bringing schemas and reference data to the desired state—but **the connection target, account, permissions, existing data, and level of control** are different.

Liquibase describes changes via **changelogs** and **changesets**, compares them against history in the **DATABASECHANGELOG** table, checks assumptions via **preconditions**, and detects modified historical changesets via **checksums**. To use those mechanisms safely, teams need a consistent configuration strategy across environments.

This lesson belongs to the **Configuration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The learning objective of the module is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations and rollbacks; coordinating across multiple environments; and integrating with Spring Boot or CI/CD. This lesson focuses on the question: **how do you maintain one shared migration history design while configuring Liquibase differently for development, testing, and production?**

After this lesson, you should know how to:

1. Classify which settings should be shared and which must be separated by environment.
2. Configure the Liquibase CLI to connect to the right database without placing passwords in source code.
3. Use contexts, labels, and properties properly while understanding their protective limits.
4. Structure Spring Boot and CI/CD configurations so a single process owns migrations.
5. Establish pre-run verification steps and post-deployment confirmation criteria.
6. Detect errors such as targeting the wrong environment, wrong schema, missing permissions, or diverging migration histories.

## 2. Distinguishing Common Environments

| Criterion | Development (dev) | Testing (test) | Production (prod) |
|---|---|---|---|
| Purpose | Rapid development and change iteration | Verify schema, data, and application compatibility | Serve real users and real data |
| Data | Synthetic or sample data | Reproducible test data; may use anonymized datasets | Real business data requiring protection |
| Migration | May run repeatedly during development | Runs automatically with clear test results | Runs under a controlled release process |
| Account | Restricted to dev database/schema | Restricted to test database/schema | Dedicated migration account with least-privilege permissions |
| Rollback | Practiced on synthetic data | Tests rollback or recovery plans | Evaluates data loss, backups, and incident plans |
| Auth & secrets | Local secrets excluded from Git | Secrets provisioned by runner/CI | Secrets provisioned by a secret manager with access controls |
| Monitoring | Development logs | Test run logs and test evidence | Deployment logs, release version, approvers, and alerts |

An organization may add **staging** or **pre-production**, often attempting to mirror production for deployment rehearsals. Never treat staging as production merely because it holds similar data; access permissions and connection targets must still remain distinct.

**Design principle:** use the same reviewed changesets across the dev → test → production chain, while supplying each environment's operational configuration at runtime. Promoting across environments should never require editing changesets already applied in an earlier environment.

## 3. Clearly Separating Shared vs. Environment-Specific Settings

A Liquibase deployment involves distinct groups of configuration:

| Information Group | Shared or Separated? | Example |
|---|---|---|
| Root changelog and mandatory changesets | **Shared** by source version | db/changelog/db.changelog-master.yaml |
| Liquibase, Java, and JDBC driver versions | **Pinned to the tested toolchain** | Versions baked into the CI image |
| JDBC URL | **Separated** | shop_dev, shop_test, shop_prod on different servers |
| Username, password, certificates | **Separated**; provisioned via secrets | Accounts lb_dev, lb_test, lb_prod |
| Default schema or history schema | By convention; may **vary by environment** | public or app_schema |
| Context filter | **Explicitly selected at runtime** | dev, test, prod |
| Label filter | Per deployment policy | release, sample data, or optional changeset groups |
| Logging, alerts, timeouts, parallelism | **Varies by environment** | Stricter controls in production |
| Approval gates and backups | **Based on risk** | Production requires pre-checks and a recovery plan |

For instance, adding the column orders.note is a business schema change and should appear in the same changelog across every environment requiring that column. Conversely, creating a dummy customer for demos makes sense only in dev; the team must explicitly decide where such sample-data changesets run.

Do not handle environment differences by maintaining three separate copies of development, testing, and production changelogs and editing each file manually. Over time, changeset sequences drift apart and it becomes difficult to tell which environment ran which version.

## 4. Recommended Configuration Architecture

A project can be structured as follows (this is an **example layout**, not a requirement to create separate files for this lesson):

~~~text
project/
├── db/
│   └── changelog/
│       ├── db.changelog-master.yaml
│       └── changes/
│           ├── 001-create-orders.yaml
│           ├── 002-add-order-note.yaml
│           └── 003-insert-reference-status.yaml
├── config/
│   └── liquibase.properties
└── src/
    └── main/
        └── resources/
            ├── application.yaml
            ├── application-dev.yaml
            ├── application-test.yaml
            └── application-prod.yaml
~~~

The changelog is a **versioned asset**: every environment runs the same Git revision or the same tested artifact. A shared properties file can declare only non-sensitive values that do not change across environments.

Example contents of config/liquibase.properties:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
logLevel=info
~~~

The URL, username, and password are supplied by the execution environment, such as environment variables on the Liquibase process or CI/CD secrets. As a result, the same logical command can run across dev, test, and prod without editing changelog content or committing passwords.

**Scope note:** some CLI options and property names change across Liquibase versions. When standardizing a project, pin the CLI version and verify naming, properties file precedence, environment variables, and command-line handling on that exact version. Do not rely on implicit assumptions about how the tool merges multiple configuration sources.

## 5. Configuring the Liquibase CLI per Environment

### 5.1. Environment Variable Pattern

With a compatible Liquibase CLI, connection-related command environment variables typically include:

- **LIQUIBASE_COMMAND_URL**: JDBC URL of the target database.
- **LIQUIBASE_COMMAND_USERNAME**: database user.
- **LIQUIBASE_COMMAND_PASSWORD**: database password, obtained from a secret manager or secret-provisioning system.
- Other options such as driver, classpath, or schema as required by the project.

Example configuration in a **PowerShell session dedicated to dev**:

~~~powershell
$env:LIQUIBASE_COMMAND_URL = "jdbc:postgresql://localhost:5432/shop_dev"
$env:LIQUIBASE_COMMAND_USERNAME = "lb_dev"

# Password is provisioned securely by the environment or secret manager.
# Never print or hardcode real passwords into source code or logs.

liquibase --defaults-file=config/liquibase.properties validate
liquibase --defaults-file=config/liquibase.properties status --verbose
~~~

The two commands above only succeed if PostgreSQL is running, a compatible JDBC driver is loaded by Liquibase, and the account has the required permissions. If your CLI distribution does not bundle the corresponding driver, add the JDBC JAR to the classpath according to your distribution.

**Important:** environment variables live within the scope of a process or terminal session. Do not put variables holding passwords into shell profiles synced to Git, print secrets to the console, or expose them to untrusted runners.

### 5.2. Changing Connection Targets While Keeping the Changelog Unchanged

When moving to test, the pipeline swaps the connection variables for the test database, for example:

~~~text
LIQUIBASE_COMMAND_URL=jdbc:postgresql://test-db.internal:5432/shop_test
LIQUIBASE_COMMAND_USERNAME=lb_test
LIQUIBASE_COMMAND_PASSWORD=<value provisioned separately by the test secret store>
~~~

When moving to production, the pipeline supplies corresponding details from production secrets:

~~~text
LIQUIBASE_COMMAND_URL=jdbc:postgresql://prod-db.internal:5432/shop_prod
LIQUIBASE_COMMAND_USERNAME=lb_prod
LIQUIBASE_COMMAND_PASSWORD=<value provisioned separately by the production secret store>
~~~

Hostnames and bracketed placeholders are illustrative, not real systems; never write real secret values into source files. Someone authorized to run the test pipeline should not automatically have access to production secrets.

The key principle is that **the artifact and changelog stay unchanged**, while target connection details are supplied per execution environment. Seeing a pipeline job labeled "deploy test" is not enough to prove the connection is safe: confirm the JDBC URL, account, and active database.

### 5.3. When Can Separate Configuration Files Be Used?

When you want non-sensitive differences to be explicit, you can keep dedicated files for dev/test/prod, each declaring a URL or default schema while **containing no passwords**. This fits when policy allows committing internal database names and hostnames; for systems requiring topology concealment, even URLs should be provisioned via secrets or runtime configuration.

A configuration should have only **one final authoritative source** for each property; if a URL exists in both a file and an environment variable, operators must know exactly which source wins in the CLI version in use. Precedence mistakes are a common reason behind "right job name, wrong database" deployments.

### 5.4. Pre-Update Verification

You can verify in the following order:

~~~powershell
# Step 1: check config/changelog within the scope Liquibase supports
liquibase --defaults-file=config/liquibase.properties validate

# Step 2: inspect unapplied changesets on the target database
liquibase --defaults-file=config/liquibase.properties status --verbose

# Step 3: inspect preview SQL before execution
liquibase --defaults-file=config/liquibase.properties update-sql
~~~

The **update-sql** command generates SQL for review but does not replace testing against representative data. In documentation and examples across versions, the command name may appear as updateSQL; teams must standardize on the CLI syntax of their pinned version.

Before releasing to production, the workflow should additionally verify the connected database identity, target schema, and migration account privileges. Those checks can be performed via DB administration tools or an independent verification job without modifying any schema objects.

## 6. Shared Changelog and Per-Database History

Suppose the root changelog has three mandatory changesets:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/001-create-orders.yaml
  - include:
      file: db/changelog/changes/002-add-order-note.yaml
  - include:
      file: db/changelog/changes/003-insert-reference-status.yaml
~~~

During deployment:

- In dev, all three changesets may already be applied.
- In test, perhaps only the first two changesets have been applied.
- In production, the new updates may not yet be applied.

Each database maintains its own **DATABASECHANGELOG** table to record processed changesets, along with details such as id, author, changelog path, execution timestamp, and checksum. Liquibase compares the changelog against the history table **of the exact database it is connected to**, allowing the same artifact to advance each environment to its appropriate state.

**DATABASECHANGELOGLOCK** coordinates updates on the same database. Locking reduces conflicts when multiple Liquibase processes run concurrently, though it does not replace an accountable release process.

Do not:

- Copy the DATABASECHANGELOG table from dev to production to "mark things faster."
- Delete history in production merely because a changeset failed a checksum check.
- Edit the content of a changeset already deployed in dev/test and reuse the same id in production.
- Manually alter the production schema without reflecting that change through the controlled migration workflow.

If adjustments are needed after a changeset has already run, create a new changeset and verify it across environments before release. This preserves reproducible history and avoids checksum mismatches.

## 7. Contexts: Selecting Changesets by Execution Context

**Contexts** let you attach execution conditions to changesets. For example, demo data should exist only in dev; data supporting a specific test suite should run only in test environments.

Example using modern Liquibase contextFilter syntax, assuming the demo_customer table was created by an earlier changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: seed-demo-customer-001
      author: training-team
      contextFilter: "@dev"
      changes:
        - insert:
            tableName: demo_customer
            columns:
              - column:
                  name: customer_code
                  value: DEMO-001
              - column:
                  name: display_name
                  value: Sample Customer
      rollback:
        - delete:
            tableName: demo_customer
            where: "customer_code = 'DEMO-001'"
~~~

The **@dev** syntax requires the matching context to be explicitly specified at runtime; this reduces the risk of sample data executing when a pipeline forgets to pass a filter. Exact attribute names and syntax must be verified against the Liquibase version in use; older examples use context instead of contextFilter.

Example running in dev:

~~~powershell
liquibase --defaults-file=config/liquibase.properties --context-filter=dev status --verbose
liquibase --defaults-file=config/liquibase.properties --context-filter=dev update-sql
~~~

When using contextFilter, distinguish two categories of changesets:

1. **Mandatory business migrations**, such as creating the orders table: normally required in all environments and should not be excluded by a misconfigured filter.
2. **Optional migrations or sample data**, such as demo records: can be tagged with a context requiring explicit selection.

**A critical misconception:** not every changeset with a context is automatically skipped when an update command omits a context argument. Under Liquibase's behavior, when no context filter is specified, many changesets declaring a context may still be eligible to run; the @ prefix specifically requires an explicit context. Therefore, never treat context naming as the sole safeguard for production. Database privilege design, target verification, and controlled pipelines remain mandatory.

## 8. Labels: Selecting Changes by Release Intent

**Labels** are metadata attached to changesets to help select a group of changes via a **label filter** when running Liquibase. Labels are useful when a team wants to manage optional changesets, an experimental stream, or a release wave with clear conventions.

Example of a labeled changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-optional-report-view
      author: reporting-team
      labels: reporting
      changes:
        - createView:
            viewName: order_summary_view
            replaceIfExists: true
            selectQuery: SELECT status, COUNT(*) AS total FROM orders GROUP BY status
~~~

Command using a label filter (if supported by your Liquibase version):

~~~powershell
liquibase --defaults-file=config/liquibase.properties --label-filter=reporting status --verbose
~~~

**Do not use labels as a substitute for version control.** Labels do not turn changesets into independent source branches and do not guarantee every environment automatically runs all mandatory changes. When no label filter is passed, labeled changesets may still execute depending on filter rules; configure and test actual behavior.

For core schemas that the application depends on, a more controllable approach is running changesets in changelog order without relying on optional labels. Labels should serve a clear business policy verified in CI.

## 9. Properties and Parameters That Vary by Environment

Beyond URLs and secrets, Liquibase may need parameters such as:

- **defaultSchemaName**: default schema targeted by changes when no schema is explicitly specified.
- **liquibaseSchemaName**: schema used for Liquibase tracking tables in supporting configurations.
- **driver** and **classpath**: helps the CLI locate the JDBC driver when not bundled with the distribution.
- Context/label filters, timeouts, and log levels per release policy.

For example, suppose a project has an application schema named app_schema. If dev defaults to public while production uses app_schema, a changeset omitting schema could create tables in two different places. Therefore, teams should standardize the target schema and verify table-creation privileges in that schema.

**Changing the schema storing DATABASECHANGELOG arbitrarily is especially dangerous.** If Liquibase switches to looking up a different history table than the one previously used, it may misinterpret old changesets as unrun. Before changing options that control where history is stored, create a reviewed state-transition plan.

Inside changelogs, properties can also be used to avoid duplicating SQL when a technical value genuinely varies by DBMS or environment. However, properties should never make the same changeset carry two different business meanings. For example, a changeset adding a mandatory column must not morph into a different operation simply because it runs in dev versus production.

## 10. Separating Environments in Spring Boot

If an application uses Spring Boot with liquibase-core, the shared changelog path can reside in application.yaml while operational differences live in profiles:

~~~yaml
# application.yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When you want Spring Boot to run migrations automatically in dev:

~~~yaml
# application-dev.yaml
spring:
  liquibase:
    enabled: true
~~~

If production delegates migrations to a separate CI/CD job, disable automatic Liquibase execution inside the production application process:

~~~yaml
# application-prod.yaml
spring:
  liquibase:
    enabled: false
~~~

The YAML snippets above belong to **different profile files** in the example; do not combine all three spring blocks into one file as duplicate keys. The right profile must be activated when starting the application; naming a file application-prod.yaml alone does not guarantee it is loaded.

Datasource settings can be supplied via environment variables or a secret manager per Spring Boot configuration mechanisms, such as SPRING_DATASOURCE_URL, SPRING_DATASOURCE_USERNAME, and SPRING_DATASOURCE_PASSWORD. Never commit passwords inside profile files.

**Designate a single migration owner per release:**

- If **the application starts and runs Liquibase itself**, consider startup time, multiple replicas starting simultaneously, and compatibility across running application versions.
- If **the pipeline runs Liquibase beforehand**, the production application must be explicitly configured not to run the same migration stream unexpectedly.

Liquibase provides locking, yet relying on locking alone is insufficient to govern release ordering, startup behavior, or schema changes incompatible with older application versions still serving traffic.

## 11. Organizing CI/CD to Release a Single Artifact

A sample pipeline can implement the following stages:

1. **Build / input verification:** select approved Java, Liquibase, and JDBC driver versions; check out the exact commit and verify the changelog.
2. **Validate:** check changelog structure and issues Liquibase can detect prior to execution.
3. **Dev migration:** run against the designated dev database, observing history and results.
4. **Test migration:** use that exact artifact to migrate the test database, run integration tests, and exercise rollback/recovery strategies.
5. **Review SQL:** generate preview SQL and identify changes that may lock tables, lose data, or require downtime.
6. **Production gate:** obtain policy-compliant approval and verify target, permissions, backups, and incident response plans.
7. **Production migration:** execute once by a controlled job, recording logs, outcome, commit/release, and applied changesets.
8. **Post-release verification:** inspect schema, DATABASECHANGELOG, application queries, error metrics, and compatibility behavior.

A concrete pipeline may split steps across different jobs, provided it preserves **same-artifact promotion**. If test runs commit A while production checks out a moving branch and accidentally runs commit B, earlier test results no longer prove what is being deployed.

### 11.1. Rules for Protecting Production

A production pipeline should enforce minimum safeguards:

- Production accounts and secrets are available only inside authorized jobs.
- Jobs must verify target host, database, and schema before applying changes.
- Migrations are reviewed and tested on representative test/staging environments.
- Backups or recovery plans exist whenever changesets carry data-loss risk.
- Orchestration-level controls prevent duplicate runs of the same release workflow.
- Logs record who/which version ran, when it ran, and the outcome.

Never allow a command copied from documentation or a dev terminal to have default access to update production. Beyond separating configurations, enforce **privilege separation** and controlled execution paths.

### 11.2. Information to Record in Release Logs

| Information | Purpose |
|---|---|
| Application version and Git commit | Trace the deployed artifact |
| Liquibase, JDBC, and DBMS versions | Reproduce the execution environment |
| Environment name and target database identifier | Detect wrong-target execution |
| Start/end timestamps and status | Monitoring and incident response |
| Expected vs. actual changesets | Reconcile changelog with DATABASECHANGELOG |
| Test results, approvals, and backup status | Maintain pre-release audit evidence |

Logs must never contain passwords, tokens, or connection strings with credentials. If a URL must be logged for traceability, strip secrets and comply with internal infrastructure information policies.

## 12. Three-Layer Verification Model to Prevent Accidental Production Runs

Separating config files solves only part of the problem. Use a three-layer defense:

### Layer 1: Pre-Connection Target Validation

Verify environment name, resolved JDBC URL, host/port, and expected database. In CI, environment variables must come from the right job configuration, and ordinary jobs must not be allowed to arbitrarily select production secrets.

### Layer 2: In-Database Target Confirmation

Run a read-only query appropriate for the DBMS to confirm the database/schema, current user, and environment details before executing migrations. On PostgreSQL, for instance, a read-only check query could be:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema()   AS schema_name,
    current_user       AS login_name;
~~~

The pipeline compares the actual result against the environment's allowlist. A successful connection does not guarantee it points to the right database; on mismatch, the job must abort before running update.

### Layer 3: Change Scope Verification

Inspect pending changesets with status, inspect preview SQL with update-sql, and verify appropriate preconditions. Also assess whether the migration touches large tables, sensitive data, or objects shared across services.

A precondition like checking DBMS type can catch running PostgreSQL SQL on another engine, yet **cannot distinguish production from dev** when both run PostgreSQL. Therefore, preconditions do not replace target verification and access control.

## 13. Managing Sample Data, Reference Data, and Real Data

Not all data should be treated the same way:

- **Mandatory reference data:** order status codes or business configuration used across all environments can live in the shared changelog with idempotent patterns and appropriate rollbacks.
- **Demo or test-only data:** can use contextFilter requiring an explicit context or be seeded by dedicated test tooling. Prevent this data from leaking into production.
- **Real business data:** must never be arbitrarily overwritten with synthetic dev data. Data migrations require explicit transformation rules, backfill plans, row-count checks, and handling for anomalous records.

A changeset that runs cleanly on an empty dev database can fail in production due to invalid records, foreign keys, or oversized tables. Thus, when altering a nullable column to NOT NULL, account for existing rows, backfill, and validate data before adding the constraint.

Any data transformation with potential data loss should be rehearsed in a test environment using representative, anonymized data. Never copy unprotected production data onto developer machines just to test migrations.

## 14. Rollback and Cross-Environment Compatibility

Liquibase supports rollback declarations, yet cannot guarantee every migration is reversible. If a changeset drops a column containing data, rolling back by recreating the column does not restore the lost values. Production therefore requires dedicated backup and recovery policies.

To reduce risk when evolving schemas alongside application releases, use the **expand–migrate–contract** cycle:

1. **Expand:** add new tables/columns compatible with the older application version.
2. **Migrate:** migrate data and update the application while continuing to support the old structure.
3. **Verify:** validate data, watch logs, and prepare incident response.
4. **Contract:** drop the old structure in a later release once no application version still uses it.

In dev, test, and staging, test the scenario where the older application runs against the newer schema during the transition window. This is especially critical when production deploys via rolling updates or runs multiple application versions concurrently.

Rollback procedures should be rehearsed before production, clarifying when rollback is viable, what data could be lost, and when a forward-fix migration must be used instead of a rollback.

## 15. Practical Scenario: One Changeset, Three Environments

Suppose a sales application needs to add a note column to orders. The changeset can be declared as follows:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-order-note
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: note
                  type: VARCHAR(500)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: note
~~~

Assumption: the orders table already exists from a prior changeset. This changeset needs no dev/test/prod context because the new structure is used by the application across all environments. Rollback drops the column, so it is suitable only before valuable data exists in the note column.

Execution sequence:

1. **In dev:** configure URL to shop_dev, run validate, status, and update-sql, and only then run update; confirm the column appears and history records the changeset.
2. **In test:** using that exact changelog commit, configure URL to shop_test, run the migration on existing test data; test reading and writing the note column and verify application compatibility.
3. **Before production:** verify connection path to shop_prod, inspect preview SQL, table locking impact, backups, and recovery plan; complete approvals if required by policy.
4. **In production:** an authorized job uses production secrets to run the migration once; verify DATABASECHANGELOG, actual schema, and application logs.
5. **Post-release:** keep the deployed changeset untouched; if the column's data type or length needs to change later, create a new changeset with a different id.

Expected observation table:

| Point in Time | Dev | Test | Production |
|---|---|---|---|
| Initially | No note column | No note column | No note column |
| After step 1 | Has note column | Not yet | Not yet |
| After step 2 | Yes | Has note column | Not yet |
| After step 4 | Yes | Yes | Has note column |

This table shows **expected states**, not measurements from a live database. Each environment has its own DATABASECHANGELOG table; temporary rollout differences across environments during a release are normal when properly controlled.

## 16. Common Configuration Errors

| Symptom | Possible Cause | Investigation & Resolution |
|---|---|---|
| Test pipeline accidentally updates dev | JDBC URL came from a stale variable or override file | Inspect resolved target value and compare against allowlist before update |
| Production reports no new changesets even though schema lacks column | Pointing to wrong database, filter excluded changeset, or history mismatch | Check database/schema, status, contexts/labels, and DATABASECHANGELOG |
| Works in dev but test lacks driver | Classpath or JDBC version not packaged in runner | Pin image and JDBC JAR; check classpath on the actual process |
| Precondition fails in production | Unaccounted-for data or schema differences | Stop and investigate actual state; never use MARK_RAN just to skip errors |
| Checksum mismatch | A historical changeset was modified | Compare commits and history; create a new changeset when further changes are needed |
| DATABASECHANGELOG unexpectedly empty | Connected to a different DB/schema or history schema changed | Check URL, defaultSchemaName, and liquibaseSchemaName before running |
| Demo data appears in production | Mandatory context missing or command did not filter as expected | Separate seed data from mandatory schema, use @ context, and verify in test |
| Spring Boot and pipeline both run migrations | Both execution points enabled | Designate one owner; disable app Liquibase if the pipeline owns it |
| Privilege overlap or permission error | Runtime account and migration account mixed up | Separate accounts and grant least privilege per schema and environment |
| Test passes, production suffers long table lock | Production data is larger or DDL behaves differently | Test on representative data; assess locking, runtime, and rollout strategy |

When errors occur, do not edit DATABASECHANGELOG directly or clear checksums merely to "sync" state. Identify whether the discrepancy stems from connectivity, filter configuration, permissions, data, or a modified changelog.

## 17. Pre-Transition Environment Checklist

Before running Liquibase in a new environment, verify:

- [ ] Source/changelog version and toolchain versions are locked.
- [ ] Actual JDBC URL, database, schema, and account match the intended environment.
- [ ] Secrets are provisioned by the matching secret store and absent from Git and logs.
- [ ] Java, Liquibase, and JDBC driver versions are compatible in the actual runner.
- [ ] Context and label filters are chosen intentionally, especially for sample data.
- [ ] Changelog passed validate; status and preview SQL have been reviewed.
- [ ] No other pipeline or instance is controlling the same migration run.
- [ ] Production has risk-appropriate approvals, backups, and recovery plans.
- [ ] Migrations have been tested on sufficiently representative data and database versions.
- [ ] Post-update verification covers DATABASECHANGELOG, schema objects, and application behavior.

**Lesson completion criterion:** you can clearly explain why **one versioned changelog** must be paired with **isolated connection configurations**, describe how to separate secrets and permissions, select contexts/labels safely, and execute a pre- and post-migration verification workflow without targeting the wrong environment.

## 18. Conclusion

Separating development, testing, and production configurations is an essential part of managing schemas with Liquibase. The same changelog and changeset suite are released sequentially, while each environment uses its own JDBC URL, account, permissions, secrets, filters, and governance controls. Liquibase tracks applied history per database through DATABASECHANGELOG, while checksums, preconditions, and rollbacks help detect or mitigate specific risks—provided they are properly designed, tested, and operated.

A reliable workflow simultaneously **keeps historical changesets immutable**, **verifies the target connection**, **protects secrets**, **tests SQL on representative data**, and **assigns a single migration owner** across Spring Boot or CI/CD. When these principles hold consistently, promoting migrations from dev through test to production becomes predictable, verifiable, and traceable.
