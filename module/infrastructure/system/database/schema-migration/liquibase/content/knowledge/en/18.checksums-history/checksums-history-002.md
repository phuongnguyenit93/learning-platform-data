# Causes of Checksum Mismatches and How to Investigate Them in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Checksums and History** chapter, an essential operational skill is determining **why Liquibase reports a checksum mismatch** and choosing a way to restore consistency without corrupting data or hiding history.

A checksum mismatch typically occurs when the changeset definition Liquibase reads **differs from the definition recorded in a previous deployment**. Such an error is a **signal to investigate**, not an instruction to clear checksums for the next run. You must compare source code, the deployed version, the history table, and database state before deciding how to fix it.

## 1. From Changeset to Checksum: The Foundational Model

A **changeset** is the unit of migration in a changelog. Liquibase uses the combination of **id + author + changelog path** to identify a changeset in history. The path can be adjusted at the identifier level using **logicalFilePath** under the appropriate configuration.

Example YAML changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create-table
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

Upon successful execution, Liquibase records changeset metadata into **DATABASECHANGELOG**, including the **MD5SUM** field. On subsequent runs, Liquibase can recompute the checksum from the parsed changeset content and compare it with the previously stored value.

Conceptual flow:

~~~text
Current changelog
     |
     v
Parse and identify changeset
     |
     +--> id + author + filename ----------+
     |                                     |
     v                                     v
Compute checksum per                  Look up history in
Liquibase rules                       DATABASECHANGELOG
     |                                     |
     +-----------------+-------------------+
                       |
                       v
                Compare results
                       |
             +---------+----------+
             |                    |
         Consistent           Inconsistent
             |                    |
             v                    v
       Continue per           Validation error
       execution rules        or exception mechanism
~~~

**A checksum is not a byte-for-byte hash of the entire changelog file.** Liquibase computes the checksum from how it represents the relevant contents of a changeset; changes to comments, formatting, metadata, or attributes may be handled differently depending on the change type, file format, and Liquibase version. Some changes do not affect the checksum yet still alter how a changeset is selected or executed.

Therefore, the practical rule is to **preserve the semantics and definition of deployed changesets**, not merely the parts included in the checksum.

### 1.1. Changeset Identification vs. Checksum Verification

There are two separate questions:

1. **Is Liquibase recognizing the right historical changeset?** This depends on id, author, and filename/logicalFilePath.
2. **Is that changeset's definition still consistent?** This involves the stored checksum and current checksum.

If you move a changelog from one path to another without preserving its logical identifier, Liquibase may treat the changeset as **a new history entry**. In that case, the symptom may be a changeset appearing pending and attempting to run again, **not necessarily** a checksum mismatch.

If id, author, and path still match but the change content was modified after deployment, the more common outcome is a **checksum mismatch**.

### 1.2. MD5SUM Does Not Prove Actual Data Is Correct

A DBA might add or drop a column via direct SQL without editing the changelog. In that case the changeset definition remains unchanged, so the checksum can still match while the actual schema has diverged (**schema drift**).

Conversely, an edited changelog file causes a checksum mismatch while the database has received no new changes yet. Both situations require different investigations.

| Phenomenon | Changelog definition | Liquibase history | Actual database |
|---|---|---|---|
| Checksum mismatch | Difference within checksum scope | Record exists with old checksum | May still retain old schema |
| Changed id/author/path | New identifier | Old record does not match new identifier | Object may already exist |
| Schema drift | Not necessarily changed | History may still appear consistent | Modified outside Liquibase |
| Changeset MARK_RAN | Changeset definition exists | Recorded as handled without running its SQL | Must inspect separately |
| Partially failed migration | Definition may be unchanged | May not have finished recording | May already contain partial DDL/DML |

**Do not treat MD5SUM as a security integrity proof for the database.** It is a change-consistency mechanism inside Liquibase, not a replacement for permission auditing, snapshots, catalog checks, or data verification.

## 2. Signs of a Checksum Mismatch Error

When running validate or update, Liquibase may report a validation error related to an already-run changeset. The message varies by version and changelog format, and typically means something like:

~~~text
Validation Failed:
  1 changeset has changed since it was run
  db/changelog/orders.yaml::orders-001-create-table::database-team
  was: <stored-checksum> but is now: <current-checksum>
~~~

This is an **illustrative message example**, not a fixed format and it does not contain real checksums. You must capture actual values from the real command output or logs.

Information to record:

- **id** and **author** of the changeset.
- **FILENAME/logicalFilePath** that Liquibase uses as the identifier.
- Stored checksum and currently computed checksum if provided in logs.
- Which command detected the error, exit code, and timestamp.
- Database, metadata schema, and Liquibase version in use.
- Commit/artifact containing the changelog and the runner/framework that invoked Liquibase.
- Related schema and data state on the target database.

