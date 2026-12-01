
# Consequences of MARK_RAN for History and Re-Execution

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data evolution through changelogs, changesets, preconditions, checksums, and deployment history. Preconditions check database state before applying changes. When a precondition fails, configuring **onFail: MARK_RAN** causes Liquibase to **record the changeset as processed without executing the changes inside that changeset**.

This mechanism is useful when bringing a legacy database under Liquibase management or when an object already exists legitimately. However, MARK_RAN also easily masks omissions: a migration never created the table or column, while history indicates the changeset is no longer pending. On subsequent regular `update` runs, Liquibase relies on history to decide whether a changeset needs to run. Therefore, understanding **the consequences for DATABASECHANGELOG, actual state, and re-execution behavior** is essential before using MARK_RAN.

This article in the **Preconditions** chapter addresses key questions: when does MARK_RAN occur; what does it record in history; why is the changeset normally not retried on the next update; how do checksums, runOnChange/runAlways, and rollbacks interact with it; and how to verify results safely across development, staging, production, Spring Boot, and CI/CD.

## 1. What Is MARK_RAN?

**MARK_RAN** is a handling option for **a failed precondition** at the changeset level. When a changeset has not yet been recorded as executed, Liquibase evaluates its conditions to decide whether execution is permitted. If the precondition returns **false** and the changeset declares `onFail: MARK_RAN`, Liquibase **skips the changeset's changes yet creates a history row with execution type MARK_RAN**.

In short:

> MARK_RAN means "mark the changeset as processed in history," **not** "Liquibase finished executing the DDL/DML inside the changeset."

Separate three events:

| Event | Meaning |
|---|---|
| Changeset is read from changelog | Liquibase identifies id, author, path, and configuration |
| Precondition fails and onFail=MARK_RAN | Liquibase decides not to execute changes, yet records the changeset via MARK_RAN |
| Changeset executes normally | Liquibase executes changes and records the corresponding execution type, usually EXECUTED |

Once a MARK_RAN record exists, the history table can tell an auditor that the changeset **did not execute via the normal path**. However, commands that only ask which changesets remain **pending** will not flag any problem, because the changeset already has a history entry.

## 2. Why Do Development Teams Want to Use MARK_RAN?

Several practical situations:

1. **Adopting a legacy database into Liquibase:** a table was created manually before any changelog existed; the team wants to record the changeset describing that table without creating it again.
2. **Synchronizing environments with different initialization histories:** database A was built with Liquibase, while database B already contains part of the equivalent schema.
3. **Conditional forward rollout:** a change was already applied through another mechanism and the team wants to guarantee Liquibase does not try to run it again.
4. **Backward-compatible migration handling:** an object already exists validly so its creation step can be considered fulfilled, provided actual structure is verified.

All of these are problems of **reconciling state before recording history**. If a table shares the same name yet lacks columns, has wrong data types, or differs in constraints, marking MARK_RAN allows the database to remain out of sync.

Consequently, use MARK_RAN only when the team has a strong **invariant** or verification criterion proving that skipping the operation will not violate the release's technical requirements.

## 3. Failed Precondition vs. Precondition Evaluation Error

Two handling paths must be kept separate:

- **onFail:** applies when the precondition evaluates successfully yet returns **false/unsatisfied**. For example, requiring a table not to exist when it already exists.
- **onError:** applies when evaluating the precondition **raises an error**. For example, inability to read metadata, a syntax error in a check SQL query, or an account lacking required privileges.

An illustrative declaration:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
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
~~~

Meaning of this snippet:

- Table customer **does not exist**: `tableExists` reflects reality as false; the `not` operator makes the overall condition pass when the table is **absent**. Liquibase then runs `createTable`.
- Table customer **already exists**: `not tableExists` fails; `onFail: MARK_RAN` skips `createTable` and records MARK_RAN.
- Liquibase **cannot evaluate** the condition: `onError: HALT` halts execution instead of treating a check error as valid grounds to mark it processed.

The difference between fail and error matters operationally: **being unable to verify state** is not the same as **having verified that it is safe to skip the change**.

## 4. Valid Scope for MARK_RAN

