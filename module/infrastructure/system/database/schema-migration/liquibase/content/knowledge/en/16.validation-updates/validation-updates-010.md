# Standardizing Pre- and Post-Update Verification Chains with Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Validation and Updates** chapter builds a repeatable control workflow for **every Liquibase update run**: pre-run verification, change preview, monitored execution, outcome reconciliation, and deployment evidence archiving.

What needs standardization is not just a handful of commands. A reliable update run must answer six questions: **Which exact database is being modified?** **Which changelog is about to be applied?** **Do existing schema and data satisfy assumptions?** **Is the expected SQL acceptable?** **After execution, has the database reached the expected state?** **On failure, can applied vs. unapplied parts be distinguished for recovery?**

The goal is turning those questions into **gates** with PASS/FAIL outcomes, clear ownership, stopping criteria, and evidence. Examples use PostgreSQL and the Liquibase CLI; concepts apply to other DBMSs by adapting SQL, privileges, DDL transactionality, and commands to the actual Liquibase version.

## 1. Distinguishing pre-, during-, and post-update checks

A deployment can be divided into five phases:

~~~text
[1] Identify target + snapshot state
        |
        v
[2] Validate changelog + data conditions + preview SQL
        |
        v
    PRE GATE: allow update?
        |
   PASS | FAIL ---> HALT, investigate, never auto-skip
        v
[3] Liquibase update (monitor logs/locks/errors)
        |
        v
[4] Verify history + schema + data + application
        |
        v
    POST GATE: reached expected state?
        |
   PASS | FAIL ---> ISOLATE, RECONCILE, ROLLBACK/FORWARD-FIX
        v
[5] Archive evidence, authorize next release step
~~~

**Preflight** covers steps before modifying anything: identifying the database, privileges, tool version, Liquibase history, current data, and expected SQL. **Runtime monitoring** observes execution: logs, duration, locks, timeouts, and errors. **Postflight** verifies postconditions after update rather than relying solely on exit code. A pipeline that merely runs update and prints "SUCCESS" lacks sufficient evidence that schema and data are correct.

Preconditions inside a changelog are part of preflight at the moment Liquibase evaluates a changeset, yet cannot replace full pre- and post-checks. For example, a **tableExists** precondition does not assert that the table has the expected constraints, indexes, or data.

### Foundational principles

- Each release uses **one reviewed changelog set** with an identified commit or artifact ID; never edit already-deployed changesets in shared environments.
- Checks must run against **the exact target database/schema**, with contexts, labels, and parameters matching the real update.
- Every check must have **explicit expectations**: zero errors detected, expected object counts, data values, application startup, and read/write capability.
- When a mandatory check fails, **halt** instead of manually editing DATABASECHANGELOG, clearing checksums, using MARK_RAN, or stripping preconditions just to turn the pipeline green.
- If a change started and failed, **reconcile actual state before re-running**; never assume all DDL rolled back atomically.

## 2. Defining standard inputs for a deployment run

Before invoking Liquibase, the team should describe the deployment with traceable metadata:

| Field | Example | Control purpose |
|---|---|---|
| Release/artifact ID | customer-service build 2026.11.19.1 | Know which code and changelog are used |
| Changelog commit | Git SHA of the reviewed version | Prevent file changes between preview and update |
| DBMS/version | PostgreSQL 16 | Assess syntax and transactional DDL |
| Target database/schema | customer_db / public | Avoid running against the wrong environment |
| Changelog root | db/changelog/db.changelog-master.yaml | Establish one clear migration entry point |
| Contexts/labels | Environment-specific values | Determine which changesets get selected |
| Liquibase/JDBC version | Version pinned in CI image | Minimize behavior/checksum differences |
| Migration account | customer_migrator | DDL privileges, distinct from runtime app account |
| Backup/recoverability | Verified snapshot or PITR | Ensure recovery path for risky changes |
| Approver/approval gate | CI/CD gate | Control production and high-risk changes |

Sensitive values such as passwords, tokens, or URLs containing credentials must never be committed or logged. Verification results may need to record database/schema/host for target identification, yet never publish secret connection details in broadly accessible artifacts.

