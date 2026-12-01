# Testing Update, Rollback, and Re-Update in Liquibase

A database migration is not considered safe simply because **update** succeeded once. A changeset may apply cleanly yet fail to roll back; a rollback may run without errors yet wipe data; or after rollback, that same changeset may fail to re-apply because schema state and Liquibase history drifted apart. Therefore, a key verification workflow is **update → rollback → re-update**.

This lesson belongs to the **Rollback** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The **focus** of this lesson is setting up the three-stage test, using the **update-testing-rollback** command when supported by your Liquibase version/configuration, designing a controlled manual workflow, verifying state at every stage, and spotting limits that a passing command cannot guarantee.

After this lesson, you will be able to:

1. Explain why you need to test the forward path, the reverse path, and re-applying the forward path.
2. Select the right rollback mechanism by tag, changeset count, or suitable checkpoint.
3. Distinguish **Liquibase rollback** from **DBMS transaction rollback** and **database restore from backup**.
4. Write changelogs with suitable rollbacks, design pre/post checks at each stage, and trace execution via DATABASECHANGELOG.
5. Spot issues involving auto-committing DDL, irreversible changesets, preconditions, newly created data, and re-runnability.
6. Integrate migration testing into CI/CD, isolated from destructive actions on production.

## 1. Why Is Testing Update Only Once Not Enough?

Consider a sequence of changes:

~~~text
A. Add customer.status column
B. Migrate legacy status data into the new column
C. Create index on customer.status
~~~

Running **update** on a blank database without errors only tells you one part of the initial deployment path worked. Unanswered questions remain:

- On rollback, are the index and column removed in the right order?
- If the backfill altered real data, does rollback restore original values?
- If the column has defaults, constraints, or dependent triggers, does rollback break them?
- After rollback, does Liquibase see those changesets as **pending** again?
- Does running update a second time produce the exact expected schema?
- Did the DBMS truly revert DDL, or did part of the DDL auto-commit?
- If an error happened after a committed step, does DATABASECHANGELOG still reflect actual state?

The **up → down → up** test catches a whole class of bugs that one-way update testing rarely exposes.

### 1.1. Three Layers of Results Must Be Verified

| Layer | What must be confirmed |
|---|---|
| **Liquibase tooling** | Command returns expected status; pending changesets match expectations |
| **History** | DATABASECHANGELOG records accurate ID, AUTHOR, FILENAME, and EXECTYPE at each stage |
| **Live database** | Tables, columns, indexes, constraints, views, and data match expectations |

Never declare a test successful just because the CLI printed a success message. A changeset may have been **MARK_RAN** without executing SQL, or the schema may have been altered manually outside Liquibase.

## 2. Properly Understanding the Three Test Stages

A scenario is designed starting from **baseline S0** toward target state **S1**.

~~~mermaid
flowchart LR
    A["S0: Baseline"] -->|Update| B["S1: Post-migration schema"]
    B -->|Rollback| C["S0': Post-rollback state"]
    C -->|Re-update| D["S1': State after second apply"]
~~~

Expected criteria:

- After the **first update**, state **S1** satisfies all specified invariants.
- After **rollback**, state **S0'** is equivalent to **S0** across the criteria that must be preserved.
- After **re-update**, state **S1'** is equivalent to **S1** per the schema/data contract.

**Equivalence does not necessarily mean byte-for-byte identity.** Metadata such as execution timestamps, deployment IDs, sequence values, or audit logs can differ across runs. What matters is defining upfront what must match: table structures, constraints, business data, queryability, and matching changeset history.

### 2.1. Do Not Confuse Running Update Twice with Re-Updating After Rollback

These are two different scenarios:

- **Update then immediately update again:** checks that already-recorded changesets do not unintentionally re-run.
- **Update → rollback → update:** checks that rollback truly restores state enough to allow re-applying the changesets.

Both are valuable, yet neither replaces the other. The **update-testing-rollback** command targets the second cycle.

## 3. Three Distinct Revert Mechanisms

| Mechanism | Who executes it? | Meaning |
|---|---|---|
| **Transaction ROLLBACK** | DBMS | Reverts uncommitted changes inside a supported transaction |
| **Liquibase rollback** | Liquibase runs reverse changes | Reverts deployed changesets per plan and selected scope |
| **Backup/restore** | Data backup/recovery tooling | Restores database state from a copy/snapshot per operational procedures |

PostgreSQL example:

~~~sql
BEGIN;
CREATE TABLE tx_demo (id BIGINT PRIMARY KEY);
ROLLBACK;
~~~

DDL is generally reverted inside a valid PostgreSQL transaction. Yet in much of MySQL or Oracle DDL, creating/altering tables triggers an **implicit commit**, so transaction ROLLBACK cannot undo already-executed DDL.

In Liquibase, a table-creating changeset may declare **dropTable** as its rollback; this is **a new DDL statement**, not a transaction rollback of the earlier CREATE TABLE.

**Backup/restore** is yet another procedure, typically needed when data was deleted or transformations cannot be safely reversed.

## 4. Liquibase's `update-testing-rollback` Command

Liquibase provides the **update-testing-rollback** command, designed to test the full cycle: apply pending changesets, roll back those newly applied changesets per command mechanics, and apply them again.

