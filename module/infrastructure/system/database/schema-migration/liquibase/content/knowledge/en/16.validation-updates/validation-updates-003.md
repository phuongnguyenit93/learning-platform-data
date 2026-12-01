# Viewing Deployment History with history in Liquibase

A migration that succeeded on a developer's machine does not mean it has run on staging or production. In a multi-environment system, operations teams frequently need to answer: **Which changesets has this database applied, when, in what order, and during which deployment?** Liquibase's **history** command lets you observe the changeset history recorded on the connected database, supporting release reconciliation, error investigation, and deciding the next update step.

This lesson belongs to the **Validation and Updates** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The scope of the module is mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

**Learning objectives:** after this lesson, you will be able to run and interpret **liquibase history**, understand how this command relates to the **DATABASECHANGELOG** table, distinguish deployed history from pending changesets, query key fields for reconciliation, and recognize history limitations during rollbacks, reruns, failed migrations, or schema drift.

## 1. What is deployment history?

In Liquibase, each changeset is typically identified by the triplet **id + author + changelog path (filename/logicalFilePath)**. When a changeset is processed in a way that requires recording history, Liquibase stores metadata in the **DATABASECHANGELOG** table of the target database.

Deployment history reveals:

- Which changesets Liquibase has recorded on the connected database.
- The timestamp and processing order stored in metadata.
- The execution type, such as **EXECUTED**, **RERAN**, or **MARK_RAN**.
- The changelog path, checksum, and related details for investigation.
- Which changesets may belong to the same deployment run via **DEPLOYMENT_ID**, if that metadata is present.
- Tag milestones or attributes such as contexts/labels, when recorded.

**History is not a copy of the entire schema.** It reflects what Liquibase knows about changeset processing; it does not prove on its own that every table, column, index, and row still looks the same as right after the migration.

### 1.1. Three perspectives to combine

~~~mermaid
flowchart TD
    A[Changelog artifact] --> B[Liquibase update]
    B --> C[DATABASECHANGELOG]
    B --> D[Actual schema and data]
    C --> E[history / history queries]
    A --> F[status / validate / update-sql]
    C --> F
    D --> G[Inspect catalog and data]
    E --> H[Deployment reconciliation]
    F --> H
    G --> H
~~~

A reliable investigation requires at least three sources: **the released changelog/artifact**, **the Liquibase history of the exact database**, and **the actual schema/data state**. Each source reflects a different slice of truth.

## 2. Distinguishing history, status, validate, and update

These commands complement each other without replacing one another.

| Command | Primary question | Modifies schema/data? |
|---|---|---|
| **history** | Which changesets has Liquibase recorded on this database? | Not intended to apply migrations |
| **status --verbose** | Which changesets in the current changelog are still pending under the configured filters? | No |
| **validate** | Does the current changelog pass the structural and checksum checks supported by Liquibase? | Not intended to apply migrations |
| **update-sql** | What SQL is expected for the next update? | Preview only; does not execute business changes |
| **update** | Applies the changesets that need to run | Yes |
| **rollback** | Reverts changesets according to the rollback target and supported capability | Yes |

**History looks at recorded changes; status looks at what remains unapplied within the loaded changelog scope.**

For example, a changelog contains A, B, and C. The database has recorded A and B, while C has not run yet. Then:

- **history** provides information about A and B.
- **status --verbose** can report C as pending.
- **update-sql** can display the expected SQL for C.
- **update** applies C if eligible and records the successful result.

Results are also affected by contexts, labels, DBMS, preconditions, and rerun attributes. Do not treat history and status as strictly complementary lists in every scenario.

## 3. The basic history command

Once Liquibase has secure connection details for the target database, the basic command is:

~~~bash
liquibase history
~~~

Depending on project organization and version, you can supply common options such as:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  history
~~~

Or configure the URL, driver, and account from a properties file, environment variables, or an appropriate secret manager. **History must read the exact target database and the exact location of the Liquibase metadata table.** Being in the right repository while connecting to the wrong database still returns the wrong database's history.

### 3.1. Inputs to verify

| Component | Why does it matter? |
|---|---|
| **JDBC URL / host / port** | Identifies the database server |
| **Database or service name** | Avoids hitting the wrong database on the same server |
| **Username and read privileges** | Required to access Liquibase metadata |
| **Schema/catalog** | The DATABASECHANGELOG table may live in a different schema than business tables |
| **Liquibase version** | CLI syntax and output formatting may vary |
| **Changelog/artifact** | Needed to reconcile history against the exact release |
| **Contexts, labels, and DBMS** | Can produce different expected changeset sets across update runs |

**Note:** CLI flag names, parameter passing, and output formatting may differ across Liquibase versions. Verify against the exact tool used in your real pipeline. In this lesson, command-line syntax illustrates the operational model.

