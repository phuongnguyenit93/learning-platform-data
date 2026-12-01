# Coordinating runAlways, runOnChange, and Checksums in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Changeset** chapter explains how Liquibase decides whether to re-run a changeset, the roles of **runAlways**, **runOnChange**, and **checksums**, and situations where both attributes must be combined.

This is an important operational decision: typical structural migrations must run **once**, whereas view or stored procedure definitions sometimes need to run **when content changes**, and an intentional operational task like recording an update timestamp may need to run **every time the update command executes**. Misconfiguration can re-run destructive statements, skip needed updates, or trigger checksum errors during deployment.

## 1. Default mechanism: how Liquibase identifies and checks changesets

A **changeset** is a unit of change inside a **changelog**, with three primary identifying components:

- **id**: changeset identifier, which must be stable within file scope.
- **author**: author or team identifier, which must also remain stable.
- **changelog path**: typically the file path where the changeset is declared; potentially affected by logical file path configuration.

When running **update**, Liquibase loads the changelog, acquires an update lock from **DATABASECHANGELOGLOCK**, and matches selected changesets against **DATABASECHANGELOG** in the target database. This history table stores identifiers and checksums alongside execution metadata such as timestamp, order, and execution type. Identity tells Liquibase whether a changeset has already been recorded; checksums detect whether a recorded changeset's content has changed.

For a normal changeset without either special attribute set:

1. If not yet in `DATABASECHANGELOG`, Liquibase evaluates relevant conditions and executes the changeset.
2. If already recorded and content matches a valid checksum, Liquibase normally skips it.
3. If already recorded but content changed so the checksum no longer matches, Liquibase normally raises a validation error instead of automatically re-running DDL.

This mechanism protects migration history: a deployed changeset must retain its original meaning. If you need to modify a table structure, add a constraint, or transform data, create a new changeset instead of editing one that already ran in a shared environment.

## 2. What does a checksum verify?

A **checksum** is a verification digest computed by Liquibase from a changeset definition according to the algorithm and normalization rules of the Liquibase version in use. When a changeset runs and is recorded, Liquibase stores the checksum in the **MD5SUM** column of `DATABASECHANGELOG`. Stored checksum strings may include an algorithm version prefix.

Checksums answer: *Does the changeset definition currently read match the definition Liquibase previously recorded?* It is a change-control mechanism, not a cryptographic signature or proof that a migration produced valid business data. Two environments with identical checksums are not even guaranteed to hold identical business data.

Edits that can change a checksum include SQL content, change type attributes, and certain change parameters. Liquibase applies its own normalization rules; not every whitespace or comment change alters the checksum, and exact behavior can vary by changelog format, change type, or version. Therefore, never rely on adding whitespace or comments to force **runOnChange** execution.

For example, a column-creation changeset already ran on staging. Editing the column name or data type inside that old changeset can cause checksum drift. Production might not have run it yet, so production reads the **new definition** while staging already has the **old outcome**. This is precisely the historical divergence that immutability of deployed migrations prevents.

Fields like **EXECTYPE**, **DATEEXECUTED**, **ORDEREXECUTED**, and **MD5SUM** in `DATABASECHANGELOG` aid diagnostics. However, re-running a changeset does not necessarily insert a new history row: Liquibase typically updates metadata on the existing changeset row. Retain pipeline or deployment logs whenever a complete log of every single invocation is required.

## 3. runOnChange: re-running when definition changes

Setting **runOnChange: true** permits Liquibase to re-run an already-recorded changeset when its content checksum changes under Liquibase's rules. If never run before, the changeset runs for the first time. If already run and the checksum is unchanged, the changeset is normally skipped.

**Good use cases** are objects that can be safely redefined, such as views, functions, or stored procedures. For example in PostgreSQL, assuming **customer(id, email, status)** was created by earlier changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-public-view
      author: database-team
      dbms: postgresql
      runOnChange: true
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - sql:
            sql: |
              CREATE OR REPLACE VIEW customer_public AS
              SELECT id, email
              FROM customer;
~~~

On first deploy, Liquibase creates the view. If a compatible column later needs to be added to the view definition, you can update this changeset's SQL under your updatable-object governance policy. When the checksum changes, Liquibase re-runs **CREATE OR REPLACE VIEW**. Without changes, subsequent updates will not attempt to recreate the view.

In PostgreSQL, **CREATE OR REPLACE VIEW** restricts changing names, order, and types of existing columns. Never assume every view edit can be replaced safely in place; some cases need a new migration to transition dependent structures.

**Do not use runOnChange for** changesets adding columns, dropping tables, one-way data updates, large backfills, or operations where each run could introduce unintended side effects. For example, a changeset executing **UPDATE balance = balance + 100** will credit balances again on re-run: having `runOnChange` does not make that safe.

