# Principles for Protecting History and Avoiding Manual Edits to Tracking Tables

## 1. Why Must Liquibase History Be Protected?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Verifiable migration workflows, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration all rely on one critical source of truth: **Liquibase's record of which changesets have been applied to the database**.

Every time `update` runs, Liquibase compares the current changelog against the history table. From that, it determines which changesets are pending, which have already run, which have mismatching checksums, and whether any need re-processing per configuration. If someone manually edits, deletes, or inserts records in the history table, Liquibase can misinterpret the database state.

For example:

- Deleting a `DATABASECHANGELOG` row makes an already-run changeset look unrun; the next `update` may attempt to recreate the table or re-add the column.
- Manually inserting a "ran" row for a changeset that never executed causes Liquibase to skip a required migration while the real schema still lacks the object.
- Changing an `MD5SUM` value can conceal that changeset content was modified.
- Changing `FILENAME` alters part of the identity, causing the same `id` and `author` to be recognized as a different changeset.
- Editing tags or execution timestamps can distort rollback boundaries and history reports.

This lesson explains how Liquibase stores and checks history, why you should not operate directly on metadata tables, how to handle checksum mismatches or locks via supported mechanisms, and how to protect history in deployment pipelines.

**Core principle:** tracking tables are operational state managed by Liquibase. Fix root causes in changelogs, configuration, or deployment workflows; use supported sync/repair commands only with an explicit plan, never ad-hoc SQL to "turn the build green".

## 2. Two Metadata Tables with Distinct Roles

Liquibase typically uses two primary metadata tables:

| Table | Role | Key data |
|---|---|---|
| `DATABASECHANGELOG` | Records the history of changesets processed on the database | `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, `TAG`, and other metadata |
| `DATABASECHANGELOGLOCK` | Coordinates concurrent Liquibase runs against the same database | `LOCKED` status, lock grant timestamp, and process/host holding the lock |

Metadata table names and schemas can be configured differently per project. When inspecting, confirm the exact database, catalog/schema, and table names Liquibase uses. Never assume every environment places metadata tables in `public` or the default schema.

### 2.1. DATABASECHANGELOG Is History, Not a Schema Snapshot

`DATABASECHANGELOG` does not store full table definitions, data contents, or database backups. It stores a trace of changesets Liquibase processed along with metadata for identification, verification, and reporting.

Therefore, both of the following can occur:

- History says a changeset ran, yet a DBA or external script altered the schema afterward.
- The schema happens to contain a table/column resembling the desired result, yet Liquibase never recorded the corresponding changeset.

The history table never provides absolute proof that the current schema is right. Metadata must be combined with schema inspection, data verification, and operational logs.

### 2.2. DATABASECHANGELOGLOCK Is Not Where Changesets Are Marked

The lock table prevents multiple Liquibase processes from updating the same database concurrently. It does not store the list of executed changesets. Deleting history records to release a lock is a severe confusion of two separate responsibilities.

If a lock remains held after a failed run, first determine whether any migration process is still active. The `release-locks` command can be used once you verify the lock was abandoned and no legitimate process is running; do not manually edit the `LOCKED` column with SQL without investigating.

## 3. History Fields to Understand

Common columns in `DATABASECHANGELOG`:

| Column | Meaning |
|---|---|
| `ID` | Changeset `id` value |
| `AUTHOR` | `author` value |
| `FILENAME` | Logical path of the changelog containing the changeset |
| `DATEEXECUTED` | Timestamp when Liquibase recorded execution |
| `ORDEREXECUTED` | Recorded execution order |
| `EXECTYPE` | Processing type, e.g., `EXECUTED`, `MARK_RAN`, or `RERAN` |
| `MD5SUM` | Checksum stored by Liquibase for the changeset |
| `TAG` | Tag milestone recorded in history |
| `CONTEXTS` / `LABELS` | Associated context/label metadata when recorded |
| `DEPLOYMENT_ID` | Deployment batch identifier in versions/configs that include this field |

Column layout can vary across Liquibase versions and metadata configurations. Inspect the table's real schema and your active version's documentation; do not write scripts assuming every column always exists.

### 3.1. The Changeset Identifier

Liquibase identifies a changeset by the triplet:

```text
(id, author, logical changelog file path)
```

Example:

```text
ID       = 010-create-customer
AUTHOR   = platform-team
FILENAME = db/changelog/changes/010-create-customer.yaml
```

If you move the file to another directory or alter how Liquibase resolves paths, the `FILENAME` component can change. Even with `id` and `author` unchanged, Liquibase may view the changeset as a new identity.

Therefore, once a changeset has been deployed, do not casually rename or move files. When restructuring is needed, inspect historical `FILENAME` values per environment and use `logicalFilePath` within the scope/syntax supported by your version to maintain the proper logical identity. The logical value must match recorded history exactly; do not guess or edit the metadata table to match the new path.

## 4. Checksums Detect Content Changes

When Liquibase processes a changeset, it calculates a checksum and stores it in `MD5SUM`. On subsequent runs, Liquibase recalculates it under the active version's mechanism and compares it against the historical value. If already-applied changeset content was edited in a way that affects the checksum, Liquibase may raise a checksum mismatch error.

Checksums detect when changeset content changed since it was recorded. They are **not cryptographic security signatures**, do not prove who edited the file, and do not confirm the live schema is still accurate. They are also not raw hashes of every byte in the file: normalization and checksummed content depend on change type and Liquibase version; not every whitespace or comment change necessarily alters the checksum.

### 4.1. Distinguishing Identity from Checksum

| Mechanism | Question | When changed |
|---|---|---|
| Identity (`id` + `author` + file path) | Is this an already-recorded changeset? | May be treated as a new changeset |
| Checksum (`MD5SUM`) | Does the identified changeset's content still match? | May trigger checksum error or intentional rerun behavior |

Examples:

- Keep identity unchanged, edit already-run table-creation SQL: checksum may mismatch.
- Keep content unchanged, change `id`: identity differs, Liquibase may treat it as a new changeset.
- Keep `id` and `author` unchanged, change logical path: identity may also differ.

Changing a checksum does not fix identity; changing a path is not a fix for a checksum error. Identify the exact problem category before choosing a remedy.

### 4.2. What Does a Checksum Mismatch Indicate?

A mismatch error can arise from:

1. A developer editing an already-deployed changeset.
2. Two release branches carrying different content for the same changeset.
3. A team modifying a `runOnChange` view/procedure definition whose content is processed differently than expected.
4. A Liquibase version upgrade changing checksum calculation/interpretation, requiring upgrade evaluation.
5. A prior configuration change or manual metadata edit leaving history out of sync with source.

Do not immediately run `clear-checksums` or edit `MD5SUM`. First locate which changeset mismatched, compare deployed source, Git history/artifacts, reported checksums, DBMS, and Liquibase version across environments.

## 5. Why You Must Strictly Avoid Manual SQL Edits to DATABASECHANGELOG

Direct SQL against metadata tables can desynchronize Liquibase and the database. Operations to avoid include:

| Manual operation | Possible consequence |
|---|---|
| `DELETE FROM DATABASECHANGELOG ...` | Already-run changeset looks pending and may re-run |
| `INSERT INTO DATABASECHANGELOG ...` | Unrun changeset gets marked ran, skipping mandatory DDL/DML |
| `UPDATE MD5SUM ...` | Hides that changeset content differs from history |
| Editing `ID` / `AUTHOR` / `FILENAME` | Breaks identity and linkage between changelog and history |
| Editing `EXECTYPE` / `DATEEXECUTED` / `ORDEREXECUTED` | Corrupts ordering and deployment status reporting |
| Editing `TAG` | Can alter rollback boundaries |
| Deleting or inserting rows in `DATABASECHANGELOGLOCK` | Can cause lock contention or unsafe concurrent execution |

### 5.1. Risk Example: Deleting a History Row

Suppose changeset `010-create-customer` created table `customer_account` and history recorded it. Someone deletes that row from `DATABASECHANGELOG` thinking it should "run again just to be sure".

On the next `update`, Liquibase treats the changeset as pending and attempts `CREATE TABLE customer_account` again. The result can be a "table already exists" error, or worse, if the changeset contains unsafe operations, duplicate data or corrupted state.

Deleting a history row neither drops the created table nor undoes data. It simply destroys Liquibase's record of the prior run.

### 5.2. Risk Example: Manually Inserting a Row

Conversely, if a DBA manually inserts a `DATABASECHANGELOG` record for changeset `020-add-status-column` without running the DDL, Liquibase skips the changeset. The application then queries `status_code` and crashes because the column does not exist.

This is why you must never fabricate "executed" records via SQL. If the database was built manually or migrations ran outside Liquibase, use supported baseline/synchronization workflows with actual schema verification.

### 5.3. Do Not Edit MD5SUM to Hide a Mismatch

If you replace `MD5SUM` with the new checksum or an arbitrary value, Liquibase may stop warning that the historical changeset differs from the current file. Yet the live schema can still reflect the old content. "Making checksums match" does not cause the database to execute unapplied SQL changes.

If a known checksum must be accepted in a valid case, use `validCheckSum` in the changelog with the specific value, justification, and explicit review; never update the checksum column directly.

## 6. How to Handle a Modified Deployed Changeset

The universal rule is that **deployed changesets must be treated as immutable**. When schema or data needs to change, create a new changeset.

Example old changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-customer
      author: platform-team
      changes:
        - createTable:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
```