### 3.2. History is an observational operation

The history command is for **viewing** deployment history; it is not a command that grants permission to edit metadata tables or mark new changesets. However, running the CLI still requires an appropriate connection and privileges; do not run commands on production with an overly broad administrative account if a metadata-reading account satisfies operational needs.

Do not use the update command just to "check history." When the goal is observation, prefer history, status, and controlled SELECT queries.

## 4. Reading history output properly

The display format of **liquibase history** depends on the CLI version and configuration. Some versions present a list of deployed changesets with metadata; do not write automation scripts that rely on column widths, header line counts, or human-readable formatting strings.

From an operational perspective, look for:

1. **Changeset identity:** id, author, and changelog file.
2. **Timestamp:** when Liquibase recorded the changeset.
3. **Order:** recorded sequence in history.
4. **Execution type:** actually executed, re-executed, or marked as processed.
5. **Deployment batch:** deployment identifier or pipeline metadata, if present.
6. **Release milestone:** tag or corresponding marker, if managed.

Table below **illustrates the concepts**, not a verbatim output capture of a fixed CLI version:

| Changeset | FILENAME | DATEEXECUTED | EXECTYPE |
|---|---|---|---|
| orders-team:001-create-orders | db/changelog/001-create-orders.yaml | 2026-11-17 09:10 | EXECUTED |
| orders-team:002-add-status | db/changelog/002-add-status.yaml | 2026-11-18 10:40 | EXECUTED |
| reporting-team:003-refresh-view | db/changelog/003-refresh-view.sql | 2026-11-19 08:20 | RERAN |

The illustrative table shows that recordings can occur on different dates. **DATEEXECUTED does not indicate when the author wrote the changelog**, nor does it necessarily match the moment the new application began receiving traffic.

### 4.1. A history row does not always mean "SQL executed"

If **EXECTYPE=MARK_RAN**, the changeset may have been recorded as processed under a precondition policy **without executing the changes inside**. Therefore:

> A record in history does not necessarily prove that the object defined by the changeset actually exists.

For critical changesets, query the actual schema to confirm tables, columns, indexes, or data.

## 5. DATABASECHANGELOG: the core history data source

Liquibase uses the **DATABASECHANGELOG** table to store metadata for processed changesets. Common columns include:

| Column | Meaning |
|---|---|
| **ID** | Changeset identifier in the changelog |
| **AUTHOR** | Identifier author |
| **FILENAME** | Changelog path or logicalFilePath used for identification |
| **DATEEXECUTED** | Timestamp when Liquibase recorded processing |
| **ORDEREXECUTED** | Execution/recording order stored by Liquibase |
| **EXECTYPE** | Processing type, e.g., EXECUTED, RERAN, or MARK_RAN |
| **MD5SUM** | Checksum used to verify changeset content |
| **DESCRIPTION** | Description of recorded change types |
| **COMMENTS** | Changeset comments or description, if present |
| **TAG** | Stored tag milestone, if used |
| **LIQUIBASE** | Liquibase version recorded under the corresponding mechanism |
| **CONTEXTS** | Recorded context metadata |
| **LABELS** | Recorded labels metadata |
| **DEPLOYMENT_ID** | Deployment batch identifier per Liquibase mechanism |

Columns may vary by version or metadata upgrade history. Inspect the actual table structure of the database under investigation rather than assuming every system has the exact same column set.

### 5.1. Changeset identity is not just ID

Liquibase typically uses the triplet:

~~~text
ID + AUTHOR + FILENAME (or logicalFilePath)
~~~

Suppose ID=001 and AUTHOR=orders-team stay the same, but the file is moved from:

~~~text
db/changelog/001-create-orders.yaml
~~~

to:

~~~text
db/changelog/releases/2026/11/001-create-orders.yaml
~~~

Liquibase may treat it as a new changeset because the FILENAME component changed. In history, two different paths should not be automatically merged into one solely because the ID matches.

**Maintenance rule:** keep the ID, author, and logical path of deployed changesets stable. If a file must be moved, verify the exact logicalFilePath and stored FILENAME values across the relevant databases.

## 6. SELECT queries to verify history

When you need details not displayed by the history output, you can run a **read-only** query on an authorized database.

General example:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

If the table resides in a separate metadata schema, use a qualified name:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    DATEEXECUTED
FROM liquibase_meta.DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

The name **liquibase_meta** is only an example; use the schema and identifier quoting appropriate for your actual DBMS.

### 6.1. Why sort by two fields?

**DATEEXECUTED** records the timestamp; multiple changesets can share the same timestamp value due to column precision. **ORDEREXECUTED** adds recorded sequence order.

