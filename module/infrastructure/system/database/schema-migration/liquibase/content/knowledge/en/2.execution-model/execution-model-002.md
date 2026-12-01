# Role and Structure of the DATABASECHANGELOG Table

In Liquibase, the changelog describes the changes to be applied to a database, while the **DATABASECHANGELOG** table records the changesets that Liquibase has processed on that specific database. It serves as the deployment ledger that helps Liquibase know which changes have been executed, verify changeset consistency, and provide history for managing subsequent updates.

This lesson belongs to the **Execution Model** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. This module equips learners to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history, while practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

After this lesson, you will be able to explain the role of DATABASECHANGELOG, identify the key that uniquely identifies a changeset, read the important columns, understand how Liquibase uses the table during an update, and investigate scenarios where migrations re-run or are rejected due to checksum mismatches.

## 1. What is DATABASECHANGELOG?

DATABASECHANGELOG is a metadata table managed by Liquibase in the target database. By default, Liquibase uses the table name **DATABASECHANGELOG**; both the table name and the schema storing it can be configured to match system conventions.

Each row in the table represents a changeset that Liquibase has recorded as executed or marked as run. This row indicates which changelog the changeset belongs to, who the author is, when it was processed, in what order, what the execution outcome was, and what checksum is currently stored.

Three components should be distinguished:

- **Changelog** is the versioned definition in source code, typically written in YAML, XML, JSON, or SQL formatted changelog. It describes the changes to apply.
- **Changeset** is the identifiable unit of change, typically comprising **id**, **author**, and the change content. Liquibase uses the changeset as the tracking unit in history.
- **DATABASECHANGELOG** is the table in the target database storing the state and metadata of processed changesets.

Therefore, DATABASECHANGELOG does not contain the full changelog definitions, nor is it a copy of the current schema. It is the history ledger against which Liquibase reconciles the supplied changelog.

For example, a development team has the following changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-01-001
      author: db-team
      comment: Create table storing order information
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_code
                  type: varchar(50)
                  constraints:
                    nullable: false
~~~

When Liquibase successfully executes this changeset on a database, it records the changeset's identity and execution details in DATABASECHANGELOG. On the next update with the same changelog, Liquibase reads the history to know this changeset has already been processed.

## 2. Changeset Identity and Primary Key

A changeset is identified by the combination of three values:

1. **ID**: the identifier assigned by the changelog author.
2. **AUTHOR**: the author name or identifier declared in the changeset.
3. **FILENAME**: the changelog path Liquibase uses to identify the source containing the changeset.

These three values combine to form the primary key of DATABASECHANGELOG. Thus, ID alone is not sufficient to uniquely identify a changeset across the entire system.

For example, two changesets can share **id: 001** if they have different **author** or **filename** values. Conversely, if all three values match, Liquibase treats them as the same known changeset.

### Why Does FILENAME Matter?

Suppose a changeset was deployed from **db/changelog/releases/001-create-orders.yaml**. Later, the team moves the file to **db/changelog/archive/001-create-orders.yaml**. If the path recorded by Liquibase changes, the identity tuple may change. Liquibase could treat the changeset at the new location as a different changeset and attempt to execute it again.

To keep the identity stable when reorganizing directories, declare an appropriate **logicalFilePath** from the outset or preserve the logical value already used across environments. When changing the path of a deployed changelog, inspect how Liquibase currently records FILENAME in DATABASECHANGELOG and plan a verified migration.

Do not arbitrarily change the **id**, **author**, or logical path of a released changeset. Those values are part of its historical identity.

## 3. Key Columns in DATABASECHANGELOG

The exact set of columns and data types can vary by Liquibase version and database management system. Therefore, inspect the actual table structure in your running database when writing queries or audit tools. Common columns include:

