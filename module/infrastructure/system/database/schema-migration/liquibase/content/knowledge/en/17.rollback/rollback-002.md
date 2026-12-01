
# Declaring Automatic Rollback and Explicit Rollback in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data evolution using changelogs, changesets, preconditions, checksums, and deployment history. When a release encounters an incident, teams often ask: **Can we return the database to its pre-migration state?** Liquibase provides two ways to declare revert operations: **automatic rollback** when a change type can generate an appropriate reverse step; and **explicit/custom rollback** actively defined by the changelog author.

This lesson in the **Rollback** chapter dives into the conditions for using both rollback forms, YAML/XML/formatted SQL syntax, the relationship with DATABASECHANGELOG, rollback ordering, DDL and data limitations, as well as verification on PostgreSQL, MySQL, SQL Server, Oracle, or other DBMSs. The content connects directly to verified migration practices, multi-environment coordination, and Spring Boot or CI/CD integration.

Goals after this lesson: distinguish automatic from explicit rollback; know when Liquibase cannot automatically recover data; write and test changeset-level rollbacks; understand tag, count, date, and SQL previews; and build a risk-mitigation plan for production rollbacks.

## 1. What Is Rollback, and What Is It Not?

**Liquibase rollback** is an intentional operation that moves migration history back to a checkpoint by executing corresponding reverse changes, within the limits supported by the tool and database. That checkpoint can be specified by tag, changeset count, or timestamp.

Rollback is **not synonymous** with three other concepts:

- **DBMS transaction rollback:** undoes changes belonging to an uncommitted or failed transaction, depending on DBMS capabilities. It operates at the transaction level.
- **Restore from backup/PITR:** recovers full or partial data from a snapshot, backup, or transaction log; it can recover data that a DDL rollback command knows nothing about.
- **Reverting the application to an older version:** changes application code or artifacts without automatically altering the database. Old code must remain compatible with the existing schema.

For example, a migration adding an optional column may support both old and new application versions. If you need to revert to old code, it is **not necessarily** required to drop that column immediately. Conversely, a migration that dropped a column containing data may not be able to recover its contents merely by recreating the column.

**Foundational principle:** a rollback that succeeds from the tool's perspective is not sufficient proof that data, constraints, and applications have returned to a valid business state.

## 2. One Changeset and Two Types of Rollback Declarations

A changelog typically contains changesets in dependency order:

~~~text
001 — Create customer table
002 — Add customer.status column
003 — Backfill status from legacy data
004 — Add NOT NULL constraint
~~~

During update, Liquibase evaluates and executes changesets in changelog order, skipping those already recorded according to standard rules.

When rolling back to an earlier checkpoint, Liquibase generally processes the changesets within the revert scope in **reverse order** to respect dependencies: 004 → 003 → 002 → 001, if all four fall within scope and have viable revert operations.

There are two sources for reverse operations:

1. **Automatic rollback:** Liquibase knows how to generate a reverse change for a supported change type and DBMS. For example, createTable can have dropTable as its corresponding reverse operation.
2. **Explicit rollback:** the author declares a rollback block or rollback SQL statements for the tool to use. This is an essential requirement for custom SQL and many data migrations.

A single changeset may contain multiple changes. If part of it needs a separate rollback, you must inspect the entire scope of the changeset rather than assuming Liquibase will automatically recover the remainder in a business-valid way.

## 3. Automatic Rollback: Liquibase Generates the Reverse Operation

**Automatic rollback** relies on what Liquibase supports for each change type and DBMS. A simple example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: schema-team
      comment: Create customer table for the application.
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
~~~

The changeset does not declare a rollback block. For supported DBMSs, Liquibase can generate a **dropTable** operation as a way to revert createTable.

However, this is not a data-safety guarantee: if the customer table receives application writes after the migration, dropTable will wipe that data. **Being able to generate reverse SQL does not mean being able to retrieve business data.**

Therefore, before relying on automatic rollback, you must answer:

- Does Liquibase support automatic rollback for this change type on the running DBMS/version?
- What reverse SQL is generated?
- Does it delete data or objects created after the migration?
- Did subsequent changesets add foreign keys, indexes, or other dependencies referencing this object?
- Is there a corresponding data recovery or application rollback plan?

## 4. Change Type Matrix: When Is Automatic Rollback Possible?