A multi-environment workflow should promote **the exact same reviewed changelog** from test to staging and production. Connections, secrets, and contexts/labels may differ intentionally; differences must be declared and controlled rather than editing old changesets' SQL per environment.

## 3. First gate: confirming the right database and access privileges

The most dangerous error is applying a valid changelog to **the wrong database**. Before reading schema state, verify the connection target using the exact session or an equivalent query used by the pipeline.

PostgreSQL example:

~~~sql
SELECT
    current_database() AS db_name,
    current_schema() AS current_schema,
    current_user AS connected_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    current_setting('server_version') AS server_version;
~~~

This query identifies the database, role, default schema, and server details under appropriate connection conditions. When connecting through proxies, Unix sockets, or managed services, some fields may be NULL or not correspond directly to the configured hostname; therefore compare against **trusted environment identities** of the deployment system rather than a single value.

The migration account needs sufficient privileges for upcoming change types and for Liquibase to manage metadata tables. Never use superuser routinely just to avoid permission errors. Separate the migration account from the application runtime account: runtime needs no table-create/drop privileges if Liquibase manages all schema changes.

**Stopping criteria:** database/schema/role does not match the approved target; server cannot be identified; or privileges are insufficient for the reviewed change. Never "quick-fix" by swapping URLs or escalating privileges mid-pipeline without re-reviewing scope.

## 4. Preflight gate: checking Liquibase state and changelog

Before update, reconcile three sources of truth:

1. **Changelog in artifact:** the set of changesets to apply and their reviewed definitions.
2. **DATABASECHANGELOG:** history recorded in the target database.
3. **Actual schema/data:** existing objects and data rows.

Any single source alone is insufficient. For example, DATABASECHANGELOG has a row for an index-creation changeset, yet the index was dropped via manual SQL; Liquibase may still consider the changeset executed. Conversely, a table exists without a history row, signaling a manual migration or partial run.

### Common Liquibase commands

Once changelog, JDBC driver, URL, and credentials are properly configured, a sample CLI sequence is:

~~~shell
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **liquibase --version:** confirms the active tool version, helpful when multiple machines carry different versions.
- **validate:** checks changelog structure, certain attributes/references, and validity rules Liquibase can verify; can detect history/checksum issues. **PASS does not prove SQL will always run on the real database.**
- **status --verbose:** helps see which changesets are not yet recorded as applied; formatting may depend on version and changeset types.
- **update-sql:** generates expected SQL for update without applying changes. Useful for review, yet does not fully simulate all runtime effects, locks, concurrent data, or preconditions in all modes.

**Depending on the Liquibase CLI version, command forms/options may differ**, such as global parameters, context filters, or option ordering. Pin and check the syntax of your organization's active version. Crucially, use the exact same target parameters and filters across validate, status, preview, and update.

On a database that has never run Liquibase, **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK** may not exist yet. Missing metadata tables at initial setup is not automatically an error. Conversely, on an already-managed database, unexpected disappearance of these tables requires investigation rather than recreating history from scratch.

## 5. Preflight gate: migration-specific data and schema checks

**validate** cannot anticipate every business assumption. Each release must add checks tailored to the change being deployed, ideally using SQL queries with clear outputs.

Suppose you are about to change **customer.status** from nullable to NOT NULL. Verify the table/column exists, zero NULL rows remain, and current writers will not keep inserting NULLs.

Before migration, inspect PostgreSQL structure:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
  AND column_name = 'status';
~~~

And check data:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM public.customer
WHERE status IS NULL;
~~~

**Expected:** the schema query returns exactly one row for the target column, and **null_status_count = 0** before adding NOT NULL. If NULLs remain, run an appropriate backfill step first. Verify whether older application versions can still write NULL during rollout; counting 0 at one instant **does not** prevent new NULLs from arriving later.

Similarly, before:

- **Adding UNIQUE:** query for duplicate records across the column set, respecting DBMS NULL/collation rules.
- **Adding FOREIGN KEY:** find orphaned child records lacking a valid parent.
- **Dropping columns/tables:** check application code, views, jobs, triggers, and live app versions still depending on them.
- **Adding a large index:** check existing data, colliding index names, locks, table size, and resources.
- **Changing data types:** check unconvertible values, length limits, overflow, or precision truncation.
- **Backfilling:** estimate row counts, batch sizes, duration, idempotency, and retry strategy.

