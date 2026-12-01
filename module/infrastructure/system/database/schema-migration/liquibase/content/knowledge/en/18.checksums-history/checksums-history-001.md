# Distinguishing Changelog File Changes from New Changesets

In the **Checksums and History** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, it is important not only to know how Liquibase reads a changelog file, but also to distinguish two very different events:

1. **A changelog file in Git changes**: one or more lines in the file are added, deleted, moved, or modified.
2. **A new changeset appears for the target database**: Liquibase sees a changeset identifier that has not been recorded in the history of that specific database.

These two events are not equivalent. Appending a changeset to the end of a file is usually normal migration development; editing the content of an already-executed changeset can lead to a checksum error; changing a file path can cause Liquibase to treat an old change as a new changeset even if the SQL statement has not changed.

This lesson grounds that distinction in schema and data management using **changelog**, **changeset**, **precondition**, **checksum**, and **DATABASECHANGELOG**. The goal is verifiable deployment, preserving history, preparing rollback, and keeping the same artifact usable across development, staging, and production via Spring Boot or CI/CD.

## 1. Five Concepts That Must Be Kept Separate

| Concept | Meaning | Example |
|---|---|---|
| Changelog file | File describing a list of changesets, which may include child changelogs | db/changelog/changes/customer.yaml |
| Changeset | Unit of change managed by Liquibase by identifier | Create customer table, add phone column |
| Changeset identifier | The triplet ID + AUTHOR + FILENAME (or corresponding logical path) | (20261119-001, team-db, changes/customer.yaml) |
| Checksum | Content verification digest of a changeset according to Liquibase's algorithm/rules | MD5SUM value stored in DATABASECHANGELOG |
| Database history | Changesets Liquibase has recorded in the target database itself | DATABASECHANGELOG table |

A single file can contain multiple changesets, and a root changelog can include multiple files. When you add a new changeset to the end of a file, **the content of the entire file has changed**, but the content of the earlier changesets can remain unchanged.

Conversely, when you edit a SQL line inside an already-deployed changeset, **there is no new changeset by identifier**, but the content of the old changeset has changed. That is the case that risks a checksum mismatch.

Understanding this from the start prevents applying wrong fixes such as deleting the history table, calling clear-checksums unconditionally, or changing an ID to "bypass the error".

## 2. An Initial Source Example: Two Changesets in One File

Suppose a YAML changelog contains:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
      rollback:
        - dropTable:
            tableName: customer

  - changeSet:
      id: "20261119-002-add-customer-phone"
      author: "team-db"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: phone
~~~

When running update for the first time on a test database, Liquibase may record two history rows:

~~~text
ID                                AUTHOR     FILENAME
20261119-001-create-customer      team-db    db/changelog/customer.yaml
20261119-002-add-customer-phone   team-db    db/changelog/customer.yaml
~~~

The FILENAME above is only an example; the actual value depends on the changelog path resolved by Liquibase or the logicalFilePath configuration. When inspecting production, you must use the **actual FILENAME value** in DATABASECHANGELOG rather than inferring it from the path displayed on a personal machine.

After the two changesets execute successfully, they normally do not run again on subsequent updates. Liquibase uses the identifier and history to know they have already been recorded.

## 3. Scenario A: Adding a New Changeset to an Existing File

Suppose you need to add the `registered_at` column. Instead of editing 001 or 002, you **append** a changeset:

~~~yaml
  - changeSet:
      id: "20261120-001-add-customer-registered-at"
      author: "team-db"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: registered_at
                  type: TIMESTAMP
      rollback:
        - dropColumn:
            tableName: customer
            columnName: registered_at
~~~

This YAML snippet is an additional element in the `databaseChangeLog` list of the example file in section 2, not a standalone changelog.

### What happens?

- Git sees that `customer.yaml` has been modified.
- The content of changesets 001 and 002 remains intact.
- Liquibase still recognizes 001 and 002 by their existing identifier triplet.
- For normal changesets without a re-run mechanism, Liquibase skips 001 and 002 because they are already recorded.
- Changeset 20261120-001 has an identifier that does not yet appear in the target database's DATABASECHANGELOG, so it is evaluated for execution if eligible.

