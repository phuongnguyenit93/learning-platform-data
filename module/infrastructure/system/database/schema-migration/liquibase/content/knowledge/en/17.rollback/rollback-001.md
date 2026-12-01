# Distinguishing Migration Rollback, Backup Restore, and Forward Fix

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history. The hands-on portion emphasizes verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson belongs to the **Rollback** chapter and addresses the essential question when a database deployment encounters an incident: **should you roll back the changesets, restore from a backup, or create a new migration to fix forward?**

These three options are not equivalent:

- **Migration rollback:** executes the reverse operations designed for specific changesets.
- **Backup restore:** restores database state from a previously protected copy or point in time.
- **Forward fix:** creates new changes to move the database and application from the current state to a valid state, without attempting to revert to the old state.

Choosing the wrong option can lose recently created transactions, drop a column containing new data, restore an incompatible Liquibase history, or leave the application running on an incompatible schema.

After this lesson, you should be able to:

1. Describe the boundaries of each strategy and the types of state each strategy can modify.
2. Select an approach based on post-deployment written data, error severity, RPO/RTO, and the safety of reverse operations.
3. Design changesets with explicit rollbacks, preview rollback SQL, and avoid confusing rollbacks with transactions.
4. Explain the impact on DATABASECHANGELOG, DATABASECHANGELOGLOCK, checksums, and subsequent Liquibase runs.
5. Build an incident-response runbook containing stop, investigation, verification, execution, and post-verification steps.
6. Integrate recovery decisions into Spring Boot/CI/CD without introducing dangerous automatic retries or rollbacks.

## 2. A Running Scenario

An order management application has a purchase_order table containing status as a string. A new release includes:

- **Changeset A:** add the status_code column.
- **Changeset B:** backfill status_code from status_text.
- **Changeset C:** add a foreign key from status_code to the status reference table.
- **New application:** begins writing directly to status_code.

Suppose A and B have completed, and C fails because some reference codes are still invalid. Meanwhile, some instances of the new application have already started, and new orders have been created.

There are three recovery options worth considering:

1. **Rollback:** revert the changesets that already ran. However, if DROP COLUMN status_code runs, new orders that wrote only to that column may lose their status.
2. **Restore:** return the database to the pre-release snapshot. However, all valid orders and payments created after the backup point risk disappearing if the entire database is overwritten during restore.
3. **Forward fix:** keep the existing structure and data, clean up the invalid codes, add the missing migration, and complete the deployment. This approach can avoid losing new transactions, but requires verifying that the application and data remain compatible.

There is no single safe "undo" button for all cases. You must rely on the **actual database state**, the changes the application has already performed, and how each option affects new data.

## 3. Comparing the Three Approaches Side by Side

| Criterion | Migration rollback | Backup restore | Forward fix |
|---|---|---|---|
| Goal | Reverse selected changes | Return the database to a snapshot or recovered point in time | Repair current state with a new change |
| Primary tools | Liquibase rollback and declarative rollbacks | DBMS backup/PITR tools, verified snapshots | New changesets, data-repair SQL, controlled backfill jobs |
| Scope | Target changesets and related objects | Database, cluster, schema, or scope supported by the restore mechanism | Identified set of objects and records |
| Post-deploy new data | Risks being lost if rollback drops structure/data | May be lost when restoring overwrites back to an older point | Can potentially be preserved if designed properly |
| DATABASECHANGELOG history | May change according to the rolled-back changesets | Reverts to history at the backup point if restoring full metadata | Continues with new changesets, but partial state must be handled first |
| Execution time | Depends on the number of changesets and rollback SQL | Depends on size, backup/PITR capability, and topology | Depends on bug complexity and transition work |
| Prerequisites | Rollback is supported, tested, and still safe for current data | Valid, recoverable backup, recovery point, and reconciliation plan | Root cause and current state understood; verifiable fix available |
| Main risks | Reversal causes data loss or breaks application compatibility | Loss of new transactions, drift from external systems | Flawed repair logic, missed edge cases, or prolonged intermediate state |

What matters most is not which tool is more convenient, but **which approach brings the system to a valid state with acceptable damage and downtime**.

## 4. Distinguishing Transaction Rollback from Migration Rollback

Although both are called "rollback," they operate at two completely different scopes.

