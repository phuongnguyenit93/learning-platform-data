# Testing Preconditions, Mid-Execution Failures, and Recovery

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A migration is trustworthy only when the team has tested its entry conditions, failure behavior, and ability to return the database to a consistent state after an interrupted run.

This lesson belongs to the **Testing** chapter and focuses on three capabilities: testing `preConditions` across diverse database states; simulating and analyzing failures occurring mid-changeset execution; and recovering based on actual schema, data, and Liquibase history state. Content applies to `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`, covering changelogs, changesets, checksums, rollbacks, and execution workflows in Spring Boot or CI/CD.

## 1. Why Test Both Preconditions and Mid-Execution Failures?

`preConditions` verify assumptions before Liquibase runs a changeset. Examples include confirming a target table exists, a column does not yet exist, the database uses the expected DBMS, or data contains no duplicates before adding a unique constraint.

However, preconditions are only one layer of control. They do not guarantee the entire migration will succeed. Even after conditions pass, DDL/DML can still fail due to:

- Insufficient database privileges.
- Concurrent data changes after evaluation.
- Lock timeouts, deadlocks, or aborted transactions.
- Exhausted disk space, transaction log, WAL, or redo log.
- SQL incompatible with the live DBMS or version.
- Errors raised by constraints, triggers, or dependencies.
- Dropped connections, killed runner processes, or server restarts.
- One statement inside a changeset succeeding while the next statement fails.

Therefore, a test plan must answer three separate questions:

1. **Under what conditions may a changeset run?** Test passing and failing preconditions.
2. **If execution fails at any point, what state remains in the database?** Test transactions, locks, and persisted changes.
3. **How do we resume or recover without re-running in ways that corrupt data?** Test rollbacks, forward-fixes, and reconciliation workflows.

Do not substitute a passing `validate` run for these tests. `validate` checks changelog structure and certain history consistency rules; it does not simulate data, locks, privileges, network failures, or production transaction behavior.

## 2. Execution Lifecycle and Where Preconditions Fit

At a high level, a Liquibase `update` executes these steps:

1. Read the master changelog and load included files.
2. Identify changesets, filters, and recorded history in `DATABASECHANGELOG`.
3. Acquire coordination authority via `DATABASECHANGELOGLOCK`.
4. Evaluate changelog-level or changeset-level preconditions.
5. Execute changes/SQL sequentially.
6. Record completed changesets in `DATABASECHANGELOG`.
7. Release the lock upon completion per Liquibase's mechanism.

Internal details vary by version, DBMS, and configuration. When investigating incidents, inspect actual state rather than assuming all steps form a single atomic transaction.

Preconditions can sit at two scopes:

| Scope | Purpose | Impact When Unmet |
|---|---|---|
| Changelog-level | Check global conditions before processing the changelog | Can halt or warn across the entire update flow |
| Changeset-level | Check assumptions specific to a single change | Can halt, warn, skip, or mark the changeset per configuration |

Place preconditions at the narrowest scope that expresses the intended meaning. A condition checking the `customer` table should not accidentally block independent changesets on `invoice` unless required.

## 3. Commonly Used Precondition Types

Liquibase offers structured preconditions to inspect database metadata:

| Precondition | Condition Checked | Typical Scenario |
|---|---|---|
| `dbms` | Current DBMS | SQL or change supports only one DBMS |
| `runningAs` | Current connected account | Verify configured DB identity |
| `tableExists` | Whether table exists | Adding columns to an existing table |
| `columnExists` | Whether column exists | Changing types or creating indexes |
| `viewExists` | Whether view exists | Replacing definitions or checking dependencies |
| `sequenceExists` | Whether sequence exists | Checking ID-generation objects |
| `indexExists` | Whether index exists | Avoiding re-creation or verifying prerequisites |
| `primaryKeyExists` | Whether primary key exists | Checking key structure |
| `foreignKeyConstraintExists` | Whether foreign key exists | Checking inter-table relationships |
| `uniqueConstraintExists` | Whether unique constraint exists | Checking uniqueness rules |
| `changeLogPropertyDefined` | Whether property is defined | Ensuring required configuration is present |
| `sqlCheck` | Query result compared against expected value | Checking custom data, counts, or state |

