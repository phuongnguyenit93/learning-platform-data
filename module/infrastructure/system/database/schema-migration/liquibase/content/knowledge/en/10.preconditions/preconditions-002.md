# Changelog-Level and Changeset-Level Preconditions

When deploying a Liquibase migration, the critical question is not just "Is the SQL syntactically valid?" but also **"Is the database in the right state to run this change?"**. Adding a foreign key before the referenced table exists, setting NOT NULL while NULL data still exists, or running PostgreSQL syntax against MySQL can all break a release. Liquibase provides **preconditions** to verify those assumptions before executing a change.

Preconditions can be declared at the **changelog level** to protect shared assumptions across a set of migrations, or at the **changeset level** to protect a specific operation. This distinction directly affects the scope blocked when a condition fails and how the changeset is recorded in history.

This article belongs to the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This article focuses on properly designing both precondition levels, choosing reactions when conditions fail, structuring practical examples, and verifying them in a pipeline.

## 1. What Are Preconditions and What Can They Check?

A precondition is a check evaluated before Liquibase applies a changeset or processes a changelog within the configured scope. It is not a migration command and does not modify the database itself.

Questions commonly expressed using preconditions:

- Is the current connection targeting the expected PostgreSQL DBMS?
- Does the customer table already exist before adding the email column?
- Does the customer table **not yet exist** before createTable?
- Does the index or constraint to be created already exist?
- Has a prerequisite changeset already been recorded in history?
- Is the count of rows violating a data rule equal to 0?
- Is the running account an authorized migration account?

For example, before adding a NOT NULL constraint to customer.email, you can check the data:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE email IS NULL;
~~~

If the result is 0, the assumption "no NULL emails remain" holds at check time. If the result is non-zero, the migration should stop or be handled according to policy. If the SQL cannot execute due to a missing table or lack of permissions, that is a **condition evaluation error**, distinct from a condition that evaluates successfully but returns false.

Preconditions do not prove that the entire process will succeed. After the check, the database can still change because another application writes data; a DDL statement can still fail due to table locks, permissions, data types, or transaction behavior. Therefore, preconditions must be paired with execution testing and a recovery plan.

## 2. Distinguishing Changelog-Level and Changeset-Level

| Aspect | Changelog-Level Precondition | Changeset-Level Precondition |
|---|---|---|
| Location | Directly under the root databaseChangeLog element | Inside a changeSet |
| Purpose | Enforce shared assumptions when processing the changelog | Check the required state for a single change step |
| Impact scope | Can prevent processing of the corresponding changelog set | Affects the changeset containing the condition |
| Example | Changelog only runs on PostgreSQL | Customer table does not yet exist before creation |
| Options on failure | Typically HALT or WARN | HALT, WARN, CONTINUE, MARK_RAN per supported semantics |
| Risk when misplaced | A condition only true on fresh install may block subsequent upgrades | Shared conditions get duplicated and easily missed on a changeset |

High-level flow diagram:

~~~mermaid
flowchart TD
  A["Read changelog"] --> B{"Changelog-level precondition passes?"}
  B -->|Pass| C["Determine changesets to run"]
  B -->|Fail| D["Handle changelog-level onFail or onError"]
  C --> E{"Changeset precondition passes?"}
  E -->|Pass| F["Execute change and record history"]
  E -->|Fail| G["Handle changeset onFail or onError"]
  F --> H["Next changeset"]
~~~

This is an illustrative flow and does not imply every branch is allowed to proceed. For instance, HALT stops execution; MARK_RAN records history without executing; CONTINUE allows skipping the changeset in that run.

### 2.1. When to Place at the Changelog Level

The changelog level fits shared assumptions that **must hold for the entire document or loaded scope**, such as a changelog dedicated exclusively to PostgreSQL. If a sub-changelog uses a specialized extension, you may consider a precondition at the sub-changelog scope or on the changeset using the extension.

Do not place a "customer table does not yet exist" condition at the root changelog level if that same changelog will be used for future database upgrades. Once the table has been created on the initial deployment, that condition becomes false and can block processing of unrelated new changesets.

### 2.2. When to Place at the Changeset Level

The changeset level is for conditions **closely tied to the upcoming operation**, such as:

- Before createTable: target table does not exist yet.
- Before addColumn: table already exists and column does not exist yet.
- Before addForeignKeyConstraint: both tables and required columns already exist.
- Before addNotNullConstraint: no NULL rows remain.
- Before inserting required data: matching referenced records already exist.

Placing conditions right next to the change helps reviewers understand intent and ensures deployment errors point directly to the step needing investigation.

## 3. YAML Example: Changelog-Level Precondition

The following changelog is designed solely for PostgreSQL:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: 001-create-customer
      author: team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

A changelog-level precondition is placed as an entry in the databaseChangeLog list, at the same level as changeSet, not inside a changeSet. If connected to another DBMS, the dbms condition fails and HALT stops deployment.

In real projects, you can also check the account using runningAs or combine multiple global conditions, but avoid overly narrow account constraints if different environments legitimately use different migration users.

## 4. YAML Example: Changeset-Level Precondition

The following changelog verifies that the customer table does not exist before creating it:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: team
      preConditions:
        - onFail: HALT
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
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Here preConditions is an attribute inside changeSet. If the table already exists while the changeset has not been recorded in DATABASECHANGELOG, the migration halts so operators can verify the table's origin. Never assume table existence automatically means all columns, keys, and data match expectations.

Example adding the email column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-email
      author: team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            - columnExists:
                tableName: customer
                columnName: email
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email
                  type: VARCHAR(255)
~~~

The two conditions have clear meaning: the table must exist and the email column must not exist yet. Placing them at the changeset level keeps other changes in the changelog from unnecessarily depending on the specific state of the email column.

## 5. XML Example: Exact Placement in the Document

In an XML changelog, changelog-level preConditions is a direct child element of databaseChangeLog:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <preConditions onFail="HALT" onError="HALT">
        <dbms type="postgresql"/>
    </preConditions>

    <changeSet id="001-create-customer" author="team">
        <preConditions onFail="HALT" onError="HALT">
            <not>
                <tableExists tableName="customer"/>
            </not>
        </preConditions>

        <createTable tableName="customer">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
        </createTable>
    </changeSet>
</databaseChangeLog>
~~~

This example contains **both levels**:

1. The precondition outside changeSet checks for PostgreSQL.
2. The precondition inside changeSet checks that the customer table does not yet exist.
3. If both conditions hold and the changeset has not been applied, Liquibase can execute createTable.

Follow the exact element placement required by the XSD in use. An XML document can be well-formed yet still violate the Liquibase schema if preConditions or its child elements are placed at the wrong level. For YAML, the equivalent is ensuring accurate indentation levels.

## 6. Distinguishing onFail and onError

**onFail** is how Liquibase handles a precondition that evaluates successfully but returns a result that does not meet the requirement. For example, tableExists returns false, or sqlCheck returns 5 when expectedResult is 0.

**onError** is how Liquibase handles being unable to evaluate the precondition as expected, such as a syntax error in the check query, insufficient metadata permissions, or a connection error.

| Behavior | Meaning | When to Use |
|---|---|---|
| HALT | Stops deployment and reports an error | Preferred default for mandatory conditions |
| WARN | Warns but continues processing | When the result is informational only and continuing is acceptable |
| CONTINUE | Skips the current changeset in this run; may be re-evaluated on the next run | Use only at the changeset level and check dependencies |
| MARK_RAN | Does not run the change content, but records the changeset as executed | Use only at the changeset level in verified baseline/sync scenarios |

At the **changelog level**, Liquibase normally accepts only HALT and WARN; **CONTINUE and MARK_RAN apply only at the changeset level**. The onFail and onError options must be understood separately; a check query that fails during execution can enter the onError branch instead of onFail.

### 6.1. HALT for Mandatory State

If a table to be altered does not exist or data violating a constraint still remains, HALT surfaces the issue before continuing changes. This is the right choice for mandatory production migrations.

### 6.2. WARN Can Allow Changes to Proceed

WARN does not turn a failed condition into a safe state. If a precondition requires a table to exist but issues WARN when the table is missing, the changeset may still execute and then fail on the SQL statement. Only use WARN when the condition is genuinely an ignorable warning.

### 6.3. CONTINUE and Migration Chain Dependencies

CONTINUE can make sense for an optional, standalone changeset, but should not be used for a table-creation step that all subsequent changesets depend on. Skipping the first step and running later steps can leave the database in a state that diverges across environments.

### 6.4. MARK_RAN Requires Independent Verification