**Transaction rollback** occurs inside an uncommitted database transaction. If a DDL/DML statement inside a transaction fails and the DBMS supports it, the database can undo the uncommitted portion.

**Liquibase migration rollback** is an intentional operation that reverses changesets already applied according to history. Liquibase reads the changelog, identifies the changesets within the rollback scope, and executes the corresponding rollback steps in the appropriate order, usually the reverse of the apply order.

Illustrative diagram:

~~~text
Release
  +-- changeset A --> COMMIT
  +-- changeset B --> COMMIT
  +-- changeset C --> ERROR

Error in C does not automatically undo A and B.

To reverse A and B:
  requires targeted rollback command + viable rollback + data verification.
~~~

By default, Liquibase tries to run each changeset in a transaction when the DBMS supports it. The runInTransaction attribute can change this behavior; some DDL statements trigger an implicit commit or cannot run inside a transaction. Therefore, a migration rollback is **not synonymous with** a single atomic transaction spanning the entire release.

Even when a reverse SQL statement executes successfully, data generated after the new application was deployed may still not be restored to its correct business meaning.

## 5. How Does Liquibase Know What to Roll Back?

During an update, Liquibase identifies a changeset by **id, author, and changelog path** (or logicalFilePath when configured) and records execution details in **DATABASECHANGELOG**.

When rolling back, Liquibase needs to:

1. Connect to the right database and use the right changelog along with relevant parameters.
2. Determine the rollback target: tag, changeset count, or timestamp.
3. Identify the changesets in history that need to be reversed up to that target.
4. Find or generate an appropriate rollback operation for each target changeset.
5. Execute, update history, and report the result.

**Not every change type can be automatically reversed.** Some change types have auto rollback supported by Liquibase; others require an explicit rollback or cannot recover lost data.

Examples:

| Original change | Structural reverse operation | Issues to watch out for |
|---|---|---|
| createIndex | dropIndex | Queries may slow down; verify the index was created by the changeset |
| addColumn | dropColumn | Any new data in the column is lost |
| createTable | dropTable | Table may contain data written by the application |
| addForeignKeyConstraint | dropForeignKeyConstraint | Loses referential integrity guardrail |
| insert reference code | delete matching code | Code may already be referenced by orders |
| update business data | Restore old values if a reliable record exists | Reverse SQL cannot accurately guess original values |
| dropColumn/dropTable | No data-sufficient reversal from object name alone | Requires backup, data source, or separate recovery plan |

If a rollback does not exist or is not safe enough, **you should not add an arbitrary DELETE/DROP statement just to stop the tool from reporting an error**.

## 6. Designing Changesets with Explicit Rollbacks

Example of a changeset creating an index on an existing purchase_order table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: schema-team
      comment: Speed up order queries by creation time
      changes:
        - createIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_created_at
            columns:
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_created_at
~~~

This changeset has an **intentional** reverse operation: dropping the exact index it created. However, after rollback, the application or reports may suffer performance impact. Thus, "no data loss" is only one part of the safety evaluation.

A change that adds a column can be described as:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-002
      author: schema-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(20)
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: status_code
~~~

**Warning:** a DROP COLUMN rollback will delete data in status_code. If the new application has already written critical data into this column, rolling back can cause unrecoverable loss of information from the old structure.

Therefore, rollback safety must be evaluated not only by syntactically valid SQL, but by **the state of the data and application versions at the time the decision to revert is made**.

## 7. Tags, Count-Based Rollback, and Date-Based Rollback

Liquibase supports ways to select a rollback target such as tag, changeset count, or timestamp, depending on the version and CLI features in use.

### 7.1. Setting a Marker with a Tag

You can create a marker at the boundary between two releases. For example, a changeset marking the state before starting new migrations:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-baseline
      author: release-team
      changes:
        - tagDatabase:
            tag: before_release_2026_11

  - changeSet:
      id: 2026-11-19-add-order-index
      author: schema-team
      changes:
        - createIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_created_at
            columns:
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_created_at
~~~

This example assumes the purchase_order table and created_at column already exist. **A tag is a marker in Liquibase history, not a data copy**. Rolling back to a tag reverses the appropriate changesets after that marker; it does not automatically restore new business transactions.