| Column | Role |
|---|---|
| **ID** | Changeset identifier as declared in the changelog. |
| **AUTHOR** | Author or identifier of the changeset creator. |
| **FILENAME** | Changelog path used in the changeset identity. |
| **DATEEXECUTED** | Timestamp when Liquibase recorded the changeset as processed. |
| **ORDEREXECUTED** | Execution order recorded by Liquibase in deployment history. |
| **EXECTYPE** | Execution outcome type, commonly EXECUTED, RERAN, and MARK_RAN. |
| **MD5SUM** | Checksum stored by Liquibase to detect changeset content modifications. |
| **DESCRIPTION** | Short description generated by Liquibase from the change types in the changeset. |
| **COMMENTS** | Comment text declared for the changeset, if present. |
| **TAG** | Label marking a milestone in history, typically used with tag and rollback-by-tag operations. |
| **LIQUIBASE** | Liquibase version that recorded the changeset processing. |
| **CONTEXTS** | Context information associated with the changeset deployment. |
| **LABELS** | Label information associated with the changeset deployment. |
| **DEPLOYMENT_ID** | Value used to group changesets belonging to the same deployment run. |

### 3.1. Identity Column Group

**ID**, **AUTHOR**, and **FILENAME** answer the question: Which changeset is Liquibase tracking?

When investigating an unexpectedly re-executed changeset, cross-check all three columns. Filtering by ID alone can lead to false conclusions if multiple files use the same ID value.

### 3.2. Time and Order Column Group

**DATEEXECUTED** shows when the record was written. **ORDEREXECUTED** shows the order Liquibase recorded during deployment. Combining these two columns helps trace history and determine the sequence of changes within an update.

Do not treat ORDEREXECUTED as a global sequence number across all environments. Each database has its own deployment history; timestamps and order may differ due to release schedules, selected contexts, or environment-specific deployment runs.

### 3.3. EXECTYPE: How Was the Changeset Processed?

Some common values:

- **EXECUTED**: the changeset was executed and recorded.
- **RERAN**: the changeset was re-executed, for example due to **runOnChange** or **runAlways** configuration.
- **MARK_RAN**: Liquibase marked the changeset as run without executing its changes during that run. This commonly relates to a precondition with **onFail: MARK_RAN**.

When you see MARK_RAN, never assume the schema creation or alteration statements in the changeset actually ran. Inspect the preconditions and database state at deployment time to understand why Liquibase marked it that way.

### 3.4. MD5SUM: Changeset Checksum

**MD5SUM** stores the checksum Liquibase calculates from the changeset content using Liquibase's checksum mechanism. Although the column name contains MD5, it is a content-change detection mechanism for migration management, not a security signature for verifying authorship or protecting data against tampering.

When an already-run changeset has its content edited, the checksum computed from the current changelog may differ from the stored value. Liquibase uses this discrepancy to detect unexpected edits and can reject the update.

The checksum can be cleared or reset in certain administrative operations such as **clear-checksums**; Liquibase will recompute it during the next update. Do not use this operation as a way to arbitrarily bypass checksum errors.

### 3.5. Auxiliary Columns

**DESCRIPTION** and **COMMENTS** make history easier for humans to read. **LIQUIBASE** supports tool-version traceability. **CONTEXTS** and **LABELS** provide deployment context, which is useful when a changelog contains changesets targeting only specific environments or database groups.

**TAG** marks a historical milestone to support rollback-by-tag workflows. **DEPLOYMENT_ID** groups changesets processed in the same deployment run, making it convenient to correlate CI/CD logs with database history.

Auxiliary columns do not replace the three identity columns. When querying for a specific changeset, always start with **ID**, **AUTHOR**, and **FILENAME**.

## 4. How Liquibase Uses DATABASECHANGELOG During an Update

At a high level, the update process proceeds as follows:

1. Liquibase reads the root changelog and included changelogs to build the list of changesets to evaluate.
2. Liquibase connects to the target database and uses the DATABASECHANGELOG table to look up history. If the tracking table does not yet exist, Liquibase creates it according to configuration and database capabilities.
3. For each changeset, Liquibase matches the **ID**, **AUTHOR**, and **FILENAME** tuple against history.
4. Liquibase evaluates additional applicability conditions such as contexts, labels, preconditions, and execution control attributes.
5. Changesets not yet recorded and meeting eligibility criteria are executed. After successful processing, Liquibase writes the changeset metadata into DATABASECHANGELOG.
6. On subsequent updates, already-recorded changesets are typically skipped. New changesets or those configured to re-run are processed according to their respective rules.