However, do not treat this order as an absolute immutable historical clock: during rollbacks, reruns, version upgrades, or multiple deployments, how these fields are maintained can vary. If you need to prove exact release sequencing during an incident, combine deployment logs with history data rather than relying on a single column.

### 6.2. Querying a specific changeset

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    MD5SUM,
    DATEEXECUTED
FROM DATABASECHANGELOG
WHERE ID = '002-add-status'
  AND AUTHOR = 'orders-team';
~~~

If the same ID and author can appear in multiple files, compare **FILENAME** before concluding that a record matches the current changeset.

## 7. Understanding EXECTYPE in history

**EXECTYPE** distinguishes how Liquibase handled a changeset. Common values include:

| Value | Interpretation | What else to check |
|---|---|---|
| **EXECUTED** | Liquibase recorded the changeset as executed | Do the current schema and data still match? |
| **RERAN** | The changeset was re-executed under a rerun mechanism | Why is runOnChange/runAlways present? What is the current definition version? |
| **MARK_RAN** | The changeset was marked as processed without running changes under a supported policy | Is the database actually in the desired state? |

Other values may appear depending on version and scenario; do not write automation that accepts only these three values without checking actual data sources.

### 7.1. What does EXECTYPE=EXECUTED mean?

It states that Liquibase recorded a successful execution according to its mechanism. It is **not immutable proof** that someone else did not modify the table later or that the application did not alter data.

For example, CREATE INDEX may have been recorded as successfully executed, yet a DBA could later run DROP INDEX manually. History may still indicate that the changeset once ran. To know whether the index currently exists, inspect the DBMS catalog.

### 7.2. How is EXECTYPE=MARK_RAN different?

A local precondition can configure **onFail:MARK_RAN**. When the condition fails, Liquibase may skip the modifying SQL while still recording the changeset as processed.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-legacy-table"
      author: "db-team"
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
        - not:
            - tableExists:
                tableName: legacy_table
      changes:
        - createTable:
            tableName: legacy_table
            columns:
              - column:
                  name: id
                  type: bigint
~~~

If the table already exists, the changeset may be recorded as MARK_RAN. **Mere existence of the table does not prove its structure, constraints, and data are correct.** Therefore, when MARK_RAN appears in history, inspect why the precondition triggered and check the actual state before trusting that the migration is complete.

### 7.3. EXECTYPE=RERAN and rerun history

Changesets using **runOnChange** or **runAlways** can re-run. DATABASECHANGELOG does not necessarily append an immutable new row for each rerun; the record may be updated according to Liquibase's mechanism.

Consequently, if you want to audit **every time** a view or procedure was replaced, do not rely solely on history at the current point in time. Combine deployment logs, artifacts, and an external event store.

## 8. DEPLOYMENT_ID: grouping changesets in a single run

**DEPLOYMENT_ID** can group changesets processed by Liquibase within the same deployment operation. This is useful when asking:

> Which changesets did this update batch record?

Example query:

~~~sql
SELECT
    DEPLOYMENT_ID,
    COUNT(*) AS recorded_changesets,
    MIN(DATEEXECUTED) AS first_recorded_at,
    MAX(DATEEXECUTED) AS last_recorded_at
FROM DATABASECHANGELOG
WHERE DEPLOYMENT_ID IS NOT NULL
GROUP BY DEPLOYMENT_ID
ORDER BY MAX(DATEEXECUTED) DESC;
~~~

To inspect details of one batch:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
WHERE DEPLOYMENT_ID = 'EXAMPLE_DEPLOYMENT_ID'
ORDER BY ORDEREXECUTED;
~~~

**EXAMPLE_DEPLOYMENT_ID** is a placeholder; replace it with the value read from the target database.

### 8.1. Do not equate deployment ID with an application release

A single release may involve multiple Liquibase update runs: expanding schema, deploying the application, and then finalizing constraints. Conversely, a single Liquibase update may process multiple changesets belonging to different features.

Therefore, log the **deployment ID** alongside **release ID, commit hash, pipeline run ID, environment, and approver** in CI/CD logs. That is how you trace from database history back to application changes.

### 8.2. Limitations of DEPLOYMENT_ID

- Older records may lack this column or have no value in it.
- Changesets that re-ran may not leave a complete list of every run in the current table.
- Operations that failed before writing history may leave no corresponding record.
- Deployment ID alone does not prove which artifact, Git commit, or JDBC configuration was used.

## 9. TAG: intentional history milestones

Liquibase supports **tagging** to mark a deployment state with a recognizable name, such as **release_2026_11**. Tag milestones can be used in workflows to roll back to an appropriate point.

Conceptual operation example:

~~~bash
liquibase tag release_2026_11
~~~

How tags are stored and CLI syntax can differ across versions or methods like the **tag** command versus the **tagDatabase** change type. When reconciling history, you can inspect the **TAG** column if that metadata is present.

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    TAG,
    DATEEXECUTED