### 7.2. Previewing Before Rolling Back

The following commands assume database connection and changelog path are already configured. Specific option syntax should be checked against your project's Liquibase version:

~~~bash
liquibase validate
liquibase history
liquibase rollback-sql --tag=before_release_2026_11
liquibase rollback --tag=before_release_2026_11
~~~

**rollback-sql** is used to preview the SQL Liquibase intends to execute, helping reviewers inspect ordering, objects to be dropped, and potential data-loss points. Only execute the actual rollback after reviewing the preview, data state, and application plan.

### 7.3. Rollback by Count

Selecting by changeset count may be suitable when the target is crystal clear, such as having just run a single standalone change. However, a release may include many changesets, including changes already used by the application. Counting without inspecting history easily picks the wrong scope.

### 7.4. Rollback by Timestamp

Date-based rollback depends on Liquibase history timestamps and the matching set of changesets. This is **not** a mechanism to restore the database to its exact state at an arbitrary second like DBMS point-in-time recovery; it still executes the rollback operations of deployed changesets.

**Principle:** tag/count/date are all ways to select the scope of a **migration rollback**; they do not replace backups or business data verification.

## 8. Why Having Rollback SQL Still Doesn't Guarantee You Can Roll Back

Consider three scenarios:

**Scenario A: the newly added column is not yet used.** A DROP COLUMN rollback may be acceptable if verified that no new data or business rules depend on the column.

**Scenario B: the newly added column already holds unique data.** DROP COLUMN destroys data with no recovery source. Even if Liquibase runs the rollback successfully, the system may become invalid from a business perspective.

**Scenario C: reference data is already in use.** A rollback DELETE of a new status code may violate a FOREIGN KEY or strip orders of meaning if foreign keys are not properly guarded.

Safety depends on:

- What data has been written since the migration ran?
- Is the change referenced by other tables, services, or reports?
- Can the current application version still run after reversing the DDL?
- Can the data that must be kept be reconstructed from backups, events, or reliable history?
- Does the reverse operation cause locks or downtime exceeding acceptable thresholds?

**A technically valid rollback is not synonymous with a business-valid rollback.**

## 9. Business Data and the Irreversibility Problem

Schema migrations can easily describe reversals at the DDL level; business data is often much harder.

Suppose a migration normalizes data:

~~~sql
UPDATE customer
SET phone_number = REGEXP_REPLACE(phone_number, '[^0-9]', '', 'g');
~~~

If multiple distinct source strings produce the same normalized result, the transformation may be **irreversible**. For example, phone numbers with spaces, hyphens, or parentheses can turn into the same digits-only string.

To return to previous values, you need a **reliable source storing old values**, such as a versioned reconciliation table, backup, audit history, or original data managed by the data owner. You cannot infer the original string from the normalized value alone.

Similarly, an UPDATE that merges multiple transaction statuses into a single new code can lose distinguishing information. In such cases:

1. Identify information-loss characteristics before deployment.
2. You may need to capture a snapshot of target data or a mapping log before converting.
3. Determine how to handle records added or modified after the migration.
4. If it cannot be safely undone, mark the change as **having no safe automatic rollback** and design a forward fix or selective data restore.

Do not use an empty rollback to imply that data has been restored. A change without an automatic rollback needs its own dedicated recovery runbook.

## 10. What Is Backup Restore?

**Backup restore** uses previously protected copies of data and metadata to recover a database. The scope can be an entire database, instance, cluster, or set of objects supported by administrative tools. It differs from migration rollback because it **does not rely on individual changesets to reverse SQL**.

Common mechanisms may include:

- **Full backup**: a complete copy at a specific time or consistent checkpoint.
- **Incremental/differential backup**: stores only changes according to the DBMS backup scheme.
- **Storage snapshot**: an infrastructure-level state capture, useful only if it meets database consistency requirements.
- **Point-in-time recovery (PITR)**: combines backups and transaction logs such as WAL/binlog to recover to a supported point in time.
- **Selective restore**: spins up a copy from backup and extracts the required records or objects, with a dedicated reconciliation process.

Specific names and limits vary across PostgreSQL, MySQL, SQL Server, Oracle, managed database services, and backup infrastructure.