If an `email` column is needed later, create a new changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-add-customer-email
      author: platform-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: email
                  type: varchar(320)
```

The second snippet is a standalone illustrative changeset; in a real changelog, include it in proper sequence or place it in a valid root file. Never go back and edit an already-run changeset `010` to add the column.

### 6.1. When Is runOnChange Appropriate?

`runOnChange: true` allows a changeset to re-execute when checksum-affecting content changes, suiting declarative objects such as views or stored procedures when replacement is designed safely.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 030-replace-customer-summary-view
      author: platform-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_summary
            replaceIfExists: true
            selectQuery: |
              SELECT id, email
              FROM customer_account
```

Understand its limits clearly:

- `runOnChange` does not turn a changeset into a place to freely edit arbitrary schema migrations.
- Changing a view can break column contracts with older applications.
- Rollback of a re-run changeset does not automatically store every prior definition.
- Whitespace-only or comment-only edits may not alter the checksum depending on processing rules.

Never use `runAlways` or `runOnChange` to dodge a checksum mismatch on a changeset that creates tables, deletes data, or performs non-idempotent operations.

### 6.2. When Is validCheckSum Considered?

`validCheckSum` allows declaring specific checksums acceptable for a changeset in well-understood cases. For example, it may be needed when a deployed change was adjusted in a way that does not change database outcome yet Liquibase must accept a specific historical checksum, or when a reviewed compatibility plan exists.

Principles:

1. Determine the real checksum from errors/logs or a version-supported checksum command.
2. Compare before/after changeset contents and confirm the edit genuinely does not alter database state.
3. Declare the exact allowed checksum in the changelog and document the justification in review.
4. Test on representative databases across all environment branches.
5. Do not use wildcards like `ANY` to broadly disable checks without approved justification.

`validCheckSum` does not apply missing migrations and does not prove the live schema matches the new definition. It is an intentional checksum-check exception, not an arbitrary history-editing tool.

## 7. Supported Liquibase Commands for Diagnosis and Handling

Using Liquibase's own commands keeps metadata logic consistent compared to hand-written SQL. CLI syntax varies across versions, so check help/docs for your exact version.

| Command | Purpose | Warning |
|---|---|---|
| `validate` | Checks changelog structure and validity per Liquibase's supported checks | Does not prove actual schema and data are completely valid |
| `status --verbose` | Views pending changesets | Results depend on database, root changelog, and filters |
| `history` | Views deployed changeset history | Verify target database and metadata schema |
| `calculate-checksum` | Computes checksum for a changeset per version syntax | Must supply exact changeset identity and file |
| `clear-checksums` | Clears stored checksums so Liquibase recomputes them on next update | Broad impact; do not use to mask dangerous edits |
| `changelog-sync` | Marks eligible changesets as synced without running their changes | Use only to baseline databases already holding right schema/data |
| `changelog-sync-to-tag` | Syncs history up to a tag where supported | Must verify scope and real state |
| `mark-next-changeset-ran` | Marks the next changeset as ran without executing content per command semantics | Use only when the change was applied and verified externally |
| `list-locks` | Views recorded locks | Do not clear locks without checking running processes |
| `release-locks` | Releases an abandoned Liquibase lock | Use only after confirming no legitimate migration is running |