FROM DATABASECHANGELOG
WHERE TAG IS NOT NULL
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

**A tag is not a label.** Labels are metadata for filtering changesets; a tag is a milestone in deployment history. Do not use one in place of the other.

### 9.1. A tag is not a backup

Tags help Liquibase identify a rollback target in a workflow, but they do not save a full snapshot of data or schema. If rolling back to a tag leads to DROP TABLE, data may be lost. For high-risk changes, tested backup/restore and recovery plans are required.

### 9.2. A tag does not prove application-database synchronization

A tag named **release_2026_11** may exist on the database while the running application is on a different version. When investigating compatibility, cross-check deployment records and the actual running application version.

## 10. History and checksums

**MD5SUM** stores a changeset's checksum according to the corresponding algorithm, format, and Liquibase version. It helps detect changes to content or checksum-relevant configuration after a changeset has been recorded.

Example of a previously executed column-creation changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-status"
      author: "orders-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
~~~

If an author later edits the old changeset's content to a different column type or name, Liquibase can detect a mismatch during validate/update.

**History alone does not validate checksums against the current artifact.** You must use appropriate verification commands, such as **validate**, and compare against the deployed changelog.

### 10.1. Do not treat checksums as a complete schema fingerprint

Two databases storing the same checksum for a changeset do not prove their current schemas are identical. After migration, there may have been:

- Manual DDL modifications.
- Data changes by the application.
- Effects from other changesets.
- Contexts, labels, or preconditions resulting in different changeset sets.
- Differences in DBMS or SQL generator versions.

Checksums help protect **changeset definitions**, not certify the entire database state.

### 10.2. Do not edit history to mask a mismatch

If a checksum mismatch is detected:

1. Identify which artifact was actually deployed.
2. Compare the old and new changeset definitions.
3. Check ID, AUTHOR, and FILENAME/logicalFilePath.
4. Verify the actual schema/data.
5. Normally create a **new changeset** for the supplemental change.
6. Only use special checksum management mechanisms once consequences are understood and verified.

Do not manually delete or update MD5SUM in DATABASECHANGELOG just to let the pipeline keep running.

## 11. How does rollback affect history?

**Liquibase rollback** differs from a DBMS transaction rollback. It is an intentional operation that applies inverse changes to reach a target point, such as rolling back to a tag or by a specific number of changesets.

When rolling back a changeset, Liquibase normally updates management state by **removing the corresponding changeset record from DATABASECHANGELOG** if the rollback succeeds. Consequently, a subsequent history call after rollback may **no longer display a changeset that previously existed**.

This has a critical consequence:

> **DATABASECHANGELOG is not an immutable append-only log storing every application and every rollback forever.**

If the operations team needs to know "changeset X ran on Monday, was rolled back on Tuesday, and ran again on Wednesday," they must rely on deployment logs, pipeline events, or a dedicated audit system outside the current state of DATABASECHANGELOG.

### 11.1. Illustrative scenario

A changelog has three changesets:

~~~text
A: create_orders
B: add_status
C: add_status_index
~~~

After update, history may show A, B, and C. If C is rolled back successfully, history may show only A and B. The next update may treat C as pending and re-execute it if conditions match.

**Do not infer that C "has never run" just because it is absent from history after a rollback.**

### 11.2. Rollback SQL can destroy data

If rollback uses DROP COLUMN or DROP TABLE, data can be lost. History may reflect the management state after rollback, but it cannot restore lost data. Verify the rollback or forward-fix plan and data impact before executing in production.

## 12. Failed migrations may not appear in history

This is a key limitation when investigating incidents.

Suppose a changeset contains:

~~~sql
ALTER TABLE orders ADD COLUMN status VARCHAR(24);
UPDATE orders SET status = 'NEW' WHERE status IS NULL;
ALTER TABLE orders ADD CONSTRAINT chk_status CHECK (status IN ('NEW','DONE'));
~~~

If the last statement fails:

- On a DBMS with transactional DDL inside a valid single transaction, uncommitted changes may be rolled back.
- On a DBMS with implicit-commit DDL, the new column may already exist even though the changeset was not recorded as successful.
- If Liquibase did not write an EXECUTED row, **history may not reflect that partial change**.

Therefore, **empty history or a missing ID does not prove the database remained unchanged**.

### 12.1. Safe investigation workflow

1. Halt dependent release steps.
2. Confirm the connected database and schema.
3. Collect error logs and the actual SQL executed, if available.
4. Use history or SELECT on DATABASECHANGELOG to see the recorded state.
5. Inspect current tables, columns, indexes, constraints, and data via appropriate catalog/queries.
6. Identify the DBMS type and its transaction/implicit-commit behavior.
7. Design a reviewed repair or recovery step.
8. Do not force Liquibase to re-run by editing history before knowing the actual state.