Preconditions can be placed at different scopes, specifically **changelog-level** or **changeset-level**. Options `MARK_RAN` and `CONTINUE` are for **changeset-level** preconditions; at the changelog level, you cannot arbitrarily use MARK_RAN as a way to mark an entire file as ran.

Example inside a changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-customer-index
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - not:
            - indexExists:
                indexName: idx_customer_email
                tableName: customer
      changes:
        - createIndex:
            indexName: idx_customer_email
            tableName: customer
            columns:
              - column:
                  name: email
~~~

Interpretation: if the index already exists per the checked condition, skip creating it and mark the changeset processed. Yet **checking only the index name is still insufficient** to prove the index covers the right columns, column order, uniqueness, or DBMS options. For important objects, perform additional structure checks or run a dedicated verification step.

When a large change has multiple conditions and operations, consider splitting it into smaller changesets. Marking MARK_RAN on a changeset containing three operations skips **all three operations**, even if the condition only relates to one of them.

## 5. Decision Table: States Before and After Update

Consider a customer table-creation changeset with `not tableExists` and `onFail: MARK_RAN`. Assume no other changelog filters, no existing history for the changeset identity, and no runAlways/runOnChange.

| State Before Update | Precondition Result | Do Changes Run? | Typical History Result |
|---|---|---|---|
| Table customer does not exist | Pass | Yes, creates table | EXECTYPE=EXECUTED |
| Table customer exists with right structure | Fail | No | EXECTYPE=MARK_RAN |
| Table customer exists with wrong structure | Fail | No | EXECTYPE=MARK_RAN, **drift risk** |
| Insufficient privileges to inspect metadata | Evaluation error | No, with onError=HALT | Halts; not treated as complete |
| Changeset already has history from prior run | Normally not re-evaluated | No | Retains recorded status, barring special flags |

The most dangerous point is that both "right structure" and "wrong structure" produce **the exact same MARK_RAN outcome** if the precondition only checks existence. Liquibase cannot infer an object's full business semantics from a simple existence check.

Therefore, **MARK_RAN does not prove the schema is right**. It only proves the execution pipeline chose to mark the changeset per its precondition and history rules.

## 6. What Does MARK_RAN Record in DATABASECHANGELOG?

Liquibase uses the default history table **DATABASECHANGELOG** on each database to record changesets that ran or were processed via special policies. A record typically includes fields such as:

| Column | Notable Data |
|---|---|
| ID | `id` from the changeset |
| AUTHOR | `author` from the changeset |
| FILENAME | Effective changelog path, or configured logicalFilePath |
| DATEEXECUTED | Timestamp when Liquibase recorded processing the changeset |
| ORDEREXECUTED | Sequence order recorded by Liquibase |
| EXECTYPE | Execution status; **MARK_RAN** for marked cases |
| MD5SUM | Checksum recorded per Liquibase version rules |
| DESCRIPTION / COMMENTS | Operation description and comments recorded by Liquibase |
| LIQUIBASE | Liquibase version info saved in history |
| DEPLOYMENT_ID | Update batch identifier generated by Liquibase in supported versions |

The exact column set and how certain values are updated depend on Liquibase version and configuration. Keep in mind that **EXECTYPE=MARK_RAN differs from EXECTYPE=EXECUTED**. Both keep the changeset out of normal pending lists, yet they **do not prove the same process occurred**.

A reference query for investigation:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM,
    COMMENTS
FROM DATABASECHANGELOG
WHERE ID = '001-create-customer'
  AND AUTHOR = 'schema-team';
~~~

Because changeset identity also depends on changelog path, verify **FILENAME** for exact matching. To list all marked changesets on a target database:

~~~sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE
FROM DATABASECHANGELOG
WHERE EXECTYPE = 'MARK_RAN'
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

These are read-only investigation queries; run them against the exact database, schema, and history table name of the target environment. Never directly edit DATABASECHANGELOG to change EXECTYPE or make a migration look executed.

## 7. What Happens on the Next Update?

This is the single most important operational consequence of MARK_RAN.

Suppose:

