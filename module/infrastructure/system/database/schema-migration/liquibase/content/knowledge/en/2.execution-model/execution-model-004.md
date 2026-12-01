# How to Determine Executed Changesets and Pending Changesets

Within the **Execution Model** chapter, this lesson explains how Liquibase determines the status of each changeset against a target database. Within the scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, you need to understand which changelog is loaded, which identity key is used to reconcile history, how to read the DATABASECHANGELOG table, and how to inspect the list of pending changesets prior to deployment.

Liquibase does not infer status solely from the current schema structure. It compares the changelog used by the deployment command against the history stored by Liquibase itself in the target database. Therefore, the same changelog can be in different states across development, staging, and production.

## 1. Status Determination Model

When running a command such as status or update, Liquibase needs to know three things:

1. **Input changelog:** the root changelog file configured via CLI, Spring Boot, or deployment tooling.
2. **Effective changeset set:** the root changelog plus files loaded via include or includeAll, after applying ordering and filters such as context, label, and dbms.
3. **Target database history:** the changesets already recorded in the DATABASECHANGELOG table of that specific database.

Liquibase traverses the changelog according to its structure and declaration order, builds the set of changesets to evaluate, and compares each changeset against history. A changeset is typically identified by the combination of three values:

- **id:** the changeset identifier assigned by the changelog author.
- **author:** the author or responsible team identifier.
- **filename:** the changelog path recorded by Liquibase.

All three components together form the identity. Comparing id alone is insufficient: two different files can contain changesets with the same id and author while still having distinct identities because their filename differs.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-001
      author: platform
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
~~~

In this example, Liquibase matches the changeset using id `2026-001`, author `platform`, and the filename of the file containing the changeset. If you rename or move the file, the filename can change and Liquibase may treat the changeset as a new identity. When reorganizing changelog directories, keep paths stable or configure an appropriate logicalFilePath to preserve historical identity.

## 2. DATABASECHANGELOG as the Source of Deployment History

When Liquibase executes or records a changeset, it stores a row in the DATABASECHANGELOG table. Liquibase typically creates this table automatically in the configured schema. Each target database has its own history; a history row in staging does not prove that production has run the same changeset.

Common columns include:

| Column | Meaning |
|---|---|
| ID | The id value of the changeset |
| AUTHOR | The author value of the changeset |
| FILENAME | The recorded changelog path |
| DATEEXECUTED | Timestamp when Liquibase recorded the changeset |
| ORDEREXECUTED | Recorded execution order |
| EXECTYPE | Outcome type, such as EXECUTED, RERAN, or MARK_RAN |
| MD5SUM | Checksum Liquibase uses to detect content changes |
| DESCRIPTION | Change description inferred by Liquibase |
| COMMENTS | Changeset comments, if any |
| CONTEXTS | Contexts associated with the recorded run |
| LABELS | Labels associated with the recorded run |
| LIQUIBASE | Liquibase version that recorded the deployment |

Depending on the Liquibase version and DBMS, the table may have extra columns or different representations. When querying directly, inspect the actual table structure of the environment you are working with.

General history query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    CONTEXTS,
    LABELS
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

To check a specific changeset, use all three identity components:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '2026-001'
  AND AUTHOR = 'platform'
  AND FILENAME = 'db/changelog/changes/2026-001.yaml';
~~~

The FILENAME value in the filter must match the value stored in the database. If the project uses logicalFilePath, match against that logical path rather than guessing from the physical file location.

If the query returns a row, Liquibase has recorded a changeset with this identity. Inspect EXECTYPE as well to understand how it was recorded:

- **EXECUTED:** the changeset was executed.
- **RERAN:** the changeset was re-executed, typically due to runOnChange configuration.
- **MARK_RAN:** Liquibase recorded the changeset as run without executing its change payload, such as due to a precondition using onFail: MARK_RAN or an intentional history-sync operation.

These values are common cases, not an exhaustive list across all versions and scenarios. A MARK_RAN row does not prove that the DDL or DML statements inside the changeset actually ran.

