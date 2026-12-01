# Executing Changes with update

In the **Validation and Updates** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the **update** command is the core operation that applies **unrecorded** Liquibase changesets to the target database. Learners need to understand not only how to invoke the command, but also how Liquibase determines pending changesets, validates checksums and preconditions, uses deployment locks, records history in DATABASECHANGELOG, handles errors, coordinates rollbacks, and protects multiple environments when integrated with Spring Boot or CI/CD.

The practical goal is **verified deployment**: the same changelog set is promoted from development to staging and then production, and on every run you know exactly which objects will change, which conditions must pass, which SQL may execute, and what evidence proves the outcome afterward.

> **Key takeaway:** `update` is not a command that "synchronizes the database with everything in the file" by automatically fixing every discrepancy. It processes eligible changesets according to the changelog and **the history of the target database itself**. If the schema was edited manually or an old changeset was modified, simply running update cannot be relied upon to heal every difference by default.

## 1. What problem does the update command solve?

In a versioned migration model, the development team stores changes in a changelog:

~~~text
db/changelog/db.changelog-master.yaml
    ├── changeset A: create table
    ├── changeset B: add column
    ├── changeset C: add constraint
    └── changeset D: update reference data
~~~

The target database maintains Liquibase history in the **DATABASECHANGELOG** table, typically storing ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM, and deployment order. When update is invoked, Liquibase compares the list of changesets in the changelog against the history table and processes pending changesets, taking into account filters and attributes such as runAlways/runOnChange.

| Status | Typical result when running update |
|---|---|
| New changeset, not yet recorded | Considered for execution if filters and conditions allow |
| Changeset already recorded EXECUTED, no rerun rule | Not executed again |
| Changeset recorded, but content modified | May trigger a checksum verification error |
| Changeset with runOnChange or runAlways | May re-execute according to the attribute's rules |
| Changeset excluded by context, label, or dbms | Not executed in that run |
| Changeset with failing precondition | Halts, warns, skips, or marks as ran depending on valid policy |

**Update is normally an incremental operation, not a database reset.** Once a changeset is successfully recorded, running the same command again normally does not duplicate that changeset's CREATE TABLE or INSERT operations. This is history-based continuation, not a guarantee that every SQL statement is inherently idempotent.

## 2. Components involved in an update run

Four components must be identified before running:

1. **Source changelog:** the root file and included child changelogs; defines change ordering.
2. **Connection configuration:** JDBC URL, driver, migration account, schema/catalog, and related parameters.
3. **Database history:** DATABASECHANGELOG contains the identity and status of recorded changesets.
4. **Coordination lock:** DATABASECHANGELOGLOCK coordinates Liquibase processes sharing the lock mechanism on a single database.

Conceptual diagram:

~~~text
                  Changelog + deployment config
                               |
                         liquibase update
                               |
                 Correct target database and schema?
                               |
                   Read DATABASECHANGELOG history
                               |
              Select unexecuted / re-runnable changesets
                               |
                Check filters, checksums, conditions
                               |
                    Execute eligible changes
                               |
                 Record status in DATABASECHANGELOG
                               |
                    Verify schema and data
~~~

This diagram illustrates **operational logic**, not a guarantee of internal function call order or lock acquisition order across all Liquibase versions. In actual execution, Liquibase may prepare changelogs, check errors, and coordinate locks in ways specific to the version and executor.

Especially important: **DATABASECHANGELOGLOCK does not lock all application queries**. It is a Liquibase migration coordination mechanism; whether an ALTER TABLE locks queries or blocks reads/writes depends on the DBMS and DDL type.

## 3. Complete changelog example for practicing update

Suppose an application managing deployment notices needs a `deployment_note` table with three fields: id, title, and state. Illustrative YAML changelog file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-deployment-note"
      author: "team-db"
      comment: "Create deployment note table"
      changes:
        - createTable:
            tableName: deployment_note
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_deployment_note
                    nullable: false
              - column:
                  name: title
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: deployment_note

  - changeSet:
      id: "20261119-002-add-deployment-state"
      author: "team-db"
      comment: "Add note state"
      changes:
        - addColumn:
            tableName: deployment_note
            columns:
              - column:
                  name: state
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            tableName: deployment_note
            columnName: state

  - changeSet:
      id: "20261119-003-insert-demo-note"
      author: "team-db"
      comment: "Insert sample data for test environment"
      contextFilter: "dev"
      changes:
        - insert:
            tableName: deployment_note
            columns:
              - column:
                  name: id
                  valueNumeric: 100
              - column:
                  name: title
                  value: "First deployment"
              - column:
                  name: state
                  value: "DRAFT"
      rollback:
        - delete:
            tableName: deployment_note
            where: "id = 100"