**Key takeaway:** **modifying a changelog file does not mean the checksum of every changeset in the file changes**. Liquibase does not simply compute one hash for the entire YAML file and treat all previously run changesets as different; checksums are managed at the changeset level according to the rules of the Liquibase version.

You do not need to create a new changelog file for every change. A team can append changesets to an existing file if the structure and conventions allow it. Conversely, splitting into separate files can also help management and review, but the underlying history mechanism still relies on changeset identifiers.

## 4. Scenario B: Modifying the Content of an Already-Run Changeset

Suppose changeset 002 has already run with column `phone VARCHAR(30)`. Later someone edits that very changeset:

~~~yaml
# Excerpt of OLD changeset 002
- column:
    name: phone
    type: VARCHAR(30)
~~~

into:

~~~yaml
# Excerpt of MODIFIED changeset 002
- column:
    name: phone
    type: VARCHAR(60)
~~~

Both versions have the same ID, AUTHOR, and FILENAME. Liquibase sees the **same already-recorded changeset**, but the change content may cause the recomputed checksum to differ from the stored checksum.

Common consequences for normal changesets:

1. Liquibase detects that the source content no longer matches the recorded history.
2. Validation may report a checksum error when running validate/update.
3. Liquibase **does not automatically infer** that the existing column length needs to be altered from 30 to 60.
4. Depending on the validation stage and deployment rules, the update is blocked or requires deliberate handling.

The proper fix for an already-released migration is to **restore changeset 002 to its old version**, then create a new changeset:

~~~yaml
  - changeSet:
      id: "20261120-002-widen-customer-phone"
      author: "team-db"
      changes:
        - modifyDataType:
            tableName: customer
            columnName: phone
            newDataType: VARCHAR(60)
      rollback:
        - modifyDataType:
            tableName: customer
            columnName: phone
            newDataType: VARCHAR(30)
~~~

Rolling back by narrowing VARCHAR(60) to VARCHAR(30) **can fail or cause data loss** if values longer than 30 characters exist. You must check the data, type conversion behavior, and DBMS rules before accepting a rollback like this example.

**Do not edit historical changesets to represent the current state.** History must accurately preserve the exact operation that was approved and executed; schema evolution is expressed through subsequent changesets.

## 5. Core Rule: Identifiers and Checksums Answer Two Different Questions

Liquibase can be understood through two questions:

**Question 1: Which changeset is this?**

~~~text
ID + AUTHOR + FILENAME
~~~

If the triplet does not match an already-recorded history row, Liquibase generally treats it as an unrecorded changeset, after considering filters and other handling mechanisms.

**Question 2: Does the content of the recorded changeset still match history?**

~~~text
Checksum computed per Liquibase rules
        compared against
MD5SUM stored in DATABASECHANGELOG
~~~

If the identifier is the same but content within checksum scope has changed, a checksum error or an intentional re-run mechanism such as runOnChange may be triggered.

Therefore, four combinations can occur:

| Identifier vs. history | Content vs. history | Meaning |
|---|---|---|
| Not recorded | New content | Candidate new changeset, will be evaluated for execution |
| Recorded | No significant change for checksum | Normal changeset is skipped on the next update |
| Recorded | Different checksum | Requires investigation; may cause validation error or re-run per configuration |
| Identifier changed | Old SQL nearly unchanged | Risks being treated as a new changeset and re-executing the old operation |

The two questions must be answered separately. Do not use "the SQL is still the same" to conclude that changing the id or file path is definitely safe; do not use "the file has new lines added" to conclude that old checksums will definitely fail.

## 6. Common Types of File Edits

| Action on changelog in Git | Typical impact | How to evaluate |
|---|---|---|
| Add a new changeset, keep already-run changesets unchanged | Adds one unrecorded identifier | Normal development practice; review the new change |
| Edit SQL/change of an already-run changeset | May change checksum | Restore old source and create a new corrective changeset |
| Change id of an already-run changeset | Changes identifier | Risks re-execution; do not change arbitrarily |
| Change author of an already-run changeset | Changes identifier | Do not retroactively standardize author without a plan |
| Move/rename a deployed file | May change FILENAME | Check logicalFilePath and history |
| Change comments/whitespace/formatting | Does not necessarily change checksum | Check format/version rules; do not assume absolutely |
| Add or edit rollback of an old changeset | May not affect checksum under common rules | Still a behavior change and needs separate review |
| Edit precondition, context, or label | May not impact checksum the same way as change content | Can alter deployment decisions; do not treat as harmless |
| Edit contents of a referenced sqlFile | May affect checksum and executed SQL | Check change type, version, and referenced contents |
| Change changelog order/include | May change execution order and scope | Check pending changesets and dependencies |
| Add runOnChange/runAlways | Changes re-run policy | Use only for migrations safe to run repeatedly |