Do not manually edit, insert, or delete rows in DATABASECHANGELOG using SQL to make the status appear as desired. Such actions can cause history to drift from the real schema and lead subsequent deployments to skip or repeatedly run changes.

## 3. What Role Does DATABASECHANGELOGLOCK Play?

Liquibase also uses the DATABASECHANGELOGLOCK table to coordinate permission to run migrations. This table prevents two Liquibase processes from deploying changelogs to the same database simultaneously.

You can check the lock state with this query:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

Normally, a single lock row has ID equal to 1. LOCKED indicates whether the lock is currently held; LOCKGRANTED and LOCKEDBY help identify when and which process acquired the lock.

Keep the distinction clear:

- DATABASECHANGELOG answers which changesets have been recorded in history.
- DATABASECHANGELOGLOCK indicates whether a Liquibase process currently holds the deployment lock.

A changeset not appearing in DATABASECHANGELOG does not mean it is locked. Conversely, LOCKED being true does not indicate which changesets have run; it only signals that a process holds deployment access or that a lock has not been released.

If the lock remains after a deployment process terminates abnormally, verify beyond doubt that no migration is still running before using the release-locks command. Never drop the lock table or manually set LOCKED to false without understanding which processes are using the database.

## 4. Distinguishing Executed Changesets and Pending Changesets

You can use the following two concepts to interpret status:

**Recorded changeset** is a changeset with a matching identity in DATABASECHANGELOG. This serves as Liquibase's historical evidence for the connected database.

**Pending changeset** is a changeset in the effective changelog set for the current run that does not yet have a corresponding record in DATABASECHANGELOG. The status command lists this group.

Not every changeset without a history row is guaranteed to execute on the next update. Filters and deployment conditions can affect the outcome:

- **Context:** restricts changesets by context such as dev, test, or prod.
- **Label:** groups changesets to select deployment scope.
- **dbms:** restricts to matching database management systems.
- **Precondition:** evaluates conditions before running the changeset. Behavior depends on onFail or onError, such as HALT, WARN, CONTINUE, or MARK_RAN.

With onFail: HALT, Liquibase stops when the condition fails. With onFail: CONTINUE, the changeset is skipped in that run and typically still has no history record, so it can be re-evaluated on a future run. With onFail: MARK_RAN, Liquibase records the changeset without executing its changes. With onFail: WARN, Liquibase logs a warning and proceeds according to the changeset's configuration. Check both changelog-level and changeset-level preconditions when investigating a change that did not run as expected.

Example of a changeset intended only for the development environment:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-002
      author: platform
      context: dev
      changes:
        - createTable:
            tableName: debug_event
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

When running with a filter that selects only the prod context, the changeset above falls outside the deployment scope. Therefore, do not conclude a changeset failed just because it does not appear in history; first verify the contexts, labels, dbms, and preconditions of the run.

## 5. Liquibase Commands for Checking Status

The commands below assume the database connection and root changelog are configured via CLI flags, a liquibase.properties file, or runtime environment configuration.

### Listing Pending Changesets

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
~~~

status displays changesets not yet deployed under the active changelog and configuration. The verbose option provides more detailed information. This is a status-inspection step; the command does not execute migrations.

### Viewing Deployed History

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml history
~~~

history displays the deployment history Liquibase recorded in the connected database. Use this command together with status to compare what is recorded against what is pending.

### Validating the Changelog

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
~~~

validate checks the validity of the changelog, such as structure, file references, and certain configuration errors. This command does not prove every SQL statement will succeed against live data. You still must verify permissions, database version, existing data, and environment-dependent conditions.

### Previewing Planned SQL

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

update-sql generates the SQL Liquibase plans to use to deploy the applicable changesets. Read the SQL output, confirm the target schema, change order, and data impact before deploying. This command helps review the plan, but does not replace execution and post-deployment verification.

### Executing Pending Changesets

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

