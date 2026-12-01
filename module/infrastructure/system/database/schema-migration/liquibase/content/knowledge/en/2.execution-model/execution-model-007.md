# Distinguishing Deployment History from Actual Database Structure

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. In operations, you must distinguish two questions: **Which changesets has Liquibase recorded as deployed?** and **Which objects, structures, and data actually exist in the current database?** The two answers normally align after a successful deployment, yet they are produced and verified by different mechanisms.

This distinction prevents drawing false conclusions from the status command, handles manual changes properly, guides recovery after mid-run migration failures, and keeps development, testing, staging, and production environments consistent.

## 1. Four Layers of Information to Observe

Migration state can be observed across four independent layers:

| Layer | Information Source | Question Answered | What It Cannot Prove Alone |
|---|---|---|---|
| Desired state | Changelog in source control | What does the team intend to change? | Whether changes have run on a database |
| Execution history | **DATABASECHANGELOG** table | Which changesets has Liquibase recorded as run or marked as run? | Whether the current schema still matches the changeset's outcome |
| Actual structure | Database catalog/metadata | Which tables, columns, keys, indexes, views, sequences, etc. currently exist? | Whether those objects were created by Liquibase, a DBA, or an application |
| Operational state | Logs, permissions, connections, app config, and data | Can the application use the database as expected? | Migration history alone cannot confirm the application works properly |

### 1.1. Changelog Describes the Desired State

The changelog is the collection of changesets managed alongside source code. Each changeset describes a change with a specific identity, author, and content—such as adding a column, creating an index, altering a constraint, or transforming data.

Example changeset in an SQL formatted changelog:

~~~sql
--liquibase formatted sql
--changeset team-database:2026-11-19-01-add-orders-status
ALTER TABLE orders ADD COLUMN status VARCHAR(20) DEFAULT 'PENDING';
--rollback ALTER TABLE orders DROP COLUMN status;
~~~

This changelog snippet expresses the intent to add the **status** column. It does not prove the column has been created in every database. An environment may not have run the changeset yet, may have excluded it via context or label, or may have encountered an error during execution.

### 1.2. DATABASECHANGELOG Is the Execution Ledger

Liquibase uses the **DATABASECHANGELOG** table to store changeset history per database. This table typically contains information such as:

- **ID**, **AUTHOR**, **FILENAME**: the changeset identity Liquibase uses for recognition.
- **DATEEXECUTED**, **ORDEREXECUTED**: recorded execution timestamp and order.
- **EXECTYPE**: recorded execution type, such as **EXECUTED**, **RERAN**, or **MARK_RAN**.
- **MD5SUM**: checksum of the changeset at the time it was recorded.
- **DEPLOYMENT_ID**: deployment batch identifier in Liquibase versions that support this field.

Liquibase reconciles changeset identities in the changelog against records in this table to determine which changesets remain pending. Therefore, **DATABASECHANGELOG** is a history managed by Liquibase, not a complete snapshot of the schema.

If a row records the changeset that added **orders.status**, that row tells you Liquibase recorded that execution. It does not continuously poll the catalog to guarantee the column still exists months later.

The **DATABASECHANGELOGLOCK** table serves a different role: managing a lock to prevent multiple Liquibase processes from updating the same database at the same time. A lock record is not proof that the schema is valid or that a migration completed.

### 1.3. Actual Schema Resides in the Database

The actual structure lives in the database management system's catalog and metadata. When verification is needed, inspect the target database directly: tables and columns, data types, nullability, defaults, primary keys, foreign keys, constraints, indexes, views, sequences, triggers, and related objects.

Actual structure can change after the most recent migration due to direct DBA edits, scripts outside Liquibase, manual actions, backup restores, deployments of other applications, or a migration that failed after executing partial DDL.

Data can also change after a migration. A data-transformation changeset may have run successfully, while records continue to be updated by the application. Thus, migration history is not a snapshot of current data.

## 2. How Does Liquibase Determine Deployed Changesets?

For each changeset, Liquibase relies on the identity tuple of **id**, **author**, and changelog path (**filename**, controllable via **logicalFilePath**). When running **update**, Liquibase reads the changelog, queries history in **DATABASECHANGELOG**, applies the relevant filters, and executes eligible unrecorded changesets.

Several factors influence the execution decision:

- **Identity and path:** moving a file can alter how Liquibase identifies a changeset unless a stable logical path is maintained. Manage changelog relocations deliberately.
- **Checksum:** Liquibase computes checksums to detect if changeset content changed compared to the prior record. Checksums enforce history consistency; they are not a checksum of the entire database schema.
- **runOnChange:** allows re-running a changeset when its content changes per Liquibase rules. This is typically suitable for replaceable objects like views or stored procedures after assessing impact.
- **runAlways:** requires the changeset to run on every matching update. History may reflect the re-execution, yet that still does not prove every object in the database is right.
- **Context and label:** restrict which changesets are selected in a deployment. Two environments using the same changelog with different context/label arguments can have different sets of executed changesets.
- **DBMS and preconditions:** engine conditions, database state, or metadata checks can cause a changeset to halt, warn, skip, or be marked as run depending on configuration.