~~~

Key points:

- Each changeset has its own **id** and **author**; the changelog path completes the **ID + AUTHOR + FILENAME** identification key.
- Execution order is determined by the changelog, so the table is created before adding the column; the state column exists before INSERT uses it.
- The third changeset attaches contextFilter=dev for test illustration, **not** as a standalone production-grade safeguard. You must configure the command's context and enforce clear environment controls; for demo data, separate it or guard it further in the pipeline.
- Rollbacks in the example illustrate declaration syntax. DROP TABLE/DROP COLUMN/DELETE can cause data loss if the database is already in real use.
- Do not run this example against an existing production table. Use a fresh test database that can be dropped and restored.

If the project splits files, you can use **include** from the root changelog; verify include order and identifier paths when doing so. Do not rename or move deployed changelogs without controlling the impact on FILENAME in history.

## 4. Configuring the database properly before running

Liquibase needs to know at least:

- **Changelog file:** where the root changeset definitions live.
- **JDBC URL:** the specific target database, such as a development database.
- **Account and privileges:** permissions to read history, lock, execute DDL/DML, and write DATABASECHANGELOG.
- **Driver/DBMS:** a driver compatible with the target database.
- **Schema/catalog and changelog parameters:** if the project uses multiple schemas or environment-specific parameters.

Example **illustrative** Liquibase CLI config, where real credentials are supplied via a secret store or supported environment variables:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://localhost:5432/learning_dev
username=migration_user
~~~

Do not commit passwords into liquibase.properties or sample commands. When using the CLI, environment variable names and override behavior can depend on the Liquibase version; standardize a single official credential source and inspect the effective configuration before running.

The following example commands assume URL/username/password are properly supplied by runtime configuration:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

In production, **database and schema names must be verified independently of the config file name**. A file named prod.properties does not prove the current JDBC URL points to the intended production target. Use job config checks, DB privileges, host/database info, and read-only checks.

Do not confuse the **default schema for application objects** with the schema where Liquibase stores DATABASECHANGELOG/DATABASECHANGELOGLOCK when configured separately. If misconfigured, a migration may modify schema A while checking history in schema B, causing deployment state confusion.

## 5. Preflight before update: validate, status, update-sql

A standard workflow typically includes three checks before running update.

### 5.1. validate

~~~bash
liquibase validate
~~~

The validate command detects changelog structural errors, missing required attributes, duplicate changeset identifiers, and issues checkable by the Liquibase version. Depending on configuration and database state, checksum verification for already-executed changesets may also be reported during validation/deployment.

**Limitation:** a successful validate does not prove existing data satisfies adding UNIQUE/FK constraints, does not guarantee sufficient DDL privileges, and does not guarantee a DDL operation will not hold table locks for long.

### 5.2. status --verbose

~~~bash
liquibase status --verbose
~~~

The status command shows which changesets are pending for the connected database and applied filters. When DATABASECHANGELOG has no entries yet, eligible changesets are normally treated as undeployed. After a successful update, they normally drop off the pending list.

**Limitation:** status is not proof that the entire schema is valid; a table could have been manually dropped by a DBA after a changeset was recorded, yet Liquibase still retains the history row.

### 5.3. update-sql

~~~bash
liquibase update-sql
~~~

The update-sql command generates expected SQL for review without applying update's DDL/DML changes. Read the SQL generated for the exact DBMS to check schema names, table names, data types, operation order, and data-loss risks.

**Important limitation:** the expected SQL does not necessarily reflect every runtime condition in a continuously changing environment. Precondition evaluation, parameter substitution, or DBMS-specific SQL handling can be affected by Liquibase version, config, and DB state. Do not treat update-sql as an absolute guarantee that the subsequent update will succeed.

For production, validate, status, update-sql, and update must all use **the same artifact, changelog revision, connection, filters, and parameters**. If SQL was reviewed on staging while update targets production with different settings, review the differences for that exact target.

## 6. Running update with Liquibase CLI

Once checks pass and connection details are confirmed, invoke:

~~~bash
liquibase update
~~~

If the config does not declare the changelog file, specify it explicitly:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

In the development example in section 3, you can pass the matching context filter:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml   --context-filter=dev update
~~~

Command-line option syntax can vary across Liquibase versions. Check the actual version and `--context-filter`/`--label-filter` behavior rather than copying commands verbatim across incompatible releases.

After the command succeeds, inspect **execution output, history, and the actual schema**, not merely process exit code 0. You can run:

~~~bash
liquibase status --verbose
liquibase history
~~~

And query DATABASECHANGELOG directly (using a read-only account where appropriate):

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

If DATABASECHANGELOG resides in a separate schema, use the exact schema name or configure the matching search path. Do not assume the schema name is public.

### Is running update multiple times dangerous?

For ordinary changesets already recorded as EXECUTED with unchanged content, a subsequent update will not re-run them. However, that **does not mean calling update is always harmless**, because:

- New changesets may have been added to the changelog.
- Some changesets may have **runAlways** or **runOnChange**.
- A previous run may have failed midway; actual state may diverge from history.
- Connection details or schemas may have changed.
- Context/label changes may select a different set of changesets.
- A changeset previously marked MARK_RAN may not have created the object a log reader assumed existed.

Therefore, every update must be a scoped deployment operation with its own verification evidence.

## 7. Rules for identifying pending changesets

Liquibase identifies a changeset by the triplet:

~~~text
(ID, AUTHOR, FILENAME)
~~~

This triplet is compared against history in DATABASECHANGELOG. If a changelog file's physical path changes, the FILENAME used for identification may change. When reorganizing directories, consider **logicalFilePath** within the syntax/scope supported by your Liquibase version, and compare against stored history values.

Example:

~~~text
changes/001-customer.yaml : id=20261119-001, author=team-db
changes/002-order.yaml    : id=20261119-001, author=team-db
~~~

The two changes above may have distinct identities because FILENAME differs, yet reusing ids like this makes lookups harder. Choose unique, descriptive ids across the module whenever possible.

If an old recorded changeset is edited to a different id or author, Liquibase may treat it as a **new** changeset and attempt to re-run CREATE TABLE/ALTER TABLE. Never edit the id, author, FILENAME, or content of released changesets just to "tidy up" the changelog.

**Update does not sort changesets by numeric id or timestamp.** Primary ordering is determined by declaration position and include/includeAll mechanics. An id like 20261119-999 does not automatically run after 20261120-001 if files are loaded in a different order.

## 8. Filters: context, label, and DBMS

Not every changeset in a changelog needs to run on every database. Liquibase supports:

- **contextFilter:** groups changesets by deployment context, such as dev/test/prod or features.
- **labels:** tags changesets for selection via label filters.
- **dbms:** restricts a changeset to specific database management systems.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-test-seed"
      author: "team-db"
      contextFilter: "dev"
      labels: "test-data"
      changes:
        - insert:
            tableName: deployment_note
            columns:
              - column:
                  name: id
                  valueNumeric: 200
              - column:
                  name: title
                  value: "Development only"
~~~

Exercise great caution: **do not treat merely setting contextFilter=dev as an automatic security barrier preventing execution in production**. Selection rules when callers omit filters or combine context/label operators may differ from intuition. To protect against demo data, combine explicit filter configuration, environment checks, proper changelog separation, and pipeline approval gates.

When reviewing update-sql and running update, use **the exact same context/label filters**. A changeset skipped as pending because it was filtered out this time can still be picked up in a later run with different filters. Filters are not a substitute for database privilege restrictions.

## 9. Preconditions and how they change update decisions

Preconditions verify assumptions before running a changeset. For example, requiring `deployment_note` to exist before adding a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-add-owner-column"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: deployment_note
      changes:
        - addColumn:
            tableName: deployment_note
            columns:
              - column:
                  name: owner_code
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: deployment_note
            columnName: owner_code
~~~

There are two issue categories:

- **Fail:** the check ran, and the result did not satisfy the condition, e.g., the table does not exist.
- **Error:** an error occurred while evaluating the check, e.g., unable to read metadata or invalid check SQL.

Behavior table at the changeset level:

| Policy | Typical effect |
|---|---|
| HALT | Stops deployment when condition fails or errors accordingly |
| WARN | Logs a warning and continues per policy semantics |
| CONTINUE | Skips the changeset on the current run without marking it as executed |
| MARK_RAN | Does not execute changes, yet records the changeset as processed with the corresponding EXECTYPE |