### 2.1. Checksums Can Carry a Version Prefix

Depending on the Liquibase version, MD5SUM may have a **prefix indicating the checksum mechanism version**, followed by the hash value. This distinguishes checksum formats across Liquibase generations.

Do not assume that any two checksums with different prefixes mean a developer edited the SQL. When upgrading Liquibase, check the release notes/documentation for the relevant version and the supported checksum upgrade behavior.

At the same time, do not treat a prefix difference as sufficient reason to run clear-checksums: you must still verify the changeset, the schema, and the upgrade procedure.

## 3. Common Cause: Editing an Already-Run Changeset

This is the most typical cause in projects managing changelogs with Git.

Suppose a release already ran changeset A:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create-table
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

Later, a developer directly edits the `status` type line to VARCHAR(40) while keeping id/author/file path unchanged. For changes included in the checksum, the next validate may report a mismatch between the recorded old definition and the new definition.

If a fresh database runs the modified changelog, the `status` column may be created as VARCHAR(40). A database that already ran the old version still has VARCHAR(20), or fails validation. The two environments no longer share a clear migration path.

**Standard remediation:**

1. Restore definition A to match what was actually deployed.
2. Create changeset B to alter `status` from VARCHAR(20) to VARCHAR(40).
3. Run validate, status, and update-sql on a database that already has history for A.
4. Also test on a fresh database to ensure A followed by B produces the desired result.
5. Deploy B according to process and verify postconditions.

Example changelog after the proper fix:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-001-create-table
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

**Note:** the `modifyDataType` change type, SQL generation, and rollback capability depend on the DBMS. This example only illustrates the strategy of adding a new changeset; you must inspect the actual SQL, locks, and data impact on the target DBMS.

### 3.1. Why Not Directly Edit MD5SUM to Match?

If you edit MD5SUM in DATABASECHANGELOG so Liquibase ignores the error, the new change in the changelog **is not automatically executed** on databases that already ran A. That creates the illusion of consistent history while the schema still holds a VARCHAR(20) column.

Furthermore, manually editing the history table destroys the audit trail and can affect subsequent runs. Never treat directly updating MD5SUM as a normal troubleshooting procedure.

### 3.2. Immutability Starts at the First Shared Environment

Production is not the only place where changesets must remain immutable. If A has already run on shared dev, staging, a customer deployment, or a release artifact, editing A can put databases that already ran A into divergent states.

A changeset that has not yet run in production does not mean it is safe to rewrite without considering other environments and teams that have already used it.

## 4. Cause: External SQL Changed After Deployment

Sometimes a changeset is declared using **sqlFile** in YAML/XML while the DDL/DML content lives in a separate SQL file. For example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-003-create-view
      author: database-team
      changes:
        - sqlFile:
            path: sql/orders_view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
~~~

If `sql/orders_view.sql` is edited after the changeset has run, the content Liquibase uses to compute the checksum can change even though the YAML file did not change.

Possibilities to check:

- A commit modified the SQL inside the file referenced by sqlFile.
- A script was generated or copied from another source and the artifact contents differ from Git.
- The **relativeToChangelogFile** path resolves to a different file than expected.
- Templates, placeholders, or packaging steps produced different SQL across environments.
- Changing encoding, line endings, or file-processing tools altered the parsed content in a significant way.
- A multi-statement script had its delimiter or statement-splitting settings modified.

Do not assume every line-ending or comment edit produces a different checksum; normalization depends on the parser and version. The surest approach is to compare **the deployed file contents with the current file**, while verifying how Liquibase actually reads the file at runtime.

### 4.1. Files Packaged in the Application Can Also Differ from Source

In Spring Boot, changelogs may reside on the classpath inside a JAR. A Liquibase CLI job may read changelogs from the filesystem. Even if both paths look similar, they can point to **two different artifact builds**.

When an environment reports a mismatch, check the JAR, container image, commit, resource path, artifact checksum, and active `change-log` configuration. Do not just compare current files on the `main` branch and conclude the deployed version matches them.

## 5. Cause: Format Conversion, Refactoring, or Moving Changelogs

A team may convert YAML to XML, split one changeset into two, merge multiple files, or move changelogs into a new directory to "clean up the project".

Distinguish carefully:

| Action | Typical risk | Possible symptom |
|---|---|---|
| Change id | Changes identifier | Liquibase treats it as an unrun changeset |
| Change author | Changes identifier | Old changeset no longer matches history |
| Move file without preserving logicalFilePath | Changes path identifier | Changeset appears pending / re-runs |
| Convert YAML to XML with structural differences included in checksum | Definition represented differently by parser | May trigger mismatch |
| Split/merge already-run changesets | Changes history boundaries | Hard to match, risks re-execution |
| Edit sqlFile contents during refactoring | Historical SQL modified | Potential checksum mismatch |
| Change formatting only without affecting checksummed content | Does not necessarily trigger mismatch | Still must verify execution semantics |