Command names may be kebab-case or camelCase depending on version. Do not copy commands from documentation for a different version without verifying. In particular, `clear-checksums`, `changelog-sync`, and `mark-next-changeset-ran` affect how Liquibase interprets history; they are not harmless "repair" commands.

## 8. clear-checksums: Right Timing, Right Scope

`clear-checksums` clears stored checksum values in `DATABASECHANGELOG` so Liquibase recomputes them on the next update. It does not delete changesets, does not re-execute all DDL/DML, and does not repair schema.

Example command:

```bash
liquibase clear-checksums
```

Afterward, when `update` runs, Liquibase can compute and store new checksums from current changelog content for recorded rows. Because this affects checksums of many changesets, understand the reason and scope before running it.

### 8.1. When Can It Be Considered?

One case to evaluate is a Liquibase upgrade that changes checksum calculation/interpretation across versions, or when a checksum standardization plan has been verified on a database copy. Before executing:

1. Record the current and target Liquibase versions.
2. Back up metadata and database per policy.
3. Confirm the artifact's changelog matches the deployed version.
4. Compare checksums/history on a representative environment.
5. Identify any changesets whose content genuinely differs rather than just checksum representation.
6. Execute only within a controlled workflow, then inspect history and the next update.

### 8.2. When Must It NOT Be Used?

Do not use `clear-checksums` as a quick fix for:

- Editing SQL inside an already-run table/column creation changeset.
- Suppressing a checksum error without understanding content differences.
- Legitimizing a manually altered metadata row.
- Making environments with different histories look identical.
- Avoiding creating a new changeset for a schema change.

Clearing checksums does not apply new content to the database. If a change affects schema or data meaningfully, you need a new changeset and a real migration plan.

## 9. changelog-sync and Baselining Existing Databases

Some projects applied schemas using another tool or had databases existing prior to Liquibase. In those cases, `changelog-sync` can record changesets as synchronized without executing their changes.

This is a **baselining workflow**, not a generic fix for mismatches.

### 9.1. Preconditions Before Syncing

Before using it, prove the real database has already reached the exact state described by the corresponding changelog:

- Tables, columns, data types, defaults, and constraints exist accurately.
- Indexes, views, triggers, functions, and related objects match.
- Reference data and data migration steps were applied accurately.
- Every changeset being marked ran has its equivalent effect already present.
- Include scope, contexts, labels, DBMS, and tags match the baseline plan.

If only a similarly named table exists while missing an index or having a wrong constraint, marking the changeset ran creates false history. Liquibase will skip operations that never actually executed.

### 9.2. Baseline Command