**Having a backup file does not mean you have restore capability.** You must know whether the copy is consistent, whether enough logs exist to recover, whether it can be decrypted and accessed, and whether recovery has been tested successfully in an isolated environment.

## 11. RPO and RTO Determine Restore Strategy

Two critical operational concepts:

- **RPO — Recovery Point Objective:** the maximum time-based data loss a system tolerates during an incident.
- **RTO — Recovery Time Objective:** the target maximum time to restore service operation.

For example, a snapshot was taken at 10:00 and an incident is detected at 10:25. If you can only restore to 10:00, valid data created over those 25 minutes may be lost when overwriting. If PITR is available up to just before the faulty operation, the loss window can be reduced, though you must still identify the **truly safe point** and any valid transactions that interleaved.

| Context | Could restore be suitable? | What must be verified |
|---|---|---|
| Test database with no data that must be kept | Usually easy to consider | Properly configured snapshot that can be rebuilt |
| Production with no new writes after deployment | May be a straightforward option | Consistent backup and acceptable restore time |
| Production with many valid transactions after deployment | High risk if overwriting on restore | RPO, new transactions, and data recovery/replay plan |
| Bulk data destroyed with no exact reversal | Backup/PITR can be crucial | Recoverability and loss reconciliation |
| Only a few records need recovery | Selective restore may fit | Avoid overwriting the entire database; verify data relationships |

Actual backup/restore durations must be measured. A multi-terabyte database may fail to meet RTO even if the backup is completely valid.

## 12. Why Restoring the Entire Database Can Lose Valid Transactions

Consider this timeline:

~~~text
10:00  Consistent backup
10:05  Run release migration
10:08  New application opened to users
10:10  User creates order A
10:15  User pays for order A
10:20  Migration error detected
10:25  Recovery plan decided
~~~

If you restore and **overwrite** the database back to 10:00, order and payment information after 10:00 may disappear from the database, while the payment gateway or other systems still record those transactions. This is not merely losing a few rows: the system can **drift out of sync with external parties**.

To reduce risk, you may need to:

1. Pause or isolate write flows according to operational procedures.
2. Capture the current state to preserve evidence and post-incident data.
3. Spin up the backup/PITR on a **separate** database first, without immediately overwriting production.
4. Reconcile transactions that occurred between the restore point and the present.
5. Build a plan to replay/re-enter valid data if feasible and approved by the business.
6. Route traffic only after the restored database has been verified and the application is compatible.

Restoring separately to extract data may be more suitable than an overwrite restore when the goal is only to retrieve a subset of records or old values.

## 13. How Does Backup Restore Affect Liquibase History?

The **DATABASECHANGELOG** table resides inside the database managed by Liquibase. If you restore the entire database to a point before a release, Liquibase history can also revert to that point along with schema objects and data.

Consequences:

- Changesets executed **after the backup point** may no longer have history rows.
- The changelog and deployed application artifacts may still be the version **after** the backup point.
- On the next Liquibase run, those changesets may be seen as pending and attempt to run again.
- If only part of the schema/data is restored **without correspondingly restoring Liquibase history**, history and actual objects may become inconsistent.
- Side effects outside the database such as emitted events, API calls, sent notifications, or stored files do not automatically disappear when restoring the database.

Therefore, a restore runbook must include steps to **synchronize application versions, Liquibase configuration, migration history, and integrated systems**. You should not simply restore data and restart all instances with the latest artifact.

Do not manually insert or delete DATABASECHANGELOG rows to "make them match" without evidence and governance approval. Migration history must reflect reality, not merely pass validation.

## 14. What Is a Forward Fix?

A **forward fix** is a newly versioned change intended to move the system **from its current state to a valid state**. With Liquibase, the common approach is to add new changesets to the changelog and deploy them in a controlled order.

For example: a release created the status_code column and ran a backfill, but did not add all required reference codes; many new orders have already used status_code. Instead of running DROP COLUMN and losing new data, the team can:

1. Identify the missing reference codes and exact business rules.
2. Add the missing codes via a new changeset.
3. Fix records with invalid codes using a mapping approved by the data owner.
4. Verify no violating data remains.
5. Create or apply the missing foreign key.
6. Perform post-verification and reopen the deployment pipeline.

