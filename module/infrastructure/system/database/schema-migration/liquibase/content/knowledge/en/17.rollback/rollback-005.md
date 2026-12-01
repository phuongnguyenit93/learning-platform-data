# Rolling Back by Tag, Changeset Count, or Date in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes with Liquibase using **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a release encounters an incident, operations teams need fast answers: **which checkpoint should we return to, which changesets will be reverted, what data could be lost, and how can we verify the outcome?**

Liquibase provides ways to scope a rollback by **tag**, **changeset count**, or **date/time**. All three rely on database execution history, yet they are not equivalent and do not automatically guarantee data recovery. This lesson belongs to the **Rollback** section and guides you through choosing the right mechanism, creating and verifying markers, previewing rollback SQL, assessing DDL/DML risks, rehearsing on a rebuildable database, and coordinating safely with Spring Boot/CI/CD.

Illustrative commands follow modern Liquibase CLI conventions using PostgreSQL as the test database. **Option names, timestamp formats, and per-change-type support can vary by Liquibase/DBMS version**, so verify with `liquibase --help` and your deployed version's documentation before applying in practice.

## 1. Three Ways to Choose a Rollback Point: How Do They Differ?

| Mechanism | Typical CLI command | What gets selected | Strength | Main risk |
|---|---|---|---|---|
| **By tag** | `rollback --tag=release-1` | Changesets executed **after** the tag marker | Expresses release boundary clearly | Misplaced tag, missing tag, or tag set on unintended history |
| **By count** | `rollback-count --count=2` | The two most recently executed reversible changesets | Useful when removing an exact number of changesets | Confusing changeset count with SQL statements or deploy order |
| **By date** | `rollback-to-date --date="2026-11-19 09:00:00"` | Changesets recorded as executed after the requested timestamp | Useful when you know when the database was last in a desired state | Wrong timezone, timestamp precision, or mixing history across deploys |

Each option selects **a set of changesets to revert**, not directly a "Git source version," "number of tables," or "number of data rows." Liquibase computes the scope from the `DATABASECHANGELOG` history table, marker metadata, and the execution behavior of your version.

**Core point:** rollback means **executing reverse operations**, not turning back time across the entire database. A single changeset can contain many SQL statements; undoing one changeset may affect millions of rows or be unable to recover deleted data.

## 2. Understanding `DATABASECHANGELOG` Before Rolling Back

Liquibase tracks executed changesets in the `DATABASECHANGELOG` table, typically containing these columns:

| Column | Meaning when checking rollback |
|---|---|
| `ID` | Changeset identifier assigned by the author |
| `AUTHOR` | Changeset author |
| `FILENAME` | Identifying changelog path or logical file path |
| `DATEEXECUTED` | Timestamp recorded upon execution |
| `ORDEREXECUTED` | Execution order metadata in history |
| `EXECTYPE` | Execution status/type, e.g., `EXECUTED` or `MARK_RAN` |
| `MD5SUM` | Checksum stored by Liquibase for the changeset |
| `TAG` | Tag value if a corresponding marker was attached in history |

Query to inspect history on PostgreSQL:

```sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    tag,
    md5sum
FROM databasechangelog
ORDER BY orderexecuted;
```

In this example, lowercase table/column names follow PostgreSQL's unquoted identifier rules; on other DBMSs adjust schema and casing accordingly. Check all three of `ID`, `AUTHOR`, and `FILENAME`, because **`id` alone is not the full identity**. Moving a changelog from filesystem to classpath/JAR can change the identifying path and cause the same changeset to be treated as different unless `logicalFilePath` is consistent.

Liquibase uses metadata and execution order to compute rollback scope. Never manually `DELETE` or `UPDATE` `DATABASECHANGELOG` to "mark as rolled back." Manual history edits strip the tool of its ability to distinguish which changes truly ran.

### 2.1. Rollback in Reverse Order