**CONTINUE and MARK_RAN apply only to changeset-level preconditions**; do not place them arbitrarily in changelog-level preconditions. Distinguish onFail from onError and verify Liquibase version support.

MARK_RAN can be reasonable in a baseline workflow where objects/data are verified to be truly accurate, but should never be used simply because of a "table already exists" error. If an identically named object is missing columns, marking it as ran masks schema drift and causes later changesets to fail in hard-to-diagnose ways.

## 10. Checksums: why editing an old changeset can block update

Liquibase stores **MD5SUM** alongside history to detect changes to a changeset's content. Once a changeset has deployed, editing its changes, SQL, or certain attributes can make the recomputed checksum mismatch history.

For example, a changeset previously created column state as VARCHAR(24). Later, someone edits it directly to VARCHAR(50) under the same id/author/filename. On a database where it already ran:

- The original physical change was already applied.
- The new changelog describes something different from what ran.
- Liquibase may raise a checksum error rather than running ALTER COLUMN automatically.

The usually correct approach:

1. Inspect source diff and MD5SUM/release records.
2. Restore the already-executed changeset to its original content.
3. Write a **new changeset** to alter state length from 24 to 50.
4. Run validate/status/update-sql, then update across environments.

Do not treat **clear-checksums**, **validCheckSum**, or hand-editing DATABASECHANGELOG as the first resort when update is blocked. Those mechanisms have legitimate uses in specific cases, yet can obscure the fact that the changelog and real schema have diverged.

### runOnChange and runAlways

Some changesets are intentionally designed to re-run:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-create-summary-view"
      author: "team-db"
      runOnChange: true
      changes:
        - createView:
            viewName: v_deployment_note_summary
            replaceIfExists: true
            selectQuery: |
              SELECT state, COUNT(*) AS total
              FROM deployment_note
              GROUP BY state
~~~

This example is better suited to replaceable views than to non-idempotent DDL/DML. Verify DBMS support for replacing views and the re-runnability of this change type.

**runOnChange** can cause a changeset to re-run when content changes according to checksum rules; **runAlways** runs the changeset on every changelog evaluation under matching conditions. Never use these attributes as a way to force Liquibase to reapply an addColumn or INSERT migration that already ran and could duplicate data.

## 11. DATABASECHANGELOGLOCK and concurrent execution

Multiple processes may attempt to execute Liquibase against a single database:

~~~text
CI/CD job A    ──┐
                 ├── Liquibase ──> same database
Spring Boot B  ──┘
~~~

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate when multiple Liquibase processes attempt to run migrations concurrently. One process holds the lock while others wait or fail depending on configuration/timeout.

Benefits:

- Reduces the risk of two Liquibase processes concurrently picking up the same pending changesets.
- Preserves sequential ordering of Liquibase history updates.
- Supports deployments across multiple instances or jobs, though it is not a full application release mechanism.

Limitations:

- The Liquibase lock does not stop a DBA from running SQL outside Liquibase.
- It does not prevent application tables from being locked by ALTER TABLE or CREATE INDEX.
- It does not automatically make two application versions compatible when renaming/dropping columns.
- If a process is abruptly killed, lock state may need investigation; never force-release the lock while a migration process is still actively executing.

When encountering "could not acquire change log lock," check running jobs, connections, logs, lock owner, and lock acquisition timestamp. Only consider **release-locks** after confirming no valid Liquibase process is still deploying. Releasing the lock does not fix partial schema changes.

## 12. Transactions, runInTransaction, and partial DDL

Liquibase normally executes a changeset inside a transaction when **runInTransaction** is enabled and supported by the DBMS/driver. This gives steps within a single changeset a chance to succeed or roll back together.

However, DBMSs differ significantly:

- Some DDL statements execute inside transactions and can roll back.
- Some DDL statements trigger implicit commits or are unsupported inside transactions.
- CREATE INDEX CONCURRENTLY on PostgreSQL has specific transaction rules.
- Large data operations can hold locks and transaction logs for extended periods.
- A multi-statement changeset can fail after earlier operations already took effect if the DBMS does not guarantee atomic DDL.

