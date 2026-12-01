# Building a Validation, Testing, and SQL Preview Chain

## 1. Goals of a Liquibase Pipeline

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. The workflow also requires verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. To bring database changes into a controlled release, the pipeline must answer three questions:

1. **Is the changelog valid?** Are the XML/YAML/JSON/formatted SQL structure, includes, changeset identities, and Liquibase attributes declared correctly?
2. **Does the migration work on the target DBMS?** Does the SQL execute successfully, does existing data satisfy preconditions, can constraints be created, and is the application compatible with the new schema?
3. **Which SQL statements will be executed on the target database?** Are the pending changesets, context/label/dbms filters, execution order, and DDL/DML impacts aligned with the planned release?

A pipeline that only runs **validate** and concludes that a migration is safe is insufficient. That command catches many changelog structural errors, but it does not prove that every SQL statement will execute successfully against the production database. Conversely, running **update-sql** alone is not enough either: the SQL preview must be reviewed, tested against representative data, and cross-checked against the actual database state.

This lesson walks through building the **validate → migration testing → SQL preview → review/approval → deployment → post-deployment verification** chain. Steps are organized around two stages: early checks during pull requests and stricter controls before deploying to shared environments.

## 2. Architecture of Verification Gates

A general pipeline:

```text
Developer creates changeset
        |
        v
Pull request
        |
        v
Structural check / lint / Liquibase validate
        |
        v
Build immutable changelog artifact
        |
        v
Migration integration test
  - empty database
  - upgrade from previous schema version
  - representative data
        |
        v
Status + update-sql + rollback preview
        |
        v
Review SQL, risk, duration, and privileges
        |
        v
Merge / release approval
        |
        v
Preflight on target database
        |
        v
Liquibase update
        |
        v
Post-check history + schema + data
        |
        v
Allow application rollout
```

Each gate has a distinct purpose:

| Gate | Key Question | Evidence |
|---|---|---|
| Parse/lint | Are the files syntactically valid for their format? | Parser/linter output |
| **validate** | Can Liquibase read and validate the changelog? | Exit code, validation logs |
| Migration test | Do the changesets run on the target DBMS? | Test results, schema/data assertions |
| **status --verbose** | Which changesets are pending? | Pending list by DB and filters |
| **update-sql** | Which SQL statements does Liquibase plan to send? | Saved/reviewed SQL preview |
| Rollback preview/test | What can be rolled back and how? | Rollback SQL and test results |
| Approval | Have risks been reviewed by an accountable owner? | Review/approval record |
| Deploy | Did the database reach the required state? | Deployment log and Liquibase history |
| Post-check | Do actual schema/data match expectations? | Post-deployment reconciliation |

Not every project needs a separate job for every gate. Steps can be combined into a single workflow, provided their results and failure conditions remain clearly distinguished. A gate passes only when its corresponding evidence has been produced.

## 3. Distinguishing validate, status, and update-sql

Three commands frequently appear in pipelines, yet they answer different questions.

### 3.1. validate: Checking the Changelog

```bash
liquibase validate
```

**validate** instructs Liquibase to read and check the changelog against the rules supported by the version in use. It is useful for detecting:

- Malformed XML/YAML/JSON/formatted SQL structure.
- Unresolvable includes or resources.
- Changesets missing required metadata.
- Certain invalid attributes or change types.
- Validation issues that Liquibase can detect in the command's execution context.

Understand its limits: **validate is not a dry-run deployment**. It does not prove that all SQL will succeed on the production DBMS, that current data will satisfy preconditions, or that the migration will complete within the allowed time window.

### 3.2. status --verbose: Identifying Pending Changesets

```bash
liquibase status --verbose
```

**status --verbose** compares the current changelog with the history of the connected database and reports which changesets are still pending under the active configuration.

The output depends on the root changelog and included files, the database URL/catalog/schema and metadata tables, context/label/dbms filters and parameters, the Liquibase version and changeset identity, and the actual history recorded in **DATABASECHANGELOG**.

A changeset absent from the pending list might already be applied, filtered out, excluded from includes, or recognized under a different identity. Do not treat a short list as proof that the database is in the right state; cross-check against the manifest/release expectation and the actual schema.