1. Day 1: the customer table already exists.
2. Changeset `001-create-customer` has precondition `not tableExists` with `onFail: MARK_RAN`.
3. Liquibase runs update; the precondition fails, does not create the table, and records `001-create-customer` with EXECTYPE=MARK_RAN.
4. Day 2: the customer table is manually dropped or discovered to be missing columns.
5. The pipeline runs `update` again with the same changelog.

**Normally changeset 001 will not re-run automatically**, because Liquibase already holds a history record for that changeset's identity. The fact that the customer table no longer exists **does not cause Liquibase to re-evaluate the precondition** for an already recorded changeset, unless special re-run configuration/policies apply.

Thus, never think:

> "Tomorrow, if the condition holds, Liquibase will go back and run the changeset that was MARK_RAN."

That is not default behavior. `MARK_RAN` is a decision with lasting effects on history, not a "temporarily skip and retry" queue mechanism.

If the system needs to retry on a later update, `onFail: CONTINUE` has a different meaning: the changeset is not marked complete when the precondition fails and can be reconsidered on the next update per Liquibase rules. Still, CONTINUE is only appropriate when the team **intentionally wants the change kept pending**, never to mask a schema missing mandatory objects.

## 8. Comparing HALT, WARN, CONTINUE, and MARK_RAN

Common **onFail** policies at the changeset level carry distinct meanings:

| onFail | High-Level Outcome When Precondition Fails | Recorded as Processed? | When to Consider |
|---|---|---|---|
| **HALT** | Stops migration and reports error | Does not mark change complete | Mandatory safety condition; invalid state must be fixed first |
| **WARN** | Logs warning and continues update flow; not a "skip" mechanism | Not replaced by MARK_RAN; changeset may continue executing | Informational/advisory condition, non-mandatory |
| **CONTINUE** | Skips changeset this run and continues to other changesets | Normally does not record changeset as ran | Want to retry on a future update if conditions may change |
| **MARK_RAN** | Skips changes block and marks changeset processed | **Yes**, with status MARK_RAN | Verified the desired object/state is already validly present |

This table summarizes behavior conceptually; exact error messages and execution order also depend on precondition scope and Liquibase version. Verify on your project's exact version.

A quick selection guide:

- **If missing condition could corrupt data:** HALT.
- **If condition is purely advisory and operation remains safe:** consider WARN.
- **If changeset must wait until condition becomes ready:** CONTINUE.
- **If operation's outcome is already validly satisfied and we want to close it in history:** MARK_RAN.

Never choose MARK_RAN just to make a pipeline return success. An `update` finishing with zero errors does not prove the application will work against the final schema.

## 9. Anti-Pattern: Inverting the Condition Causes Wrong Marking

Suppose the goal is **create the customer table if it does not exist yet**. A common bug:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: wrong-create-customer
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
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
~~~

This snippet has **inverted logic**:

- Table does not exist: `tableExists` fails → changeset gets **MARK_RAN**, and the table **is never created**.
- Table already exists: `tableExists` passes → Liquibase tries to **CREATE TABLE** again and risks a duplicate-name error.

Matching the goal "create if not exists" requires **NOT tableExists**, e.g.:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - onError: HALT
  - not:
      - tableExists:
          tableName: customer
~~~

Yet even logically correct syntax does not make MARK_RAN safe enough for production on its own: you must verify the existing table is **equivalent** to the one the changeset would create. If unknown, halt to inspect rather than marking.

## 10. Multiple Operations in One Changeset: Why MARK_RAN Is Risky

Consider a changeset with two changes:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-customer-extended
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - not:
            - columnExists:
                tableName: customer
                columnName: status
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
        - createIndex:
            tableName: customer
            indexName: idx_customer_status
            columns:
              - column:
                  name: status
~~~

If the status column **already exists**, the precondition fails and **both addColumn and createIndex are skipped**. Suppose the column exists while the index does not; the database ends up missing the index while history shows the changeset as MARK_RAN.

A better design is **separating one independent goal per changeset**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-customer-status
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
        - not:
            - columnExists:
                tableName: customer
                columnName: status
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)

  - changeSet:
      id: 004-create-customer-status-index
      author: schema-team
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
        - not:
            - indexExists:
                tableName: customer
                indexName: idx_customer_status
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_status
            columns:
              - column:
                  name: status
