# Separating Test Data from Structural Changes in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners study how to manage schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A particularly important requirement in the **Execution Filters** chapter is **separating test data from structural changes that must apply across all environments**.

A customer table must be created in development, test, staging, and production alike. However, mock customer records, emails used for testing, or demo accounts should never be pushed into production. Liquibase provides **contexts**, **labels**, mechanisms for organizing **separate changelogs**, and execution conditions to solve this problem. These protective layers must be combined properly: filters select changesets, while changelog structure and release workflows reduce the risk of accidental misselection.

## 1. First, Classify Database Changes

Not every INSERT statement is test data, and not every SQL changeset is a structural change.

| Change Type | Examples | Environments That Should Run It | Governance Principle |
|---|---|---|---|
| **Schema/DDL** | CREATE TABLE, ADD COLUMN, CREATE INDEX, ADD CONSTRAINT | All environments requiring the same domain model | Shared changesets, not tied to test |
| **Mandatory reference data** | ACTIVE/SUSPENDED status catalog, system-supported currencies | Every environment using that feature, including production | Reviewed reference changesets under version control |
| **Test data/fixtures** | Mock customers, example.invalid emails, integration test datasets | Only authorized test/dev environments | Separate changelogs/changesets, clear filters, cleanup strategy |
| **Optional demo data** | Showcase accounts, sandbox sample datasets | Designated demo environments | Never automatically pushed to production |
| **Live operational data** | Customer orders, transactional records | Depends on application policy and operational workflows | Never treated as fixtures or deleted by test scripts |

**The goal is not to "ban DML in production."** DML used to seed required reference data can still be part of production migrations. The goal is to identify and exclude records meant solely for testing, avoiding polluting real data or creating operational vulnerabilities.

### 1.1. What Happens If Test Data Leaks into Production?

Common consequences:

- Revenue reports, customer counts, or operational metrics are skewed by fake records.
- Demo accounts inadvertently receive permissions, interact with APIs, or become visible to real users.
- Sample data triggers application notifications, billing, synchronization, or gets processed like business data.
- Subsequent migrations depend on fixtures that were never supposed to exist in production.
- Data cleanup routines may accidentally delete real records if safe identifiers are lacking.
- It becomes hard to distinguish test-created records from production records once data propagates to downstream systems.

Therefore, test data must be prevented **right at the changeset selection point**, alongside verifying the final outcome of deployment.

## 2. Four Layers to Separate Structural Changes and Test Data

You can design complementary layers:

1. **File separation:** keep schema changes, reference data, and test data in separate changelogs.
2. **Root changelog separation:** production includes only schema and reference data; test environments additionally include test seeds.
3. **Attach execution filters:** fixture changesets declare test-oriented contexts and labels, while runners supply matching filters.
4. **Process controls:** pipelines validate the target environment, review update-sql, run post-checks, and restrict connection privileges.

Each layer serves a different purpose. Relying solely on contexts while production runs Liquibase **without passing a context filter** can still allow changesets with ordinary contexts to be considered for execution. Relying solely on file separation while a pipeline uses the wrong root changelog can also push fixtures into the target database. Combining layers lowers the probability of mistakes.

## 3. Execution Contexts: Selecting Changesets by Purpose

A changeset can carry a context expression. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-001-seed-customer
      author: migration-team
      contextFilter: test
      changes:
        - insert:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  valueNumeric: 900000001
              - column:
                  name: email
                  value: liquibase-fixture-001@example.invalid
              - column:
                  name: status
                  value: ACTIVE
~~~

When the runner uses **--context-filter=test**, changesets tagged with context test become eligible to execute. When the runner uses **--context-filter=prod**, this changeset is excluded from the planned set.

However, there is a common point of confusion:

> **Omitting a context filter does not mean running only context-free changesets.** With ordinary contexts, Liquibase can allow those changesets to run when no matching filter is passed.