Illustrative CLI command:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  changelog-sync
```

This command does not execute changeset bodies like `update`. It records history for synced changesets within scope/configuration. Filter options, tags, and version behavior can affect which changesets get recorded.

**Never run `changelog-sync` merely to silence checksum errors or clear the pending list.** First produce a schema/data comparison report and confirm baseline scope; test on a database copy and obtain explicit approval.

### 9.3. mark-next-changeset-ran

If a specific changeset was just applied manually under a controlled procedure, `mark-next-changeset-ran` may be considered to record the next changeset without re-running its contents. However, confirm precisely which changeset is "next" per root changelog, filters, and history. If the manual operation was not fully equivalent to the changeset's content, marking it causes history to diverge from reality.

Whenever possible, let Liquibase execute the change and record history within the same workflow rather than marking after external execution.

## 10. Keeping Identity Stable When Reorganizing Changelogs

The logical path is part of the identifier. Hence, relocating a file can produce a historically "new" changeset even when content and `id`/`author` remain unchanged.

Before moving files:

1. Query `ID`, `AUTHOR`, and `FILENAME` of the changesets in every environment.
2. Define the new logical path and include/resource-accessor behavior.
3. Keep `id` and `author` unchanged.
4. Use `logicalFilePath` at the scope supported by your Liquibase version if the old logical path must be preserved.
5. Run `status --verbose` and confirm old changesets do not unexpectedly appear pending.
6. Inspect expected SQL and verify on a database with representative history.

Never edit `FILENAME` directly in `DATABASECHANGELOG` to "match" a new path. If logical paths must change, do so via supported changelog configuration and verify recognition behavior.

### 10.1. Avoid Reusing IDs

Never reuse the same triplet (`id`, `author`, logical path) for a different change. For new schema changes, create a new changeset with a distinct identifier. If two independent feature branches pick the same ID, resolve the collision before merging; never alter the ID of an already-deployed changeset to resolve a conflict later.

### 10.2. Append-Only Changelogs Are a Useful Convention

A simple convention is treating deployed changeset folders as append-only history:

- Add new changesets for new changes.
- Do not edit content of already-run changesets.
- Do not delete already-run history files.
- Do not arbitrarily change `id`/`author` or logical paths.
- Document explicit justifications for exceptions like `validCheckSum` or `runOnChange`.
- Retain release artifacts/changelogs per release for traceability.

This governance rule enables multiple teams to deploy together without corrupting history.

## 11. Handling DATABASECHANGELOGLOCK Properly

When a Liquibase process starts a migration, it uses `DATABASECHANGELOGLOCK` to prevent another process from running concurrently against the same database. If a process is killed or crashes mid-run, the lock may remain recorded.

Before releasing:

1. Check whether the Liquibase process or CI job is still running.
2. Check `LOCKGRANTED` timestamp, `LOCKEDBY` info, and related logs.
3. Check database sessions to see if any DDL/DML or transaction is still active.
4. Confirm no other deployment is using the same metadata.
5. Only after proving the lock is orphaned, use a supported command like `release-locks`.
6. After releasing, inspect schema state, `DATABASECHANGELOG`, and run `status` to determine the resumption point.

Example check/release commands:

```bash
liquibase list-locks
liquibase release-locks
```

Never run `release-locks` while a legitimate migration is still active; doing so allows another process to start concurrent updates and cause contention. Do not default to SQL `UPDATE DATABASECHANGELOGLOCK SET LOCKED = FALSE`, as it bypasses Liquibase's checks and handling logic.

A held lock does not mean the changeset failed completely or changed nothing. Once the process stops, check logs and inspect schema/history to see which changesets completed.

## 12. Diagnosing Checksum Mismatches with Evidence

When Liquibase reports a checksum mismatch, follow this sequence:

### Step 1. Record Error Details

Save changeset ID, author, file path, historical checksum, and Liquibase's computed checksum. Do not edit files or metadata before capturing state.

### Step 2. Inspect Changelog Source

Verify the exact branch, commit, artifact, packaged files, and included files. Check whether a changeset was edited, reformatted, or moved.

### Step 3. Compare Environments

Check the same changeset across development, staging, and production. If checksums differ, find the commit/artifact deployed to each environment. Do not assume databases ran the same changelog version merely because they share a repository.

### Step 4. Identify the Difference Type

Classify the difference into:

- Genuine DDL/DML change.
- Non-semantic edit that still affects checksum depending on change type.
- Change caused by Liquibase version or canonicalization rules.
- Path/identity change rather than a pure checksum issue.
- Manually edited metadata or corrupted history.

### Step 5. Choose the Right Action

| Investigation finding | Handling direction |
|---|---|
| Already-run changeset had logic edited | Restore historical file and create a new changeset |
| View/procedure intentionally evolves with content | Evaluate `runOnChange` and rollback before editing |
| Known change proven not to alter database outcome | Consider specific `validCheckSum` after review |
| Checksum difference from Liquibase upgrade | Test upgrade workflow and controlled `clear-checksums` on a copy |
| Logical path changed | Preserve identity via appropriate `logicalFilePath` mechanism |
| History table edited or missing rows | Halt updates, reconcile backups/logs/schema, prepare an approved repair plan |

No single command resolves every case. Choose actions based on evidence, not on making the pipeline turn green.

## 13. Read-Only Metadata Queries for Auditing

The queries below are strictly for inspection, never for modifying tracking tables. Replace schema/table names if your project configures non-default names.

### 13.1. View Most Recent History

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM,
       TAG
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED DESC, DATEEXECUTED DESC;
```

Not every version contains every column shown; inspect the real table structure before running the query.

