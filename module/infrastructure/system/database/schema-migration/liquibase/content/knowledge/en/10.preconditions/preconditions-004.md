# Checking DBMS, Connection User, and SQL Results

## 1. Why Do Migrations Need Precondition Checks?

A Liquibase changeset may be syntactically valid yet still unsuitable for the connected database. For example: a statement using PostgreSQL-specific syntax is sent to MySQL; the deployment account lacks permission to alter a table; or live data does not yet satisfy the condition for adding a constraint. These problems often surface only at execution time and can leave an incomplete state if the DBMS does not support full DDL rollback.

A **Precondition** in Liquibase is a condition evaluated before executing a changeset or part of a changelog flow. In this lesson, we learn three key checks:

- **dbms**: confirms the database management system matches the expected type.
- **runningAs**: confirms the database username of the connection executing Liquibase.
- **sqlCheck**: executes a SQL query to verify an invariant or data state and compares the result against an expected value.

This lesson belongs to the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The overall module goal is to master managing schema and data changes in Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on checking **the DBMS, connection user, and SQL results** before allowing a migration to alter schema or data.

After this lesson, you should be able to explain how preconditions are evaluated, write YAML for all three checks, distinguish a failed condition from an evaluation error, know when to halt deployment, and design verification tests on a lab database.

## 2. Where Do Preconditions Sit in the Liquibase Lifecycle?

A typical run can be visualized as follows:

~~~text
Liquibase CLI / Spring Boot / CI pipeline
                   |
                   v
             Read changelog
                   |
                   v
        Select matching changesets
        (context and label filters)
                   |
                   v
        Check changeset history
            DATABASECHANGELOG
                   |
                   v
      Evaluate applicable preconditions
              /          \
           Pass        Fail / Error
            |                 |
            v                 v
       Execute SQL      Apply policy
            |         onFail / onError
            v
      Record history
      DATABASECHANGELOG
~~~

This is a high-level overview, not a guarantee of exact internal ordering across every Liquibase version. Changelog-level preconditions, changeset-level preconditions, and re-run mechanisms like runOnChange are evaluated at points depending on command type and changeset state. The key takeaway is that **preconditions let you verify assumptions before a change executes**.

Preconditions do not replace database privileges, deployment locks, transactions, backups, or integration tests. A passing check does not prove the entire migration will succeed: the schema can change after the check, data can fluctuate, or a DDL statement can hold a table lock for a long time.

## 3. Basic Syntax in YAML

Preconditions are declared using the **preConditions** key. At the changeset level, a minimal example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-audit-view
      author: platform-team
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - sql:
            sql: |
              CREATE OR REPLACE VIEW audit_customer_count AS
              SELECT COUNT(*) AS total FROM customer;
      rollback:
        - sql:
            sql: DROP VIEW IF EXISTS audit_customer_count;
~~~

The example assumes the **customer** table already exists, the account has privilege to create views, and PostgreSQL accepts the definition used. The **dbms** condition ensures this changeset is allowed to proceed when Liquibase connects to PostgreSQL. If the connection uses another DBMS, the **onFail: HALT** policy stops the update instead of attempting incompatible SQL.

Preconditions can be placed at two scopes:

| Scope | Location | Typical Purpose |
|---|---|---|
| Changelog level | A preConditions entry directly under databaseChangeLog | Baseline condition for the update run, such as requiring a DBMS or global state |
| Changeset level | preConditions inside changeSet | Operation-specific condition, such as deployment role or data readiness |

Not every failure-handling option is valid in both scopes. In particular, **CONTINUE** and **MARK_RAN** are generally used only for changeset-level preconditions; the changelog level fits **HALT** or **WARN** depending on Liquibase version support.

## 4. The dbms Condition: Verifying the Database Engine

### 4.1. How to Declare It

A changeset can use PostgreSQL-specific SQL:

~~~yaml
preConditions:
  - onFail: HALT
  - dbms:
      type: postgresql
~~~

The **type** key is the DBMS identifier recognized by Liquibase—such as postgresql, mysql, mariadb, mssql, oracle, or h2—depending on the supported database and version. Do not guess identifiers from product marketing names; check the documentation for your pinned Liquibase version.

If a changeset has shared SQL allowed to run on multiple DBMSs, you can declare a list of DBMS types using Liquibase-supported syntax, for example:

~~~yaml
preConditions:
  - dbms:
      type: postgresql,mysql
~~~

However, permitting two DBMSs only means the selection condition is valid; **it does not guarantee the underlying SQL is compatible with both**. Statements creating indexes, altering data types, or creating functions/procedures can differ substantially. When SQL is DBMS-dependent, separate the changesets or use structured change types so Liquibase handles syntax differences where possible.

### 4.2. What Does dbms Actually Check?

The **dbms** condition determines the connection's database engine using information detected by Liquibase/JDBC. It **does not verify**:

- Whether this is a development, test, or production database.
- Whether this is the intended target schema or tenant.
- Whether the user holds sufficient DDL/DML privileges.
- Whether the server version supports every SQL feature used.
- Whether networking, TLS settings, or subsequent table permissions are safe.

For example, a system may use PostgreSQL for both dev and production. The dbms: postgresql precondition will pass on both, even if a pipeline's JDBC URL accidentally points to production. Thus, dbms is a **technical compatibility check**, not an authorization mechanism or environment safeguard.

### 4.3. When to Use dbms?

Suitable scenarios include guarding CREATE OR REPLACE FUNCTION written specifically for PostgreSQL, DBMS-specific index types, column alteration syntax that varies by database, or SQL scripts that cannot be expressed cleanly using cross-platform change types.

For core schemas across multiple DBMSs, favor consistent migration patterns tested on each supported DBMS. If a dbms precondition fails, the handling policy must reflect intent: a mandatory changeset normally uses **HALT**; a PostgreSQL-only change in a multi-DBMS product can be structured not to run on other DBMSs by design, rather than silently skipping an essential change.

## 5. The runningAs Condition: Verifying the Connection User

### 5.1. Declaration Example

Suppose the deployment process is allowed to run under the **lb_migrator** account:

~~~yaml
preConditions:
  - onFail: HALT
  - runningAs:
      username: lb_migrator
~~~

If the username of the connection running Liquibase does not match the condition, the precondition fails and Liquibase handles it via onFail. This is a useful check to prevent accidentally running with an everyday application account when a migration requires schema-modification privileges.

### 5.2. runningAs Does Not Replace Permission Checks

**runningAs** compares the connection's database identity against the configured name. That does not prove:

- The user still has CREATE/ALTER/DROP privileges on the target schema.
- Roles were granted under least-privilege policy.
- The user can only access the intended database.
- The connection points to the right host, database, or schema.
- The account authenticated using approved security standards.

Moreover, different DBMSs have their own case-normalization rules, users/roles, proxy users, and session authorization mechanisms. For example, PostgreSQL distinguishes **current_user** and **session_user** when SET ROLE or privilege context switches occur. If your organization uses complex role switching, test runningAs on a live connection rather than relying solely on expected names on paper.

### 5.3. Separating Migration and Runtime Users

Consider separating two account roles:

| Role | Purpose | Recommended Privileges |
|---|---|---|
| lb_migrator | Runs Liquibase during releases | Required DDL/DML privileges on designated schema; access to Liquibase history tables |
| app_runtime | Application serving user requests | Business data read/write privileges only; restricted from schema changes |

When Spring Boot runs Liquibase automatically using a shared DataSource, operators should evaluate whether the application connection's privileges are overly broad. Depending on architecture, you can configure a dedicated migration connection or move migrations into a CI/CD job. The runningAs condition checks **which account name is used**, while DBMS authorization enforces actual privilege boundaries.

## 6. The sqlCheck Condition: Checking SQL Query Results

### 6.1. Principles

**sqlCheck** executes a SQL query and compares the result against **expectedResult**. The query must return a simple value that Liquibase can compare to the expected value, typically taken from the first column of the first row in the result set.

Example: before adding a UNIQUE constraint, verify there are no duplicate emails in the customer table:

~~~yaml
preConditions:
  - onFail: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM (
            SELECT email
            FROM customer
            WHERE email IS NOT NULL
            GROUP BY email
            HAVING COUNT(*) > 1
        ) AS duplicate_emails
~~~

If the query returns **0**, the condition passes. If one or more duplicate email groups exist, the result is non-zero and the migration halts. This example uses relatively standard SQL syntax, yet must still be tested on your target DBMS.

**This check does not clean data automatically.** It only detects the non-compliant state. Before adding UNIQUE, the team must decide on the business rule for duplicate emails: merge, fix records, remove rows, or defer release.

