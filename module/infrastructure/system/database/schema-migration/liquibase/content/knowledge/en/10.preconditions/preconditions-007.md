# Choosing HALT, WARN, CONTINUE, and MARK_RAN by Supported Scope

## 1. Goal and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Practice includes verified migrations, rollbacks, multi-environment coordination, and integrating Spring Boot or CI/CD.

This article belongs to the **Preconditions** chapter and focuses on choosing **HALT, WARN, CONTINUE, and MARK_RAN** when a precondition fails, while distinguishing **changelog scope** from **changeset scope**. Choosing the wrong behavior can halt a pipeline unnecessarily, skip migrations that must still run, or worse: record history as "ran" while the schema and data remain wrong.

After this lesson, you will be able to:

- Distinguish a **failed** precondition from an **error** precondition and know when to use onFail vs. onError.
- Explain the exact behavior of HALT, WARN, CONTINUE, and MARK_RAN.
- Know which options are supported at **changelog-level** and **changeset-level**.
- Predict the impact on DATABASECHANGELOG, subsequent changesets, future runs, and rollbacks.
- Design preconditions, error messages, and verification checks that do not mask schema drift.
- Apply a sound decision workflow across local, staging, production, and CI/CD environments.

## 2. What Is a Precondition and When Does It Run?

A **precondition** is a condition check evaluated before Liquibase executes a changelog or changeset. Examples: is the database the expected DBMS type; does the customer table already exist; has the status column been added yet; or does a SQL query return the expected row count?

The processing flow can be illustrated with a diagram:

~~~mermaid
flowchart TD
    A["Liquibase reads changelog"] --> B["Evaluate applicable precondition"]
    B --> C{"Result?"}
    C -->|Pass| D["Continue processing changeset"]
    C -->|Fail| E["Apply onFail"]
    C -->|Check error| F["Apply onError"]
    D --> G["Execute change per current history"]
    E --> H["HALT / WARN / CONTINUE / MARK_RAN per supported scope"]
    F --> I["Handle evaluation error, usually preferring HALT"]
~~~

Preconditions do not replace database constraints. Checking that a column exists does not guarantee its data type, nullability, default, or constraints are right; checking that a table exists does not guarantee it lives in the right schema. Furthermore, another process can still modify data between the check and DDL execution. Thus, preconditions are **a checkpoint at migration time**, not an absolute guarantee across all time.

A normal changeset is identified by Liquibase using **id, author, and changelog path** (or logicalFilePath if configured). Liquibase inspects history in **DATABASECHANGELOG** to decide whether the changeset needs processing. Preconditions are evaluated within that pipeline alongside filters and execution-control rules. Always test on your exact Liquibase version to confirm behavior with special options like runAlways or runOnChange.

## 3. Failed vs. Error: Choosing onFail or onError

This is the core distinction.

**Failed** means the precondition **evaluated normally, yet the result did not meet the requirement**.

Example: checking tableExists for the orders table when the table does not yet exist. Liquibase determines the condition is false; the **onFail** branch executes.

**Error** means Liquibase **could not evaluate the precondition as expected** due to a fault.

Example: a sqlCheck query has a syntax error, the database user lacks permission to read metadata, the connection drops, or a referenced object raises an exception. The **onError** branch executes.

| Check Outcome | Example | Handling Attribute |
|---|---|---|
| Pass | Expected table exists | Proceed normally |
| Failed | Expected table does not exist | **onFail** |
| Error | Cannot evaluate due to invalid SQL or insufficient permissions | **onError** |

Do not configure onError to "ignore" infrastructure errors. A permission issue or broken SQL never proves the schema is in the desired state. For critical migrations, the conservative choice is usually **onError: HALT**.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: note
                  type: VARCHAR(255)
~~~

Here, if the customer table is missing, onFail stops execution. If reading metadata throws an error, onError also stops execution. As a result, the pipeline never proceeds when prerequisites are missing.

## 4. Supported Scopes: changelog-level and changeset-level

Liquibase lets you declare preconditions at two key scopes:

1. **Global / changelog-level**: preconditions applying to the changelog. Suitable for asserting shared requirements, such as the entire changelog targeting PostgreSQL only.
2. **Local / changeset-level**: preconditions attached to a single changeset. Suitable for checking tables, columns, indexes, or data specific to that changeset.

**HALT** and **WARN** are supported at both scopes. **CONTINUE** and **MARK_RAN** are valid only when the precondition sits **inside a changeset**; at the changelog scope there is no specific changeset object to skip or mark as ran.