~~~

Splitting changesets gives both objects independent conditions and clearer history. Even so, checking a column or index by name alone must still be supplemented with verifying data types, constraints, and index definitions where they matter.

**Rule:** a changeset's precondition should prove that **skipping the entire changes block** is safe, not merely that one small operation inside it can be skipped.

## 11. MARK_RAN Is Not SQL Idempotency

A change is **idempotent** when running it repeatedly always brings the database to the same desired state. For example, some DBMSs support `CREATE TABLE IF NOT EXISTS`. Yet "no error when table already exists" does not mean "table exists with the right structure." A malformed table can still be silently bypassed without repair.

MARK_RAN also differs from idempotency in these ways:

- MARK_RAN is a **history recording decision**.
- Idempotency is an **operation property** across one or multiple runs.
- A MARK_RAN changeset may contain statements that never ran at all, even if those statements were written idempotently.
- A migration with idempotent SQL still needs proper history, version control, preconditions, and validation.

Technical options to distinguish:

| Approach | Result |
|---|---|
| Generic Liquibase change types | Generates DBMS-appropriate SQL for supported changes |
| Precondition + HALT | Disallows deployment when state fails expectations |
| Precondition + CONTINUE | Temporarily skips and keeps changeset eligible next run |
| Precondition + MARK_RAN | Marks changeset processed without executing changes when condition fails |
| Idempotent SQL | Reduces errors when an operation repeats, yet does not record baseline decisions itself |
| New forward-fix changeset | Preserves clear history when already deployed schema/data need changes |

Do not use MARK_RAN as a default wrapper around every `createTable`, `addColumn`, or `createIndex`. It is a deliberate tool to **reconcile history with verified state**, not a blanket way to eliminate migration risks.

## 12. Verifying Schema Equivalence Before MARK_RAN

If a table already exists from legacy migrations, manual scripts, or a Flyway-to-Liquibase transition, the team must define criteria for "equivalence" rather than checking names alone.

For the customer table, minimal verification might require:

1. Table exists in the right schema or catalog.
2. Columns id, email, and status exist as required.
3. Data types, lengths, nullability, and default values match.
4. Primary key, unique constraints, foreign keys, and indexes match.
5. If data exists, business invariants still hold.
6. Table privileges and application accessibility are proper.
7. The application revision being deployed is compatible with the existing structure.

Preconditions can use checks such as `tableExists`, `columnExists`, `indexExists`, `primaryKeyExists`, and `sqlCheck` depending on Liquibase version and DBMS.

For complex structures, you may need an independent check querying DBMS metadata and comparing schema snapshots. A single simple precondition cannot guarantee full structural correctness in every scenario.

If any key requirement is missing, **do not mark complete** just because a table/column shares the name. Prefer HALT to investigate or add a supplemental changeset bringing the schema to the target state.

## 13. Adopting a Legacy Database Without Wrongly Marking It

Bringing an existing database into a Liquibase workflow is often called **baseline** or **adoption**. MARK_RAN is sometimes used for one or a few changesets whose objects already exist. However, across large numbers of objects, repeating `onFail: MARK_RAN` carelessly can introduce subtle drift.

A practical workflow:

**Step 1 — Lock down current state.** Document DBMS, version, schema, application version, and a structural snapshot; ensure reliable backups for recovery.

**Step 2 — Identify existing changes.** Compare the legacy database schema against the master changelog and corresponding code revision.

**Step 3 — Classify each changeset.** Which changesets already have genuinely equivalent results; which are net-new; which need transitional fixes.

**Step 4 — Choose a baseline strategy.** You might use verified MARK_RAN for select changesets, or history-sync commands like `changelog-sync` under a dedicated process. The two mechanisms are not mechanical substitutes.

**Step 5 — Test on a copy.** Run validate, check status, generate preview SQL, apply migrations on a copy of the legacy database, and inspect history and live structure.

**Step 6 — Deploy under supervision.** Record who approved the baseline, changelog revision, which changesets were marked, equivalence proof, and recovery plan.

