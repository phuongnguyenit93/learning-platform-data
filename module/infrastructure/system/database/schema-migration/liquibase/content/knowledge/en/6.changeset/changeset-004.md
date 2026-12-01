# Changeset Immutability After Deployment

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. When practicing verified migrations, rollbacks, multi-environment coordination, or Spring Boot/CI/CD integration, one consistent principle must be applied: **a deployed changeset is a historical milestone that must remain immutable**.

When a new design change is requested, the standard approach is to **create a new changeset** to transition the structure or data from the old state to the new state. Editing an already-executed changeset directly can cause checksum errors or leave multiple environments with deployment histories sharing the same name yet having different structures.

## 1. What does changeset immutability mean?

A changeset is a unit of change in a changelog. It can add tables, alter columns, create indexes, add constraints, or migrate data. Before it has been deployed to any shared database or release, the team can edit the changeset during code review. Once deployed, that definition becomes part of history.

**Immutability** here is a governance principle: do not arbitrarily alter the identifier, business content, or execution behavior of an already-run changeset. Files can still technically be edited; Liquibase also provides intentional re-run mechanisms such as `runOnChange` and `runAlways`. However, those mechanisms have specific scopes of applicability and are not an excuse to modify one-time migrations.

Three related concepts need to be distinguished:

| Concept | Source | What does it tell you? |
|---|---|---|
| Changeset definition | Changelog file in source control | The change described in the current version of source code |
| Changeset history | `DATABASECHANGELOG` table in each database | The changesets Liquibase has recorded as processed |
| Actual schema state | Database catalog/metadata | Tables, columns, indexes, and constraints currently existing |

The presence of a row in `DATABASECHANGELOG` does not prove the schema is still accurate; conversely, a column existing in the database does not prove it was created by Liquibase. Checksums only verify the changeset definition, not a hash of the entire database.

For example, changeset A created a `status` column of type `VARCHAR(20)`. A new requirement needs `VARCHAR(40)`. If you edit A, a fresh database may see a different definition than a database that already ran A. The right approach is to leave A intact and create **changeset B** to widen the column.

## 2. How Liquibase identifies changesets and uses checksums

### 2.1. Three-part identifier

Liquibase identifies a changeset by the combination of:

1. **id:** author-assigned identifier for the changeset.
2. **author:** the author or owning team.
3. **changelog path:** the file path used as part of the identifier; controllable via `logicalFilePath` when appropriate.

YAML changeset example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create
      author: database-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: PENDING
~~~

If this changeset has already run, renaming `id` to `orders-001-initialize` or changing `author` may cause Liquibase to treat it as a different changeset. When running `update`, Liquibase may attempt to recreate the `orders` table and fail because the table already exists.

Changing the directory containing the changelog can also affect identity. When reorganizing the file tree, check the `logicalFilePath` mechanism for your Liquibase version to preserve a stable identifying path. Never change `id`, `author`, file location, and business content all at once and expect Liquibase to automatically reconcile with old history.

### 2.2. Checksums detect definition changes