Common syntax example:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  update-testing-rollback
~~~

In environments passing connection config via CLI properties or a secret manager, never put real passwords in illustrative commands.

**Version note:** command names, options, rollback scoping, licensing conditions, and output behavior must be checked against documentation/CLI for **the exact version** your project uses. Never assume every Liquibase version provides identical features or syntax.

### 4.1. What Does This Command Catch?

It is an early detector for issues like:

- Changesets lacking a rollback where Liquibase cannot auto-generate one.
- Rollback SQL with syntax errors or wrong dependency ordering.
- Objects lingering after rollback, causing re-update to fail with duplicate errors.
- Objects missing after rollback, causing re-update to miss prerequisites.
- Preconditions or filters selecting unexpected changesets.
- DBMS quirks leaving uncleaned state after failures.

However, the command **does not prove** everything is recoverable in production. Data changes with side effects or out-of-database actions still require separate verification.

### 4.2. Never Run This Test Directly on Production

Even though the end goal is the post-update state, **the intermediate rollback stage is real execution**. If rollback includes DROP COLUMN, DROP TABLE, DELETE, or view/index changes, it can destroy data, disrupt service, or break active sessions using the schema.

**Run the three-stage cycle only on an isolated test database or an intentional copy, with proper privileges and recovery plans.** Never use it as a "quick check" on production while the database holds live business data and user traffic.

## 5. Prerequisites Before Running Up → Down → Up

A meaningful test requires a **controlled baseline**.

Preparation checklist:

1. Confirm the target database is test-only or an authorized copy.
2. Confirm exact JDBC URL, database/service, schema, user, and driver.
3. Record Liquibase version, DBMS/version, and executor type.
4. Select the reviewed changelog artifact.
5. Identify **pending** changesets from the baseline.
6. Choose rollback strategy, rollback scope, and state verification method.
7. Seed representative test data covering modified relationships and constraints.
8. Have a copy/backup to restore the test environment if a rollback fails.

For labs, the easiest path is starting from a disposable database with no data to preserve, applying the baseline changelog first, and then testing the new migrations.

### 5.1. Be Careful with Pre-Existing Data

If using a production copy, first enforce access controls, sensitive-data protection, and anonymization policies. That copy still contains real business-meaningful data, so DROP/DELETE rollbacks can still destroy its contents; never treat "test" as zero-risk.

If the DBMS or backup system uses snapshots, verify snapshot restore in the test environment rather than merely assuming a backup file works.

## 6. Inspecting State Before Running

Before updating, run **read-only** checks to establish the baseline.

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate

liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose

liquibase history
~~~

Purpose:

- **validate** checks the changelog against Liquibase-supported rules.
- **status --verbose** reveals changesets not yet recorded in the database under current settings.
- **history** displays changes Liquibase already recorded on the connected database.

Record pending changesets **by the tuple ID + AUTHOR + FILENAME/logicalFilePath**, not just by count.

### 6.1. Querying `DATABASECHANGELOG`

A read-only query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    DATEEXECUTED,
    MD5SUM,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

If Liquibase's table lives in a dedicated schema or uses a custom name, query the actual metadata table.

Never assume an empty **history** means an empty database: the DBMS may have been administered manually, or Liquibase may be pointing at a different metadata schema.

## 7. Inspecting Planned SQL Before Updating

Preview command:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

When reviewing SQL, check:

- Exact schema, table, column, index, and constraint names.
- Dependency order across changesets.
- No unexpected DROP, TRUNCATE, or out-of-scope data UPDATEs.
- DBMS-specific DDL tested on the exact version.
- Contexts, label filters, and preconditions select the expected changes.
- For SQL functions/procedures, proper delimiters and **splitStatements**.
- Changesets with **runInTransaction:false** or auto-committing DDL have error-handling plans.

**`update-sql` does not dry-run transactions**, nor does it prove rollback will succeed. It is strictly a review step before actual execution.

## 8. Always Inspect Rollback SQL Before Testing Rollback

With a defined rollback scope, commands like **rollback-sql** (by tag) or **rollback-count-sql** (by changeset count) preview the reverse statements.

Common modern examples:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count-sql --count=2
~~~

Or a workflow using an appropriate tag:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-sql --tag=before_test_release
~~~

These examples illustrate **two different scope-selection methods**; they do not imply tag **before_test_release** exists automatically. You must create and verify the tag checkpoint beforehand. Verify command names, flag placement, output modes, and version requirements on your Liquibase runtime.

### 8.1. Why Is Reviewing `rollback-sql` Important?

Suppose a changelog creates an index and then adds a column. If rollback drops the column before dropping the dependent index, the DBMS may reject it or cause unintended side effects.

Check:

- Does rollback ordering respect dependency relationships?
- Does the SQL destroy real data?
- Can prior comments, defaults, indexes, constraints, and privileges be restored?
- Is the rollback syntax valid for the DBMS?
- Are rollbacks declared for custom SQL, stored procedures, or data migrations?
- Are there change types lacking automatic rollback support?

**SQL preview is necessary but insufficient:** syntax may be valid yet fail due to data, locks, privileges, or differing DBMS state.

## 9. Choosing Test Execution Mode: Automated vs. Manual

There are two main paths.

