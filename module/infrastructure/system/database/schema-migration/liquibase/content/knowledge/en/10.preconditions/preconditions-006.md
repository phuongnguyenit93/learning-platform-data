# Distinguishing onFail from onError in Liquibase Preconditions

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, managing schema and data changes with changelogs, changesets, checksums, and deployment history is only reliable when each migration step verifies its assumptions before execution. This article in the **Preconditions** chapter focuses on two vital Liquibase attributes: **onFail** and **onError**. They determine how Liquibase reacts when a **precondition** check fails or when the check evaluation itself encounters an error.

Learners must distinguish **a false condition** from **an unevaluated condition**, deliberately choose policies to halt or proceed, read DATABASECHANGELOG status accurately, and apply these checks to safe migrations across development, test, staging, production, Spring Boot, or CI/CD environments.

## 1. What Is a Precondition and Where Is It Checked?

A **precondition** is a condition checked before Liquibase executes a changeset or before processing the rest of the changelog, depending on where it is declared. It expresses an assumption about the environment and database state: table already exists, column does not yet exist, database type matches, connection user is appropriate, or current data meets a criterion.

For example, a migration adding the **status** column to the **customer** table assumes the **customer** table already exists and the **status** column does not yet exist. Without checking first, the add-column statement could fail or yield unexpected results in an environment that was manually modified.

Some common preconditions:

| Precondition | What It Checks | Usage Example |
|---|---|---|
| **tableExists** | Whether the specified table exists | Check customer table before adding a column |
| **columnExists** | Whether the specified column exists | Avoid adding a duplicate status column |
| **indexExists** | Whether an index exists | Check before creating an index |
| **foreignKeyConstraintExists** | Whether a foreign key exists | Modify constraints safely |
| **dbms** | Whether the actual DBMS matches the required type | Restrict SQL written for PostgreSQL |
| **sqlCheck** | Whether a SQL query result equals the expected value | Confirm zero NULL values before adding NOT NULL |
| **changeSetExecuted** | Whether a changeset has been recorded as run | Confirm history dependency |
| **runningAs** | Whether the executing account matches requirements | Prevent running under an inappropriate account |

Preconditions can be combined using **and**, **or**, and **not**. When multiple conditions are declared in the same list, Liquibase treats them as an AND combination according to the active syntax's rules. Thus, in the add-column example, the valid condition is: table **customer** exists **and** column **status** does **not** yet exist.

Preconditions do not prove a migration will succeed. Concurrent changes can occur between check time and SQL execution time; data can also violate an unchecked constraint. Preconditions are an extra safeguard alongside SQL review, migration testing, and post-run verification.

## 2. Core Difference: onFail and onError

Liquibase distinguishes two abnormal outcomes when evaluating preconditions.

**onFail** applies when Liquibase **successfully evaluates the condition**, but the result is **false** against the requirement. This is a technically valid check result; it simply does not meet the migration's assumption.

**onError** applies when Liquibase **encounters an error while evaluating the condition**, making it unable to determine the result normally. For example: a **sqlCheck** query has invalid SQL, the check query hits a permission error, or database metadata inspection throws an exception.

An easy-to-remember example:

- The precondition asks: **"Does the customer table exist?"** and the database clearly answers that it does not → **fail**, handled by **onFail**.
- The precondition asks the same question, yet the metadata query errors or lacks permissions → **error**, handled by **onError**.

This distinction **does not** depend on how severe an author judges the problem to be. A **fail** outcome can be business-critical, and an **error** outcome can stem from a typo in SQL. Liquibase classifies by **check execution mechanics**, and only then applies your configured action.

| Aspect | onFail | onError |
|---|---|---|
| When triggered? | Precondition evaluates and returns false | Evaluating the precondition throws an error/exception |
| Examples | tableExists returns false; sqlCheck returns a number different from expectedResult | sqlCheck has invalid SQL syntax; metadata query errors |
| Is condition state known? | Known that the required condition was not met | Cannot determine condition state from the attempted check |
| Operational meaning | Database is not in the state expected by the migration | Check is unreliable or could not complete |
| Available actions | HALT, WARN; plus CONTINUE and MARK_RAN at changeset level | Similar action set, depending on declaration scope |
| Typical safe default policy | HALT for mandatory assumptions | HALT, especially when database state cannot be verified |

