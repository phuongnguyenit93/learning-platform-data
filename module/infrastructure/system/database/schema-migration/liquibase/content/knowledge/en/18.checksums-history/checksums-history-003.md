# Choosing Forward Fix with a New Changeset Instead of Editing History

A Liquibase migration has already run in production, and it has a flaw: a column length is too short, data was updated incorrectly, an index is missing, or a constraint is inappropriate. The tempting shortcut is to open the old changelog file, edit the SQL or parameters, and redeploy. **This is usually the wrong decision**: the database has recorded the execution of the old changeset in its history, while the edited source now describes a different state. Liquibase may report a checksum mismatch; even if it does not raise an error, editing old code will not automatically re-execute an already-recorded change.

The primary remediation principle is **forward fix**: keep the deployed changeset definition untouched and create a **new changeset** to transition the database from its existing state to the desired state. This lesson belongs to the **Checksums and History** chapter of the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, aiming to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. The Nature of "Never Edit History"

Liquibase does not treat each changelog file as a declarative final schema description that automatically reconciles all objects on every run. It reads a **list of changesets**, compares them against the database's history, and decides which changesets need to run.

A released changeset has two sides:

1. **Definition in version control:** statements, author, ID, identifying path, conditions, and metadata.
2. **Trace in the database:** a record in `DATABASECHANGELOG` showing how Liquibase processed that changeset at a point in time.

If you edit the definition after the database has run it, these two sides can fall out of sync. History is not "rewritten" simply because a source file was edited. Any subsequent change must be expressed as a **new state transition** so both Liquibase and humans can trace it.

### 1.1. Right vs. Wrong Timeline

~~~mermaid
flowchart TD
    A["001 already ran: email VARCHAR(80)"] --> B{"Need to expand to VARCHAR(255)"}
    B -->|"Edit 001 directly"| C["Source differs from recorded history"]
    C --> D["Risks checksum mismatch; change is not applied"]
    B -->|"Create changeset 002"| E["001 stays intact, 002 alters column type"]
    E --> F["DATABASECHANGELOG records 002 as well"]
    F --> G["Easy to trace, upgrade, and verify across environments"]
~~~

**Forward fix does not mean every change must be pushed straight to production.** It is how you manage history once you determine the old migration exists in at least one database that must be preserved. For changes that have never been released or executed in any environment, the team can still edit them before finalizing a release, provided you **verify that condition with certainty** and coordinate with any branches or distributed artifacts.

## 2. Identifiers, Checksums, and DATABASECHANGELOG

Liquibase typically identifies a changeset by the triplet **`id`, `author`, and changelog identifying path**. This path can be preserved using `logicalFilePath` when a physical file is renamed or moved.

After a changeset is executed or recorded, the `DATABASECHANGELOG` table contains typical fields:

| Field | Role | What to remember when forward-fixing |
|---|---|---|
| `ID` | Changeset ID. | Do not reuse an old ID for a different change with the same author/path. |
| `AUTHOR` | Author or owning team. | Changing the author of an old changeset can turn it into a different identifier. |
| `FILENAME` | Changelog identifying path. | Moving a file without preserving its logical path can cause an old changeset to look new. |
| `DATEEXECUTED` | Timestamp when execution was recorded. | A historical trace, not a re-runnable SQL command. |
| `ORDEREXECUTED` | Recorded execution order. | Useful when investigating migrations before/after an error. |
| `EXECTYPE` | Status such as `EXECUTED`, `MARK_RAN`, or `RERAN` depending on the case. | `MARK_RAN` does not prove the SQL ran. |
| `MD5SUM` | Checksum of the recorded changeset definition. | A difference can cause a validation error or a configured re-run mechanism. |

Read-only query:

~~~sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED,
       ORDEREXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

This example query assumes Liquibase uses the default table name. If your project customizes `databaseChangeLogTableName` or the metadata schema, adjust the table name/connection context accordingly.

### 2.1. What Does a Checksum Protect?

A Liquibase checksum is a value used to detect **changes in the parts of a recorded changeset definition included in Liquibase's checksum calculation**. Do not think of the checksum as a comprehensive cryptographic signature of the repository or entire schema. Certain metadata, comments, or representation differences may not change the checksum depending on change type and Liquibase version; conversely, editing SQL or values of an already-run change always requires careful examination.