Not every precondition behaves identically across all DBMS engines or Liquibase versions. Check docs for your exact version, schemas/catalogs readable by the account, and JDBC driver capabilities.

### 3.1. Combining Logical Conditions

Preconditions can be combined using `and`, `or`, `not`. Example: allow adding a column only when the table exists and the column does not yet exist:

```yaml
databaseChangeLog:
  - changeSet:
      id: "TEST-4101-add-customer-review-state"
      author: "customer-platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: customer
            - not:
                - columnExists:
                    tableName: customer
                    columnName: review_state
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: review_state
                  type: VARCHAR(20)
                  constraints:
                    nullable: true
```

Meaning: if the table is missing or the column already exists, the `and` block fails and the changeset stops via `onFail: HALT`. Verify how your version's parser accepts `not` syntax in YAML; equivalent preconditions can be expressed in your project's changelog format.

### 3.2. `sqlCheck` for Data Rules

Example checking for zero duplicate email groups before adding a unique constraint:

```yaml
databaseChangeLog:
  - changeSet:
      id: "TEST-4102-add-customer-email-unique"
      author: "customer-platform"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |-
              SELECT COUNT(*)
              FROM (
                  SELECT tenant_id, email
                  FROM customer
                  WHERE email IS NOT NULL
                  GROUP BY tenant_id, email
                  HAVING COUNT(*) > 1
              ) duplicate_groups
      changes:
        - addUniqueConstraint:
            tableName: customer
            columnNames: tenant_id, email
            constraintName: uq_customer_tenant_email
```

`sqlCheck` must return a single scalar value comparable to `expectedResult`. Queries must be lightweight, deterministic, and compatible with the DBMS. On large tables, a duplicate-checking query can consume heavy scans, sorts, or memory; benchmark on comparable data before promoting to production.

Preconditions do not replace unique constraints. Another process can still insert duplicates after evaluation and before DDL executes. Only the DBMS constraint enforces uniqueness; under concurrent writes, design writer coordination or race-condition handling.

## 4. Distinguishing Precondition Fail from Precondition Error

These two outcomes carry different meanings:

- **Fail:** Liquibase successfully evaluated the condition, and the result did not match expectations. For example, `tableExists` returned `false` or `sqlCheck` returned `3` when expecting `0`.
- **Error:** Liquibase could not evaluate the condition. For example, the query failed due to missing privileges, wrong column name, connection failure, or invalid SQL.

Do not treat an `error` as an ignorable `fail`. A precondition error often points to misconfiguration or missing grants, whereas a precondition failure reflects a database not yet in the expected state.

| Attribute | Handles | Review Question |
|---|---|---|
| `onFail` | Condition evaluates to false | Does the current state genuinely fail requirements? |
| `onError` | Unable to evaluate condition | Is there a connection, privilege, SQL, or metadata error? |

For production migrations, `HALT` is typically the safest choice when critical prerequisites fail or cannot be verified. Only use skip/continue behaviors when there is a clear business rationale, testing coverage, and a mechanism proving database state equivalence.

## 5. Understanding `onFail` and `onError` Behaviors

Common behaviors:

| Value | Behavior | Risk / Usage |
|---|---|---|
| `HALT` | Stops update execution with an error | Appropriate when mandatory prerequisites fail |
| `WARN` | Logs a warning and continues per Liquibase semantics | Use only when the condition is non-mandatory |
| `CONTINUE` | Skips the current changeset so it can be reconsidered on later updates | Valid at changeset scope only; avoid silent skips |
| `MARK_RAN` | Skips execution yet records the changeset as ran | Dangerous if the database lacks the intended result |

`CONTINUE` and `MARK_RAN` apply properly only to changeset-level preconditions; never use them as global changelog-level rules. Check your deployed Liquibase version's exact rules if discrepancies arise.

### 5.1. When Might `MARK_RAN` Be Reasonable?

One scenario worth considering: a DBA already created an object manually, and the team wants Liquibase to record the matching changeset as satisfied. Before using it:

1. Verify the object matches the exact intended definition, not merely the same name.
2. Verify constraints/indexes have exact columns, ordering, predicates, collations, and validation states.
3. Verify the change origin and which environment created the object.
4. Record evidence and approvals.
5. Inspect `DATABASECHANGELOG` after execution.