## 13. History differences across development, staging, and production

The same changelog can yield different histories across environments. Possible reasons include:

- Different deployment schedules.
- Different context or label filters selected.
- Changesets with **dbms** running only on one DBMS type.
- Preconditions producing MARK_RAN in one environment and EXECUTED in another.
- A changeset having been rolled back or re-applied.
- Changelog artifacts or paths having changed across releases.
- Manual migrations performed outside Liquibase.

Therefore, do not conclude "production is two migrations behind staging" simply by comparing **row counts** in DATABASECHANGELOG.

### 13.1. Compare identities, not just counts

A conceptual comparison table:

| Changeset | Dev | Staging | Production |
|---|---|---|---|
| A — create_orders | EXECUTED | EXECUTED | EXECUTED |
| B — add_status | EXECUTED | EXECUTED | EXECUTED |
| C — backfill_status | EXECUTED | MARK_RAN | Not recorded |
| D — add_index | EXECUTED | Not recorded | Not recorded |

The table above only describes **recorded status**. You must check why C on staging is MARK_RAN and inspect data before asserting that staging has reached the same schema state as development.

### 13.2. Checklist for comparing two environments

- Verify URL, database, metadata schema, and user.
- Use the same changelog artifact or note artifact differences.
- Compare by **ID + AUTHOR + FILENAME/logicalFilePath**.
- Compare EXECTYPE and recorded dates.
- Inspect contexts/labels and filters used.
- Check tags, deployment IDs, and pipeline logs.
- Verify existence and definitions of critical objects.
- Never edit DATABASECHANGELOG just to make tables "look alike."

## 14. History when using multiple schemas or custom metadata table names

A system may place Liquibase tables in a separate schema instead of the business schema. For example:

~~~text
public.orders
public.customer
liquibase_meta.DATABASECHANGELOG
liquibase_meta.DATABASECHANGELOGLOCK
~~~

If metadata configuration changes, Liquibase history may access a different table than the one an operator is querying with SQL.

Distinguish between:

- **Default schema:** where certain business changes target by configuration.
- **Liquibase schema:** where Liquibase metadata tables are stored.
- **Database/catalog:** a larger logical container, depending on the DBMS.
- **Custom metadata table names:** some projects rename DATABASECHANGELOG or DATABASECHANGELOGLOCK.

Do not assume that seeing a DATABASECHANGELOG table in **public** proves it is the table the application's Liquibase instance uses. Verify **liquibaseSchemaName**, databaseChangeLogTableName, or the corresponding options for the running version.

### 14.1. Do not confuse the two metadata tables

**DATABASECHANGELOG** stores changeset status.

**DATABASECHANGELOGLOCK** coordinates migration runs, preventing multiple Liquibase processes from updating concurrently without control.

A lock record is not a changeset history record and does not mean a DDL statement has committed. If you need to handle a lock after an error, inspect active processes first; do not unlock manually just because history has no new changesets yet.

## 15. History in Spring Boot

A Spring Boot application can run Liquibase at startup based on dependencies and enabled configuration.

Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    username: orders_migrator
    password: "<inject-at-runtime>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
~~~

This is an illustrative configuration; do not use real passwords. In systems requiring strict privilege separation, you can configure a dedicated datasource for Liquibase or run migrations as an independent job.

### 15.1. When the application fails to start

Suppose Spring Boot fails on startup because a changeset could not execute. Do not rely solely on the stack trace or history to conclude the database is unchanged:

1. Identify the changeset name in the error.
2. Run history or query DATABASECHANGELOG using a verified connection.
3. Inspect the actual schema if the DBMS has auto-committing DDL.
4. Check whether the changeset has runInTransaction:false or special rollback handling.
5. Remediate in a controlled manner before allowing instances to restart automatically in bulk.

Restarting the application is not an automatic recovery mechanism for incomplete DDL.

### 15.2. Consistent connection configuration

For history, ensure the CLI you use to investigate points to the **exact same database and metadata schema** that Spring Boot used. If Spring Boot runs with a separate datasource for Liquibase, querying via the application datasource may yield incomplete results or target the wrong source.

## 16. History in CI/CD

A solid pipeline should store **evidence of the deployment** instead of merely logging "Liquibase succeeded."

Before update, the pipeline can:

1. Confirm target environment, URL, and migration account.
2. Record the artifact/commit hash, Liquibase version, and filter set.
3. Run validate.
4. Run history or query history to capture baseline state.
5. Run status --verbose to inspect pending changesets.
6. Run update-sql to review the SQL about to execute.

After update:

1. Run history again with the same connection.
2. Reconcile the newly recorded changesets.
3. Check EXECTYPE, timestamps, and deployment ID.
4. Verify critical data objects.
5. Archive secret-scrubbed logs for future investigation.