| Criterion | `update-testing-rollback` | Manual workflow |
|---|---|---|
| Goal | Quick test of the three-stage cycle via command mechanics | Step-by-step control and pause points |
| Boundary | Determined by changesets evaluated by the command and runtime rules | Selected by tag, changeset count, or explicit checkpoint |
| Between-step observation | Relies on command logs/output | Can query schema/data after every step |
| Data customization & assertions | Often needs extra test tooling | More flexible |
| Risk | Still executes real rollback | Still executes real rollback |
| Best suited for | Fast pre-release check | Deep verification, data changes, special cases |

**A passing automated command does not replace business assertions.** For changes with data or complex dependencies, run manual tests or custom automation inspecting S0, S1, S0', and S1'.

## 10. Manual Workflow Using a Tag Checkpoint

A convenient approach on a **test database** is recording a marker before applying new changesets.

Timeline:

~~~text
1. Baseline S0
2. Create/confirm matching tag before test
3. Update new changesets -> S1
4. Verify S1
5. Roll back to tag -> S0'
6. Verify S0'
7. Re-update -> S1'
8. Verify S1'
~~~

Modern CLI command example:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  tag before_test_release

liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  update

liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback --tag=before_test_release

liquibase --changelog-file=db/changelog/db.changelog-master.yaml \
  update
~~~

**Constraint:** verify the tag attached to the exact baseline state and check how your Liquibase version handles tags/rollbacks. If the database already has a duplicate tag name, an unclear marker, or interleaved changesets from another run, do not proceed assuming rollback scope is accurate.

### 10.1. Why Avoid Using `rollback-count` Arbitrarily?

**rollback-count** selects the most recent changesets under Liquibase rules. If the database received changesets from a concurrent pipeline, or filters changed which changesets matched, the number **2** may no longer mean "the two lab changes."

In an isolated test with verified history, `rollback-count` can be handy. In shared environments, tags or clearer boundary selectors are easier to control.

## 11. Testing by Changeset Count When Scope Is Fully Controlled

On a disposable database with a simple changelog containing exactly two new changesets, you can run:

~~~bash
liquibase --changelog-file=db/changelog/training.yaml update

liquibase --changelog-file=db/changelog/training.yaml \
  rollback-count-sql --count=2

liquibase --changelog-file=db/changelog/training.yaml \
  rollback-count --count=2

liquibase --changelog-file=db/changelog/training.yaml update
~~~

Expected sequence:

1. **update** runs both changesets.
2. **rollback-count-sql** prints reverse statements for review.
3. **rollback-count** reverts both changesets.
4. **update** reapplies them.

Database-mutating commands must run only on verified test environments; CLI flags vary by version. **Never run `rollback-count` with a guessed count on a database shared across teams.**

### 11.1. Stop on Unexpected Changes

If after the first update, **history** shows a different number or order of new changesets than expected, do not proceed with the original count. Recompute scope from reality or rebuild the test baseline.

## 12. Self-Contained Changelog Example for Hands-On Practice

Assume PostgreSQL has schema **public** and the practice database does not yet have table **lab_order_note**. Create an illustrative YAML changelog with two changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "lab-001-create-order-note"
      author: "training-team"
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - not:
            - tableExists:
                schemaName: public
                tableName: lab_order_note
      changes:
        - createTable:
            schemaName: public
            tableName: lab_order_note
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    nullable: false
              - column:
                  name: note_text
                  type: varchar(500)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: public
            tableName: lab_order_note

  - changeSet:
      id: "lab-002-order-note-index"
      author: "training-team"
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: lab_order_note
      changes:
        - createIndex:
            schemaName: public
            tableName: lab_order_note
            indexName: idx_lab_order_note_order_id
            columns:
              - column:
                  name: order_id
      rollback:
        - dropIndex:
            schemaName: public
            tableName: lab_order_note
            indexName: idx_lab_order_note_order_id
~~~

### 12.1. Why Split Into Two Changesets?

- **lab-001** creates the table.
- **lab-002** creates the dependent index on that table.
- Each changeset has its own ID, preconditions, and rollback.
- If the index fails, the table was already created and recorded from the prior changeset; investigation/recovery is cleaner.
- When rolling back both, the index is removed first, then the table in dependency order.

Do not apply this changelog to a database that already has objects with the same names. Preconditions use **HALT** to expose conflicts instead of silently marking them ran.

### 12.2. Note on Data Rollback

**dropTable** will wipe data in **lab_order_note** if the application wrote rows after update. Thus this example is solely for a disposable practice database. In production, adding a rollback block does not mean you have a sufficiently safe data recovery plan.

## 13. SQL Assertion Suite for Each Stage

In PostgreSQL, you can check existence of the table and index using **to_regclass**:

~~~sql
SELECT
    to_regclass('public.lab_order_note') IS NOT NULL
        AS table_exists,
    to_regclass('public.idx_lab_order_note_order_id') IS NOT NULL
        AS index_exists;
~~~

Expectations:

| Stage | table_exists | index_exists |
|---|---|---|
| **S0**: before update | false | false |
| **S1**: after update | true | true |
| **S0'**: after rollback | false | false |
| **S1'**: after re-update | true | true |

This checks both required objects, yet does not prove the entire schema. Where critical, also verify columns, data types, nullability, and constraints.