Key point: Liquibase uses history to decide which changesets need to run. That mechanism is not equivalent to comparing the entire actual schema on every **update**.

## 3. Cases Where History and Schema Do Not Match

| History in DATABASECHANGELOG | Actual Structure | Possible Cause | Consequence |
|---|---|---|---|
| Changeset not recorded | Change does not exist yet | Not yet deployed, or filtered out by context/label | status may list the changeset as pending |
| Changeset recorded | Object still exists accurately | Normal migration run | History and schema are consistent for that change |
| Changeset recorded | Object was modified or dropped | Manual DBA edit, external script, or operational action | status may report no pending changes even though the schema drifted |
| Changeset not recorded | Partial change appeared | DDL executed partway before failure, or manual change | Next update may fail because the object already exists |
| Changeset has MARK_RAN | Change payload was not run by that changeset | Precondition chose MARK_RAN or history sync operation | History appears complete, yet schema conditions must be verified separately |
| History copied without copying corresponding schema | Schema does not match history | Restored or copied only the history table | Liquibase may skip changes that the actual database still lacks |

### Example A: History Says Executed, Yet the Column Was Dropped

The changeset adding **orders.status** ran successfully and has a matching row in **DATABASECHANGELOG**. Later, an operator runs a manual SQL command to drop the column.

When running **liquibase status**, Liquibase will not list the add-column changeset as pending because it is already in history. **liquibase validate** may also succeed because the changelog and checksum remain valid. However, querying the catalog or comparing schemas will reveal that the **status** column is missing.

The proper resolution is to inspect the target database and why the column was dropped, assess application and data impact, and then create a controlled corrective migration if needed. Do not arbitrarily delete history rows to force Liquibase to re-run the old changeset: doing so can alter deployment identity, fail where other objects still exist, or trigger unsafe repeated effects.

### Example B: DDL Ran Partially, Yet History Was Not Recorded

A changeset contains multiple DDL statements. The first statement creates a table successfully; the second statement fails due to missing privileges. Depending on the DBMS and transaction boundaries, the first change may persist even though the changeset was not recorded as complete in **DATABASECHANGELOG**.

On the next run, Liquibase sees the changeset is absent from history and attempts to run it again. The create-table statement can fail because the table already exists. In that case, looking only at **status** is insufficient to decide whether re-running is safe.

You must check the failed run's logs, the state of each database object, transaction behavior, and the DBMS's rollback capabilities. Once you identify exactly what was applied, choose a verifiable recovery plan or corrective migration. Do not mark the changeset as run just to make the pending item vanish.

## 4. Choosing the Right Tool for the Question

Each Liquibase command provides a different kind of evidence:

| Tool/Command | Primary Evidence | Do Not Use It to Conclude |
|---|---|---|
| **status --verbose** | Changesets pending under current changelog, filters, and history | Actual schema strictly matches changelog |
| **history** | Changesets recorded in deployment history | All objects remain intact |
| **validate** | Changelog validity and checks such as checksums | Database has no schema drift |
| **update-sql** | SQL Liquibase plans to execute for selected changesets | SQL will definitely succeed or has already run |
| **update** | Executes eligible changesets and records history | No manual changes exist anywhere in the database |
| **diff** | Differences between reference and target databases across supported/selected objects | Both databases match in all data, permissions, and app behavior |
| **diff-changelog** | Proposed changelog generated from detected differences | Ready to deploy immediately without review |
| **snapshot** | Schema metadata snapshot at the moment taken | Full deployment history or data state |

### 4.1. Checking History and Pending Changesets

You can start with:

~~~bash
liquibase status --verbose
liquibase history
liquibase validate
~~~

Interpret each output accurately:

- **status** answers which changesets Liquibase still sees as unrecorded under the active filters.
- **history** shows deployments stored in the history table.
- **validate** checks the changelog and Liquibase validation constraints, including checksums where applicable.

These three commands are useful for checking the migration workflow, but they do not replace comparing the schema on the target database.

### 4.2. Previewing SQL Before Execution

~~~bash
liquibase update-sql
~~~

The output lets you review the statements Liquibase intends to send to the database. This is a vital CI/CD check, especially for dropping columns, changing data types, building large indexes, or transforming data.

Generated SQL can vary by DBMS, schema configuration, context, label, and database history state. Reading the SQL does not verify execution privileges, locks, runtime duration, or actual execution outcomes.

### 4.3. Comparing Actual Structure