If a precondition checks only `indexExists` by name while the existing index has a wrong definition, `MARK_RAN` masks the drift. Name existence does not equal definition accuracy.

### 5.2. Avoid Using `WARN` to Mask Mandatory Prerequisites

If a changeset adds a required column yet the table does not exist, warning and continuing will not yield a valid state. `WARN` is appropriate only when the team can prove skipping the condition causes neither bad data nor broken schemas. For data-safety gates, prefer halting.

## 6. Designing a Precondition Test Matrix

Do not test only once against a "happy-path" database. Each precondition should be tested across passing, failing, and unevaluable states.

Example test matrix for a column-addition changeset:

| Test Case | Database State | Expected Outcome |
|---|---|---|
| P1 | Table exists, column missing | Precondition passes; changeset executes |
| P2 | Table missing | `HALT`; no DDL executes |
| P3 | Table exists, column already exists | `not columnExists` fails; stops |
| P4 | Account cannot read required metadata | Error; stops and reports missing privilege |
| P5 | Wrong database/schema | Condition or target check catches it; avoids misapplied change |
| P6 | Required property undefined | Stops before property-dependent changes |
| P7 | Different DBMS from supported target | Filter/precondition handles cleanly; skips incompatible SQL |
| P8 | Schema valid, data violates rule | `sqlCheck` fails; changeset does not run |
| P9 | Invalid precondition query | `onError` triggers; never treated as passing |
| P10 | Data mutated concurrently | Test race conditions and confirm final constraint protects data |

For each case, retain: database fixture/version, Liquibase version, command, output, pre/post schema state, and whether history recorded a row.

## 7. Creating Repeatable Database Fixtures

A solid test suite must reproducibly establish database states. Prepare independent fixtures:

- **Empty database:** no business tables and no recorded changesets.
- **Baseline database:** schema matching the previous release.
- **Precondition satisfied:** required tables/columns/constraints and valid data present.
- **Precondition failed:** missing table, missing column, duplicates, or disallowed `NULL` values.
- **Precondition error:** account missing privileges or query referencing missing objects.
- **Partially migrated:** state simulating mid-run failure, possibly holding partially created objects.
- **Already migrated:** changeset already recorded in `DATABASECHANGELOG`.

Use database containers, dedicated schemas, or ephemeral pipeline databases. Initialize each case from a known state and clean up afterward. Never share one database across parallel tests if they can contend on `DATABASECHANGELOGLOCK` or mutate each other's fixtures.

## 8. Testing Preconditions with Liquibase CLI

A typical command sequence:

```bash
# Check changelog and structural issues
liquibase --defaults-file=liquibase.properties validate

# View pending changesets
liquibase --defaults-file=liquibase.properties status

# Generate planned SQL
liquibase --defaults-file=liquibase.properties update-sql

# Execute against test database
liquibase --defaults-file=liquibase.properties update
```

`validate` does not prove preconditions will pass on the target database. `status` does not simulate DDL/DML. `update-sql` helps review SQL but does not reproduce locks, transactions, privilege errors, load, or concurrent writes. To test `sqlCheck`, metadata, and `onFail`/`onError` behavior, run against real fixture databases.

After each run, verify:

- Does output reflect `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN` accurately?
- Was the changeset added to `DATABASECHANGELOG`?
- Did schema/data change only within expected scope?
- Is any stale lock held in `DATABASECHANGELOGLOCK`?
- Did any statements execute before the condition failed?

## 9. Testing Mid-Execution Failures Inside a Changeset

A changeset may contain multiple changes or multiple statements. Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "TEST-4201-create-customer-audit"
      author: "database-platform"
      changes:
        - createTable:
            tableName: customer_audit
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
        - sql:
            sql: "INSERT INTO table_that_does_not_exist(id) VALUES (1)"