### 16.1. Pre/post-deployment reconciliation table

| Check | Before update | After update |
|---|---|---|
| Database and metadata schema | Confirm endpoint | Confirm unchanged |
| Changelog artifact | Approved version | Exact artifact applied |
| History | List of previously recorded changes | Inspect newly added changes |
| Status | Remaining pending changesets | Confirm expected pending set |
| EXECTYPE | Status of old changesets | Check EXECUTED/MARK_RAN/RERAN |
| Expected SQL | Reviewed | Compare against logs and actual schema |
| Run metadata | Pipeline run ID, release | Deployment ID and timestamp |
| Actual data/schema | Baseline | Post-deployment checks |

**Do not use an increase in row count matching the expected changeset count as the sole criterion.** Changesets with runAlways/runOnChange, MARK_RAN, or items excluded by filters can make the count differ from expectations.

## 17. Storing history evidence without leaking sensitive data

Deployment history normally does not store database passwords, yet it may contain:

- Hostnames and internal database names in CLI logs.
- File paths and business domain names.
- Changeset comments.
- Labels/contexts used in internal workflows.
- Deployment IDs, operators, or timestamps.

When archiving history logs in CI/CD systems:

- Do not pass passwords directly on the command line if shell history or process lists can read them.
- Use a secret manager or secure configuration source.
- Grant history read access only on a need-to-know basis.
- Store only the metadata fields needed for reconciliation.
- Apply log retention and access controls according to policy.
- Do not put secrets in changeset names or comments.

If you need to export history in a machine-readable format, check the actual output options supported by your Liquibase version or use controlled SELECT queries. Never write production parsers relying on whitespace in human-readable CLI output.

## 18. When should you query the catalog instead of history alone?

History tells you what Liquibase recorded. Querying the catalog answers **what currently exists in the schema**.

### PostgreSQL: tables and columns

~~~sql
SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name = 'orders';
~~~

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

### PostgreSQL: indexes

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders';
~~~

These are read-only metadata queries that do not modify schema. For MySQL, Oracle, SQL Server, or other DBMSs, use the corresponding catalog.

**Investigation example:** history reports that the **add_index** changeset is EXECUTED, yet catalog queries do not show the index. The index may have been dropped manually, another changeset may have altered the schema, or you may be looking at the wrong database/schema. Do not fix it by deleting the history record before determining the cause.

## 19. When should you inspect the current changelog alongside history?

History only records **identifiers and certain metadata**. To know what SQL/DDL was designed, you must inspect the corresponding changelog artifact.

Suppose history contains:

~~~text
ID=003-refresh-customer-view
AUTHOR=reporting-team
FILENAME=db/changelog/views/customer-view.sql
EXECTYPE=RERAN
~~~

An investigator must ask:

- Which version of the view file was deployed?
- Does the changeset use runOnChange or runAlways?
- What is the current SQL defining the view?
- Were any reruns overwritten without leaving individual entries in the status metadata table?
- Does the actual view in the database match the expected definition?

When an artifact has changed after a run, reading only Git HEAD does not necessarily reflect the SQL that production received. Store the commit hash/artifact in release logs.

## 20. Scenarios where history is easily misinterpreted

| Observation | Hasty conclusion | Accurate interpretation |
|---|---|---|
| History has changeset X | X is definitely still intact on the schema | Inspect the catalog; drift may exist |
| History lacks X | X has never affected the database | It may have been rolled back or failed mid-run |
| EXECTYPE=MARK_RAN | X's SQL executed successfully | It may have been marked without running changes |
| EXECTYPE=RERAN | There is a separate record for every rerun | Separate logs are needed to audit each run |
| Same row count across two environments | The two environments are identical | Compare identities, EXECTYPE, filters, and schema |
| TAG=release_2026_11 is visible | Can restore all release data | A tag is not a backup |
| No new changeset visible after update | Update definitely failed | There may have been nothing pending or it was filtered out |
| Recent DATEEXECUTED | That is when the file was created | It is only when Liquibase recorded it |
| Same checksum | No schema differences exist | Checksum is not a schema snapshot |
| Same DEPLOYMENT_ID | Application and database share the exact same release | Requires pipeline and artifact mapping |
| Empty history | Database has never used Liquibase | Wrong metadata schema/table or history was altered |

## 21. Handling cases where history does not show an expected changeset

Proceed step by step:

**Step 1 — Verify the connection target.** Check host, database/service, schema, and user. This is the most common error when history differs from expectations.

**Step 2 — Verify metadata location.** The DATABASECHANGELOG table may live in a different schema or have a custom name.

**Step 3 — Verify identity.** Compare ID, AUTHOR, and FILENAME/logicalFilePath. Changing a file path can produce a different identity.