**Pros:** offers a chance to preserve new transactions and avoid reverting to an old schema. **Cons:** requires accurately understanding the root cause and partial state; a flawed fix can spread drift further.

Do not treat a forward fix as "skipping an error" via MARK_RAN. The goal is to **repair the actual state** and record a verifiable sequence of changes.

### A Very Important Limitation

If a previous changeset **failed partway through and remains pending**, simply appending a new changeset **after** it in the changelog may not let the pipeline reach the fix; Liquibase may continue failing on the old changeset.

In that case, a specific recovery plan is required: verify what was already applied, perform controlled cleanup or an approved history adjustment mechanism, and only then continue the changeset sequence. Do not arbitrarily modify a changeset that already ran in other environments, and do not use clear-checksums to hide partial state.

## 15. Forward Fix Example with a New Changeset

Suppose order_status and purchase_order.status_code already exist. The previous release missed the REVIEW status code, yet the application already started using it. Once the business confirms REVIEW is a standard code, it can be added via a dedicated changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003-add-review-status
      author: data-team
      comment: Add business-confirmed REVIEW status
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: order_status
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM order_status
              WHERE code = 'REVIEW'
      changes:
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: REVIEW
              - column:
                  name: display_name
                  value: Pending review
      rollback:
        - delete:
            tableName: order_status
            where: "code = 'REVIEW'"
~~~

**Conditions for this example to be safe:**

- The order_status table exists and has a key/mechanism preventing duplicate codes.
- REVIEW has been approved by the business owner regarding meaning and usage conditions.
- If REVIEW already exists, HALT to verify whether the data has the right meaning; do not automatically MARK_RAN.
- The rollback DELETE is safe only when REVIEW is **not yet referenced by business data**. If already in use, do not delete the code without resolving references.
- Older pending or partially failed changesets must be resolved beforehand per the runbook, rather than expecting this added changeset to bypass them on its own.

A forward fix is generally considered a **less destructive** change, yet it still requires post-verification and its own recovery strategy.

## 16. Decision Matrix: Rollback, Restore, or Forward Fix?

| Situation | Priority to consider | Why |
|---|---|---|
| Just created a performance-degrading index; no data dependencies | **Migration rollback** | Dropping the index may suffice to restore prior behavior |
| Just added a column; application has not written to the new column | **Migration rollback**, after verification | Can reverse DDL with minimal data loss |
| New column is already used by the application to write unique data | **Forward fix** | DROP COLUMN may destroy new data |
| Data was bulk DELETED with no other source | **Restore/PITR** or selective restore | May require a copy of pre-error state |
| Backfill used wrong mapping, but original values were saved in an audit table | **Forward fix or selective restore** | Original data is available for accurate repair without reverting the whole DB |
| Production database has many new transactions after the backup point | **Forward fix**, or restore with a replay plan | Overwrite restore risks losing valid transactions |
| Migration succeeded only partially; state is unclear | **Stop and investigate first** | Not enough evidence yet to choose a recovery action |
| Structural error with no new data, rollback already tested | **Migration rollback** | Can revert safely with low impact |
| Widespread data corruption where affected records cannot be bounded | **Restore/PITR** must be seriously evaluated | Need to recover a trustworthy baseline state |

This is **decision guidance**, not an automatic rule. You must evaluate urgency, RPO/RTO, topology, running applications, and related systems.

A useful decision question: **which option preserves the most valid data and provides verifiable evidence of the post-execution state?**

## 17. Incident-Response Workflow Before Deciding

When a migration issue is detected, separate **determining state** from **taking recovery action**.

### Step 1: Contain the error

- Pause the migration pipeline or auto-retry if it is failing.
- Do not repeatedly restart applications that auto-run Liquibase before understanding the state.
- If needed, block new writes to the affected feature following approved incident procedures.
- Do not automatically DROP/DELETE or overwrite-restore just to silence alerts faster.

### Step 2: Record the timeline

Record when the migration started, which changesets completed, when the new application was enabled, when new transactions occurred, and when the error was detected.

### Step 3: Inspect database state

Determine:

- Which tables/columns/indexes/constraints actually changed?
- Which data was updated or deleted?
- Are any long-running transactions, locks, or DDL still executing?
- Are changesets in EXECUTED, MARK_RAN, RERAN, or pending state?
- Has new business data been created after deployment?
- Which integrated applications/workers are reading or writing the new structure?