In particular, **checksums are not a mechanism that catches every source change capable of altering behavior**. Depending on format and version, some attributes are excluded from the checksum or normalized during calculation. Therefore, code review must examine both the **changelog diff** and the **operational impact**, rather than merely waiting for a checksum error.

## 7. Checksums Are Tied to Changesets, Not Git Commits

A changeset can contain:

- Change types such as createTable, addColumn, createIndex.
- Inline SQL or SQL referenced from an external file.
- Attributes and content included in Liquibase's checksum calculation per version rules.
- Specific directives for rollback, context, label, precondition, or re-run behavior.

When Liquibase applies a changeset, the corresponding checksum value is written to **MD5SUM** in DATABASECHANGELOG. In some versions, the checksum may have a prefix indicating the algorithm version (for example, a version number followed by a colon). Do not treat that prefix as a changeset id or use it to predict the number of deployments.

**"Changing one byte in a file definitely changes the checksum" is false.** Liquibase may normalize certain representations; comments, whitespace, blank lines, or control attributes can be handled differently depending on format and version. For inline SQL or sqlFile, verify the exact way your project's version parses content and calculates checksums.

On the other hand, a checksum also does not prove that the actual database remains accurate after deployment. If a DBA runs ALTER TABLE outside Liquibase, the checksum stored in DATABASECHANGELOG does not update automatically. To detect schema drift, you must inspect metadata or use snapshot/diff and data checks.

### A Different Checksum Does Not Mean SQL Re-ran

A checksum error usually means "the current source definition does not match the recorded history". It **does not mean** Liquibase re-applied the modified SQL. For normal changesets, the primary goal of validation is to prevent silently rewriting history.

### Re-running Also Does Not Mean Adding a New Identifier

For changesets configured with runOnChange or runAlways, Liquibase can re-execute a changeset with the **same identifier**. In that case EXECTYPE and MD5SUM may be updated according to Liquibase's history rules; you should not assume a new ID is created just because the changeset re-ran.

## 8. Executed Content vs. Pending Content: Different Editing Rules

A changeset existing in Git has not necessarily run on every database. Suppose:

~~~text
                     001      002      003
development          done     done     done
staging              done     done     pending
production           done     pending  pending
~~~

If you edit changeset 003:

- Development has already recorded 003; editing may cause a checksum error there.
- Staging and production have not yet run 003; the new content may run for the first time in those environments.
- As a result, environments no longer share the same execution history for ID 003.

Therefore, the safety rule follows the **entire release lifecycle**, not just the database you are currently working on:

> **Once a changeset has run in any shared environment or is already included in a release artifact that may be deployed, treat it as immutable.**

If a changeset was only just created on a personal branch, has not been deployed to any shared database, and has not been released, it can be edited before merging according to team workflow. However, you must distinguish "not deployed on my machine" from "not deployed anywhere".

Even when editing a pending changeset technically causes no checksum mismatch on databases that have not run it yet, editing it after review/approval can make the actual artifact differ from the tested version. CI/CD should control changes by commit, tag, or artifact digest.

## 9. Filename and logicalFilePath: Same SQL Can Still Become a New Changeset

Suppose Liquibase has recorded:

~~~text
ID       = 20261119-001-create-customer
AUTHOR   = team-db
FILENAME = db/changelog/2026/customer.yaml
~~~

You move the same changeset content to:

~~~text
db/changelog/changes/customer.yaml
~~~

If the FILENAME that Liquibase uses for identification also changes, the triplet no longer matches history. Then a CREATE TABLE operation that already ran may be seen as a new changeset and attempted again, leading to a table-already-exists error.