Another caveat: if a view is modified directly outside Liquibase while the changeset file stays unchanged, `runOnChange` will not detect that schema drift automatically. It compares the changeset definition against stored checksums, not every database object against intended state.

## 4. runAlways: running on every matching update

Setting **runAlways: true** instructs Liquibase to re-run the changeset on every **update** in which the changeset is selected and eligible to run, even when its content has not changed. It fits tasks intentionally designed to repeat—typically lightweight and safe to run multiple times.

For example, create a metadata table once to store when the migration job last updated:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-migration-marker
      author: database-team
      changes:
        - createTable:
            tableName: migration_marker
            columns:
              - column:
                  name: marker_key
                  type: varchar(80)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: last_seen_at
                  type: timestamp
                  constraints:
                    nullable: false
~~~

Then add a **runAlways** changeset with PostgreSQL SQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: refresh-migration-marker
      author: database-team
      dbms: postgresql
      runAlways: true
      changes:
        - sql:
            sql: |
              INSERT INTO migration_marker (marker_key, last_seen_at)
              VALUES ('schema-update', CURRENT_TIMESTAMP)
              ON CONFLICT (marker_key)
              DO UPDATE SET last_seen_at = EXCLUDED.last_seen_at;
~~~

The first run inserts the **schema-update** record. Subsequent updates refresh the timestamp of that same row; the primary key and **ON CONFLICT** clause prevent creating unbounded rows. Updating the timestamp is an intentional effect safe to repeat. This SQL targets PostgreSQL; other DBMSs require their corresponding UPSERT syntax.

**runAlways is not a recurring schedule.** Liquibase does not wake up on its own to run changesets; it only runs when an application or pipeline invokes `update` with the given configuration. Calling `update` twice in a row can run a `runAlways` changeset twice even with no new migrations. If you need hourly or daily tasks, use a dedicated scheduler/job and evaluate whether that logic even belongs in migrations.

**runAlways also does not bypass execution filters.** Contexts, labels, DBMS filters, preconditions, and changelog scope can still exclude or block the changeset. If a reporting task only applies to staging, do not assume every production update will execute it too.

## 5. Four combinations and re-execution decisions

The **runAlways** and **runOnChange** attributes are two independent flags expressing re-execution intent. The table below applies to a changeset that has already executed successfully, is selected by filters, and is not blocked by preconditions:

| runAlways | runOnChange | Definition unchanged | Checksum-affecting definition changed | Common use case |
|---|---|---|---|---|
| false | false | Skipped | Checksum error under normal rules | One-time DDL/DML migration |
| false | true | Skipped | Re-runs | Updatable views, functions, procedures |
| true | false | Re-runs | May raise checksum error for editing an executed changeset | Always-run task with a stable definition |
| true | true | Re-runs | Re-runs with updated content | Always-run task whose definition may be updated under control |

**Common pitfall:** setting only **runAlways: true** does not grant permission to freely edit an old changeset's content. Liquibase still performs checksum validation, and editing an executed `runAlways` changeset can trigger validation errors. Under Liquibase's supported mechanics, combining **runAlways: true** with **runOnChange: true** both runs on every update and accepts definition edits.

For the marker update task above, both flags can appear together:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: refresh-migration-marker
      author: database-team
      dbms: postgresql
      runAlways: true
      runOnChange: true
      changes:
        - sql:
            sql: |
              INSERT INTO migration_marker (marker_key, last_seen_at)
              VALUES ('schema-update', CURRENT_TIMESTAMP)
              ON CONFLICT (marker_key)
              DO UPDATE SET last_seen_at = EXCLUDED.last_seen_at;
~~~

With this combination, **runAlways** drives execution on every matching update; **runOnChange** lets the same changeset keep running when its definition is adjusted. Only use this combination if every SQL revision is safe to repeat and definition edits undergo review. If a change represents a one-time schema or data state transition, still create a new changeset.

Never copy both flags onto every changeset just to avoid checksum errors. Doing so destroys one-time history semantics, risks re-running destructive operations, and makes deployment impact unpredictable.

## 6. Execution timeline across multiple deployments

Suppose a changelog contains four changesets:

- **A**: creates the `customer` table, neither flag set.
- **B**: creates view `customer_public`, `runOnChange` set.
- **C**: updates `migration_marker`, `runAlways` set.
- **D**: runs a safe repeatable SQL statement, both `runAlways` and `runOnChange` set.

When running `update` on a fresh database, all four changesets execute for the first time and are recorded. On the second `update`, with nothing edited, **A** and **B** are skipped; **C** and **D** re-run. If the view SQL in **B** is later updated validly, the next `update` runs **B**, **C**, and **D**, while **A** stays skipped.