Every preflight check should specify **query + expectedResult + action on FAIL**, rather than storing a query without pass criteria.

## 6. Embedding critical conditions into changesets via preconditions

External SQL checks help CI decide whether to allow update, while **preConditions** inside the changelog guard assumptions **right before Liquibase executes a changeset**.

Example PostgreSQL changeset requiring the customer table and status column to exist with zero NULLs before adding the constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-customer-status-not-null
      author: database-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - onFailMessage: "Remaining NULL customer.status rows or missing required schema"
        - onErrorMessage: "Unable to verify customer.status"
        - tableExists:
            schemaName: public
            tableName: customer
        - columnExists:
            schemaName: public
            tableName: customer
            columnName: status
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM public.customer
              WHERE status IS NULL
      changes:
        - addNotNullConstraint:
            schemaName: public
            tableName: customer
            columnName: status
            columnDataType: varchar(30)
      rollback:
        - dropNotNullConstraint:
            schemaName: public
            tableName: customer
            columnName: status
            columnDataType: varchar(30)
~~~

Two failure branches explained:

- **onFail: HALT:** evaluation succeeded yet returned false (e.g., COUNT(*) non-zero); migration stops rather than forcing a constraint onto invalid data.
- **onError: HALT:** evaluation itself errored (e.g., bad SQL or insufficient query privileges); migration also stops because safety cannot be confirmed.

Preconditions do not handle errors raised inside the **changes** section. Even when COUNT(*) was 0 during the check, a concurrent writer can insert a NULL row before DDL runs; the database can still reject the constraint. Concurrent write control, application rollout ordering, and post-migration checks remain mandatory.

Never default to **MARK_RAN** or **CONTINUE** just to skip unmet conditions. MARK_RAN records the changeset as processed without running changes; CONTINUE skips it for later evaluation. They only make sense when the business and deployment plan explicitly define skipping as valid.

## 7. Plan gate: reviewing exact expected changes before execution

The **update-sql** step should sit after validation and environment identity verification. Review its output for risk, not merely SQL syntax errors.

Checklist for reviewing expected SQL:

| Review question | Why it matters |
|---|---|
| Only expected changesets included? | Avoid pulling in unapproved migrations |
| Right schema and object names? | Avoid altering the wrong table in another schema |
| Any DROP/TRUNCATE/DELETE? | Risks data loss or breaking critical dependencies |
| Does ALTER TABLE lock or rewrite the table? | Can block requests and extend downtime |
| Any operations outside transactions? | Requires appropriate runInTransaction and partial-failure runbook |
| Any large backfill? | Requires batching, monitoring, and throttling |
| Any privilege/extension/procedure changes? | Requires checking permissions, security, and dependencies |
| Can planned rollback actually recover? | DDL rollback does not restore overwritten/deleted data |
| Are context/label parameters right? | Wrong values can select the wrong changeset set |
| Is the change compatible with old and new app versions? | Protects rolling deployments |

**Do not treat the preview as an absolute contract that runtime SQL will match line for line.** Data, lock state, contexts, preconditions, DBMS, and config can alter results. Between preview and update, never swap artifacts or connection targets without repeating the matching gates.

For production, you may require peer reviewers or approval policies based on expected SQL, risk severity, maintenance windows, and recoverability. Approvals must bind to a specific commit and environment, never applying indefinitely to later builds.

## 8. Standardizing a PASS/FAIL preflight record

A pre-update evidence record should be concise yet auditable, for example:

~~~text
RELEASE_ID: customer-service-2026.11.19.1
CHANGELOG_COMMIT: <reviewed-commit>
DBMS: PostgreSQL
TARGET_DATABASE: customer_db
TARGET_SCHEMA: public
TARGET_ROLE: customer_migrator

PREFLIGHT:
  connection_target: PASS
  liquibase_version_pinned: PASS
  changelog_validate: PASS
  checksum_conflict: NONE_DETECTED
  pending_changesets: REVIEWED
  business_preconditions: PASS
  backup_or_restore_plan: VERIFIED
  sql_preview: REVIEWED
  deployment_lock_conflict: NONE_DETECTED