This is **not necessarily a checksum error**: it can be an **identifier mismatch**. Liquibase is comparing against a different key and therefore no longer finds the corresponding history row.

Liquibase provides the **logicalFilePath** mechanism to preserve a logical name for history when reorganizing physical paths. However, syntax, inheritance scope with include/includeAll, and level of support can depend on the Liquibase version. You should check the documentation for the running version, set the logical path to **match the stored FILENAME value**, and run validate/status/update-sql on a test database with existing history before deploying.

Do not arbitrarily update the FILENAME column directly in DATABASECHANGELOG as a folder cleanup step. If existing history must be migrated, it requires a specific plan, backup, reconciliation, and approval.

## 10. Root Changelog, Include, and Multi-File Organization

Example root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/order.yaml
      relativeToChangelogFile: true
~~~

You can:

- Add a new changeset to customer.yaml.
- Add a file `changes/20261120-customer-index.yaml` and include it.
- Add a new child changelog for an independent feature.
- Change include ordering to arrange **unexecuted** migrations, if dependencies genuinely permit.

Points to consider:

1. **Filename and logical path** can be part of the identifier; moving an already-run file is not the same as adding a new file.
2. **Changeset order** is determined by the changelog and includes, not automatically sorted by date-formatted IDs.
3. **A file included multiple times** can cause duplicate identifiers or unexpected behavior, depending on structure and include behavior.
4. **includeAll** typically relies on file sorting; adding or renaming files can alter loading order. Do not use a new filename to insert a migration ahead of already-recorded changes without checking dependencies.
5. A change pending in production may already have run in staging; evaluate per database, not only by Git diff.

If you want to restructure a large batch of already-released changelogs, treat it as a separate metadata migration project—do not mix it with new schema changes and do not do it merely for repository aesthetics.

## 11. Reading DATABASECHANGELOG When Disputing History

Basic query:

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
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Depending on configuration, the DATABASECHANGELOG table may reside in a dedicated schema, so use the appropriate schema or configure the search path properly.

Columns to read together:

| Column | Question it helps answer |
|---|---|
| ID | How did the author identify the changeset? |
| AUTHOR | Which person/team is recorded as the changeset creator? |
| FILENAME | What identifying path did Liquibase store? |
| DATEEXECUTED | What timestamp did Liquibase record? |
| ORDEREXECUTED | Recorded execution order as managed by Liquibase |
| EXECTYPE | Executed, re-run, or marked as ran? |
| MD5SUM | Checksum stored by Liquibase for the recorded changeset |

In investigation scenarios:

- If ID/AUTHOR match but FILENAME differs, consider **file move/rename** or logicalFilePath.
- If the whole triplet matches but there is a checksum error, consider **content modification** or version/rule differences.
- If there is no history row yet the table/column already exists, consider **DDL outside Liquibase, baseline, schema drift, or misidentified changeset**.
- If EXECTYPE=MARK_RAN, do not treat it as proof that the changeset's SQL actually executed.

Do not modify MD5SUM, ID, AUTHOR, or FILENAME with a manual SQL UPDATE just to bypass an error. This table is deployment history and must be managed through formal, verified procedures.

## 12. Distinguishing "File Modified" from "Changes Needing Update" Using Tools

Git diff answers the question **what changed in source**; Liquibase answers the question **which changesets does this database still need to process**.

A typical verification workflow:

~~~bash
# Connection, root changelog, and filters are properly configured.
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Explanation:

- **validate** detects formatting errors, duplicate ID/AUTHOR/FILENAME within the loaded scope, and certain checksum/history mismatches depending on version capabilities.
- **status --verbose** displays pending changesets for the current database and filters.
- **update-sql** generates the expected SQL of the operations that update may apply, for review before modifying the database.

Do not treat validate as proof that the current schema is structurally or data-wise valid; do not treat status as a complete list of every difference between Git and the database; and do not treat update-sql as an absolute guarantee of runtime outcome.

When investigating a specific changeset, you can compare checksums via **calculate-checksum** if your Liquibase version supports the appropriate syntax. Provide the exact path/ID/author as required by the CLI and do not confuse the output with the MD5SUM of another changeset sharing the same ID.