```

This is an intentional failure example for testing on disposable databases. The first statement may create the table while the second intentionally references a non-existent table. The final state depends on the DBMS, DDL type, transaction behavior, and `runInTransaction`; never assume all databases roll back the entire changeset automatically.

### 9.1. Default Transactions and `runInTransaction`

Liquibase typically executes each changeset inside a transaction when both the DBMS and change types support it, with `runInTransaction` defaulting to `true`. However:

- Not all DBMS engines support transactional DDL.
- Certain DDL statements auto-commit or cannot roll back in standard transactions.
- Statements such as concurrent index creation cannot run inside transaction blocks.
- Setting `runInTransaction: false` allows statements to commit individually or persist changes prior to an error.
- A multi-statement changeset with `runInTransaction: false` can leave the database in a half-finished state.

Never set `runInTransaction: false` merely to work around a lock or timeout error. Use it only when required by the DBMS/command, after designing detection and recovery for partial state.

### 9.2. Splitting Changesets Along Recovery Boundaries

Where each step can be verified independently, split into smaller changesets:

1. Create base tables/columns.
2. Load or backfill data.
3. Verify data.
4. Add constraints/indexes.
5. Cut the application over to the new structure.

Splitting identifies which step succeeded and narrows troubleshooting scope. Each individual changeset still needs a stable ID, preconditions, and an appropriate rollback or forward-fix plan.

## 10. Controlled Failure Simulation

Simulate failures on disposable databases or isolated copies using reproducible snapshots. Common tests:

| Failure Type | How to Simulate in Tests | What to Observe |
|---|---|---|
| Precondition fail | Create fixture missing a table or containing duplicates | Changeset halts at the right point |
| Precondition error | Use a test account lacking metadata grants or an invalid test query | `onError` handles cleanly without continuing |
| Permission denied | Revoke DDL privileges on test schema | Schema remains untouched |
| SQL error | Use a test statement with a deterministic error | Transaction/partial state per DBMS |
| Lock timeout | Hold a lock from another test session and run migration | Wait duration and post-timeout state |
| Deadlock | Two test transactions lock resources in opposite order | Logs, retries, and changeset state |
| Connection interruption | Drop runner connection in an isolated environment | Whether statements committed or rolled back |
| Process termination | Kill test runner at a controlled checkpoint | Locks and metadata after termination |
| Disk/log capacity | Use an environment with controlled storage quotas | Error behavior and recovery after freeing space |

Never intentionally inject errors, kill processes, or fill disks in production. Tests must support fixture reset, capture full logs, and avoid unauthorized real data.

## 11. Understanding `DATABASECHANGELOG` and Post-Failure State

`DATABASECHANGELOG` is Liquibase's recorded changeset history. When investigating failures, compare this table against real schema/data state.

Possible situations:

- Changeset not yet run: no history row exists; this does not guarantee the schema is unchanged if out-of-band actions occurred.
- Changeset succeeded: typically shows a row with `ID`, `author`, `filename`, checksum, and execution type.
- Changeset marked `MARK_RAN`: history records the changeset as marked, yet its inner changes were not necessarily executed by Liquibase.
- Changeset re-ran via settings like `runOnChange`: history reflects the re-run per Liquibase semantics and version.
- Non-transactional DDL failed halfway: schema may be partially modified while the changeset lacks a success record.

Never infer schema state from a history row alone. Inspect DBMS catalogs/metadata, data, and execution logs.

Example history query:

```sql
SELECT
    id,
    author,
    filename,
    md5sum,
    exectype,
    dateexecuted,
    orderexecuted