Column metadata query example:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    character_maximum_length
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'lab_order_note'
ORDER BY ordinal_position;
~~~

After update and re-update, expect columns id, order_id, and note_text with the exact types/constraints from the changelog.

## 14. `DATABASECHANGELOG` History Assertions

History must be checked alongside schema.

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
WHERE AUTHOR = 'training-team'
  AND ID IN (
      'lab-001-create-order-note',
      'lab-002-order-note-index'
  )
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Assuming the database has no leftover rows from prior tests:

| Stage | Expected practice history rows |
|---|---|
| Before update | None |
| After update | Both changesets recorded per Liquibase rules |
| After successful rollback | Corresponding rows typically removed from DATABASECHANGELOG state |
| After re-update | Both changesets recorded again |

**DATEEXECUTED** and **DEPLOYMENT_ID** values can differ between the two update runs; never treat differing timestamps/IDs as a test failure.

**Important:** DATABASECHANGELOG is not an append-only audit log preserving every event; a successful rollback can delete the changeset's history row. To audit every up/down/up run, store CI/CD logs and events separately.

## 15. True Testing Compares Invariants, Not Just Row Counts

An assertion suite should describe a **state contract** instead of merely looking for "two new rows" in history.

Example post-update contract:

~~~text
- Table public.lab_order_note exists.
- Column id is BIGINT PRIMARY KEY, NOT NULL.
- Column order_id is BIGINT NOT NULL.
- Column note_text is VARCHAR(500) NOT NULL.
- Index idx_lab_order_note_order_id exists on order_id.
- Both changesets are recorded by Liquibase with expected identities.
~~~

After rollback:

~~~text
- Table public.lab_order_note no longer exists.
- Dependent index no longer exists.
- Rolled-back changeset records are no longer in applied state.
- Baseline objects remain untouched and undeleted.
~~~

After re-update:

~~~text
- Post-update schema contract holds again.
- No duplicate objects, duplicate indexes, or unexpected changes exist.
- Changesets are recorded per Liquibase mechanics.
~~~

Criteria must adapt to migration type. For data migrations, add invariants for **row counts, business values, referential keys, and data integrity**.

## 16. Running Update Twice Without Rollback: Duplicate-Execution Check

In addition to the three core stages, add a check:

~~~bash
liquibase --changelog-file=db/changelog/training.yaml update
liquibase --changelog-file=db/changelog/training.yaml status --verbose
liquibase --changelog-file=db/changelog/training.yaml update
~~~

For standard already-recorded changesets, the second update must not try to CREATE TABLE or CREATE INDEX again. If duplicates occur, investigate:

- Did ID/AUTHOR/FILENAME change?
- Was the changelog included via a different path?
- Are **runAlways** or **runOnChange** set?
- Is DATABASECHANGELOG in a different schema?
- Did someone edit/delete history or roll back beforehand?

This tests **no unintended re-runs**. It differs from re-updating after rollback, where reverted changesets legitimately return to pending state.

## 17. Preconditions Can Strongly Affect Testing

Preconditions check database state before a changeset runs. Example:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - not:
      - tableExists:
          tableName: lab_order_note
          schemaName: public
~~~

Before update: table does not exist, condition passes.

After update: table exists, yet the changeset is already recorded so it is normally skipped.

After rollback: table was removed, the change becomes eligible again, and the condition passes again.

This is the expected behavior of local preconditions across an up/down/up cycle.

### 17.1. Wrong Precondition Scope Can Break the Cycle

If **NOT tableExists** is placed at the **changelog level**, the second update may be blocked because the table was created cleanly; "table does not exist yet" applies only at the moment the table-creating changeset runs.

For dependent migrations, place preconditions at the appropriate scope rather than applying transient state checks globally across the entire changelog.

### 17.2. `MARK_RAN` Can Produce False Passes

Using **onFail:MARK_RAN** lets a changeset be recorded without executing SQL. After update, the CLI may report zero errors while the required table/column still does not exist.

When testing, distinguish **EXECTYPE=MARK_RAN** from **EXECUTED** and inspect live metadata rather than counting history rows alone.

## 18. How `runAlways` and `runOnChange` Affect Testing

These two attributes alter changeset re-execution behavior:

- **runAlways:true**: allows the changeset to run on every update meeting conditions.
- **runOnChange:true**: allows re-running when checksum changes per Liquibase rules, often used for views/procedures.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "refresh-summary-view"
      author: "reporting-team"
      runOnChange: true
      changes:
        - createView:
            viewName: customer_summary
            replaceIfExists: true
            selectQuery: "SELECT id, email FROM customer"
~~~

**Double-update** or **up/down/up** tests must account for these re-run mechanics. Never assume one changeset record always corresponds to a single SQL execution.

### 18.1. Non-Idempotent Data SQL Is Hazardous

Consider this changeset:

~~~sql
UPDATE account_balance
SET amount = amount + 100;
~~~

If re-run, values increase by 100 each time. Liquibase's ability to re-run a changeset does not make the SQL **idempotent**.

For data migrations—especially with runAlways/runOnChange or post-rollback remediation—verify safe re-runnability, affected row scope, and recovery methods.

## 19. DML Rollback Needs a Data Preservation Strategy