### 13.2. Find Duplicate Identifiers in Metadata

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       COUNT(*) AS record_count
FROM DATABASECHANGELOG
GROUP BY ID, AUTHOR, FILENAME
HAVING COUNT(*) > 1;
```

Unexpected results require investigating metadata version/schema, invocation style, and data origins. Do not delete duplicate rows before verifying history and impact.

### 13.3. View Lock Status

```sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
```

This is an observational query. Never use `LOCKED = TRUE` as the sole justification to clear a lock: verify whether the holding process is still alive.

### 13.4. Reconcile Metadata with Real Schema

Use `information_schema` or DBMS catalogs to inspect tables/columns/constraints, without comparing only object names. Verify types, nullability, defaults, indexes, FKs, views, and relevant data contents. Liquibase metadata and schema state are two complementary sources of truth.

## 14. Protecting Metadata Across Multiple Environments and Branches

Each database has its own history. Development may have run newer changesets than production; staging may have a changeset marked `MARK_RAN`; production may have been baselined separately. Therefore, you cannot copy or edit one environment's history table to replace another's.

Principles:

1. **One reviewed changelog artifact:** build and deploy the exact same verified changelog version.
2. **Never share metadata across independent databases:** each database manages its own history/lock tables under proper configuration.
3. **Never edit history directly to sync:** use supported baselining or synchronization when backed by real schema evidence.
4. **Watch for drift:** inspect actual schema against expected changes, not just changeset counts.
5. **Retain artifact history:** trace changelog, checksum, Liquibase version, and commit for every rollout.
6. **Govern permissions:** application runtime accounts do not need write access to metadata tables; migration accounts should follow least privilege and auditing.
7. **Branch reviews:** resolve changeset conflicts before merging; never edit released changesets just to make branches "align".

### 14.1. Multi-Environment Baselining

When adopting Liquibase on an existing system, evaluate each environment independently. If production and staging have differing schemas, running the exact same `changelog-sync` command could write false history in one of them. Report discrepancies, standardize schemas, or build state-appropriate baselines before resuming unified deployments.

## 15. CI/CD: Preventing Manual Metadata Edits Through Process

A pipeline can enforce control gates:

```text
Commit changelog
      |
      v
Review: were deployed changesets edited?
      |
      v
validate + checksum/history check
      |
      v
Preview update-sql / rollback-sql
      |
      v
Verify schema and data on representative environment
      |
      v
Release approval
      |
      v
Liquibase update / rollback
      |
      v
Audit DATABASECHANGELOG and schema post-deploy
```

Specifically:

- **Code review:** already-run changesets stay immutable; all new DDL/DML uses new changesets except approved exceptions.
- **Artifact integrity:** archive commit, Liquibase version, driver, DBMS, and root changelog used during deployment.
- **Preview:** generate SQL before update/rollback and review destructive operations, data scope, and dependencies.
- **History audit:** record ID/AUTHOR/FILENAME, EXECTYPE, timestamps, and outcomes.
- **Lock control:** single migration owner; prevent multiple pipelines or app startups from competing.
- **Least privilege:** runtime accounts cannot update/delete Liquibase metadata; migration privileges are strictly controlled.
- **Recovery:** backups/point-in-time recovery and repair procedures must be tested before emergencies occur.
- **Incident procedure:** if metadata is corrupted, halt deployments and require reconciliation rather than running ad-hoc history-fix scripts.

### 15.1. Spring Boot and Automatic Liquibase Execution

Spring Boot can run Liquibase on application startup:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

This configuration must align with the pipeline. If CI/CD owns migrations, configure the application not to auto-run Liquibase in that environment per project architecture. If both startup and pipelines can run, enforce consistent locking and ownership. `DATABASECHANGELOGLOCK` does not replace approval gates or stop an instance from executing pending changesets after the team rolled back.

## 16. Incident Response When Metadata Was Manually Modified

If the history table shows signs of modification outside Liquibase:

1. **Halt automated updates/rollbacks** that could complicate state further; notify operational owners per internal process.
2. **Preserve evidence:** back up metadata, Liquibase logs, database audit logs, commits/artifacts, and deployment timestamps.
3. **Identify manual edits:** which rows were inserted/deleted/updated; which columns changed; which user or job performed them if audit logs exist.
4. **Reconcile actual schema and data:** determine which DDL/DML actually ran, which changesets were applied, and what out-of-band changes exist.
5. **Compare environments:** locate accurate historical state or trusted backups without blindly copying from another environment.
6. **Plan repair:** may require restoring metadata from backup, verified baselining/syncing, or compensating migrations; choices must be reviewed by the Liquibase owner/DBA.
7. **Test on a copy:** verify the next update/rollback does not repeat changes, skip migrations, or lose data.
8. **Restore privileges and controls:** revoke unnecessary metadata-edit privileges, strengthen auditing, and prevent recurrence.
9. **Post-verify:** confirm history, schema, data, and application are consistent.

Do not immediately run `changelog-sync` or `clear-checksums` to mask anomalies. Neither command can reconstruct true history without knowing which SQL actually applied.

## 17. Lab Exercise: Verifying Checksums and Preserving History

**Goal:** practice on a dedicated lab database to understand the relationship between changelogs, checksums, and metadata.

### Step 1. Create and Apply a Changeset

Create changeset `001-create-customer` creating `customer_account`, run `update`, and inspect the history row in `DATABASECHANGELOG`. Record `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, and `EXECTYPE`.