The table below describes **typical** cases, not guarantees across every DBMS/version. You must verify against the change type documentation for your version and generate rollback SQL against the exact database.

| Change type | Typical automatic rollback capability | Things to keep in mind |
|---|---|---|
| **createTable** | Usually supported, reversed via dropTable | Dropping the table can wipe all data created afterward |
| **addColumn** | Usually supported, reversed via dropColumn | Dropping the column destroys data written to it |
| **createIndex** | Usually supported, reversed via dropIndex | Impacts performance and active queries |
| **renameTable / renameColumn** | May be supported | Must verify names, dependencies, and application state |
| **dropTable / dropColumn** | Usually cannot fully auto-recover | Old data and object attributes are no longer available |
| **insert** | Should not expect automatic rollback | Must pinpoint exact new rows, keys, and dependent data |
| **update** | Cannot know prior values of each row | Requires a snapshot or evidence-backed reverse transformation |
| **delete** | Cannot know what data was deleted | Must have a backup/snapshot or SQL restoring original data |
| **sql / sqlFile** | Cannot safely infer reverse SQL | Usually requires an explicit rollback |
| **createProcedure / createView** | Depends on change type and DBMS | Must verify replace support and prior definitions |

Do not conclude from a change type's name alone that rollback is guaranteed to work. Liquibase spans many versions, editions, database extensions, and change variants; behavior must be **verified on the target environment**.

In particular, auto-generating syntactically valid dropTable/dropColumn can still be a **destructive rollback**. This is why automatic rollback fits best when structures are still in testing or paired with an appropriate data policy.

## 5. Explicit Rollback Syntax in YAML

A changeset that creates a table can explicitly declare a rollback using a change type:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-order-note
      author: order-team
      comment: Add order notes table.
      changes:
        - createTable:
            tableName: order_note
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: note
                  type: varchar(500)
      rollback:
        - dropTable:
            tableName: order_note
~~~

In this example, the rollback is declared explicitly instead of letting Liquibase infer it. The benefit is that reviewers easily see the revert action and can discuss its impact. Even so, the rollback block here still **drops the table**, meaning data loss if the table already holds notes.

An explicit rollback can contain multiple change types, such as dropping an index before dropping a table. The ordering inside the rollback block must be designed to satisfy object constraints at execution time.

A poorly designed rollback block can be even more dangerous than automatic rollback. Merely "having a rollback block" only shows a handler was declared; it does not prove equivalence to the pre-migration state.

## 6. YAML: Rollback Reversing addColumn

Suppose a new status column is added to support the next application version:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-customer-status
      author: customer-team
      comment: Extend customer table with a temporarily nullable status.
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  constraints:
                    nullable: true
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

The explicit rollback clearly describes the **dropColumn** operation. When using automatic rollback for addColumn on a supported DBMS, Liquibase may generate the same operation. Yet both approaches destroy status values written after the column was added.

A safer production plan may be **keeping the new column when rolling back the application**, provided the older version stays compatible and does not depend on modified constraints. If dropping the column is genuinely necessary, you must assess the data, backups, and services using that column before acting.

## 7. Explicit Rollback for update: You Must Know the Old Data

Example of a data-normalization migration:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-normalize-customer-status
      author: customer-team
      comment: Convert PENDING_OLD status to PENDING.
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: status
                  value: PENDING
            where: "status = 'PENDING_OLD'"
      rollback:
        - update:
            tableName: customer
            columns:
              - column:
                  name: status
                  value: PENDING_OLD
            where: "status = 'PENDING'"
~~~

**Note: this example illustrates declaration syntax, not a rollback safe to use as-is.** If the table already contained valid status=PENDING customers beforehand, or if the application wrote PENDING after the migration, the rollback will accidentally overwrite rows outside the converted set.

To roll back data accurately, you need a mechanism to identify **which rows were modified by the migration** and **their original values**. Options may include:

1. Saving a copy of the columns to restore along with identifying keys before updating.
2. Using a migration-support table holding change-id, primary key, and prior values.
3. Temporarily retaining the old column or status during a transition period.
4. Having backup/PITR for controlled recovery.
5. If safe recovery is impossible, preferring a **forward fix** with a new changeset.

Especially with business data, never declare a simplistic rollback like resetting all PENDING rows to the old value. Data changes occurring after the migration mean "reverse SQL" no longer equals "restoring history."