update executes the applicable changesets according to the changelog, filters, and current database history. Liquibase records the results in DATABASECHANGELOG. When the command completes, run history again or query DATABASECHANGELOG to confirm the status.

A typical verification workflow is:

1. Confirm the exact URL, database, schema, root changelog, and Liquibase version.
2. Run status --verbose to see which changesets are pending.
3. Run history or query DATABASECHANGELOG to inspect history.
4. Run validate to catch changelog errors.
5. Run update-sql and review the generated SQL.
6. Deploy using update in the target environment.
7. Re-check history, DATABASECHANGELOG, and the schema after deployment.

status is a snapshot at the moment of the query. Another process could deploy after the status step and before the update step. Thus, status output is neither a reservation lock nor a guarantee that the pending list remains identical when update begins. update is the actual lock-coordinated execution step.

## 6. Checksums and Cases Where Changesets Re-Run

The MD5SUM column stores the checksum Liquibase computes for a changeset. Checksums help detect when a changeset's content changed after it was recorded. If you edit an already-run changeset, Liquibase can report a checksum error during validation or deployment because the stored history no longer matches the current content.

The safe rule is to treat deployed changesets as immutable history. When you need to change schema or data, create a new changeset with a new identity. For example, if changeset 2026-001 created the customer table, create changeset 2026-003 to add the phone column rather than going back to edit 2026-001.

Two attributes have special re-execution behavior:

- **runOnChange: true:** Liquibase re-runs the changeset when its checksum changes. This is often useful for object definitions that should be updated to match new content, though you must clearly understand the statement's impact.
- **runAlways: true:** Liquibase runs the changeset every time update traverses the changelog, even if the changeset is already in history.

Therefore, inspect the identity, checksum, and execution attributes before concluding a recorded changeset will always be skipped. A changeset with runAlways or runOnChange can be re-executed according to its respective rule.

Liquibase provides the clear-checksums command to clear stored checksums and recalculate them on the next run. This is not the default fix for checksum errors: careless use can erase the signal that detects edits to old changesets. Use it only once you understand the root cause, follow a controlled procedure, and know its impact on the entire checksum history. validCheckSum should likewise only be used for reviewed and documented exceptions.

## 7. Applying This in Spring Boot

When integrated with Spring Boot, Liquibase is typically configured to run on application startup. Example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: prod
~~~

When enabled is true, Spring Boot initializes Liquibase with the configured datasource and changelog. Liquibase checks history in DATABASECHANGELOG, acquires the deployment lock when needed, and applies changesets within the matching scope. Thus, if the application boots against a fresh database, many changesets may be pending; if the database already has matching history, ordinary changesets are skipped.

Key points to confirm when investigating status in Spring Boot:

- The application points to the expected datasource and database/schema.
- change-log points to the expected root changelog packaged on the classpath.
- contexts and other filters match the environment.
- The deployed build contains the expected version of the changelog.
- Only one active deployment workflow performs migrations against the database at a time.

You can disable automatic Liquibase execution with spring.liquibase.enabled=false if your deployment architecture delegates migrations to a dedicated job. In that setup, the migration job must use the exact changelog, connection settings, and filters the application expects.

## 8. Controlling Multiple Environments and CI/CD

Each environment typically has its own database and DATABASECHANGELOG table. A changeset may have already run in development while still pending in staging or production. This is normal behavior because Liquibase reconciles against the current target database's history.

To keep results consistent across environments:

- Place changelogs under the same version-control workflow as application source code.
- Use the same artifact version and identical changelog content when promoting across environments.
- Configure URLs, credentials, schemas, and contexts per environment; do not edit changeset content just to accommodate one environment.
- Keep id, author, and logicalFilePath stable.
- Run status, validate, and update-sql in the pipeline to produce review evidence prior to deployment.
- Only run update in a controlled migration step; verify the outcome via DATABASECHANGELOG afterward.
- Avoid letting multiple independent pipelines deploy changelogs to the same database concurrently. Liquibase's locking coordinates access, but pipelines still need clear ordering and wait-timeout handling.