FROM databasechangelog
ORDER BY orderexecuted DESC;
```

Table/schema names may vary by configuration. Avoid directly editing or deleting history rows via SQL to force Liquibase to re-run; doing so breaks the link between recorded history and physical database state.

## 12. Analyzing Locks After an Interrupted Process

Liquibase uses `DATABASECHANGELOGLOCK` to prevent multiple processes from running `update` simultaneously on one database. If a runner is killed, loses connectivity, or crashes abnormally, the lock may need inspection.

First, determine:

- Is any Liquibase job still running?
- Is a corresponding database session still active?
- Since when has the lock been held and by which process?
- Did the runner stop before, during, or after a specific statement?
- Is another process migrating the same database?

Never delete the lock row via SQL immediately upon seeing `LOCKED=1`. If the old process is still active, manually releasing the lock lets two migrations race concurrently.

Once you confirm zero active update processes remain and have inspected DB state, use Liquibase commands:

```bash
liquibase --defaults-file=liquibase.properties list-locks
liquibase --defaults-file=liquibase.properties release-locks
```

Verify syntax for your CLI version. `release-locks` only clears Liquibase's lock flag; it **does not roll back executed DDL/DML**, does not repair failed changesets, and does not guarantee database consistency. After releasing, continue investigating schema/data before running `update` again.

## 13. Recovery After Mid-Execution Failure: Step-by-Step Workflow

### Step 1: Halt Competing Deployments

Pause automated jobs, rolling deployments, or other pipelines that might invoke Liquibase on the same database. Do not keep retrying blindly "to see if it passes."

### Step 2: Preserve Evidence

Retain:

- Complete Liquibase and runner logs.
- Artifacts, commits, digests, master changelog, and SQL/CSV files.
- Liquibase, JDBC driver, and DBMS versions and configuration.
- Failure timestamp, exact command, and changeset `ID`/`author`.
- State of `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Session, lock, transaction, and last executed SQL details if available.

### Step 3: Inspect Real Database State

Check whether tables/columns/indexes/constraints/views exist; verify definitions; check for partial inserts/updates; measure affected rows; inspect triggers/sequences. Use DBMS catalogs and reconciliation queries, not CLI output alone.

### Step 4: Classify State

| State | Indicators | Remediation Direction |
|---|---|---|
| No changes made | No new objects/data; no history entry | Fix root cause and re-run after verification |
| Rolled back by transaction | Changes inside transaction vanished | Verify DDL/DML was truly transactional, then re-run |
| Partial changes | Some statements/objects exist or data was written | Design conditional forward-fix/cleanup; never re-run blindly |
| Changes complete, history unclear | Schema/data match target yet history missing or mismatched | Compare artifacts, diagnose cause, reconcile metadata per approved process |
| History recorded, schema wrong | Changeset logged yet object is incorrect | Investigate drift, add corrective changeset, or perform controlled recovery |

### Step 5: Choose a Recovery Path

Select one path once state is understood:

- **Retry:** only after proving the prior run left no changes or the changeset is idempotent and conditions hold.
- **Forward-fix:** add a new changeset to move schema/data from current state to target state.
- **Rollback:** only when rollback is tested, post-update data is preserved, and the DBMS supports required reversal behavior.
- **Restore/PITR:** when data is corrupted/lost and logical rollback cannot accurately restore it.
- **Manual reconciliation:** DBA performs audited recovery steps and syncs Liquibase history via an approved procedure.

### Step 6: Post-Recovery Verification

Re-run validation queries, compare schemas, reconcile row counts, check constraints/indexes, and test the application. Verify `DATABASECHANGELOG`/locks, run `validate`, `status`, and `update-sql` against the exact artifact, and confirm the next `update` does not unexpectedly re-run an already applied change.

## 14. Designing Changesets for Safe Retries

A recoverable migration generally has narrow scope, explicit conditions, and awareness of already-achieved state.

Principles:

- Keep deployed changesets immutable; fix mistakes with new changesets.
- Use unique IDs and stable filenames/`logicalFilePath` values.
- Place preconditions checking genuine prerequisites.
- Rely on DBMS constraints to enforce invariants rather than preconditions alone.
- Separate DDL, backfills, and constraints into verifiable steps when needed.
- Batch large backfills with checkpoints and clear predicates.
- Avoid non-idempotent statements when retries are possible.
- Where idempotency is impossible, write a runbook defining exact state inspection before retrying.
- Write real rollbacks or forward-fixes; never declare fake rollbacks just to make changelogs look complete.

### 14.1. Conditional Backfill Example

Example populating a new column only for rows still missing a value:

```yaml
databaseChangeLog:
  - changeSet:
      id: "TEST-4301-backfill-customer-display-name"
      author: "customer-platform"
      changes:
        - sql:
            sql: |-
              UPDATE customer
              SET display_name = name
              WHERE display_name IS NULL
```

The `WHERE display_name IS NULL` predicate helps avoid overwriting already-updated values, though alone it does not guarantee the entire backfill is safe. Consider business rules, concurrent writes, null semantics, transaction size, and re-runnability. For large tables, checkpointed batches or jobs usually work better than a single long-running changeset.