MARK_RAN records the changeset as having run even though the change was not executed. Use it only when the team has independently verified that the desired outcome **is genuinely present**, such as in an audited baseline process.

If the customer table already exists but lacks a constraint, using MARK_RAN on the table-creation changeset can make history look complete while the actual schema is wrong. Do not use MARK_RAN as a habit to "skip errors and keep deploying."

## 7. Combining Conditions with AND, OR, and NOT

A precondition often involves more than a single check. Liquibase supports logical combinations to express complex conditions.

- AND requires all child conditions to pass.
- OR requires at least one child condition to pass.
- NOT inverts the result of the child condition.

XML example requiring both the table and column to exist while the index does not yet exist:

~~~xml
<preConditions onFail="HALT">
    <and>
        <tableExists tableName="customer"/>
        <columnExists tableName="customer" columnName="email"/>
    </and>
</preConditions>
~~~

Example allowing only PostgreSQL or MySQL:

~~~xml
<preConditions onFail="HALT">
    <or>
        <dbms type="postgresql"/>
        <dbms type="mysql"/>
    </or>
</preConditions>
~~~

Example requiring the index not to exist yet:

~~~xml
<preConditions onFail="HALT">
    <not>
        <indexExists
            tableName="customer"
            indexName="idx_customer_email"/>
    </not>
</preConditions>
~~~

In YAML this can be written as:

~~~yaml
preConditions:
  - onFail: HALT
  - and:
      - tableExists:
          tableName: customer
      - columnExists:
          tableName: customer
          columnName: email
~~~

Multiple direct conditions are typically combined with AND semantics. For logic with multiple groups and negations, explicit and/or/not declarations prevent misinterpretation. Liquibase may evaluate logical groups with short-circuiting, so preconditions must be designed as read-only checks with no side-effect dependencies.

## 8. Commonly Used Precondition Types

| Type | What It Checks | Suitable Scope |
|---|---|---|
| dbms | Current connection's DBMS type | Global if the whole changelog depends on the DBMS; local if only one changeset does |
| runningAs | Username used by the connection | Global when a standard migration account is required; local for a single operation |
| tableExists | Whether a table exists | Local when operations involve the table |
| columnExists | Whether a column exists in a table | Local when adding/modifying columns or validating prerequisites |
| indexExists | Whether an index exists | Local when creating/dropping an index |
| primaryKeyExists | Whether a primary key exists | Local before PK changes |
| foreignKeyConstraintExists | Whether a foreign key constraint exists | Local for constraint changes |
| changeSetExecuted | Whether a specific changeset has been recorded in history | Local to enforce a history milestone dependency when truly needed |
| sqlCheck | Whether a scalar SQL result matches expectedResult | Local to verify legacy data |
| customPrecondition | Custom condition implemented by the team | Special cases not supported by core |

Metadata checks sometimes read a database snapshot and can be resource-intensive on large schemas. When multiple schemas and identically named objects exist, specify schemaName on preconditions that support it to avoid evaluating the wrong object.

Not all DBMSs share the same object catalogs, metadata permissions, or transaction capabilities. Verify against your actual DBMS/version if a precondition relies on specific syntax or objects.

## 9. Verifying Data with sqlCheck

sqlCheck is suitable for conditions where merely checking table/column names is insufficient. For example, before setting customer.email to NOT NULL:

~~~xml
<changeSet id="003-require-email" author="team">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="customer"/>
        <columnExists tableName="customer" columnName="email"/>
        <sqlCheck expectedResult="0">
            SELECT COUNT(*) FROM customer WHERE email IS NULL
        </sqlCheck>
    </preConditions>

    <addNotNullConstraint
        tableName="customer"
        columnName="email"
        columnDataType="VARCHAR(255)"/>

    <rollback>
        <dropNotNullConstraint
            tableName="customer"
            columnName="email"
            columnDataType="VARCHAR(255)"/>
    </rollback>
</changeSet>
~~~

If the query runs and returns 0, the data condition passes. If it returns another number, onFail applies. If the SQL errors due to missing permissions or missing table, onError applies.

The equivalent can be written in YAML:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-require-email
      author: team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: email
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE email IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: VARCHAR(255)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: VARCHAR(255)
~~~

sqlCheck generally needs to return a scalar result—commonly one row and one column—for Liquibase to compare against expectedResult. Choose a stable representation, such as a row count or 0/1 value.

**Operational limitation:** COUNT(*) can scan many rows and add load on large tables. If you only need to know whether at least one violating row exists, you can optimize using EXISTS or a DBMS-specific limit returning 0/1. Avoid SQL with side effects in preconditions. Any passing result is only true at the moment of the check; if the application writes data concurrently, violating rows can still appear before the constraint is applied.

## 10. Complete Example: A Changelog with Both Levels

Suppose we need to create the customer table on PostgreSQL and then enforce that the email column cannot be NULL:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: 001-create-customer
      author: database-team
      preConditions:
        - onFail: HALT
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
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
      rollback:
        - dropTable:
            tableName: customer

  - changeSet:
      id: 002-require-customer-email
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: email
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE email IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: VARCHAR(255)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: VARCHAR(255)
~~~

**Expected progression:**

1. When processing the changelog, Liquibase verifies the connection is PostgreSQL.
2. Changeset 001 has not run: checks that the customer table does not exist yet; if satisfied, creates the table.
3. Changeset 002 has not run: checks that the table/column exist and no NULL emails remain; if satisfied, adds NOT NULL.
4. Liquibase records history for successfully applied changesets. On subsequent update runs against the same database, already executed changesets normally do not re-run.
5. If changeset 003 is added later, the changelog-level precondition still applies globally while the "table does not exist yet" precondition stays isolated inside changeset 001.

The changelog illustrates a rollback operation that can drop the customer table. For databases holding real data, dropTable is not a safe recovery option without backups or an alternative plan.

## 11. How Do Preconditions Interact with DATABASECHANGELOG?

Liquibase uses ID, author, and changelog path (or configured logicalFilePath) to identify a changeset. The DATABASECHANGELOG table records history, execution results, and checksums according to Liquibase's mechanism.

On PostgreSQL you can inspect it:

~~~sql
SELECT id, author, filename, exectype, dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

| Status | Role of Preconditions |
|---|---|
| Changeset not yet applied | Local precondition can be evaluated prior to execution |
| Changeset already applied, normal update run | Liquibase normally skips the changeset; preconditions are not a continuous drift-monitoring mechanism |
| Changeset uses runAlways or runOnChange | Must evaluate the interaction between conditions and re-execution behavior |
| onFail=MARK_RAN at changeset level | Records the changeset as ran even though the change was not executed |
| onFail=CONTINUE at changeset level | Changeset is skipped this run and may be evaluated again later |

Preconditions and checksums serve different purposes. Checksums detect modifications to the content of already recorded changesets; preconditions check database state when evaluated. Passing a precondition does not prove checksums match, and matching checksums do not prove existing schema/data were not manually altered.

Never directly edit DATABASECHANGELOG, clear checksums, or alter ID/author/path just to force history into a desired state. When discrepancies arise, diagnose the root cause and add a corrective migration or perform a baseline through a verified process.

## 12. Placing Preconditions When Changelogs Use include and includeAll

A system may use a root changelog and sub-changelogs:

~~~text
db/changelog/
├── master.yaml
└── modules/
    ├── customer.yaml
    ├── orders.yaml
    └── reference-data.yaml
~~~

If all modules use PostgreSQL, a shared DBMS condition can be placed in master. If a specific operation in orders.yaml requires a specialized index or extension, the condition belongs in that changeset or within the appropriate sub-changelog scope.

Avoid placing an "orders table does not exist yet" condition in master when the system needs to use the same changelog for future version upgrades. In production where orders already exists, a global condition would block unrelated new changesets.

Design rules:

- The broader the scope, the more stable the assumption must remain across all valid runs.
- The more specific the scope, the closer the condition is to the operation and the easier it is to diagnose.
- Do not use preconditions as a substitute for include/includeAll dependency ordering.
- Do not use context/label filters to silently skip a prerequisite changeset needed by later changesets.

## 13. Multi-Environment, Context/Label, and Data Issues

Local, test, staging, and production may differ in data, permissions, and deployment timing. Preconditions must express **business-valid conditions** rather than accidentally depending on arbitrary local state.

Pitfalls to avoid:

- sqlCheck assuming an auto-increment ID of a reference row is always 1 across all environments.
- Root changelog using runningAs with a local username, while the production pipeline legitimately uses a different migration user.
- Dev has finished backfilling while production still has legacy NULL records.
- A table was created manually in staging without being recorded in DATABASECHANGELOG.
- A table-creation changeset only has the dev context while a foreign-key changeset runs in production.
- Testing only on an empty database, skipping the upgrade path from existing data.

Test both **fresh installs** and **upgrades from the previous version's database state**. If multiple DBMSs or database versions are used, test across all supported targets.

Contexts and labels are changeset selection filters, not an authorization system. DDL permissions, connection secrets, and production release approvals must be enforced by the database and pipeline.

## 14. Transactions, Concurrency, and Precondition Limits

A precondition is a point-in-time check. Between the check and migration execution, applications can still write data.

For example, sqlCheck may find zero NULL emails, yet an application process inserts a row with a NULL email right before addNotNullConstraint runs. Creating the constraint can then fail. DATABASECHANGELOGLOCK coordinates concurrent Liquibase processes running migrations, but does not block regular application business transactions.

Design an appropriate workflow for the database:

1. Expand the schema backward-compatibly when needed.
2. Update how the application writes data.
3. Backfill legacy data in batches if the table is large.
4. Re-verify data with an efficient precondition.
5. Apply the constraint under a controlled plan for timing, locking, and traffic.
6. Monitor the application and database after deployment.

Some DBMSs have DDL statements that cannot roll back within a transaction or that auto-commit. If a changeset contains multiple operations and fails midway, the database can be left partially executed. Preconditions do not automatically undo that state. Keep changesets small and clear, and prepare forward-fixes or restores as needed.

## 15. Do Preconditions Replace Rollback Testing?

A changeset may have valid preconditions when applied, yet require different considerations when rolled back:

- Creating an index requires the index not to exist; dropping an index requires the index to exist.
- Creating a table involves no data yet; rolling back with dropTable can destroy live business data.
- Adding a constraint requires compliant data; dropping a constraint requires evaluating compatibility across multiple application versions.

Never treat forward-deployment preconditions as proof of safe rollback. Test rollbacks on a data copy and inspect SQL, locks, and dependencies. For one-way data transformations, the recovery plan may need to be backup/restore or forward-fix rather than standard rollback.

## 16. Verification Workflow in CLI, Spring Boot, and CI/CD

A recommended verification workflow:

1. Review the changelog: is every global precondition truly a global invariant?
2. Validate to catch declaration errors supported by the Liquibase version.
3. Inspect the list of pending changesets and expected SQL.
4. Run the migration on a fresh database.
5. Run the migration on an upgrade database with realistic data.
6. Explicitly test both precondition failure and precondition error cases.
7. Verify tables, constraints, data, and DATABASECHANGELOG after execution.
8. Evaluate rollback, backups, permissions, and production rollout sequence.

Illustrative CLI commands, assuming connection and changelog are securely configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

Command names and flags depend on the Liquibase version. update applies real changes; run it only after confirming the target database. In SQL-generation mode, some preconditions have version- and configuration-dependent evaluation behavior, so do not rely on update-sql as your sole test.

Spring Boot can run Liquibase automatically at startup if dependencies and configuration allow. In multi-replica environments, clearly define which process executes migrations, when the application receives traffic, and how to alert when a precondition HALT fails startup. This prevents serving an application against a schema that does not meet requirements.

## 17. Systematic Precondition Troubleshooting

If Liquibase reports a precondition failure or error:

1. **Identify the declaration level:** did it fail in master/sub-changelog or in a specific changeset?
2. **Verify the environment:** are JDBC URL, DBMS, schema, user, and context/labels right?
3. **Distinguish fail vs. error:** did the check return false, or could the check itself not run?
4. **Inspect actual state:** check tables, columns, indexes, constraints, and data via independent queries.
5. **Cross-check history:** inspect ID, author, filename, and exectype in DATABASECHANGELOG.
6. **Fix the root cause:** backfill data, add a migration, move a misplaced condition, or fix permissions.
7. **Retry on a copy:** verify the upgrade path before applying to production.

For instance, if the customer table exists while the table-creation changeset was never recorded by Liquibase: investigate the table structure and changelog path. Do not immediately flip onFail to MARK_RAN just to keep the pipeline green.

Similarly, if an error stems from metadata permissions or invalid SQL, do not casually switch onError to WARN. Fix the permissions and syntax properly.

## 18. Hands-on Exercise and Checklist

Set up an isolated PostgreSQL lab, then work through these scenarios:

1. Create a changelog with a changelog-level dbms precondition and a changeset-level not tableExists precondition; run on an empty database.
2. Manually create the customer table on another lab database, run the table-creation changeset again, and observe onFail=HALT.
3. Prepare rows with NULL email before the addNotNullConstraint changeset; observe sqlCheck failing.
4. Fix the data, re-run, and confirm the constraint is created.
5. Intentionally introduce invalid SQL in sqlCheck on a copy to observe onError and distinguish it from onFail.
6. Experiment with and/or/not combinations across different table/column states.
7. On an **optional and independent** changeset, test CONTINUE and then MARK_RAN in a disposable database; compare DATABASECHANGELOG and the subsequent run.
8. Verify constraint rollback, and analyze why dropTable must not be used carelessly when data exists.
9. Test both from a fresh database and from a database with a prior version applied.

| Pre-Merge Question | Required Evidence |
|---|---|
| Is the precondition at the right level? | Scope of impact on failure is clearly described |
| Does the changelog-level condition hold for all upgrades? | Tested on both old and fresh databases |
| Do onFail and onError have proper policies? | Tested both false-return and error cases |
| Are WARN, CONTINUE, MARK_RAN used intentionally? | Reviewed consequences for dependent changesets |
| Do AND/OR/NOT express the right logic? | Tested passing and failing combinations |
| Is sqlCheck stable and lightweight enough? | SQL tested against representative data |
| Do metadata checks target the right schema? | URL, schema, and permissions verified |
| Do context/labels avoid skipping prerequisite steps? | Tested with exact environment filters |
| Is rollback or forward-fix safe? | Tested with backups available when needed |
| Is post-deployment traceability possible? | Tables, data, and DATABASECHANGELOG cross-checked |

**Selection principle:** place **changelog-level** preconditions for general, durable assumptions across the entire changelog scope; place **changeset-level** preconditions for states needed immediately before a specific change. Prefer HALT for mandatory invariants, use CONTINUE/MARK_RAN only when you understand their exact history impact, and test both passing and failing paths. Preconditions reduce Liquibase deployment risk, but must still be combined with checksums, migration history, data testing, rollback plans, and release orchestration.

# Changelog-Level and Changeset-Level Preconditions in Liquibase

In database migrations, the vital question is not only **"which SQL statement should run?"**, but also **"does the current database meet the conditions to run this change?"**. A changeset may be syntactically valid yet target the wrong DBMS, lack a base table, use the wrong account, or encounter data unready for a constraint. **Preconditions** are Liquibase's mechanism for checking those assumptions before applying changes.

This lesson belongs to the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes in Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The lesson focuses on **the two precondition declaration scopes: changelog-level and changeset-level**. The two scopes differ in purpose, evaluation point, and failure handling. Choosing the wrong scope can halt an entire deployment unnecessarily or, worse, mark a changeset as ran even though the expected object was never created.

After this lesson, you will be able to:

- Distinguish global changelog-level preconditions from local changeset-level preconditions.
- Select appropriate checks for schema, DBMS, account, data, and history.
- Combine conditions using AND, OR, and NOT with clear logic.
- Explain the behavior of onFail, onError, HALT, WARN, CONTINUE, and MARK_RAN.
- Understand interactions with DATABASECHANGELOG, checksums, rollbacks, and SQL output mode.
- Build a verification workflow before running Liquibase update across environments.

## 1. What Is a Precondition?

A precondition is a check of database state or properties before Liquibase executes the associated change content. Outcomes can be:

1. **Condition satisfied:** Liquibase may proceed according to normal changeset rules.
2. **Condition not satisfied (failure):** The check executed, but its result did not match expectations.
3. **Check error (error):** The condition could not be evaluated due to invalid SQL, missing permissions, connection errors, missing objects, or other execution failures.

Examples:

- Run a PostgreSQL migration only when the connection DBMS is PostgreSQL.
- Verify the connection user is an authorized migration account.
- Add a new column only when the base table already exists and the column does not yet exist.
- Add a NOT NULL constraint only after zero rows contain NULL.
- Verify a prerequisite changeset has been recorded by Liquibase.

**A precondition is not a changeset.** It does not describe a schema/data change operation to be stored as a separate migration; instead, it decides whether the tool continues, halts, or handles the changeset per configured policy.