| Handling Value | Changelog-level | Changeset-level | General Meaning |
|---|---|---|---|
| **HALT** | Supported | Supported | Stops processing when precondition fails |
| **WARN** | Supported | Supported | Logs a warning and continues processing |
| **CONTINUE** | **Not supported** | Supported | Skips the current changeset for this run |
| **MARK_RAN** | **Not supported** | Supported | Records the changeset as ran without executing its changes |

This scope rule is crucial for both onFail and policy selection. Never copy a local configuration to global scope while keeping CONTINUE or MARK_RAN.

### Global Precondition Example

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: 2026-11-19-002
      author: database-team
      changes:
        - createTable:
            tableName: customer_category
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

This changelog requires PostgreSQL. If the connection is not PostgreSQL, **HALT** prevents further changes from running in that execution. Setting global onFail: MARK_RAN to "treat all changesets as ran" violates supported scope rules.

### Local Precondition Example

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003
      author: database-team
      preConditions:
        - onFail: CONTINUE
        - onError: HALT
        - tableExists:
            tableName: optional_feature
      changes:
        - createIndex:
            tableName: optional_feature
            indexName: idx_optional_feature_name
            columns:
              - column:
                  name: name
~~~

If optional_feature does not exist yet, this changeset is **skipped in the current update run** and can still be considered in a later update. This is only valid when the index is genuinely an optional change and subsequent changesets do not assume the index already exists.

## 5. HALT: Stop When a Mandatory Condition Fails

**HALT** is the conservative choice when migration correctness depends on the precondition. Liquibase stops instead of proceeding against a database state that violates requirements.

That does not mean Liquibase automatically rolls back **previously committed changesets** in the same changelog or release. HALT stops subsequent steps; it does not turn the entire deployment into a single atomic transaction.

**Choose HALT when:**

- A prerequisite table or column is missing for upcoming DDL.
- Schema version or data state is unsuitable for backfill.
- A same-named object is detected whose actual structure has not been verified.
- Continuing carries data-loss risk.
- Check results contradict required production assumptions.
- Evaluation errors and safety cannot be proven.

Example adding column archived_at only when the table exists and the column does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-004
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - onFailMessage: "customer structure is not in the expected state"
        - tableExists:
            tableName: customer
        - not:
            - columnExists:
                tableName: customer
                columnName: archived_at
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: archived_at
                  type: TIMESTAMP
      rollback:
        - dropColumn:
            tableName: customer
            columnName: archived_at
~~~

Inside preConditions, checks combine according to Liquibase's rules; here both table existence and column absence must hold. If the column already exists, HALT lets deployers check which migration created it and whether its data type matches.

**Pros:** catches divergence early, preserves failure evidence, avoids skipping a mandatory step. **Cost:** the pipeline stops and requires intervention when an environment differs from expectations. For critical changes, this is usually an acceptable cost.

## 6. WARN: Warn and Continue

**WARN** logs the unmet condition as a warning and lets execution continue. At the changeset level, changes inside the changeset can still execute; WARN is **not** a mechanism to skip a changeset.

Choose WARN when the precondition is **advisory, observational, or diagnostic**, and failing the condition does not break correctness of the upcoming change.

Example: the team wants visibility if rows lack segment labels before creating a non-unique index on the segment column, yet missing labels **do not invalidate the index**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-005
      author: database-team
      preConditions:
        - onFail: WARN
        - onError: HALT
        - onFailMessage: "Rows without segment found; creating non-unique index anyway"
        - sqlCheck:
            expectedResult: "0"
            sql: "SELECT COUNT(*) FROM customer WHERE segment IS NULL"
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_segment
            columns:
              - column:
                  name: segment
~~~

The example is valid only when customer already exists, the SQL executes cleanly, and the desired index allows null values in the active DBMS. Verify those assumptions separately. Here WARN surfaces a data-quality signal in logs while index creation proceeds.

**Do not use WARN when:**

- The next statement will definitely error if the condition fails.
- Continuing could delete wrong data or overlook schema drift.
- You need to guarantee an object exists with the exact structure.
- The production pipeline must halt for investigation.
- The team expects "do not run the changeset" when the condition fails. That requires evaluating CONTINUE or MARK_RAN depending on semantics and scope.

An unmonitored warning is just text in a log file. If you choose WARN because someone monitors runs, ensure CI/CD collects and routes warnings so they do not become ignored noise.