If you later edit **D**'s SQL, it continues running on the next update with the new content. Conversely, editing **C**'s SQL while keeping **runAlways: true** and **runOnChange: false** may halt validation due to checksum mismatch. The right fix depends on intent: add `runOnChange` if the task should keep being safely redefined, or create a new changeset if it is an independent change needing separate history.

The table below outlines expected behavior, assuming no context/label/precondition blocks execution:

| Update run | A: one-time DDL | B: runOnChange | C: runAlways | D: both flags |
|---|---|---|---|---|
| 1. Empty database | Runs | Runs | Runs | Runs |
| 2. No content edits | Skipped | Skipped | Runs | Runs |
| 3. Edit only B's SQL | Skipped | Runs | Runs | Runs |
| 4. Edit only D's SQL | Skipped | Skipped | Runs | Runs |

When a changeset re-runs, Liquibase records re-execution status in `DATABASECHANGELOG`, typically with **EXECTYPE=RERAN**, and updates corresponding metadata. This table does not act as a full log of every `update` invocation; to audit every deploy, retain logs, application version tags, timestamps, and CI/CD job records.

## 7. Interaction with preconditions, contexts, labels, and transactions

A changeset does not depend solely on these two flags and checksums. Before concluding it will run, examine the related controls:

**Preconditions:** can inspect tables, columns, DBMS, data, or query results prior to running changes. On failure, behavior follows **onFail**; on evaluation error, behavior follows **onError**. **HALT** stops deployment, whereas **MARK_RAN** can record the changeset as processed without running its changes. For repeatable changesets, marking as ran can mask incompatibilities; pick failure handling based on actual state.

**Contexts and labels:** restrict which changesets are considered during an `update` run. For instance, a staging-only marker can use a matching context so production updates do not run it automatically. If filters differ across deployments, execution frequency can vary between environments. Never equate **runAlways** with running on every database.

**DBMS:** PostgreSQL's **ON CONFLICT** SQL will not run verbatim on every DBMS. When using DBMS-specific SQL, specify **dbms: postgresql** or separate changesets cleanly by DBMS. Separate branches must be tested on each target DBMS.

**Transactions:** Liquibase generally runs a changeset inside a transaction when the DBMS and change type support it, though certain DDL or special operations auto-commit or require running outside a transaction. If a `runAlways` or `runOnChange` changeset re-runs and fails mid-way, real impact depends on the DBMS's transaction handling. Never assume a database rollback automatically undoes all side effects, especially for external or non-transactional operations.

**Deployment lock:** `DATABASECHANGELOGLOCK` prevents two Liquibase processes from updating metadata on the same database simultaneously. Locking does not make an unsafe non-repeatable SQL statement safe; idempotency must be designed into the changeset logic.

## 8. Editing an executed changeset: which options are safe?

When a checksum changes, do not immediately clear checksums or add `runOnChange` to ignore errors. Determine what kind of changeset it is and why its content differs:

| Situation | Recommended approach |
|---|---|
| One-time migration already ran; new column needed | Create a new changeset |
| One-time migration already ran; buggy SQL needs data fix | Create a corrective changeset or verified recovery plan |
| View/procedure designed with `runOnChange`; definition needs edit | Review replacement safety and let Liquibase re-run |
| `runAlways` changeset has safe repeatable logic edit | Consider combining `runOnChange` with `runAlways`; test first |
| Checksum mismatch due to renamed/moved file | Verify file identity, logical path, and history; restore stable path if appropriate |
| Checksum mismatch with unknown cause | Stop, compare source code and deployment history before deciding |

Liquibase offers supporting mechanisms:

- **validCheckSum:** marks one or more explicit checksums as valid for a changeset. It does not make Liquibase automatically re-execute the entire changeset. Suitable for special cases where the root cause is understood and database state has been reviewed.
- **clear-checksums:** deletes stored checksums so Liquibase recalculates them on future runs. It is neither a rollback command nor a schema repair tool; reckless use weakens detection of unintended edits.
- **runOnChange:** appropriate only when re-running content is intentional and safe to repeat.
- **runAlways:** appropriate only when every update should execute the task even without source changes.

Never edit **DATABASECHANGELOG.MD5SUM** directly to make errors disappear. Doing so creates untrustworthy history and hides divergence between the database and changelog.

## 9. Common mistake examples and proper fixes

### Mistake 1: changing a table-creation changeset to runOnChange

Suppose an old changeset containing **createTable** already ran on staging. When needing a new column, someone edits that same changeset and enables `runOnChange`. When staging runs again, Liquibase may try to execute **createTable** again and fail because the table already exists.

The right fix is keeping the original table-creation changeset intact and adding a new **addColumn** changeset. This preserves historical order and lets environments that ran the old migration advance cleanly to the new schema.