### 3.3. update-sql: Previewing SQL to Be Executed

```bash
liquibase update-sql
```

**update-sql** generates the SQL that Liquibase intends to execute for pending changesets against the current database and configuration. This command is useful for reviewing DDL/DML statements generated from change types, statement and changeset ordering, target schemas/catalogs, context/label/dbms filters, custom SQL and delimiters, as well as visible impacts such as drops, table rewrites, backfills, or index creation.

**update-sql is a preview step, not an update execution step.** However, it typically requires a database connection to read history and determine pending changesets. Therefore, previews must run against the actual target database or a representative database using the exact release configuration.

### 3.4. One Passing Command Does Not Replace the Others

| Result | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| **validate** passes | Changelog passed Liquibase validation checks | That SQL is guaranteed to execute cleanly |
| **status** shows no pending | No pending changesets under the current config and connected DB | That schema has not drifted or that the app is compatible |
| **update-sql** generates SQL | Liquibase produced a preview for the selected changeset set | That the SQL succeeded or that data is valid |
| Integration test passes | Migration suite ran on the specific test database | That production has identical version/config/data/permissions |
| Deploy passes | Deployment command reported success | That all schema/data invariants and app behavior are valid without post-checks |

A solid pipeline combines these pieces of evidence instead of treating one result as a proxy for overall migration quality.

## 4. Pinning Inputs So All Steps Use the Same Changelog

A common source of discrepancy is each verification step using a different version of the files. For example, a pull request validates the working tree, while the release job pulls the changelog from the latest branch or a previously built artifact.

Define immutable inputs for each release:

- Reviewed and merged commit SHA.
- Application artifact or migration artifact.
- Image digest/checksum.
- Root changelog path.
- Liquibase version and JDBC driver.
- Target DBMS and version.
- Contexts, labels, parameters, and default schema.
- Manifest listing expected changesets or schema milestone.

Example manifest:

```yaml
release:
  service: customer-service
  version: 3.8.0
  commit: 8c2d91a
  migrationArtifact: customer-service-db-3.8.0
  changelog:
    root: db/changelog/db.changelog-master.yaml
    liquibaseVersion: 4.30.0
    contexts:
      - production
    labels:
      - release-3.8
  database:
    engine: PostgreSQL
    majorVersion: 16
```

The values above are illustrative only. The pipeline should generate the manifest from the real artifact and store it alongside the release record. Do not infer the Liquibase version or changeset set from directory names.

### 4.1. Do Not Validate One File and Deploy Another

If the changelog is packaged inside a JAR, container image, or migration bundle, run validation against the exact artifact being released or verify that the content inside the artifact shares the same checksum as the validated content.

If the pipeline rebuilds the artifact after preview, it must prove the new artifact is equivalent to the reviewed artifact. A simpler approach is to build once, attach a digest, and promote the same artifact across stages.

### 4.2. Keep Deployed Changes Append-Only

Applied changesets should be treated as immutable history. The pipeline can inspect commit diffs to detect edits to old changesets, changes to ID/author, or file moves. When logic needs to change, create a new changeset; if a file must be moved, preserve its logical path according to an established policy.

## 5. Designing the Pull Request Pipeline

Pull requests are where defects are caught early and cheaply. A suitable verification sequence:

1. Check file formatting and structure.
2. Verify that includes and resources exist.
3. Run Liquibase **validate**.
4. Build the changelog/application artifact.
5. Provision a test database matching the production DBMS.
6. Run migrations from an empty database.
7. Run migrations from a snapshot or baseline of the previous release.
8. Verify schema, data, and **DATABASECHANGELOG**.
9. Generate **update-sql** and store it as a review artifact.
10. Check rollback preview or test rollback on reversible changes.

Conceptual pipeline example:

```yaml
stages:
  - static-check
  - build
  - migration-test
  - sql-preview
  - review
```

This is a conceptual model, not full configuration syntax for a specific CI vendor. In a real system, each stage must define dependencies, timeouts, artifacts, and failure policies.

### 5.1. Fast Checks vs. DBMS-Specific Checks

If a project uses H2, you may keep H2 for certain fast unit tests, but migration integration tests must run on the production engine. If production runs PostgreSQL, test on PostgreSQL; if production runs Oracle or SQL Server, test on the corresponding engine.