**logicalFilePath** can help stabilize file identification during restructuring, but it is not a tool that automatically fixes changed ids, authors, or SQL contents. Plan refactoring separately and verify against a database with historical records before rolling out broadly.

### 5.1. Why Is the Path Part of the Problem?

A changeset is identified by **id/author/file path**. When the path changes, the first question is not "which MD5SUM is right?" but "is Liquibase still matching the right history record, or is it seeing a new changeset?".

If changesets appear pending after moving files, do not run update just to test. DDL could attempt to recreate existing tables or constraints. Restore the logical identifier or execute a verified transition procedure.

## 6. Cause: Parameterization and Runtime Configuration Differences

Liquibase can use changelog properties to substitute values inside changelogs. If the same changeset is executed with **different parameter values**, the content Liquibase processes, the generated SQL, and sometimes the checksum can differ depending on change type, property placement, and version.

For example: a changeset creates a table with `schemaName` supplied by application configuration. Staging uses schema `commerce_stage`, while production uses `commerce`. If the changeset's checksum/definition is affected by the substituted value, the two environments may show differences that must be accounted for. Even when the checksum does not change, **deployment behavior still differs** and must be intentionally designed.

Check and compare:

- Whether properties are declared inside the changelog or passed from CLI/CI/Spring Boot.
- Values per environment, avoiding printing secrets in logs.
- Include order and property scope.
- Changelog path, contexts/labels, and dbms selection.
- Liquibase version and how the parser resolves properties.
- Previewed SQL and actual created schema.

**Do not use changing a property value as a substitute for a migration.** If a changeset created a column with initial default PENDING and a new requirement asks for NEW, create a new changeset to alter the default on deployed databases. Changing a property in a historical changeset will not automatically update older databases.

### 6.1. Spring Boot Configuration Must Be Checked from Effective Values

An application may have `application.yml`, environment-specific profiles, environment variables, and external configuration. Reading just one file may not show the effective values Spring Boot passes to Liquibase at runtime.

When investigating a mismatch between CLI and Spring Boot, verify:

1. The root changelog from **spring.liquibase.change-log**.
2. Parameters from **spring.liquibase.parameters** if used.
3. Active profiles, datasource, and metadata schema.
4. Contexts/labels and Liquibase configuration in each runtime.
5. The Liquibase version packaged inside the application.
6. The deployed commit/JAR/container image.

Do not paste secrets or connection strings containing passwords into investigation tickets.

## 7. Cause: Liquibase Upgrades or Processor Changes

Checksums are generated by Liquibase's internal logic. Upgrading the Liquibase version, changing extensions, JDBC integrations, or changelog parsing can produce differences in some cases. Liquibase also supports mechanisms for upgrading checksum formats.

Avoid jumping to conclusions such as:

- "A different checksum definitely means the SQL was edited."
- "We just upgraded Liquibase, so any checksum difference is harmless."

Both conclusions lack evidence. You must verify:

1. Liquibase version before and after.
2. Whether new features, extensions, or parsers affect the changeset type under inspection.
3. Corresponding release notes/checksum upgrade documentation.
4. Changelog source in old and new artifacts.
5. Database and actual MD5SUM records.
6. Test results on a staging database with matching history.

If the difference is proven to be solely an algorithm or calculation change handled by Liquibase's official upgrade workflow, follow the supported procedure. Do not manually replace all MD5SUM values or delete history.

### 7.1. Do Not Compare Hashes Without Comparable Conditions

Two checksum outputs from two versions, two parsers, two property sets, or two paths may not be explainable merely by comparing hash strings.

To conclude that a changeset was genuinely modified, **place both definitions in the same context**: same source changelog version, same referenced resources, same parser/Liquibase version where possible, and same relevant features.

## 8. Changes That Do Not Necessarily Alter the Checksum

Another cause of misdiagnosis is assuming every file edit triggers a mismatch. Remember that Liquibase does not simply hash the raw bytes of the entire YAML/XML file.

Depending on change type, format, and version, the following changes **may not alter the checksum**:

- Comments that are not included in the change content.
- Whitespace or line breaks that do not alter the parser-normalized representation.
- Certain metadata such as contexts, labels, or preconditions under the current checksum mechanism.
- Declaration order that does not change the normalized representation.

However, do not turn the list above into an absolute rule. For example, in raw SQL, whitespace or comments may affect the content used by the parser/checksum mechanism differently from structured change types.