DECISION: APPROVED_FOR_UPDATE
~~~

This is a **report template**, not a mandatory file to commit into the repository. If the pipeline archives log artifacts, store them in authorized CI/CD storage without exposing secrets.

In some systems, gates allow an explicit **waiver** for approved exceptions, such as building an index inside a maintenance window. Waivers require an approver, justification, expiration, and evidence; never turn them into a default way to silence checks.

## 9. Execution phase: running update with monitoring

Only invoke update after preflight and SQL review pass:

~~~shell
liquibase update
~~~

In CI/CD, record at least: start/end timestamps, job ID, release ID, Liquibase version, safely redacted target database identifier, executed changesets, errors if any, and job status. Never pass passwords or secrets in flags/logs that could be displayed publicly.

**DATABASECHANGELOGLOCK** helps Liquibase coordinate schema updates, yet does not lock all application traffic or prevent concurrent SQL operations. A job holding the lock may be a valid long-running migration; never force-release the lock just because a pipeline is waiting too long.

Key monitoring signals include DDL duration, DB lock waits, long-running transactions, CPU/IO, replication lag, transaction log growth, JDBC errors, and job timeouts. Investigate slow updates on the target DBMS rather than blindly raising timeouts indefinitely.

With **runInTransaction: false** or a DBMS with implicit-commit DDL, an error can leave partial changes applied while Liquibase history lacks full records. Therefore, if update fails, **never retry blindly**. Run the state reconciliation workflow first.

## 10. Postflight gate: checking Liquibase history

Command-level success is only one signal. After update, read **DATABASECHANGELOG** to confirm expected changesets were recorded with matching identities:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Specific query example for the changeset in section 6:

~~~sql
SELECT
    id, author, filename, exectype, md5sum, dateexecuted
FROM public.databasechangelog
WHERE id = '030-customer-status-not-null'
  AND author = 'database-team';
~~~

**Expected:** find the changeset under the right file/logical path with the appropriate execution status. Never rely on `id` alone if other changelogs could reuse the same `id`; Liquibase identity comprises **id + author + changelog path**.

Understand the recorded status types:

- **EXECUTED:** Liquibase recorded the changeset as executed.
- **RERAN:** may appear when a changeset is designed to re-run, such as runAlways/runOnChange.
- **MARK_RAN:** changeset was marked processed without executing its changes; does not mean expected DDL/DML ran.

Actual metadata tables and schema names may be customized via Liquibase configuration. The queries above assume metadata resides in **public**, which holds for many PostgreSQL setups though not all.

**Checksums** in MD5SUM detect whether an already-executed changeset changed under Liquibase rules. They do not confirm 100% actual schema match. Never manually edit DATABASECHANGELOG or run **clear-checksums** to mask discrepancies without investigating root cause.

After update, you can re-run **liquibase status --verbose**, yet "nothing pending" must be interpreted alongside contexts, labels, and **runAlways** changesets; do not rely solely on brittle console string comparisons.

## 11. Postflight gate: verifying actual schema and data

Alongside history checks, verify **postconditions** for the objects modified by the release. For the NOT NULL example:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
  AND column_name = 'status';
~~~

**Expected:** one row for **status**, matching data type, and **is_nullable = NO**.

Next:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM public.customer
WHERE status IS NULL;
~~~

**Expected:** **null_status_count = 0**. This verifies actual data state, not only metadata. If the change also requires valid domain values, query domain checks or matching constraints.

Common postconditions:

| Change type | Critical postconditions |
|---|---|
| **createTable** | Table exists in right schema with expected columns/types/constraints and privileges |
| **addColumn** | Column has right type, nullability/default; old and new apps can read/write |
| **addUniqueConstraint** | Constraint exists; zero duplicate rows violating DBMS rules |
| **addForeignKeyConstraint** | FK exists on right columns with ON UPDATE/DELETE actions; zero orphaned rows |
| **createIndex** | Index covers right columns/expressions in valid state; performance measured when needed |
| **backfill** | Target row counts, reconciled transition counts, zero data loss |
| **view/function/trigger** | Definition updated and behavior tested with sample data |
| **privileges** | Runtime role holds required permissions without over-granting |