## 8. Rollback for insert: Avoid Deleting Post-Migration Data

A reference-data insert can have an explicit rollback:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-insert-vip-type
      author: customer-team
      changes:
        - insert:
            tableName: customer_type
            columns:
              - column:
                  name: code
                  value: VIP
              - column:
                  name: display_name
                  value: Priority customer
      rollback:
        - delete:
            tableName: customer_type
            where: "code = 'VIP'"
~~~

This rollback is relatively straightforward only if the VIP code **did not exist before the migration**, is a unique key, and no table has referenced it afterward. If customers have already been assigned the VIP type, the delete operation may:

- Be rejected by a foreign key.
- Trigger a cascade and cause unintended deletions.
- Leave invalid dangling references if constraints are missing.
- Break an application version that still uses the VIP code.

Therefore, for master/reference data, rollback may require a **deprecate/disable plan** rather than a hard delete. Keeping a catalog record unused by the older application is usually far less dangerous than deleting data that has become part of active business state.

## 9. Rollback for delete: Lost Rows Cannot Be Auto-Generated

Suppose a changeset deletes invalid customer records:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 006-delete-obsolete-entries
      author: customer-team
      changes:
        - delete:
            tableName: customer_type
            where: "code = 'LEGACY_UNUSED'"
~~~

After deletion, Liquibase cannot know what description, created_at, owner, or other columns the deleted records had. If the delete involved foreign keys, triggers, or cascades, the lost dataset may be even larger than expected.

An explicit rollback can accurately recreate records only when **the original data was saved** or the operation uses known, verified fixed values. Otherwise, a backup or specialized recovery procedure is required.

**Never hardcode inserting a default row as a rollback for a multi-row delete.** It may create superficially similar data without restoring keys, audit details, or business relationships.

## 10. Rollback of Hand-Written SQL

If a changeset uses the **sql** change type, Liquibase cannot automatically infer the intent of arbitrary SQL code.

PostgreSQL example creating a custom view:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 007-create-active-customer-view
      author: reporting-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE VIEW v_active_customer AS
              SELECT id, email
              FROM customer
              WHERE status = 'ACTIVE';
      rollback:
        - sql:
            sql: DROP VIEW IF EXISTS v_active_customer;
~~~

Here the explicit rollback is a SQL snippet. You must verify DBMS-specific syntax, execution privileges, and dependent objects.

If the view **already existed before the migration** and the changeset replaced its definition, dropView cannot restore the previous definition. To roll back accurately, you must retain the old definition to recreate it.

For functions, procedures, triggers, or multi-statement SQL, pay attention to **splitStatements, endDelimiter, JDBC/native executors, and runInTransaction**. Settings that work for forward SQL do not necessarily work for rollback SQL; test both directions.

## 11. Rollback via sqlFile: Managing Separate Scripts

When a rollback is long or contains DBMS-specific SQL, the reverse script can be stored in a SQL file and referenced via **sqlFile** inside rollback.

Suppose the layout is:

~~~text
db/changelog/
  db.changelog-master.yaml
  changes/
    008-create-reporting-view.yaml
  scripts/
    008-create-reporting-view.sql
    008-drop-reporting-view.sql
~~~

Changeset in changes/008-create-reporting-view.yaml:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 008-reporting-view
      author: reporting-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: ../scripts/008-create-reporting-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
      rollback:
        - sqlFile:
            path: ../scripts/008-drop-reporting-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
~~~

The forward script can create the view, while the rollback script can drop it. Every referenced file must be **packaged in the artifact** and discoverable by Liquibase when run from CLI, Maven/Gradle plugins, or the Spring Boot classpath.

Note: both scripts should **be reviewed as a pair**, kept unchanged after the changeset is deployed, and remain mutually compatible with the target DBMS/version. Changing paths or altering scripts can impact identity, checksums, and history reproducibility.

## 12. Explicit Rollback in XML

For XML changelogs, the rollback section lives inside changeSet:

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="009-add-customer-note" author="customer-team">
        <comment>Add temporary note column for customer.</comment>
        <addColumn tableName="customer">
            <column name="note" type="varchar(500)"/>
        </addColumn>
        <rollback>
            <dropColumn tableName="customer" columnName="note"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