Simple mental model diagram:

~~~mermaid
flowchart TD
    A[Liquibase reads changelog] --> B{Changelog-level precondition}
    B -->|Pass| C[Compare changesets against history]
    B -->|Fail/Error| X[Apply changelog onFail or onError]
    C --> D{Changeset still needs processing and matches filters?}
    D -->|No| N[Do not execute changeset this run]
    D -->|Yes| E{Changeset-level precondition}
    E -->|Pass| F[Execute migration]
    E -->|Fail/Error| Y[Apply changeset onFail or onError]
    F --> G[Record result in DATABASECHANGELOG]
~~~

The diagram shows the main flow only. Liquibase also evaluates context/label filters, dbms, runOnChange, runAlways, precondition outcomes, transactions, and locks.

## 2. Two Scopes: Changelog and Changeset

Preconditions can be placed at the **changelog level** or **inside a changeset**.

| Criterion | Changelog Level (global) | Changeset Level (local) |
|---|---|---|
| Location | preConditions section directly under databaseChangeLog | preConditions section inside changeSet |
| Semantic scope | Baseline conditions for the entire changelog flow | Required conditions for a specific changeset |
| Examples | Connection must be PostgreSQL or use the right migration user | Table exists, column does not exist, data is valid |
| Impact | Can stop or warn before continuing with the changelog | Can stop, warn, skip, or mark a single changeset per policy |
| onFail/onError | Only supports HALT and WARN per global scope rules | Can use HALT, WARN, CONTINUE, MARK_RAN per local scope |
| Reusability | Applies broadly across multiple changesets | Sits right next to the guarded migration |
| Risk if misused | A local condition can block the entire migration set | Shared baseline conditions may be missed or history marked inaccurately |

**Scope selection rule:** ask **"Must this condition hold true for every migration in the changelog, or only to run one specific change?"**.

If it is a requirement for the entire environment, consider global. If it is an assumption of a single change step, use local.

### 2.1. When to Use the Changelog Level?

Makes sense when every changeset in the changelog is built for the same DBMS or when an operational condition applies to the whole flow, such as a centrally managed migration account.

Examples:

- The entire changelog supports PostgreSQL only.
- The migration flow requires an explicitly identified account.
- A mandatory changelog property must be defined before updating.

Do not impose a global condition just because one changeset needs it. For instance, if a changelog includes diverse changes and only one step requires a legacy table to still exist, placing tableExists at the changelog level can block unrelated changes.

### 2.2. When to Use the Changeset Level?

Makes sense when a single change has its own prerequisite:

- Add an index when the target column already exists.
- Drop an old table when the application has stopped using it.
- Backfill after adding a new column.
- Add a unique constraint when duplicate data no longer exists.
- Halt a change if a prerequisite change has not been recorded.

Placing the condition right beside the changeset helps reviewers understand the change's rationale, validity, and risks.

## 3. XML Example Comparing Both Scopes in the Same Changelog

XML illustrates the nested global and local structure most clearly.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <!-- Global precondition: this entire changelog targets PostgreSQL -->
    <preConditions onFail="HALT" onError="HALT">
        <dbms type="postgresql"/>
    </preConditions>

    <changeSet id="20261119-001" author="orders-team">
        <!-- Local precondition: order_note table does not exist yet -->
        <preConditions onFail="HALT" onError="HALT">
            <not>
                <tableExists tableName="order_note" schemaName="public"/>
            </not>
        </preConditions>

        <createTable tableName="order_note" schemaName="public">
            <column name="id" type="bigint">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="note_text" type="varchar(1000)">
                <constraints nullable="false"/>
            </column>
        </createTable>

        <rollback>
            <dropTable tableName="order_note" schemaName="public"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

In the example:

1. Global **dbms** checks whether the connection is PostgreSQL. If not, **HALT** blocks the flow.
2. When Liquibase determines the changeset has not been processed or needs re-processing per its rules, the local precondition checks that **order_note** does not exist yet.
3. If the table already exists while the changeset is not recorded, **HALT** surfaces the anomaly for investigation rather than silently treating the migration as successful.
4. If the conditions pass, Liquibase runs createTable and records the state per its mechanism.
5. Rollback is a separate reversal block, not a precondition; dropping a table can destroy live data.

**Note:** This example targets a fresh PostgreSQL database with an existing **public** schema and a user with sufficient privileges. Do not copy it into a database whose order_note table is already managed by another migration.

## 4. Equivalent Example with a YAML Changelog

In YAML, preconditions are a **preConditions** branch, and each changeSet has its own preConditions branch.

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: "20261119-002"
      author: "orders-team"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: order_note
        - not:
            - columnExists:
                schemaName: public
                tableName: order_note
                columnName: created_at
      changes:
        - addColumn:
            schemaName: public
            tableName: order_note
            columns:
              - column:
                  name: created_at
                  type: timestamp
      rollback:
        - dropColumn:
            schemaName: public
            tableName: order_note
            columnName: created_at
~~~

The example assumes the **order_note** table already exists from a prior changeset. The global DBMS guard applies to the entire changelog; the local preConditions require the table to exist and the **created_at** column not to exist yet.

Pay attention to Liquibase YAML syntax: preConditions is typically expressed as a **list of items** containing policy attributes and conditions. Exactly how the parser supports specific attributes and conditions depends on version, so run **validate** with your project's exact Liquibase version.

### 4.1. Why Not Check created_at at the Global Level?

If you place **not columnExists** at the changelog level, once the column has been added, the next update run could fail the global precondition even though the column-adding changeset already succeeded. This is especially incompatible with repeatable updates that must run cleanly without errors.

By contrast, a normal changeset's local precondition **is not re-evaluated** once that changeset has been recorded and does not need to re-run. It guards the moment the change is applied rather than forcing the whole changelog to satisfy a temporary state forever.

## 5. Common Preconditions

Liquibase provides many built-in conditions. Exact names and availability can vary across DBMSs, formats, and versions.

| Type | Check | Suitable Scope |
|---|---|---|
| **dbms** | Connection DBMS type | Global if the whole changelog depends on the DBMS; local if only one changeset does |
| **runningAs** | Username used in the connection | Global when a standard migration account is required; local if only one operation needs it |
| **tableExists** | Whether a table exists | Local for table-related operations |
| **columnExists** | Whether a column exists in a table | Local when adding/altering columns or validating prerequisites |
| **indexExists** | Whether an index exists | Local when creating/dropping indexes |
| **viewExists** | Whether a view exists | Local for view changes |
| **foreignKeyConstraintExists** | Whether a foreign key constraint exists | Local for constraint changes |
| **primaryKeyExists** | Whether a primary key exists | Local before PK changes |
| **sequenceExists** | Whether a sequence exists | Local, depending on DBMS support |
| **changeSetExecuted** | Whether a given changeset has been recorded by Liquibase | Local to express an existing history dependency when genuinely needed |
| **changeLogPropertyDefined** | Whether a changelog property is defined, optionally checking its value | Global or local depending on purpose |
| **sqlCheck** | Whether a scalar SQL result matches expectedValue | Local to check business/data conditions |
| **customPrecondition** | Check using custom code | Truly special cases with controlled classpath/versioning |

**Not all preconditions are lightweight queries.** Some metadata checks may trigger a database snapshot on certain DBMSs or situations. On large systems, account for metadata overhead and runtime if a changelog contains hundreds of preconditions.

## 6. Combining AND, OR, and NOT

A precondition often requires more than a single check. Liquibase supports logical combinators to express complex conditions.

- **AND**: all inner conditions must pass.
- **OR**: at least one inner condition must pass.
- **NOT**: inverts the child condition's result.

XML example: create the index only when both the table and column exist, and the index does not yet exist.

~~~xml
<changeSet id="20261119-003" author="orders-team">
    <preConditions onFail="HALT" onError="HALT">
        <and>
            <tableExists tableName="order_note" schemaName="public"/>
            <columnExists tableName="order_note"
                          columnName="created_at" schemaName="public"/>
            <not>
                <indexExists tableName="order_note"
                             indexName="idx_order_note_created_at"
                             schemaName="public"/>
            </not>
        </and>
    </preConditions>

    <createIndex tableName="order_note"
                 schemaName="public"
                 indexName="idx_order_note_created_at">
        <column name="created_at"/>
    </createIndex>

    <rollback>
        <dropIndex indexName="idx_order_note_created_at"
                   tableName="order_note"
                   schemaName="public"/>
    </rollback>
</changeSet>
~~~