## 7. CONTINUE: Skip the Changeset for the Current Run

**CONTINUE** applies only to preconditions inside a changeset. When the condition fails, Liquibase **skips executing the changes in this changeset**, continues evaluating subsequent changesets, and **does not record it as having run successfully**. Thus, the changeset can be re-evaluated in a future Liquibase run once the condition holds.

This is the fundamental difference from MARK_RAN: **CONTINUE keeps the "migration debt" pending**.

### When Does CONTINUE Make Sense?

- The changeset is genuinely optional in certain environments.
- The prerequisite state may appear in a later deployment.
- Subsequent changesets do not depend on the skipped changeset's outcome.
- Deferring does not compromise release goals or break application compatibility.
- The team monitors pending changesets.

An acceptable case is an index optimization for an optional feature table deployed separately. If the table does not exist yet, the index does not need to be created. Once the table arrives in a later rollout, the same changeset can be reconsidered.

### When Is CONTINUE Dangerous?

Suppose changeset A adds column order_status, while changeset B updates values in that column. If A uses CONTINUE and is skipped, Liquibase can still move on to B; B will error or behave unexpectedly. CONTINUE **does not guarantee downstream dependencies are automatically skipped**.

Another pitfall: the pipeline finishes subsequent changesets while a critical changeset remains pending. Looking only at exit code 0 or the final log lines, operators may mistakenly believe the release is complete.

### Workflow with CONTINUE

1. Document why the change is safe to defer.
2. Identify which environments may fail the condition.
3. Verify dependencies of all subsequent changesets.
4. Track pending changesets via status/history and inspect live schema.
5. Define release acceptance criteria; if a mandatory changeset remains pending, never consider the release complete.
6. Re-test once the condition holds and confirm the change actually applies.

## 8. MARK_RAN: Record as Ran Without Executing SQL

**MARK_RAN** is also supported only at the changeset level. When the precondition fails, Liquibase **skips the changeset's changes yet records the changeset as executed**. History typically shows execution type **MARK_RAN** in DATABASECHANGELOG.

MARK_RAN may look handy for avoiding "table already exists" or "column already exists" errors, yet it easily hides divergence. **"Object exists" does not mean "object matches what the changeset would create."**

### Controlled Scenario Where It Can Be Used

A legacy system already has an email_verified column created manually beforehand. The team wants to bring schema history under Liquibase management. Once metadata tools and queries verify that the column is **fully equivalent** to what the changeset intends to apply, a local precondition can avoid re-creating the column and record its pre-existing status.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-006
      author: database-team
      comment: Sync history for column verified in legacy system
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
        - not:
            - columnExists:
                tableName: customer
                columnName: email_verified
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email_verified
                  type: BOOLEAN
      rollback:
        - dropColumn:
            tableName: customer
            columnName: email_verified
~~~

**Mandatory warning for this example:** checking only columnExists is **insufficient** to prove a legacy column is equivalent. Before allowing MARK_RAN, verify **the right schema, column type, nullability, default, existing data, and related constraints**. Moreover, if the customer table itself does not exist, not columnExists could also trigger MARK_RAN even though the desired object is absent; therefore pair it with a separate HALT baseline check or pre-deployment verification workflow.

The example illustrates syntax and intent; **do not use it as-is in production** without the equivalence checks listed above.

### How Does MARK_RAN Differ from CONTINUE?

| Comparison Point | CONTINUE | MARK_RAN |
|---|---|---|
| Does changeset SQL run when condition fails? | No | No |
| Is history marked as ran? | No | Yes |
| Can it be reconsidered automatically on the next update? | Yes, if still pending and selected | Normally no longer treated as unexecuted |
| What is it used for? | Deferring an optional change | Recording an equivalently present change without repeating SQL |
| Biggest risk | Needed migration stays pending | Masking missing or wrong schema/data with "ran" history |

MARK_RAN is a **history governance decision**, not a substitute for schema verification or an automatic way to make every migration "idempotent."

### Impact on Rollback

A MARK_RAN changeset has a history entry even though Liquibase never ran its initial SQL. Never assume rolling back that changeset is harmless. If rollback contains dropColumn or dropTable, invoking rollback without inspecting current state can delete **legacy objects created earlier by another system**. Carefully review rollback plans in environments containing MARK_RAN and confirm object ownership before running.

## 9. Behavior Decision Table