### Mistake 2: using runAlways for a non-idempotent UPDATE

Example SQL:

~~~sql
UPDATE account
SET reward_points = reward_points + 50
WHERE active = true;
~~~

With **runAlways: true**, every update adds another 50 points. Two environments running `update` at different frequencies will diverge in data.

If the real goal is setting a deterministic value from a rule, write an idempotent statement or make it a one-time data changeset. Never place `runAlways` on cumulative increments unless the business truly wants repeated increments on every deployment—which is exceedingly rare.

### Mistake 3: editing runAlways SQL without allowing definition changes

A `runAlways` changeset starts with a valid definition. A pull request changes its SQL logic without enabling `runOnChange`. When updating a database that already ran the changeset, Liquibase may report a checksum mismatch.

First determine whether this is **updating the definition of the same always-run task** or a **new business migration**. The former can use both `runAlways` and `runOnChange` after verifying safe repeatability; the latter should be a separate changeset. Never reflexively run `clear-checksums` to skip code review.

### Mistake 4: assuming runOnChange detects every schema change

A DBA manually runs SQL changing a view definition directly in the database, while changelog content and checksum stay unchanged. On the next update, `runOnChange` may skip the changeset because it sees no change in the managed definition.

To detect schema drift, add actual structure checks, metadata queries, diffs, or a dedicated verification process. `runOnChange` does not replace tooling that compares the live database against expected state.

## 10. Pre-deployment verification workflow

You can test all three behaviors on an isolated test database. Use compatible Liquibase and JDBC driver versions, a sample changelog with required dependent objects, and an account with appropriate permissions.

**Step 1 — Initial run.** Create a normal table-creation changeset, a `runOnChange` view changeset, and a `runAlways` marker changeset. Run **validate** to check changelog structure, **update-sql** to preview planned statements, and only then run **update** on the test database.

~~~shell
liquibase validate
liquibase update-sql
liquibase update
~~~

The commands above assume connection settings, driver, and changelog path are supplied via **liquibase.properties** or equivalent parameters. Keep using the same configuration file across subsequent runs.

**Step 2 — Re-run without editing files.** Preview planned SQL before the second update, then run `update`. The unchanged table-creation and `runOnChange` changesets are skipped; `runAlways` executes if selected and eligible. Check marker timestamps and logs to confirm.

**Step 3 — Edit the view definition.** Add a compatible column to the `runOnChange` view SQL. Run `validate`/`update-sql` and verify the view is replaced after `update`. Do not modify `id`, `author`, or file path.

**Step 4 — Test a checksum mismatch scenario.** On a test copy, edit the content of the already-executed table-creation changeset without enabling `runOnChange`. Observe the checksum error; restore the old definition and create a new changeset to express a valid change. Never run this deliberate failure test on a shared database.

**Step 5 — Inspect history.** In PostgreSQL, you can query the metadata table as follows:

~~~sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

Compare changeset IDs, checksums, and execution states. If you need proof of every `runAlways` invocation, supplement with application or CI/CD job logs because `DATABASECHANGELOG` is not an append-only audit log of every invocation.

**Step 6 — Rehearse across multiple environments.** Promote the exact same source code and changelog through development, test, staging, and production following the release process. Never customize changeset definitions per environment. With Spring Boot, clarify whether the app runs Liquibase on startup or CI/CD jobs handle migrations; avoid letting two mechanisms update concurrently without coordination.

## 11. Design principles to prevent history divergence

Before adding `runAlways` or `runOnChange`, answer these questions:

1. **If this statement runs a second time, is the result still right?** If not, do not use flags that cause the changeset to re-run.
2. **Is the goal to run when content changes, or on every deploy?** Use `runOnChange` for the former; `runAlways` for the latter.
3. **If content changes after deployment, is it updating a replaceable object or a new migration?** Create a new changeset for one-time migrations.
4. **Could existing data or dependent objects be affected on re-run?** Check constraints, locks, transactions, rollback, and application version compatibility.
5. **Do you need to audit every single execution?** Record extra job logs or use a dedicated business table; do not expect `DATABASECHANGELOG` to insert a new row for every run.
6. **Do environments share the same changelog and filters?** Differences in contexts, labels, DBMS, or `update` call frequency can explain behavioral differences.

Within **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, treat checksums as the guard for changeset history; **runOnChange** as an intentional choice to update safely repeatable definitions when content changes; and **runAlways** as an intentional choice to execute on every matching update. When both behaviors are required, combine both flags only after confirming the logic can execute repeatedly without corrupting schema or data. Practicing with preconditions, rollbacks, planned SQL checks, `DATABASECHANGELOG`, and CI/CD will help you deploy consistently across environments.