This condition prevents creating a duplicate index, yet **does not replace matching historical state**. If the index already exists from an operation outside Liquibase, investigate whether its structure, columns, and purpose match before deciding on HALT, MARK_RAN, or remediation.

### 6.1. Lazy Evaluation

For logical combinators, Liquibase commonly uses short-circuit evaluation: in AND, once one condition fails, remaining conditions may not be evaluated; in OR, once one condition passes, remaining conditions may be skipped.

This has two consequences:

1. Putting cheap, fast checks first can reduce unnecessary work.
2. Do not rely on all child conditions running as a way to collect every diagnostic error at once.

If you need complete diagnostic logging across all prerequisites, add dedicated checks in the pipeline instead of relying on precondition evaluation order.

### 6.2. OR for Supporting Multiple Environments

Suppose a changelog can run on either PostgreSQL or MySQL. You can express that choice:

~~~xml
<preConditions onFail="HALT" onError="HALT">
    <or>
        <dbms type="postgresql"/>
        <dbms type="mysql"/>
    </or>
</preConditions>
~~~

The condition permits both DBMSs. However, **allowing the connection does not mean the SQL inside is automatically compatible with both**. If using DBMS-specific SQL, split changesets by DBMS or use portable change types and test against both systems.

## 7. Distinguishing onFail and onError

This is the most critical distinction when choosing a handling policy.

**onFail** applies when the check executes normally but returns an **unsatisfied** result. For example, sqlCheck requires 0 invalid rows, yet 12 rows exist.

**onError** applies when the system **cannot execute/evaluate** the precondition. For example, SQL inside sqlCheck references a non-existent column, causing the database to raise an error.

| Situation | Typical Classification | Example |
|---|---|---|
| Table exists when condition requires it not to exist | Failure | NOT tableExists returns false |
| Data contains 3 NULL rows when 0 is required | Failure | sqlCheck returns 3 instead of 0 |
| Check SQL uses an invalid column name and is rejected by DB | Error | SQL exception inside sqlCheck |
| Unable to read metadata due to permissions or driver failure | Error | Error during evaluation |
| Connected user differs from required user | Failure | runningAs does not match |

Not every SQL failure produces the exact same exception category across all versions/DBMSs; this table provides a mental model for choosing policies.

**Recommendation when data and schema are critical:** set both **onFail="HALT"** and **onError="HALT"** unless there is a clearly evaluated reason for another policy. Lack of read permissions should never be mistaken for "condition failed, skip it."

## 8. Options: HALT, WARN, CONTINUE, and MARK_RAN

Liquibase supports different handling outcomes for preconditions, though **supported scopes differ**.

| Policy | High-Level Behavior | Usually Supported Scope | Risk |
|---|---|---|---|
| **HALT** | Stops the update flow on condition fail/error | Global and local | Halts the whole deployment; appropriate for mandatory constraints |
| **WARN** | Logs a warning then continues per rules | Global and local | May still run SQL even though the warning condition failed |
| **CONTINUE** | Skips the current changeset so it can be reconsidered in a future update | Local | Migration deferred; dependents may fail |
| **MARK_RAN** | Does not run the change block, but marks the changeset as processed | Local | Easily masks missing schema/data state |

**In changelog-level preconditions, use only HALT or WARN.** CONTINUE and MARK_RAN are policies for handling a local changeset; they have no valid meaning across an entire changelog.

### 8.1. HALT Example: Handling Invalid State

~~~xml
<preConditions onFail="HALT" onError="HALT">
    <tableExists tableName="order_note" schemaName="public"/>
</preConditions>
~~~

If the table is missing, the migration should stop so the team can verify whether the table-creation changeset has been applied. This is a classic fit for HALT.

### 8.2. CONTINUE Example: Deferring a Changeset

~~~xml
<changeSet id="20261119-004" author="orders-team">
    <preConditions onFail="CONTINUE" onError="HALT">
        <tableExists tableName="optional_legacy_source" schemaName="public"/>
    </preConditions>

    <sql>
        INSERT INTO order_note (id, note_text)
        SELECT id, note_text
        FROM optional_legacy_source;
    </sql>
</changeSet>
~~~

When the source table does not exist, Liquibase skips the current changeset instead of marking it executed. On a later update, the changeset can be evaluated again. **This can be appropriate for a migration depending on optional data**, though unsuitable if later changesets strictly require the imported data.

The example omits rollback because inserted data may duplicate or require source-key matching; real deployments must design repeatability and recovery.

### 8.3. MARK_RAN Example: Only When Equivalent State Is Verified

~~~xml
<changeSet id="20261119-005" author="orders-team">
    <preConditions onFail="MARK_RAN" onError="HALT">
        <not>
            <tableExists tableName="legacy_migration_marker"
                         schemaName="public"/>
        </not>
    </preConditions>

    <createTable tableName="legacy_migration_marker"
                 schemaName="public">
        <column name="id" type="bigint"/>
    </createTable>
</changeSet>
~~~

If the table already exists, the changeset is marked **MARK_RAN** without executing createTable. However, the precondition only checks **existence**; it does not confirm the table has the right structure, constraints, or data. If the table was created outside Liquibase with an incompatible schema, marking it ran creates misleading history.

Therefore, choose MARK_RAN only when the organization has a reliable basis to confirm the existing state matches the desired outcome, and when recording it is part of a verified transition/baseline plan.

### 8.4. WARN Example: Warning Is Not a Safety Guard

~~~xml
<preConditions onFail="WARN" onError="HALT">
    <runningAs username="orders_migrator"/>
</preConditions>
~~~

This configuration can be useful in test environments to warn when an unexpected user connects, whereas in production, running under an unapproved account typically demands **HALT** instead of WARN.

## 9. onFailMessage and onErrorMessage: Actionable Messages

Custom messages can be added so operations teams understand why execution stopped.

~~~xml
<preConditions
    onFail="HALT"
    onError="HALT"
    onFailMessage="Database is not PostgreSQL"
    onErrorMessage="Cannot verify database type">
    <dbms type="postgresql"/>
</preConditions>
~~~

Messages should describe **which assumption was violated**, rather than simply repeating "migration failed."

For local preconditions:

~~~xml
<preConditions
    onFail="HALT"
    onError="HALT"
    onFailMessage="Column status must already exist on invoice">
    <columnExists schemaName="public"
                  tableName="invoice"
                  columnName="status"/>
</preConditions>
~~~

Never put passwords, tokens, personal information, or sensitive data into messages. Precondition messages may appear in application logs or CI/CD output.

## 10. sqlCheck Precondition for Data Conditions

Built-in conditions like **tableExists** or **columnExists** work well for structure. When data needs to be verified, **sqlCheck** typically executes a query returning **a single scalar value** and compares it against **expectedResult**.

Suppose we are preparing to add NOT NULL to the status column of the invoice table. Before doing so, rows with NULL status must be handled.

XML example:

~~~xml
<changeSet id="20261119-006" author="billing-team">
    <preConditions onFail="HALT" onError="HALT"
                   onFailMessage="invoice.status still contains NULL">
        <sqlCheck expectedResult="0">
            SELECT COUNT(*) FROM public.invoice WHERE status IS NULL
        </sqlCheck>
    </preConditions>

    <addNotNullConstraint
        schemaName="public"
        tableName="invoice"
        columnName="status"
        columnDataType="varchar(24)"/>
</changeSet>
~~~

This is the **contract** step following a backfill migration. If the query returns 5, the precondition fails and Liquibase does not apply the constraint.

### 10.1. Why Use COUNT Instead of SELECT Data?

sqlCheck typically compares a single returned value to expectedResult. The SQL statement:

~~~sql
SELECT COUNT(*)
FROM public.invoice
WHERE status IS NULL;
~~~

has a clear scalar form that is easy to review. Across DBMSs, return types, boolean formatting, or string coercion may differ. Prefer integers or simple values, and verify behavior with your Liquibase version and driver.

Do not use a query returning multiple rows/columns and assume Liquibase automatically interprets "no errors." For complex requirements, formulate a clear check such as requiring the violation count to equal 0.

### 10.2. Example Checking Duplicate Data Before a Unique Constraint

~~~sql
SELECT COUNT(*)
FROM (
    SELECT invoice_code
    FROM public.invoice
    GROUP BY invoice_code
    HAVING COUNT(*) > 1
) duplicate_codes;
~~~

If the result is greater than 0, do not create a unique constraint on invoice_code until a data cleanup plan is executed. On very large tables, GROUP BY queries can consume significant CPU, memory, or I/O; weigh performance impact when preconditions run within a production deployment window.