The meaning is identical to YAML: changes defines the forward action, and rollback describes the reverse action. Validate XML using the XSD matching your Liquibase version and extensions.

Do not copy an XML rollback tested on DBMS A to DBMS B and assume identical results. Changes involving indexes, schemas, data types, or constraints may have different rollback behavior.

## 13. Rollback in Formatted SQL Changelogs

Formatted SQL uses special markers:

~~~sql
--liquibase formatted sql

--changeset reporting-team:010-create-customer-email-index dbms:postgresql
--comment: Create index for email lookup.
CREATE INDEX idx_customer_email
ON customer (email);

--rollback DROP INDEX IF EXISTS idx_customer_email;
~~~

**--rollback** is a directive in formatted SQL. It is not SQL executed during a normal update; Liquibase uses its content when rolling back a changeset within the selected scope.

For rollbacks with multiple statements or procedure/function definitions, verify multi-line syntax, delimiters, and SQL splitting rules for your Liquibase version. Never assume double semicolons or client commands like GO, DELIMITER, or slash are interpreted identically between JDBC and native executors.

**Do not mix Liquibase formatted SQL with plain SQL files** and assume `--rollback` lines will be automatically recognized if the file is not parsed in formatted SQL format.

## 14. Cases Where You Should Not Force a Destructive Rollback

Not every migration has a safe reverse operation. Examples:

- Dropping a column that held years of data.
- Merging two accounts into a single record without saving a mapping.
- Lowercasing emails in a system that requires preserving original casing.
- Deleting rows under security or retention policies.
- Changing primary keys or identifiers referenced by external systems.
- Modifying data concurrently while the application is writing to the same table.

When a reliable rollback **cannot** be written, migration documentation must explicitly state:

1. Why automatic rollback is unsuitable.
2. What information would be lost if naive reverse SQL were executed.
3. The **forward fix** or backup/PITR recovery plan.
4. Pre-migration checkpoints to inspect and record.
5. Approval workflow and deployment stop conditions.
6. How to switch the application to a compatible version if part of the migration already committed.

Do not fabricate an explicit rollback just so the pipeline has a "rollback command." A bad rollback can cause more damage than leaving the schema in an expanded state and deploying a follow-up fix.

## 15. Previewing Rollback SQL Before Execution

Liquibase supports commands to preview planned SQL for each rollback strategy, depending on the CLI version or build plugin. Common command names:

~~~text
liquibase rollback-sql --tag=before-release
liquibase rollback-count-sql --count=2
liquibase rollback-to-date-sql --date="2026-11-19 12:00:00"
~~~

These commands only **illustrate command names and option formats**; check date formatting, timezone, option ordering, and tag rules for your version. They must be executed against the right database/schema, with the matching changelog revision and filters, for the output to be meaningful.

Previewing SQL helps catch:

- DROP TABLE/DROP COLUMN outside the intended scope.
- DELETE or UPDATE statements with overly broad WHERE clauses.
- Missing rollbacks for changesets with custom SQL.
- Wrong order for dropping indexes/constraints before related tables.
- SQL incompatible with the DBMS or executor configuration.
- Changes whose data cannot be restored by DDL alone.

**A preview does not replace a test run.** Syntactically valid SQL can still fail due to foreign keys, locks, permissions, production data, or transaction limits.

## 16. Rollback by Tag, Count, and Date

Three common ways to select a target:

| Mechanism | Meaning | Common risks |
|---|---|---|
| **rollback to tag** | Returns database to a tagged marker in history | Tag placed on wrong database/release or changeset scope differs from expectation |
| **rollback-count** | Reverts the specified number of changesets in history | Counts changesets, not files, SQL statements, or deployment minutes |
| **rollback-to-date** | Reverts changesets after a timestamp per Liquibase rules | Timezone/clock mismatch or selecting the wrong timestamp |

Illustrative **execution** commands — do not run on production merely to test:

~~~text
liquibase rollback --tag=before-release
liquibase rollback-count --count=2
liquibase rollback-to-date --date="2026-11-19 12:00:00"
~~~

Whichever method you choose, pull facts from **DATABASECHANGELOG of the target database**, rather than guessing from a release name. One release may contain many changesets, and one changeset may contain many SQL statements.

**A tag is not a backup.** It is a logical marker in Liquibase history. When deleted data values must be recovered, having a tag does not magically create an old copy of the data to restore.