### 6.2. Choosing Reliable Return Values

Follow these rules when writing sqlCheck:

1. **Return a single scalar value**, ideally COUNT or a CASE status expression.
2. **Compare against an explicit representation**, such as expectedResult: "0" or "OK".
3. **Qualify schema and table explicitly**, avoiding implicit search paths in multi-schema deployments.
4. **Use read-only SELECT without side effects**, avoiding data-modifying SQL in preconditions.
5. **Account for performance**, as COUNT on large tables can incur runtime, I/O, or locks depending on the DBMS.
6. **Never embed sensitive data in errors or logs** just to explain why a condition failed.

For checks involving complex data types, NULLs, floating-point numbers, or timestamps, type conversion and comparison can vary across drivers/DBMSs. A statement returning **0.0** may not compare identically to **"0"** in every context. Normalize outputs to stable strings or integers and verify on the actual runtime.

### 6.3. Distinguishing Condition Failure from Evaluation Error

If the query runs successfully and returns a value **different from expectedResult**, that is a **precondition failure** (*fail*). If the query cannot execute because a table does not exist, permissions are missing, syntax is invalid, or the connection drops, that may be a **precondition evaluation error** (*error*).

The two cases require different responses: "duplicate data exists" is a business/data signal; "cannot run query" means the check produced no trustworthy conclusion. **onFail** governs failed conditions; **onError** governs errors raised during evaluation.

## 7. Combining dbms, runningAs, and sqlCheck in One Changeset

The example below targets **PostgreSQL in the shop_test learning database**. We want to add column **orders.note**, but only after confirming:

- The connection uses PostgreSQL.
- Liquibase is running as lb_migrator.
- The current database is shop_test.
- The orders table exists in the app schema.
- The note column does not exist yet, preventing re-adding an existing structure.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-add-order-note
      author: platform-team
      comment: Add note column to orders after environment checks
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - runningAs:
            username: lb_migrator
        - sqlCheck:
            expectedResult: "shop_test"
            sql: SELECT current_database()
        - tableExists:
            schemaName: app
            tableName: orders
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM information_schema.columns
              WHERE table_schema = 'app'
                AND table_name = 'orders'
                AND column_name = 'note'
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: note
                  type: VARCHAR(500)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: note
~~~

### Step-by-Step Explanation

**dbms** prevents mistakenly running PostgreSQL syntax/logic on another DBMS. **runningAs** checks the username. The **first sqlCheck** verifies the current database using PostgreSQL's current_database() function. **tableExists** confirms the source table. The **second sqlCheck** checks metadata to ensure the note column does not yet exist.

In YAML preConditions, multiple sibling conditions normally combine with implicit **AND**: all must pass to proceed. If any condition fails, onFail: HALT halts the update; if evaluation raises an error, onError: HALT also halts.

**Note:** current_database() is a PostgreSQL function. This example is specific to PostgreSQL and cannot be used unchanged on MySQL, SQL Server, or Oracle. For real deployments, use real DB/schema/user names, avoid hardcoding shop_test if sharing artifacts across environments, and supply environment values via controlled configuration.

### Limitations of This Example

Preconditions catch known issues, yet risks remain:

- A user with the expected name may still lack ALTER TABLE privilege.
- The app schema may change outside Liquibase history.
- Between checking that the column does not exist and running DDL, another process can still alter the schema; Liquibase's lock coordinates only processes following the same Liquibase history.
- Rollback **dropColumn** erases any data written to note; it cannot be treated as a safe rollback once the application starts using the column.
- Checking only the database name shop_test is insufficient if multiple servers host identically named databases. The pipeline must also verify host/port, certificates, accounts, and cluster identity.

A production workflow should separate target-environment verification from changeset-specific preconditions, and also evaluate table locks, execution duration, and recovery plans.

## 8. Using AND, OR, and NOT for Complex Conditions

Liquibase supports logical operators **and**, **or**, and **not** to organize check sets.

### 8.1. AND: All Must Pass

~~~yaml
preConditions:
  - onFail: HALT
  - and:
      - dbms:
          type: postgresql
      - runningAs:
          username: lb_migrator
~~~

Here, PostgreSQL and the matching username are both mandatory. You can achieve the same effect with two sibling conditions if nesting is unnecessary.