Suppose a migration updates NULL values:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

A naive rollback:

~~~sql
UPDATE customer
SET status = NULL
WHERE status = 'ACTIVE';
~~~

is wrong if valid ACTIVE rows existed prior to the migration. It erases information on rows the migration never touched.

For a meaningful rollback, design one of these upfront:

- Record keys and original values of modified rows in a managed backup/audit table.
- Use reliable markers or transaction IDs to pinpoint the exact row set.
- Transition data through an intermediate state with a clean inverse.
- Restore from a copy/snapshot when integrity demands it.
- Choose a controlled **forward fix** if reversing data is unsafe.

Up/down/up testing must verify **data contents**, not merely that UPDATE ran and rollback threw no exceptions.

## 20. Rolling Back SQL Objects: Views, Functions, and Procedures

A changeset may create or replace a view/function:

~~~sql
CREATE OR REPLACE VIEW customer_summary AS
SELECT id, email
FROM customer;
~~~

If the view **already existed prior to migration**, rolling back with:

~~~sql
DROP VIEW customer_summary;
~~~

will delete the pre-existing view rather than restoring its prior definition.

For pre-existing objects, save the **baseline definition** and design rollback to recreate the old definition. If the changeset creates an entirely new object, DROP can be a suitable rollback provided no dependents exist.

For complex SQL:

- Check **splitStatements**, **endDelimiter**, and DBMS dialect.
- Preview planned rollback SQL.
- Test the workflow on the real DBMS/driver.
- Verify the object across all three stages, e.g., invoking the function or querying the view.
- Never treat re-running CREATE OR REPLACE as proof that rollback worked.

## 21. Auto-Committing DDL and Partially Non-Revertible Cycles

DDL behavior varies by DBMS:

| DBMS | Special risk during up/down/up |
|---|---|
| **PostgreSQL** | Most DDL is transactional; certain statements like CREATE INDEX CONCURRENTLY must run outside transactions |
| **MySQL/MariaDB** | Most DDL implicitly commits; mid-changeset errors can leave altered schema behind |
| **Oracle** | DDL generally triggers implicit commits; preceding DML may commit prematurely |
| **SQL Server** | Most DDL is transactional, with command/mode exceptions |
| **SQLite** | DDL is generally transactional, though schema edits and locking have specific traits |

**A successful Liquibase rollback does not prove the original operation ran inside one transaction.** It may simply be a sequence of reverse SQL statements executed on already-committed schema.

### 21.1. The `CREATE INDEX CONCURRENTLY` Case in PostgreSQL

SQL:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON public.orders (created_at);
~~~

This statement cannot run inside a transaction block. The changeset may need **runInTransaction:false**, and interruption can leave an invalid index behind.

When testing rollback and re-run:

1. Check whether the index exists.
2. Check whether the index is valid.
3. Check whether rollback SQL respects transaction rules.
4. Never blindly retry if an index was partially built.
5. Inspect Liquibase history after every step.

### 21.2. The Implicit-Commit MySQL DDL Case

If a changeset adds a column and a subsequent UPDATE fails, the column may remain even though the changeset was not recorded as EXECUTED. In that case, **`update-testing-rollback` does not guarantee state will fix itself cleanly**.

First inspect live schema/data, determine what succeeded, and plan reconciliation. Never treat manual `DATABASECHANGELOG` edits as a default fix.

## 22. Test Passes Yet Still Risks Data Destruction

A script might:

1. CREATE a new TABLE.
2. ROLLBACK via DROP TABLE.
3. CREATE TABLE again.

And every command succeeds.

Yet if a user or test fixture inserts data into the table between update and rollback, DROP TABLE wipes that data. After re-update, schema matches while data is gone.

Therefore, distinguish:

- **Schema reversibility:** objects are created and removed cleanly.
- **Data preservation:** existing or post-migration data is kept intact.
- **Application compatibility:** old/new apps function through intermediate states.
- **Operational recoverability:** a plan exists if a step halts partway.

Automated testing is a useful prerequisite, not a safety certificate for production rollback.

## 23. Investigating When Rollback Fails Mid-Way

A hazardous scenario:

~~~text
S1: create table + add column + add index
Rollback:
  1. Drop index succeeds
  2. Drop column fails due to dependent constraint
  3. Drop table never ran
~~~

The database is now in an **intermediate** state matching neither S0 nor S1.

Handling workflow:

1. Halt further operations and disable auto-retries.
2. Record the failing changeset/statement and already-executed SQL.
3. Inspect history and live state of every object.
4. Determine DBMS behavior, transaction boundaries, and DDL implicit commits.
5. Check which rows rollback already removed from DATABASECHANGELOG.
6. Choose a recovery plan from live facts: finish rollback, forward fix, or restore.
7. Test the recovery plan on a database copy before applying it.
8. Document the incident and expand the test suite.

**Never immediately attempt re-update while rollback is only half-done.** With a mismatched baseline, re-update can collide with leftover objects or duplicate data.

## 24. Testing Retry Behavior After a Failed Update

The up/down/up cycle should be supplemented with a **failed-update-before-rollback** scenario in test environments, especially on DBMSs with implicit commits.

Example changeset attempting:

~~~sql
CREATE TABLE retry_probe (id BIGINT PRIMARY KEY);
CREATE TABLE retry_probe (id BIGINT PRIMARY KEY);
~~~

The second statement tries to create a table with the same name and is expected to fail. This is strictly a deliberate fault-injection test on a disposable database.

### On PostgreSQL

If both DDL statements run inside a valid transaction, the first CREATE TABLE can be rolled back when the changeset fails.

### On MySQL

CREATE TABLE generally triggers an implicit commit; after the second statement fails, the table may still exist even though the changeset did not record completion.

### Lessons Learned

- Never infer schema state solely from exit code.
- Never use unconditional retries.
- Never manually mark **MARK_RAN** just because the table already exists.
- Inspect both live schema and DATABASECHANGELOG before deciding remediation.

This is **failure-recovery testing**, distinct from rollback testing of a cleanly executed changeset.

## 25. Managing Database Locks During Rollback Testing

Liquibase typically uses **DATABASECHANGELOGLOCK** to coordinate migrations. In CI tests, if multiple jobs target the same database, they can contend for locks or unexpectedly alter the baseline.

Principles:

- Each migration integration test job should use an isolated database/schema or explicit orchestration.
- Never run parallel updates/rollbacks against one database from independent pipelines.
- If a lock remains after a failed job, confirm no Liquibase process is still running before clearing it.
- Never forcibly release the lock while another migration is active.
- Liquibase locks do not replace DBMS transactions or DDL locks.

A "clean" pipeline must ensure **no other actor writes to the database** while verifying S0 → S1 → S0' → S1'.

## 26. Designing CI/CD Automation

This test can serve as a mandatory gate before releasing a changelog.

Conceptual pipeline example:

~~~text
Stage 1 — Prepare
  - Provision isolated test database
  - Load matching baseline schema/data
  - Configure pinned Liquibase/driver/DBMS versions

Stage 2 — Preflight
  - Validate changelog
  - Verify JDBC URL/schema and initial history
  - Inspect pending changeset set
  - Generate update and rollback SQL for review

Stage 3 — Execute
  - Update -> verify S1
  - Rollback -> verify S0'
  - Re-update -> verify S1'

Stage 4 — Report
  - Reconcile DATABASECHANGELOG
  - Emit assertion results
  - Archive logs, versions, artifact hash, deployment ID
  - Clean up test database per policy
~~~

You can use **update-testing-rollback** in Stage 3 if observability and control suffice; when per-stage assertions are needed, split Stage 3 into explicit commands.

### 26.1. Why Not Rely Solely on Exit Code?

Exit code only shows how the tool evaluated the command. A rollback can:

- Execute cleanly yet destroy data.
- Use MARK_RAN or filters, changing the active changeset set unexpectedly.
- Update history while leaving schema drift behind.
- Succeed quickly on a tiny test DB while holding long locks in production.

Therefore, CI/CD gates must combine **exit code + schema/data assertions + history checks + rollback scope review**.

### 26.2. Never Expose Secrets

Never embed database passwords in shared scripts or logs. Use a secret manager or protected environment variables. Ensure logs print synthetic test data, never personal data even from anonymized production copies.

## 27. Multi-DBMS Testing Matrix

For products supporting multiple DBMSs, a passing test on PostgreSQL does not prove the changelog works on MySQL or SQL Server.

Suggested matrix:

| Test | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| Validate changelog | Yes | Yes | Yes | Yes |
| Dialect-accurate update SQL | Verify | Verify | Verify | Verify |
| Dialect-accurate rollback SQL | Verify | Verify | Verify | Verify |
| Transaction and DDL behavior | Verify | Verify implicit commits | Verify exceptions | Verify implicit commits |
| Up/down/up on isolated DB | Yes | Yes | Yes | Yes |
| Schema/data assertions | Yes | Yes | Yes | Yes |
| Mid-failure recovery | Risk-based | Risk-based | Risk-based | Risk-based |

You do not need to test every DBMS if your system targets only one. However, if one changelog is shared across engines, verify every officially supported target.

### 27.1. Dialect Differences in Rollback SQL

A rollback SQL statement like:

~~~sql
DROP INDEX idx_lab_order_note_order_id;
~~~

may run on PostgreSQL, whereas other DBMSs require the table/schema name or different syntax. Use Liquibase's **dropIndex** change type where supported to reduce dialect bugs, and still inspect target-generated SQL.

## 28. Metrics and Logs to Archive After Testing

A complete test report should capture:

| Field | Example content |
|---|---|
| **Changelog artifact** | Commit hash or build ID |
| **Liquibase version** | Actual runtime version |
| **DBMS/version** | Tested PostgreSQL version |
| **JDBC driver/executor** | Driver and execution mode |
| **Target database/schema** | Secret-free test environment identifier |
| **Initial pending list** | ID + AUTHOR + FILENAME |
| **S1 result** | Post-update schema/data assertions |
| **S0' result** | Post-rollback assertions |
| **S1' result** | Post-re-update assertions |
| **Rollback SQL reviewed** | Yes/no, corresponding artifact or log |
| **EXECTYPE** | EXECUTED/MARK_RAN/RERAN where relevant |
| **DEPLOYMENT_ID** | Recorded operation group ID, if present |
| **Error details** | Failing statement and cause if failed |
| **Verdict** | Pass/Fail against explicit invariants |