Never allow a pipeline to silently fall back to H2 when the real DBMS container fails to start. When a mandatory test tier cannot run, the pipeline must fail explicitly.

## 6. Migration Integration Tests: Empty Database and Populated Database

Running the changelog only on an empty database is not enough. Production usually upgrades from a schema with existing history and legacy data.

### 6.1. Fresh Install

Fresh install tests the entire root changelog from scratch:

1. Create an empty database on the target DBMS.
2. Run Liquibase with the artifact's root changelog.
3. Confirm that every expected changeset is recorded.
4. Verify tables, columns, data types, nullability, and defaults.
5. Verify primary keys, unique constraints, foreign keys, check constraints, and indexes.
6. Verify views, sequences, triggers, or engine-specific objects if any.
7. Run representative application queries.

Fresh install catches missing includes, wrong ordering, missing dependencies, and incorrect assumptions about initial schema state.

### 6.2. Upgrade Path

Upgrade tests simulate a database already running a prior release:

1. Initialize the database from a snapshot or changelog of the previous release.
2. Load representative legacy data.
3. Run the new artifact.
4. Confirm pending changesets execute in the expected order.
5. Verify backfills, preconditions, and constraints.
6. Reconcile data before and after migration.
7. Inspect **DATABASECHANGELOG**, checksums, and EXECTYPE.
8. Run smoke tests with the target application version.

Test data should include NULLs, duplicates, orphan rows, Unicode strings, timezone-aware timestamps, and boundary numeric values when relevant to the migration.

### 6.3. Testing Multiple Supported Baselines

If production instances may be at N-1 or N-2, test those baselines according to your support policy. There is no need to test an infinite matrix of combinations; pick realistic states that can actually occur and document which baselines were verified.

## 7. Provisioning Test Databases Using the Target DBMS

Testcontainers or ephemeral databases provide repeatable environments in CI. Example PostgreSQL container for a migration integration test:

```java
@Testcontainers
@SpringBootTest
class LiquibaseMigrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This example is an illustrative skeleton; compatible Testcontainers dependencies for Spring Boot/JUnit and an image pinned to the approved major/minor version or digest are required. If production uses custom extensions, collations, or configuration, a stock container image may not be sufficient.

### 7.1. Separating Migration and Runtime Accounts

The migration account typically requires DDL privileges and certain DML privileges. The application runtime account should only hold the business privileges it needs. The pipeline can test migrations with a role close to production privileges and verify that the runtime role does not need DDL privileges.

Do not run tests as a superuser and assume the production role will succeed. Missing privileges frequently surface only when a migration creates schemas, indexes, sequences, or functions.

### 7.2. Testing Locks and Concurrency When Needed

For systems with multiple replicas or multiple pipelines capable of touching the same database, add concurrency tests in a lab environment. Observe **DATABASECHANGELOGLOCK**, timeouts, and behavior when another process is actively running a migration. Liquibase locks do not coordinate DBAs or external scripts outside Liquibase, so migration ownership rules remain essential.

## 8. Verifying Preconditions and Data Outcomes

Preconditions are part of the migration contract. The pipeline needs to test both passing and failing branches.

Example changeset adding a unique constraint after checking for duplicates:

```yaml
databaseChangeLog:
  - changeSet:
      id: DB-210-add-unique-email
      author: platform-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                SELECT email
                FROM customer_account
                WHERE email IS NOT NULL
                GROUP BY email
                HAVING COUNT(*) > 1
              ) duplicates
      changes:
        - addUniqueConstraint:
            tableName: customer_account
            columnNames: email
            constraintName: uq_customer_email
```

The pipeline should include at least two scenarios:

- Valid data: the precondition passes, the changeset runs, and the constraint exists.
- Violating data: the precondition triggers HALT, the migration stops, and the pipeline fails; the release is not marked successful.

Precondition SQL must execute on the target DBMS and reflect accurate business semantics. A query passing on H2 does not guarantee identical results in production if NULL handling, collation, or data types differ.

### 8.1. Verifying Backfill Impact

When a migration transforms data, check the number of updated rows, remaining unmigrated rows, duplicates/orphans, and business invariants. Do not stop at confirming a row exists in **DATABASECHANGELOG**.

For large backfills, evaluate batch size, duration, locks, resumability, and idempotency. If pipeline tests only contain a few rows, supplement them with performance tests against realistic data volumes.

## 9. Previewing SQL in the Pipeline

Once changelog parsing and migration tests pass, run **status --verbose** and **update-sql** using the release configuration.

Example:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
```