For changes requiring non-transactional execution, some changesets may need:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-021-special-ddl"
      author: "team-db"
      runInTransaction: false
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_deployment_note_title
              ON deployment_note(title);
      rollback:
        - sql:
            sql: |
              DROP INDEX CONCURRENTLY ix_deployment_note_title;
~~~

This is a **PostgreSQL example to illustrate transaction requirements**, not a configuration to copy verbatim for every database or Liquibase version. Test how Liquibase/the driver handles the statement and evaluate the risk of disabling transactions before production. For a multi-statement changeset with runInTransaction=false, partial application can occur on failure.

**Do not treat changeset, transaction, and update run as identical atomic boundaries.** An update command spanning multiple changesets normally does not mean every change from A through Z automatically rolls back if Z fails.

## 13. How does a mid-run failure affect the next update?

Suppose a fresh database has a changelog with three changesets A, B, and C:

~~~text
A: createTable       -> succeeded
B: addColumn         -> succeeded
C: addForeignKey     -> failed due to orphaned data
~~~

What can happen:

- A and B are recorded in DATABASECHANGELOG.
- C is not recorded as succeeded.
- C's changes may have rolled back, or partial DDL may exist depending on DBMS/transactions.
- The application may not yet be compatible with the new schema.
- Re-running update processes pending changesets based on history at that time, **not necessarily re-running A and B**.

Remediation workflow:

1. **Stop automatic retries** until schema state is clear.
2. Read logs and identify the first failing changeset.
3. Inspect DATABASECHANGELOG to see which changesets were recorded.
4. Inspect actual target database metadata/data, especially where C may have partially applied.
5. Identify root cause: data, privileges, syntax, out-of-band state, timeout, or transaction behavior.
6. Create a reviewed forward-fix changeset or recovery plan; do not arbitrarily edit executed changesets.
7. Re-run validate, status, and update-sql against the same database and configuration.
8. Retry update only once state is clear and approved.

For example, if a foreign key fails because a child table contains unreferenced keys, clean/map the data or adjust the migration accordingly. Never delete transactional rows just to make an FK succeed without a business decision.

**The update command does not automatically roll back all changesets that succeeded prior to an error.** An independent rollback or forward-fix strategy is required.

## 14. Update vs. rollback and scoped updates

Distinguish the command groups:

| Command / command group | Purpose |
|---|---|
| validate | Validates changelog syntax/rules within tool capabilities |
| status | Lists pending changesets for the current database |
| update-sql | Generates expected update SQL for review |
| update | Executes unexecuted/eligible changesets |
| rollback | Reverts changesets to a target point or strategy |
| history | Views Liquibase deployment history |
| update-count/update-to-tag (when supported) | Limits update scope by count or tag milestone |

**Rollback does not happen automatically just because update fails.** It must be designed, tested, and executed separately. Some change types support automatic rollback; custom SQL and data modifications may require explicit rollback definitions.

Count-based or tag-based update commands can be useful for controlling a subset of a changelog, yet syntax and behavior vary by Liquibase version. Understand the stopping point and how changesets are filtered, especially when using includeAll, contexts, or labels. Never apply a pre-guessed changeset count without checking status and generated SQL for that exact database.

When executing rollback, verify **dependency order, running code versions, generated data, and changelog parameter values**. For instance, a dropColumn rollback can erase data written by the application after a successful update.

## 15. Reading DATABASECHANGELOG to verify results

DATABASECHANGELOG is **Liquibase's recorded history**, not a full copy of DBMS structure. Common EXECTYPE values:

| EXECTYPE | Practical interpretation |
|---|---|
| EXECUTED | Changeset was executed and recorded per Liquibase rules |
| RERAN | Changeset was re-executed per matching configuration |
| MARK_RAN | Changeset was marked as ran without executing its changes during that recording |

Do not conclude that all columns/tables exist accurately solely because EXECTYPE=EXECUTED appears. Out-of-band SQL changes may have occurred afterward, or the DBMS may have handled certain DDL differently than expected.

Example query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED,
    MD5SUM
FROM DATABASECHANGELOG
WHERE ID LIKE '20261119-%'
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Then inspect the actual schema via DBMS metadata and data queries:

~~~sql
-- PostgreSQL example: verify table columns after update.
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'deployment_note'
ORDER BY ordinal_position;
~~~

The SQL above illustrates PostgreSQL when the table is in public; if your migration uses an app schema or another DBMS, adjust the filter/catalog accordingly.