**Important note:** **onError is not a handler for all SQL errors in a changeset**. It handles errors raised while **evaluating preconditions**. If preconditions pass yet an **ALTER TABLE** or **UPDATE** statement inside **changes** fails, that error belongs to change execution and follows Liquibase/database error and transaction handling; setting **onError: WARN** will not swallow a DDL error.

## 3. Four Handling Policies: HALT, WARN, CONTINUE, MARK_RAN

Both onFail and onError accept policy values, though permitted values depend on declaration scope.

### HALT: Stop Updating

**HALT** makes Liquibase stop the update process when the condition fails or errors on its respective branch. This is the most appropriate choice for preconditions protecting data structure and integrity.

For instance: if adding a foreign key requires a referenced table that is missing, halt and investigate. If a query checking NULL row counts errors, also halt because data compliance could not be proven.

HALT does not automatically roll back all previously executed changesets in the same update run. Actual transaction and rollback behavior depends on the DBMS, change type, and transaction boundaries. Therefore, verify deployment history before re-running.

### WARN: Warn and Continue

**WARN** lets processing continue after logging a precondition warning. At the changeset level, changes may still execute even when the condition fails or errors.

Use WARN only when a check is purely **advisory/informational** and continuing execution has been verified safe. For instance, a non-schema reporting step might accept an auxiliary metadata warning. Conversely, if a condition guards **DROP TABLE** or protects data before **UPDATE**, using WARN defeats the guard.

WARN does not fix a false condition and does not confirm the database is safe.

### CONTINUE: Skip Changeset in Current Update Run

**CONTINUE** can be used for **changeset-level** preconditions. When triggered, Liquibase skips that changeset in the current update run without marking it as executed. On a subsequent update call, the changeset can still be reconsidered if it matches execution filters.

For instance, a step populating data for an optional table can be skipped when the table does not yet exist in a test environment, then executed on a later run once the table appears. However, for a mandatory migration required by the application, skipping can leave the schema missing a change while the pipeline moves ahead. Clearly map dependencies between changesets and output checkpoints.

### MARK_RAN: Record as Ran Without Executing Changes

**MARK_RAN** is also valid only for **changeset-level** preconditions. Liquibase skips the current changeset's changes yet records the changeset in **DATABASECHANGELOG**, typically with execution type **MARK_RAN**.

This behavior can be useful in an independently verified baseline scenario: the desired object already exists with **the exact right structure**, so re-creating it is unnecessary. Yet **tableExists** or **columnExists** alone does not prove an existing object has the right types, constraints, indexes, or expected data.

Configuring **onError: MARK_RAN** is especially dangerous: when the check fails to run due to permissions or SQL errors, history can still record the changeset as processed even though database state was never verified. In verified migration workflows, prefer **onError: HALT**.

### Policy Scope

| Precondition Location | HALT | WARN | CONTINUE | MARK_RAN |
|---|---|---|---|---|
| **Changelog level** | Yes | Yes | No | No |
| **Changeset level** | Yes | Yes | Yes | Yes |

The **changelog** level is not tied to an individual changeset to "mark ran" or "skip and reconsider later" the way the changeset level is. Thus, at the changelog level use only **HALT** or **WARN**. Placing CONTINUE or MARK_RAN there is out of scope and must be fixed.

## 4. YAML Example: Distinguishing via an Add-Column Migration

Suppose the customer table exists and we need to add a status column. Illustrative YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-customer-status
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - onFailMessage: "Table customer must exist and column status must not exist"
        - onErrorMessage: "Unable to inspect table/column metadata"
        - tableExists:
            tableName: customer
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
                  type: varchar(30)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

Behavior branches:

1. **Table customer exists, column status does not exist, metadata read succeeds:** precondition passes; Liquibase runs addColumn and records history.
2. **Table customer is missing:** **tableExists** returns false; this triggers **onFail**, so HALT stops and addColumn does not run.
3. **Column status already exists:** **not(columnExists)** fails; this also triggers **onFail**. HALT forces the team to investigate why the column already exists.
4. **Metadata query or check permission error:** if Liquibase cannot evaluate the precondition and raises an error, this triggers **onError**; HALT stops and reports the check error.
5. **Precondition passes yet addColumn fails:** the error occurs inside **changes** and is not classified as precondition onError.