The SQL preview should be archived as a pipeline artifact so reviewers can inspect it. Accompanying metadata should include the commit and artifact digest, root changelog, Liquibase version, DBMS/version and driver, target database/schema (without secrets), contexts/labels/parameters, preview timestamp, and pending changeset list.

### 9.1. Risk-Based SQL Review

Reviewers should pay close attention to:

- DROP TABLE, DROP COLUMN, truncate, or data deletion operations.
- ALTER TABLE operations that may rewrite or lock the table.
- Index creation on large tables.
- Full-table backfills and unbounded UPDATE statements.
- Adding NOT NULL, unique, or FK constraints when legacy data has not been checked.
- Data type changes that could truncate data or cause overflow.
- Stored procedures/functions with complex delimiters or bodies.
- SQL differences across DBMSs, contexts, or labels.
- Statement ordering and dependencies across changesets.

An SQL preview can be long. Group statements by changeset and require reviewers to acknowledge high-risk changes rather than only skimming the first and last lines.

### 9.2. SQL Previews Do Not Fully Predict Runtime Impact

A preview reveals the planned statements, but it cannot accurately predict lock duration, execution plans, WAL/redo log volume, temporary space usage, or impact on production workloads. For major changes, test against representative data volumes and assess the deployment window.

## 10. Contexts, Labels, DBMS, and Parameters Must Be Consistent

Liquibase can filter changesets by context, label, and DBMS. Preview and deploy pipelines must use the exact same filter set; otherwise, the reviewed SQL may differ from the executed SQL.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: DB-220-seed-reference-data
      author: platform-team
      context: test
      changes:
        - insert:
            tableName: account_status
            columns:
              - column:
                  name: code
                  value: TEST