Crucially, **use the same Liquibase version, extensions, changelog revision, parameter configuration, and target database** when comparing. If SQL is generated from one artifact while update runs another artifact, the review result is no longer reliable.

## 13. Notes on Editing Comments, Formatting, Rollback, and Control Attributes

Not every change in a Git diff carries the same level of risk. In some cases, changing comments or whitespace does not affect the checksum; in some SQL formats, re-parsed comments, delimiters, or text can affect the executed content.

Cases requiring caution:

**Editing comments or indentation.** For many changeset types, formatting changes do not alter migration semantics; however, you should not state as an absolute rule that the checksum never changes. Verify with the project's Liquibase version when the file has been released.

**Editing rollback of an old changeset.** Under common checksum rules, rollback is not necessarily hashed the same way as the executed change content. Still, editing rollback changes **reversibility** and must be reviewed and tested on a representative database; do not use an unchanged checksum as a safety certification.

**Editing context, label, or precondition.** These parameters can alter selection scope or the decision to run a changeset. Some attributes may not participate in the checksum the same way as the changeset's SQL, so changing them can produce different behavior without a corresponding MD5SUM error.

**Editing sqlFile path.** If a changeset references SQL in another file, you must check both that file's contents and how Liquibase parses statements, splitStatements, and endDelimiter. Whether the checksum changes also depends on the change type and version.

**Editing logicalFilePath.** This change directly affects historical identification; reconcile FILENAME, not just the checksum.

Key message: **checksums are one safeguard, not the entire review process**. A change that does not trigger a checksum error can still break deployment scope or rollback.

## 14. Intentional Exceptions: runOnChange and runAlways

Normally, an already-recorded changeset does not run again. Two attributes alter this behavior:

### runOnChange

A changeset with **runOnChange: true** is designed so Liquibase re-runs it when its content causes the checksum to change under its rules. A common case is a view or stored procedure definition that can be re-applied.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-050-customer-view"
      author: "team-db"
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_email
            replaceIfExists: true
            selectQuery: |
              SELECT id, email
              FROM customer
~~~

When the SELECT changes, the changeset can re-run to replace the view. Check DBMS support for replaceIfExists and the behavior of createView. Do not enable runOnChange on a non-idempotent seed INSERT or addColumn merely to edit historical changes without creating a new changeset.

### runAlways

With **runAlways: true**, the changeset is executed on every update matching the filters. It suits certain tasks designed to run repeatedly and safely, but risks creating duplicate data or holding locks if misused.

**Neither mechanism means the changelog file "automatically gets a new changeset".** They adjust the re-run policy for **the same identifier**. If you want a schema change to advance one step with independent history, the standard solution is still to create a new changeset.

Do not arbitrarily edit the content of a runAlways changeset and assume everything remains valid: checksum changes on this type of changeset may require additional configuration or appropriate handling per version. Verify against the actual tool and DBMS.

## 15. Special Checksum Mechanisms and Their Limits

When encountering history discrepancies, several tools/options are easily misused:

| Mechanism | Primary meaning | Should not be used to |
|---|---|---|
| validCheckSum | Accept a specific approved checksum for a changeset | Mask unintended edits or skip investigation |
| clear-checksums | Clear stored checksums so Liquibase recomputes them per the corresponding workflow | Force old migrations to re-execute or "fix" schema drift |
| runOnChange | Re-run an eligible changeset when its content changes | Replace all data/DDL adjustment changesets |
| runAlways | Re-run a changeset on every matching update | Patch missing history regardless of idempotency |
| changelog-sync / mark-ran per appropriate mechanism | Record changesets without executing SQL in defined baseline workflows | Hide missing schema objects or incorrect data |
| rollback/forward fix | Controlled undo or creating a forward corrective changeset | Be executed without checking dependencies, data, and code version |

### Why isn't clear-checksums a "re-run everything" button?

Clear-checksums does not turn all old changesets into new changesets. Liquibase can recompute checksums during the next deployment/history read per the version's workflow, while ID/AUTHOR/FILENAME remain recorded identifiers. Calling clear-checksums is not a method to bring a database to the right schema.