### 8.2. OR: At Least One Branch Must Pass

~~~yaml
preConditions:
  - onFail: HALT
  - or:
      - dbms:
          type: postgresql
      - dbms:
          type: mysql
~~~

The condition passes if the DBMS is PostgreSQL or MySQL. Remember, however, that the SQL inside the changeset **must be compatible with both**, or split into separate appropriate changes. OR does not automatically translate SQL syntax across DBMSs.

### 8.3. NOT: Negating a Condition

~~~yaml
preConditions:
  - onFail: HALT
  - not:
      - runningAs:
          username: app_runtime
~~~

This example rejects running under a specific application account. In practice, **whitelisting the allowed user** via runningAs: lb_migrator is usually stricter than excluding just one username, since many other unapproved usernames may exist.

### 8.4. Short-Circuit Evaluation and Error Messages

Logical groups may be evaluated by Liquibase using short-circuiting; one failing condition can prevent subsequent conditions from being evaluated. Therefore, do not use preconditions to collect a comprehensive database health report. If multiple independent checks are needed, run a dedicated preflight check outside the migration and output a full report before permitting update.

## 9. onFail and onError: What Happens When Checks Fail?

The same set of checks can produce different behaviors. Understand policies thoroughly before deploying to production.

| Value | High-Level Meaning | Operational Notes |
|---|---|---|
| **HALT** | Stops the update run. | Safe default for mandatory and uncertain conditions. |
| **WARN** | Logs a warning and continues processing within supported scope. | Use only when continuing is explicitly acceptable. |
| **CONTINUE** | Skips the current changeset in this run and continues without marking it ran. | Use at changeset level when the change is genuinely optional; may be re-evaluated on a later run. |
| **MARK_RAN** | Does not execute the change, but records the changeset as ran. | Use only if the database is already in a state equivalent to the desired outcome. |

Available policies depend on precondition location and Liquibase version; **CONTINUE** and **MARK_RAN** apply only at the changeset level. For protective checks like dbms, runningAs, or sqlCheck, **HALT** is usually the easiest policy to explain and audit.

### 9.1. Example Distinguishing Error and Condition Failure

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - onFailMessage: "Data does not meet migration precondition"
  - onErrorMessage: "Cannot safely evaluate precondition"
  - sqlCheck:
      expectedResult: "0"
      sql: SELECT COUNT(*) FROM app.customer WHERE email IS NULL
~~~

If the query returns 3, onFail applies. If the account lacks permission to read app.customer, onError applies. Both cases halt under this configuration.

Custom messages should describe the unverified assumption; avoid putting passwords, tokens, customer data, or sensitive queries into messages. Attribute names and custom message support should be verified on your pinned Liquibase version.

### 9.2. When Can MARK_RAN Be Dangerous?

Suppose a changeset is meant to add the note column, yet sqlCheck shows the orders table does not exist. Using MARK_RAN would record the changeset as ran even though **the note column was never created**. Future runs will skip this changeset, causing schema and deployment history to diverge.

Use MARK_RAN only when the team has verified that the database state **truly satisfies the intended outcome**—for example, the migration was applied earlier through another process with full verification evidence. It is not a tool for making pipelines stay green.

## 10. Checks at the Changelog Level

You can require an entire changelog to run on a single DBMS type:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - onError: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: 001-create-settings
      author: platform-team
      changes:
        - createTable:
            tableName: app_setting
            columns:
              - column:
                  name: setting_key
                  type: VARCHAR(100)
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Changelog-level preconditions suit assumptions that apply broadly across the entire migration suite. However, if a module intentionally supports multiple DBMSs or the changelog includes only a few PostgreSQL-specific changes, an overly broad condition will block unrelated changes. In that case, scope changesets and their preconditions individually.

A changelog-level user check can also make local development awkward if every developer uses a different username. Base the choice on concrete operational design rather than copying production constraints onto all environments without analysis.

## 11. Checking Data Before Risky Migrations

**sqlCheck** is especially valuable when a schema change depends on existing data:

| Planned Migration | Question to Check First | sqlCheck Pattern |
|---|---|---|
| Add UNIQUE(email) | Are there duplicate emails? | Count groups with COUNT greater than 1 |
| Convert column to NOT NULL | Are there NULL values? | SELECT COUNT(*) ... WHERE column IS NULL |
| Create foreign key | Are there orphaned child rows? | SELECT COUNT(*) ... LEFT JOIN ... WHERE parent.id IS NULL |
| Change VARCHAR type to numeric | Are there unconvertible values? | Check against DBMS-specific conversion rules |
| Remove legacy status | Does existing data still reference that status? | Count rows still using the status to be removed |
| Backfill data | Is source data complete and consistent? | Verify totals or business invariants |

Example before adding NOT NULL to customer.phone_number:

~~~yaml
preConditions:
  - onFail: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM app.customer
        WHERE phone_number IS NULL
~~~

A result of 0 only confirms state **at read time**; it does not prevent another process from writing NULL immediately afterward. In systems with concurrent writes, coordinate application behavior, transactions, or appropriate locking/constraints; typically roll out in expand–migrate–contract phases to avoid enforcing constraints too early.

**Note on SQL with side effects:** preconditions are designed for checking. Never use UPDATE, DELETE, INSERT, or functions with side effects inside sqlCheck to mutate data before a changeset runs. A check should be repeatable and leave business state untouched.

## 12. Making sqlCheck Results Reliable

Several patterns keep comparison results stable.

### 12.1. Returning Violation Counts

~~~sql
SELECT COUNT(*)
FROM app.orders
WHERE total_amount < 0;
~~~

With expectedResult: "0", the check passes when no rows have negative totals. This is only a sample data check; business rules might allow negatives for refunds, so invariants must come from real requirements.

### 12.2. Using CASE to Return a Status String

PostgreSQL-specific example:

~~~sql
SELECT CASE
         WHEN current_database() = 'shop_test'
          AND current_schema() = 'app'
         THEN 'OK'
         ELSE 'BLOCK'
       END;
~~~

In YAML, set **expectedResult: "OK"**. This clearly combines checking both the connection database and schema. Note that current_schema() depends on the current search_path and does not guarantee every DDL statement uses that schema if schemaName is set explicitly. Inspect final SQL and Liquibase configuration.

### 12.3. Avoiding Queries That Return Zero Rows

If a SELECT returns no rows, never assume Liquibase interprets that as 0 or an empty string. Write queries using COUNT, EXISTS wrapped in CASE, or an aggregate guaranteed to return one value. Also avoid returning NULL when "fail" should be represented explicitly.

### 12.4. Handling Performance

A sqlCheck query on a huge table can run for a long time. For instance, checking duplicate emails with GROUP BY over tens of millions of rows can consume substantial memory and I/O. In CI/CD, benchmark on representative data, use indexes or optimized queries where appropriate, and configure operational timeouts/alerts.

Never drop a mandatory check solely because it is slow; evaluate whether data can be validated beforehand by a separate job, verified measurably, and paired with a lightweight final check right before DDL.

## 13. Verifying Database Identity and Guard Limitations

A common mistake is treating dbms, runningAs, and sqlCheck as a complete authentication and authorization system. They verify only what is declared, not every operational dimension.

### 13.1. Misconfiguration Example

Both development and production run PostgreSQL and both have the lb_migrator role. A pipeline runs with the production JDBC URL using the shared changelog. Then:

- **dbms: postgresql** passes.
- **runningAs: lb_migrator** passes.
- A sqlCheck merely checking that the orders table exists also passes.
- The migration can still impact production even though the operator intended to run tests.

To reduce this risk, verify **host/cluster, database name, schema, account, and privileges** against an environment allowlist. In production, secrets should be accessible only to approved jobs, paired with an independent target verification step before update.

### 13.2. Preconditions vs. Pipeline Preflight

**Changelog preconditions** are checks near specific changes and live alongside the changeset. **Pipeline preflight checks** verify broader factors such as release/commit, environment, approvals, backups, secrets, database health, maintenance windows, and impacted targets.

Both layers complement each other. Never cram every deployment policy into a sqlCheck and assume it replaces approval workflows or access control.

## 14. Coordinating with Contexts, Labels, and Environments

Liquibase selects changesets using **context filters** and **label filters**. A changeset excluded by filters may not be considered for execution in that update run, regardless of whether its preconditions would pass.

For instance, a changeset loading demo data exclusively for dev might carry **contextFilter: "@dev"** and preconditions checking target data. The @ prefix requires the context to be explicitly specified in Liquibase versions supporting that syntax, yet it is **not a security boundary**: if a production pipeline accidentally passes dev, the changeset can still run.