When Liquibase detects that an old changeset's content is incompatible with its historical checksum, `validate` or `update` may raise an error. This is a **history-protection signal**, not a nuisance to disable arbitrarily.

### 2.2. Why Editing Old SQL Does Not Automatically Fix the Database

Suppose `001` is already recorded as `EXECUTED`. Then you change the column from `VARCHAR(80)` to `VARCHAR(255)` inside changeset `001` itself:

- If the checksum is considered invalid, Liquibase may **halt validation/update**.
- If a difference does not affect the checksum or was accepted via a special mechanism, Liquibase also **does not automatically** generate an `ALTER COLUMN` statement to "patch" the deployed schema.
- If you change the ID/author/path to force Liquibase to treat it as a new changeset, the original `CREATE TABLE` operation may re-run and fail, or worse, create duplicate data.

Therefore, express a **proper supplemental migration** instead of trying to make a past file "look right".

## 3. Running Example: Email Too Short After Deployment

Suppose the customer service already released its first changeset creating the `customer_record` table, but `email VARCHAR(80)` is too short for a new requirement. Production has already run `001` successfully.

### 3.1. The Old Definition Must Be Preserved

Initial YAML changelog file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: db-team
      changes:
        - createTable:
            tableName: customer_record
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(80)
                  constraints:
                    nullable: false
~~~

Since production has already run `001`, **do not change** `VARCHAR(80)` to `VARCHAR(255)` in this changeset. The old changelog continues to accurately describe the historical migration step.

### 3.2. Add a New Changeset to Forward Fix

Append **a new element** to the `databaseChangeLog` array (keeping `001` intact):

~~~yaml
  - changeSet:
      id: 002-expand-customer-email
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_record
        - columnExists:
            tableName: customer_record
            columnName: email
      changes:
        - modifyDataType:
            tableName: customer_record
            columnName: email
            newDataType: VARCHAR(255)
~~~

The snippet in section 3.2 is the **next array element**, not a standalone YAML changelog if copied on its own. In the real file, place it directly after `001` at the proper indentation level. The preconditions only check that the table/column **exists**; they do not verify that the current type is `VARCHAR(80)`. In systems at risk of schema drift, add metadata verification or DBMS-specific conditions before altering the type.

`modifyDataType` also does not behave or roll back identically across all DBMSs. Verify Liquibase version support, generated SQL, lock duration, indexes, and actual data. Do not automatically assume you can roll back from `VARCHAR(255)` to `VARCHAR(80)` once emails longer than 80 characters exist.

### 3.3. Expected Outcome Across Three Environments

| Environment | Pre-release state | Expected outcome |
|---|---|---|
| Development | Already ran `001`, has not run `002`. | `002` is recognized as pending; after `update` the column is widened. |
| Staging | Already ran `001` like production. | `002` runs on representative data; test the application with long emails. |
| Empty database | No history yet. | Liquibase runs `001` then `002` in order to reach the final schema. |

The strength of a forward fix is that **the same history sequence produces the final state** from both a fresh database and an already-deployed database, provided each changeset's assumptions hold.

If an environment never ran `001` yet had the table created manually, that is a **baseline/schema drift** situation—you cannot conclude that "just adding `002`" will make everything fine. You must investigate and create an approved synchronization plan.

## 4. DDL Forward Fix and DML Forward Fix Differ

Changing a column type, adding an index, or adding a constraint is a **schema correction**. Fixing old data or backfilling is a **data correction**. Both groups carry distinct risks and should usually be separated into distinct changesets for easier verification.

### 4.1. Example of a Conditional Data Fix

Suppose an earlier release accidentally stored `status = 'enabled'` while the new contract requires `ACTIVE`. Once confirmed that this is a valid conversion rule for all affected data, create a **new** changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-normalize-customer-status
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_record
        - columnExists:
            tableName: customer_record
            columnName: status
      changes:
        - sql:
            sql: >
              UPDATE customer_record
              SET status = 'ACTIVE'
              WHERE status = 'enabled'
~~~

This is a **structurally standalone** changelog to illustrate a data change, assuming the `status` column already exists and carries the business meaning described. On a real system, place the changeset in the right position after the migrations that create the column; do not run it without verifying value policies and affected row counts.

The `WHERE status = 'enabled'` condition makes the SQL **value-idempotent** for this specific normalization: rows already converted to `ACTIVE` are not modified again. However, that does not mean the change is completely risk-free:

- Old application instances may still write `enabled` during a rolling deployment.
- The condition must account for case sensitivity or whitespace according to business conventions.
- On a large table, `UPDATE` can hold locks for a long time, increase WAL/binlog volume, and affect replication.
- If original values must be restored, rolling back `ACTIVE` to `enabled` is **unsafe** if legitimate `ACTIVE` rows already existed beforehand; the origin information is lost.

For sensitive data, design auditing, backups, or row-level mapping; when a large backfill is needed, consider batching and an appropriate expand–migrate–contract strategy.

### 4.2. Do Not Edit an Old Migration to "Optimize" Already-Executed Data

If an old changeset ran `UPDATE customer_record SET status = 'ACTIVE'` without a `WHERE` clause, do not just add `WHERE` to that already-run changeset and expect production to fix itself. The new SQL can only affect databases that have never run that changeset; environments that already recorded its history will not re-execute it. The result can produce **two different behavioral histories under the same ID**, making auditing very difficult.

The forward-fix solution is to describe precisely what needs to be done **from the current state**: identify affected rows, recovery conditions, and a new migration to correct values or restore from trusted source data.

## 5. Decision Rules: When Can an Old Changeset Be Edited?

Not every edit in a repository is forbidden; the question is **whether deployment history already exists**.

| Situation | Decision to consider | Why |
|---|---|---|
| New changeset is on a personal branch, guaranteed never to have run on any database that must be preserved | Can be edited directly before release. | No committed history needs to be preserved yet. |
| Changeset is already merged or artifact distributed, unclear who has run it | **Do not edit on a whim**; check environment histories first. | It may already have been applied to a database outside a developer's machine. |
| Changeset is already `EXECUTED` on staging or production | Keep unchanged; create a forward-fix changeset. | Preserves history and avoids checksum mismatches. |
| Changeset is `MARK_RAN` | Do not treat as never having existed; investigate conditions and schema before editing. | History already recorded it even though SQL did not execute. |
| Changeset uses `runOnChange` to manage a replaceable view/function | Consider updating per **designed policy**, and re-test. | This is an intentional exception, not a license to edit any migration. |
| Changeset partially ran and failed, no new `EXECUTED` record yet | Inspect actual state; do not rush to add/edit and retry. | DDL may have committed even though history did not record it. |
| Editing comments or formatting only | Check checksum impact and policy; do not assume harmlessness. | Checksum behavior depends on the change and version. |

**Safe operational principle:** from the moment a migration could have been run by someone else, treat the changeset as part of **immutable history** until proven otherwise.

## 6. Why Not Edit DATABASECHANGELOG Directly?