**Key point:** a change that does not change the checksum **does not mean it is safe to deploy**. Changing a context or precondition can cause an environment to select or skip a changeset differently than before, even while the checksum still matches. Code review must inspect behavior, not only validate results.

## 9. Safe-Order Investigation Workflow for Checksum Mismatches

Investigate following an **observe first, change later** principle. The goal is to pinpoint the cause without destroying evidence.

### Step 1: Halt Deployment and Preserve Evidence

When validate or update reports a checksum mismatch:

- Stop the rollout and subsequent migration jobs for the affected database.
- Do not repeatedly retry with different flags.
- Do not run clear-checksums or edit MD5SUM to "get past the error".
- Do not delete or modify DATABASECHANGELOG.
- Record the exit code, error message, changeset id/author/file path, and timestamp.
- Save the deployed artifact/changelog along with appropriately redacted logs.
- Confirm no other migration process is still running before taking any corrective action.

Stopping early preserves facts about the current state and prevents additional changesets from executing while the team is still diagnosing the root cause.

### Step 2: Identify the Exact Database and Metadata Table

Verify URL, host, database, catalog, business schema, and the schema containing Liquibase metadata. In multi-schema systems, **DATABASECHANGELOG** may reside in a different schema from the business tables.

Example read-only query (replace the metadata schema name according to your real configuration):

~~~sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM,
       DEPLOYMENT_ID
FROM platform_meta.DATABASECHANGELOG
WHERE ID = 'orders-001-create-table'
  AND AUTHOR = 'database-team';
~~~

Do not filter only by ID/author and forget **FILENAME** when a database uses multiple changelogs. Compare the path in the record against the path Liquibase currently resolves.

Common columns:

| Column | How to use during investigation |
|---|---|
| ID | Changeset identifier |
| AUTHOR | Declared creator/team |
| FILENAME | Changelog path used for identification |
| MD5SUM | Checksum recorded at the corresponding execution/processing |
| DATEEXECUTED | Timestamp recorded |
| ORDEREXECUTED | Order in which the changeset was recorded |
| EXECTYPE | Status such as EXECUTED, RERAN, MARK_RAN |
| DEPLOYMENT_ID | Helps correlate changesets from the same run, if present |

Adjust case/quoting of table names and read permissions for your specific DBMS. Do not modify values in the table while investigating.

### Step 3: Locate the Changelog Version That Actually Ran

Use commits, tags, artifacts, or deployment logs to find the **actual content** Liquibase read when the changeset ran.

Compare the following:

- Changeset definition in the released commit.
- Changeset definition in the current commit.
- SQL/resource files included via sqlFile, include, or includeAll.
- Runtime properties and configuration at both points in time.
- Relevant Liquibase version and extensions/plugins.

Do not rely solely on the `main` branch. A running container or JAR in production may hold an artifact from a different commit than the source code the team just checked out.

### Step 4: Classify the Cause

A helpful classification flow:

~~~text
Checksum error on an already-recorded changeset?
                      |
                      v
Does id/author/file path match history?
           |                     |
          NO                    YES
           |                     |
           v                     v
Investigate identity /      Compare definition and
logicalFilePath             resources across both versions
                                 |
                       +---------+----------+
                       |                    |
                 Content edited       No edit found
                       |                    |
                       v                    v
                 Restore old change   Compare Liquibase version,
                 + add new change     parser, properties,
                 if needed            artifact, and checksum
~~~

Choose a remediation only after classifying the cause. If the path changed, fix identification. If old DDL was edited, restore the DDL and add a new changeset. If the checksum algorithm changed, verify using the proper version upgrade procedure.

### Step 5: Reconcile Actual Schema and Data

A checksum mismatch is a definition-consistency issue; it does not tell you how much of the intended migration the database actually ran.

PostgreSQL example:

~~~sql
SELECT column_name,
       data_type,
       character_maximum_length,
       is_nullable
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

If the changeset was supposed to create an index:

~~~sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'app'
  AND tablename = 'orders'
ORDER BY indexname;
~~~

If it was a data backfill, query business postconditions, rows missing values, or rows violating constraints.

Reconcile:

1. The definition that originally ran.
2. DATABASECHANGELOG history.
3. Actual schema/data.
4. The current definition.
5. The state required by the new application.

Never assume all these layers match.

### Step 6: Choose a Verifiable Recovery Plan

The preferred plan for one-time changes is:

1. Restore the deployed changeset content.
2. Add a new changeset for the actual new requirement.
3. Create an upgrade test starting from a database with existing history.
4. Run validate, status --verbose, and update-sql with the exact configuration that will be used for update.
5. Review the SQL and postconditions.
6. Execute the migration in an equivalent test environment.
7. Apply to production through an approved process.
8. Verify DATABASECHANGELOG, schema, and application after deployment.