### 10.3. What sqlCheck Does Not Guarantee

- The query is only a **logical snapshot at check time**. If the application continues writing concurrently, the state may change before the constraint is applied.
- sqlCheck does not automatically guarantee a single transaction wraps both the check and the DDL at the same isolation level across all DBMSs.
- If the user lacks permission to read the table, the condition may error rather than fail.
- A COUNT=0 result does not prove all other application invariants hold.

For high-risk changes, combine write controls, appropriate locks, or DBMS mechanisms that enforce invariants directly in DDL.

## 11. changeSetExecuted Precondition and History Dependencies

A changeset can require that another changeset has already been recorded by Liquibase.

XML example:

~~~xml
<changeSet id="20261119-007" author="billing-team">
    <preConditions onFail="HALT" onError="HALT">
        <changeSetExecuted
            id="20261119-001"
            author="billing-team"
            changeLogFile="db/changelog/releases/2026/11/001-invoice.xml"/>
    </preConditions>

    <createIndex tableName="invoice"
                 schemaName="public"
                 indexName="idx_invoice_status">
        <column name="status"/>
    </createIndex>
</changeSet>
~~~

**changeLogFile** must match the changelog identifier Liquibase recorded for the prerequisite changeset. If the file was moved or has a different logicalFilePath, it may fail to match even if the actual schema already contains the corresponding object.

Do not use changeSetExecuted in place of checking **actual database objects** when changes depend on critical schema. A changeset recorded as MARK_RAN might never have executed its SQL; or the schema may have been altered manually afterward.

For thorough checks, you can combine:

- changeSetExecuted, if you need to verify historical lineage.
- tableExists/columnExists, if you need to verify objects.
- sqlCheck, if you need to verify data.

## 12. Changelog-Level Preconditions: Use Cases and Limits

Global preconditions should protect **shared assumptions** of the changelog, not transient details of a single changeset.

### 12.1. Example: Changelog Dedicated to PostgreSQL

~~~xml
<preConditions onFail="HALT" onError="HALT">
    <dbms type="postgresql"/>
</preConditions>
~~~

Sensible when the entire changelog contains PostgreSQL-specific SQL or the system commits to a single DBMS. If you later want to reuse the changelog on MySQL, redesign the conditions and changelog rather than just changing a single dbms line.

### 12.2. Example: Requiring a Standard Migration Account

~~~xml
<preConditions onFail="HALT" onError="HALT">
    <runningAs username="orders_migrator"/>
</preConditions>
~~~

Helps catch misconfigured principals. However, username is only one signal; verify **host, port, database/service, schema, and actual privileges**. Two separate systems can share identical usernames, so runningAs is not definitive proof you are connected to the right database.

### 12.3. Scenarios Unsuitable for Global Scope

Suppose a changelog has three steps:

1. Create the invoice table.
2. Backfill invoice.status.
3. Add NOT NULL to invoice.status.

If you set a global precondition requiring **invoice.status to contain no NULLs**, the initial run on a new database will fail before the table/column are even created. That condition applies only to **step 3**, not every step.

Place sqlCheck on the changeset adding NOT NULL. Global guards can simply verify DBMS or environment configuration.

### 12.4. Placement Relative to Other Changes

In XML, changelog-level preConditions is a direct child of databaseChangeLog, outside any changeSet. In YAML, preConditions is an entry in the databaseChangeLog list at the same level as changeSet entries. Place global guards at the top of the changelog for clarity and easy review.

When using nested changelogs via include, verify the actual scope of each global precondition relative to its containing file and include flow. Do not assume a global guard inside an included sub-file automatically protects the entire independent root changelog.

## 13. Changeset-Level Preconditions: Close to the Guarded Change

Local preconditions have the advantage of **reflecting the condition of one specific step** and only being evaluated when Liquibase considers that changeset for execution.

Example: create an index if the table and column already exist, and the index does not yet exist.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-008"
      author: "billing-team"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: invoice
        - columnExists:
            schemaName: public
            tableName: invoice
            columnName: status
        - not:
            - indexExists:
                schemaName: public
                tableName: invoice
                indexName: idx_invoice_status
      changes:
        - createIndex:
            schemaName: public
            tableName: invoice
            indexName: idx_invoice_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            schemaName: public
            tableName: invoice
            indexName: idx_invoice_status
~~~

If the index already exists in a database while the changeset has not been recorded, HALT forces the team to find the cause. Never blindly choose MARK_RAN without confirming the existing index has the exact columns, index type, and required properties.

### 13.1. Relationship to Repeatability

A changeset already marked EXECUTED normally does not re-run on subsequent updates. Therefore, a local guard like **NOT tableExists** does not need to "stay true forever." It only needs to hold right when the changeset is about to run.

This is why local guards suit conditions that **transition from true to false after a successful migration**, such as "table does not exist yet" before CREATE TABLE.

### 13.2. Local Guards Do Not Replace Transactions

A precondition checking "table does not exist" may pass at time T1 while another process creates the table at T2. Liquibase uses locking during migrations, but Liquibase's lock does not block external non-Liquibase operations. Database permissions, transactions, and deployment coordination remain essential.

## 14. Preconditions During SQL Generation: onSqlOutput

Liquibase supports **generating preview SQL** instead of executing immediately, such as with **update-sql**. This raises the question: are preconditions evaluated against the database when only generating SQL?

In XML precondition configuration, there is an **onSqlOutput** attribute; typical values are:

| Value | High-Level Meaning |
|---|---|
| **TEST** | Evaluates the precondition during SQL generation |
| **IGNORE** | Does not evaluate the precondition when generating SQL |
| **FAIL** | Raises an error instead of generating SQL if this mode is unacceptable |

Example:

~~~xml
<preConditions onFail="HALT"
               onError="HALT"
               onSqlOutput="TEST">
    <dbms type="postgresql"/>
</preConditions>
~~~

Check your Liquibase version and changelog format because onSqlOutput representation and defaults can vary. SQL generated while ignoring conditions does not prove all preconditions will pass during a live update.

**Safe workflow:** run validate, status, and update-sql against a representative database, then directly verify critical invariants (schema, violating row counts, permissions). SQL generation is a review layer, not a substitute for test migrations.

## 15. Formatted SQL and Precondition Support Scope

In **Liquibase formatted SQL**, directives typically take comment form:

~~~sql
--liquibase formatted sql

--changeset billing-team:20261119-009 dbms:postgresql
--preconditions onFail:HALT onError:HALT
--precondition-sql-check expectedResult:0 SELECT COUNT(*) FROM public.invoice WHERE status IS NULL;
ALTER TABLE public.invoice ALTER COLUMN status SET NOT NULL;

--rollback ALTER TABLE public.invoice ALTER COLUMN status DROP NOT NULL;
~~~

In the example, sqlCheck requires zero NULL invoice.status rows before adding NOT NULL.

**Scope and version notes:**

- Precondition directive support in formatted SQL varies across Liquibase versions.
- **sqlCheck** is the most commonly supported form in formatted SQL; do not assume every YAML/XML precondition type has an identical SQL comment syntax.
- Additional precondition types supported in formatted SQL in newer versions may not run on older pipeline tools.
- If you need complex nested logic or cross-DBMS portability, YAML/XML/JSON can be easier to express and validate.

Do not paste raw XML preconditions into the top of a SQL file assuming Liquibase will parse them. Choose syntax matching the changelog format.

## 16. Combining Preconditions with Context, Label, and DBMS

Preconditions are **checks**, whereas contexts and labels are primarily **changeset selection filters**. They can coexist on the same changeset.

YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010"
      author: "reporting-team"
      dbms: postgresql
      labels: "reporting"
      contextFilter: "staging"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: invoice
            schemaName: public
      changes:
        - createView:
            viewName: invoice_count
            schemaName: public
            selectQuery: "SELECT COUNT(*) AS total FROM public.invoice"
      rollback:
        - dropView:
            viewName: invoice_count
            schemaName: public
~~~

Division of roles:

- **dbms** filters by database engine type.
- **contextFilter** selects based on runtime-provided contexts.
- **labels** categorizes and enables filtering by change group.
- **preConditions** verifies that the invoice table actually exists.

If filters exclude the changeset, its precondition normally does not need evaluation. If filters select the changeset yet the table is missing, the precondition takes responsibility for halting the migration.

Do not infer that context **staging** guarantees the JDBC URL actually points to staging. Filters do not replace endpoint, database, schema, or account configuration.

## 17. Relationship with DATABASECHANGELOG and Checksums

Liquibase tracks changesets in **DATABASECHANGELOG**. Commonly inspected columns:

| Column | Meaning |
|---|---|
| ID | Changeset ID |
| AUTHOR | Author |
| FILENAME | Identifying changelog path |
| EXECTYPE | Execution type (e.g., EXECUTED, MARK_RAN, RERAN) |
| DATEEXECUTED | Recorded timestamp |
| MD5SUM | Stored checksum |
| CONTEXTS, LABELS | Traceability metadata |
| ORDEREXECUTED | Recorded sequence order |

When **onFail=MARK_RAN**, the changeset can be saved with **EXECTYPE=MARK_RAN** even though the migration block did not execute. This must be clearly distinguished from **EXECTYPE=EXECUTED**. However, both affect how Liquibase evaluates the changeset in future updates according to its rules.

When **onFail=CONTINUE**, the changeset is normally not recorded as executed, so it may remain pending for the next run.

When **HALT** triggers, the associated change should not be marked successful merely because the run started; operations must inspect actual database state and history after the error, especially if non-transactional changes ran or the failure occurred after earlier changesets in the same batch.

### 17.1. Do Preconditions Protect Against Checksum Mismatches?

No. Preconditions are not a way to bypass checksum checks. If the content of an already deployed changeset is modified, Liquibase can detect a checksum mismatch. Do not alter preconditions, run clear-checksums, or manually edit DATABASECHANGELOG to paper over history issues.

When further schema or data corrections are needed after a migration has run, the standard approach is **adding a new changeset**.

### 17.2. Does changeSetExecuted Guarantee Data Exists?

Not entirely. A changeset may have been marked MARK_RAN, or manual actions outside Liquibase may have left the schema different from expectations. If correctness depends on an object or data, verify actual state rather than relying solely on the history table.

## 18. Preconditions and Rollback: Different Scopes

Preconditions primarily govern **conditions before executing a change**. Rollback describes **how to reverse** a changeset, which is a separate process. Having a rollback block does not mean forward preconditions make data rollback safe.

Examples:

- Before CREATE TABLE, NOT tableExists is appropriate.
- When rolling back via DROP TABLE, that condition is no longer meaningful for dropping the table.
- If live data already exists, DROP TABLE can destroy business data even though the initial changeset was valid.

For a data migration:

~~~sql
UPDATE invoice
SET status = 'PAID'
WHERE paid_at IS NOT NULL
  AND status IS NULL;
~~~

A precondition can verify that **paid_at** exists and check violating row counts. Yet to reverse the update, you need to know which specific rows the migration modified; blindly resetting status to NULL could erase valid data.

Therefore, practical migration design must distinguish:

1. **Precondition:** is it allowed to run?
2. **Changeset:** what change does it perform?
3. **Rollback/forward fix:** how do we recover if needed?
4. **Post-migration verification:** how do we confirm the outcome is right?

## 19. Typical Scenarios: First Run vs. Subsequent Runs

Suppose we need to create the **audit_event** table with a local precondition NOT tableExists.

### Scenario A: Fresh Database and Empty History

- Table audit_event does not exist yet.
- Changeset is not in DATABASECHANGELOG.
- Precondition passes; CREATE TABLE runs.
- Liquibase records the changeset.

This is the normal flow.

### Scenario B: Second Update Run

- Table audit_event already exists from the successful first run.
- Changeset has already been recorded.
- Liquibase normally does not re-run the changeset.
- The local precondition does not continuously demand the table remain absent after the initial run.

This is precisely why local preconditions fit transient pre-execution conditions.

### Scenario C: Table Exists While Changeset Has No History

- Someone created the table manually, or the database was partially imported.
- The NOT tableExists precondition fails.
- With HALT, Liquibase stops for investigation.
- With MARK_RAN, Liquibase can mark it processed without creating the table.

**Do not default to MARK_RAN** without verifying the table has the exact expected schema, constraints, indexes, and permissions.

### Scenario D: Permission or Metadata Error

- User lacks permission to read metadata or query the table.
- The precondition may error.
- With onError=HALT, stop and investigate permissions, connection, or driver.

This case must not be treated as "table does not exist."

## 20. Case Study Scenario: Changing a Data Constraint in Production

An invoicing application has an **invoice** table whose **status** column currently allows NULL. The goal is to transition it to NOT NULL to ensure data quality.

### Properly Ordered Plan

**Step 1 — Expand.** Create the status column if it does not exist yet, or ensure the application can write the new status. Local preconditions verify prerequisite schema.

**Step 2 — Migrate.** Backfill rows with NULL status according to business rules. Assess update cost, batch when needed, and plan data recovery.

**Step 3 — Verify.** Run the query:

~~~sql
SELECT COUNT(*)
FROM public.invoice
WHERE status IS NULL;
~~~

Expected result is **0**.

**Step 4 — Contract.** Add NOT NULL with a local sqlCheck requiring expectedResult=0. If NULLs remain, HALT to remediate rather than using MARK_RAN.

**Step 5 — Deploy application.** The application must be compatible with the new constraint; verify data after rollout.

### Why Not Place "status not NULL" at the Changelog Level?

Because early on, data has not yet been backfilled. A global guard would block the very steps needed to fix the data. This condition is a prerequisite for the **contract step**, so it belongs on that specific changeset.

### Why Not Use MARK_RAN When NULLs Remain?

Because MARK_RAN would record the add-NOT-NULL step as processed while the constraint does not actually exist in the database. Future changesets or application code could then rely on a false invariant.

### Why Are Locks and Concurrency Controls Still Needed?

A COUNT=0 query only checks at one instant. If older application instances still write NULL right after the check, adding NOT NULL can fail or cause contention. Coordinate application versions, transactions, locking, and DBMS-appropriate constraint enforcement methods.

## 21. Verifying Preconditions Before Update

A safe migration pipeline should combine **configuration checks**, **changelog checks**, and **data checks**.

Workflow:

1. Confirm JDBC URL, DBMS, database, schema, and migration account.
2. Confirm changelog artifact and Liquibase version.
3. Run **validate** to check changelog structure.
4. Run **status --verbose** to inspect pending changesets.
5. Run **update-sql** to review expected SQL while understanding onSqlOutput settings.
6. Run direct verification queries for critical invariants using an appropriate account.
7. Test the migration on a development database or copy containing representative data.
8. Read logs on precondition fail/error to distinguish condition failures from execution errors.
9. Run **update** on the target environment only after results match the plan.
10. Verify schema, data, and DATABASECHANGELOG post-deployment.

Illustrative CLI commands (assuming JDBC connection is configured through a secure source):

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

Flag names and connection loading depend on Liquibase version. Never include real passwords in commands if shell history or CI logs might retain them.

### 21.1. Testing Both Fail and Error Paths

Testing only that preconditions **pass** is not enough. Include three test states:

| Test State | Expectation |
|---|---|
| Prerequisite holds | Migration is permitted to execute |
| Condition false but query runs | onFail handles it as expected |
| Error during evaluation (wrong permissions, bad object in sqlCheck on test DB) | onError handles it as expected |

Specifically verify whether MARK_RAN or CONTINUE causes subsequent steps to fail or be skipped silently without the pipeline noticing.

## 22. Spring Boot and CI/CD Integration

Spring Boot can run Liquibase at application startup, or the system can run a dedicated migration step in the pipeline. In both approaches, preconditions are declared inside the changelog.

Illustrative connection configuration example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    username: orders_migrator
    password: "<inject-from-secret-manager>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: public
~~~

**Note:** This is an example configuration containing no real secrets. In production, consider using a separate DataSource for Liquibase if the application user should not hold DDL privileges.

### Recommended Deployment Policy

- Promote the exact same changelog artifact across development, test, staging, and production.
- Never edit an already deployed changeset just to make a precondition pass in another environment.
- Configure endpoints and privileges separately per environment.
- Use global preconditions for shared assumptions and local preconditions for specific steps.
- Prefer HALT for errors that can cause schema/data divergence.
- Log precondition fail/error outcomes alongside the deployment ID without logging secrets.
- Test rollback or forward-fix on representative data.
- Evaluate concurrency behavior, especially when multiple instances start simultaneously.

A pipeline must not treat "Liquibase command exit code 0" as proof that all changesets actually ran. If MARK_RAN, WARN, or CONTINUE occurred, inspect history and actual state to understand what happened.