Do not use dbms or runningAs conditions as substitutes for environment filters. Conversely, do not use contexts/labels in place of DBMS or privilege checks when SQL depends on specific capabilities.

When a schema change is mandatory for the application across all environments, do not configure it to run only under an optional context. Preconditions should express **mandatory state**, while contexts/labels express **selection scope** per reviewed policy.

## 15. Spring Boot and CI/CD Integration

When Spring Boot includes liquibase-core on the classpath and runs Liquibase at startup, changelog preconditions are evaluated according to the active Liquibase configuration. If a HALT precondition fails, migration failure can prevent the application from starting. That is usually preferable to running an application against an incompatible schema, though multi-replica environments require proper startup and rollback strategies.

A CI/CD pipeline might follow this sequence:

1. Confirm **Java, Liquibase, JDBC driver versions, and changelog artifact**.
2. Verify **database, schema, JDBC URL, role, and permissions** with read-only checks.
3. Run **liquibase validate** to check the changelog per tool capabilities.
4. Run **liquibase status --verbose** to view pending changesets.
5. Run **liquibase update-sql** to review expected SQL before execution.
6. Test migrations and preconditions on a test database with representative data.
7. Review backups, rollback plans, or forward-fix plans before production.
8. Run **liquibase update** via an authorized job; monitor logs, outcomes, and DATABASECHANGELOG.
9. Verify post-deployment schema, data, and application behavior.

Illustrative commands:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

In older docs or versions, the SQL preview command may be written updateSQL. Use the exact CLI syntax of your running version. **Preview SQL generation may handle preconditions differently from live update**, depending on options and version; verify on your exact tooling. Never infer that update-sql output proves all preconditions evaluated with the exact effect of a live update.

Whether Spring Boot or CI/CD owns migrations must be decided explicitly. If both a pipeline and application replicas run Liquibase, DATABASECHANGELOGLOCK coordinates concurrent runs, yet does not replace deployment orchestration or stop older versions from expecting a different schema.

## 16. Testing Preconditions on Both Passing and Failing Paths

Verified practice requires more than running once on a "happy-path" database. Create simulated scenarios in a lab environment:

| Scenario | Expected Condition | Observed Outcome |
|---|---|---|
| PostgreSQL, right user, right DB, no note column | All pass | Changeset executes; note column appears |
| PostgreSQL, wrong username | runningAs fails | HALT; column is not created |
| PostgreSQL, wrong database | sqlCheck current_database fails | HALT; avoids updating wrong schema |
| MySQL instead of PostgreSQL | dbms fails | HALT before PostgreSQL-specific SQL |
| PostgreSQL, note column already exists | sqlCheck column count returns 1 | HALT; avoids duplicate addColumn |
| orders table does not exist | tableExists fails | HALT; investigate changelog ordering |
| Missing metadata read permission | sqlCheck errors or returns unexpected result | onError/onFail per situation; investigate permissions |
| Syntax error in sqlCheck query | Evaluation error | onError: HALT; not marked successful |

A concrete test workflow:

1. Create an isolated test database and the orders table matching the starting structure.
2. Grant the exact username specified in runningAs.
3. Run validate and update-sql; verify the SQL does not target out-of-scope tables.
4. Run update for the passing case; verify the column, DATABASECHANGELOG, and application.
5. Reset the test database or create a clean copy to test each failing branch.
6. Capture Liquibase output, distinguish fail from error, and confirm the changeset is not misrecorded.
7. Test rollback/recovery on dummy data if the change can impact data.
8. Draw conclusions only for the exact tested DBMS/version and matching configuration.

Remember that **preconditions are evaluated whenever Liquibase considers a changeset under its rules**, whereas an ordinary changeset already recorded as successful will not re-run automatically on subsequent updates. Do not expect editing a sqlCheck inside an already deployed changeset to automatically re-verify every environment without an appropriate mechanism.

## 17. Analysis of Three Real-World Scenarios

### Scenario A: Adding UNIQUE When Data Already Has Duplicates

The team wants to add a unique constraint to customer.email. sqlCheck returns 3 duplicate email groups. With onFail: HALT, the migration stops.

**Action plan:** do not remove the check to push forward. Establish a business policy for duplicate customers, clean the data via a verified migration, re-verify, and only then add the constraint. If production holds large volumes, assess unique index creation impact and table lock duration.