Suppose an upgrade ran changesets `001`, `002`, `003`, `004`. To return to the state after `002`, Liquibase must reverse **`004` first, then `003`**. That is why rollbacks of later changesets must account for dependencies introduced by earlier ones.

For example, `003` creates an index on a column added in `002`. Undoing `003` first drops the index; continuing to undo `002` then drops the column. Reverse order helps avoid some dependency conflicts, though it does not guarantee every operation is safe: foreign keys, new data, and active application processes can still cause rollback failures.

## 3. Shared Sample Changelog for All Three Rollback Methods

Let's build a small example on a test database. Each changeset declares an explicit `rollback` action for easy observation.

File `db/changelog/master.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-demo-product"
      author: "db-team"
      changes:
        - createTable:
            tableName: demo_product
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: sku
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
                    unique: true
      rollback:
        - dropTable:
            tableName: demo_product

  - changeSet:
      id: "002-add-category"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_product
            columns:
              - column:
                  name: category
                  type: VARCHAR(60)
      rollback:
        - dropColumn:
            tableName: demo_product
            columnName: category

  - changeSet:
      id: "003-index-category"
      author: "db-team"
      changes:
        - createIndex:
            tableName: demo_product
            indexName: idx_demo_product_category
            columns:
              - column:
                  name: category
      rollback:
        - dropIndex:
            tableName: demo_product
            indexName: idx_demo_product_category

  - changeSet:
      id: "004-add-published"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_product
            columns:
              - column:
                  name: published
                  type: BOOLEAN
                  defaultValueBoolean: false
      rollback:
        - dropColumn:
            tableName: demo_product
            columnName: published
```

Each change has a clear purpose:

| Changeset | Forward migration | Declared rollback |
|---|---|---|
| `001` | Create table `demo_product` | Drop table `demo_product` |
| `002` | Add column `category` | Drop column `category` |
| `003` | Create index on `category` | Drop index |
| `004` | Add column `published` with default | Drop column `published` |

**Warning:** this example uses `dropTable` and `dropColumn` for illustration. If the table/column already holds data written after deployment, rolling back will destroy that data. **Run this example only on a rebuildable practice database**; never copy it directly into production.

### 3.1. Creating a Checkpoint After Changeset `002` for Practice

Assume the JDBC driver, connection settings, and `changeLogFile` are configured in `liquibase.properties`. One setup on a **fresh database** is to apply the first two changesets first:

```bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties update-count --count=2
```

Then create a tag while history ends at `002`, and apply the remaining two changesets:

```bash
liquibase --defaults-file=liquibase.properties tag --tag=release-1
liquibase --defaults-file=liquibase.properties update
```

At this point, expected history contains:

```text
001-create-demo-product       EXECUTED
002-add-category              EXECUTED    TAG=release-1
003-index-category            EXECUTED
004-add-published             EXECUTED
```

This is an **illustrative state**, not captured output from a live run. In your version, the `tag` command typically attaches the marker to existing history; query `DATABASECHANGELOG` to confirm `TAG` sits on the intended record. If your CLI/version does not support the exact `update-count`/`tag` syntax shown, inspect `--help` and deploy in two changelog batches on your practice database instead of guessing flag names.

## 4. Rollback by Tag: Returning to a Release Checkpoint

A tag is a **marker in database history**. Tags can represent deployment boundaries such as `release-1`, `before-pricing-v2`, or `schema-baseline-2026-11`. A tag is not synonymous with a Git branch or a data copy.

In the example state after `004`, requesting "return to `release-1`" typically means:

- Revert `004-add-published`.
- Revert `003-index-category`.
- Keep `002-add-category` and `001-create-demo-product`.

### 4.1. Verify the Tag Before Doing Anything Else

Inspect history:

```sql
SELECT id, author, filename, tag, orderexecuted, dateexecuted
FROM databasechangelog
WHERE tag IS NOT NULL
ORDER BY orderexecuted;
```