Therefore, merely setting contextFilter: test is **not enough to guarantee** that a single root changelog containing fixtures is safe if production forgets to pass a filter.

### 3.1. Contexts Requiring Explicit Declaration with the @ Prefix

Liquibase supports the **@** prefix in context expressions to require the context to be explicitly provided at runtime. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-001-seed-customer
      author: migration-team
      contextFilter: "@test"
      changes:
        - insert:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  valueNumeric: 900000001
              - column:
                  name: email
                  value: liquibase-fixture-001@example.invalid
              - column:
                  name: status
                  value: ACTIVE
~~~

With the @test expression, the changeset is designed not to run when the runner omits the context filter; it is eligible only when context test is specified. Verify syntax, support for the contextFilter attribute, and expression evaluation in your active Liquibase version; older versions may use the context attribute name.

Understand clearly that this is a **configuration guardrail**, not an absolute security boundary. Someone with permission to run migrations with context test against production can still pick the wrong changesets. Therefore, continue separating root changelogs and validating environments in the pipeline.

### 3.2. Leave Structural Changesets Without Contexts

Typically, mandatory application schema changes do not need an environment-specific context:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: schema-001-create-customer
      author: migration-team
      changes:
        - createTable:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
~~~

That way, when the same schema file is included in both test and production roots, structural changesets can run on both. The test context filter adds fixture data; it **does not turn the schema into a test-only object**.

## 4. Labels: Classifying Changesets by Function

Contexts typically describe the environment or execution setting: test, dev, prod, integration. **Labels** tag changes by purpose or functional group: fixture, demo-data, audit, migration-group.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-001-seed-customer
      author: migration-team
      contextFilter: "@test"
      labels: test-data
      changes:
        - insert:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  valueNumeric: 900000001
              - column:
                  name: email
                  value: liquibase-fixture-001@example.invalid
              - column:
                  name: status
                  value: ACTIVE
~~~

The test runner can select:

~~~bash
liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  update-sql
~~~

The two filters are separate selection dimensions, both of which must be satisfied per Liquibase rules. Schema changesets **without contexts and without labels** usually remain eligible to run; fixture changesets with @test and test-data require matching filters to be selected.

**Important note:** just like ordinary contexts, merely attaching labels: test-data does not guarantee a changeset is skipped if the runner **omits the label filter**. A label filter is a selection tool, not an automatic isolation mechanism.

### 4.1. When to Use Context vs. When to Use Label?

| Question | Usually Appropriate Mechanism |
|---|---|
| Is this changeset intended only for the test environment? | Context @test and a separate test root changelog |
| Does the changeset provide integration fixture data? | Label test-data or fixture |
| Run audit functionality only in designated environments? | Context and/or label, depending on deployment policy |
| Changeset belongs to business flow and must run everywhere? | No filter needed merely to name the group |
| Check whether a table already exists? | Precondition, never replace with context |

Both contexts and labels support logical expressions when multiple groups must be selected. When using AND, OR, or NOT expressions, use parentheses and test the exact filter against your version. Do not turn the filter system into hard-to-read complex expressions when a single clear test rule suffices.

## 5. Recommended Changelog Architecture: Shared Core, Separate Test

A review-friendly layout:

~~~text
db/changelog/
├── prod-root.yaml
├── test-root.yaml
├── schema.yaml
├── reference-data.yaml
└── test-seed.yaml
~~~

File responsibilities:

- **schema.yaml:** creates and evolves structures needed in both test and production.
- **reference-data.yaml:** mandatory catalog data required for the application to operate, deployable to production.
- **test-seed.yaml:** mock data intended solely for testing, guarded by contexts and labels.
- **prod-root.yaml:** includes only schema and reference data.
- **test-root.yaml:** includes the same schema/reference data, followed by test seeds.

### 5.1. Root Changelog for Production