To decide, start by asking **is the precondition mandatory for migration correctness?**

| Situation | Considered onFail | Rationale |
|---|---|---|
| Missing prerequisite table/column for critical change | **HALT** | Stop to prevent cascading errors or wrong changes |
| Data found unqualified for deletion/conversion | **HALT** | Never bypass safety checks |
| Data quality check for visibility only; change remains valid | **WARN** | Permit execution and log warning |
| Optional feature does not exist yet; change can wait | **CONTINUE** | Keep changeset pending for later |
| Object already exists and is **proven equivalent** | **MARK_RAN** | Avoid duplicate execution; record history intentionally |
| Duplicate object name with unknown actual definition | **HALT** | Insufficient evidence for MARK_RAN |
| Check query error or missing metadata permissions | **onError: HALT** | Evaluation error never proves the condition holds |
| Changelog must run on the right DBMS | **Global HALT** | Changelog-level condition; never use CONTINUE/MARK_RAN |
| Changelog has informational-only environment warning | **Global WARN** | Does not affect correctness of changes |

A quick intent check:

- **If unmet, must we stop and fix?** Choose HALT.
- **If unmet, is SQL still safe and needed to run?** You may choose WARN.
- **If unmet, skip for now and reconsider later?** You may choose CONTINUE on the changeset.
- **If unmet because the result already exists and is verified right, and we want to record history?** You may choose MARK_RAN on the changeset.

If you cannot explain why continuing or marking ran is safe, choose **HALT** and investigate.

## 10. How Should onFail and onError Be Configured Together?

The same precondition can fail in two different ways, so evaluate **onFail** and **onError** together.

Example for an optional change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-007
      author: database-team
      preConditions:
        - onFail: CONTINUE
        - onError: HALT
        - tableExists:
            tableName: optional_feature
      changes:
        - addColumn:
            tableName: optional_feature
            columns:
              - column:
                  name: last_updated
                  type: TIMESTAMP
~~~

**Table absent** is an expected state: skip temporarily with CONTINUE. **Unable to inspect table** is an infrastructure or metadata error: stop with HALT. Setting onError: CONTINUE for all errors could mistake a connectivity outage for an unmet optional condition.

Similarly with MARK_RAN: if the precondition throws an exception, there is no basis to conclude the object already exists equivalently. Keeping **onError: HALT** prevents corrupting history.

### Custom Messages

Liquibase supports precondition message attributes such as **onFailMessage** and **onErrorMessage** in supported formats. Write messages explaining:

- Expected state.
- Affected change.
- How to verify actual state.
- When re-running is allowed.

Never put passwords, connection strings containing secrets, or sensitive data into logged messages.

## 11. AND, OR, NOT Logic and Compound Conditions

The supported scope for HALT/WARN/CONTINUE/MARK_RAN still depends on where **preConditions** is placed, regardless of how many conditions sit inside.

Common logical operators:

- **and**: all child conditions must pass.
- **or**: at least one child condition must pass.
- **not**: negates the child condition's result.

Example: add column only when the table exists **and** the column does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-008
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: customer
            - not:
                - columnExists:
                    tableName: customer
                    columnName: migrated_at
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: migrated_at
                  type: TIMESTAMP
~~~

Be careful combining **or** with MARK_RAN. If the overall condition fails, ensure **every failure cause** justifies marking the changeset ran. One branch failing due to a missing table and another failing because a column already exists are two totally different states—never lump them under one MARK_RAN without independent verification.

Regarding optimization, some checks are expensive when querying metadata or large tables. Choose cheap, clear, effective checks; for SQL checking large volumes, consider indexes, runtime, and database impact. Do not turn preconditions into hour-long data audits on every startup when better verification paths exist.

## 12. Distinguishing Condition Failure from Changeset Execution Error

**onFail/onError belong to preconditions.** Once Liquibase passes preconditions and executes DDL/DML, a SQL statement can still fail due to constraints, deadlocks, lock timeouts, or syntax errors. Those execution errors **cannot be "converted into WARN/CONTINUE/MARK_RAN" simply by configuring onFail**.

For example: tableExists passes, yet adding a unique constraint fails because duplicate data exists. That is a change-execution failure, not a failure of tableExists.

To check duplicate data before adding a constraint, add an appropriate sqlCheck with **onFail: HALT**. Still keep race conditions in mind: data can change between the check and DDL execution. SQL/transactions and deployment coordination must account for that risk.