**Step 4 — Verify the changelog set.** Is the file included in the root changelog? Is an SQL file only referenced from a wrapper changeset?

**Step 5 — Inspect filters.** Did contexts, labels, or dbms exclude the changeset from selection?

**Step 6 — Check actual state.** If an error occurred, the database may have partially changed despite having no history record.

**Step 7 — Check rollbacks and reruns.** Was the changeset rolled back, rerun, or marked MARK_RAN?

**Step 8 — Cross-check release logs.** Use pipeline run ID, deployment ID, artifact, and before/after logs to reconstruct events.

Do not delete or edit DATABASECHANGELOG without a verified reconciliation plan.

## 22. Handling cases where history differs between environments

Suppose staging has changeset **003-create-report-view** while production does not.

A reliable procedure:

1. Identify the exact database, metadata schema, and artifact in both environments.
2. Use history or SELECT to compare the ID/AUTHOR/FILENAME triplets.
3. Inspect context/label filters or DBMS-specific changesets.
4. Check deployment logs to see whether production was scheduled to apply it yet.
5. Check whether changeset 003 depends on earlier migrations.
6. Run status --verbose on production with the planned filters.
7. Run update-sql and inspect the SQL before deploying.
8. Verify on a representative test environment.
9. Execute only after approval.

Never copy history rows directly from staging to production. DATABASECHANGELOG is the management state of the target database itself, not a data file to sync manually.

## 23. Practice exercise: observing history before and after update

**Context:** A PostgreSQL database dedicated to learning, without a **training_orders** table yet. The project uses Liquibase to manage two changesets.

Illustrative changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "practice-001-create-orders"
      author: "training-team"
      dbms: postgresql
      changes:
        - createTable:
            tableName: training_orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_status
                  type: varchar(24)
      rollback:
        - dropTable:
            tableName: training_orders

  - changeSet:
      id: "practice-002-add-order-index"
      author: "training-team"
      dbms: postgresql
      changes:
        - createIndex:
            tableName: training_orders
            indexName: idx_training_orders_status
            columns:
              - column:
                  name: order_status
      rollback:
        - dropIndex:
            tableName: training_orders
            indexName: idx_training_orders_status
~~~

**Conditions:** run only on an authorized test database; confirm no object named **training_orders** exists, and ensure appropriate CREATE/INDEX/DROP privileges.

### 23.1. Step 1: check initial state

~~~bash
liquibase history
liquibase --changelog-file=db/changelog/training.yaml status --verbose
~~~

Record:

- Which changesets are already in history.
- Whether the two practice changesets are pending.
- Which database and metadata schema you are connected to.

If the database has used Liquibase before, history may contain other changesets; it does not need to be completely empty.

### 23.2. Step 2: validate and inspect SQL before running

~~~bash
liquibase --changelog-file=db/changelog/training.yaml validate
liquibase --changelog-file=db/changelog/training.yaml update-sql
~~~

Confirm that the table-creation SQL appears before the index-creation SQL. If unexpected changesets appear, do not proceed with update.

### 23.3. Step 3: execute on the test database

~~~bash
liquibase --changelog-file=db/changelog/training.yaml update
~~~

After the command completes, run:

~~~bash
liquibase history
liquibase --changelog-file=db/changelog/training.yaml status --verbose
~~~

Expected: Liquibase has recorded the two practice changesets; if they are no longer pending, status will reflect that accordingly.

### 23.4. Step 4: cross-check DATABASECHANGELOG

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
WHERE AUTHOR = 'training-team'
  AND ID IN (
      'practice-001-create-orders',
      'practice-002-add-order-index'
  )
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Record identity, EXECTYPE, and DEPLOYMENT_ID. If the metadata schema differs, adjust the table name accordingly. Then verify that the table and index actually exist via the PostgreSQL catalog.

### 23.5. Step 5: re-run history, do not re-run SQL arbitrarily

When running update again with the same changelog and conditions, the two recorded changesets normally do not re-execute. Use history and status to observe.

If time permits in the test environment, learners can design a rollback exercise to a verified point and observe how DATABASECHANGELOG changes. **Do not run rollback on production and do not test on tables containing data you need to keep.**

### 23.6. Learning outcomes to record

- Before update: which changesets were pending?
- After update: which changesets did history record?
- Did EXECTYPE match expectations?
- Was there a deployment ID grouping the two changesets?
- Did the changelog artifact, history, and actual schema match?
- If a changeset is rolled back, does history remain a complete record of every past event?

## 24. Advanced exercise: investigating misleading history

**Simulated scenario:** on staging, history shows:

~~~text
ID       = 004-add-customer-status
AUTHOR   = customer-team
FILENAME = db/changelog/customer/004-status.yaml
EXECTYPE = MARK_RAN
~~~