~~~yaml
databaseChangeLog:
  - include:
      file: schema.yaml
      relativeToChangelogFile: true

  - include:
      file: reference-data.yaml
      relativeToChangelogFile: true
~~~

This file **does not include test-seed.yaml**. Even if a runner forgets the context filter, fixture changesets in test-seed.yaml are never loaded via the production root.

### 5.2. Root Changelog for Test

~~~yaml
databaseChangeLog:
  - include:
      file: schema.yaml
      relativeToChangelogFile: true

  - include:
      file: reference-data.yaml
      relativeToChangelogFile: true

  - include:
      file: test-seed.yaml
      relativeToChangelogFile: true
~~~

Keeping both roots in the same directory and including the exact same schema/reference files keeps path identities of shared changesets more stable than duplicating all content into two separate changelog trees.

**Do not duplicate schema changesets into separate prod and test versions.** Maintaining two DDL versions easily causes schema drift and increases testing effort.

### 5.3. Why Not Just Use One Root with Context test?

A single root containing both schema and test seeds can still work if the pipeline always passes the right filter; however, a single omitted filter or misselected context risks pushing fixtures into production. With a dedicated root that omits fixtures, production gains an additional layer of protection independent of how the runner passes parameters.

If an organization has a reason to use a single shared root, enforce @test contexts, labels, environment checks, CI/CD guards, and strict testing. In systems seeking lower risk, separating roots is usually easier to understand and audit.

## 6. Examples of Reference Data and Test Data

### 6.1. Mandatory Reference Data

Suppose the schema also includes an account_status_catalog table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: schema-002-create-status-catalog
      author: migration-team
      changes:
        - createTable:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  type: VARCHAR(20)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
~~~

The reference-data.yaml file supplies statuses required by the application:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ref-001-account-statuses
      author: migration-team
      changes:
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: ACTIVE
              - column:
                  name: display_name
                  value: Active
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: SUSPENDED
              - column:
                  name: display_name
                  value: Suspended
~~~

The ACTIVE/SUSPENDED records serve business functionality and can therefore be included in both roots. They are not test data merely because they are created with INSERT statements.

When catalog values change later, create a new changeset to update reference data; never silently edit already-deployed changesets.

### 6.2. Fixture Data Intended Only for Tests

The test-seed.yaml file contains clearly identifiable mock data:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fixture-001-customer
      author: migration-team
      contextFilter: "@test"
      labels: test-data
      changes:
        - insert:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  valueNumeric: 900000001
              - column:
                  name: email
                  value: liquibase-fixture-001@example.invalid
              - column:
                  name: status
                  value: ACTIVE
      rollback:
        - delete:
            tableName: customer_account
            where: "id = 900000001 AND email = 'liquibase-fixture-001@example.invalid'"
~~~

The example uses an email in the example.invalid domain to avoid colliding with real contact addresses and an ID reserved for fixtures. In real systems, establish rules reserving ID ranges or markers for test data; never assume an arbitrary ID is guaranteed unused.

The rollback deletes the exact fixture record inserted by the changeset. **Do not use vague WHERE clauses** like email LIKE '%test%' to clean up data, as that can affect real records. If fixtures span multiple tables and foreign-key relationships, design an appropriate rollback order; do not assume a single DELETE statement is sufficient.

### 6.3. Do Not Mix DDL and Fixtures in One Changeset

Avoid writing a single changeset that both creates the customer_account table and inserts mock users. When production needs to create the table, it cannot cleanly separate the test INSERT from that changeset.

Separation pattern:

~~~text
schema-001-create-customer  [DDL; all environments]
ref-001-account-statuses   [Reference DML; all environments needing it]
fixture-001-customer       [Test DML; @test + test-data; test root only]
~~~

Each changeset has a single responsibility, making it easy to review, verify, and roll back. When a fixture needs updating, use a new fixture changeset or reset a disposable test database instead of editing historical schema migrations.

## 7. Filters Are Not Synonyms for Preconditions