For PostgreSQL **CREATE INDEX CONCURRENTLY**, an index with the expected name can exist yet be **invalid** if creation failed. Check **pg_index.indisvalid** and the index definition in addition to its name. On other DBMSs, use the appropriate metadata instead of copying PostgreSQL SQL.

Never test solely with an admin connection. Use the application's runtime role to verify post-change access; a right schema that the application account cannot read/write is still a broken release.

## 12. Verifying post-migration application compatibility

Postflight must treat **database + application** as a single system. A newly added column does not mean the application boots cleanly or handles new data properly.

After changes, verify:

1. **Application startup:** Spring Boot initializes datasource, Hibernate mappings, and Liquibase without errors.
2. **Data contracts:** key queries return expected schemas, data, and value types.
3. **Critical read/write paths:** create, update, and read records via API/DAO using isolated test data.
4. **Coexisting versions:** both old and new application versions remain compatible during rolling deployment.
5. **Operational telemetry:** exception rates, latency, lock waits, unique/FK errors, and replication lag do not spike abnormally.
6. **Cleanup:** test data or test transactions are cleaned up safely without touching real business data.

For example, after making **customer.status** NOT NULL, older app instances executing INSERT without `status` will start failing unless a valid default exists. That is why changes must follow **expand → backfill → verify → enforce → contract**, rather than cramming everything into a single release.

A passing read/write **smoke test** is helpful evidence without proving every business flow works. For critical constraints, also test negative cases—such as confirming NULL inserts are rejected and handled by the application as designed.

## 13. What can a standardized pipeline look like?

High-level flow:

~~~text
PR: lint/validate changelog
  -> test database: update + postflight
  -> build immutable artifact
  -> staging: preflight + SQL review + update + postflight
  -> production approval
  -> production: target check + preflight
  -> review SQL for exact target
  -> Liquibase update
  -> DATABASECHANGELOG + schema/data checks
  -> application smoke tests + metrics
  -> archive release evidence / complete
~~~

Core steps must be implemented as **jobs with explicit exit statuses**, avoiding logging failures while still returning exit code 0. For instance, a `COUNT(*)` query returning **17** succeeded technically as SQL execution, yet must be marked **FAIL** when the expected threshold is 0.

Pseudocode gate illustration (not a runnable pipeline script verbatim):

~~~text
assert target_database == approved_target
assert pinned_liquibase_version == expected_version
assert validate_changelog() == PASS
assert history_and_checksum_policy() == PASS
assert required_preflight_queries() == PASS
preview_sql = generate_update_sql()
assert review(preview_sql, release_id) == APPROVED

result = run_liquibase_update()
if result != SUCCESS:
    stop_deployment()
    reconcile_real_db_state_with_liquibase_history()
    select_recovery_or_forward_fix()
else:
    assert expected_changesets_recorded() == PASS
    assert schema_postconditions() == PASS
    assert data_postconditions() == PASS
    assert runtime_permissions_and_smoke_tests() == PASS
    record_release_evidence()
~~~

Key takeaway: **preflight or postflight FAIL must gate the release decision**. If a check merely emits a warning while deployment proceeds despite violating a mandatory constraint, that gate performs no real control.

## 14. Spring Boot: who owns running Liquibase?

Spring Boot can run Liquibase during application startup when configured with the right dependencies and settings:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

**Pros:** changelog ships inside the application artifact, making migration and code synchronization straightforward in simple setups. **Limits:** when migrations run long or require production review/approval, running automatically across multiple starting replicas complicates rollout, timeouts, and observability.

In multi-instance deployments or strict data-protection environments, use a **dedicated migration job in CI/CD**: the job pulls the exact artifact, runs pre/post gates, and only then permits new application instances to boot. Configure the runtime app not to run migrations unexpectedly, e.g., by setting **spring.liquibase.enabled=false** in the appropriate profile.

Never let both a pipeline and every booting replica run update on the same changelog without clear role boundaries. **DATABASECHANGELOGLOCK** coordinates Liquibase processes, yet cannot replace approval gates and postcondition verification.

If choosing Spring Boot self-migration, still enforce external pre/post gates, proper logging, and release blocking when postflight fails. Never treat application startup success as sufficient proof for all data transformations.