If DATABASECHANGELOG reflects a change yet the table is wrong, that is a signal to investigate **schema drift**, rather than deleting history rows or forcing the changeset to re-run.

## 16. Configuring update in Spring Boot

Spring Boot can run Liquibase via application integration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

This is a **Spring Boot configuration** example, not a CLI liquibase.properties file. Spring Boot resolves placeholders `${DB_URL}`, `${DB_USERNAME}`, `${DB_PASSWORD}` through its externalized configuration mechanism, while Liquibase uses the configured datasource and changelog.

On application startup, the Liquibase integration can run update before the application serves traffic. The advantage is that schema migrations travel with the application artifact, though note:

- If startup migration fails, the application may fail to start.
- With multiple instances, DATABASECHANGELOGLOCK prevents concurrent Liquibase deployments, yet can increase startup latency and does not replace release coordination.
- An older instance still serving requests may be incompatible with the new schema, especially when renaming or dropping columns.
- Liquibase configuration can use a dedicated datasource via appropriate Spring Boot properties; verify it does not accidentally point to a different database.
- For production and high-risk migrations, many teams choose to run a standalone Liquibase job in the pipeline before routing traffic to new application instances.

Startup Liquibase can be disabled in a separately managed profile using the corresponding property, provided migrations are then executed by an official job. Never let both startup migrations and pipeline migrations auto-deploy without clear ownership rules.

### Managing schemas and parameters in Spring Boot

If changesets require property substitution, parameters can be passed via:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    parameters:
      appSchema: ${APP_SCHEMA}
~~~

When doing so, verify that APP_SCHEMA matches the target database and stays consistent across generated SQL, update, and rollback. Schema-name parameters are not an authorization mechanism: the migration account must still hold only necessary privileges.

## 17. CI/CD pipeline: gated update

A typical deployment workflow:

~~~text
Build artifact and freeze changelog revision
       |
Format check / validate
       |
Test migration on representative database
       |
Inspect pending changesets and generate update-sql
       |
Review SQL, data, privileges, lock duration, rollback
       |
Environment-specific approval
       |
Run update via an authorized migration job
       |
Reconcile DATABASECHANGELOG + actual schema/data
       |
Deploy / route traffic to compatible application version
~~~

**Illustrative** shell pipeline example once connections and secrets are securely injected:

~~~bash
set -e

liquibase validate
liquibase status --verbose
liquibase update-sql

# Approval gate and target database verification must sit outside this snippet.
liquibase update

liquibase status --verbose
liquibase history
~~~

In production, never put commands in a script and treat that alone as a review. Establish checks on the **actual generated SQL**, sign-off by responsible owners, and archival of the artifact, results, and commit/changelog revision for each run.

A robust pipeline should:

1. Verify target environment via system name and readable DB details.
2. Block accidental production deploys from unauthorized branches.
3. Inject credentials from a secret manager without printing secrets to console.
4. Ensure only one job has migration authority for a given database at a time.
5. Ensure validate/status/update-sql/update use the same artifact and filters.
6. Halt immediately on checksum mismatches, schema drift, or failing data preconditions.
7. Control breaking changes using expand–migrate–contract.
8. Archive reviewed SQL evidence and DATABASECHANGELOG history.
9. Have rollback or forward-fix procedures, backups, and incident runbooks.
10. Avoid infinite auto-retries if a job fails mid-migration.

## 18. Multi-environment deployment without editing changelogs

The same changelog can have different states on each database:

| Environment | Example state |
|---|---|
| Development | Changesets A, B, C already ran |
| Staging | Changesets A, B already ran; C pending |
| Production | Only A ran; B, C pending |

When running update on staging, Liquibase relies on staging's DATABASECHANGELOG. When running on production, it relies on production's history; the two environments **do not share history merely because they share a Git repo**.

Keep released changesets immutable across environments. Changing id, author, filename, column names, or SQL of an old changeset between staging and production breaks reproducibility and can trigger checksum errors.

When DBMS-specific SQL or environment-specific seeds are needed, use controlled filters and changelog parameters while verifying **both SQL correctness and data state**. Never build production by arbitrarily restoring a development dump and assuming DATABASECHANGELOG will be valid.

Core conditions for reliable promotion:

- Matching Liquibase/extension versions.
- Same reviewed changelog commit or artifact.
- Accurate environment JDBC URL/schema/credentials.
- Explicitly declared and verified context/label/dbms filters.
- Baseline schema compatible with pending changesets.
- Any data differences that could affect preconditions or constraints resolved beforehand.