Some teams use preconditions to check the database or schema name before inserting data. This can serve as an extra check layer, yet differs fundamentally from contexts and labels:

- **Context/label:** decides which changesets are selected by Liquibase filters.
- **Precondition:** checks state or environment at the moment the changeset is evaluated for execution.
- **Root changelog:** decides which files enter the initial changeset set.
- **Connection/pipeline privileges:** restricts where a job is actually permitted to make changes.

For instance, with **PostgreSQL** and a convention that test database names start with integration_test_, a fixture changeset can add a guard:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fixture-002-extra-customer
      author: migration-team
      contextFilter: "@test"
      labels: test-data
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "1"
            sql: "SELECT CASE WHEN current_database() LIKE 'integration_test_%' THEN 1 ELSE 0 END"
      changes:
        - insert:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  valueNumeric: 900000002
              - column:
                  name: email
                  value: liquibase-fixture-002@example.invalid
              - column:
                  name: status
                  value: ACTIVE
~~~

This condition is meaningful only if the database naming convention is strictly enforced by the organization. The current_database() function and sample SQL expression are PostgreSQL-specific; adapt them for other DBMSs. Never copy this guard into a system with different database names without verifying.

Here onFail: HALT **stops the migration** if the guard fails, rather than marking the fixture as ran. Yet it does not stop someone with sufficient permissions from misconfiguring or modifying source code. Preconditions do not replace database privileges and deployment policies.

## 8. Running Liquibase with the Right Filters

Assume the runner is already configured to connect to the target database via a secret manager or appropriately scoped configuration. The commands below illustrate changelog and filter parameters only; never put passwords in command history.

### 8.1. Checking and Running Production

~~~bash
liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  validate

liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  status --verbose

liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  update-sql
~~~

After reviewing the SQL and target database, the production job can execute:

~~~bash
liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  update
~~~

Because prod-root.yaml does not include test-seed.yaml, no fixtures from that file enter the job's changeset set. The prod context also makes filter usage in production explicit and auditable.

### 8.2. Checking and Running Test

~~~bash
liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  validate

liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  update-sql
~~~

Verify that the planned SQL contains both schema/reference changes and the fixture INSERTs. If targeting the right test database, run:

~~~bash
liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  update
~~~

For schema and reference changesets without contexts/labels, Liquibase still evaluates them for execution since they are not excluded by filters. The fixture changeset is selected via both the test context and the test-data label.

**Consistency principle:** the filter set used to preview SQL must be the exact set used for the actual update. Never preview update-sql with context=test and then run update with an empty filter or context=prod. Every job must confirm URL/catalog/schema before executing.

### 8.3. Behavior Table to Remember

| Changelog and Filter | Schema/reference | Fixture @test + test-data | Notes |
|---|---|---|---|
| prod-root.yaml, context=prod | Yes | No | Fixture not included from root |
| test-root.yaml, context=test, label=test-data | Yes | Yes | Intended test flow |
| test-root.yaml, context=prod | Yes | No | @test does not match |
| test-root.yaml, no context filter | Yes | No, thanks to @test | Verify per version supporting @ |
| Single shared root with ordinary context test, no filter passed | Yes | **Possibly yes** | Risky design, avoid for production |

The table above illustrates the intent of the recommended structure. Actual results must be tested with your exact Liquibase version, DBMS, context/label expressions, and active configuration. Never use the table as a substitute for inspecting actual SQL.

## 9. Per-Environment Configuration in Spring Boot

Spring Boot can run Liquibase at application startup, reading the changelog path and contexts from profile-based configuration.

Example production configuration in application-prod.yml:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/prod-root.yaml
    contexts: prod
~~~

Configuration for a controlled integration test environment in application-test.yml:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/test-root.yaml
    contexts: test
    label-filter: test-data
~~~

Points to understand:

- **Spring profile** selects which Spring configuration loads; it does not automatically become a Liquibase context unless a mapping is configured.
- **spring.liquibase.change-log** determines the root changelog.
- **spring.liquibase.contexts** supplies the context filter to Liquibase.
- **spring.liquibase.label-filter** can supply the label filter in Spring Boot versions supporting that property; verify against your project version's docs.
- When multiple instances sharing a database run Liquibase, they must use the exact same metadata tables and consistent migration settings; locks do not fix mismatched root changelogs or filters.

In many production systems, running migrations via a **dedicated CI/CD job** is easier to control than letting every application replica run them automatically. When a pipeline handles migrations, consider disabling automatic Liquibase execution on production instances per your chosen architecture. Never enable two differently configured paths updating the same database simultaneously.

### 9.1. Running Tests with Disposable Databases

For integration tests, you can spin up a fresh database for each pipeline or test suite. Workflow:

1. Provision a temporary database with an empty schema.
2. Run test-root.yaml with context=test and label=test-data.
3. Run integration tests against the predetermined fixtures.
4. Inspect results.
5. Tear down the temporary database per environment policy.

This reduces the risk of lingering fixture data and catches migration bugs early. However, ensure test jobs can never receive production URLs or production credentials.

## 10. CI/CD: Preventing Pipeline Configuration Mistakes

A pipeline can separate jobs:

~~~text
                     Commit changelog
                             |
                             v
                   Validate + review changes
                             |
              +--------------+--------------+
              |                             |
              v                             v
        TEST MIGRATION                 PROD MIGRATION
        Temporary DB                   Real DB
        test-root.yaml                 prod-root.yaml
        context=test                   context=prod
        label=test-data                does not include test seed
              |                             |
              v                             v
        update-sql                    update-sql
              |                             |
              v                             v
        update + test                 Approval / update
              |                             |
              v                             v
        Verify fixtures               Confirm fixtures absent
~~~

Recommended control points:

- The production job allows only the production root changelog from version-controlled config.
- Target URL/database/schema are confirmed before running; never taken arbitrarily from unchecked parameters.
- Secrets and database roles are separated between test and production.
- The production job never loads test environment configs or passes context=test.
- Review changelog diffs to clearly see which changesets are schema/reference and which are fixtures.
- Run update-sql with the exact configuration that will be used for update and verify there are no fixture INSERTs.
- Log application version, changelog commit, filters, timestamp, and deployment outcome.
- Run post-deployment data checks to detect if fixtures accidentally exist in production.

**Liquibase filters are not an authorization mechanism.** Someone with production access permitted to run a test changelog can still cause impact. Therefore, restrict connection privileges, execution environments, and approval workflows outside Liquibase itself.

## 11. How to Verify After Migration

A successful Liquibase update command is not enough to prove data was properly separated. Both history and actual data must be checked.

### 11.1. Inspect Recorded Changesets

Liquibase can list history:

~~~bash
liquibase history
liquibase status --verbose
~~~

You can query DATABASECHANGELOG on the target database to inspect id, author, filename, dateexecuted, and exectype for relevant changesets. Metadata table structure and schema location depend on configuration, so identify the exact schema containing DATABASECHANGELOG before querying.

Expectations:

- Production records required schema and reference changesets, **without fixture-001-customer**.
- Test records schema, reference, and matching fixture changesets.
- No old changesets unexpectedly return to pending state due to edited id/author/file path or mismatched metadata settings.

### 11.2. Verify Data in Business Tables

With the customer_account example:

~~~sql
SELECT COUNT(*) AS fixture_count
FROM customer_account
WHERE id = 900000001
  AND email = 'liquibase-fixture-001@example.invalid';
~~~

Expect fixture_count = 0 in production and = 1 in the test database after seeding succeeds. In real systems, rely on more indicators than a single ID, such as a fixture marker column, reserved ID lists, or checking defined datasets.