If a history record genuinely needs recovery after an incident, you must determine the actual state, the changelog version that ran, the degree of divergence, and the audit plan. Do not manually edit history columns based on the guess that the checksum is the only issue.

### When can validCheckSum be considered?

There can be cases where old history is valid but its representation changed due to a tool upgrade or a controlled refactoring. In that situation, accepting a specific checksum should only be done after:

1. Knowing the exact old checksum and new checksum and which source version each corresponds to.
2. Proving the difference does not corrupt database state.
3. Confirming the affected environments and identifying paths.
4. Having explicit review/approval and a post-verification plan.

This is an exception; **by default, add a new changeset** for any new business/schema change.

## 16. Checksum Versions and Liquibase Upgrades

The MD5SUM value should not be treated as a plain MD5 string independent of Liquibase version. The tool may change normalization or checksum algorithm versions, and has mechanisms to handle historical checksums during upgrades.

A Liquibase upgrade can cause checksums to be represented under a different version or recomputed via official mechanisms. That **does not by itself prove the changelog was maliciously altered**, nor does it allow ignoring every checksum error that appears after an upgrade.

Safe upgrade workflow:

1. Record the old and new Liquibase/extension versions.
2. Back up history or ensure the test database can be restored.
3. Test the same changelog artifact against a copy of a database with old DATABASECHANGELOG history.
4. Run validate/status, inspect MD5SUM values and upgrade messages.
5. Verify the expected SQL contains no unintended historical migrations.
6. Only after all results are explained should you proceed to staging and production.

Do not manually edit the version prefix of MD5SUM. If the tool reports a checksum difference, distinguish **source content difference**, **identifier difference**, and **version checksum rules**.

## 17. Impact of Editing Changelogs on Rollback

Rollback typically relies on recorded changeset history and either the declared rollback block or the change type's automatic rollback support. Consequently, source edits can affect recoverability even when no checksum error occurs.

Example of an already-executed changeset:

~~~yaml
  - changeSet:
      id: "20261119-060-add-customer-region"
      author: "team-db"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region_code
                  type: VARCHAR(10)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: region_code
~~~

If the application has written data to `region_code` after deployment, a DROP COLUMN rollback will delete that data. Having completely valid checksums and history does not automatically make rollback safe.

If someone renames the changelog file or ID before rolling back, Liquibase may no longer map the recorded changeset accurately to the current definition. Therefore, rollback requires the same identifying path configuration and changelog parameter values matching the executed history.

When a new change is needed to fix data or schema, you should generally use a **forward fix** via an additional changeset with its own reversal plan. Do not rely on editing an old changeset to "turn rollback into an update" or "make history look right".

## 18. Spring Boot: Keeping Changelogs Immutable on Application Releases

When integrating Liquibase into Spring Boot:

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

Spring Boot can invoke Liquibase during application startup. If a new artifact includes an additional changeset, Liquibase evaluates that changeset against the target database's history.

Benefit: application code and changelogs travel together in the build. However, there are risks:

- If an already-run changeset is edited, the application may fail to start due to a checksum error.
- If the changelog path or include structure is changed, an already-recorded changeset may be treated as new.
- If multiple instances start simultaneously, DATABASECHANGELOGLOCK coordinates Liquibase, but it does not automatically make old application code compatible with the new schema.
- If a deployment rolls back to an old artifact after the database has run a new changeset, schema/history may be ahead of the application code; changes must be designed to be backward-compatible.
- Running the same build in dev/prod does not mean both databases have the same history state.

For breaking changes, use **expand–migrate–contract**: add new columns/tables first, deploy compatible code, migrate data/traffic, and later drop old structures in a separate changeset. Do not edit an old addColumn changeset into a dropColumn to directly reflect a desired state.

For production, you may decouple the Liquibase execution job from application startup to establish an approval gate, while avoiding two migration mechanisms competing without clear ownership rules.

## 19. CI/CD: How to Properly Identify a Migration Change

A pipeline can analyze the Git diff, but it should not treat "file changed" as automatic proof that all changesets in that file must re-run.

Control steps should include:

1. **Freeze the changelog revision/artifact** being released.
2. **Review the diff**: identify new changesets, modified old changesets, and renamed/moved files.
3. **Check identifiers**: id, author, logical path/filename, and collisions.
4. **Check immutability**: verify whether changesets already recorded in shared environments remain intact.
5. **Run validate** on the intended Liquibase version.
6. **Run status --verbose** with the exact target database, contexts/labels, and parameters.
7. **Review update-sql** to see the actual changes that will be selected on the target database.
8. **Test on a database with representative history** before deploying to staging/production.
9. **Run update via a job with appropriate permissions**, following a rollback/forward-fix plan.
10. **Reconcile DATABASECHANGELOG and actual schema/data** after the update.

Example classification of a pull request:

~~~text
PR #184
  + changeset 20261120-001-add-customer-region
  = changeset 20261119-001-create-customer unchanged
  = changeset 20261119-002-add-customer-phone unchanged

Conclusion:
  - One new change added.
  - No already-run changesets modified.
  - Verify update-sql contains only the expected impact.
~~~

Conversely, if a PR edits VARCHAR(30) to VARCHAR(60) directly inside an already-deployed changeset 002, the pipeline should block it and require creating a new modifyDataType changeset.

### Do Not Compare Only Changeset Counts

Two databases having the same row count in DATABASECHANGELOG do not necessarily have the same schema. They can differ in FILENAME, EXECTYPE, checksum, data, or manual edits. You must reconcile identifiers, history, actual SQL, and schema state when investigating.

## 20. Common Error Scenarios

| Symptom | Cause to investigate | Remediation |
|---|---|---|
| Editing one YAML file leads to suspicion that all migrations changed | Confusing whole-file checksum with per-changeset checksum | Identify the exact edited changeset and inspect history |
| Checksum validation failed | Already-run changeset content was edited or version rules differ | Compare Git revision/MD5SUM, restore old definition, and add a new changeset if needed |
| Table already exists after renaming a file | FILENAME became a new identifier | Reconcile FILENAME and logicalFilePath |
| Already-run changeset reappears in status | Changed id, author, filename, or different filter/state | Check ID/AUTHOR/FILENAME key and DATABASECHANGELOG |
| Comment edited but checksum unchanged | Comments/formatting excluded from checksum per current rules | Do not assume this is a bug; still review source changes |
| Precondition/context edited with no MD5SUM error | Control attributes are not necessarily hashed like change content | Check execution scope and onFail policy |
| Added new changeset but status does not list it | Child changelog not included, filters exclude it, or wrong database | Check includes, contexts/labels, JDBC URL, and history |
| Ran update and no new SQL appeared | Changeset already recorded or not selected | Check status, EXECTYPE, runOnChange/runAlways |
| Changeset marked MARK_RAN but object is missing | Precondition skipped execution | Inspect actual schema rather than relying solely on history |
| Checksum error after Liquibase upgrade | Checksum algorithm/format or source version changed | Test on a database with history, verify migration and version |
| validCheckSum makes pipeline green while schema is wrong | Accepting checksum without verifying state | Stop, inspect schema drift, and plan a forward fix |
| Rollback cannot find old changeset | Identifier or changelog path changed | Restore history mapping with the executed changelog |
| Same changeset ran in staging but not production | Each database maintains its own history | Promote the same artifact; do not edit already-run source |
| Old SQL re-executed despite unchanged content | Identifier changed or re-run attribute used | Check ID/AUTHOR/FILENAME, runAlways/runOnChange |

When troubleshooting an incident, classify it into three groups first: **identifier changed**, **content checksum differs**, or **database state/schema differs**. Externally similar error messages can stem from different causes and require different fixes.

## 21. Verifiable Practice on Two Databases

**Context:** There are two test databases A and B with identical initial schemas. The same `customer.yaml` changelog contains changesets 001 and 002. The goal is to observe the difference between adding a changeset, editing a changeset, and changing a changelog path.

### Part A — Recording Initial History

1. Configure Liquibase for database A and run validate, status --verbose.
2. Run update-sql, confirming the SQL creates the table and adds the column.
3. Run update on A.
4. Query DATABASECHANGELOG, recording ID/AUTHOR/FILENAME/MD5SUM for 001 and 002.
5. Repeat with B, or leave B without 002 executed to simulate an environment at a different progress stage.

### Part B — Adding a New Changeset