### Step 4: Evaluate all three approaches

- **Rollback:** is suitable rollback SQL available, and do new data and dependencies allow it?
- **Restore:** is there a verified backup, which recovery points are available, and are RPO/RTO acceptable?
- **Forward fix:** can we repair accurately from the current state and avoid losing new transactions?

### Step 5: Test in an isolated environment

Use a database copy with similar history and data whenever possible. Test the SQL preview, rollback, restore, or forward fix accordingly. Destructive experiments must never be done directly in production.

### Step 6: Execute with clear ownership

Ensure approvers, a deployment window, logging, and stop points. For a restore, coordinate infrastructure, applications, and external systems.

### Step 7: Post-verification

Do not only check that the command exited with success. Cross-check schema, data, DATABASECHANGELOG, business flows, performance, and application version.

## 18. Pre-Production Migration Rollback Checklist

| Question | Purpose |
|---|---|
| Does the tag/count/date target point to the exact release to reverse? | Avoid rolling back beyond scope |
| Which changesets will be reversed? | Identify dependencies and ordering |
| Has the rollback SQL been previewed? | Detect DROP/DELETE and data risks |
| Are there change types without automatic rollback support? | Avoid halting mid-rollback |
| Has post-deployment new data been checked? | Avoid deleting valid data |
| Is the current application compatible with the old schema? | Avoid restoring the database only to break the app |
| Will rollback DDL cause major locks/downtime? | Assess production impact |
| Is there a backup or supplementary recovery plan? | Prepare in case the rollback itself fails |
| Was it tested on a copy with matching history? | Confirm SQL and data behavior |
| Is post-verification of DATABASECHANGELOG and schema planned? | Confirm history matches actual state |

In particular, a rollback operation can **fail partway through**. If a few changesets were already reversed and a later step errors, investigate just as you would for a failed update; never assume an entire rollback is atomic.

## 19. Backup/PITR Restore Checklist

A restore runbook should clarify:

1. That the latest backup and corresponding incremental/log chain are **intact**.
2. The intended recovery point and acceptable data-loss window.
3. Required tools, credentials, access permissions, and encryption keys.
4. Which databases will be restored, and whether restoring breaks relationships with other databases/services.
5. Whether to restore to a **separate environment** first or restore in place.
6. How to preserve and handle transactions created after the restore point.
7. How to verify consistency, constraints, record counts, and business reconciliation.
8. How to re-align application versions, Liquibase configuration, and migration history.
9. How to switch traffic, control concurrent writes, and monitor after recovery.
10. Evidence of **actual restore drills**, not just checking that the backup job reported success.

With managed services, snapshot/restore operations may create a new instance or change endpoints. Planning connection cutover and handling concurrently generated data can be just as important as restoring the data itself.

## 20. Forward Fix Checklist

A solid forward fix plan requires:

- [ ] Identifying the root cause, not just the error symptom.
- [ ] Listing changes already in effect, missing steps, and corrupted data.
- [ ] Proving the fix will not overwrite new valid transactions.
- [ ] Designing new changesets with stable id/author, without altering deployed history.
- [ ] Including conservative preconditions and halt conditions if schema/data differ from expectations.
- [ ] Explicitly handling earlier changesets that failed or remain pending.
- [ ] Batching large data updates with checkpoints if needed.
- [ ] Testing on a copy with matching data and history.
- [ ] Reviewing validate, update-sql, and actual DML/DDL statements.
- [ ] Having a rollback or follow-up forward fix plan if the first attempt falls short.
- [ ] Defining measurable business criteria and post-verification checks.
- [ ] Updating the runbook so the same mistake does not recur.

Fixing forward is **not** re-running update on the same changelog with old assumptions. It is an intentional, versioned change with enough evidence to prove the state was repaired accurately.

## 21. DATABASECHANGELOG, Checksums, and Locking Across the Three Strategies

### 21.1. Rollback Modifies History Up to the Target

When Liquibase rolls back recorded changesets, history should reflect that those changesets are no longer in their previously applied state. If update runs again, they may be reprocessed according to current history and conditions. Therefore, keep changelog files and configuration consistent, and do not arbitrarily change id/author/logical path.