Avoid queries or conditions built on generic patterns like name LIKE '%test%' because real data might match the pattern. Key post-checks should be automated and archived alongside migration logs.

### 11.3. Verify Schema Equivalence Across Environments

Separating fixtures **does not mean test and production should have different schemas**. Core business schemas should be built from the exact same changelog so integration tests reflect production structure.

You can run snapshot/diff checks or catalog queries to confirm required tables, columns, constraints, and indexes match; all data or performance parameters need not be identical. When intentional differences exist, document them and avoid letting tests depend on test-only schema absent from production.

## 12. Rollback and Test Data Cleanup

Fixtures need a clear lifecycle policy. Two common strategies:

- **Disposable test database:** create an empty database, run migrations and fixtures, run tests, and destroy the entire database. This is usually the simplest option for isolated integration tests.
- **Long-lived test database:** design fixture rollbacks or a controlled data reset procedure. Clearly identify dependent tables, fixture IDs, deletion order, and impact on test-generated data.

Distinguish rolling back fixture changesets from rolling back schema changes. If a schema rollback drops a table holding real data or active test data, the blast radius can be broader than intended.

Before using the example's rollback, verify:

1. The deleted record is strictly the fixture record managed by that changeset.
2. No other records reference the fixture via foreign keys or business relationships.
3. The WHERE condition is specific enough not to delete other data.
4. Changes applied after the fixture do not make reverting to the old state unsafe.
5. If rollback is infeasible, have a procedure to reset the test database and rebuild from the changelog.

**Do not use test-data rollback as a default emergency fix in production** if fixtures were accidentally inserted earlier. First evaluate whether the application has processed, copied, or linked fixtures to real data, then craft a verified removal plan.

## 13. Common Error Scenarios

| Symptom | Possible Cause | Priority Resolution |
|---|---|---|
| Fixtures appear in production | Production root included test seed, missing filter, or wrong context used | Halt deployment, assess impact scope, prepare a verified data-remediation plan |
| Test runs schema but lacks fixtures | Test-root omitted seed, context/label mismatch, or precondition HALT | Check root, filters, planned SQL, and logs |
| Test uses a different schema than production | DDL duplicated and evolved independently on each side | Share a single schema file and check for drift |
| Catalog data skipped in production | Reference data mistaken for test seed | Move reference data to shared changelog with valid migration |
| Production reports checksum error | Historical changeset modified after deployment or file path changed | Investigate history, restore old changeset, and add a new changeset |
| Seed fails with duplicate ID/unique key | Fixture data already present, test database not reset | Use disposable databases or manage fixture data in a verified manner |
| Ran without context yet test data appeared | Used ordinary context without @ or failed to separate roots | Use a root that excludes fixtures and require explicit contexts |
| Fixture rollback deleted too many rows | Vague DELETE condition | Restore from backup or recovery workflow; fix marker strategy |
| Another DBMS fails to understand SQL guard | Precondition uses PostgreSQL-specific function | Adapt to DBMS or drop guard when equivalent safeguards exist |
| Right filter ran on wrong database | URL/credentials pointed to wrong environment | Verify and restrict connection privileges in pipeline |

### 13.1. If Test Data Has Already Leaked into Production

Do not run broad DELETE statements impulsively. Instead:

1. Stop any subsequent jobs that might repeat the action.
2. Confirm which fixture changesets ran and which records were created.
3. Inspect downstream systems, dependent tables, logs, and business impact.
4. Identify exact IDs/markers of test data, with a backup and undo plan if needed.
5. Execute a controlled remediation (corrective changeset or approved data procedure) and verify afterward.
6. Fix root changelogs, filters, guards, and pipeline privileges to prevent recurrence.
7. Document the incident; never arbitrarily delete DATABASECHANGELOG rows to make a migration look like it "never ran."

## 14. End-to-End Hands-On Exercise

**Goal:** the exact same schema set creates the customer_account table on two independent test databases; only the test database gets fixtures. Never run this exercise on production.