When you need to answer whether a target database matches a reference source, use **diff** with the proper configured reference and target. The reference source can be a baseline database or an appropriate snapshot.

~~~bash
liquibase diff
~~~

Carefully verify comparison direction, connections, catalog/schema, object types, and selected scope. To generate a proposed migration from detected differences:

~~~bash
liquibase diff-changelog
~~~

An auto-generated changelog is only an input for review. The owner must verify dependency ordering, existing data, compatibility, deployment safety, and rollback. A diff tool does not fully understand the business semantics of every change.

Schema diffs generally focus on metadata for supported object types. Do not assume it compares all data, access permissions, runtime configuration, extensions, or application behavior. For data verification requirements, design reconciliation queries, row counts, business-key checks, data checksums, or dedicated validation tools.

## 5. Operations That Make History Look Clean While Masking Drift

### changelogSync

**changelogSync** records matching changesets as run without executing their change payloads. It can be helpful when adopting a legacy database whose schema already matches a new changelog, after thorough inventory and verification.

If used on a database lacking the right structure, history advances while the schema is not created. Future **update** runs will skip the synced changesets. Therefore, use this operation only within a baseline/adoption workflow backed by reconciliation evidence and approval.

### Preconditions with MARK_RAN

Preconditions check conditions before running a changeset. Configuring **onFail: MARK_RAN** instructs Liquibase to mark a changeset as run when the condition fails. This is useful in some existing-state adoption flows, yet you must ensure the failed condition genuinely means the change was already applied equivalently.

If a precondition checks only part of a structure, or the condition is not strict enough, **MARK_RAN** can hide the fact that the database lacks other details. Document the rationale, verify all postconditions, and save evidence before using it.

### clear-checksums

**clear-checksums** clears stored checksums so Liquibase recalculates them on the next update. This command may be needed in certain controlled checksum-management cases, but it does not repair schemas, restore changesets, or resolve drift. Never use it as the default response to unexpected checksums; first investigate why the changelog changed.

### Rollback

Rollback uses the changeset's rollback logic or configured tag/date/count rollback mechanisms. It reverses changes that Liquibase can handle according to the corresponding definition. Rollback does not automatically detect and undo manual edits, nor does it guarantee recovery of lost data if an operation is irreversible.

Before rolling back, verify the exact target database, tag or changeset scope, rollback SQL content, data impact, and recovery capability. For data-destructive changes, ensure verified backups or recovery plans are in place.

## 6. Workflow for Verifying a Deployment

A deployment workflow can be organized into the following steps:

1. **Lock down inputs:** confirm changelog version, target database, schema/catalog, DBMS, contexts, labels, and connection account. Ensure the pipeline uses the exact environment configuration.
2. **Inspect history:** run **history** and **status --verbose**; look for pending changesets, re-executed or **MARK_RAN** changesets, and cross-environment differences.
3. **Validate changelog:** run **validate**; review changes in source control, changeset identities, checksums, preconditions, and rollbacks.
4. **Reconcile schema pre-deployment:** compare the target database against an appropriate baseline/reference. Investigate existing drift before running new migrations.
5. **Review planned SQL:** run **update-sql**; inspect DDL/DML statements, dependency order, lock duration, data volume, privileges, and application impact.
6. **Controlled deployment:** run **update** from a single designated process. Monitor logs, lock status, and per-changeset outcomes.
7. **Post-deployment verification:** inspect **history**, run queries verifying key structures and data, and compare the schema against the desired state.
8. **Application verification:** run smoke tests and verify read/write paths touching newly altered tables, columns, indexes, or constraints.
9. **Archive evidence:** save the changelog version, logs, verification outputs, required snapshots/diffs, and any drift-resolution decisions.

Do not treat **update** exiting with a success code as the sole proof. A trustworthy deployment requires execution history, post-deployment structural verification, and application behavior checks within appropriate scope.

## 7. Keeping Environments Consistent

Each database has its own **DATABASECHANGELOG** table reflecting that database's own history. Being on the same source code branch does not guarantee every environment has executed the same set of changesets: contexts, labels, DBMS, connection settings, and deployment timing can all differ.

To coordinate multiple environments:

- Use a single version-controlled changelog source; promote the same changelog version through environments in a defined order.
- Maintain separate configuration for URLs, credentials, default schemas, catalogs, contexts, and labels; verify the pipeline actually targets the intended database.
- Compare both history and schema across environments. Two environments sharing the same changeset in **DATABASECHANGELOG** can still differ due to manual post-deployment edits.
- Never copy the **DATABASECHANGELOG** table alone into a database with a different schema. When cloning or restoring an entire database, understand that schema, data, and history all belong to the same snapshot point in time.
- Use contexts/labels only for intentional deployment distinctions; avoid creating irreconcilable changelog branches or causing production to skip required migrations.
- Govern manual changes through a documented process. After emergency actions, update records, check for drift, and plan follow-up migrations to bring environments back to the same desired state.