## 19. Changes requiring extra caution during update

Not all changesets carry the same risk. Before running update, classify them:

| Operation | Risk | Control approach |
|---|---|---|
| createTable new table | Name collision or wrong privilege/schema | Check table does not exist and verify target schema |
| addColumn nullable | DDL/lock impact, app mapping | Assess application version and DBMS |
| addColumn NOT NULL with existing data | Existing rows lack valid values | Expand, backfill, then tighten constraint |
| addUniqueConstraint | Duplicate data causes failure | Query for duplicates before update |
| addForeignKeyConstraint | Orphaned reference data | Check data integrity and migration order |
| createIndex large table | Locks, disk usage, replication lag | Benchmark duration, consider online/concurrent |
| renameTable/renameColumn | Old/new apps incompatible | Design rolling deploy or maintenance window |
| dropColumn/dropTable | Data loss and broken contract | Backup, confirm zero consumers, rollback plan |
| Bulk update/delete data | Long locks, data loss, large logs | Batching, checkpoints, audit, and forward fix |
| Seed reference data | Key collision or code semantic drift | Stable codes, UNIQUE/FK, and new versioned changesets |

Not every large data change belongs inside a single update changeset. For multi-million-row backfills, it may be better to run a separate data job with checkpoints, observability, and safe reruns. Liquibase still manages schema/constraint milestones while the data job executes batched transformations under coordinated control.

## 20. Troubleshooting update issues

| Symptom | Possible causes | Investigation path |
|---|---|---|
| Could not acquire change log lock | Another job holds lock or stale lock not released | Check processes, lock owner, and DB state; never force unlock while a job is running |
| Checksum validation failed | Executed changeset edited, or config/content affecting checksum changed | Compare history and Git; keep old changeset, create new changeset |
| Relation/table already exists | Object created outside Liquibase or changeset identified as new | Compare schema, ID/AUTHOR/FILENAME, and DATABASECHANGELOG |
| Column already exists | Manual alter or partial migration applied | Check metadata and preconditions; do not arbitrarily MARK_RAN |
| Permission denied | Migration account lacks DDL or schema/history privileges | Check roles/grants on target database |
| SQL syntax error | DBMS lacks change type/SQL support, delimiter or driver difference | Read generated SQL and DBMS/driver versions |
| FK/UNIQUE creation failed | Existing data violates constraint | Check duplicates/orphans, plan data cleanup |
| Command succeeded but app fails | New schema incompatible with running app | Check deploy order, ORM, native SQL, and consumers |
| Update hangs or takes too long | DDL lock, long transaction, index scan, or large data | Inspect locks, query plans, duration, and timeouts |
| Unexpected changesets | Wrong URL/schema, changelog, context/label, or renamed filename | Reconcile job inputs and DB history |
| Status no longer pending but schema missing | Drift from out-of-band edits or MARK_RAN | Read EXECTYPE, metadata, queries, and plan forward fix |
| Job fails yet some tables changed | Non-atomic DDL rollback or earlier changesets committed | Identify each recorded changeset and physical impact |

When errors occur, distinguish **connection errors**, **changelog parse/validation errors**, **state/identifier errors**, **data errors**, **SQL/DBMS errors**, and **application-version coordination errors**. Never edit DATABASECHANGELOG directly just to turn a pipeline green before addressing the root cause.

## 21. Practice exercise: running update and checking the changeset lifecycle

**Context:** you have a fresh PostgreSQL test database, privileges to create tables, and the three-changeset changelog from section 3. The goal is to observe an initial update, a repeat update, and behavior when adding new source changes.

### Part A — Initial run

1. Create a dedicated test database or schema following authorized procedures.
2. Configure connection and root changelog; confirm username, database, and default schema.
3. Run validate and check for structural errors.
4. Run status --verbose to see pending changesets for the selected context.
5. Run update-sql and verify order: CREATE TABLE, ADD COLUMN, conditional INSERT for the right environment.
6. Run update on the test database.
7. Query DATABASECHANGELOG to inspect ID, AUTHOR, FILENAME, EXECTYPE, and MD5SUM.
8. Verify the deployment_note table, state column, and demo row if the matching context was selected.

### Part B — Second run