**Step 7 — Continue normal migrations.** Post-baseline, new changesets should follow incremental history. Never maintain ad-hoc MARK_RAN rules forever to hide differences between databases.

During baselining, **never treat status showing zero pending changesets as complete success**. True success requires **schema and data matching application requirements**.

## 14. How Does MARK_RAN Differ from changelog-sync?

Both can record changesets in history without executing their changes, yet their purpose and controls differ.

| Criterion | MARK_RAN via Precondition | changelog-sync |
|---|---|---|
| Decision unit | A changeset with preconditions, based on condition result | Changesets targeted by the history-sync command per changelog and invocation flags |
| Trigger | When precondition fails under onFail: MARK_RAN | Explicit sync action requested by operator/pipeline |
| Typical purpose | Accept an existing equivalent object/state | Synchronize history when adopting/baselining a verified state |
| Effect | Marks changeset, skips its changes block | Records status without running change blocks |
| Risk | Weak condition lets broken schema be marked processed | Syncs changesets whose effects are not actually on the database |
| Minimum verification | Precondition evidence and final schema | Full comparison of changelog against target schema/data |

Never run `changelog-sync` recklessly to "clear pending items" and never sprinkle MARK_RAN everywhere just to get past the update step. Either way, verify that every marked changeset genuinely corresponds to actual database state.

A note on terminology: the history table may show EXECTYPE values like MARK_RAN, yet interpreting each entry requires reading **logs and release records** together. Never guess the exact cause from the EXECTYPE column alone without command context.

## 15. Impact on Checksums and Future Changelog Edits

Liquibase uses checksums to detect edits to already recorded changeset contents. When a changeset has a MARK_RAN history row, **do not treat it as "never ran so we can edit anything."** Liquibase can still compare changeset identity and checksum according to the active version's rules.

Example:

1. Changeset 001 gets MARK_RAN because the customer table already exists.
2. A developer notices another environment lacks the email column.
3. The developer edits SQL inside changeset 001 itself to add the column.
4. The next run can hit checksum issues or changed history-matching behavior, depending on Liquibase version and changeset attributes.

Even if an edit does not throw a checksum error, modifying a recorded changeset creates **unreproducible history**: older databases were marked under previous content, while fresh databases apply the new content.

Safety rules:

- Keep **id, author, and effective changelog path** stable.
- Avoid editing any changeset already recorded in any shared environment.
- When adding columns, constraints, or backfills, **create a new changeset**.
- Never use `clearCheckSums`, `validCheckSum`, or manual DATABASECHANGELOG edits to silently legitimize unreviewed edits.
- When upgrading Liquibase, test checksum and history behavior on a database copy before production.

Special attributes like `runOnChange` and `runAlways` require deliberate design; they do not replace immutability rules for standard schema migrations.

## 16. Do runOnChange and runAlways Re-Run MARK_RAN Changesets?

By default, a changeset recorded with MARK_RAN is normally treated by Liquibase as **processed** and skipped on subsequent updates. Two attributes can affect re-execution selection:

- **runOnChange:** the changeset may be re-evaluated when content tracked by Liquibase's checksum changes per that version's rules.
- **runAlways:** the changeset is designed to be evaluated on every eligible update, even when history already exists.

If a changeset has both `onFail: MARK_RAN` and a re-run flag, it can **be re-evaluated** during certain subsequent updates. This requires specific analysis and testing on your Liquibase version.

Never assume adding `runAlways: true` to an old changeset will fix a drifted database:

- If the condition still fails, the changeset may simply be marked again instead of running the desired fix.
- If the condition passes later, the operation may execute in an unintended context.
- Non-idempotent operations or ones with data side effects can run repeatedly.
- Changing attributes on an already recorded changeset demands checking history and checksum impacts.

Therefore, **do not use runAlways/runOnChange as a default "retry button" for MARK_RAN**. For broken schema, the clearer fix is creating a new changeset that verifies and repairs the exact gap.

## 17. MARK_RAN and Rollback: Never Assume What Exists to Undo