### 21.2. Restore Reverts Both Data and History When Restoring the Same Scope

A full restore can revert DATABASECHANGELOG to an older state. If a newer application version that auto-runs Liquibase is then started, changesets after the restore point may be reapplied immediately. That behavior may be right for a rebuild plan, but dangerous if external systems have not been reconciled.

### 21.3. Forward Fix Continues History Without Hiding Partial Errors

Typically, a forward fix adds new changesets and preserves old history. If an earlier changeset failed or applied partially outside a transaction, you must verify and resolve that state; do not use MARK_RAN or clear-checksums just to get the pipeline through.

### 21.4. DATABASECHANGELOGLOCK Does Not Make Rollback/Restore Atomic

DATABASECHANGELOGLOCK coordinates Liquibase runs. It **does not** protect business transactions, turn a sequence of DDL statements into one large transaction, or automatically restore backups.

If a migration process fails and the lock remains held, confirm no job is still running before handling the lock per operational procedures. Releasing the lock at the wrong time can cause two overlapping database update processes.

### 21.5. Checksums Are Not a Recovery Mechanism

Checksums detect certain modifications in recorded changeset contents. They do not restore lost data. Do not use clear-checksums as a substitute for investigating why the current schema differs from history or why a rollback failed.

## 22. Application Compatibility and the Expand–Migrate–Contract Strategy

In systems using rolling deployments, old and new application versions may run simultaneously. That is why rolling back a schema immediately after deploying new application code can be risky.

A risk-reduction strategy:

1. **Expand:** add new columns/tables without removing old structures, ensuring the old application still works.
2. **Migrate:** backfill and synchronize data while multiple application versions run concurrently.
3. **Contract:** drop old structures only when no dependencies remain and business evidence confirms safety.

If a rollout fails during expand or migrate, **rolling back the application** can be simpler than rolling back the schema, provided the new schema remains compatible with the old code. If data has already been written in the new structure, a forward fix is usually safer than dropping the column.

Once contract has been executed and old columns are dropped, the ability to roll back the application to the prior version may be lost. You must then evaluate restore/forward fix and the feasibility of reconstructing old data from verified sources.

**Principle:** the application rollback plan and the database rollback plan must be reviewed together, yet **must never be treated as the same operation**.

## 23. Spring Boot and CI/CD: Do Not Blindly Tie Database Rollback to Application Rollback

Spring Boot can run Liquibase at application startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

When multiple instances exist or a database is shared by multiple services, define a clear migration orchestration mechanism. A dedicated migration job in CI/CD often makes it easier to review SQL, set tag markers, run post-deployment checks, and actively manage incidents.

Typical release workflow:

~~~text
Validate changelog + preview SQL
        |
        v
Create/verify backup and set tag marker
        |
        v
Execute migration
        |
        v
Reconcile schema + data + DATABASECHANGELOG
        |
        v
Deploy/enable application features
        |
        v
Monitor and keep recovery plan ready
~~~

If migration fails, the pipeline must halt or branch to a defined incident-response workflow. Never automatically trigger a database rollback just because an application deploy failed, because the database may have already received new data that a rollback could delete.

In CI/CD, retain the following evidence:

- Git commit and artifact version containing the changelog.
- Liquibase/DBMS versions, required non-secret configuration, and contexts/labels.
- Validation results, previewed SQL, and migration history.
- Tag marker used when preparing the release.
- Pre/post-deployment data reconciliation results.
- Backup ID, usable recovery points, and drill results.
- Approved rollback/restore/forward-fix decision if an incident occurred.

## 24. Case Study: Order Data Already Has New Transactions

### Problem Statement

A release adds status_code and migrates old data from status_text. Then the new application starts writing status_code. Ten minutes later, the team discovers several statuses lack matching reference codes; the new foreign key cannot be added. During those ten minutes, the system accepted 2,000 new orders.

A backup exists immediately before the release, and addColumn declared a DROP COLUMN rollback.

### Analysis

**Migration rollback:** DROP COLUMN may wipe out status_code for the 2,000 new orders. Consider this only if you can prove no data will be lost or have a safe reverse data-migration plan, and the application is also compatible.

**Backup restore:** reverting the database to pre-release may lose the 2,000 new orders and payment actions. To use restore, you must evaluate RPO, PITR, an isolated restore copy, and a plan to process data created after the backup point.