When recording an executed changeset, Liquibase stores fields such as `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `EXECTYPE`, and `MD5SUM` in `DATABASECHANGELOG`. On subsequent checks, Liquibase compares the changeset definition against stored history. If checksum-covered content changed without a valid exception mechanism, Liquibase may raise a validation error.

Typical processing flow:

~~~text
Read changelog
      |
      v
Identify changeset: id + author + path
      |
      v
Query target database DATABASECHANGELOG
      |
  +---+---------------------+
  |                         |
Not recorded             Already recorded
  |                         |
  v                         v
Evaluate conditions     Verify checksum and
and execute             re-run rules
  |                         |
  v                         v
Record history          Skip, intentionally re-run,
                        or report validation error
~~~

**Do not assume every character change alters the checksum.** Certain comments, whitespace, or metadata may be handled differently depending on changelog format and Liquibase version. On the other hand, some edits affect changeset selection or preconditions without necessarily showing up in the checksum the way a user might expect.

Therefore, the immutability principle must be understood at the **semantic and behavioral level**. A passing `validate` run does not justify arbitrarily changing `context`, `label`, preconditions, or conditions that determine which environments execute a changeset.

### 2.3. Checksum vs. schema drift

Suppose a DBA manually drops the `orders.status` column after Liquibase created it. Without changing the changelog, the changeset's checksum may still match. `liquibase status` might not list the changeset as pending because `DATABASECHANGELOG` still records it as executed.

To detect drift, you must inspect catalogs, snapshots, or diffs between the target database and an appropriate reference. Checksums answer whether a changeset definition remains consistent with history; they do not continuously audit all database objects or business data.

## 3. Risks of editing an already-executed changeset

### 3.1. One identifier, two implementations

Suppose dev runs changeset A creating `status` as `VARCHAR(20)`. Later, a developer edits A directly to `VARCHAR(40)` while production has not yet run A.

| Environment | When A ran | Resulting situation |
|---|---|---|
| Dev | Before edit | Has `VARCHAR(20)` column and the old A checksum |
| Production | After edit | May create `VARCHAR(40)` column from the new A definition |
| Newly built Test | After edit | May receive the new A, differing from dev's result |

Two databases now recognize the same changeset A yet have different schemas. Dev may also hit checksum errors when Liquibase re-reads the modified A. History no longer reflects a clear chain of changes.

How to handle it: keep A exactly as deployed, and add B to change the column type. Dev only runs B; production runs A then B; both environments converge toward the same intended state.

### 3.2. Loss of reproducibility and auditability

A brand-new database needs to run the changelog from the beginning. An existing database needs to run only what is missing from its history. If a single changeset takes on multiple definitions over time, the team struggles to know why a table has a specific structure, which SQL ran in a prior release, or which rollback matches reality.

Maintaining immutability makes it possible to determine exact change order, review each step, cross-reference commits/artifacts, and reproduce history in test environments. It also supports incident investigation, maintains upgrade paths for customers on older versions, and controls data modifications.

## 4. Standard pattern: add a new changeset instead of editing an old one

Suppose A has already run as follows:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create
      author: database-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
~~~

The new requirement is to increase `status` length to 40 characters. Keep A untouched and append B:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create
      author: database-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)

  - changeSet:
      id: orders-002-expand-status
      author: database-team
      changes:
        - modifyDataType:
            tableName: orders
            columnName: status
            newDataType: VARCHAR(40)
~~~

This example illustrates change-type syntax. Support, generated SQL, locking, and rollback behavior for `modifyDataType` depend on the DBMS. Before deploying to production, review `update-sql` and verify application impact.

Expected outcome:

- Fresh database: runs A creating the table with `VARCHAR(20)`, then B widening the column to `VARCHAR(40)`.
- Database that already has A: A continues to be recognized as executed; only B is pending and executed.
- History: A and B are recorded as two independently inspectable milestones.

**Creating a new changeset** also applies when adding constraints, modifying indexes, changing default values, and migrating data. For changes affecting live data or availability, you can split into multiple steps: expand → migrate/backfill → switch application → contract; each step has a clear changeset, postcondition, and deployment timing.

### 4.1. When data migration is needed

For example, adding an `email_normalized` column and populating it from `email`. Instead of editing the original `users` table-creation changeset, create one changeset to add the column, a verifiable backfill changeset, and a changeset to add constraints once data meets requirements.

With large data volumes, never assume a single full-table `UPDATE` can run safely in one changeset. Consider batching, lock duration, restartability, idempotency, row-count verification, and compatibility with running application versions.

## 5. Classifying changes before and after deployment

| Change | Before running in any shared environment | After deployment |
|---|---|---|
| Editing SQL, column, or type in a changeset | Allowed during review | Create a new changeset to transition state |
| Changing `id` or `author` | Can change if nobody has used it yet | Avoid changing because it alters identity |
| Moving a changelog file | Can reorganize freely | Preserve `logicalFilePath` or perform a verified transition |
| Adding a new changeset | Normal | Default way to extend |
| Editing comments or formatting | Editable | Weigh checksum/audit impact; prefer leaving intact |
| Editing `context`, `label`, or preconditions | Review execution scope | Verify behavior across environments that already ran vs. have not |
| Editing rollback definitions | Review before release | Requires dedicated plan and testing; avoid arbitrary edits |
| Editing a changeset designed to re-run | Per chosen mechanism | Only when genuinely `runOnChange`/`runAlways` and verified |

**The "deployed" milestone** should count from any shared environment, staging, production, customer installation, or released artifact—not solely from production. A changeset not yet run in production may already sit in dev or staging history.

## 6. Intentional exception mechanisms

### 6.1. runOnChange

`runOnChange` lets Liquibase re-run a changeset if its content is detected as modified. This mechanism suits certain fully redefinable objects like views or stored procedures where re-execution is the intended behavior.

Example using a formatted SQL changelog:

~~~sql
--liquibase formatted sql

--changeset database-team:orders-summary-view runOnChange:true
CREATE OR REPLACE VIEW orders_summary AS
SELECT id, status
FROM orders;
~~~

Use the corresponding statement only on DBMSs that support it. A view's changelog can be updated per design and the changeset re-runs on valid edits. Ensure the statement is safe to repeat, does not depend on ambiguous state, and is reviewed across environments.

Do not turn on `runOnChange` for table-creation or data-migration changesets merely to bypass checksum errors. Do not assume every whitespace or comment edit triggers a re-run.

### 6.2. runAlways

`runAlways` instructs Liquibase to execute the changeset on every matching update. This only fits tasks intentionally designed to run repeatedly whose repeated effects can be verified. If you need an ordered schema change, a new changeset is far easier to review.

### 6.3. validCheckSum

`validCheckSum` declares specific checksums as valid when historical compatibility is required. It is a checksum-acceptance mechanism—it **does not automatically execute the new changes** and does not alter the schema to match the changelog. Use it only after identifying the cause of divergence, comparing databases, and documenting the technical decision.

### 6.4. clear-checksums

~~~bash
liquibase clear-checksums
~~~

This command clears stored checksums so Liquibase recalculates them on the next appropriate processing pass. It does not fix data or schema, and it does not turn historical changesets back into pending ones to re-run.

Running `clear-checksums` without understanding why checksums differ can erase traces of unintended edits. Never treat it as the default fix for validation errors.

### 6.5. MARK_RAN and changelogSync

Preconditions can use `onFail: MARK_RAN`, or a baselining procedure can invoke `changelogSync` to record changesets without executing their contents. These mechanisms are only appropriate after verifying the actual database already matches the expected state.

Recording `MARK_RAN` does not mean the change SQL ran. Therefore, never use `MARK_RAN` or `changelogSync` to mask checksum errors, missing objects, or failed migrations.

## 7. Procedure when encountering a checksum mismatch

Suppose a `validate` run reports:

~~~text
Validation Failed:
  changeset orders-001-create has changed checksum
  stored checksum != current checksum
~~~

Follow this procedure:

1. **Halt updates to the target database.** Do not manually edit `MD5SUM` or delete rows in `DATABASECHANGELOG`.
2. **Confirm the identifier** including `id`, `author`, and file path, as well as the connected database/catalog/schema.
3. **Locate the deployed version** from the corresponding release tag, commit, or artifact.
4. **Compare definitions** between the old version and current version; determine whether SQL, data types, metadata, parser, `logicalFilePath`, or Liquibase version changed.
5. **Inspect the actual schema and data** to assess impact, including any changes made outside Liquibase.
6. **Prefer restoring the historical changeset** and adding a new changeset to deliver the requirement.
7. **If an exception is warranted**, document the cause and evidence matching `validCheckSum`, `runOnChange`, or another official mechanism.
8. **Re-test on a database with equivalent history**, running `validate`, `status --verbose`, and `update-sql` before deployment.
9. **Record verification results** and review-process takeaways to prevent recurrence.

| Cause | Preferred handling | Risk if mishandled |
|---|---|---|
| Changed type in an old changeset | Revert changeset to old version, add a new changeset | Two environments end up with different schemas |
| Changed `id`/`author` | Restore historical identifier | Liquibase attempts to re-run old changes |
| Moved changelog | Stabilize logical path, inspect history | Old changeset shows up as pending |
| Difference after Liquibase upgrade | Verify checksum rules of the new version | Masks genuine business-logic edits |
| `runOnChange` changeset intentionally updates view | Review re-execution statement | Unsafe repeated side effects |
| Object modified directly by DBA | Compare schema, write a corrective migration | Checksums match while schema remains drifted |

Never resolve a checksum mismatch by editing `DATABASECHANGELOGLOCK`. That table coordinates locks, not changeset content consistency. Also never manually release locks while a migration process is actively running.

## 8. Rollback and immutability

Rollback is logic to reverse deployed changesets via mechanisms Liquibase supports. It does not mean old changeset definitions may be freely edited, nor that every change can be undone.

Example creating an index with explicit rollback:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-003-index-status
      author: database-team
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            tableName: orders
            indexName: idx_orders_status
~~~

Before running a rollback, check the exact scope of changesets to be reversed, rollback SQL, DBMS, locking potential, data impact, and application compatibility. When dropping a column that held data, a rollback that adds the column back typically does not restore the lost data. For irreversible data migrations, prepare tested backups or recovery procedures.

If DDL is not rolled back transactionally by the DBMS, a failed changeset may leave partial changes behind even without a completed history entry. In that situation, inspect the actual database, logs, and transaction state before deciding whether to re-run or add a corrective changeset.

## 9. Multi-environment coordination

Each database has its own `DATABASECHANGELOG` table. A change that ran on staging but not yet on production must still be treated as history when editing source code. Coordination rules:

- Use the same version-controlled changelog source and the same `id`/`author`/file path naming rules.
- Treat released artifacts as immutable; when requirements change, add a new change in a subsequent release.
- Never rewrite changesets that already exist on release branches or have been installed by customers.
- Review `context`, `label`, `dbms`, and preconditions to see which environments will run or skip a changeset.
- Test both upgrade paths from databases with legacy history and fresh installs from empty databases.
- Never copy `DATABASECHANGELOG` by itself into a database whose schema does not match.
- After emergency changes outside Liquibase, record the drift and bring the schema back into alignment via verified changes.

Two environments both showing changeset A in history are not guaranteed to have identical physical structures. Checksums and history should be supplemented with snapshots, diffs, or catalog queries and business-level data checks.

## 10. Embedding immutability into CI/CD

A release pipeline can be structured as follows:

~~~text
Developer adds new changeset
           |
           v
Review id / author / path and history immutability
           |
           v
Validate changelog
           |
           v
Test on fresh database + database with existing history
           |
           v
Review update-sql, rollback, preconditions
           |
           v
Deploy to selected environment
           |
           v
Verify history, schema, and smoke tests
~~~

### 10.1. Essential verification commands

When the CLI is configured with the URL, credentials, and changelog for the target database:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

After review and deployment approval:

~~~bash
liquibase update
liquibase history
~~~

`validate` detects issues in the changelog and checksums within Liquibase's check scope; `status` shows pending changesets for the current filters; `update-sql` previews the planned SQL. These commands do not prove all data and database objects are correct. Verify critical postconditions after `update`.

### 10.2. Pull request controls

Reviewers should verify:

1. Does the PR add a new changeset rather than editing business content of an already-executed changeset?
2. Are IDs unique within the identifier scope and changelog path?
3. Were any `id`, `author`, or `logicalFilePath` values changed?
4. Were `context`, `label`, or preconditions of historical changesets modified?
5. If `runOnChange` or `runAlways` is used, is it designed for safe repeated execution?
6. Is the migration compatible with the running application and the prior release?
7. Are postconditions, rollback/forward-fix plans, and data verification in place?
8. Does the build artifact contain the exact changelog that was reviewed?

Pipelines can diff released changesets against new PRs and require elevated review whenever historical changesets are edited, deleted, or moved. Do not rely solely on `validate`, because it does not replace reviewing changes for business meaning.

### 10.3. Spring Boot integration

A Spring Boot application can run Liquibase on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When running multiple instances, ensure they use the same changelog and metadata tables on the target database; Liquibase locking helps coordinate. In CI/CD, you can place migrations in a dedicated pre-deploy job before rolling out the new application version and disable automatic startup migrations on runtime instances if that fits the architecture.

Regardless of whether you use Spring Boot, Liquibase CLI, or a pipeline, the rule against editing deployed changesets must be enforced consistently.

## 11. Practice exercise: observe the error, then fix it properly

Perform this only on a disposable test database. The goal is to compare the behavior of an edited changeset versus an appended changeset.

### Step 1. Run the initial changeset

~~~yaml
databaseChangeLog:
  - changeSet:
      id: practice-001
      author: learner
      changes:
        - createTable:
            tableName: practice_orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: note
                  type: VARCHAR(50)
~~~

Run:

~~~bash
liquibase validate
liquibase update-sql
liquibase update
liquibase history
~~~

Inspect the `practice_orders` table and the corresponding row in `DATABASECHANGELOG`.

### Step 2. Try editing the already-executed changeset

Change the type of `note` in `practice-001` from `VARCHAR(50)` to `VARCHAR(100)`. Run `validate` and observe the message if the change affects the checksum. Do not run `clear-checksums` to hide the error.

~~~bash
liquibase validate
~~~

The goal is to witness the mismatch between the current source definition and database history; the exact message depends on your Liquibase version.

### Step 3. Restore the definition, then add a changeset

Revert `practice-001` back to `VARCHAR(50)`, then create `practice-002`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: practice-001
      author: learner
      changes:
        - createTable:
            tableName: practice_orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: note
                  type: VARCHAR(50)

  - changeSet:
      id: practice-002
      author: learner
      changes:
        - modifyDataType:
            tableName: practice_orders
            columnName: note
            newDataType: VARCHAR(100)
~~~

Re-run `validate`, `status`, and `update-sql`. If the DBMS supports the type change, run `update` on the test database and verify the column type and history. A database that already ran `practice-001` only needs to run `practice-002`; a fresh test database will run both changesets sequentially.

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Do not treat this example as a guide for running directly in production: test data impact, locks, rollback, and application compatibility first.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Editing old SQL to make code cleaner is fine" | Databases that already ran it retain old history, risking checksum errors or drift |
| "Production hasn't run it yet, so editing is fine" | Staging, dev, customers, or another branch may already have executed it |
| "Matching checksum means the schema is completely right" | Checksums reflect changeset definitions, not the full DB state |
| "Changing `id`/`author` has no impact" | Changeset identity changes and it may be executed again |
| "Changing file paths is always safe" | Logical identity must be preserved or migrated with a verified plan |
| "`clear-checksums` fixes the schema" | The command only clears stored checksums |
| "`runOnChange` should be enabled on all changesets" | Only use when the changeset is designed for safe re-execution |
| "Rollback always restores old data" | Some data changes cannot be completely reversed |
| "Identical `DATABASECHANGELOG` means identical schema" | Schema can still have manual edits or partial failed migrations |

## 13. Release checklist

- [ ] Changesets that have run in any shared environment retain their historical definitions unchanged.
- [ ] Every new schema/data requirement has an added changeset with its own `id`.
- [ ] `id`, `author`, filenames, or `logicalFilePath` of executed changesets are not arbitrarily altered.
- [ ] Any `runOnChange`/`runAlways` exceptions have clear justification and proof of safe re-execution.
- [ ] `validCheckSum`, `clear-checksums`, and `MARK_RAN` are not used to mask unexplained errors.
- [ ] `context`, `label`, `dbms`, and preconditions have been reviewed per environment.
- [ ] `validate`, `status`, `update-sql`, and postconditions have been checked.
- [ ] Both upgrades from older databases and fresh builds from the changelog were tested as needed.
- [ ] Rollback SQL or forward-fix plans, backups, and data verification are prepared.
- [ ] Release artifacts, logs, and `DATABASECHANGELOG` history can be cross-referenced by version.

## 14. Conclusion

**Changeset immutability after deployment** enables Liquibase to maintain a reproducible, auditable, and upgradeable history across environments. `id`, `author`, and logical path identify the changeset; checksums guard recorded definitions against silent changes. When business needs require schema or data changes, prefer adding a new changeset in order and verifying SQL and postconditions rather than rewriting historical milestones.

Features like `runOnChange`, `runAlways`, `validCheckSum`, `clear-checksums`, `MARK_RAN`, and `changelogSync` serve specialized purposes and do not replace change-management discipline. Combining the immutability principle with Git reviews, migration testing, planned rollbacks, and consistent CI/CD lets database systems evolve safely while preserving clear visibility into everything deployed.