## 17. Tags in Changelogs vs. CLI Tags

Markers can be set via Liquibase's tagging commands or a changelog change type such as **tagDatabase**, depending on release design.

Example marker changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 011-tag-release-2026-11
      author: release-team
      changes:
        - tagDatabase:
            tag: release-2026-11-before-upgrade
~~~

Additionally, CLI commands exist to tag the current history state. The two approaches have different recording mechanisms depending on version and usage; verify which checkpoint Liquibase selects during rollback.

Points to confirm before production:

- Does the tag actually exist in the **target database**, or only in a file?
- Does the tag have a unique name matching the release and recorded in deployment logs?
- Which changesets will be rolled back when selecting that tag?
- Does the tag changeset itself fall inside the rollback scope under your version's rules?
- Has someone verified the changeset list and SQL preview?

Using the same tag name across two databases does not prove the two databases are in the same data state. Each environment has independent history and data.

## 18. How Does DATABASECHANGELOG Change on Rollback?

During an update, Liquibase records executed or specially marked changesets in **DATABASECHANGELOG**. When rolling back a changeset within the selected scope succeeds, Liquibase typically updates history so that the changeset is **no longer considered applied** under standard rollback behavior.

You can inspect it with:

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

Key points to understand:

- History is not a schema snapshot. A row removed from history does not prove data was restored.
- Rollback can **partially fail** depending on DBMS, transactions, and configuration; always check actual schema/data.
- After a successful rollback, re-running update with the same changelog may treat those changesets as pending and re-execute them according to run conditions.
- Changesets using runAlways, runOnChange, or marked MARK_RAN require separate assessment; do not assume all rows behave identically.
- Never directly edit DATABASECHANGELOG to simulate a rollback, because doing so executes no schema or data changes.

Migration logs, history tables, and database checks can be combined as post-rollback evidence. **Checking only the exit code or row count in history is insufficient.**

## 19. MARK_RAN and Rollback: Risk of Dropping Pre-Existing Objects

A dangerous case is a changeset using precondition **onFail: MARK_RAN** to record a pre-existing table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 012-customer-baseline
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - not:
            - tableExists:
                tableName: customer
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer
~~~

If the customer table already existed, Liquibase may record MARK_RAN **without executing createTable**. Yet the declared rollback is still dropTable. If that rollback runs, it could drop a **pre-existing table** that belonged to the system before Liquibase managed it.

Therefore, before rolling back a range containing MARK_RAN changesets:

1. Find relevant EXECTYPE=MARK_RAN rows.
2. Identify the schema/state that existed prior to the migration.
3. Inspect the exact planned rollback SQL for your Liquibase version.
4. Verify whether the rollback target object was actually created by the changeset.
5. If it is a legacy object, **never automatically run dropTable/dropColumn**.
6. Choose an appropriate baseline, forward-fix, or recovery strategy.

**Preconditions for update are not automatic safeguards for every rollback operation.** Rollbacks must be designed separately and tested on a database with realistic history.

## 20. runInTransaction, Autocommit, and Partial Rollback

Liquibase provides the **runInTransaction** changeset attribute to control whether execution attempts to run inside a transaction when supported by the DBMS. Actual rollback capability still depends on the DBMS and SQL statement nature.

| Case | What can happen |
|---|---|
| DML inside a DBMS-supported transaction | An error may cause the entire transaction to roll back |
| DDL with implicit commit | Objects may already be altered despite expecting a transaction |
| runInTransaction: false | Statements may leave partial effects if an error occurs mid-way |
| Single changeset with multiple changes | Succeeded vs. failed parts must be rechecked against real transaction behavior |
| Rollback running multiple DDL/DML statements | The rollback itself can also fail partway through |
| DBMS-specific SQL such as concurrent indexes | Requires dedicated transaction and recovery policies |

Hence, Liquibase rollback is **not an all-powerful transaction** capable of returning every DBMS to its pre-release state in a single command.

Before a destructive rollback, ensure a backup or data recovery plan exists, restrict concurrent application write sessions, and understand locks/timeouts. For production systems, testing rollback on a copy of representative size and data matters far more than testing on an empty database.

## 21. Multi-Changeset Rollbacks Must Respect Dependencies

Example migration sequence:

~~~text
001 — createTable customer
002 — createTable purchase_order
003 — addForeignKey purchase_order.customer_id -> customer.id
004 — insert customer reference data
005 — addColumn purchase_order.status
~~~

To roll back everything, dependency reverse order typically requires:

~~~text
005 — remove status
004 — remove data if safe
003 — drop foreign key
002 — drop purchase_order
001 — drop customer
~~~

Rolling back only a middle changeset while newer changesets still depend on it can create an inconsistent schema. Standard target-based Liquibase rollback commands process **a contiguous history segment** rather than cherry-picking an arbitrary change; understand the target scope before use.

For reference data, if transaction tables already use codes from changeset 004, rolling back data via DELETE may be blocked or cause loss. In that case, retain the data and roll back only the application, or choose a forward fix. Never force SQL by arbitrarily disabling foreign keys.

## 22. Application Rollback and Database Rollback: How to Coordinate?

Suppose release R2 adds a new column and new code has already written to it. A logic bug is found in R2, and the team wants to revert to R1.

Two options:

**Option A — Roll back code only:** redeploy R1 while keeping the expanded schema if R1 still operates properly. The advantage is zero loss of new data; the downside is needing to verify R1 code is compatible with current schema and constraints.

**Option B — Roll back code and database:** revert the R2 changesets. Appropriate only when data, constraints, release marker, and rollback SQL are verified safe; if R2 already wrote new data, schema rollback may lose data.

This is why the **expand–migrate–contract** strategy is usually safer than breaking changes in a single release:

1. Expand: add compatible new structures.
2. Migrate: transition data and deploy code in phases.
3. Contract: drop old structures only after compatibility is no longer needed.

Under this model, a code bug can be resolved by rolling back the application or applying a forward fix, without forcing destructive DDL rollbacks.

## 23. Spring Boot and Pipelines: Designate One Rollback Owner

A Spring Boot application can auto-run migrations on startup:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

Spring Boot auto-configuration is intended for changelog **update**, not for having the application automatically roll back the database when a code deploy fails. Rollbacks require a planned operational task with separate approval.

In CI/CD, you can use the Liquibase CLI, Maven, or Gradle plugin depending on the project. When migration/rollback runs as a standalone job, runtime Liquibase auto-run can be disabled per organizational deployment policy. Designate **one migration owner** per database and per release.

Before issuing a rollback command, verify:

- Exact target database and schema, with secured connection credentials.
- Changelog revision includes all necessary rollbacks.
- Matching Liquibase/driver versions, DBMS, and executors.
- Reviewed tag/count/date target.
- No other migration job or replica is attempting concurrent updates.
- Plans for locks, timeouts, and application impact.
- SQL previewed and approved.
- Backup/restore ready if reverse operations cannot recover data.

**DATABASECHANGELOGLOCK** coordinates Liquibase processes sharing the lock table, but does not prevent manual DDL, DBMS locks, or concurrent application writes.

## 24. Pre-Production Rollback Verification Workflow

A safe workflow:

**Step 1 — Establish the baseline:** record application revision, Liquibase version, DBMS, schema, structural snapshot, and critical row counts/states.

**Step 2 — Confirm scope:** inspect DATABASECHANGELOG to see which changesets ran; determine tag/count/date; list the exact changesets inside the rollback scope.

**Step 3 — Assess rollback feasibility:** evaluate which change types auto-generate rollbacks, which have explicit rollback blocks, and which lack a safe script.

**Step 4 — Generate SQL preview:** run the corresponding `rollback-*sql` command. Review DROP, UPDATE, DELETE, schemas, object names, WHERE clauses, and dependency ordering.

**Step 5 — Create a copy with realistic history:** prefer a clone/snapshot containing representative data on the same DBMS/version/configuration. Protect PII in test environments.

**Step 6 — Test rollback:** execute on the copy, then verify exit code, logs, schema, locks, data, and post-rollback history.

**Step 7 — Test re-update:** if rollback-then-reapply is an expected scenario, re-run the migration on the copy and check for duplicate keys, checksum issues, or data drift.

**Step 8 — Verify the application:** test the application version that will run post-rollback; confirm queries and constraints remain compatible.

**Step 9 — Prepare recovery:** backup/PITR, halt thresholds, approvers, execution owner, and an appropriate maintenance window.