The two fields **onFailMessage** and **onErrorMessage** place contextual messages in logs. Describe expectations and scope clearly, without embedding secrets, passwords, or sensitive connection strings.

For production, rolling back with **dropColumn** can lose data written after deployment. Evaluate rollback or forward-fix plans before using it.

## 5. sqlCheck Example: Distinguishing Unmet Counts vs. Broken Queries

A practical case is transitioning **customer.status** to **NOT NULL** after backfilling legacy data. Checking only that the column exists is not enough; you must verify the data satisfies the constraint.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: require-customer-status
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - onFailMessage: "customer.status still has NULLs, backfill first"
        - onErrorMessage: "Unable to query customer data"
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: status
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer
              WHERE status IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: status
            columnDataType: varchar(30)
~~~

Separate the scenarios:

- Query executes cleanly and returns **0**: condition passes; Liquibase can proceed to add the constraint.
- Query executes cleanly and returns **37**: value differs from expectedResult **0**; precondition **fails**, triggering **onFail: HALT**. This is not a SQL error.
- SQL query misspells table/column names, uses unsupported syntax, or hits a permission error: query **fails to execute**; typically triggers a precondition **error**, activating **onError: HALT**.
- If the table or column is missing, **tableExists** or **columnExists** can return false before reaching sqlCheck; that is **onFail**. If checking metadata itself errors, that is **onError**.

**sqlCheck** needs an unambiguous scalar result comparable to **expectedResult**. NULL values, formatting mismatches, or queries returning invalid shapes can behave differently across drivers and versions. Use simple, deterministic, read-only queries such as COUNT(*), and verify expected outcomes on the exact target DBMS.

If the precondition passes yet another session inserts a NULL row before the constraint is created, the DDL can still fail. Thus, never treat preconditions as race-condition guarantees; design deployments, locking, and data handling appropriately.

## 6. What Does Configuring Different onFail and onError Values Mean?

The two attributes are configured independently. A change might intentionally skip when the database lacks an optional component, yet halt when the database cannot even be checked. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: update-optional-customer-label
      author: database-team
      preConditions:
        - onFail: CONTINUE
        - onError: HALT
        - tableExists:
            tableName: customer_label
      changes:
        - sql:
            sql: |
              UPDATE customer_label
              SET label = 'ACTIVE'
              WHERE label IS NULL;
~~~

When the optional **customer_label** table does not exist, **tableExists** returns false; Liquibase skips the changeset on this run. If the table is created later, the next update can execute this step. If checking the table errors, **onError: HALT** stops to avoid continuing in an uncertain state.

This setup makes sense only when **customer_label** is genuinely optional and skipping causes no issues for the application or dependent changesets. It also requires the UPDATE statement to be safe if run later. For mandatory migration steps, choose **onFail: HALT**.

Conversely, configuring **onFail: HALT** with **onError: WARN** is usually suspect when a precondition protects data. The system would halt when the condition evaluates to false, yet potentially continue when it **failed to evaluate** the condition. Explain that choice clearly in review if it is ever genuinely needed.

## 7. MARK_RAN and the Risk of History Divergence

Consider a changeset creating an index:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-customer-email-index
      author: database-team
      preConditions:
        - onFail: MARK_RAN
        - onError: HALT
        - not:
            - indexExists:
                tableName: customer
                indexName: idx_customer_email
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
~~~

If the index does not exist, the changeset runs. If the index already exists, **not(indexExists)** returns false; **onFail: MARK_RAN** records the changeset as processed without creating the index.

While this sounds convenient for "re-running without errors," it carries risk: a same-named index could exist on different columns, have different uniqueness properties, or fail performance needs. Use MARK_RAN only when you have verified the existing index **matches the desired outcome**, or as part of a thoroughly audited baseline process.

To avoid hiding an unexpected change, choose **onFail: HALT**, investigate, and decide on remediation. **MARK_RAN** should generally be reserved for well-understood states, not used as a shortcut to bypass every migration blocked by pre-existing objects.