This mechanism allows the update command to be run repeatedly in deployment workflows without reapplying every migration from the beginning.

### Example of First Run and Subsequent Runs

Suppose a changelog has three changesets:

- **001**: create the **orders** table.
- **002**: add the **created_at** column.
- **003**: create an index on **orders.order_code**.

On the first update, if all three changesets are valid and execute successfully, DATABASECHANGELOG will contain three corresponding rows. On the next update, if nothing changed in the changelog and no changeset is configured to re-run, Liquibase recognizes all three rows and does not re-execute those three changesets.

When changeset **004** is added, Liquibase finds the three existing changesets in history and only needs to evaluate the new changeset and its applicability conditions. If an older changeset's content was modified, checksums help Liquibase detect that edit.

### Role of Preconditions

Preconditions check conditions before Liquibase executes a changeset or changelog. For example, a changeset may only apply when the target table does not yet exist.

How a failed condition is handled depends on the **onFail** or **onError** configuration. With **MARK_RAN**, Liquibase records the changeset as run with the corresponding EXECTYPE, even though the changes inside the changeset were not executed during that run. With choices like **HALT** or **CONTINUE**, the execution flow behaves differently.

Therefore, when reconciling DATABASECHANGELOG with the actual schema, also inspect the preconditions. A MARK_RAN row reflects Liquibase's decision under the declared policy; it does not prove that every statement in the changeset was executed.

## 5. Relationship Between DATABASECHANGELOG and Checksums

Checksums help detect modifications to already-deployed changesets. A key operational rule is: released and deployed changesets should be treated as immutable. When schema or data changes are needed, create a new changeset describing the next increment.

For example, changeset **001** already created the **orders** table in production. If you directly edit changeset **001** to add a **status** column, the checksum can change and Liquibase will detect that the current content differs from what was recorded. The safe approach is to create changeset **004** to add the **status** column.

Several attributes and operations affect how checksums are checked:

- **runOnChange**: allows re-running a changeset when its checksum changes. Usually suitable for objects whose entire definition can be replaced, such as certain views or procedures.
- **runAlways**: requires the changeset to execute on every eligible update. Only use when repeated execution has been designed to be safe.
- **validCheckSum**: declares an accepted checksum when there is a clearly controlled reason. Document the rationale and approval process.
- **clear-checksums**: clears stored checksums so Liquibase recalculates them on the next update. This command is not a fix for a broken migration and does not automatically re-run all old changesets.

Do not use runOnChange, runAlways, validCheckSum, or clear-checksums merely to force a pipeline past an error. Before choosing a remediation, identify which environments have already run the changeset, what content changed, and whether the actual database still aligns with the changelog.

## 6. DATABASECHANGELOG and Multi-Environment Deployment History

Each environment has its own target database and its own DATABASECHANGELOG history. Development, test, staging, and production may have different deployment timestamps, execution orders, and sets of applied changesets.

When comparing environments, cross-check:

- The changeset identifier tuple consisting of **ID**, **AUTHOR**, and **FILENAME**.
- Missing changesets or those appearing differently across environments.
- **EXECTYPE** and checksum for changesets under investigation.
- Contexts, labels, and preconditions used during deployment.
- **DATEEXECUTED**, **ORDEREXECUTED**, and **DEPLOYMENT_ID** to correlate with release logs.

Timestamps or ORDEREXECUTED do not need to be identical across environments. What matters is whether the migration state matches the release strategy and desired schema.

Use the same version-controlled changelog from Git or a release artifact to deploy across environments. If each environment receives a different changelog version, comparing checksums and history becomes unreliable.

Never manually copy DATABASECHANGELOG rows from one environment to another to make histories look identical. Doing so can trick Liquibase into believing a changeset ran when the target database lacks the corresponding change, or mask schema drift.

## 7. Inspecting DATABASECHANGELOG with SQL

You can read the table with read-only queries to inspect history. Depending on the database, schema, and table naming, add the appropriate schema qualifier or identifier quoting rules.

List history:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    DESCRIPTION,
    DEPLOYMENT_ID
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Find a changeset by identity:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '2026-11-01-001'
  AND AUTHOR = 'db-team'
  AND FILENAME = 'db/changelog/releases/001-create-orders.yaml';