### Scenario B: Right DBMS and Username, Wrong Environment

A test pipeline uses the production JDBC URL. The DBMS is PostgreSQL and the username is also lb_migrator, so both initial preconditions pass.

**Action plan:** add database and schema allowlist verification at the pipeline layer, separate secrets/roles per environment, and restrict production execution to approved jobs. Never rely on job name or a shared username as sole proof.

### Scenario C: sqlCheck Errors and Operator Wants MARK_RAN

A changeset adding the note column hits a sqlCheck error because the role lacks permission to read information_schema or the table does not exist yet. An operator suggests MARK_RAN so the pipeline keeps moving.

**Action plan:** that hides an unknown state. Halt deployment, diagnose the missing privilege or migration ordering issue, and verify actual state before making changes. MARK_RAN may be considered only with evidence that the changeset's outcome truly exists, never to bypass evaluation errors.

## 18. Common Errors

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| dbms fails even though SQL looks compatible | Connected to another DBMS or wrong type identifier | Check JDBC URL, driver, DBMS metadata, and Liquibase-supported type names |
| runningAs fails | Wrong account, role/session switch, or username casing rules | Check current_user/session_user and connection identity on the target DBMS |
| sqlCheck returns non-zero | Data violates the condition | Run read-only queries to inspect data; do not use MARK_RAN to skip |
| sqlCheck errors due to missing table | Wrong changelog order, schema, or access permissions | Check tableExists, schemaName, and table-creation changesets |
| sqlCheck has valid SQL yet runs too slowly | Full scan on a large table, missing index | Inspect query plan on representative test DB; optimize check and timeouts |
| expectedResult mismatches due to formatting | NULL result, float formatting, whitespace, or type coercion | Normalize result to COUNT or simple CASE output |
| Precondition passes yet DDL is rejected | User lacks schema modification privileges | Check actual DDL privileges; runningAs checks username only |
| Check passes in test yet fails in production | Differences in data, DBMS version, schema, or configuration | Test against representative data; verify target and previewed SQL |
| Column already exists yet changeset tries to add it | History row out of sync with actual schema or wrong schema checked | Investigate drift and DATABASECHANGELOG; do not delete history casually |
| update-sql and update behave differently | SQL preview mode handles preconditions or inputs differently | Consult version documentation and test commands on a lab database |

Never edit DATABASECHANGELOG directly, clear checksums, or alter status just to turn a failing precondition into a passing outcome. Separate configuration mistakes, dirty data, missing permissions, and out-of-band schema edits.

## 19. Pre-Deployment Checklist

- [ ] I know which DBMSs and database versions this changeset supports.
- [ ] dbms checks the exact DBMS identifier per the active Liquibase documentation.
- [ ] runningAs checks the expected account; database privileges are verified separately.
- [ ] sqlCheck is a read-only query returning a single reliably comparable value.
- [ ] expectedResult has been tested on the real DBMS and JDBC driver.
- [ ] I distinguish onFail from onError and choose HALT for mandatory conditions.
- [ ] I do not use MARK_RAN to conceal invalid data or unverified schema.
- [ ] I know whether the precondition scope is changelog-level or changeset-level.
- [ ] I understand context/label filters can prevent a changeset from being selected.
- [ ] I have verified host, database, schema, JDBC URL, and permissions before update.
- [ ] I have reviewed generated SQL and tested on representative data.
- [ ] I have a rollback, forward-fix, or recovery plan if the migration causes issues.
- [ ] I have verified DATABASECHANGELOG state and schema objects after deployment.
- [ ] I do not expose sensitive data in check SQL, messages, or logs.

## 20. Conclusion

The three preconditions **dbms**, **runningAs**, and **sqlCheck** answer three distinct questions: *which database engine is being used*, *which user is connected*, and *whether data/schema state satisfies assumptions*. Together they turn deployment assumptions into verifiable checks stored alongside the changelog.

To use them effectively, write clear conditions, choose appropriate **onFail/onError** policies, prefer halting when state is uncertain, verify connections against the right environment, and test both passing and failing paths. Within the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module, these habits reinforce changeset management, checksums, DATABASECHANGELOG history, rollbacks, and Spring Boot/CI/CD integration, making migrations verifiable and traceable across environments.