When a changeset receives MARK_RAN, history shows the changeset was handled, yet that does not mean its **changes** ever executed. Keep this in mind when reading DATABASECHANGELOG or analyzing differences between staging and production.

## 8. Changelog-Level vs. Changeset-Level Preconditions

A precondition at the top of a changelog can guard the entire change set. For example, a PostgreSQL-only changelog:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql
  - changeSet:
      id: create-postgresql-only-object
      author: database-team
      changes:
        - sql:
            sql: |
              CREATE TABLE IF NOT EXISTS app_marker (
                marker_id BIGINT PRIMARY KEY
              );
~~~

If the environment is another DBMS, **dbms** evaluates to unsatisfied → **onFail: HALT**. If an error occurs during checking, **onError: HALT** applies. At the changelog level, do not use CONTINUE or MARK_RAN.

When only one changeset uses PostgreSQL-specific SQL, placing the condition at the changeset level may be better so other changesets can still run on other DBMSs. Besides preconditions, Liquibase also offers the **dbms** attribute on changesets to restrict database engines; choose the mechanism fitting your intent.

Likewise, **contexts** and **labels** determine whether a changeset is even selected for the current run. A changeset excluded by filters does not mean its precondition failed or errored. When diagnosing why a changeset did not run, check filters, DATABASECHANGELOG history, and only then preconditions.

## 9. Decision Table for an Update Run

The following table assumes the changeset **has not yet been recorded as ran**, is selected by filters, and Liquibase has started evaluating preconditions:

| Evaluation Outcome | Policy | Main Behavior | Changeset History |
|---|---|---|---|
| Condition **true** | Any | Continues executing changes | Records EXECUTED if changes succeed |
| Condition **false** | onFail: HALT | Stops update and reports failure | Does not mark this changeset as ran |
| Condition **false** | onFail: WARN | Warns and may still execute changes | Records if execution succeeds |
| Condition **false** | onFail: CONTINUE | Skips changeset this run | Not recorded; may be reconsidered |
| Condition **false** | onFail: MARK_RAN | Skips changes, marks processed | Records MARK_RAN |
| Error during check | onError: HALT | Stops update and reports check error | Does not mark this changeset as ran |
| Error during check | onError: WARN | Warns and continues | Records if execution succeeds |
| Error during check | onError: CONTINUE | Skips changeset this run | Not recorded; may be reconsidered |
| Error during check | onError: MARK_RAN | Skips changes, marks processed | Records MARK_RAN; **high risk** |

**Condition true** means the precondition passed regardless of onFail/onError settings. Those two handling branches take effect only on false or error outcomes.

**Previously executed changesets** are normally skipped by Liquibase without re-evaluating preconditions, except where re-run rules such as runAlways or runOnChange apply. Consequently, preconditions are not a continuous schema monitoring tool. To verify database consistency post-deployment, add verification queries, tests, or schema comparison tools.

## 10. Distinguishing Precondition Errors from Migration Errors

In practice, operators often see only "Liquibase update failed." Identify **which stage failed** before choosing a fix.

**Changelog loading error:** malformed YAML, missing included file, or unrecognized change type. These are parse/validation errors occurring before precondition evaluation; onError is not necessarily invoked.

**Precondition fail:** condition evaluated cleanly but returned false. Logs usually state the precondition failed; behavior depends on onFail. Inspect database state, data, or DBMS and compare against assumptions.

**Precondition error:** evaluation could not complete; behavior depends on onError. Investigate metadata access permissions, sqlCheck syntax, connectivity, inputs, and DBMS behavior.

**Change execution error:** precondition passed or allowed continuation, yet the DDL/DML was rejected by the database: duplicate keys, constraint violations, deadlocks, timeouts, or missing DDL privileges. These do not route to precondition onError; they follow changeset execution error handling.

**Checksum error:** an already executed changeset was edited, causing a checksum mismatch. That is history protection, not a precondition fail/error. Do not try to fix it via onFail or onError.

To avoid corrupting deployment history, never edit **DATABASECHANGELOG** directly, clear checksums, or use **MARK_RAN** just to turn a pipeline "green." When actual schema and changelog diverge, verify independently before applying recovery changes or new migrations.

## 11. Verifying with Liquibase CLI, Spring Boot, and CI/CD