If an environment is provisioned from an existing database, inventory the schema first, establish a baseline, and only then consider **changelogSync**. Never use another environment's history as proof that a new database has the same structure.

## 8. Integration with Spring Boot and CI/CD

Spring Boot can run Liquibase automatically at application startup if Liquibase integration is enabled. Changelog and schema configuration must align with the environment:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    default-schema: app
~~~

In multi-replica environments, if all instances start simultaneously and request migrations, Liquibase locking coordinates updates on a single database. However, it is better to designate a dedicated migration job or deployment step responsible for schema updates so permissions, logs, timing, and approvals are easier to control. When the pipeline already runs migrations separately, disable automatic Liquibase execution inside application instances with appropriate configuration so two mechanisms do not share responsibility.

A typical pipeline looks like:

~~~text
Build changelog artifact
        |
        v
Validate changelog and checksums
        |
        v
Read target database history + status
        |
        v
Generate update-sql and review
        |
        v
Deployment approval
        |
        v
Run Liquibase update
        |
        v
Verify history + schema diff + smoke test
        |
        v
Archive logs and deployment evidence
~~~

The migration account should have the permissions necessary to alter schemas; the runtime application account should only have permissions required for application operations. Never put credentials in changelogs or build logs. For production, restrict migration execution privileges, protect connection secrets, and log who or which system performed the deployment.

## 9. How to Handle Detected Drift

When the actual schema does not match history or the changelog, follow this sequence:

1. Confirm the exact database, catalog, schema, and account being inspected. A wrong connection or default schema can produce misleading diff output.
2. Gather **history**, **status**, the latest deployment logs, and a current snapshot/diff.
3. Identify which objects differ, when the difference appeared, and who or which process created it.
4. Classify the root cause: unrun migration, partially run migration, manual edit, restore/clone, wrong context/label filter, or improperly synced history.
5. Assess impact on data and the application. For partially executed DDL, identify exactly what can be kept, what needs recovery, and safe conditions for re-running.
6. Choose a reviewable corrective change with appropriate preconditions/postconditions and a feasible rollback. If baselining or syncing history is needed, prove the current schema already aligns with the changelog.
7. Deploy to a test environment, re-verify history and schema, and only then apply through the production process.
8. Document root cause and preventive measures so other environments do not repeat the drift.

Do not directly edit **DATABASECHANGELOG** as a quick fix without understanding the impact on identity, checksums, ordering, and actual state. Every history administration action requires a plan, backup, and verification evidence.

## 10. Deployment Status Assessment Checklist

Before concluding a database is at the right version, answer these questions:

- Are the deployed changelog and source version clearly identified?
- Were the exact database, catalog, schema, DBMS, contexts, and labels selected?
- Does **DATABASECHANGELOG** accurately record the changesets, identities, and execution statuses?
- Are there any **MARK_RAN**, **RERAN**, skipped changesets, or checksums needing investigation?
- Were any pending changesets unintentionally missed?
- Does the actual schema contain all required tables, columns, data types, constraints, indexes, and objects?
- Do critical data transformations have verifiable postconditions?
- Are there any discrepancies caused by manual actions, external scripts, or prior failed migrations?
- Have planned SQL, rollbacks, and operational impacts been reviewed?
- Can the application running with its real runtime account perform all required read/write flows?
- Have deployment evidence and drift-resolution decisions been archived?

A good status conclusion explicitly states the verification scope and timestamp. For example: "Liquibase reported zero pending changesets at deployment time; the **app** schema was compared against the reference snapshot with no differences across inspected tables, columns, constraints, and indexes; smoke tests for order workflows passed." This phrasing states what evidence was gathered rather than letting a single status stand in for the whole database.

## 11. Principles to Remember

- The changelog describes desired changes; **DATABASECHANGELOG** is Liquibase's recorded history; the catalog is the existing database structure.
- **status**, **history**, and **validate** primarily inspect the changelog and history. They do not replace **diff**, snapshots, or metadata queries when detecting schema drift.
- Checksums verify changeset content consistency, not that the current schema or data remains intact.
- **MARK_RAN** and **changelogSync** can update history without executing migration content; use them only after verifying the matching database state.
- A failed changeset can leave partial changes depending on the DBMS and transaction behavior. Always inspect the database before retrying.
- Rollback must be grounded in actual reversibility and data protection plans.
- Each environment maintains its own history; deploy from the same changelog source and verify both history and schema in each environment.

By separating deployment history from actual structure, teams can use Liquibase in its proper role: managing changes in a controlled manner while using independent checks to confirm the database is in the exact state required by the application and operations.