~~~

Count recorded changesets:

~~~sql
SELECT COUNT(*) AS changeset_count
FROM DATABASECHANGELOG;
~~~

Example illustrating a row of data:

| Column | Example Value |
|---|---|
| **ID** | **2026-11-01-001** |
| **AUTHOR** | **db-team** |
| **FILENAME** | **db/changelog/releases/001-create-orders.yaml** |
| **DATEEXECUTED** | **2026-11-01 09:15:00** |
| **ORDEREXECUTED** | **1** |
| **EXECTYPE** | **EXECUTED** |
| **MD5SUM** | Checksum generated by Liquibase |
| **DESCRIPTION** | **createTable tableName=orders** |
| **DEPLOYMENT_ID** | Identifier of the corresponding deployment run |

These values merely illustrate how to read the table. Data types, timestamp formats, checksum values, and columns may differ in an actual database.

When investigating, combine these queries with the changelog from the exact deployed artifact version and Liquibase logs. DATABASECHANGELOG tells you what Liquibase recorded; it does not by itself prove that the current schema was not manually altered afterward.

## 8. How Does DATABASECHANGELOG Differ from DATABASECHANGELOGLOCK?

Liquibase also manages the **DATABASECHANGELOGLOCK** table. The two tables serve different purposes:

| Table | Purpose |
|---|---|
| **DATABASECHANGELOG** | Stores history and metadata of processed changesets. |
| **DATABASECHANGELOGLOCK** | Coordinates locking to prevent multiple Liquibase processes from executing migrations on the same database at the same time. |

DATABASECHANGELOG answers the question "Which changesets have been recorded?". DATABASECHANGELOGLOCK answers the question "Is any Liquibase process currently holding the right to execute migrations?".

If a deployment reports an active lock, check running migration processes and pipeline logs first. Only release the lock via the appropriate Liquibase command after confirming no legitimate process is still running. Do not delete or alter data in either table via uncontrolled manual operations.

## 9. Integration with Spring Boot and CI/CD

In a Spring Boot application, Liquibase can run on application startup when the dependency and configuration are enabled. DATABASECHANGELOG still resides in the database Liquibase connects to; Spring Boot provides configuration for the changelog, schema, and table names depending on the version in use.

Illustrative YAML configuration example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    database-change-log-table: DATABASECHANGELOG
    database-change-log-lock-table: DATABASECHANGELOGLOCK
~~~

The default table names are usually sufficient. Reconfigure them only when required by schema isolation, permissions, naming conventions, or conflict avoidance with another system. Verify that the configuration properties exist in your Spring Boot version.

In CI/CD, a migration step can be structured as follows:

1. Validate the changelog and checksums using appropriate validation steps.
2. Generate planned SQL, for example with **update-sql**, to review changes before applying them.
3. Deploy with **update** against the right database and the approved artifact.
4. Collect deployment logs, history outcomes, and deployment identifiers for traceability.
5. Verify the schema or application behavior after migration.

DATABASECHANGELOG supports post-deployment verification: operations teams can confirm which changesets were recorded, their execution timestamps, and the associated deployment run. Pipeline database access should follow the principle of least privilege; the migration account needs appropriate permissions for Liquibase to manage both the history tables and the target schema.

## 10. How Does DATABASECHANGELOG Support Rollback?

DATABASECHANGELOG is a vital input so Liquibase knows which changesets have been recorded and can be considered during a rollback. However, this table does not store complete rollback statements or full inverse migration definitions. Liquibase needs the changelog and corresponding rollback configuration to determine what actions to perform.

When a rollback succeeds, Liquibase updates history to reflect the rolled-back changesets; rows corresponding to rolled-back changesets are removed from history according to the rollback command's mechanism. If tags are used, the TAG column helps mark milestones for selecting rollback scope.

Because rollbacks can cause data loss or impact the application, you must:

- Confirm that changesets have suitable automatic or custom rollbacks.
- Preview rollback SQL when supported by your workflow and Liquibase version.
- Back up data and verify recovery capability before risky operations.
- Practice rollbacks in a test environment with data and structure close to production.
- Reconcile the schema, data, and DATABASECHANGELOG after a rollback.