Ensure the `release-1` marker exists **on the exact target database** and is attached to the expected changeset. Some versions offer a `tag-exists` command to check markers; if used, verify syntax via `liquibase --help`. Do not place a new tag at the end of history and imagine it equals an earlier release checkpoint.

### 4.2. Preview Tag Rollback SQL

```bash
liquibase --defaults-file=liquibase.properties rollback-sql --tag=release-1
```

In this example, the previewed SQL is expected to drop column `published`, then drop index `idx_demo_product_category`. Inspect the output to confirm **no statements drop table `demo_product` or column `category`**, and no DML can cause unintended data loss.

### 4.3. Execute Rollback by Tag

**Only on a test database after previewing and accepting the impact:**

```bash
liquibase --defaults-file=liquibase.properties rollback --tag=release-1
```

Afterward, inspect the schema and `DATABASECHANGELOG` history. Changesets reverted under normal rollback mechanics are no longer recorded as executed; if the changelog still contains them, a future `update` can reapply them.

**Distinguishing tag types:** besides the CLI `tag` command, Liquibase provides the `tagDatabase` change type to record a marker directly inside the changelog. How an in-changelog tag marker is recorded and handled during rollback can differ from a CLI-attached tag, particularly across Liquibase versions. Before choosing a `tagDatabase` strategy, read your version's documentation and verify the revert scope using `rollback-sql`. Never assume both tag types behave identically at boundaries in every version.

## 5. Rollback by Changeset Count

When you know for certain which trailing changesets must be removed and no matching tag exists, you can select by **changeset count**:

```bash
liquibase --defaults-file=liquibase.properties rollback-count-sql --count=2
```

If the preview matches the target set, on a test database run:

```bash
liquibase --defaults-file=liquibase.properties rollback-count --count=2
```

With the sample history containing all four changesets, `count=2` selects the **last two changesets**: `004` and `003`. This happens to match returning to tag `release-1` **in this example only**, because the tag happens to sit right after `002`.

### 5.1. `count` Counts Changesets, Not SQL Statements

For example, the following changeset creates two columns in one element:

```yaml
databaseChangeLog:
  - changeSet:
      id: "005-add-contact-fields"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_product
            columns:
              - column:
                  name: contact_email
                  type: VARCHAR(255)
              - column:
                  name: contact_phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: demo_product
            columnName: contact_email
        - dropColumn:
            tableName: demo_product
            columnName: contact_phone
```

If `005` is the final changeset, `rollback-count --count=1` targets **the entire `005` changeset**, not just one of the two columns. One changeset containing multiple change types or SQL statements still counts as **one unit**.

### 5.2. Why Is `rollback-count` Easy to Misuse?

- While someone prepares a rollback, another pipeline might just have executed additional changesets. "The last two changesets" are no longer the two changes the operator intended to remove.
- Some changesets are recorded as `MARK_RAN` or carry special run attributes; check `EXECTYPE` and preview output for your version rather than counting entries in the changelog file.
- Changesets from multiple `include` files or multiple deployments share the same history: `count=2` does not mean "two files" or "two releases."
- Rolling back a single changeset may execute many SQL statements and take significant runtime.

Therefore, use `rollback-count` only after **reading history immediately before execution** and proving `count` maps to the exact intended changes. In environments with multiple deployment actors, coordinate so no new migration interleaves between preview and rollback.

## 6. Rollback by Date/Time

Date-based rollback targets the history state before or at a **datetime boundary**:

```bash
liquibase --defaults-file=liquibase.properties rollback-to-date-sql --date="2026-11-19 09:00:00"
```

And, only if the preview is satisfactory:

```bash
liquibase --defaults-file=liquibase.properties rollback-to-date --date="2026-11-19 09:00:00"
```