For other causes such as path refactoring or parser upgrades, specialized engineering procedures may be required. Record the decision, scope, evidence, and remaining risks.

## 10. Command Toolkit for Investigation

Assuming the CLI is configured with the right URL, credentials, changelog, and environment filters, common commands include:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase history
~~~

**Meaning and limitations:**

| Command | Helps observe | Does not prove on its own |
|---|---|---|
| validate | Whether the changelog passes Liquibase checks or has checksum errors | That future SQL will succeed or that schema has no drift |
| status --verbose | Pending changesets under current configuration | That physical objects exist or match definitions |
| update-sql | Expected SQL for update under current command and configuration | That SQL will succeed or avoid locking/data issues |
| history | Changesets recorded by Liquibase | That every DDL/DML actually ran or that no drift exists |

If validate is failing due to a checksum mismatch, **subsequent commands may also be blocked** per Liquibase validation rules. Do not treat the inability to run status/update-sql as a reason to disable validation.

### 10.1. calculate-checksum

Some Liquibase versions provide the **calculate-checksum** command to compute the checksum of a selected changeset from the changelog. The syntax for identifying the changeset and options has changed across versions, so check the help output of the **exact version in use** before running it.

The checksum calculation command helps observe the current value; it **does not resolve the mismatch** and does not replace comparing contents between old and new artifacts.

When recording results, capture:

- Liquibase version.
- ID, author, and filename used to select the changeset.
- Changelog source and loaded resources.
- Relevant runtime parameter set, with secrets removed.
- Observed checksum value and computation timestamp.

### 10.2. Avoid Mixing Configurations Within One Investigation

Do not run validate with root changelog A and then update-sql with root B, or use context `dev` for status and `prod` for update. Keep the **exact same configuration set** when comparing, and explain any differences between invocations.

In CI/CD, pin the artifact, environment, configuration, and Liquibase version across the entire validate → status → update-sql → update chain.

## 11. Exception Mechanisms: When to Use and When Not to Use on Mismatch

Liquibase provides mechanisms for certain cases of changing or accepting history. Understanding each mechanism accurately is a prerequisite before considering its use.

### 11.1. runOnChange

For changesets designed to **re-run when their definition changes**, such as a replaceable view or function, the `runOnChange` attribute allows Liquibase to re-execute them according to the applicable rules.

Formatted SQL example on PostgreSQL:

~~~sql
--liquibase formatted sql

--changeset database-team:orders-view runOnChange:true
CREATE OR REPLACE VIEW app.orders_summary AS
SELECT id, status
FROM app.orders;
~~~

Here the changeset must be reviewed to ensure it is safe to re-run. Updating a view definition can make sense, whereas enabling `runOnChange` on `createTable`, `addColumn`, or a non-idempotent `INSERT` just to evade a checksum mismatch can cause errors or unintended data changes.

**Do not assume every comment or whitespace edit triggers a re-run.** Changes must be detected by Liquibase under the active checksum mechanism and the specific changeset type.

### 11.2. runAlways

`runAlways` instructs Liquibase to execute the changeset on every eligible update. It is not a general-purpose way to allow editing the content of an already-run changeset.

When editing the content of a `runAlways` changeset, you still need to understand the checksum rules and interaction with `runOnChange` for your Liquibase version. Do not turn on `runAlways` on an old changeset failing checksum validation just to pass validation.

### 11.3. validCheckSum

**validCheckSum** lets you declare specific checksums to be accepted for a changeset, useful in cases where history compatibility is needed and the difference has been thoroughly analyzed.

Key points:

- It only changes **how Liquibase accepts checksums**.
- It **does not re-execute** the edited DDL/DML of a changeset recorded as completed.
- It **does not update the schema/database** to match the new definition.
- It does not fix drift, restore data, or resolve identifier changes.
- An overly broad list of accepted checksums can weaken detection of unintended history edits.

Use it only after documenting the cause, which checksums are allowed, why the current database is already in the right state, and the verification plan across environments.

### 11.4. clear-checksums

The command:

~~~bash
liquibase clear-checksums
~~~

clears stored checksums in the history table so Liquibase recomputes them on a subsequent eligible run. This command **does not re-execute completed changesets and does not modify the schema**.

If an old changeset was edited from VARCHAR(20) to VARCHAR(40) without a column-altering migration, `clear-checksums` can make checksum status look valid while the database still retains VARCHAR(20). Therefore:

- **Do not run it immediately upon seeing a checksum error.**
- Do not run it on production without investigation and approval.
- Apply it only when a confirmed cause and supported procedure exist.
- Record before/after state and verify the actual schema.
- Understand that behavior involving re-runnable changesets also depends on configuration; do not rely on `clear-checksums` as a tool to trigger desired changes.