Meanwhile, the **customer** table does not have a **status** column.

### Questions

1. Can you conclude the migration created the column successfully?
2. What details should you inspect in the changelog and precondition?
3. Should you edit EXECTYPE to EXECUTED or delete the history row?
4. How should you handle bringing the database to the right state?

### Explanation guide

**You cannot conclude the column was created.** MARK_RAN can mean Liquibase marked the changeset under a policy without running the modifying part. You must inspect which condition triggered MARK_RAN and why metadata/schema do not match.

Do not edit DATABASECHANGELOG directly. First compare the artifact, catalog, and prior deployments; then design a repair step tested on a database copy, with proper approval.

This is a classic example of the difference between **Liquibase-managed history** and **actual schema/data state**.

## 25. Self-check questions

**1. How do history and status --verbose differ?**

History shows the changesets Liquibase has recorded on the database; status helps identify changesets still pending application within the current changelog and filters.

**2. Is the history command a way to deploy pending changesets?**

No. History is for viewing history; update is the operation that applies changes.

**3. Why must you confirm the JDBC URL before reading history?**

Because history reflects the connected database. A wrong URL can produce well-formatted output that belongs to the wrong environment entirely.

**4. Does an EXECTYPE=MARK_RAN row prove SQL executed?**

No. It can be recorded without executing the changes inside.

**5. Are two entries with the same ID and author but different FILENAME necessarily the same changeset?**

No. Liquibase typically includes the changelog path or logicalFilePath in the identifier.

**6. Why is DATABASECHANGELOG not an immutable audit log?**

Because rollbacks can remove records, and re-runnable changesets can update metadata. It represents Liquibase's current managed state, not necessarily every historical event.

**7. History has an EXECUTED record, yet the index is missing—what could have happened?**

The index may have been dropped manually, altered by another migration, or the operator may be inspecting the wrong database/schema. Inspect the catalog and logs.

**8. Does DEPLOYMENT_ID replace an application's release ID?**

No. Deployment ID groups changes recorded by Liquibase, whereas an application release can include many other steps and artifacts.

**9. Does history prove which SQL will run on the next update?**

No. You must use status and update-sql with the appropriate changelog and filters.

**10. If history lacks changeset X, is it certain X has never touched the database?**

No. It may have been rolled back or failed after partial DDL committed.

**11. Is a tag a backup?**

No. A tag is a historical milestone; recovering data requires an appropriate rollback, backup, or forward-fix strategy.

**12. Why should you store the artifact/commit hash in CI/CD reports?**

Because history does not store the full SQL definitions used for each deployment; the artifact lets you cross-check exact changes.

## 26. Checklist for using history in production operations

- [ ] Confirmed host, database, schema, and connection account.
- [ ] Confirmed the location/name of DATABASECHANGELOG used by Liquibase.
- [ ] Used history to view deployed state, never update for observation.
- [ ] Clearly distinguished history from status, validate, and update-sql.
- [ ] Used controlled SELECT queries without manually editing metadata.
- [ ] Matched ID, AUTHOR, and FILENAME/logicalFilePath, not just ID.
- [ ] Interpreted EXECTYPE accurately, especially MARK_RAN and RERAN.
- [ ] Did not treat DATEEXECUTED as changeset creation date or immutable proof of every run.
- [ ] Reviewed DEPLOYMENT_ID alongside pipeline run ID and released artifacts.
- [ ] Distinguished TAG from labels and backups.
- [ ] Did not treat checksums as a full schema snapshot.
- [ ] Understood that rollback can alter DATABASECHANGELOG rows.
- [ ] Checked for partial DDL execution whenever history lacks an expected changeset.
- [ ] Compared identities, filters, and actual schemas when environments differ.
- [ ] Ran status and update-sql before applying new migrations.
- [ ] Verified catalog and data after critical changesets.
- [ ] Archived CI/CD logs and artifacts appropriately to audit each deployment.
- [ ] Protected secrets and restricted read access to history logs.
- [ ] Never used history as an excuse to arbitrarily alter DATABASECHANGELOGLOCK.
- [ ] Investigated, tested fixes for, and approved any discrepancy between history and schema.

**Conclusion:** The **liquibase history** command is the foundational tool for reviewing which changesets Liquibase has recorded on the **exact target database**. By understanding **DATABASECHANGELOG**, EXECTYPE, FILENAME, checksums, tags, and deployment IDs, operators can reconcile releases and spot drift across environments. Nevertheless, history reflects **Liquibase-managed historical state**, not an immutable audit log or complete proof of schema correctness. A trustworthy verification workflow must combine **history + status/update-sql + changelog artifacts + real schema/data checks**, especially after rollbacks, reruns, or failed migrations.