### Step 2. Edit the Already-Run Changeset in a Lab Branch

Try adding a column directly to the old changeset. Run `validate` and `update` to observe checksum/identity behavior in your active Liquibase version. Never apply this pattern to a real release branch.

### Step 3. Restore the Old Changeset and Create a New Changeset

Revert changeset `001` to its deployed contents. Create a separate `002-add-customer-email`, run `update`, and verify two history rows exist. Contrast this with editing the old changeset.

### Step 4. Test validCheckSum in a Controlled Scenario

Create a lab scenario where checksums differ while content is proven not to alter schema outcome. Locate the exact checksum in error/diagnostic output, declare exact `validCheckSum`, and observe. Do not use `ANY` as a blanket fix.

### Step 5. Test clear-checksums

Back up the lab database, run `clear-checksums`, inspect metadata values, and run `update` in the test environment. Note that this command does not re-run all previously executed changesets, but instead has Liquibase recompute checksums under the subsequent mechanism. Never practice on production.

### Step 6. Test Baselining Against an Existing Schema

Create a lab database whose schema matches the changelog outcome by another means. Compare structure, data, constraints, indexes, and views. Only after proving equivalence should you test `changelog-sync` and verify history. Deliberately omit an index or constraint in a second test to observe why syncing would record false history.

### Step 7. Test Lock Handling

In the lab, simulate an orphaned lock with no running Liquibase process. Inspect `list-locks`, check sessions, and run `release-locks` per procedure. Never edit `DATABASECHANGELOGLOCK` with direct SQL.

**Completion criteria:** able to explain why identity differs from checksum, avoid editing metadata with SQL, distinguish `clear-checksums` from `changelog-sync`, and know how to halt and investigate when history is no longer trustworthy.

## 18. Checklist for Protecting Liquibase History

- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` roles are understood accurately and never conflated.
- [ ] No manual INSERT/UPDATE/DELETE scripts touch metadata tables in normal deployment workflows.
- [ ] Executed changesets remain immutable; new changes use new changesets.
- [ ] `id`/`author`/logical path identifiers remain stable; file moves include an appropriate `logicalFilePath` plan.
- [ ] Checksums are treated as changeset content checks, not security signatures or schema backups.
- [ ] On checksum mismatch, root cause is determined before choosing `validCheckSum` or `clear-checksums`.
- [ ] `validCheckSum` accepts only specific justified, reviewed values; never broadly disabled with `ANY`.
- [ ] `clear-checksums` runs only when whole-database checksum impact is understood and tested on a representative copy.
- [ ] `changelog-sync`/`mark-next-changeset-ran` are used only for baselining or recording externally applied changes backed by schema/data reconciliation.
- [ ] Locks are released via Liquibase mechanisms only after confirming no active process remains.
- [ ] Each environment is audited independently; history is never copied from staging to production.
- [ ] Pipelines enforce `validate`, `status`, SQL previews, reviews, least privilege, and post-verification.
- [ ] Backups/audit logs and an incident response procedure exist for unintended metadata edits.
- [ ] Spring Boot application and pipeline agree on migration ownership.
- [ ] After any repair/baseline action, schema, data, and history are verified on a test database before real deployment.

**Conclusion:** Liquibase history is part of database deployment state and must be protected just like migration code. `DATABASECHANGELOG` records identity, checksums, and changeset status; `DATABASECHANGELOGLOCK` coordinates concurrency. Manually editing these tables can make Liquibase re-run applied changes or skip missing ones. Keep deployed changesets immutable, create new changesets for new changes, diagnose checksums with evidence, and use supported sync/repair commands only with explicit baselining, testing, and approval.