```

If a production release uses the **production** context, the **test** changeset will not be selected. The pipeline should verify the selected changeset set per environment rather than relying on a single default preview.

Parameters can also alter schemas, object names, or data. Preview values must correspond to deployment values; never write secrets into SQL artifacts or logs. If a parameter varies by environment, record the parameter name and configuration source without exposing sensitive values.

### 10.1. dbms Filters Do Not Replace Per-Engine Testing

If a changelog contains a **dbms: postgresql** changeset, the PostgreSQL pipeline must verify that the changeset is selected. An H2 or MySQL pipeline may skip it. Each supported DBMS branch needs corresponding tests, and the manifest must explicitly specify the target engine.

## 11. Previewing Rollbacks and Assessing Recoverability

For reversible changes, use the rollback preview command appropriate for your Liquibase version and project rollback strategy, such as **rollback-sql** with a defined tag or milestone. Flag syntax must match the CLI version in use.

Rollback previews should be reviewed alongside update previews:

- Does every changeset have a rollback?
- Would rolling back lose new data written after the migration?
- Can the DBMS roll back DDL inside a transaction?
- Does the rollback depend on objects or data that were dropped?
- Is restoring from backup/PITR or applying a forward fix required instead of rollback?
- Is the previous application version compatible with the post-rollback schema?

Not every change is fully reversible. For instance, dropping a column deletes its data; rolling back recreates an empty column without restoring old values. The pipeline must document limitations and recovery procedures.

### 11.1. Testing Rollbacks on the Target DBMS

If rollback is an operational recovery option, test it on a disposable database running the same DBMS with representative data. Inspect schema, data, history, and application behavior after rollback. Never use H2 as proof of DDL rollback behavior on PostgreSQL, MySQL, Oracle, or SQL Server.

## 12. Protecting Credentials and Privileges in the Pipeline

Pipelines need database connectivity to read history, generate SQL previews, or execute migrations. Credentials must be managed through a secret store or CI secret mechanism:

- Never commit passwords to **liquibase.properties**, changelogs, or manifests.
- Never print command lines with expanded secrets to logs.
- Restrict secret read permissions by environment and job.
- Use a dedicated migration account with required privileges.
- Separate migration privileges from runtime privileges where appropriate.
- Rotate credentials and audit usage.
- Never publish SQL previews containing sensitive literals to public locations.

Example configuration file without secrets:

```properties
changeLogFile=db/changelog/db.changelog-master.yaml
driver=org.postgresql.Driver
defaultSchemaName=app
liquibaseSchemaName=app_metadata
```

The URL, username, and password are supplied by the pipeline's secret mechanism according to the CLI/runtime version. Do not assume all environment variable injection methods share identical syntax; verify how your Liquibase version binds properties and ensure values are not logged.

### 12.1. Privileges by Stage

| Stage | Appropriate Privileges |
|---|---|
| Parse/lint | No DB credentials required |
| **validate** | Depends on checks/resources; no DDL privileges granted |
| **status**/**update-sql** | Connect and read metadata privileges required |
| Migration integration test | DDL/DML privileges on the test DB |
| Production preview | Read history/metadata and connect privileges per policy |
| Production update | Approved migration account with required privileges |
| Application runtime | Minimal business privileges, usually no DDL |

Exact privileges depend on the DBMS, schema layout, and how Liquibase creates metadata. Test with a production-equivalent role to catch missing privileges before release.

## 13. Distinguishing Pull Request Pipelines from Release Pipelines

Not every step should run with production access during a pull request.

### 13.1. Pull Request

Pull requests should focus on safe, automated, repeatable checks:

- Parse/lint and **validate**.
- Check for edits to historical changesets.
- Build artifact.
- Run migration tests on an ephemeral DB.
- Fresh install and upgrade path tests.
- **update-sql** against the test database with accurate filters.
- Archive logs and SQL previews for reviewers.

Pull requests must not have write access to production. Use an isolated test database per run or per job so two pull requests cannot collide on the same schema.

### 13.2. Main/Release Pipeline

The release pipeline consumes the already-verified artifact:

1. Verify commit/digest and approvals.
2. Verify target database, Liquibase version, and filters.
3. Run **status --verbose**.
4. Generate **update-sql** using the exact artifact and configuration.
5. Compare the preview against the reviewed version if required by process.
6. Verify backup/restore readiness and maintenance window.
7. Run the migration using the approved account.
8. Run post-checks on history, schema, and data.
9. Only then allow application rollout or traffic shifting per deployment strategy.

### 13.3. Single Migration Job for Multiple Replicas

For multi-replica Spring Boot services, consider running a dedicated migration job before rollout instead of letting every replica execute migrations at startup. When **spring.liquibase.enabled** is disabled at runtime, the pipeline must ensure the migration job succeeds before the new application version rolls out.

Liquibase locks help coordinate multiple Liquibase processes targeting the same database, but they do not replace orchestration, approval gates, or control over scripts outside Liquibase.

## 14. Managing Artifacts and Verification Results

Each pipeline run should archive the evidence needed to reconstruct release decisions:

| Artifact | Contents |
|---|---|
| Changelog bundle | Built root changelog and included files |
| Build manifest | Commit, version, digest, Liquibase version |
| Validation report | Validate/lint results and tool versions |
| Migration test report | DBMS/version, baseline, test data, and results |
| SQL preview | Update SQL, and rollback SQL if applicable |
| Review record | Reviewer, decision, and identified risks |
| Deployment record | Environment, target database ID, timestamp, and outcome |
| Post-check report | History, schema/data assertions, and readiness |

Do not store credentials or personal data in artifacts. If an SQL preview contains sensitive data literals, review and apply redaction or access controls before archiving.

### 14.1. Comparing Preview with Deployed SQL

If the pipeline generates the preview in stage A and deploys in stage B, ensure both stages use the same changelog artifact, Liquibase version, DBMS/driver and configuration, root changelog, contexts/labels/parameters, and database history snapshot or corresponding target state.

If the database changed between preview and deployment, the pending changeset set may differ. The release job should re-run preflight checks immediately before update and require re-review if the SQL changed significantly.

## 15. Handling Pipeline Failures by Stage

| Failed Stage | Investigation | Action |
|---|---|---|
| Lint/parse | File, line/column, encoding, syntax | Fix changelog and re-run |
| **validate** | Includes, change types, properties, Liquibase version | Fix structure or align runtime versions |
| Build artifact | Missing resources, wrong path/case | Fix packaging and inspect artifact |
| Migration test | SQL, preconditions, constraints, permissions | Inspect DBMS/data and fix migration |
| **status**/preview | Wrong URL, filters, metadata, identity | Verify target and configuration |
| SQL review | Dangerous DDL, missing rollback, long duration | Redesign or add operational plan |
| Production update | Failed changeset, timeout, lock, partial apply | Halt rollout, inspect history and live schema |
| Post-check | History/schema/data mismatch | Keep release incomplete, investigate and recover |

If a production update fails, never blindly auto-retry. Earlier changesets may have already committed; some DDL statements trigger implicit commits or changesets may run non-transactionally. Inspect **DATABASECHANGELOG**, schema, and data before retrying.

### 15.1. Preserving History

Never delete **DATABASECHANGELOG** rows, edit **MD5SUM**, or mark a changeset as ran merely to turn the pipeline green. If a changeset has never been deployed, it can be fixed before release per team workflow. If it has already run in a shared environment, preserve historical identity/content and create a new changeset to remediate the outcome.

### 15.2. Locks After Aborted Jobs

If a pipeline is canceled while Liquibase is running, verify whether the process or session is still active before releasing locks. Use version-appropriate **list-locks**/**release-locks** commands only when certain the lock is orphaned. Never guess and update the lock table directly with raw SQL.

## 16. Example Verification Sequence with Liquibase CLI

Illustrative command sequence against a test database:

```bash
# 1. Validate changelog structure
liquibase validate