**Step 10 — Execute and post-verify:** run under monitoring, verify DATABASECHANGELOG/schema/data, save release records, and log any incident report.

A passing validate run or rollback SQL preview does not prove production data will recover cleanly. **Testing on a database with anonymized or simulated realistic history and data** is non-negotiable for critical rollbacks.

## 25. Distinguishing Rollback Testing, Production Rollback, and Forward Fix

| Approach | Goal | When appropriate | Risk |
|---|---|---|---|
| **Rollback test** | Verify rollback definitions before release | In CI or disposable test databases | Overly simplistic tests miss bugs on real data |
| **Production rollback** | Revert a group of migrations on a live database | Clear scope/marker, backup, and data-safety evidence | May wipe data, hold long locks, drift code and schema |
| **Forward fix** | Create new changesets to repair current state | New data exists, destructive action is irreversible | Requires designing additional migrations and checking impact |
| **Restore/PITR** | Recover data from backups or transaction logs | Data destroyed and unreproducible via SQL | May lose valid transactions after the recovery point |
| **App rollback without DB rollback** | Mitigate code bug while schema stays compatible | Expanded schemas with strong backward compatibility | Must test old code against the new schema |

There is no rule that "rollback is always better than forward fix." On production schemas with significant new data and shared services, a **forward fix** can be less destructive. For a migration that just ran on a database not yet used by the application, automatic DDL rollback may fit better.

The decision depends on timing, blast radius, data reconstructibility, DBMS behavior, and cross-version application compatibility.

## 26. Common Pitfalls When Declaring Rollbacks

| Symptom | Possible cause | Resolution |
|---|---|---|
| Rollback command reports change cannot auto-roll back | Change type/DBMS lacks automatic rollback | Declare explicit rollback or plan forward fix/restore |
| DROP COLUMN succeeds but loses new data | Auto rollback only reverses schema, not values | Avoid dropColumn if data isn't saved; prepare backup |
| Rollback UPDATE modifies wrong rows | WHERE does not separate old data from post-migration writes | Save snapshot/changed key set or use forward fix |
| Rollback insert deletes referenced records | Reference code is already used by the application | Choose disable/deprecate; check foreign keys and data |
| Rollback delete fails to restore records | Data was not saved prior to delete | Restore from verified copy/snapshot |
| Rolled back to wrong checkpoint | Tag/count/date does not match actual release | Inspect DATABASECHANGELOG and preview changeset list |
| Rollback SQL differs between local and production | Different DBMS/driver/executor or changelog revision | Pin versions and test against target DBMS |
| Rollback hits lock/timeout | DDL/DML needs lock on objects actively used by the app | Inspect DBMS sessions, schedule maintenance, or switch strategy |
| Re-running update after rollback fails | Reverse SQL left state differing from baseline or new data conflicts | Test rollback–reapply cycle and fix design |
| Rollback block exists yet schema remains broken | Block only partially reverted or missed dependencies | Review full changeset and post-rollback state |
| MARK_RAN baseline then rollback tries to drop legacy table | Changeset was marked ran without creating the table | Check EXECTYPE and remove invalid destructive rollback plan |
| Editing old changeset causes checksum mismatch | Modified already-deployed content | Create a new changeset; never edit history to bypass errors |
| Rollback pipeline fails partway through | DDL autocommit/runInTransaction false or insufficient privileges | Investigate what took effect; follow recovery runbook |
| Older Spring Boot version crashes after rollback | Schema/data incompatible with older code | Test app–database version pairs before acting |

Classify these errors by **rollback SQL**, **database state**, **Liquibase history**, and **application compatibility**. Never delete DATABASECHANGELOG rows or run clearCheckSums as a substitute for data recovery.

## 27. Hands-On Lab: Automatic Rollback and Explicit Rollback

Practice on a **disposable database**, never production.

### Step 1 — Create a table using an auto-rollbackable change type

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-category
      author: lab-team
      changes:
        - createTable:
            tableName: demo_category
            columns:
              - column:
                  name: code
                  type: varchar(30)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: label
                  type: varchar(100)
                  constraints:
                    nullable: false
~~~

No rollback block is included. On a DBMS supported by Liquibase, inspect the rollback preview to see what dropTable statement the tool plans to generate. **Do not create data you need to keep** in this table during the lab.