Rollback reverses the actual effects of a migration. The catch with MARK_RAN is that **the changes block never executed**, yet the changeset has a history row.

Example changeset declaration:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-create-customer-legacy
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

If the customer table existed beforehand, the changeset may get MARK_RAN. Yet the declared rollback `dropTable` will **drop the pre-existing table**, making no distinction between a table created by the changeset and one created by a legacy system, **if** that statement executes.

Never assume Liquibase automatically knows the table "does not belong" to a MARK_RAN changeset and will always skip its rollback. Changeset selection and rollback generation/execution must be verified with preview commands and tested against the real DBMS.

A safe rollback workflow:

1. Identify all `EXECTYPE=MARK_RAN` rows within the planned rollback scope.
2. Read the rollback sections of those changesets and determine true ownership of affected objects and data.
3. Generate preview rollback SQL if supported by your command and version.
4. Test impact on a database copy with matching history.
5. If rollback could destroy legacy table data, design a dedicated forward-fix or restore plan.
6. Execute only after confirming the rollback target, backups, and application compatibility.

Especially when rolling back by count or by tag, know **exactly which changes the tool selects**; never guess from include order alone. In systems baselined with MARK_RAN, rollout and rollback need special procedures unlike a database built purely from Liquibase.

## 18. Data and Downstream Changeset Dependencies After MARK_RAN

A MARK_RAN changeset can cause downstream changesets to execute under false assumptions.

Example:

~~~text
001-create-customer      -> MARK_RAN because customer table already exists
002-add-customer-status   -> Executes addColumn
003-backfill-status       -> Executes UPDATE
004-add-status-not-null   -> Adds constraint
~~~

If the legacy customer table lacks an id column or has an unexpected email type, changeset 002 may succeed while the application fails later. If legacy data contains invalid values, step 003 or 004 may fail.

Crucially: **MARK_RAN on 001 does not mean Liquibase validated every invariant of 001**. Downstream changesets cannot rely solely on history to assume the base schema is exact.

Add verification at transition milestones:

- Check essential columns, constraints, and data before dependent migrations.
- Add HALT preconditions for non-negotiable assumptions.
- Run migrations against both a clean database **and** a copy of the legacy database.
- Verify final schema, backfilled data, and application behavior.
- Document in release records why specific changesets received MARK_RAN.

This separates **Liquibase history** from **actual proof that data satisfies business requirements**.

## 19. Context, Label, DBMS, and MARK_RAN

A changeset can be excluded by context, label, or dbms filters before ever reaching its preconditions. Never confuse these states with MARK_RAN.

| Scenario | Accurate Concept | Automatically Creates EXECTYPE=MARK_RAN? |
|---|---|---|
| Changeset has dbms: postgresql while running MySQL | Filtered out by DBMS | No, simply unmatched filter |
| Changeset excluded by label filter | Filtered out by label | No, simply label excluded |
| Changeset excluded by context filter | Filtered out by context | No, simply context excluded |
| Changeset evaluated, precondition false, onFail=CONTINUE | Skipped this run, eligible next run | No, not MARK_RAN |
| Changeset evaluated, precondition false, onFail=MARK_RAN | Marked processed | **Yes** |
| Changeset has EXECUTED or MARK_RAN history | Already recorded in history | Normally no re-execution needed |

In particular, never attach `onFail: MARK_RAN` to a "test-only" changeset to guard production. Use context/label filtering paired with CI/CD guards and filter verification. Regular contexts may still be selected when no context filter is passed, so know the exact semantics of your Liquibase version and invocation.

If a step **must not run on the wrong DBMS**, use dbms filters or preconditions with HALT when rejecting an environment intentionally; never let it be MARK_RAN and counted as completed.

## 20. Spring Boot and CI/CD: Why MARK_RAN Is Easy to Miss

With Spring Boot, Liquibase can run automatically at application startup. Example configuration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

If a changeset gets MARK_RAN, startup can still continue if no other errors occur. Yet the application can still fail later when the skipped schema was not actually equivalent. Multiple Spring Boot replicas use Liquibase's lock to coordinate migration runs, yet **DATABASECHANGELOGLOCK does not validate correct schema structure**.