A pipeline can be divided into changelog validation, SQL generation for review, an internal approval step, and finally the update execution step. The execution step must receive the exact environment configuration and vetted artifact. Do not treat status returning zero pending changesets as sole proof that the actual schema is completely correct; history state and database structure are two distinct forms of evidence.

## 9. Diagnosing Unexpected Status

| Symptom | Causes to Check | Resolution Approach |
|---|---|---|
| Changeset should have run, yet status still lists it pending | Connected to wrong database/schema; filename changed; id or author differs; history row does not exist | Verify datasource, root changelog, and full id-author-filename tuple in DATABASECHANGELOG |
| Changeset does not appear in pending list | Context, label, or dbms mismatch; changeset already recorded; precondition or changelog config alters scope | Check filters, preconditions, history, and loaded changelogs |
| Liquibase reports checksum mismatch | Content of an already-deployed changeset was edited | Restore historical content or create a new changeset; handle checksums only via controlled exceptions |
| Changeset has EXECTYPE MARK_RAN | Liquibase marked the changeset as run without executing its changes | Check preconditions, onFail, and sync history; verify the actual schema |
| Migration halts due to lock | Another process is running, or a prior run terminated abnormally | Check deployment processes and DATABASECHANGELOGLOCK; release the lock only once certain no process holds it |
| Schema already has changes, yet DATABASECHANGELOG lacks a row | Changes were made outside Liquibase, or history was not synced | Verify the schema first; use changelogSync or markNextChangeSetRan only inside an approved baseline procedure |

For databases with pre-existing schemas before adopting Liquibase, a baseline process may be required to record corresponding changesets without re-running DDL. Commands like changelogSync or markNextChangeSetRan can mark changesets as run without executing their contents. Use them only after comparing the actual schema against the changelog; marking incorrectly leads Liquibase to believe changes were applied and can cause it to skip necessary migrations.

## 10. Example Verification Workflow for a Specific Changeset

Suppose the development team adds changeset 2026-003 to add a phone column to the customer table. Before deploying to staging, the operator performs:

1. Check connection configuration to be sure it points to the staging database.
2. Run status --verbose with the build's root changelog. If 2026-003 appears, note that it is pending within the current filter scope.
3. Query DATABASECHANGELOG with the id, author, and filename of 2026-003 to confirm no matching history row exists yet.
4. Run validate and update-sql; review the ALTER TABLE statement, data type, compatibility, and application impact.
5. Run update in the staging deployment step.
6. Re-query DATABASECHANGELOG. Confirm a row exists with the exact identity, expected EXECTYPE, and new execution timestamp.
7. Inspect the schema to confirm the phone column actually exists with the desired data type and constraints.

When promoting the same artifact to production, repeat these checks against production. Never use staging history results as a conclusion for production because each database maintains its own DATABASECHANGELOG.

## 11. Pre-Deployment Status Verification Checklist

- [ ] Correct database, schema, datasource, and root changelog.
- [ ] Confirmed Liquibase version and artifact being deployed.
- [ ] Checked include/includeAll directives and changelog ordering.
- [ ] Checked context, label, dbms, and preconditions.
- [ ] Matched changesets using full id, author, and filename.
- [ ] Reviewed EXECTYPE and MD5SUM when investigating recorded changesets.
- [ ] Inspected status --verbose and history.
- [ ] Ran validate and reviewed update-sql.
- [ ] Confirmed no competing migration process or abnormal lock exists.
- [ ] After update, re-verified DATABASECHANGELOG and actual schema.

When reading Liquibase status, always tie results to the exact target database, changelog, and run filters. DATABASECHANGELOG shows what Liquibase has recorded; status shows which changesets remain pending under the current configuration; DATABASECHANGELOGLOCK shows process coordination state. Combining these three perspectives with actual schema verification enables verifiable migration deployments across Spring Boot, CI/CD, and multiple environments.