Accepted date formats depend on Liquibase version and CLI invocation; the example is illustrative only. **Never reuse the timestamp from this example on a real database.** Pick the timestamp from actual history, timezone settings, and the release boundary you intend to preserve.

Suppose `DATABASECHANGELOG` on a practice database records:

| Changeset | Illustrative `DATEEXECUTED` | Meaning |
|---|---|---|
| `001` | 2026-11-19 08:40:00 | Create table |
| `002` | 2026-11-19 08:41:00 | Add `category` column |
| `003` | 2026-11-19 10:10:00 | Create index |
| `004` | 2026-11-19 10:11:00 | Add `published` column |

The `09:00:00` marker lies between `002` and `003`. When interpreted by Liquibase with the intended timezone and precision, `rollback-to-date` targets `004` and `003`, retaining `001` and `002`.

### 6.1. Deployment Time Is Not Business Data Time

The `DATEEXECUTED` column is changeset execution metadata, not commit creation time or when a data row was inserted by the application. `rollback-to-date` does not restore tables to all row data present at 09:00:00; it only selects changesets whose rollback operations will run.

Questions to verify:

1. **Timezone:** which timezone does the CLI parameter assume, and which timezone does the driver/DBMS display in `DATEEXECUTED`?
2. **Precision:** multiple changesets may share the same second timestamp; picking a cutoff right on a boundary makes the revert set unpredictable without previewing.
3. **Multiple deployments:** a cutoff too far back can sweep in changesets from an earlier release.
4. **Different DBMSs and environments:** clocks, session timezones, and history can differ; never reuse a staging timestamp to roll back production.
5. **Special history:** `DATABASECHANGELOG` edits, moved changelogs, or re-executed changesets can affect boundary evaluation.

### 6.2. Prefer a Clear Time Gap

To pick a timestamp, query history and locate a window **containing no active changeset executions**, then choose a cutoff midway between the two groups of changesets. If no clear gap exists because changesets ran back-to-back within seconds, **do not guess sub-second offsets**; consider using a verified tag or `rollback-count` after verifying the exact count.

Never confuse `rollback-to-date` with database **point-in-time recovery (PITR)**. PITR relies on backups/WAL/redo logs or DBMS recovery facilities to restore physical state over time, typically requiring a separate operational procedure. Liquibase rollback only reverses changesets managed by Liquibase that have viable rollbacks.

## 7. Comparison Matrix Across All Three Commands on the Same State

Suppose a test database has four changesets `001`→`004`, tag `release-1` was set after `002`, and `003`/`004` ran after 09:00.

| Previewed command | Changesets expected to revert | Changesets retained |
|---|---|---|
| `rollback-sql --tag=release-1` | `004`, `003` | `002`, `001` |
| `rollback-count-sql --count=2` | `004`, `003` | `002`, `001` |
| `rollback-to-date-sql --date="2026-11-19 09:00:00"` | `004`, `003` | `002`, `001` |
| `rollback-count-sql --count=1` | `004` | `003`, `002`, `001` |

The first three rows **match only by design of this sample history**. In production, tag, count, and date can select very different scopes. Never use this table as a prediction for another database without reading its history and SQL preview.

**How to choose:** if a clear release tag exists and was verified, tag is usually preferred because reviewers understand the scope; if removing a couple of trailing changesets on stable history, count is easy to verify; if an incident correlates with a clear timestamp and history region, date can help provided timezones are carefully checked.

## 8. SQL Preview Is Mandatory Before Execution

Liquibase provides preview commands for each mode:

```bash
# By tag
liquibase --defaults-file=liquibase.properties rollback-sql --tag=release-1

# By changeset count
liquibase --defaults-file=liquibase.properties rollback-count-sql --count=2

# By date/time
liquibase --defaults-file=liquibase.properties rollback-to-date-sql --date="2026-11-19 09:00:00"
```

When reading the SQL preview, check:

1. **Scope:** which exact `id`, `author`, and `filename` entries will roll back? Are another team's changes pulled in?
2. **Order:** does dropping foreign keys, indexes, columns, and tables follow dependency order?
3. **Schema:** do statements target the right schema, tables, and object names?
4. **Data:** are there `DROP TABLE`, `DROP COLUMN`, `DELETE`, or `UPDATE` statements that erase or overwrite data?
5. **Conditions:** does rollback SQL have tight enough `WHERE` clauses, handling `NULL` values and composite keys properly?
6. **DBMS capability:** do statements use compatible syntax, transactions, and privileges?
7. **Duration and locks:** how long might large tables, large indexes, foreign keys, or triggers lock during reversal?
8. **Documentation:** do you have approval, backups, an owner, and a halt/forward-fix plan if partial rollback fails?

**Preview does not replace testing.** Liquibase may generate SQL from metadata, while real database state, new data, or transaction limits still cause runtime failures. If preview fails to generate because a change type lacks a rollback, stop and design a solution; never "just run it live" to see what happens.

## 9. Which Change Types Can Roll Back, and Is Data Preserved?

**Auto rollback** support depends on change type, DBMS, and Liquibase version. Having a change type in YAML does not prove rollback is auto-generated; many data-destructive changes cannot be reversed with generic SQL.

| Update change | Rollback capability | Risks to assess |
|---|---|---|
| `createTable` | Usually reversible via `dropTable` | Loses all data written into the table |
| `addColumn` | Reversible via `dropColumn` when DBMS supports it | Loses data written into the new column |
| `createIndex` | Reversible via `dropIndex` | Performance impact, locks, and dependencies |
| `addForeignKeyConstraint` | Reversible via `dropForeignKeyConstraint` | Removes relational protection; DBMS differences |
| `dropTable` | Cannot auto-recreate deleted data | Needs backup/snapshot or separate recovery strategy |
| `dropColumn` | Cannot auto-recover lost column values | Needs snapshot or compensating migration from a data source |
| `update` modifying existing rows | Must know old values to restore accurately | Post-deploy data may have continued changing |
| `delete` | Cannot infer deleted rows if unsaved | Needs snapshot or table storing old values |
| `sql` or `sqlFile` | Must specify explicit rollback unless supported inference exists | Arbitrary SQL may be irreversible |

### 9.1. Explicit Rollback in YAML

Example adding a column and declaring its reverse operation:

```yaml
databaseChangeLog:
  - changeSet:
      id: "010-add-internal-note"
      author: "db-team"
      changes:
        - addColumn:
            tableName: demo_product
            columns:
              - column:
                  name: internal_note
                  type: VARCHAR(255)
      rollback:
        - dropColumn:
            tableName: demo_product
            columnName: internal_note
```

The rollback looks symmetrical **at the schema level**, yet information users entered into `internal_note` after deployment will be lost if the column is dropped. In production, you might choose a **forward-fix** or keep the column until all applications stop using it, rather than rolling back immediately.

### 9.2. DML SQL Cannot Automatically Recover Old Values

Suppose a changeset updates a service fee:

```yaml
databaseChangeLog:
  - changeSet:
      id: "011-adjust-service-fee"
      author: "db-team"
      changes:
        - update:
            tableName: service_plan
            columns:
              - column:
                  name: fee_amount
                  valueNumeric: 125000
            where: "plan_code = 'BASIC'"
```

This shows the forward update; **there is no explicit rollback**. If `fee_amount` previously varied across rows or was legitimately updated by the application post-deploy, Liquibase cannot infer original values from the update statement alone. Never write a rollback setting `fee_amount = 100000` without proof that old value applied to every affected row.

For verifiable recovery, you need an appropriate snapshot, or a compensating changeset designed per business rules after inspecting latest state. **Preserving data matters more than making a rollback command report "success."**

## 10. Rollback Is Neither Transaction Undo Nor Backup Restore

These three mechanisms address different scopes:

| Mechanism | Target scope | Example |
|---|---|---|
| **DBMS transaction rollback** | Discards uncommitted changes in one transaction when DBMS supports it | A SQL statement inside a transaction errors and the database returns to pre-transaction state |
| **Liquibase rollback** | Runs reverse SQL/logic for **already-deployed** changesets | Removes an index and column from the just-executed release |
| **Backup/PITR restore** | Restores database from snapshot/transaction logs at database level | Recovers data lost to `DROP TABLE` or `DELETE` without changelog snapshots |

Not all DDL is transactional across all DBMSs. A multi-changeset Liquibase rollback can error partway through; depending on DBMS and transaction settings, earlier steps may already have committed. When that happens, inspect schema, data, and `DATABASECHANGELOG` before retrying, rather than assuming the entire rollback canceled itself.

### 10.1. Safe Data Preparation Workflow

Before a rollback that risks data loss:

- Identify whether any tables/columns hold new data that must be kept.
- Take a backup/snapshot per company policy and verify recoverability.
- Check foreign keys, triggers, materialized views, indexes, and dependent applications.
- Verify the application version running post-rollback is compatible with the rolled-back schema.
- Confirm change window, privileges, expected lock duration, and approver.
- Have a forward-fix plan ready if rollback cannot execute safely.

Never copy sensitive data into test environments without proper masking/access controls. For practice, prefer synthetic data or anonymized copies.

## 11. Contexts, Labels, Preconditions, and History During Rollback

In systems sharing one changelog across multiple environments, changesets may carry `contextFilter`, `labels`, or `dbms`. Filters during `update` determine which changesets run; thus each database has **different actual execution history**.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "020-load-demo-product"
      author: "db-team"
      contextFilter: "@demo-data"
      changes:
        - insert:
            tableName: demo_product
            columns:
              - column:
                  name: id
                  valueNumeric: 900020
              - column:
                  name: sku
                  value: "DEMO-020"
      rollback:
        - delete:
            tableName: demo_product
            where: "id = 900020 AND sku = 'DEMO-020'"
```

If `020` was not selected when updating production, it will not appear in production execution history. You cannot determine how many changesets to roll back by **counting elements in YAML**, because actual execution also depends on contexts, labels, DBMS, preconditions, and previously run changesets.

When preparing a rollback:

1. Read the exact `DATABASECHANGELOG` of the target database.
2. Inspect preview command output using the exact version, context/label, and database settings.
3. Check whether any changesets were recorded as `MARK_RAN` or use `runAlways`/`runOnChange`, requiring separate evaluation.
4. Note that changing a context filter does not automatically revert already-deployed changes.
5. Never treat a context name like `prod` as proof that the JDBC URL actually points to production.

Preconditions validate conditions before executing certain changesets, yet **do not guarantee rollback will safely reverse every application change**. When rollback-specific guards are needed, check your Liquibase version's support and write tests to confirm behavior; never assume update preconditions alone protect rollback operations.

## 12. Rollback in Spring Boot and CI/CD

A Spring Boot application can run migrations on startup:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

When a production rollback is required, a common governance practice is using a **dedicated Liquibase CLI orchestration job** with the exact artifact and target database connection, while controlling application startup.

Why? After rolling back `003` and `004`, if the next application startup still carries the changelog containing `003`/`004` and auto-runs `update` on boot, Liquibase may **reapply the just-rolled-back changesets**. That defeats the rollback even though the initial command succeeded.

A reference CI/CD workflow:

```text
Release incident or checkpoint revert request
              |
              v
Confirm target DB, artifact, and DATABASECHANGELOG history
              |
              v
Choose tag / count / date per intended scope
              |
              v
Preview rollback SQL, review data/lock impact
              |
              v
Backup, approval, select compatible application version
              |
              v
Block competing migrations, run monitored rollback
              |
              v