For CI/CD pipelines, a safe workflow includes:

1. **Input control:** use reviewed changelog revisions and build artifacts.
2. **Database identity:** confirm DBMS, database/schema, environment, and migration account.
3. **Validate:** verify changelog and preconditions are structurally valid.
4. **Status and preview:** inspect pending changesets and preview planned SQL using exact target settings.
5. **Test on representative databases:** cover both fresh databases and databases with legacy history, ideally matching production's DBMS/version.
6. **Execute migration:** run `update` inside an intentionally orchestrated job.
7. **Inspect history:** query DATABASECHANGELOG, especially any newly created EXECTYPE=MARK_RAN rows.
8. **Verify schema/data:** confirm key invariants were not bypassed.
9. **Record release metadata:** archive commit, artifact, job, environment, verification evidence, and rationale for any MARK_RAN.
10. **Deploy compatible application:** proceed only after mandatory checks pass.

Running `validate` and getting exit code 0 does not prove preconditions will not trigger MARK_RAN in production. Precondition outcomes depend on the real database, so test and inspect at the target environment.

A practical control rule: treat any **unexpected MARK_RAN** in a release as a signal requiring investigation before rolling out the application further; never treat it as equivalent to EXECUTED.

## 21. Hands-On Lab: Three Databases, Three Different Outcomes

Goal: clearly observe the difference between EXECUTED, MARK_RAN, and MARK_RAN masking schema drift.

### Preparation

Use three isolated test databases on the same DBMS type, all without any history record for changeset `001-create-customer`:

- **A — clean:** customer table does not exist yet.
- **B — valid legacy:** customer table exists with the exact expected structure.
- **C — broken legacy:** customer table exists yet lacks the email column or has the wrong data type for email.

Test changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: lab-team
      comment: Create customer if absent, mark history if table already exists
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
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
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer
~~~

### Trial Run

For each database, use the matching Liquibase configuration to:

1. Run validate.
2. Check status before update.
3. Preview expected SQL where applicable.
4. Run update on the test database.
5. Query DATABASECHANGELOG.
6. Inspect the customer table structure.
7. Run update a second time and observe whether the changeset re-runs.

### Expected Results

| Database | Changes Run on First Update? | Expected EXECTYPE | Final Schema Guaranteed Right? | Second Update |
|---|---|---|---|---|
| A — clean | Yes, creates table | EXECUTED | Verify after DDL | Normally does not re-run |
| B — valid legacy | No | MARK_RAN | Right **only if** equivalence was verified | Normally does not re-run |
| C — broken legacy | No | MARK_RAN | **Wrong**, despite history record | Normally does not self-heal |

The lab conclusion is that **A, B, and C may all show zero pending changesets after update**, yet only A and B can meet the target structure; C demonstrates that MARK_RAN does not guarantee correctness by itself.

### Testing State Changes After MARK_RAN

On database B after MARK_RAN, drop a vital column in the test database and run update again. Observe that changeset 001 normally does not re-execute. Never repeat destructive schema experiments in shared or production environments.

### Testing Rollback Inspection

On a copy of B, preview rollback SQL and evaluate how it could affect the legacy table if executed. Never run destructive rollbacks in live environments just "to see what happens"; to test behavior, use a disposable database and reset cleanly between runs.

## 22. Runbook When Unexpected MARK_RAN Is Discovered

Suppose a pipeline reports success, yet application logs show "column status does not exist." Querying DATABASECHANGELOG reveals an addColumn changeset with EXECTYPE=MARK_RAN.

Handle in order:

**Step 1 — Halt further rollout.** Do not deploy more application replicas/versions depending on that column while the schema is misaligned.

**Step 2 — Identify accurately.** Record database, schema, id, author, FILENAME, DATEEXECUTED, EXECTYPE, and changelog revision.

**Step 3 — Find the precondition behind MARK_RAN.** Inspect the deployed changelog revision for `onFail`, `onError`, `not` operators, schema/catalog scope, and parameter values.

**Step 4 — Inspect real schema and data.** Determine which columns exist, whether data types/constraints match, and whether drift or manual edits occurred.