## 15. Testing Rollback and Recovery Separately

Rollback is a separate execution path from `update`; never assume it works merely because a changeset defines a `rollback` block.

Testing levels:

1. **Generate rollback SQL:** inspect statements that will execute.
2. **Execute rollback on a test database:** inspect objects and data post-rollback.
3. **Rollback after the app wrote new data:** assess whether data is lost.
4. **Rollback from partial state:** determine whether rollback handles statements committed prior to failure.
5. **Restore from backup/PITR:** measure duration and verify integrity.

Liquibase provides `update-testing-rollback` to run `update` and then attempt rolling back changesets in test environments. It is useful for certain changelogs, though it does not replace real-data testing and must never run in production. Some change types or custom SQL lack auto-generated rollbacks and require explicit rollback blocks or separate recovery workflows.

Example verification commands:

```bash
# Generate rollback SQL targeting a tag created in the fixture
liquibase --defaults-file=liquibase.properties rollback-sql --tag=before-test

# Test update followed by rollback on a disposable database
liquibase --defaults-file=liquibase.properties update-testing-rollback
```

Flag syntax and command capabilities depend on Liquibase version. Create tags at the right points, confirm target databases, and save outputs before executing.

## 16. Testing Locks, Timeouts, and Transactions

A test suite should include:

- Holding a lock on the target table from session A while running migration in session B to observe timeouts.
- Running a long transaction to see whether DDL waits or gets rejected.
- Triggering a controlled deadlock between two test sessions and inspecting logs.
- Killing a connection mid-statement, then verifying commit/rollback outcomes.
- Testing both transactional and non-transactional DDL on the target DBMS.
- Checking `DATABASECHANGELOGLOCK` after both normal completion and abnormal termination.

Never extrapolate from PostgreSQL to MySQL/Oracle/SQL Server. DDL transactions, implicit commits, online indexes, and lock modes vary by DBMS and version. Record findings per deployment environment.

## 17. Integrating Precondition and Recovery Testing into CI/CD

A robust pipeline can include:

```text
Pull request
    |
    v
Validate changelog + review preconditions
    |
    v
Initialize DB fixture per test case
    |
    v
Test pass / fail / error conditions
    |
    v
Test update + rollback
    |
    v
Simulate mid-execution failure in disposable DB
    |
    v
Verify schema + data + DATABASECHANGELOG + lock
    |
    v
Rehearse on equivalent DB
    |
    v
Approval and deploy
```

Operational principles:

- Every test job uses an isolated database/schema without sharing Liquibase history.
- Use the exact Liquibase version, driver, extensions, and changelog as the release artifact.
- Test on the exact production DBMS; if supporting multiple DBMS engines, maintain a dedicated matrix.
- Never expose production secrets to pipelines running untrusted branches.
- Archive logs, SQL previews, fixture outcomes, and artifact versions.
- Production migrations follow one clear orchestration path; avoid multiple Spring Boot instances running diverging changelogs.

Spring Boot can automatically run Liquibase at startup. If using this mode, verify datasource initialization order, profiles, changelogs, and replica count. For changes requiring strict timing control or failure rehearsal, a dedicated migration job is usually easier to observe and coordinate.

## 18. Runbook for Mid-Execution Migration Failures

**Immediately upon detecting failure**

- Stop automatic retries and pause competing releases.
- Record changeset ID, author, artifact, Liquibase version, and the initial error.
- Determine whether the job is still alive or terminated; inspect DB sessions and locks.
- Never edit `DATABASECHANGELOG` or `DATABASECHANGELOGLOCK` directly.

**During investigation**

- Identify the last statement confirmed to have succeeded.
- Inspect real schema/data state and transaction boundaries.
- Cross-check `DATABASECHANGELOG` with console output/logs.
- Determine whether out-of-band or manual DB changes occurred.
- Classify whether the error was precondition fail, precondition error, or change execution failure.

**Before re-running**

- Choose retry, forward-fix, rollback, or restore.
- Verify the action is safe to repeat and will not overwrite valid data.
- If a lock persists, confirm no update process is running before invoking `release-locks`.
- Run `validate`/`status`/`update-sql` and reconciliation queries on a clone.
- Record approval and the owner authorizing continuation.