## 23. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Entire changelog blocked because one table is missing | Local tableExists placed at global level | Move condition into the changeset that needs it if appropriate |
| First update works, next run fails global guard | Global guard checks transient pre-CREATE/ALTER state | Use local precondition or adjust design |
| Changeset marked MARK_RAN yet no new table exists | onFail=MARK_RAN marked it without running SQL | Compare EXECTYPE, actual schema, and why precondition failed |
| Changeset stays pending | onFail=CONTINUE or filter/context unsatisfied | Inspect status, logs, and current prerequisites |
| sqlCheck reports error instead of fail | Invalid SQL, missing column, permission or connection error | Run check SQL controllably, inspect onError |
| sqlCheck reports fail when DBMS returns another type | expectedResult mismatches scalar representation | Use simple values, verify returned type and value |
| Global dbms guard fails on another DBMS | Changelog designed for a single DBMS | Split DBMS flows or use portable change types |
| RunningAs passes yet wrong environment | Identical username across multiple databases | Verify URL, database/schema; do not rely solely on username |
| Precondition passes yet migration fails | Missing DDL permissions, race condition, or incompatible SQL | Analyze DBMS/transaction error, inspect schema directly |
| update-sql differs from actual update | onSqlOutput and DB state differ | Check SQL-generation/precondition behavior on exact version |
| changeSetExecuted cannot find history | Wrong author, id, or FILENAME/logicalFilePath | Cross-check DATABASECHANGELOG accurately |
| Unexpected migration re-run | runAlways/runOnChange or changed path identifier | Compare changeset ID, AUTHOR, FILENAME, checksum |
| Rollback loses data | DROP TABLE/DROP COLUMN without data recovery plan | Test on a copy and build recovery plan |

When investigating, record: **which database**, **which changeset**, **which precondition**, **fail/error result**, **onFail/onError settings**, and **actual schema/data state**. Never delete rows from DATABASECHANGELOG to "re-run quickly."

## 24. Hands-On Lab: Global Guard and Local Guard

**Context:** An orders service uses PostgreSQL. We need to create the **shipping_event** table if it does not yet exist and add an index on the **order_id** column.

Assume the public schema exists, the migration user has appropriate privileges, and the test database does not yet contain shipping_event.

### 24.1. Complete XML Changelog

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <preConditions onFail="HALT" onError="HALT">
        <dbms type="postgresql"/>
    </preConditions>

    <changeSet id="practice-001" author="training-team">
        <preConditions onFail="HALT" onError="HALT">
            <not>
                <tableExists tableName="shipping_event"
                             schemaName="public"/>
            </not>
        </preConditions>
        <createTable tableName="shipping_event" schemaName="public">
            <column name="id" type="bigint">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="order_id" type="bigint">
                <constraints nullable="false"/>
            </column>
            <column name="event_type" type="varchar(64)">
                <constraints nullable="false"/>
            </column>
        </createTable>
        <rollback>
            <dropTable tableName="shipping_event" schemaName="public"/>
        </rollback>
    </changeSet>

    <changeSet id="practice-002" author="training-team">
        <preConditions onFail="HALT" onError="HALT">
            <and>
                <tableExists tableName="shipping_event"
                             schemaName="public"/>
                <columnExists tableName="shipping_event"
                              columnName="order_id"
                              schemaName="public"/>
                <not>
                    <indexExists tableName="shipping_event"
                                 indexName="idx_shipping_event_order"
                                 schemaName="public"/>
                </not>
            </and>
        </preConditions>
        <createIndex tableName="shipping_event"
                     schemaName="public"
                     indexName="idx_shipping_event_order">
            <column name="order_id"/>
        </createIndex>
        <rollback>
            <dropIndex tableName="shipping_event"
                       schemaName="public"
                       indexName="idx_shipping_event_order"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

### 24.2. Controlled Testing

1. Run validate to verify the changelog.
2. Run status --verbose and confirm both changesets are pending.
3. Run update-sql and verify table creation SQL precedes index creation.
4. Run update on the test database.
5. Verify the shipping_event table and index were created.
6. Inspect DATABASECHANGELOG and confirm both changesets are recorded accurately.
7. Run update again to confirm the two changesets do not re-run by default.

### 24.3. Testing the Local Precondition Failure Path

On a **separate test database**, pre-create the shipping_event table using an appropriate method while leaving changeset practice-001 unrecorded in DATABASECHANGELOG. Re-run with HALT precondition. Expect practice-001's local precondition to fail because the table already exists.

This scenario can happen when adopting a database with manually created schema. Before choosing MARK_RAN or a baseline approach, verify that the existing structure truly matches the migration's intended outcome.

### 24.4. Testing the Global Precondition Failure Path

Run the changelog against a test database using another supported DBMS. The global dbms guard should block execution, preventing entry into PostgreSQL-specific changes.

Never run destructive tests on production.

## 25. Self-Check Questions

**Question 1.** At which level should the condition "connection must be PostgreSQL" be placed?

If the entire changelog is designed solely for PostgreSQL, global placement is appropriate. If only one changeset contains PostgreSQL SQL while others are portable, attach the condition locally or use the dbms attribute on that specific changeset.

**Question 2.** Where should the condition "table does not exist before CREATE TABLE" be placed?

Typically as a local precondition on the CREATE TABLE changeset. Placing it globally easily blocks subsequent updates once the table has been successfully created.

**Question 3.** What is the difference between onFail and onError?

onFail handles an unsatisfied check result. onError handles an error while evaluating the condition, such as invalid query syntax or missing permissions.

**Question 4.** Can MARK_RAN be used in a changelog-level precondition?

No, under standard Liquibase rules: only HALT or WARN is used at the changelog level. MARK_RAN and CONTINUE are policies for local changesets.

**Question 5.** Why should you not default to MARK_RAN when a table already exists?

Because merely having a table with the same name does not prove its structure, constraints, or data match the planned migration. MARK_RAN can record history for a non-equivalent state.

**Question 6.** If sqlCheck expects COUNT=0 but returns 7, is that a fail or an error?

It is normally a **fail**, because the query executed successfully yet returned a result different from expectedResult. If the query fails because a column does not exist, that is an **error**.

**Question 7.** Does a local precondition re-run on every update after the changeset is EXECUTED?

Normally no, because Liquibase does not re-execute already recorded changesets unless a re-run mechanism such as runAlways/runOnChange applies. That is why "does not exist yet" conditions belong locally.

**Question 8.** Do preconditions guarantee safe rollback?

No. They check conditions for applying the migration, whereas rollback must be designed separately to avoid destroying live data or breaking dependencies.

**Question 9.** Why inspect update-sql and DB state even after writing preconditions?

Because preconditions only check declared assumptions and do not test full SQL validity, system load, or application compatibility; furthermore, onSqlOutput can affect evaluation during SQL-generation mode.

**Question 10.** If a changeset is marked MARK_RAN, does changeSetExecuted prove its SQL actually ran?

No. MARK_RAN means Liquibase recorded it as processed, while the change statements themselves may never have executed.

## 26. Pre-Deployment Review Checklist

- [ ] Clearly distinguished global guards from local guards.
- [ ] Avoided placing transient single-changeset conditions at the changelog level.
- [ ] Global guards use only HALT/WARN per scope rules.
- [ ] Local guards use CONTINUE/MARK_RAN only with clear justification and dependency handling.
- [ ] onFail and onError are chosen separately without confusing failure and error.
- [ ] sqlCheck queries return scalars and have explicit expectedResult values.
- [ ] Data-related conditions tested against representative data, including failure cases.
- [ ] AND/OR/NOT conditions have clear ordering and reviewer-friendly logic.
- [ ] Preconditions are not used as substitutes for permission checks or correct JDBC endpoints.
- [ ] Did not rely solely on changeSetExecuted when actual schema/data verification is needed.
- [ ] Considered snapshot/metadata cost and data query cost on large databases.
- [ ] Evaluated transactions, race conditions, and concurrent write risks.
- [ ] Changelog validated and status/update-sql checked against an appropriate database.
- [ ] Outcomes of MARK_RAN, CONTINUE, and WARN verified post-deployment.
- [ ] Designed rollback or forward-fix for risky migrations.
- [ ] Avoided arbitrarily modifying old changesets or DATABASECHANGELOG to bypass preconditions.
- [ ] Changelog artifacts, Liquibase version, and environment metadata archived for traceability.

**Conclusion:** Changelog-level preconditions are suited for controlling shared assumptions across a migration flow; changeset-level preconditions are suited for protecting specific changes at execution time. Choosing the right scope and onFail/onError policies helps teams catch unexpected schema or data states rather than proceeding blindly or recording misleading history. Combining preconditions with stable changelogs, DATABASECHANGELOG, SQL verification, and CI/CD pipelines forms the foundation of safe, explainable Liquibase migrations across environments.