### 11.5. changelogSync, MARK_RAN, and the History Table

A precondition with `onFail: MARK_RAN` or a baseline workflow using `changelogSync` can record changesets without executing their SQL. These mechanisms serve cases where the database already has the right state and history needs verifiable synchronization.

They **must not be used to mask unexplained mismatches**. Having a row in history does not prove physical objects exist or data has been transformed.

## 12. Decision Table by Cause

| Symptom / evidence | Likely cause | Preferred action |
|---|---|---|
| Definition changes a column type in an already-run changeset | Historical DDL edited | Restore old changeset, add a new type-change changeset |
| SQL in sqlFile differs from released version | External resource modified | Restore historical SQL file, create a new changeset or use runOnChange if designed from the start |
| ID/author changed | Identifier mismatch | Restore identifier, avoid re-execution |
| File moved and changesets appear pending | FILENAME/logicalFilePath changed | Preserve logical path or execute a transition plan |
| Error appears after changing Liquibase version | Possibly parser/checksum version or accompanying changelog edit | Compare changelog/artifact and release notes; test on a DB with equivalent history |
| Only production fails, staging does not | Different artifact, params, version, or history | Compare each environment; do not copy MD5SUM across databases |
| Changelog has same ID but SQL depends on properties | Different parameter values/substitution | Identify effective config, stabilize definition, add corrective changeset if needed |
| Checksum matches but table/column is wrong | Schema drift or MARK_RAN/partial deployment | Inspect catalog/data, create an appropriate repair migration |
| runOnChange changeset updates a view definition | Intentional re-run | Verify SQL is safe to re-run, check dependencies and postconditions |
| DDL fails mid-way in a non-transactional changeset | Database may be partially modified | Read logs, history, schema; craft a verified forward-fix or rollback |

This table is a diagnostic guide and does not replace verifying against source, history, and the actual database. A single failure can have two causes simultaneously—for example, moving a file **and** editing SQL in the same PR.

## 13. Multiple Environments: Do Not Sync Checksums by Copying

Each environment has its own DATABASECHANGELOG table. Dev, staging, and production may have run the same changelog at different times, with different datasets or DBMS versions.

If production encounters a mismatch while dev does not:

1. Check which commit actually ran on production.
2. Check whether dev was rebuilt from an empty database using the new changelog.
3. Compare checksums, EXECTYPE, DATEEXECUTED, and logical paths in each environment.
4. Compare source artifacts and Liquibase versions.
5. Check whether the changeset uses environment-specific contexts/labels/dbms or properties.
6. Inspect the actual schema in both places.

**Do not copy MD5SUM values, DATABASECHANGELOG rows, or the entire history table from staging to production** to "synchronize". They reflect each database's own history; copying them can cause Liquibase to skip migrations that never actually ran.

### 13.1. A Fresh Database May Look Fine While an Upgraded Database Fails

A project can build a database from scratch completely cleanly using an edited changelog, while an existing database reports a checksum mismatch. That is why CI/CD needs **two kinds of tests**:

- **Fresh install:** spin up an empty database and run the full changelog.
- **Upgrade path:** take a test database with history matching the previous release and run the new changelog to verify the upgrade.

If you only test fresh installs, many historical-edit bugs go undetected.

## 14. CI/CD: Blocking Edits to Deployed Changesets

A history-protecting pipeline should include these steps:

~~~text
Pull request / commit
        |
        v
Read current changelog + released version
        |
        v
Detect edit/delete/rename of historical changesets
        |
        v
Review exceptions genuinely designed to re-run
        |
        v
validate on a DB with old history
        |
        v
status --verbose + update-sql
        |
        v
Upgrade test + postconditions
        |
        v
Deploy approval
        |
        v
update + history + schema/data verification
~~~

### 14.1. Pull Request Review Principles

Reviewers should verify:

- Does the PR edit DDL/DML of an already-run changeset?
- Does it change id/author/logicalFilePath or move files?
- Does it modify released `sqlFile` or included resources?
- Does it change contexts, labels, preconditions, or properties in a way that alters behavior?
- If `runOnChange`/`runAlways` is used, is the change safe to re-run?
- Do both upgraded databases and fresh databases converge to the desired structure?
- Have rollback/forward-fix paths been tested with representative data?
- Is the artifact tested in CI the exact artifact intended for release?

Changes to released changesets can be gated behind special review rather than banning all syntactic edits outright. What matters is identifying which changes truly affect history and behavior.

### 14.2. Keep Logs Sufficient for Investigation Without Exposing Secrets

When a checksum error occurs, CI should record:

- Commit, artifact, Liquibase version, and redacted target database identifier.
- Failing command, exit code, timestamp, and affected changeset.
- Reported hash/changelog checksums if available.
- Diff results between old and new artifacts.
- Schema/data check results and the approver of the recovery plan.

Do not record passwords, tokens, or SQL containing PII in public tickets. Preview SQL and debug logs can contain literal data; access controls and retention must match sensitivity levels.

### 14.3. Spring Boot and Artifact Consistency

If Spring Boot runs Liquibase on application startup, a checksum error usually causes application startup to fail through a Liquibase/JDBC and Spring context exception, unless the application handles it specially.

Therefore:

- Identify the root changelog from the Spring Boot configuration that is actually active.
- Check the Liquibase dependency packaged inside the application rather than assuming it matches the developer machine's CLI.
- Do not allow multiple instances carrying different changelog artifacts to deploy simultaneously.
- For multi-instance deployments, a dedicated migration job before rollout can help pin the version and permissions.
- Ensure the job exits non-zero when validate/update fails, without swallowing exceptions in a wrapper.
- Check DATABASECHANGELOGLOCK if multiple processes attempt migration concurrently, but do not treat locking as a fix for checksum mismatches.

## 15. Rollback and Forward-Fix on Checksum Mismatch

**Rollback is not the default fix for a mismatch.** If only the changelog file was edited and the database has not changed, restoring the old file and creating a new changeset may suffice. If a migration failed mid-way or the schema changed outside Liquibase, evaluate separately.

### 15.1. When No Physical Database Change Occurred

For example, `validate` catches an edit to A before `update` executes any new migration. Then:

1. Stop the deployment.
2. Verify A already ran on the database.
3. Restore A to match history.
4. Add B for the new requirement.
5. Test both upgrade and fresh install.
6. Deploy B with verification.

Do not roll back A just to edit it and re-run it, especially when A created tables holding real data.

### 15.2. When the Database Was Partially Modified

If an earlier auto-commit DDL or a changeset with `runInTransaction: false` executed partially, history and schema may have diverged. You must:

- Determine which SQL statements actually executed.
- Inspect DBMS transactions and locks.
- Inspect objects, constraints, and data.
- Assess whether rollback can preserve/restore data.
- Choose a forward-fix if rolling back is riskier.
- Author a repair changeset with appropriate preconditions and postconditions.

Do not delete history rows and re-run the same changeset without proving the operation is idempotent and matches the current database state.

## 16. Lab Exercise: Reproducing a Mismatch and Fixing It with a New Changeset

**Prerequisites:** a dedicated test database that can be safely created/dropped, Liquibase CLI configured for the test database, no production data, and no other users sharing the lab database.

### Step 1. Create Changeset A

Create a test YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-orders
      author: learner
      changes:
        - createTable:
            tableName: lab_orders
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

Run the steps:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Record: exit codes, executed changesets, `status` column definition, id/author/file path, and checksum value in the DATABASECHANGELOG table.

### Step 2. Intentionally Edit the Already-Run Changeset

Only in the lab, change the `status` type from VARCHAR(20) to VARCHAR(40) **directly inside lab-001**, without creating a new changeset.

Run:

~~~bash
liquibase validate
~~~

Read the message and compare old/new checksums if shown. If this change is included in the checksum under your active Liquibase version, validation will detect the inconsistency.

Do not run `clear-checksums`; do not directly edit the DATABASECHANGELOG table. Check whether the `status` column in the database is still length 20; `validate` is not an ALTER TABLE operation.

### Step 3. Restore A and Add Changeset B

Restore `lab-001` to VARCHAR(20). Add `lab-002`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-orders
      author: learner
      changes:
        - createTable:
            tableName: lab_orders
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
      id: lab-002-expand-status
      author: learner
      changes:
        - modifyDataType:
            tableName: lab_orders
            columnName: status
            newDataType: VARCHAR(40)
~~~

Check:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Run `update` on the lab database only after confirming the type-change SQL is valid for the test DBMS and reviewed. After updating, verify `lab-001` was not re-executed, `lab-002` was recorded, and `status` now has length 40.

### Step 4. Retry on a Fresh Database

Create **another lab database** or safely recreate the test database. Run the same changelog containing A and B, then compare the resulting schemas.

The upgrade path A → B and the fresh install path A → B should produce consistent results within the scope of the check. Note: structural equivalence alone does not prove all business data is valid; for data migrations, add corresponding postconditions.

### Step 5. Analyze a Path-Change Scenario

In another lab copy (without affecting production), try changing the changelog path while keeping id/author unchanged and observe `status`. If Liquibase treats the changeset as new, explain the difference between an **identity mismatch** and a **checksum mismatch**.