**Post-recovery**

- Verify schema, data, constraints/indexes, and changeset history.
- Monitor metrics, application health, background jobs, and replication.
- Archive artifacts, logs, decisions, and root cause to add regression tests.

## 19. Common Test Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing preconditions only on passing state | Failure/error behavior remains unknown | Build passing, failing, and error fixtures |
| Using `MARK_RAN` just to keep pipelines green | History marks applied while schema is wrong | Verify object definitions and use only with proof |
| Using `WARN` for mandatory prerequisites | Migration proceeds without prerequisites | Use `HALT` and fix state beforehand |
| Believing preconditions prevent races | Data can change after evaluation | Use constraints and writer coordination |
| Assuming DDL always rolls back | Schema may remain partially altered | Test per DBMS/version and per statement |
| Setting `runInTransaction: false` casually | Can leave half-finished states | Use only when mandatory and backed by a recovery plan |
| Retrying changesets without checking state | Creates duplicate objects or double-mutates data | Reconcile schema/data/history prior to retry |
| Releasing locks while a job still runs | Two processes can race concurrently | Confirm process/session termination first |
| Testing only generated rollback SQL | Unknown whether data really recovers | Execute rollback on fixtures containing data |
| Editing history via SQL to bypass errors | Destroys metadata trustworthiness | Recover via audited, approved workflows |

## 20. Comprehensive Hands-On Exercise

Create a test database with table `customer` and a changeset intended to add a unique constraint on `(tenant_id, email)`.

1. Build a clean fixture where the table exists with zero duplicates.
2. Write `preConditions` combining `tableExists` and `sqlCheck`; run and verify the changeset applies.
3. Build a fixture with duplicates; run again and verify `onFail: HALT` blocks the DDL.
4. Build a fixture missing metadata/query privileges; verify `onError` halts cleanly.
5. Build a fixture containing a same-named unique index with the wrong definition; demonstrate that checking name alone is unsafe for `MARK_RAN`.
6. Create a test changeset with two statements where the second fails intentionally; run under default transaction settings on your test DBMS and record post-failure state.
7. Repeat in a separate fixture with `runInTransaction: false`; compare remaining changes and history.
8. Test locking using a second session, then simulate killing the runner in a disposable environment.
9. Inspect `DATABASECHANGELOGLOCK`, confirm no live processes remain, and test `release-locks`.
10. Design a forward-fix or rollback matching real state; never delete history via SQL.
11. Run `update-testing-rollback` on an appropriate fixture and inspect post-rollback data.
12. Wire the test cases into CI so every pull request reproduces the verification.

### Migration Approval Checklist

- [ ] Preconditions placed at the right changelog/changeset scope checking genuine prerequisites.
- [ ] Pass, fail, and error conditions tested.
- [ ] `onFail`/`onError` chosen by risk; `MARK_RAN`/`CONTINUE` not used casually.
- [ ] `sqlCheck` returns a scalar, performs acceptably, and avoids unsafe race assumptions.
- [ ] Database constraints still enforce invariants beyond preconditions.
- [ ] Tested on DBMS/version matching production.
- [ ] Mid-statement failures simulated in an isolated environment.
- [ ] Transaction behavior and `runInTransaction` verified.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` inspected after failures.
- [ ] Criteria defined for retry, forward-fix, rollback, or restore based on actual state.
- [ ] Rollback executed on fixtures with data, not merely SQL generation.
- [ ] Runbook, logs, metrics, and stop/go decision owner established.
- [ ] CI uses consistent artifacts, Liquibase version, and drivers matching the release.

**Conclusion:** Testing preconditions, mid-execution failures, and recovery teaches teams how migrations behave when the database is valid, invalid, or unverifiable, and reveals what partial states can remain when DDL/DML fails. Build fixtures for fail and error cases, inject failures on isolated databases, verify DBMS transaction semantics, inspect both `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`, and only retry, roll back, or forward-fix after inspecting actual schema and data. This forms the foundation for reliable `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` deployments across environments, Spring Boot, and CI/CD.