1. Keep the changelog and configuration unchanged.
2. Run status --verbose; ordinary recorded changesets should no longer be pending.
3. Run update a second time.
4. Verify no extra tables/columns were created and the demo row was not duplicated.
5. Inspect DATABASECHANGELOG to understand how history prevented re-execution.

### Part C — Adding a new changeset

Instead of editing changeset 002, append:

~~~yaml
  - changeSet:
      id: "20261120-001-add-created-by"
      author: "team-db"
      changes:
        - addColumn:
            tableName: deployment_note
            columns:
              - column:
                  name: created_by
                  type: VARCHAR(50)
      rollback:
        - dropColumn:
            tableName: deployment_note
            columnName: created_by
~~~

This snippet is a new entry appended to **the same databaseChangeLog list**, not a standalone YAML changelog. Next:

1. Run validate/status and confirm **only the new changeset** is pending.
2. Run update-sql; confirm expected SQL only adds created_by.
3. Run update and verify the table and history.
4. Do not modify id, author, or content of previously executed old changesets.

### Part D — Controlled error testing

**Strictly on a recoverable learning database**, try editing the column type of an already-recorded changeset in source, then run validate or update depending on version to observe the checksum reaction. **Do not delete or edit DATABASECHANGELOG** to bypass the error. Revert the old changeset and write a new changeset describing the intended change.

Another experiment: create a new changeset attempting to add a constraint violated by existing data. Observe that update can fail after earlier changesets were already recorded. Use history and metadata to understand the state rather than retrying repeatedly.

### Self-check questions

- Why does a second update normally not re-run createTable? **Because Liquibase identifies recorded changesets by ID, AUTHOR, and FILENAME.**
- Why is update-sql helpful yet insufficient for production? **Because runtime conditions, data, privileges, and concurrent changes can still alter outcomes.**
- Does DATABASECHANGELOGLOCK block all clients from modifying the database? **No.** It coordinates Liquibase processes and does not replace DDL locks or privilege policies.
- If changeset C fails after A/B succeed, does update automatically roll back A/B? **Not by default.**
- Why must you not change the content of already-executed changesets? **For history, checksum integrity, and cross-environment reproducibility.**
- When adding a column in production, what should happen before update? **Verify connection, validate, status, expected SQL, data/dependencies, privileges, rollback plan, and application compatibility.**

## 22. Pre- and post-update checklist

**Before running:**

- [ ] Changelog read from the exact release commit/artifact.
- [ ] SERVICE_NAME and module scope clearly understood; only release changesets selected.
- [ ] URL, DBMS, database, schema, user, and privileges confirmed.
- [ ] Credentials sourced securely without exposure in source or logs.
- [ ] Contexts, labels, dbms, and changelog parameters explicitly set and verified.
- [ ] No edits to id/author/filename/content of already-executed changesets.
- [ ] Ran validate and inspected status --verbose.
- [ ] Reviewed update-sql with the exact configuration/DBMS.
- [ ] Checked existing data state before FK/UNIQUE/NOT NULL constraints.
- [ ] Evaluated DDL locks, runtime duration, and transaction/rollback capabilities.
- [ ] Coordinated application versions to prevent breaking changes.
- [ ] Identified which job has migration authority and the locking/coordination mechanism.
- [ ] Prepared rollback or forward-fix plan, plus backup if the change can destroy data.

**After running:**

- [ ] Checked exit code, logs, and which changesets were actually processed.
- [ ] DATABASECHANGELOG has matching ID/AUTHOR/FILENAME, EXECTYPE, and MD5SUM.
- [ ] Verified actual schema and data; did not rely on history alone.
- [ ] Confirmed no out-of-scope changesets ran.
- [ ] Ran smoke tests or integration tests for application code using the new schema.
- [ ] Dependent jobs, reports, APIs, or services continue operating properly.
- [ ] Archived release evidence and non-sensitive parameters.
- [ ] On error, inspected partial state before deciding to retry or roll back.

**Conclusion:** `liquibase update` is a history-aware change execution step, not merely a SQL runner. Safety comes from understanding **which changesets are pending**, verifying the exact target database, reviewing SQL and preconditions, managing locks and transactions, keeping released changesets immutable, and verifying outcomes using both DATABASECHANGELOG and actual schema/data. When integrating update into Spring Boot or CI/CD, treat it as an independent release step equipped with gates, monitoring, and an appropriate rollback or forward-fix plan.