## 15. Cross-environment checks and detecting drift

Environment differences typically arise from:

- Editing a changelog after one environment already executed the changeset.
- A DBA creating indexes/columns via manual SQL.
- Different contexts/labels selecting different changeset subsets.
- Differing schemas/search paths or migration account privileges.
- Differing historical data yielding different precondition/backfill outcomes.
- Different DBMS versions or extensions altering SQL semantics.
- Promoting a release that partially failed on staging.

Drift cannot be solved solely with a DATABASECHANGELOG query. Combine **history reconciliation**, **schema metadata**, **data queries**, **smoke tests**, and where appropriate **diff/snapshot** tools. Liquibase offers database comparison capabilities in supported versions/editions, yet diff output requires review; never treat every difference as a bug or auto-patch production without understanding root cause.

To prevent recurring drift, require all schema changes to go through reviewed changelogs, restrict manual DDL, log executed commit IDs, and promote identical artifacts across environments.

**Note on runAlways/runOnChange:** a re-runnable changeset may not behave like "runs exactly once." Postflight criteria must account for each changeset type's logic rather than assuming execution count or history row count equals update invocation count.

## 16. When preflight or update fails: halt and classify

| Scenario | Symptom | Appropriate action |
|---|---|---|
| **Wrong database/schema** | Target identity differs from approved target | Stop immediately without running SQL; fix config via review |
| **Changelog validate error** | Syntax, include, identifier, or checksum anomaly | Fix root cause in source/new migration; never weaken controls |
| **Precondition fail** | Database failed evaluated condition | Inspect data/schema and rollout plan |
| **Precondition error** | Cannot evaluate condition due to error | Check SQL, privileges, connection; never treat as PASS |
| **Liquibase lock held** | Update waits or cannot acquire lock | Verify active process before touching lock |
| **SQL DDL/DML error** | Constraint violation, timeout, privilege, unsupported SQL | Determine how far real changes committed |
| **runInTransaction=false interrupted** | Partial objects may have been created | Compare metadata and DATABASECHANGELOG; no blind retries |
| **Update PASS, schema postflight FAIL** | History has changeset yet object is missing/wrong | Block release; investigate drift or migration logic |
| **Data postflight FAIL** | Wrong data counts/constraints despite DDL success | Isolate impact, analyze, and deploy controlled fix |
| **App smoke test FAIL** | Migration succeeded yet app version is incompatible | Halt rollout; decide app rollback, schema forward-fix, or restore |

Specifically, if a changeset using non-transactional SQL like **CREATE INDEX CONCURRENTLY** fails, PostgreSQL can leave behind an invalid index. Never apply **MARK_RAN** simply because the index name exists; inspect **indisvalid** and the definition before deciding remediation.

## 17. Rollback, restore, and forward-fix are three distinct decisions

**Liquibase rollback** executes inverse steps per changeset or change type design when supported. It does not guarantee restoring deleted data, sequence states, or external side effects outside the database. For irreversible changes, document risks and alternative plans clearly.

**Restore** recovers the database from backups/snapshots or Point-in-Time Recovery (PITR) if supported by infrastructure. It can lose valid transactions committed after the backup point; therefore define RPO/RTO, database/application scope, and strategies to preserve recent data.

**Forward-fix** authors a new migration advancing the system to a clean state—such as adding constraints or repairing data—without trying to revert to the old schema. This is often the right option once the application already runs against the new schema or rollback would destroy data.

In all three cases, document:

1. Actual state **before deciding**.
2. Which changesets were recorded and which changes may have partially executed.
3. Which data must be preserved and whether active writers exist.
4. DBMS transaction/DDL behavior and dependencies.
5. Plan to re-verify schema, data, and application after recovery.

Never edit DATABASECHANGELOG directly to "sync" after an incident. If history reconciliation is needed, follow an official reviewed procedure backed by proof that actual schema matches; never treat **clear-checksums**, **changelog-sync**, or **MARK_RAN** as universal error-healing shortcuts.

## 18. Postflight report template per release

A log template recorded by CI/CD or the deployment team:

~~~text
RELEASE_ID: customer-service-2026.11.19.1
CHANGELOG_COMMIT: <reviewed-commit>
TARGET_DATABASE: customer_db
TARGET_SCHEMA: public
LIQUIBASE_UPDATE: SUCCESS

POSTFLIGHT:
  expected_changesets: VERIFIED
  unexpected_history_or_checksum: NONE_DETECTED
  schema_constraints: PASS
  data_assertions: PASS
  index_or_object_health: PASS
  runtime_permissions: PASS
  application_smoke_test: PASS
  monitoring_observation: PASS

DECISION: READY_FOR_NEXT_DEPLOYMENT_STAGE
EVIDENCE: CI job ID, logs, SQL query results, approval ID
~~~

**PASS** values must come from real checks, never pre-filled from a template. When a section does not apply, record **NOT_APPLICABLE** with reason; when unmeasured, record **UNKNOWN** and never treat it as PASS for mandatory criteria.

Store reports with appropriate access controls since they may reference database names, schemas, migrations, and business metrics. Avoid recording credentials or unnecessary sensitive data.

## 19. Practice: an update converting customer.status to NOT NULL

Suppose the database has a `customer` table with a nullable `status` column. The release goal is enforcing NOT NULL after data has been backfilled.

**Before update:**

1. Verify artifact/changelog commit, environment, and migration account.
2. Run `validate`; inspect `status` and pending changeset list. Check history for checksum anomalies.
3. Query `information_schema` to confirm `status` is the intended column.
4. Query **COUNT(*) WHERE status IS NULL**. If NULLs remain, stop and run a verified backfill step first.
5. Review `update-sql` to confirm only `addNotNullConstraint` and expected changesets appear.
6. Confirm current applications or defaults will not continue inserting `status=NULL`.

**During update:** run Liquibase once via the designated process; watch logs, locks, and `ALTER TABLE` duration. On failure, halt dependent rollouts and determine state before retrying.

**After update:**

1. Read DATABASECHANGELOG and verify changeset **030-customer-status-not-null** was recorded accurately.
2. Verify **is_nullable = NO** in `information_schema`.
3. Verify **COUNT(*) WHERE status IS NULL = 0**.
4. Run a smoke test inserting a valid status; verify NULL inserts are rejected per expected DBMS behavior.
5. Confirm both current and upcoming application versions are compatible; monitor post-release DML errors.
6. Archive SQL/check results, job logs, and the postflight PASS/FAIL decision.

This example demonstrates that **a successful update is necessary but insufficient**. If update succeeds while old application instances still insert NULL, business errors will erupt immediately once the constraint takes effect. That is a deployment sequencing issue, not a Liquibase syntax bug.

## 20. Repeatable operational checklist

Before update:

- [ ] Confirm exact database, schema, role, DBMS/version, and release artifact.
- [ ] Pin changelog and Liquibase/JDBC versions with an identifiable commit.
- [ ] Run `validate` and check for history/checksum anomalies.
- [ ] Verify which changesets will be selected under contexts/labels/DBMS.
- [ ] Run data and schema checks with clear PASS/FAIL thresholds.
- [ ] Review expected SQL and assess locks, duration, data loss, and rollback.
- [ ] Confirm backups/recovery plans for critical changes.
- [ ] Obtain approval and designate a single process responsible for running update.

During and after update:

- [ ] Monitor logs, locks, timeouts, and resources; never retry before verifying error state.
- [ ] Reconcile changesets, checksums, and DATABASECHANGELOG history after execution.
- [ ] Verify schema/constraints/indexes/objects via DBMS metadata.
- [ ] Verify data postconditions via queries with explicit `expectedResult`.
- [ ] Verify runtime privileges, read/write paths, and application version compatibility.
- [ ] Mark FAIL and block release when mandatory postconditions fail.
- [ ] Archive evidence, approvers, final decision, and recovery plan when needed.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, the standardized sequence must be applied consistently on **every update**: **confirm exact target → validate and reconcile history → check data conditions → preview SQL → monitored update → verify schema/data/application → archive evidence**. Combining these gates with immutable changelogs, preconditions, checksums, DATABASECHANGELOGLOCK, rollback or forward-fix, and CI/CD transforms migrations from isolated technical commands into a verifiable, repeatable, and traceable release process across environments.