Also remember:

- HALT does not automatically roll back previously committed changesets.
- runInTransaction and DBMS DDL transaction support determine how much can roll back on SQL failure.
- MARK_RAN does not prove SQL ran, and rollback does not automatically restore historical data.

## 13. DATABASECHANGELOG, Checksums, and History on Failure

The **DATABASECHANGELOG** table is a primary source for seeing how Liquibase recorded changesets. States to distinguish:

| Scenario | Change Action | Expected History |
|---|---|---|
| Condition passes and changeset runs cleanly | Executes SQL/DDL/DML | Recorded as executed, typically EXECUTED |
| HALT due to failed precondition | Stops before executing that changeset's changes | Failing changeset is not recorded as EXECUTED |
| WARN due to failed precondition, SQL proceeds cleanly | Still executes change | Recorded per actual execution result |
| CONTINUE due to failed precondition | Skips change this run | Changeset not marked complete; may remain pending |
| MARK_RAN due to failed precondition | Skips change | Recorded with type MARK_RAN |
| Error in precondition with onError: HALT | Stops for investigation | Must not assume change executed |

Mechanisms like runAlways, runOnChange, and special execution flags can alter evaluation and history on subsequent runs; test thoroughly if your project uses them.

**Checksums** help Liquibase detect edits to already recorded changeset contents. They do **not** guarantee a MARK_RAN object actually matches the expected schema. Never use clear-checksums or manual DATABASECHANGELOG edits to hide missing or broken migrations.

When encountering a MARK_RAN row, the first question is not "did the SQL run?" but rather "**what evidence justified treating the database state as equivalent to the desired outcome?**".

## 14. Multi-Environment Case: DEV, STAGING, and PRODUCTION

The same changelog can encounter different schema states across environments.

Example:

- **Fresh DEV**: customer table does not exist yet.
- **STAGING**: table already has column email_verified with the exact definition.
- **Legacy PRODUCTION**: has column email_verified, yet with a different type or default.

If the precondition checks only columnExists and uses MARK_RAN, both STAGING and PRODUCTION get marked complete even though PRODUCTION **is not equivalent**. That is drift hidden inside history.

Reliable workflow:

1. Define what counts as equivalence: data type, nullability, default, indexes, constraints, data, and schema name.
2. Inspect each environment; record observed state.
3. If state is not equivalent, use HALT and create a planned corrective changeset.
4. Consider MARK_RAN only with reviewed proof of equivalence.
5. If a change is genuinely environment-optional, prefer **context/label/dbms filters** or split changesets properly rather than overusing CONTINUE everywhere.
6. Archive decisions alongside deployment logs so future audits know why a changeset shows EXECUTED vs. MARK_RAN.

**Contexts/labels** select changesets by deployment intent. **Preconditions** verify system state before applying a change. The two mechanisms complement each other but are not interchangeable.

## 15. Complete Decision Scenario Example

An application deploys changes to the purchase_order table:

- The purchase_order table must exist before adding a constraint.
- An optimization index may be created on analytics_optional if that table already exists.
- The team wants a warning if order_ref is null, though creating a regular index on another field remains valid.
- A new column was manually created by a legacy release in one environment and needs history synchronization.

Appropriate policies:

| Step | Nature | Handling |
|---|---|---|
| Check purchase_order table | Mandatory | Local **HALT** |
| Check order_ref quality before an unrelated non-null-dependent index | Informational/advisory | Local **WARN**, onError: HALT |
| Index for analytics_optional | Optional and independent | Local **CONTINUE**, onError: HALT |
| Column already exists from legacy | Possibly equivalent, needs proof | **HALT** to verify; only consider **MARK_RAN** afterward |

In CI/CD, checking only that `update` returned exit code 0 is insufficient. Confirm:

- Mandatory changesets executed.
- Pending changesets under CONTINUE are legitimately allowed to be deferred.
- MARK_RAN changesets have equivalence verification records.
- WARN logs are collected and routed to owners.
- No precondition evaluation errors were misclassified as condition failures.
- Post-deployment schema and data meet acceptance criteria.

## 16. Verifying via CLI and Pipeline

A typical check sequence once connection and root changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Meaning:

- **validate** checks the changelog and catches pre-run errors supported by Liquibase.
- **status --verbose** lets you inspect pending changesets.
- **update-sql** outputs planned SQL for review. Preconditions may behave differently in dry-run SQL generation depending on Liquibase version and config, so this does not replace testing against a database.
- **update** executes pending changes based on active history and filters.
- **history** displays deployment history.