Verify schema, data, history; keep app on matching version
```

Safeguards to include in pipelines:

- Rollback jobs must be **intentionally triggered and approved**, never auto-retried immediately after an unexplained error.
- Configuration must explicitly specify JDBC URL, default schema, credentials, changelog, Liquibase/extension versions, and tag/count/date parameters.
- Use the exact same configuration/artifact for preview and execution; never preview on staging then execute on production with different changesets.
- Check live database state and deployment locks; prevent an `update` job from running between preview and rollback.
- Archive SQL previews, approver info, logs, and post-rollback state without exposing secrets.
- Verify the application after rollback is compatible with the resulting schema and remaining data.

A safer strategy when data cannot be recovered is **roll forward**: ship new changesets and a fixed application build instead of tearing down schema objects. Base the decision on root cause and actual risk rather than assuming rollback is always better than forward-fix.

## 13. Verifying Results After Rollback

After execution, do not just look at a CLI "success" message. Verify:

1. **Schema**: were the targeted columns/indexes truly removed; are tables/columns meant to stay still intact?
2. **Data**: was any valid data lost, were referential constraints broken, or did inconsistencies appear?
3. **History**: does `DATABASECHANGELOG` no longer list changesets reverted under standard rules, while retained changesets remain?
4. **Application**: can the running application version read and write cleanly against the post-rollback schema?
5. **Pipeline**: are auto-migration jobs controlled so they do not unexpectedly reapply changes?
6. **Observability**: are connection errors, SQL errors, transactions, replication, and application latency stable?

Example history query:

```sql
SELECT id, author, filename, tag, exectype, orderexecuted, dateexecuted
FROM databasechangelog
ORDER BY orderexecuted;
```

Example checking remaining columns in PostgreSQL under schema `public`:

```sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'demo_product'
ORDER BY ordinal_position;
```

Example checking indexes:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'demo_product';
```

If you just rolled back changesets `004` and `003`, the `demo_product` table still exists and column `category` remains; column `published` and index `idx_demo_product_category` are gone. That is the **expected exercise outcome**—confirm actual outcomes only after querying and inspecting the database.

## 14. Common Issues and How to Diagnose Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Tag not found | Database wasn't tagged, wrong tag name, or tag is elsewhere | Check `TAG` in `DATABASECHANGELOG` and target URL/schema |
| Rollback-count removes more/fewer than expected | Counted files/SQL instead of changesets; interleaved migration occurred | Inspect history and preview; verify exact trailing changesets |
| Rollback-to-date selects wrong point | Wrong timezone, precision, or timestamp taken from another system | Compare `DATEEXECUTED` and SQL preview on the same database |
| Preview fails to generate rollback SQL | Change type lacks auto-reversal or needs explicit rollback | Design safe compensation/restore and test on a copy |
| Rollback fails due to foreign key/index | Dependency relationship or mismatched DDL ordering | Inspect DBMS metadata and dependency teardown plan |
| Partial changes rolled back then command failed | Non-transactional DDL or changed transaction state | Stop, inspect schema/data/history; do not blindly retry |
| Data lost after `dropTable`/`dropColumn` | Rollback only reverts schema shape without data snapshot | Recover from backup or perform a controlled forward-fix |
| Changesets auto-reapply after rollback | `update` or Spring Boot started with old changelog | Control job/application versions and release plan |
| Checksum error when preparing rollback | Executed changeset content was edited or path changed | Cross-check released artifact, `MD5SUM`, and `FILENAME` |
| Rollback passes on staging but fails on production | Different data, DBMS, privileges, or configuration | Test on a production-like copy and standardize privileges/DBMS |
| SQL preview doesn't match actual execution | Version/config mismatch or DB state changed between preview and run | Use identical artifact and state; freeze competing migrations |
| New tag placed at end of history causes rollback to "do nothing" | Marker placed at wrong position | Inspect tag location; do not confuse current tag with prior release |