`DATABASECHANGELOG` is the metadata table Liquibase uses to reconcile identifiers, checksums, and execution status. Manually changing `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, or deleting rows can cause Liquibase to:

- Treat an already-run changeset as new and attempt to re-execute it.
- Skip a changeset that was never executed in the database.
- Accept a definition that does not match the actual schema.
- Produce a history that is no longer trustworthy for rollback or auditing.

In particular, **deleting a history row does not undo the SQL** the changeset ran. Conversely, manually inserting a history row does not create a table, column, or data. Both actions can cause history and schema to drift apart.

When metadata genuinely must be synchronized after a real incident, there must be a verified plan: backup, schema/data inspection, exact changeset identification, per-environment assessment, metadata-change approval, and post-change reconciliation. That is an **incident-response exception**, not the default forward-fix approach.

## 7. Distinguishing Recovery Tools from a Forward Fix

The following commands/mechanisms are useful in specific cases, but they **do not replace** a forward-fix changeset when the actual schema or data must change:

| Tool / mechanism | What it actually does | What it does NOT do | Risk if abused |
|---|---|---|---|
| `clearCheckSums` | Clears stored checksums so Liquibase recomputes/stores them per its workflow. | Does not re-run changes marked `EXECUTED`; does not generate SQL to fix missing schema. | Masks the signal that an old changeset's content was unintentionally modified. |
| `validCheckSum` | Accepts declared valid checksums for a changeset. | Does not execute DDL/DML to fix a business bug. | Legitimizes divergence without proving the schema is right. |
| `changelogSync` | Marks unrecorded changesets as executed, **without executing changes**. | Does not create tables/columns/indexes or fix data. | History claims "executed" when objects do not exist. |
| `onFail="MARK_RAN"` | When a changeset-level precondition fails, records the changeset as ran while skipping the change per policy. | Does not guarantee the change's outcome exists in the database. | Marks success based on an incomplete check. |
| `runOnChange` | Allows re-evaluating a changeset for execution when content changes per checksum. | Does not fix a broken migration if the SQL cannot safely replace in place. | Triggers DDL repeatedly, lacks snapshots of old body versions, affects dependencies. |
| `runAlways` | Evaluates a changeset for execution on every eligible update. | Does not guarantee the change is idempotent or data-safe. | Re-executes operations that should not repeat. |
| `logicalFilePath` | Preserves the identifying path when relocating a changelog file. | Does not locate physical files on its own or fix SQL/data. | Misconfiguration can cause duplicates or identifier changes. |
| Liquibase rollback command | Executes reversal operations for the selected scope. | Not guaranteed to restore data if rollback is destructive or source data is gone. | Loses data or removes changesets that running applications depend on. |

### 7.1. When Can validCheckSum Be Valid?

For example, an intentional change to how a deployed changeset is represented that **does not alter business effect**, thoroughly verified across all environments. The team may decide to accept an old checksum via `validCheckSum` under a dedicated policy. This is a **checksum-handling process**, not a way to apply a new column type or new data.

If `email` is physically still `VARCHAR(80)`, accepting the checksum of a definition changed to `VARCHAR(255)` **does not widen the column**. A forward-fix changeset is still required.

### 7.2. When Is runOnChange an Intentional Exception?

For views, procedures, or functions deployed with `CREATE OR REPLACE`, `runOnChange` may be the model designed from the beginning. When content changes validly, Liquibase handles it per that policy. Even so, changing a procedure signature, function return type, or dependent table structure may not be replaceable in place; in such cases, create a new migration step with clear ordering and rollback.

Do not add `runOnChange` to an already-deployed `createTable` changeset merely to get past a checksum error. A standard `CREATE TABLE` statement is not safe to execute repeatedly.

## 8. Classify State Before Writing a Fix

An operations team may manage multiple databases or deployment regions. Before authoring a forward-fix changeset, classify the state:

| Actual state | Meaning | Approach |
|---|---|---|
| Old changeset ran completely across all environments | History is uniform; old schema is known. | Create one new changeset; test from each state. |
| Some environments have not yet run the old changeset | History lengths differ, yet all are valid. | Append the new changeset after the old one; test upgrading from zero. |
| Old changeset was recorded `MARK_RAN` in one environment | SQL may not have been applied. | Verify equivalent schema before proceeding; do not assume history proves objects exist. |
| Old changeset failed mid-way, DDL may have auto-committed | History and schema may disagree. | Stop retrying, investigate and restore state before continuing the migration chain. |
| One environment had manual schema edits | Schema drift outside the changelog. | Gather evidence, design appropriate remediation, avoid breaking valid data. |
| Old changelog was renamed/moved | Risk of identifier triplet mismatch. | Check `FILENAME` and preserve `logicalFilePath`. |
| Old and new applications run simultaneously | Schema contract must stay compatible during transition. | Use expand–migrate–contract, add changesets and upgrade apps in order. |

**Especially important:** if an old changeset failed after creating a table or column on a DBMS with auto-committing DDL, simply appending a new changeset afterward **may not be enough**. Liquibase may still see the failed changeset as unrun and attempt it again before reaching the fix. You must resolve the partial state based on evidence, not bypass it with `MARK_RAN` or ad-hoc history edits.

## 9. Verifiable Forward-Fix Workflow

### Step 1 — Freeze the Event and Define Scope

Record the error or new business requirement, affected environments, and expected schema and data. Do not let pipelines automatically retry a potentially non-idempotent migration. Identify the DBMS/version, Liquibase Core/CLI, JDBC driver, artifact build, and changelog commit.

### Step 2 — Reconcile History and Actual State

On each relevant environment:

1. Read `DATABASECHANGELOG` for `ID`, `AUTHOR`, `FILENAME`, `EXECTYPE`, and `MD5SUM`.
2. Inspect the actual schema via DBMS metadata, not only history.
3. Check affected data, row counts, and boundary values.
4. Check whether another migration is running or `DATABASECHANGELOGLOCK` is held.
5. Build an environment state matrix so you do not design a fix that only works on a developer's database.

### Step 3 — Describe the Transition from Old State to Desired State

A good forward fix can be expressed as:

~~~text
Before:
  customer_record.email = VARCHAR(80)
  changeset 001 is EXECUTED

Requirement:
  customer_record.email stores values up to 255 characters

New change:
  changeset 002 -> modifyDataType VARCHAR(255)

Verification:
  existing data remains readable
  application writes/reads boundary values
  DATABASECHANGELOG records 001 and 002
~~~

If the requirement is fixing bad data, specify the target row set, conversion condition, consequences of re-running, and strategy for restoring original data. Avoid vague phrasing like "re-run migration 001" once history exists.

### Step 4 — Design a Changeset with a New Identifier

Assign a new ID, a clear author, and the proper include position. Add preconditions when needed to guard schema/data invariants; use `onFail="HALT"` for mandatory conditions instead of `MARK_RAN`. Consider separating DDL, data backfill, and adding constraints into separate changesets for easier testing, monitoring, and error handling.

### Step 5 — Check Before Updating

Example CLI commands, with connection and secrets configured securely:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml validate
liquibase --changelog-file=db/changelog/master.yaml status --verbose
liquibase --changelog-file=db/changelog/master.yaml update-sql
~~~

Use the syntax appropriate for your pinned Liquibase version; some older versions name the SQL-generation command differently, such as `updateSQL`. `validate` checks definitions and constraints detectable by Liquibase, `status` shows pending changesets, and `update-sql` helps review the expected SQL. **None of these three commands guarantees on its own that a type or data change is safe for production data.**

### Step 6 — Test from Different Starting Points

- Fresh database with no history.
- Database that already ran old changesets and holds representative real data.
- Database that completed only part of the migration chain (if that is a valid state).
- Staging environment with configuration, data volume, and application version close to production.
- All supported DBMS engines, if the changelog must remain portable.

After test execution, reconcile metadata, data, application behavior, and `DATABASECHANGELOG` records. A subsequent `update` for normal completed changesets should not re-apply the change.

### Step 7 — Release and Monitor

Release the exact verified artifact, coordinating Liquibase in Spring Boot or your pipeline so multiple tools do not claim migration ownership concurrently. Monitor locks, DDL duration, backfill row counts, replication lag, and application access errors. On failure, gather evidence **before retrying**.

## 10. Rollback or Forward Fix?

These two strategies solve different problems:

| Question | Rollback | Forward fix |
|---|---|---|
| Goal | Return a changeset range to a previous state using defined rollback steps. | Move the current state to a new correct state via an additional changeset. |
| Needs trustworthy history? | Yes. | Yes. |
| Can lose data? | Yes: dropping tables/columns or incomplete reversals. | Yes: if the fix is a wrong backfill/cleanup or lossy type conversion. |
| Compatibility with running apps | Must check whether apps already depend on the new schema. | Can design expand–migrate–contract to maintain compatibility. |
| When appropriate | Safe, tested rollback exists, scope is known, and data is recoverable. | Schema is already in active use and an error must be fixed while preserving release history. |

**Do not assume forward fix is always better than rollback.** If a safely rollbackable changeset was just released, no dependent data exists yet, and returning to the prior state is clearly the goal, a verified rollback can be appropriate. Conversely, if the schema already holds new data or active clients rely on it, a forward fix is usually easier to control than dropping and recreating.

### 10.1. A Forward Fix's Rollback Must Make Data Sense

For example, when changing `VARCHAR(80)` to `VARCHAR(255)`, rolling back to 80 may fail or truncate values longer than 80. Writing `modifyDataType VARCHAR(80)` inside rollback **does not make it safe**. Consider:

- Whether rollback is feasible before data longer than 80 exists.
- Whether an application strategy compatible with both sizes can be used during transition.
- Backup/restore or compensating migrations if reversal cannot preserve data.
- Whether to declare the migration has no safe data rollback and adopt a **roll-forward** plan.

For DML fixing bad data, if the old state was not captured, reverse SQL may not distinguish repaired rows from rows that were already valid. **Business reversibility must be designed, not inferred from SQL syntax alone.**

## 11. Real Data and Compatibility Between Application Versions

Not every migration mistake can be solved with a single `ALTER TABLE`. For example, a column named `customer_name` is in use by the old application, while the new application wants `given_name`/`family_name` split out. Editing the historical table-creation changeset will not keep the old application working.

The **expand–migrate–contract** pattern:

1. **Expand:** add new columns while keeping old ones; prioritize backward-compatible changes.
2. **Migrate:** perform verified data backfill; if needed, temporarily dual-write to avoid data divergence.
3. **Switch:** deploy the application reading/writing the new model and verify all clients.
4. **Contract:** once no clients depend on the old structure, use a new changeset to drop old columns and temporary constraints.

Each phase should be its own changeset with a stable identifier. On MySQL/Oracle or auto-committing DDL statements, a failure can leave partial changes behind even though Liquibase reports failure; assess actual state before retrying. On PostgreSQL many DDL statements can roll back inside a transaction, though exceptions such as `CREATE INDEX CONCURRENTLY` require separate execution configuration.

**Do not use preconditions to mask an incomplete schema:** `onFail="MARK_RAN"` when a table already exists can sometimes be valid on a baselined, verified database, but table existence **does not prove column types, constraints, indexes, and data are correct**. When in doubt, `HALT` is the more conservative choice.

## 12. Multi-Environment and Multi-DBMS Consequences

Suppose development edited `001` directly while production still holds the old checksum. If staging/production receive the same new commit, possible outcomes include:

- Development rebuilt from zero runs the new definition, while production retains the old schema.
- Production raises a checksum mismatch due to differing from the recorded definition.
- Some databases manually accepted the checksum or `MARK_RAN`, creating inconsistent history.

When instead of editing `001`, all three environments use **immutable `001` + forward-fix `002`**:

- Fresh databases sequentially run `001` then `002`.
- Databases that already have `001` only run `002` if in scope.
- Every environment has a trace of the remediation decision in `DATABASECHANGELOG`.

This outcome only holds when there is no unhandled drift or special state. A practical deployment matrix should track:

| Environment | Old ID/author/FILENAME | EXECTYPE | Current schema | New changeset pending? |
|---|---|---|---|---|
| Development | Verify | Verify | Verify | Verify |
| Staging | Verify | Verify | Verify | Verify |
| Production | Verify | Verify | Verify | Verify |

Never assume history tables across environments match just because they use the same Git branch. On systems supporting multiple DBMSs, test `modifyDataType`, DDL locking, and rollback separately per DBMS/version.

## 13. Common Symptoms and Safe Actions

| Symptom | Possible cause | Safe action |
|---|---|---|
| `validate` reports checksum mismatch | Old changeset was edited, SQL body or checksummed structure changed. | Compare original commit and history; restore old definition, add forward-fix changeset. |
| `status` lists an already-run changeset | ID/author/FILENAME triplet changed, wrong changelog linked, wrong database. | Check connection target and `logicalFilePath` before running `update`. |
| `clearCheckSums` makes validation pass but schema stays old | Only touches checksums; does not apply logical changes. | Create a new changeset to fix actual schema/data. |
| `changelogSync` leaves nothing pending yet table is missing | Changesets were marked ran without executing SQL. | Investigate history/schema drift and plan remediation. |
| Old changeset fails with table-already-exists on retry | Old DDL auto-committed or table existed beforehand. | Stop retrying; inspect table definition, transactions, and history. |
| Backfill re-runs and duplicates data | Non-idempotent DML or forced re-execution. | Design unique/WHERE conditions and test with existing data. |
| Fresh database builds cleanly but production upgrade fails | Fix was only tested from zero, ignoring old data and schema. | Test from a snapshot with production-representative history. |
| Rollback of fix loses new data | Reversal is no longer safe after live traffic. | Use backup/restore or a verified compensating migration. |
| Old app fails after fix | Schema change broke compatibility during rolling deployment. | Use expand–migrate–contract and sequenced release planning. |

An important warning sign is **"history has nothing pending" yet business results are still wrong**. At that point, continuing to tweak history will not solve the problem; identify the violated invariant in the schema or data and apply an appropriate changeset or data remediation.

## 14. Verifiable Lab Exercise

**Scenario:** the customer service already deployed the `customer_record(email VARCHAR(80))` table. A new requirement needs up to 255 characters. Choose a forward fix instead of modifying the old changeset.

### Phase A — Observe Old History

1. On a test PostgreSQL database, run changeset `001` from section 3.1.
2. Query `DATABASECHANGELOG` to identify `ID`, `AUTHOR`, `FILENAME`, `EXECTYPE`, and `MD5SUM`.
3. Inspect the `email` column metadata to verify the 80-character limit.
4. Record the checksum, source code, and schema state.

### Phase B — Observe the Anti-Pattern on an Isolated Database

1. On a **lab copy**, edit `VARCHAR(80)` directly to `VARCHAR(255)` inside `001`.
2. Run `validate` and record the checksum/validation behavior on your active Liquibase version.
3. Verify the real column **does not widen automatically** just from editing the definition.
4. Restore changelog `001` back to its original content in the lab.

### Phase C — Execute the Forward Fix

1. Keep `001` intact and add `002` from section 3.2.
2. Run `validate`, `status --verbose`, and `update-sql`; verify `002` is a new changeset.
3. Run `update` on the test database that already has `001`; verify emails longer than 80 characters and up to 255 characters are stored and read properly.
4. Query history to confirm both `001` and `002` exist, without another record reusing `001`.
5. Run `update` again if safe; `002` should normally not execute again.

### Phase D — Test on a Fresh Database

1. Create an independent test database with no history.
2. Run the changelog containing both `001` and `002` from the beginning.
3. Compare the final schema and test data against the database from Phase C.
4. Check rollback: is narrowing back to 80 still safe after storing long emails? If not, document a roll-forward/restore strategy.

**Success criteria:** able to explain why old changesets are not edited; identify new changesets by ID/author/FILENAME; read checksums and history; verify identical final schemas from both starting points; and prepare a rollback plan suited to real data.

## 15. Checklist Before Choosing a Forward Fix

- [ ] Verified whether the old changeset was applied in any environment.
- [ ] Preserved ID, author, logical path, and content of historical changesets.
- [ ] Read `DATABASECHANGELOG` and inspected real schema/data rather than relying solely on history.
- [ ] Clearly defined the before state and target state.
- [ ] Fix uses a new changeset, new ID, and proper position in the migration sequence.
- [ ] Preconditions guard real assumptions; did not use `MARK_RAN` to mask drift.
- [ ] DML has explicit conditions, checked affected row counts and retry scenarios.
- [ ] Checked transaction/implicit-commit behavior, locks, and active production data.
- [ ] Tested on both a database with old history and a fresh database from zero.
- [ ] Reconciled `validate`, `status`, SQL preview, schema, and history after update.
- [ ] Considered rollback, backup, restore, and compatibility with old/new applications.
- [ ] Did not use `clearCheckSums`/`validCheckSum`/`changelogSync` in place of fixing schema/data.
- [ ] CI/CD and Spring Boot use the same artifact, Liquibase/driver versions, and target config.
- [ ] Recorded review, test evidence, and approval before production.

## 16. Self-Check Questions

1. Why doesn't editing a `CREATE TABLE` definition in an already-run changeset automatically alter the column in production?
2. How do the changeset identifier triplet and the role of `MD5SUM` differ?
3. When can an old changeset be edited without creating a new fix? What must be verified?
4. Why is `clearCheckSums` not a way to widen a `VARCHAR(80)` column to `VARCHAR(255)`?
5. How will a database that already has `001` and a fresh database without `001` execute the `001` → `002` sequence?
6. What information do `tableExists` and `columnExists` preconditions still miss when a project has schema drift?
7. When is `runOnChange` an intentional choice, and why shouldn't you add it to an already-run `createTable`?
8. If DDL auto-committed and the changeset then failed, why might simply appending a new changeset afterward not solve the issue?
9. How do `MARK_RAN`, `changelogSync`, and editing `DATABASECHANGELOG` differ from a forward-fix migration?
10. Why might rolling back from `VARCHAR(255)` to `VARCHAR(80)` be unsafe once new data exists?
11. What checks does a DML forward fix require to avoid altering too many rows incorrectly?
12. Why must you test both a fresh database and a database with representative production history/data?
13. When should a verified rollback be chosen over a forward fix?
14. During a rolling deployment, what risks does the expand–migrate–contract strategy mitigate?

## Conclusion

**A deployed changeset is a piece of history, not a draft you are allowed to rewrite for neatness.** When schema or data needs to change, keep the old identifier and definition intact, and use a new changeset to move from the recorded state to the desired state. `DATABASECHANGELOG`, checksums, `validate`, `status`, and SQL previews help govern that process, while the ultimate proof remains the **actual schema, data, and application** after migration. Verifiable forward fixes create an auditable chain of changes, reduce cross-environment divergence, and keep `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` running reliably alongside Spring Boot and CI/CD.