Do not run `update` when `status` shows Liquibase wants to recreate an existing table. Look up the version-appropriate `logicalFilePath` mechanism to preserve historical identification when moving files.

### Step 6. Record a Lab Report

| Item | What to record |
|---|---|
| Database and Liquibase version | Real values, no secrets |
| Changeset | ID, author, filename |
| Changelog before/after | Diff of definition and related resources |
| Stored/current checksum | Observed values |
| Commands and exit codes | validate, status, update-sql, and update if executed |
| Root cause | DDL edit, path change, version, property, or resource |
| Remediation | Restored A, added B, or supported procedure |
| Postconditions | `status` column, history, application test |
| Prevention takeaways | PR/CI rules to prevent rewriting history |

Do not invent placeholder checksums or exit codes as actual results.

## 17. Mistakes to Avoid

| Mistake | Why is it dangerous? |
|---|---|
| Running clear-checksums immediately on error | May mask a changeset edit without updating the schema |
| Editing MD5SUM with direct SQL | Destroys evidence and makes history untrustworthy |
| Deleting DATABASECHANGELOG rows to re-run | Can recreate tables/indexes or re-run DML and corrupt data |
| Changing id or author to avoid mismatch | Liquibase may treat it as a completely new changeset |
| Changing file path without preserving logicalFilePath | Can cause unexpected pending changesets |
| Accepting checksums with overly broad rules | Weakens detection of unintended historical edits |
| Enabling runOnChange for all changesets | Non-idempotent operations can re-run and fail |
| Testing only fresh databases, skipping upgraded databases | Misses many historical-edit bugs |
| Copying history tables or MD5SUM across environments | Each database has different history and schema |
| Concluding a matching checksum means no drift | Database may have been altered outside Liquibase |
| Not inspecting sqlFile/include resources | Actual SQL may differ even if YAML looks identical |
| Letting a CI wrapper swallow validation errors | Deployments may report false PASS |
| Ignoring EXECTYPE/MARK_RAN | History row exists even though SQL never executed |
| Editing production changelogs on the fly "to test" | Can leave other instances/runners using conflicting definitions |

## 18. Investigation Checklist Before Allowing Re-Deployment

- [ ] Identified the exact database, business schema, and schema containing DATABASECHANGELOG.
- [ ] Recorded failing command, exit code, timestamp, Liquibase version, and root changelog.
- [ ] Collected id, author, FILENAME, and stored/current checksums of the affected changeset.
- [ ] Saved the deployed commit/artifact and the current artifact.
- [ ] Compared the changeset definition and referenced `sqlFile`/included files.
- [ ] Checked `logicalFilePath`, id/author/path changes, and include structure.
- [ ] Compared properties, contexts, labels, dbms, Spring Boot profiles, and Liquibase version.
- [ ] Determined which changes can actually affect checksums rather than guessing from filenames.
- [ ] Inspected EXECTYPE, MD5SUM, and history state on the target database.
- [ ] Reconciled actual schema/data, distinguishing mismatch from drift or MARK_RAN.
- [ ] Did not manually delete/edit MD5SUM or DATABASECHANGELOG rows to bypass validation.
- [ ] Did not use `clear-checksums` or `validCheckSum` without root cause and approval.
- [ ] If a one-time changeset was edited, restored the old version and created a new changeset.
- [ ] If a `runOnChange` exception exists, tested re-run safety.
- [ ] Tested both upgrade path from old history and fresh install.
- [ ] Reviewed validate, status --verbose, update-sql, and postconditions under consistent configuration.
- [ ] Verified rollback/forward-fix or backup for risky changes.
- [ ] Confirmed CI/CD and Spring Boot fail fast rather than swallowing migration errors.
- [ ] Stored investigation evidence securely without passwords/tokens/PII in public logs.
- [ ] Obtained authorization for the remediation plan before running on production.

## 19. Conclusion

**A checksum mismatch in Liquibase signals that the current changeset definition is no longer consistent with recorded history**, or that there is a difference in how Liquibase reads and computes checksums in the execution context. When encountering this error, distinguish **content changes**, **identifier changes**, **runtime/parser differences**, and **schema drift**, because each requires a different response.

The preferred workflow is to halt deployment, preserve logs and artifacts, inspect id/author/filename/MD5SUM in DATABASECHANGELOG, compare definitions across old and new commits, verify actual schema/data, and only then choose a remediation. For deployed one-time changesets, the standard safe path is to **restore history and create a new changeset**. Mechanisms like `runOnChange`, `validCheckSum`, or `clear-checksums` are only for thoroughly understood and verified situations.

Combining Git changeset immutability checks, upgrade-path testing, database post-verification, and artifact-consistent CI/CD/Spring Boot pipelines catches issues early, avoids masking history, and keeps migrations auditable across environments.