Before production, test on both a **fresh database** and a **copy of a database with existing history**. A changeset using CONTINUE might skip on the first run when the condition fails and run on a later run; test that full progression if it is intended behavior.

For MARK_RAN, inspect both **DATABASECHANGELOG** and **actual schema**. A MARK_RAN row never substitutes for verifying actual table/column/index structure.

### Sample Precondition Review Checklist

- [ ] Precondition is at the right scope: changelog or changeset.
- [ ] onFail value is within the supported set for that scope.
- [ ] onError is evaluated separately and does not hide infrastructure failures.
- [ ] Condition genuinely proves what the changeset needs, not just object names.
- [ ] HALT is used for mandatory or data-risking changes.
- [ ] WARN is used only when continuing remains safe.
- [ ] CONTINUE is used only for deferrable changesets that break no dependencies.
- [ ] MARK_RAN is used only with proof of equivalence and reviewed rollback.
- [ ] Expectations for DATABASECHANGELOG and pending changesets are documented.
- [ ] Tested validate, status, update-sql, update, and post-deployment checks.
- [ ] Have a response plan if schema drift or check errors occur in production.

## 17. Exercises and Self-Check Questions

### Exercise 1: Choosing the Right Behavior

A changeset wants to add foreign key orders.customer_id referencing customer.id. Before execution, a precondition detects the customer table does not exist.

**Recommended choice:** HALT. A missing parent table violates a mandatory prerequisite; WARN can trigger a DDL error, CONTINUE can leave the release missing a constraint, and MARK_RAN creates false history.

### Exercise 2: Should WARN Be Used?

A changeset creates a non-unique index on the segment column. A sqlCheck precondition counts rows where segment is null, yet the index remains valid with nulls.

**Acceptable choice:** WARN if the team intentionally wants diagnostics only and has alert monitoring. If nulls are truly a business error or the index requires non-null data, HALT is appropriate.

### Exercise 3: CONTINUE or MARK_RAN?

An optional feature has not yet deployed its table in the current environment. A changeset creating an index on that table is optional and should run once the feature is enabled later.

**Appropriate choice:** CONTINUE at changeset-level. If MARK_RAN were used, Liquibase would treat the changeset as already completed once the table arrives later and never create the index.

### Exercise 4: Legacy Column with Same Name

Production already has a manually created customer.email_verified column. A precondition using only columnExists shows the column exists. The team wants MARK_RAN.

**Insufficient evidence.** Must verify column type, nullability, default, data, constraints, and origin history. If definitions differ, HALT and fix via a new migration. Only if confirmed equivalent should MARK_RAN be considered through an approved workflow.

### Exercise 5: Precondition Hits a SQL Error

sqlCheck misspells the schema name so the query throws an error instead of returning false/true. The author configured onFail: CONTINUE expecting the changeset to be skipped.

**Analysis:** This enters **onError**, not onFail. For evaluation errors, the safe choice is usually onError: HALT so the SQL can be fixed and re-evaluated.

### Exercise 6: Global Precondition

The changelog requires PostgreSQL; the author wants onFail: MARK_RAN at the top of the file to mark all changesets skipped on MySQL.

**Analysis:** MARK_RAN is not supported in global preconditions. Use global HALT if the whole changelog targets PostgreSQL exclusively, or use dbms filters and proper changeset organization if the project truly supports multiple DBMSs.

## 18. Key Takeaways

All four options answer "what does Liquibase do if a precondition is not met?", yet they **are not interchangeable**:

1. **HALT:** stop to preserve correctness when a mandatory condition fails.
2. **WARN:** warn and continue; changes may still execute.
3. **CONTINUE:** skip the changeset this run, keeping it eligible for re-evaluation later.
4. **MARK_RAN:** skip execution yet mark the changeset as ran; use only after verifying an equivalent result already exists.

**HALT and WARN** work at both changelog and changeset levels; **CONTINUE and MARK_RAN** belong exclusively to changeset-level preconditions. Meanwhile, **onFail** handles conditions returning false, and **onError** handles evaluation errors.

In multi-environment systems with deployment history, prioritize verifiability over forcing pipelines green at all costs. Design precise preconditions, pick scope-appropriate policies, verify DATABASECHANGELOG alongside real schema, and prepare rollback or forward-fix plans before deploying critical changes.