# 2. Inspect pending changesets
liquibase status --verbose

# 3. Generate SQL preview without updating the database
liquibase update-sql

# 4. Run migration against the test database
liquibase update

# 5. Verify history after execution
liquibase history
```

All commands must be invoked with consistent defaults/configuration appropriate for each stage. This example illustrates conceptual ordering; how URLs, credentials, contexts, labels, and properties are passed depends on your Liquibase CLI version and CI runner.

Do not run **update** against production during the pull request stage. The update command in this example is intended only for test databases or approved migration jobs.

### 16.1. Saving Output for Review

Pipelines can capture stdout/stderr and SQL previews as artifacts, provided they:

- Strip credentials and secrets.
- Record command and tool versions.
- Record DBMS and target environment.
- Link artifacts to commit/digest.
- Set appropriate retention policies.
- Avoid logging sensitive production data.

If a tool can print secrets inside exceptions or JDBC URLs, mask those values before storing output.

## 17. Integrating with Spring Boot

Spring Boot typically runs Liquibase during application context initialization when the dependency and auto-configuration are enabled.

Example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Two common patterns exist:

**Application runs migrations at startup:** simple for small environments or single instances. The pipeline must still validate and test before release; startup failure must block readiness.

**Dedicated migration job:** the pipeline runs Liquibase first, verifies schema state, and only then rolls out application replicas. Runtime profiles may disable Liquibase auto-run, but deployment dependencies must guarantee the migration job completes before rollout.

In both patterns, the changelog inside the artifact must match the exact tested version. Never let the pipeline preview one root changelog while the application boots with another.

## 18. Designing Clear Pass/Fail Criteria

A CI gate needs verifiable success criteria. Example:

| Gate | PASS When | FAIL When |
|---|---|---|
| Format | All files parse cleanly | Parser/linter reports errors |
| Liquibase validation | **validate** exits 0 and logs contain no errors | Validation or resource errors occur |
| Fresh install | Entire migration completes and schema assertions pass | Any changeset fails or schema is wrong |
| Upgrade | Old baseline upgrades and data assertions pass | Precondition, constraint, or backfill fails |
| SQL preview | Preview generated, matches expected changesets, and archived | Generation fails or target/filters are wrong |
| Review | Risks and recovery plan approved | Unresolved high-risk changes remain |
| Deploy | Liquibase update completes per release | Update fails or state is indeterminate |
| Post-check | History/schema/data/readiness pass | Any mandatory invariant fails |

Do not rely solely on exit codes if a tool can emit warnings or skip changesets. Inspect output, selected changesets, and critical assertions.

## 19. Pre-Release Checklist

- [ ] Root changelog and all includes belong to the exact built artifact.
- [ ] New changesets have stable ID/author/path; deployed changesets are not arbitrarily modified.
- [ ] XML/YAML/JSON/formatted SQL files passed appropriate parsers/linters.
- [ ] **liquibase validate** passed on the exact Liquibase version.
- [ ] Migration tests ran on the production DBMS or an equivalent engine.
- [ ] Fresh install and upgrades from supported baselines were tested.
- [ ] Test data covers edge cases related to preconditions, backfills, and constraints.
- [ ] **status --verbose** ran with the right database, contexts, labels, and parameters.
- [ ] **update-sql** was generated from the exact release artifact and configuration.
- [ ] SQL preview was reviewed, especially destructive DDL, indexes, and large backfills.
- [ ] Rollback preview/test or forward recovery strategy was evaluated.
- [ ] Credentials come from a secret store and never appear in logs or artifacts.
- [ ] Migration role has necessary privileges; runtime role holds minimal privileges.
- [ ] Timeouts, lock handling, and partial-apply recovery plans are in place.
- [ ] Preview and deploy use identical artifacts, filters, parameters, and Liquibase version.
- [ ] Production preflight re-ran immediately before update.
- [ ] Post-deployment checks verified DATABASECHANGELOG, schema, data, and application behavior.
- [ ] Rollout/traffic shifting happens only after migration and post-checks pass.

## 20. Hands-On Exercise: Building a Pipeline for a Liquibase Release

**Scenario:** customer-service is preparing to add a **status_code** column, backfill legacy rows, and create a foreign key to the **account_status** table. The team runs PostgreSQL in production and uses Spring Boot for the application.

### Step 1. Prepare the Changelog

Create staged changesets: add the nullable column, check/populate the reference table, backfill rows, verify data, and add the foreign key. Declare a precondition to halt if any invalid status codes remain.

### Step 2. Open the Pull Request

The pipeline runs parse/lint, Liquibase **validate**, resource checks, and builds the migration artifact. Record the commit SHA and digest to identify inputs.

### Step 3. Run Migration Integration Tests

Start an ephemeral PostgreSQL instance matching the production version. Run a fresh install and an upgrade from the prior release baseline. Verify schema, data, preconditions, constraints, and **DATABASECHANGELOG**.

### Step 4. Generate the SQL Preview

Run **status --verbose** and **update-sql** using the exact root changelog, contexts, labels, and parameters planned for release. Save the SQL preview as a review artifact.

### Step 5. Review and Check Rollback

Reviewers confirm changeset order, DDL, backfill behavior, locks, duration, and rollback feasibility. If safe rollback is not possible, document the forward fix/backup/PITR plan.

### Step 6. Approve the Release

Once the pull request is approved, publish the immutable artifact. The release job verifies the digest, target database, credentials, Liquibase version, and filters.

### Step 7. Preflight and Deploy

Re-run **status --verbose** and **update-sql** against the target to detect if history changed since preview. If the SQL differs from the reviewed version, stop and require re-review. Once authorized, run **update**.

### Step 8. Post-Deployment Verification

Reconcile changeset identities and checksums in **DATABASECHANGELOG**, confirm the column and foreign key exist, verify zero orphan rows remain, then roll out the application and verify readiness/smoke tests.

**Completion Criteria:** the pipeline distinguishes validation, execution testing, and SQL preview; every stage uses the same artifact/configuration; migrations were tested on PostgreSQL; SQL was human-reviewed; production updates only after preflight and post-checks confirm state.

**Conclusion:** A Liquibase CI/CD chain requires multiple layers of evidence. **validate** verifies the changelog, migration integration tests prove changesets work on the target DBMS and representative data, and **status --verbose** alongside **update-sql** reveal pending changesets and planned SQL. Use the same immutable artifact, filters/parameters, and Liquibase version from testing through deployment; archive previews for review, protect credentials, halt rollout on failure, and reconcile history/schema/data afterward. This turns database migration into an auditable, explainable, and traceable release step.
