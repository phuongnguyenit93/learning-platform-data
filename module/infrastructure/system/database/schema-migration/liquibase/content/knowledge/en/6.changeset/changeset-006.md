# Updating Replaceable Objects with runOnChange

## 1. Context and objectives

In database schema management, most changes should be written as **new changesets**: adding columns, creating tables, adding foreign keys, transforming data, or modifying constraints. However, some objects are inherently **replaceable definitions**, such as **views**, **stored procedures**, or **functions**. A team may want to maintain a single changeset representing the current definition of the object and let Liquibase re-execute it whenever that definition changes.

Liquibase's **runOnChange** attribute serves this scenario. It allows an already-applied changeset to re-run **when checksum-affecting content of the changeset changes**. Used properly, it updates replaceable objects without creating a new changeset for every minor tweak to the definition. Misused, it can insert duplicate data, repeat destructive actions, or let an older application release overwrite a newer definition.

This lesson belongs to the **Changeset** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes in Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson specifically explains the `runOnChange` mechanism, usage criteria, and verification workflow when modifying replaceable objects.

After this lesson, you should be able to:

- Distinguish default changesets, `runOnChange`, and `runAlways`.
- Understand the relationship between `id`/`author`/changelog path, checksums, and the `DATABASECHANGELOG` table.
- Write a `runOnChange` changeset for a view or function using Liquibase YAML examples.
- Check when a changeset will re-run and inspect planned SQL before updating.
- Design rollbacks, handle dependencies, and coordinate across dev, test, and production.
- Identify operations that are unsuitable for `runOnChange`.

## 2. The problem: an object definition changes repeatedly

Suppose an e-commerce application uses the **order_status_summary** view to aggregate order counts and revenue by status. In the first release, the view includes all statuses. After business rules change, the report should exclude cancelled orders.

There are two ways to manage the change:

1. Create a new changeset in each release to replace the view definition.
2. Use a single changeset with **runOnChange: true** containing the complete view definition; when the definition changes, Liquibase re-executes that changeset.

The first approach records a detailed migration sequence across separate changesets. The second approach is convenient when the object supports **CREATE OR REPLACE** or an equivalent replacement mechanism, and each execution brings the object to a complete, verifiable definition.

`runOnChange` **does not mean Liquibase directly monitors the object's contents inside the database**. Liquibase tracks the checksum of the changeset in the changelog. If someone manually edits the view in the database while the changeset file stays unchanged, `runOnChange` normally will not detect that state drift on its own.

## 3. Reviewing changesets and checksums

A changeset is identified by Liquibase via the combination:

- **id**: identifier assigned by the author.
- **author**: person or team declaring the changeset.
- **Changelog path** containing the changeset, or `logicalFilePath` when configured appropriately.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: refresh-order-summary-view
      author: platform-team
      runOnChange: true
      changes:
        - sql:
            sql: SELECT 1
~~~

The example above only illustrates where the **runOnChange** attribute sits in YAML; `SELECT 1` is not a useful migration for updating a view.