On a lab database, create a changelog containing a changeset with **sqlCheck COUNT(*)** like the example in section 5. Run experiments in sequence:

1. **Pass outcome:** prepare data with no NULL statuses; run update and confirm the precondition passes and changes execute.
2. **Fail outcome:** on a copy of the database where the changeset has not applied, insert a row with NULL status. Run update and confirm it stops via the onFail branch.
3. **Error outcome:** on an isolated test database, intentionally reference a non-existent column in sqlCheck to cause a query error; run update and observe the onError branch.
4. **Vary policies:** test onFail: CONTINUE to see the changeset remain unrecorded; test onFail: MARK_RAN only on a controlled copy to observe the history difference.
5. **Restore safe configuration:** before using in shared environments, set HALT back on all mandatory conditions, validate data, and inspect the SQL to be executed.

Common Liquibase CLI commands once URL, driver, credentials, and changelog are configured:

~~~shell
liquibase validate
liquibase update-sql
liquibase update
liquibase status --verbose
~~~

**validate** catches changelog syntax/configuration issues, though it does not guarantee every check query runs cleanly on a live database. **update-sql** previews planned SQL without altering schema; precondition evaluation during SQL output mode follows version- and configuration-specific rules, so test `update` on a compatible database to verify fail/error branches. **status --verbose** shows pending changesets; it does not replace business data checks.

You can query history in PostgreSQL as follows:

~~~sql
SELECT id, author, filename, exectype, dateexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

A **MARK_RAN** changeset appears in history even though its DDL/DML never executed. A changeset skipped by **CONTINUE** stays pending. When update halts with HALT, earlier changesets may already be recorded as successful, so never assume the entire deployment was rolled back.

When integrating **Spring Boot**, Liquibase may run at startup; if a mandatory precondition halts, startup can fail. That is usually desirable to prevent an app from running against an incompatible schema. In **CI/CD**, the migration step should fail loudly, halt deployment when schema prerequisites are unmet, and preserve logs for diagnosis. In multi-instance architectures, clearly designate whether a migration job or the app owns execution; DATABASECHANGELOGLOCK coordinates concurrent Liquibase processes, yet does not replace configuration review.

## 12. Choosing Policies by Scenario

| Scenario | Recommended onFail | Recommended onError | Rationale |
|---|---|---|---|
| Checking mandatory table/column before schema change | HALT | HALT | Missing or unverifiable object requires investigation |
| Checking zero NULLs before adding NOT NULL | HALT | HALT | Protects data integrity; never ignore query errors |
| Optional data step, safe to defer to next run | CONTINUE (changeset level) | HALT | Skip only when condition is definitively false |
| Object already exists with **verified equivalent** structure | MARK_RAN (changeset level, controlled) | HALT | Baseline may be appropriate, but never mask check errors |
| Informational check only; change does not depend on result | WARN | HALT or WARN with clear rationale | Must prove continuing is safe |
| Global guard for an entire changelog | HALT | HALT | Never use CONTINUE/MARK_RAN at changelog level |

You can pair different onFail and onError values, yet any choice other than HALT must answer: *if the database does not match assumptions or cannot be verified, will the application and data still be correct?* For decisive schema or data changes, if you cannot prove that, halting is the right choice.

## 13. Principles to Remember

- **onFail** handles cases where a precondition **evaluates to false**; **onError** handles cases where **evaluation fails with an error**.
- **HALT** fits mandatory assumptions. **WARN** continues after logging a warning, so use it only when proven safe.
- **CONTINUE** skips the changeset in the current run without marking it ran; **MARK_RAN** skips the change yet records history. Both are changeset-level only.
- Errors inside **changes** are not handled by precondition onError; parse/validate errors and checksum errors are separate mechanisms too.
- Never rely solely on table/column existence to claim full schema equivalence; prove state clearly before using MARK_RAN.
- Preconditions only guard execution time and are not continuous schema audits. Always combine changelog review, checksums, DATABASECHANGELOG, rollback/forward-fix, data testing, and deployment logs.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, clearly distinguishing **onFail** and **onError** enables teams to decide accurately when to stop, when controlled skipping is acceptable, and when marking history is valid. This is foundational for verified migrations, multi-environment coordination, and running Liquibase reliably with Spring Boot or CI/CD.