Do not delete rows from DATABASECHANGELOG via SQL to simulate a rollback. If you only delete the row without reversing the schema or data changes, the next update may re-run the changeset against a database that is already in an unexpected state.

## 11. Common Scenarios and Investigation Approaches

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Old changeset re-runs after moving a file | FILENAME changed, altering the changeset identity | Compare full ID, AUTHOR, and FILENAME; inspect logicalFilePath and changelog includes. |
| Update halts due to checksum mismatch | Content of a deployed changeset was edited, or checksum needs intentional handling | Compare the changelog against the released artifact; prefer creating a new changeset. Only accept or recalculate checksums under controlled procedures. |
| Changeset does not execute | Changeset is already in history, context/label does not match, or precondition chose to skip | Check identity, context/label configuration, preconditions, and EXECTYPE. |
| MARK_RAN row exists but changes are absent | A precondition may have marked the changeset as run without executing its content | Read onFail/onError, inspect the condition at deployment time, and verify actual schema state. |
| No history row exists, yet the database has partial changes | A prior run may have failed after some operations modified the database; transaction rollback depends on the database and configuration | Correlate logs, schema, and actual data. Do not conclude anything solely from the absence of a row in DATABASECHANGELOG. |
| Pipeline reports lock is currently held | Another Liquibase process is running or a stale lock remains after a crash | Inspect DATABASECHANGELOGLOCK, logs, and running processes; release the lock only after confirming it is safe. |
| Environments have differing histories | Release schedules, contexts, labels, or deployed artifacts differ | Compare changeset identity tuples and checksums; cross-check artifacts and deployment logs per environment. |

One important note: the absence of a row in DATABASECHANGELOG does not always prove the database was untouched. Some database engines have DDL statements that do not roll back like regular transactions, and a changeset may be configured with **runInTransaction: false**. If a run fails mid-way, inspect the actual database state before deciding to re-run or create a corrective migration.

## 12. Good Operational Practices

- Treat released changesets as immutable; add further changes via new changesets.
- Use clear IDs, stable AUTHOR values, and deliberate changelog paths.
- Set an appropriate logicalFilePath if you need the ability to move files while preserving historical identity.
- Use preconditions to validate critical assumptions before modifying schema or data.
- Enable runOnChange or runAlways only when you fully understand the impact of re-execution.
- Keep changelogs and Liquibase configuration under version control; deploy the same artifact across environments.
- Use read-only SQL or Liquibase commands to inspect history; avoid directly updating, inserting, or deleting rows in DATABASECHANGELOG.
- When discrepancies arise, compare history against the released changelog, deployment logs, and actual schema.
- Document the rationale for all administrative actions involving checksums, tags, rollbacks, or lock releases.

## 13. Self-Check Knowledge Review

**Scenario 1:** Two changesets have the same ID in two different changelog files. Does Liquibase treat them as the same changeset?

**Hint:** Check both AUTHOR and FILENAME. Changeset identity is based on the combination of all three values: ID, AUTHOR, and FILENAME.

**Scenario 2:** A changeset has EXECTYPE = MARK_RAN. Can you conclude that the table-creation statement in the changeset ran?

**Hint:** No. Check the preconditions and the onFail or onError policy; MARK_RAN can record a changeset without executing its change content.

**Scenario 3:** The pipeline reports a checksum mismatch in production after an old changeset was edited. Where should remediation begin?

**Hint:** Identify the deployed artifact and what changeset content was modified. Normally, revert the old changeset to its released content and create a new changeset for the subsequent change. Do not clear checksums just to ignore the warning.

**Scenario 4:** DATABASECHANGELOG in staging and production have the same changesets, but different DATEEXECUTED values. Is this an error?

**Hint:** Not necessarily. Each environment has its own deployment schedule. Compare identities, checksums, execution outcomes, and schema states according to your release strategy.

Once you can read DATABASECHANGELOG accurately and map each row back to its changeset in the changelog, you have the foundation to explain how Liquibase tracks migrations, investigate checksum incidents, reconcile multiple environments, and control rollbacks in your release process.