Never require **DATEEXECUTED** or **DEPLOYMENT_ID** after re-update to match the initial update. They are execution-run metadata, not business-schema invariants.

## 29. Case Study: Rollback Succeeds in SQL Yet Loses Data

**Context:** a changeset creates a table storing order feedback:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-create-feedback"
      author: "orders-team"
      changes:
        - createTable:
            tableName: order_feedback
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
              - column:
                  name: feedback_text
                  type: varchar(1000)
      rollback:
        - dropTable:
            tableName: order_feedback
~~~

In disposable testing:

1. Update creates the table.
2. Rollback drops the table.
3. Re-update recreates the table.

Technical results may PASS.

Yet in production, customers submitted feedback after update. Rolling back via DROP TABLE wipes out the new data. Re-updating creates an empty table and **does not restore the feedback**.

### 29.1. Case Study Takeaways

Up/down/up testing verifies **schema reproducibility**, yet still cannot prove **business recovery**. Safe production rollbacks may require:

- Keeping old tables and switching only read/write paths during transition.
- Adding backup or data-export steps prior to destructive changes.
- Applying expand–migrate–contract with a compatibility window.
- Preparing a forward fix instead of destructive rollback.
- Verifying retention, backup/restore, and data-compliance rules.

## 30. Case Study: `MARK_RAN` Precondition Hides a Missing Migration

**Context:** a changeset adds column **orders.status** with a local precondition:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - onError: HALT
  - not:
      - columnExists:
          tableName: orders
          columnName: status
~~~

If the status column already exists with the **wrong data type**, the precondition fails and Liquibase can mark it MARK_RAN without executing the change.

A test checking only history or exit code may falsely PASS. Yet the database violates the required column type contract.

**How to design the test properly:**

1. Inspect the actual definition of `orders.status` in the catalog.
2. Distinguish EXECTYPE values in DATABASECHANGELOG.
3. Ensure preconditions capture full business assumptions.
4. Choose HALT when unexpected state needs investigation.
5. Use MARK_RAN only when state equivalence has been proven with explicit criteria.

## 31. Common Errors When Testing Up/Down/Up

| Symptom | Possible cause | Fix |
|---|---|---|
| `update-testing-rollback` not recognized by CLI | Different version/support mode | Check version help/docs; use manual workflow if appropriate |
| Update succeeds, rollback has no SQL | Change type lacks auto rollback or missing custom rollback | Write verified rollback; preview rollback SQL |
| Rollback DROP TABLE wipes data | Destructive rollback | Test only on isolated DB; plan backup/forward fix |
| After rollback, re-update errors table exists | Leftover DDL from failed rollback/implicit commit | Inspect catalog and history; reconcile before retrying |
| After rollback, changeset missing from history | Liquibase removed the record on revert | Use pipeline logs for event auditing |
| Re-update skips changeset | Context/labels/dbms or history differs from expectation | Check status and runtime configuration |
| Rollback SQL out of order | Missed index/constraint/view dependencies | Order rollback by dependency graph |
| EXECTYPE=MARK_RAN yet schema missing | Precondition marked ran without executing | Assert invariants, not just history |
| Re-run DML SQL doubles effect | Non-idempotent SQL, runAlways/runOnChange | Design safe row targeting and markers |
| MySQL/Oracle fails to revert DDL as expected | Implicit commits | Design active rollbacks; split changesets |
| PostgreSQL concurrent index stuck invalid | Interrupted outside transaction | Inspect catalog and clean index before retrying |
| Rollback-count picks wrong changeset | Other changes recorded or wrong count | Use isolated baseline and verified scope |
| CI passes yet schema differs from expectation | Missing schema/data assertions | Assert invariants at every stage |
| Test passes on H2 yet fails in production | Different DBMS/dialect/transactions | Test on target DBMS |
| Test locked out by another job | Multiple pipelines sharing database | Isolate databases or coordinate jobs |
| Checksum mismatch after editing old changeset | Edited already-deployed content | Add new changeset; reconcile against old artifact |

## 32. Capstone Lab: Full Three-Stage Test

**Goal:** use the **lab_order_note** changelog from earlier to verify update, rollback, and re-update on PostgreSQL.

### Step 1: Prepare

- Create a disposable PostgreSQL database without the practice table/index.
- Set connection properties and pin the Liquibase version.
- Save the practice changelog and confirm the right path loads.
- Run validate, status, and history.
- Record **to_regclass** query output: neither table nor index exists yet.

### Step 2: Inspect SQL

- Run update-sql.
- Preview rollback SQL for a controlled tag or changeset count.
- Confirm no unexpected DDL and valid dependency ordering.

### Step 3: First Update

~~~bash
liquibase --changelog-file=db/changelog/training.yaml update
~~~

Then verify:

- Table and index exist.
- Columns and constraints meet the contract.
- Both changesets are recorded in DATABASECHANGELOG.
- No unexpected changesets appear in the update log.

### Step 4: Rollback

Use the verified, SQL-previewed rollback method, e.g., count-based rollback on the isolated test environment:

~~~bash
liquibase --changelog-file=db/changelog/training.yaml \
  rollback-count --count=2
~~~

Then verify:

- Table and index no longer exist.
- Both changesets are no longer recorded as applied in DATABASECHANGELOG state.
- Other baseline objects remain intact.

### Step 5: Re-Update

~~~bash
liquibase --changelog-file=db/changelog/training.yaml update
~~~

Re-verify the entire schema contract from step 3. Cross-check history without requiring timestamps/deployment IDs to match the first run.

### Step 6: Compare

Build a summary table:

| Assertion | Before update | After update | After rollback | After re-update |
|---|---|---|---|---|
| Table exists | false | true | false | true |
| Index exists | false | true | false | true |
| Column types/names valid | N/A | PASS | N/A | PASS |
| Changesets recorded | 0 | 2 | 0 | 2 |
| Baseline objects unchanged | PASS | PASS | PASS | PASS |

If any assertion fails, the test must fail even if earlier Liquibase commands returned exit code 0.

### Step 7: Test the Combined Command

If supported by your Liquibase version, reset the practice database back to baseline and run:

~~~bash
liquibase --changelog-file=db/changelog/training.yaml \
  update-testing-rollback
~~~

Compare results against the manual cycle. Ensure resets follow approved procedures on disposable databases only. Never manually delete DATABASECHANGELOG rows to fake a baseline reset.

## 33. Self-Check Questions

**1. Why test update → rollback → re-update?**

To verify the forward path, reverse path, and ability to reapply changes cleanly after returning to baseline.

**2. Does this cycle prove production data is preserved?**

No. A rollback can destroy data created post-update. Separate data assertions and recovery plans are required.

**3. Is `update-testing-rollback` safe to run on production?**

No. It executes real rollback operations, risking outages or data loss. Run it only on isolated test databases.

**4. Does `update-sql` replace testing rollback?**

No. It only generates planned SQL without verifying transactions, privileges, locks, or live data state.

**5. How do transaction rollback and Liquibase rollback differ?**

Transaction rollback undoes uncommitted changes inside a DBMS-supported transaction. Liquibase rollback executes reverse changes per the migration plan.

**6. If a changeset row disappears from DATABASECHANGELOG after rollback, does that mean it never ran?**

No. Rollback can remove history rows, so CI/CD logs are needed to audit every event.

**7. Why can re-update fail on MySQL after a failed update?**

Because DDL may have implicitly committed, leaving objects behind even though the changeset never recorded completion.

**8. Why avoid using `onFail:MARK_RAN` to make tests PASS easily?**

Because it can mark changes handled without executing SQL, making history look clean while the schema is wrong.

**9. Why must `rollback-count` be used carefully?**

Because the latest changeset count can differ from expectations if other database activity or filter changes occurred.

**10. After re-update, must DATEEXECUTED match the first run?**

No. Timestamps and deployment IDs are run metadata, not schema invariants.

**11. Can a `CREATE OR REPLACE` view always roll back via DROP VIEW?**

No. If the view existed before the migration, DROP VIEW deletes it instead of restoring the previous definition.

**12. What should CI verify besides exit code?**

Live schema and data, changeset history, rollback scope, planned SQL, repeatability, and defined invariants.

## 34. Complete Pre-Approval Rollback Checklist

- [ ] Identified an isolated test database or authorized copy for destructive testing.
- [ ] Confirmed JDBC URL, metadata schema, user, and Liquibase/driver/DBMS versions.
- [ ] Pinned changelog artifact and pending changeset set.
- [ ] Recorded baseline S0 and invariants to preserve.
- [ ] Ran validate and reviewed `update-sql`.
- [ ] Reviewed rollback SQL for a verified scope.
- [ ] Never chose `rollback-count` by guesswork on shared databases.
- [ ] Distinguished Liquibase rollback from transaction rollback and backup/restore.
- [ ] Accounted for auto-committing DDL and operations requiring `runInTransaction:false`.
- [ ] Provided custom rollbacks for SQL/change types lacking automatic rollback.
- [ ] Assessed data loss, dependencies, and out-of-database side effects.
- [ ] Added schema/data assertions after S1, S0', and S1'.
- [ ] Checked ID/AUTHOR/FILENAME and EXECTYPE in DATABASECHANGELOG.
- [ ] Accounted for MARK_RAN, runAlways, runOnChange, and filter variations.
- [ ] Tested double-update without rollback where required by scenarios.
- [ ] Prepared a plan for mid-rollback failures without blind retries.
- [ ] CI runs on isolated databases with no competing migration jobs.
- [ ] CI/CD logs track rolled-back changesets no longer present in history.
- [ ] Tested on the real supported DBMS, not solely H2 or mocks.
- [ ] Never edited old changesets or DATABASECHANGELOG to mask checksums/identities.
- [ ] Verified backup/restore or forward-fix plans exist for high-risk changes.
- [ ] Never run up/down/up tests against live user-facing production.

**Conclusion:** testing **update → rollback → re-update** verifies both migration directions and the ability to reapply changesets after returning to baseline. The **update-testing-rollback** command is convenient when supported by your project's Liquibase version; a manual workflow allows deep observation and checks at each stage. Either way, pass criteria must rest on **reviewed SQL, live schema/data state, DATABASECHANGELOG history, and business invariants** — never exit codes alone. This approach increases catching rollback defects before production and builds a verified migration recovery workflow across environments.