**Step 5 — Assess impact.** Identify deployed app versions, SQL queries depending on the new schema, and any risk of miswritten or lost data.

**Step 6 — Choose remediation.** Create a new verified changeset to supply the missing object, or follow an approved recovery process. Avoid editing old changesets or manually editing EXECTYPE.

**Step 7 — Test on a copy first.** Run the corrective migration in an equivalent environment; verify schema, data, application, and rollback/forward-fix readiness.

**Step 8 — Deploy with monitoring and post-mortem.** Record root cause, revision, resolution evidence, and add tests to prevent recurrence.

Another case is possible: MARK_RAN was completely intentional because legacy schema was equivalent. In that case, do not "fix EXECTYPE to EXECUTED"; archive the evidence explaining why it is a valid state.

## 23. Common Misconceptions

| Claim | Reality |
|---|---|
| "MARK_RAN means the SQL executed cleanly" | False. Changes may **never have executed** despite MARK_RAN in history. |
| "If data/schema is missing, the next update will re-run it" | False under normal rules; the changeset is already recorded. |
| "Zero pending items in status means the schema is right" | False. MARK_RAN can hide drift if preconditions are too weak. |
| "tableExists is enough to accept any table structure" | False. Table names do not guarantee matching columns, constraints, or data. |
| "MARK_RAN and CONTINUE are the same" | False. CONTINUE usually does not mark completion and can be reconsidered later. |
| "Precondition errors should also use MARK_RAN" | Dangerous. Distinguish onError from onFail; check errors must halt without safety proof. |
| "Having a rollback block guarantees deleting only what the changeset created" | False. MARK_RAN does not prove the changeset created that object. |
| "You can edit a MARK_RAN changeset because its SQL never ran" | Bad practice; identity and checksum history can still be affected. |
| "Just add runAlways to fix it" | No. It can re-execute at the wrong time or repeat side effects. |
| "Rebuilding/restarting Spring Boot will auto-heal the schema" | No. Liquibase follows changeset history, not full target-state inference. |
| "MARK_RAN is the best way to keep every migration error-free" | False. Prefer verified migrations, HALT preconditions on bad state, and forward-fix changesets. |

## 24. Checklist Before Allowing MARK_RAN in a Release

- [ ] The changeset has a clear purpose and the team confirmed why MARK_RAN is needed.
- [ ] MARK_RAN is placed properly on a **changeset-level precondition**.
- [ ] **onFail** and **onError** are intentionally separated and declared.
- [ ] Logical direction is verified, especially when using `not`.
- [ ] The precondition proves skipping **the entire changes block** is safe, not just one sub-step.
- [ ] Evidence confirms actual structure and data match the migration goal.
- [ ] Name-only checks are not used alone when data types or constraints matter.
- [ ] Impact on downstream dependent changesets has been evaluated.
- [ ] Tested on **clean database**, **valid legacy**, and **broken legacy**.
- [ ] Verified DATABASECHANGELOG records, specifically **EXECTYPE=MARK_RAN**.
- [ ] Verified subsequent update behavior; never expect automatic re-execution.
- [ ] Did not edit id/author/file or checksums of already recorded changesets.
- [ ] Did not use runAlways/runOnChange as a quick patch for missing schema objects.
- [ ] Reviewed rollback and the risk of deleting legacy tables or data.
- [ ] Prepared backups or forward-fix plans for destructive migrations.
- [ ] CI/CD checks for unexpected MARK_RAN and verifies schema invariants.
- [ ] Spring Boot and migration jobs are coordinated consistently without relying solely on startup logs to declare schema valid.
- [ ] Release records document rationale, reviewers, and evidence for MARK_RAN changesets.

**Remember:** `onFail: MARK_RAN` is a decision to **record history in place of executing changes when a precondition fails**. Consequently, the changeset normally **will not re-run** on ordinary future updates, even if database state changes later. Therefore, use MARK_RAN only after verifying equivalent objects or data; verify via DATABASECHANGELOG, live schema, and migration tests. This preserves changelog reproducibility and cross-environment consistency when operating Liquibase with Spring Boot or CI/CD.