### Step 1. Prepare Changelog Files

Create the layout from section 5. In schema.yaml, define customer_account and account_status_catalog. In reference-data.yaml, add business statuses ACTIVE and SUSPENDED. In test-seed.yaml, define fixture-001-customer with contextFilter: "@test", labels: test-data, and a specific rollback.

Both roots must include the schema and reference files; only test-root.yaml includes test-seed.yaml.

### Step 2. Run Environment A as Simulated Production

On test database A, use prod-root.yaml and context prod:

~~~bash
liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  validate

liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  update-sql

liquibase --changelog-file=db/changelog/prod-root.yaml \
  --context-filter=prod \
  update
~~~

Verify customer_account exists and **contains no** fixture email. Confirm the status catalog contains the required reference data.

### Step 3. Run Environment B as Test

On independent test database B, use test-root.yaml and both filters:

~~~bash
liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  validate

liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  update-sql

liquibase --changelog-file=db/changelog/test-root.yaml \
  --context-filter=test \
  --label-filter=test-data \
  update
~~~

Verify customer_account contains fixture-001, reference data was created, and the schema matches database A across shared objects.

### Step 4. Safely Experiment with Changing Filters

On a fresh test database or empty copy, use test-root.yaml while specifying --context-filter=prod. Inspect update-sql and confirm the @test fixture is absent from selected changesets. Never use a real production URL to test this behavior.

Next, try omitting the context filter completely on a fresh lab database to test @test behavior on your Liquibase version. Compare against an ordinary contextFilter: test changeset to see why an empty filter is risky without @ or separate roots.

### Step 5. Wrap Up

Be able to answer:

- Why do both A and B need the schema changesets?
- Does ACTIVE/SUSPENDED belong to reference data or fixtures?
- Why is prod-root.yaml safer than a single root with context=test?
- What happens if CI/CD uses the wrong context, label, or database URL?
- Once a fixture is recorded in DATABASECHANGELOG, why must you not arbitrarily delete history rows to re-run it?
- What is the accurate way to verify after a migration?

## 15. Checklist for Production and Integration Tests

- [ ] Clearly classified schema changes, reference data, and fixtures.
- [ ] Schema changes share a single changelog source across applicable environments.
- [ ] Production root does not include test seed files.
- [ ] Test seed files use explicit-required contexts and clear labels.
- [ ] Migration jobs always pass controlled filters, changelog root, and database URL.
- [ ] Unfiltered changesets are understood to apply across environments that need them.
- [ ] Do not rely on labels or ordinary contexts as the sole protective layer.
- [ ] Preconditions only add checks; they do not replace access controls and changelog separation.
- [ ] Fixtures use synthetic data with dedicated IDs/markers and no sensitive information.
- [ ] Fixture rollbacks or test-database reset procedures are designed upfront.
- [ ] Production update-sql contains no mock-data INSERTs.
- [ ] Production DATABASECHANGELOG history records no fixtures.
- [ ] Production post-checks confirm absence of fixture data using defined markers.
- [ ] Spring Boot profiles and Liquibase contexts are configured separately, never inferred automatically.
- [ ] Only one deployment mechanism is designated to run migrations at a time.
- [ ] Verification results and non-sensitive deployment parameters are archived with the release.

## 16. Conclusion

**Separating test data from structural changes** is a principle of changelog architecture and operations, not just adding a test tag to a changeset. Required schema and reference data belong in shared changesets; fixtures are isolated in separate changelogs with deliberate contexts/labels. Production root changelogs should not include test seeds, even when pipelines already configure filters.

By combining file separation, execution filters, preconditions where appropriate, access privileges, update-sql reviews, and post-checks on DATABASECHANGELOG alongside actual data, teams can deploy Liquibase consistently via Spring Boot or CI/CD, keep migration history clear, and avoid introducing mock data into production environments.