**Forward fix:** if the new orders still have intact data, you can insert the missing reference codes and fix invalid records according to approved rules. Once data conforms, add the foreign key and run post-verification. This is often the preferred option to evaluate first if it can repair accurately without deleting new transactions.

**Prerequisite:** check where C failed and whether A/B were recorded properly in history. If C was partially applied, verify/clean up before continuing. Never simply append a new changeset at the end and assume Liquibase will get past the old error.

### Self-Check Questions

1. Can we roll back the new column just because the YAML has a rollback block? **No**, we must evaluate new data and application compatibility.
2. Does a pre-release backup automatically preserve the 2,000 new orders? **No**, if an overwrite restore reverts to the old point.
3. Can PITR be used like a tag-based migration rollback? **No**, the mechanism and scope are completely different.
4. Is DATABASECHANGELOG sufficient to prove all status codes are valid? **No**, data reconciliation is required.
5. If old values were saved in an audit table, can they support selective restore? **Yes**, provided valid changes made after the error point are preserved.
6. If changeset C is still pending and keeps failing, is appending a new changeset enough? **Not necessarily**, the error state and execution order must be resolved first.
7. Does rolling back the application automatically roll back the schema? **No**.

## 25. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Equating transaction rollback with migration rollback | Assuming the entire release is undone when one changeset errors | Distinguish transaction boundaries and changeset history |
| Running rollback SQL immediately upon seeing it | Deletes new data or breaks the application | Check data, dependencies, preview, and test copy |
| Overwrite-restoring production immediately on error | Loses transactions created after the snapshot | Evaluate RPO/RTO, restore separately, and reconcile |
| Treating a Liquibase tag like a database snapshot | Believing tag rollback recovers all data | Understand tags only mark migration history points |
| Appending a fix changeset while an old changeset still fails | Pipeline may never reach the fix | Resolve partial state and execution order first |
| Relying solely on DATABASECHANGELOG | Misses SQL that took effect outside transactions | Cross-check with catalog, data, and logs |
| Using clear-checksums to "recover" | Hides history edits without restoring data | Keep history immutable; use proper recovery procedures |
| Treating app rollback as equivalent to DB rollback | Breaks version compatibility | Plan app and database changes together |
| Never testing restore before an incident | Unusable backup or excessive RTO | Run drills and measure real recovery time |
| Using MARK_RAN to bypass a failed migration | History says "ran" while data is wrong | Use only when equivalent state has been proven |
| Deleting reference codes during rollback | Breaks FKs or loses data meaning | Check references; consider a forward fix |

## 26. Checklist Before Declaring Recovery Successful

- [ ] Identified incident root cause and impact scope.
- [ ] Confirmed no conflicting migrations/DDL or data jobs are still running.
- [ ] Have sufficient logs and timestamps to explain the handling process.
- [ ] Schema/constraints/indexes match the selected application version.
- [ ] DATABASECHANGELOG accurately reflects the state of executed changesets.
- [ ] No uninvestigated checksum errors remain.
- [ ] Reconciled business data and reference data.
- [ ] Post-deploy transactions were preserved or handled according to approved policy.
- [ ] External systems reconciled if integrated events/payments exist.
- [ ] Verified login, reads/writes, critical business flows, and performance.
- [ ] Confirmed RPO/RTO if restore occurred and documented unrecoverable data.
- [ ] Recorded decision, executed commands, evidence, and approver.
- [ ] Put preventive measures in place to avoid recurrence.

## 27. Key Takeaways

**Migration rollback, backup restore, and forward fix are three tools for three distinct recovery problems.** Rollback reverses changesets according to history; restore recovers state from a copy or point in time; forward fix applies new changes to repair the existing state.

No single option automatically preserves all valid data and every integrated system. Before choosing, understand **actual database state, post-deploy data, reversibility, RPO/RTO, and running application versions**.

With Liquibase, version changelogs and rollbacks, preview SQL, preserve DATABASECHANGELOG history, rehearse backup/restore, design releases around expand–migrate–contract, and verify post-deployment. The ultimate goal is not "making the rollback command succeed," but **bringing the database and application back to a consistent, business-valid, and explainable state**.