## 15. Hands-On Lab: Comparing Tag, Count, and Date

Run on an isolated, recreatable database using the four-changeset changelog from section 3.

### Round A — By Tag

1. Run `validate` then `update-count --count=2` to create the table and `category` column.
2. Attach tag `release-1` and query `DATABASECHANGELOG` to confirm the tag sits on the post-`002` checkpoint.
3. Run `update` to apply `003` and `004`.
4. Record the changeset list along with live schema state.
5. Run `rollback-sql --tag=release-1`; confirm SQL removes only `004` and `003`.
6. Run `rollback --tag=release-1`; confirm `published` and the index disappear while `category` and the table remain intact.

### Round B — By Count

1. **Recreate** the practice database and apply all four changesets.
2. Run `rollback-count-sql --count=1`; identify `004` accurately.
3. Run `rollback-count-sql --count=2`; identify `004` and `003`.
4. Only after understanding scope, run `rollback-count --count=2`.
5. Inspect `DATABASECHANGELOG` and schema, comparing against Round A's results.

### Round C — By Date

1. Recreate the practice database and apply `001` and `002`.
2. Record `DATEEXECUTED` for the first two changesets.
3. Leave a clear time gap before applying `003` and `004`; record their actual timestamps.
4. Pick a cutoff **between** the two timestamp groups without reusing the illustrative timestamp from this lesson.
5. Run `rollback-to-date-sql` with that cutoff and verify it selects `003`/`004`.
6. Execute `rollback-to-date` only on the practice database, inspect results, and explain differences if timestamps were close together.

### Round D — Verifying Data Risk

1. With `004` applied, insert a dummy row into `demo_product` with a `published` value.
2. Preview rolling back `004` and observe that `dropColumn(published)` wipes out the newly entered field.
3. Propose a safer plan: backup/snapshot or forward-fix depending on the goal, rather than assuming rollback preserves data.
4. Test the rollback command on the recreatable database and verify what data actually remains.
5. Describe what happens if a Spring Boot application automatically runs `update` again immediately after rollback.

## 16. Pre-Production Rollback Decision Checklist

- [ ] Verified **exact database, schema, account, changelog, and Liquibase version**.
- [ ] Read `DATABASECHANGELOG` to see which changesets truly ran.
- [ ] Rollback target clearly stated as **tag**, **count**, or **date**, without confusing it with a Git commit or backup.
- [ ] For tag: marker exists and sits at the right release boundary.
- [ ] For count: counted actual changesets, not SQL statements, files, or deployments.
- [ ] For date: cutoff cross-checked against `DATEEXECUTED`, timezone, and timestamp precision.
- [ ] Ran the corresponding `*-sql` preview command and reviewed all reverse SQL.
- [ ] Confirmed rollback support per change type and assessed data-loss steps.
- [ ] Checked foreign keys, indexes, transactions/DDL, privileges, and expected lock duration.
- [ ] Backup, snapshot, or forward-fix plan ready and appropriately rehearsed.
- [ ] Tested rollback on a database with production-like data and history.
- [ ] Controlled update jobs and Spring Boot auto-migration to prevent unintended re-application.
- [ ] Confirmed application version compatibility with the post-rollback schema.
- [ ] Have approval, designated owner, logging, and post-deployment verification criteria.
- [ ] Never manually edited `DATABASECHANGELOG`/checksums to hide errors or force re-runs.

**Conclusion:** rolling back by **tag** fits release boundaries, by **count** fits removing an exact small set of trailing changesets, and by **date** fits when a clear time boundary exists and timezones have been verified. Whichever you choose, Liquibase rollback remains **a reverse migration with real impact**: preview first, assess data loss, preserve `DATABASECHANGELOG` history, and verify on an equivalent database. Coordinating closely with changelogs, checksums, preconditions, Spring Boot, and CI/CD is how to use rollbacks responsibly in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`.