1. Keep the content of 001 and 002 unchanged; append changeset 003 creating the `registered_at` column.
2. Reuse the exact same changelog filename/logicalFilePath.
3. Run validate and status on A, verifying **003 is a new changeset**.
4. Run update-sql; confirm there is no SQL recreating the table or re-adding `phone`.
5. Run update and re-read DATABASECHANGELOG; 001/002 are still recognized as before.

### Part C — Editing an Old Changeset to Observe Checksums

1. **Only on a recoverable test database**, change VARCHAR(30) in 002 to VARCHAR(60).
2. Run validate or update in the learning environment to observe the checksum verification behavior of the active version.
3. Record the error message and compare identifiers: ID/AUTHOR/FILENAME **did not change**.
4. Revert 002 to the deployed source.
5. Create changeset 004 modifyDataType instead of editing 002.

### Part D — Renaming/Moving a Changelog

1. On a separate copy of database A, change the file path of `customer.yaml` while keeping the content of 001/002 unchanged.
2. Run status and inspect FILENAME; **do not run update** if Liquibase treats old changesets as new.
3. Research `logicalFilePath` appropriate for the Liquibase version in use; verify that the logical name matches history.
4. Restore the old identification or verify the correct `logicalFilePath` configuration before finishing.

### Self-Check Questions

- If you append changeset 003 to a file that already has 001 and 002, must the checksums of 001/002 change? **No.** If the content of the old changesets is preserved, adding 003 normally does not change their checksums.
- If you edit the SQL inside an already-run changeset 002 while keeping id, author, and filename, does Liquibase treat it as 003? **No.** That is the same identifier with different content, which can trigger a checksum error.
- If you rename the file of 002 while keeping the SQL, why might it re-run? **Because FILENAME can be part of the identifier that changed.**
- If you add runOnChange, is that a new changeset? **No.** That is a re-run policy for an existing identifier.
- If production has not yet run 002, should you edit 002 just because production has no history for it? **No**, if shared staging or development has already run 002.
- Does validCheckSum alter column VARCHAR(30) to VARCHAR(60)? **No.** It deals with accepting a checksum, not applying schema conversion DDL.
- Why do we need to read both Git diff and DATABASECHANGELOG? **Because Git shows source changes, whereas DATABASECHANGELOG shows which changesets Liquibase has recorded on each database.**

## 22. Review Checklist for Changelog Changes and History

- [ ] Distinguished changelog file changes from new changesets.
- [ ] Checked the ID/AUTHOR/FILENAME triplet of already-executed changesets.
- [ ] Did not edit the content of deployed changesets; new schema changes use new changesets.
- [ ] Checked renamed/moved files and their impact on logicalFilePath.
- [ ] Verified include/includeAll ordering and dependencies between changesets.
- [ ] Categorized comments, rollback, context, label, precondition, and SQL changes when reviewing diffs.
- [ ] Did not assume checksums catch every source change, nor assume changing any character always changes the checksum.
- [ ] Reconciled MD5SUM/EXECTYPE with the target database's history.
- [ ] Considered all environments that may have run the changeset, not just the dev machine.
- [ ] Did not use clear-checksums or validCheckSum as shortcuts to hide drift.
- [ ] Used runOnChange/runAlways only for changes intentionally designed to be re-runnable.
- [ ] Ran validate, status --verbose, and reviewed update-sql with the exact version and configuration.
- [ ] Verified no old changesets unexpectedly appear in the pending list.
- [ ] Checked rollback/forward fix for new or re-runnable changesets.
- [ ] Kept artifacts/changelogs identical across release environments.
- [ ] Verified DATABASECHANGELOG and actual schema/data after update.
- [ ] Saved execution logs and evidence without committing credentials or secrets to the repository.

**Conclusion:** modifying a changelog file is a **source code** event, whereas a new changeset is an event determined by **Liquibase identifiers against database history**. Checksums protect the content of recorded changesets rather than merely checking whether a file changed. Keeping released changesets immutable, adding new changesets for schema/data evolution, controlling FILENAME, and verifying DATABASECHANGELOG are the foundation for safe, rollback-ready, reproducible Liquibase migrations via Spring Boot or CI/CD.