### Step 2 — Insert data with an explicit rollback

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-002-insert-category
      author: lab-team
      changes:
        - insert:
            tableName: demo_category
            columns:
              - column:
                  name: code
                  value: NORMAL
              - column:
                  name: label
                  value: Normal
      rollback:
        - delete:
            tableName: demo_category
            where: "code = 'NORMAL'"
~~~

In this step, explicit rollback works only because NORMAL is dummy data created in a test database with no dependent tables.

### Step 3 — Set a rollback checkpoint

After 001 and 002 succeed on the test database, attach a test tag recorded in history or use an inspectable count target. If planning to test rollback-count, note that each **changeset** counts as one, not each column or SQL statement.

### Step 4 — Add a new changeset

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-003-add-category-active
      author: lab-team
      changes:
        - addColumn:
            tableName: demo_category
            columns:
              - column:
                  name: active
                  type: boolean
~~~

On supported DBMSs, addColumn can be automatically rolled back via dropColumn.

### Step 5 — Preview and test rolling back the latest changeset

Run validate, inspect status, generate the SQL preview, and execute update on the test database. Then generate rollback-count-sql with count=1, verifying the planned SQL touches only changeset 003. If appropriate, run rollback-count 1 on the disposable database and confirm the active column no longer exists.

### Step 6 — Test rolling back the data changeset as well

If you want to also revert changeset 002, confirm the explicit rollback deletes only code NORMAL and has no dependent data. Test on a fresh database or saved snapshot, then cross-check DATABASECHANGELOG and row contents.

### Step 7 — Verify rollback–reapply

Run update again with the original changelog. Confirm the rolled-back changesets are evaluated and re-executed, and the table and data are recreated as expected. Note the difference between **DDL creation with automatic rollback** and **data requiring explicit rollback**.

### Step 8 — Test an unsafe scenario

On a separate test database, after running 002, create another record referencing code NORMAL or modify label via a simulated application. Observe that a rollback delete may be blocked or wipe out post-migration edits. Conclusion: a syntactically valid rollback declaration is not guaranteed to be business-valid.

## 28. Pre-Release Checklist for Changesets with Rollbacks

- [ ] Know which change types have automatic rollback on the **exact target DBMS/version**.
- [ ] Non-auto-rollbackable change types have explicit scripts or an alternative recovery plan.
- [ ] Rollbacks were reviewed alongside forward changes, not written during an incident.
- [ ] Clear distinction maintained between transaction rollback, Liquibase rollback, restore, and app rollback.
- [ ] All DROP TABLE/COLUMN and DELETE operations have been assessed for data impact.
- [ ] Rollback UPDATE has evidence pinpointing affected rows and pre-change values.
- [ ] Rollback INSERT will not delete data already referenced by another application.
- [ ] Rollback SQL/scripts are packaged in the artifact using stable paths.
- [ ] DBMS, dialect, privileges, delimiters, and executors match the target environment.
- [ ] Verified rollback scope by tag/count/date and expected changeset count.
- [ ] Generated and reviewed rollback SQL, not just forward SQL.
- [ ] Tested rollback on the real DBMS using a copy with representative schema/data.
- [ ] Tested rollback–reapply when that operational scenario is possible.
- [ ] Cross-checked DATABASECHANGELOG, EXECTYPE, and object states post-rollback.
- [ ] Reviewed MARK_RAN or baseline changesets before dropping objects.
- [ ] Evaluated transactions, DDL autocommit, locks, and execution time.
- [ ] Never edited released changesets to dodge checksums.
- [ ] Backup/PITR or forward-fix plan ready when reversal is unsafe.
- [ ] CI/CD has approvers, a single migration owner, and a rollout halt mechanism.
- [ ] Post-rollback application version verified against the corresponding schema/data.
- [ ] Post-verification completed and release record logs checkpoint, revision, results, and residual risks.

**Key takeaway:** **automatic rollback** lets Liquibase generate reverse operations for certain change types and DBMSs; **explicit rollback** lets developers declare specific revert steps, especially for hand-written SQL or data. Neither is a backup, and neither guarantees recovery of lost values. Reliable rollbacks require clear scope, SQL previews, testing on databases with realistic history, understanding transactions/locks, a data recovery plan, and unified coordination with Spring Boot or CI/CD.