On the first `update`, Liquibase evaluates changesets in changelog order and applies any not yet processed. It records metadata in **DATABASECHANGELOG**, typically with columns such as `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `EXECTYPE`, and `MD5SUM`.

A **checksum** is a digest computed from the relevant contents of the changeset. On later runs, Liquibase compares the current checksum with the stored value to decide whether the changeset remains consistent with the prior deployment.

For a normal changeset, modifying content after it has run can trigger a **checksum validation** error. This is a safeguard alerting you to historical edits. For a changeset with **runOnChange: true**, a content change producing a different checksum is treated as an intentional signal to **re-run the changeset** rather than immediately halting as an error.

## 4. How does runOnChange work?

The attribute is placed directly on the changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: some-replaceable-object
      author: platform-team
      runOnChange: true
      changes:
        # Full definition of the replaceable object
        - sql:
            sql: SELECT 1
~~~

At a high level, the changeset lifecycle behaves as follows:

| Scenario | Expected result |
|---|---|
| Changeset not yet in `DATABASECHANGELOG` | Runs for the first time, records history and checksum. |
| Changeset already ran; checksum-relevant content unchanged | Skipped on the next `update`. |
| Changeset already ran; checksum-relevant content changed | Re-runs due to `runOnChange`, records result and new checksum. |
| Changeset already ran; only non-checksum differences changed | Does not necessarily re-run. |
| Changeset excluded by context/label filter | Does not run in that pass even if the definition changed. |
| Changeset fails during re-execution | `update` reports an error; database state and rollback capability depend on the operation and DBMS. |

Liquibase typically ignores **whitespace-only or comment-only** changes when deciding whether to re-run under `runOnChange`. Therefore, do not edit comments or add blank lines to force an object to redeploy. Conversely, never assume two SQL files that appear semantically equivalent will definitely yield the same checksum: verify with Liquibase itself.

When a re-run succeeds, `DATABASECHANGELOG` typically records **EXECTYPE = RERAN** and updates the checksum. The base history table is not an archive storing every past version of a view/function definition. To trace each revision over time, combine Git history, release artifacts, and CI/CD logs.

## 5. Comparing runOnChange, runAlways, and default changesets

| Attribute | When it executes | Recommended use cases |
|---|---|---|
| Default (neither attribute set) | Once when not yet recorded; skipped on later runs if valid | Adding columns, creating tables, altering constraints, versioned data migrations |
| **runOnChange: true** | First run and whenever the checksum changes | Views, functions, procedures, or replaceable definitions |
| **runAlways: true** | Every time Liquibase evaluates matching changesets | Tasks genuinely required on every update run and designed for safe repetition |

`runAlways` does not require a checksum change to re-run. If a `runAlways` changeset has its content edited after deployment, checksum validation behavior must still be accounted for; some cases intentionally combine `runAlways` and `runOnChange`. That is a deliberate choice requiring explicit testing—never enable both merely to dodge validation errors.

For example, an **INSERT** adding business data is generally unsuitable for `runOnChange`: if re-run when the statement changes, it can insert duplicate rows or cause unique key conflicts. Non-replaceable **DROP TABLE** or **ALTER TABLE** operations likewise do not become safe simply by attaching `runOnChange`.

## 6. Criteria for choosing suitable objects

An object suited for `runOnChange` typically satisfies most of these criteria:

1. It has a **complete definition** in source control, without relying on invisible manual tweaks.
2. It can be **created or replaced repeatedly** without losing business data.
3. Definition changes can be reviewed, previewed as SQL, and tested on a representative database.
4. Dependent objects such as tables, columns, other views, or functions can be clearly identified.
5. There is a strategy for rolling back or restoring the prior definition.
6. Deployments are controlled so an older release cannot overwrite a newer release's definition.

Common candidates:

- Views where the DBMS supports **CREATE OR REPLACE VIEW** or equivalent replacement.
- Stored procedures deployed from a full definition.
- Functions replaceable while keeping a compatible signature.
- Occasionally triggers or other programmable database objects, depending on how the DBMS creates/replaces them.

Not every change to a view or function supports `CREATE OR REPLACE` on every DBMS. For example, PostgreSQL restricts changes to existing column types, column names, or column order when replacing a view; changing a function's signature can also create a new overload instead of replacing the old one. For breaking changes, consider a **new changeset** to handle dependencies and transitions cleanly.

## 7. Complete example: replacing a view definition in PostgreSQL

### 7.1. Example assumptions

Suppose PostgreSQL has an **orders** table with the following columns:

| Column | Illustrative type | Meaning |
|---|---|---|
| id | BIGINT | Order primary key |
| status | VARCHAR | Order status |
| total_amount | NUMERIC | Order monetary total |

The `orders` table must already have been created by a prior migration with sufficient read privileges for the view to work. This example focuses on managing the **view definition**, excluding table creation or sample data.

Initial requirement: create the **order_status_summary** view returning order count and total amount per status.

### 7.2. View-creation changeset with runOnChange

~~~yaml
databaseChangeLog:
  - changeSet:
      id: view-order-status-summary
      author: platform-team
      runOnChange: true
      comment: Maintain order summary view definition
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
      changes:
        - createView:
            viewName: order_status_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  status,
                  COUNT(*) AS order_count,
                  COALESCE(SUM(total_amount), 0) AS total_amount
              FROM orders
              GROUP BY status
      rollback:
        - dropView:
            viewName: order_status_summary
~~~

Key components:

- **id** and **author** identify the changeset; they must remain unchanged when updating the same object.
- **runOnChange: true** permits re-execution when the checksum changes.
- **createView** expresses the view creation via Liquibase's change type.
- **replaceIfExists: true** requests replacing an existing view if the DBMS supports that create/replace behavior.
- **selectQuery** holds the full query defining the view.
- **preConditions** verifies that the source table exists; with `onFail: HALT`, the migration stops if the check fails.
- **rollback** illustrates dropping the view when rolling back the changeset, though it does not automatically restore the previous definition.

Note that schema names, permissions, `createView` syntax, and DBMS replacement behavior must be verified on the actual Liquibase and database versions in use.

### 7.3. Initial deployment

When the changeset is not yet in `DATABASECHANGELOG`, `update` is expected to create the view and record it as executed. After deployment, you can verify directly:

~~~sql
SELECT
    status,
    order_count,
    total_amount
FROM order_status_summary
ORDER BY status;
~~~

Afterward, Liquibase can skip the changeset on subsequent `update` runs if the definition has not changed.

### 7.4. Business-logic update in the same changeset

A new report version needs to **exclude cancelled orders**. Keep `id`, `author`, changelog path, `runOnChange`, preconditions, and view name identical; modify only the definition:

~~~yaml
      changes:
        - createView:
            viewName: order_status_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  status,
                  COUNT(*) AS order_count,
                  COALESCE(SUM(total_amount), 0) AS total_amount
              FROM orders
              WHERE status <> 'CANCELLED'
              GROUP BY status
~~~

This is a **snippet replacing the `changes` section of the same changeset**, not a new changeset. Running Liquibase against a database that already deployed the old definition changes the checksum, and Liquibase is expected to re-execute `createView`. If `CREATE OR REPLACE VIEW` is supported, the reporting query updates without needing to manually drop the view first.

In this example, the output column list stays **status**, **order_count**, **total_amount**, keeping view replacement compatible in PostgreSQL. Still, changing data filtering can affect dashboards or APIs; business results must still be reviewed.

### 7.5. Why not create a new id when you want to re-run?

If you change `id` to `view-order-status-summary-v2`, Liquibase treats it as a **different changeset**. When you want the same changeset to update via `runOnChange`, keep its identity unchanged.

Conversely, if a change is breaking—such as dropping an output column from the view, renaming the object, or migrating data—creating a new changeset with its own transition plan may be the better option. `runOnChange` does not force every version of a view to stay in the same changeset forever.

## 8. Example: PostgreSQL function with custom SQL

A function body often contains multiple semicolons. When placing function-definition SQL inside Liquibase YAML, ensure Liquibase does not mistakenly split the statement into fragments.

Example function that trims whitespace and uppercases a customer name:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fn-normalize-customer-name
      author: platform-team
      runOnChange: true
      comment: Define function to normalize customer name
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE FUNCTION normalize_customer_name(name_in text)
              RETURNS text
              LANGUAGE sql
              AS $body$
                  SELECT UPPER(BTRIM(name_in));
              $body$;
      rollback:
        - sql:
            sql: |
              DROP FUNCTION IF EXISTS normalize_customer_name(text);
~~~

**splitStatements: false** instructs Liquibase to send the entire SQL block to the database rather than splitting on standard statement terminators. This is useful for functions whose SQL body contains semicolons. On other DBMSs, function/procedure creation syntax and delimiter requirements may differ.

When updating internal function logic while keeping a compatible signature—such as changing normalization rules—the team updates the `CREATE OR REPLACE FUNCTION` statement inside the **same changeset**. Running `update` on a database holding the older version lets Liquibase detect the new checksum and re-apply the definition.

The rollback statement above **drops the function**; it does not automatically restore old code. If restoring a prior definition is needed, a defined procedure using verified source control or a recovery migration must be used.

## 9. Verifying with Liquibase CLI

Assume the project already has the JDBC URL, account, permissions, driver, and changelog file configured properly. Example commands using modern CLI syntax:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

Purpose:

1. **validate**: checks changelog structure and issues Liquibase can detect prior to execution.
2. **status --verbose**: helps inspect unapplied changesets for the target environment. Do not rely on `status` alone to conclude everything about `runOnChange` modifications.
3. **update-sql**: generates planned SQL so reviewers can verify whether `CREATE OR REPLACE` is emitted for the right object.

Command names and flags may differ across Liquibase version lines; consult documentation for the CLI version pinned in your project. In some documentation or older versions, `update-sql` is written as `updateSQL`.

After review and testing on a test database, run:

~~~bash
liquibase --defaults-file=liquibase.properties update
~~~

In PostgreSQL, you can inspect history with this read-only query (table/column names reflect default configuration and PostgreSQL folding unquoted identifiers to lowercase):

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted
FROM databasechangelog
WHERE id = 'view-order-status-summary'
  AND author = 'platform-team';
~~~

After the first run, `EXECTYPE` is usually **EXECUTED**; after a re-run with modified content, the value is usually **RERAN**. Actual values depend on Liquibase version and configuration; verify against a real database instead of assuming results. `DATABASECHANGELOG` may reside in a dedicated schema depending on configuration, so query the exact location storing history.

**Never manually edit `MD5SUM` or `EXECTYPE` in this table** to pass a check. If a checksum differs from expectations, identify which part of the changeset changed and whether policy permits Liquibase to re-run it.

## 10. Testing to prove runOnChange actually works

A practice test should cover at least five verification checkpoints:

| Step | Action | Expected result |
|---|---|---|
| 1 | Run `update` with view definition V1 | View is created; changeset has a history record |
| 2 | Run `update` again without editing the changeset | View is not re-executed because checksum is unchanged |
| 3 | Edit `SELECT` to V2 and run `update-sql` | Planned SQL shows the view replacement operation |
| 4 | Run `update` to apply V2 | View exhibits new behavior; history reflects re-execution |
| 5 | Run `update` once more without edits | Operation does not repeat because checksum is stable |

Verify **query results**, not just CLI logs. In the order summary view example, insert valid test data containing `CANCELLED` and other statuses. With V1, `CANCELLED` appears in the summary; with V2, that group no longer appears. Only use synthetic test data in a learning database.

Additionally, test these cases:

- Edit a comment or whitespace and observe whether Liquibase re-runs.
- Change SQL to produce a new checksum and inspect the generated statement.
- Force a precondition failure in a test database and confirm the pipeline halts without marking an incorrect state.
- Test on the intended PostgreSQL version, especially where `CREATE OR REPLACE` is constrained by view structure.
- If context/label filters exist, verify the changeset is selected in the right environments.

Do not use results from running against an empty database to draw firm conclusions about replacing a view that other views or functions depend on in production.

## 11. What is different about rolling back runOnChange?

`runOnChange` allows **a single changeset to be executed under multiple content versions**, yet Liquibase does not automatically archive every past object definition in `DATABASECHANGELOG` to roll back version-by-version.

In the view example:

~~~yaml
      rollback:
        - dropView:
            viewName: order_status_summary
~~~

This rollback drops the view—it **does not revert definition V2 back to V1**. If the application depends on the view, dropping it can break queries even though the rollback succeeded.

More sensible strategies when a definition has a bug:

1. **Forward fix**: create a fixed V3 definition and deploy it through verification.
2. **Restore a known-good definition from Git**: identify the exact release, review the SQL, and actively apply it through the object-replacement workflow.
3. **Recovery migration with a new id**: use when you need a distinct, reviewable, traceable recovery step.

If rolling back by tag or changeset count, understand which rollback definition Liquibase will apply and how it interacts with other changesets. Never treat default rollback as version control for stored procedure or view source code.

For irreversible data changes or table/column drops, maintain separate backup and recovery plans. `runOnChange` does not add recoverability for lost data.

## 12. Technical risks when replacing views/functions

### 12.1. Limitations of CREATE OR REPLACE

In PostgreSQL, `CREATE OR REPLACE VIEW` does not allow arbitrary changes to names, types, or order of existing columns. A separate migration may be required when changing a view's data contract, especially when applications or other objects query by old column names.

For functions, `CREATE OR REPLACE FUNCTION` relies on **input parameter names and types** to match a signature; altering the signature can create a new overload instead. Changing the return type may also be disallowed without handling the old function first. Thus, a syntactically valid `CREATE OR REPLACE` statement does not prove the change is compatible.

### 12.2. Dependencies across objects

A reporting view may be consumed by other views, dashboards, ORM mappings, or APIs. Changing filter predicates or output types can alter business behavior across multiple consumers. Code review should identify dependencies and test queries consuming the view/function.

### 12.3. Permissions and ownership

The migration account needs privileges to replace the object per DBMS rules. Privileges to create, replace, and change owner are not identical. If PostgreSQL rejects the replacement because another user owns the object, do not grant system-wide superuser privileges just to make the migration pass; standardize object ownership and deployment permissions according to policy.

### 12.4. Atomicity and mid-run failures

Not all DBMSs support DDL transactions the same way. If a changeset contains multiple operations, part of it may already have changed before the next statement fails. Keep `runOnChange` changesets focused on a single replaceable definition, verify DBMS transaction support, and plan how to handle partial states.

### 12.5. Risk of backward deployment

Suppose production currently runs view V3. An older pipeline containing definition V2 with the same `runOnChange` changeset might run later. Because V2's content differs from V3's checksum, Liquibase may **re-run V2** and overwrite the newer view with the older definition.

This is a characteristic risk of reusing a mutable changeset across releases. Protect production by allowing only approved artifacts to run migrations, locking release versions, controlling deployment order, and preventing old jobs from overwriting the schema after a newer release has deployed.

## 13. runOnChange across dev, test, and production

Each environment maintains its own changeset history in `DATABASECHANGELOG`. Example:

| Environment | Current view definition | Changeset checksum |
|---|---|---|
| Dev | V3 | Checksum matching V3 |
| Test | V2 | Checksum matching V2 |
| Production | V1 | Checksum matching V1 |

These represent illustrative states, not actual checksums. When promoting **the same artifact containing V3** to test and production, Liquibase compares current content against each database's own history and re-runs the changeset wherever the V3 checksum is not yet recorded.

The crucial practice is promoting **the exact tested changelog revision** across environments while managing connection details, privileges, passwords, and release gates separately. Never manually edit a view in production to "make it match" dev, as that creates drift outside Liquibase history.

**Context** and **label** mechanisms still determine whether a changeset is evaluated on a given update run. If a `runOnChange` changeset is excluded by filters, it will not run merely because its checksum changed. For a view essential to the application, avoid attaching optional filters that could omit a mandatory update.

If Spring Boot runs Liquibase on startup and CI/CD also runs a migration job, establish **one clear owner** per deployment. `DATABASECHANGELOGLOCK` coordinates concurrent execution, but does not resolve V2/V3 release conflicts or misconfigured environments.

## 14. Issues when renaming or moving changelogs

Changeset identity is tied to `id`, `author`, and changelog path or configured `logicalFilePath`. Moving a file containing a changeset to a new path without preserving identity can cause Liquibase to treat it as never run.

For a `runOnChange` changeset containing `CREATE OR REPLACE`, being misidentified as a new changeset harms traceability; for operations unsafe to repeat, consequences are far worse. Therefore, teams need stable naming conventions for files and changelog layouts.

When reorganizing files, check the **logicalFilePath** attribute, test how Liquibase resolves changesets against a copy of a database with history, and inspect planned SQL. Never manually edit `FILENAME` in `DATABASECHANGELOG` to "fix" path issues.

## 15. Scenarios where runOnChange should not be used

| Scenario | Why it is dangerous | Better way to organize |
|---|---|---|
| `INSERT` business data after each statement edit | Easy to insert duplicates or corrupt data state | Use new changesets, unique keys, and controlled data-update logic |
| Adding columns/foreign keys | Re-running can fail with "already exists" or alter schema unexpectedly | One new changeset per structural step |
| `DROP TABLE` or `DROP COLUMN` | Repeats destructive operation; cannot recover lost data | Dedicated migration with backup and rollback/recovery plan |
| Irreversible data transformation | May transform data a second time or lack original input | Versioned transformation changesets checking idempotency and data |
| Breaking function signature change | `CREATE OR REPLACE` may not update the old object cleanly | Sequenced migration handling function and dependency transition |
| Manually editing objects in production expecting Liquibase to notice | Checksum is computed from changelog; may remain unchanged | Detect drift via independent checks, then deploy managed changes |
| Editing comments to force view updates | Comments/whitespace may not trigger `runOnChange` | Make a meaningful definition change or use controlled redeployment |
| Running old and new releases concurrently | Definitions can overwrite one another back and forth | Control deployable artifacts and release ordering |

In particular, **clear-checksums** is a checksum administration operation, not a default trick to force `runOnChange` to re-run. Clearing and recalculating checksums can mask content-change history without executing expected SQL. Only use such administrative operations when you know the exact database state and operational procedures authorize it.

## 16. Recommended workflow

When updating an object using `runOnChange`, follow these steps:

1. **Identify a replaceable object**: a view/function/procedure with a complete definition; verify the DBMS supports an appropriate replacement mechanism.
2. **Check dependencies**: tables, columns, signatures, data types, permissions, owner, applications, and reports using the object.
3. **Edit within the same changeset**: preserve `id`/`author`/path; update only the required definition content while keeping `runOnChange: true`.
4. **Check YAML/SQL**: run `validate` and review changes in Git.
5. **Preview SQL**: run `update-sql` with the exact Liquibase version and a representative target database.
6. **Run on dev/test**: verify the first run, the re-run when checksum changes, and the skip when checksum stays unchanged.
7. **Verify business behavior**: query the view/function with test data including edge cases.
8. **Assess recovery**: confirm what rollback actually does, prepare the prior version's definition, and plan a forward fix if needed.
9. **Promote the same artifact**: deploy to staging/production in order; block older pipelines containing outdated definitions from running after newer ones.
10. **Verify post-deployment**: check the object definition, `DATABASECHANGELOG`, migration logs, and application results.

In CI/CD pipelines, separate migration account privileges from application runtime privileges where possible, store secrets in a secret manager, and verify target JDBC URL/schema before running `update`. Never reuse the same connection configuration across dev, test, and production.

## 17. Reasoning exercises

**Scenario A:** You edit a view definition by adding a `WHERE` clause while keeping `id`/`author` and `runOnChange: true`. The changelog already ran V1 on test.

- What happens when running `update-sql` on test?
- After deploying V2, will the next `update` with the same artifact replace the view again?
- Why is editing a comment not a reliable way to force a re-run?

**Solution outline:** Liquibase is expected to detect the changed checksum and generate SQL replacing the view; once V2's checksum is recorded, another `update` with identical content normally skips it. Comments/whitespace are not treated as meaningful definition changes and may not trigger re-execution.

**Scenario B:** Production currently has V3, yet an operator accidentally triggers a pipeline from an old branch containing V2 with the same `id`/`author` and `runOnChange`.

- Why can `runOnChange` cause V2 to be deployed again?
- How should the workflow protect against this?

**Solution outline:** V2's checksum differs from the stored V3 checksum, so Liquibase may treat it as a change needing re-execution. Enforce approved artifacts only, control release ordering, verify versions, and block older jobs from running after newer jobs.

**Scenario C:** A `runOnChange` changeset has `DROP VIEW` as its rollback. After deploying V2, the application errors out and the team wants to revert to V1.

- Does that rollback restore V1?
- How can this be resolved?

**Solution outline:** `DROP VIEW` deletes the view; it does not save or restore the V1 query. Prepare the V1 SQL definition from tested source control or create a fixed V3 definition, then deploy through a controlled workflow.

## 18. Self-assessment checklist

- [ ] I can explain that `runOnChange` runs initially and re-runs when the changeset's checksum changes.
- [ ] I can distinguish `runOnChange` from `runAlways` and default changesets.
- [ ] I understand `id`/`author`/path must remain stable for Liquibase to recognize the same changeset.
- [ ] I know why whitespace/comments are not a reliable way to force a changeset to re-run.
- [ ] I can write a YAML changeset creating or replacing a view with `runOnChange`, preconditions, and an illustrative rollback.
- [ ] I can verify the output of `validate`, `update-sql`, and object query results in a test database.
- [ ] I recognize DBMS `CREATE OR REPLACE` limitations and impacts on dependent objects.
- [ ] I understand that a rollback dropping a view/function does not restore the prior version.
- [ ] I know how to prevent older releases from overwriting definitions from newer releases.
- [ ] I do not use `runOnChange` for DML or destructive DDL unsafe to repeat.
- [ ] I know checksums do not automatically catch every difference caused by manual edits in the database.
- [ ] I separate connection details, secrets, and privileges across dev, test, and prod when practicing.

## 19. Conclusion

**runOnChange** is a valuable tool when managing **replaceable definitions** in Liquibase. It lets the same changeset be applied initially, skipped when its checksum is unchanged, and re-executed when checksum-affecting content changes. This pattern fits views, functions, or procedures declared as complete definitions and deployed through a safe DBMS replacement mechanism.

Using `runOnChange` properly requires combining **stable changeset identities**, **checksum and `DATABASECHANGELOG` checks**, **planned SQL reviews**, **testing on representative data**, **definition recovery plans**, and **release-order governance**. `runOnChange` simplifies updating certain objects, yet it does not replace versioned migration discipline, automatically detect drift, or make arbitrary operations safe to repeat.
