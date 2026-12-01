# Adding, Changing, or Dropping Default Values

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, under the **Table Changes** chapter, a very common migration task is configuring a **default value** for a column. For example, new invoice records default to status **PENDING**, new registrations default to **is_active = true**, or new log records default to **created_at = CURRENT_TIMESTAMP**. When business requirements evolve, teams must know how to **add**, **change**, or **drop** default values while preserving data and deployment history.

Liquibase helps manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and the **DATABASECHANGELOG** history table, while also supporting migration verification, rollbacks, and deployment via Spring Boot or CI/CD. In this topic, the two primary change types are **addDefaultValue** and **dropDefaultValue**. They alter the schema definition, whereas updating existing rows is a separate migration decision.

After this lesson, learners should be able to distinguish default values from NOT NULL, understand behavior for legacy rows and new INSERTs, pick the right Liquibase attribute for each data type, design rollbacks when changing defaults, and verify generated SQL on an actual database management system.

## 1. What Does a Default Value Mean at the Database Layer?

A default value is an expression or constant that the **database** can use to populate a column when an insert operation omits a value for that column. For instance, an **invoice** table has a **status** column with default **PENDING**:

~~~sql
INSERT INTO invoice (id, amount) VALUES (101, 150000);
~~~

If the status column has a valid default, the database can store **PENDING** for the new row. Meanwhile:

~~~sql
INSERT INTO invoice (id, amount, status)
VALUES (102, 250000, 'PAID');
~~~

This row uses the explicitly supplied value **PAID**. In most relational DBMS engines, if an INSERT **explicitly specifies NULL** for a nullable column, the database stores NULL instead of applying the default:

~~~sql
INSERT INTO invoice (id, amount, status)
VALUES (103, 100000, NULL);
~~~

Thus, distinguish four cases:

| Scenario | Typical Behavior |
|---|---|
| INSERT omits column with default | Database applies the default value |
| INSERT passes an explicit value | Database stores the supplied value |
| INSERT passes explicit NULL into nullable column | May store NULL without substituting the default |
| UPDATE does not touch the column | Existing column value remains unchanged |

Some DBMS engines also support the SQL **DEFAULT** keyword, for instance inside an INSERT to request the default value. Exact syntax depends on the DBMS and should be tested against the target database.

**Default is not equivalent to NOT NULL.** A default determines what value is used in certain cases when no value is supplied; a NOT NULL constraint controls whether a column may hold NULL. A column can have both a default and allow NULL. Conversely, a NOT NULL column can still have no default: in that case, the application must usually provide a valid value in every INSERT.

**A default also does not equate to updated existing data.** Changing the default of an existing column generally does not modify already-stored rows; if historical data must be standardized, perform a separate backfill.

## 2. Three Primary Operations in Liquibase

Liquibase supports three main patterns when altering defaults on an **existing column**:

1. **Add default**: use **addDefaultValue** to configure a new default value or expression.
2. **Change default**: on many DBMS engines, also use **addDefaultValue** with the new value to replace the current default; verify behavior on your target DBMS, especially when defaults are stored as standalone constraints.
3. **Drop default**: use **dropDefaultValue**, so the database no longer supplies a default when the column is omitted.

Both change types modify **column metadata/schema**, not data via UPDATE statements.

Common attributes:

| Attribute | Role | Notes |
|---|---|---|
| **tableName** | Table containing the target column | Must match the actual table name |
| **columnName** | Column whose default is modified | Must exist prior to execution |
| **schemaName** | Schema of the table | Used when the project specifies schemas explicitly |
| **columnDataType** | Column data type | May be required by some DBMS engines, especially when generating ALTER statements |
| **defaultValue** | String-typed default value | For example **PENDING**, **STANDARD** |
| **defaultValueNumeric** | Numeric value | For example **0**, **100**, **1.5** |
| **defaultValueBoolean** | Boolean value | For example **true**, **false** |
| **defaultValueDate** | Fixed date/time value per Liquibase syntax | Not equivalent to a current-timestamp function |
| **defaultValueComputed** | Database expression | For example **CURRENT_TIMESTAMP**, if supported by the DBMS |
| **defaultValueConstraintName** | Default constraint name, primarily relevant to SQL Server | Check Liquibase version and constraint management conventions |

Never specify multiple **defaultValue...** attributes on the same operation as a "fallback". Choose **one value type** matching your design and what your running Liquibase/DBMS versions support.

## 3. Adding a Default Value to an Existing Column

Suppose the **invoice** table already has column **status VARCHAR(24)**, currently nullable and without a default. Starting from the new release, any invoice created without passing status must default to **PENDING**.

YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-invoice-status-default"
      author: "platform"
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: invoice
            columnName: status
      changes:
        - addDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
            defaultValue: PENDING
      rollback:
        - dropDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
~~~

Meaning of the changeset:

- **columnExists** checks that the target column already exists; if not, **HALT** stops deployment to investigate migration ordering.
- **addDefaultValue** sets the default for eligible future INSERT statements.
- **rollback** uses **dropDefaultValue** because the initial state in this example was **no default**. If a previous default existed, this rollback would not restore the original state; you would need to preserve and restore the old default instead.
- **columnDataType** is declared explicitly to support DBMS engines that require type information when generating ALTER; whether it is mandatory depends on the DBMS.

Equivalent SQL intent on PostgreSQL:

~~~sql
ALTER TABLE invoice
ALTER COLUMN status SET DEFAULT 'PENDING';
~~~

This is illustrative PostgreSQL SQL, not universal standard SQL for every DBMS. Liquibase generates SQL based on the connected database and driver version. Therefore, preview results with **update-sql** rather than assuming all engines use identical ALTER syntax.

### What Happens to Existing Invoices?

Suppose before the migration the table contains:

| id | status before migration |
|---|---|
| 1 | NULL |
| 2 | CREATED |
| 3 | PAID |

Running **addDefaultValue** alone will not change the status of those three rows. After the migration, old rows normally remain **NULL**, **CREATED**, and **PAID**; only new INSERT operations omitting status receive the **PENDING** default.

If the requirement also states "no existing invoice may remain with status NULL", that is a **separate data migration**; do not assume addDefaultValue already fulfilled that requirement.

## 4. Changing a Default Value: Managing Before and After States

Suppose an earlier release set **status = PENDING**, and starting from a new release the team wants new invoices to default to **QUEUED**.

State model:

~~~text
Before migration:
    invoice.status DEFAULT 'PENDING'

Default-change changeset:
    addDefaultValue(defaultValue = 'QUEUED')

After migration:
    invoice.status DEFAULT 'QUEUED'

Planned rollback:
    restore DEFAULT 'PENDING'
~~~

On many DBMS engines, **addDefaultValue** can be used to set a new default on a column that already has one, rather than looking for a change type named "modifyDefaultValue". YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-invoice-status-queued"
      author: "platform"
      changes:
        - addDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
            defaultValue: QUEUED
      rollback:
        - addDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
            defaultValue: PENDING
~~~

Crucially, **rollback must restore the previous value**. If you roll back using **dropDefaultValue**, the post-rollback state becomes "no default", which differs from the pre-migration state.

However, replacement behavior is not identical across all DBMS engines. For example, SQL Server typically manages defaults as **default constraints**; if an older constraint already exists, the generated statements may need to locate and drop the old constraint before creating the new one. Never assert that the YAML above runs unchanged on every engine without inspecting the planned SQL. If the DBMS requires multiple steps, you may need an explicit **drop old default then add new default** sequence, with reverse rollback and intermediate-state control.

### Does Changing the Default Update Existing Rows?

No. Suppose you have:

~~~text
invoice 101: status=PENDING (written earlier)
invoice 102: status=PAID
invoice 103: status=NULL
~~~

After changing the default to **QUEUED**, rows 101, 102, and 103 keep their stored values. The new default primarily affects new INSERTs that omit status. If you want to transition old **PENDING** rows to **QUEUED**, evaluate the business logic and run a separate data migration; never mass-update rows simply because the default changed.

Note that the application may still explicitly pass **PENDING**. When it does, the database stores the application-supplied value rather than applying the default. Changing a database default must go hand-in-hand with auditing mappers, ORMs, JDBC code, batch jobs, triggers, and other writers.

## 5. Dropping a Default Value

Suppose after running for a while, every client creating an invoice must explicitly pass status. The team wants to remove the **QUEUED** default.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-invoice-status-drop-default"
      author: "platform"
      changes:
        - dropDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
      rollback:
        - addDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
            defaultValue: QUEUED
~~~

In this example, the rollback restores **QUEUED** because that was the default prior to removal.

After dropping the default:

- **INSERT passing status explicitly** still succeeds if the value is valid.
- **INSERT omitting status** may store NULL if the column is nullable, or fail if the column is **NOT NULL**, depending on the DBMS and table definition.
- Already-stored records do not vanish or change values.
- Dropping a default does not automatically add a NOT NULL constraint, nor does it force clients to supply status if the schema still permits NULL.

On PostgreSQL, illustrative SQL:

~~~sql
ALTER TABLE invoice
ALTER COLUMN status DROP DEFAULT;
~~~

In SQL Server, a default is typically a column-bound constraint; dropping it may require operating on the specific constraint name. A multi-DBMS migration must rely on **the SQL generated by Liquibase for the exact target database**, rather than assuming universal behavior from one sample SQL snippet.

## 6. Choosing the Right Default Value Type

String literals, numbers, booleans, fixed dates, and database expressions carry different meanings. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-account-is-active-default"
      author: "platform"
      changes:
        - addDefaultValue:
            tableName: account
            columnName: is_active
            columnDataType: BOOLEAN
            defaultValueBoolean: true

  - changeSet:
      id: "20261119-011-order-retry-count-default"
      author: "platform"
      changes:
        - addDefaultValue:
            tableName: order_task
            columnName: retry_count
            columnDataType: INTEGER
            defaultValueNumeric: 0

  - changeSet:
      id: "20261119-012-event-created-at-default"
      author: "platform"
      changes:
        - addDefaultValue:
            tableName: event_log
            columnName: created_at
            columnDataType: TIMESTAMP
            defaultValueComputed: CURRENT_TIMESTAMP
~~~

These changesets are standalone examples assuming the tables/columns already exist and the DBMS supports them. Never run them against a real database without verifying the schema first.

| Requirement | Appropriate Attribute | Explanation |
|---|---|---|
| Fixed string **PENDING** | **defaultValue: PENDING** | Database uses a string literal |
| Integer **0** | **defaultValueNumeric: 0** | Database uses a numeric literal |
| Boolean **true** | **defaultValueBoolean: true** | Depends on how the DBMS maps booleans |
| **Fixed** date/time | **defaultValueDate** | Suitable for a specific literal date/time point |
| Record insertion timestamp | **defaultValueComputed: CURRENT_TIMESTAMP** | Database evaluates the expression per supported timing/operation |
| Sequence-driven value | **defaultValueComputed** with DBMS-specific expression | Sequence syntax and default support vary by database |

**defaultValueDate is not a drop-in substitute for CURRENT_TIMESTAMP.** A fixed date value and a database-evaluated time function on INSERT mean very different things. Avoid improper quoting that turns **CURRENT_TIMESTAMP** into a literal string when the goal is capturing actual insertion time.

For sequences, default expressions can be DBMS-specific, such as **nextval(...)** in PostgreSQL. Verify DBMS rules, existing identity/auto-increment mechanisms, and Liquibase SQL generation; avoid configuring two conflicting key-generation mechanisms.

## 7. Differences Between Defaults in createTable/addColumn and addDefaultValue

There are three common times to declare a default:

### 7.1. When Creating a New Table

You can declare the default directly inside the column definition of **createTable**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-create-delivery-job"
      author: "platform"
      changes:
        - createTable:
            tableName: delivery_job
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: state
                  type: VARCHAR(20)
                  defaultValue: NEW
                  constraints:
                    nullable: false
~~~

Here the default is part of the **state** column definition at creation time. There is no need for another **addDefaultValue** changeset merely repeating the same configuration.

### 7.2. When Adding a Column to an Existing Table

**addColumn** can also declare default attributes inside the column definition. However, adding a column with a default to a **table that already contains data** can exhibit different behavior and cost depending on DBMS, version, and DDL implementation: metadata-only, table rewrite, locking, or internally projecting the default onto existing rows.

Never assume all existing rows will be physically updated, nor assume all existing rows will remain NULL. Inspect actual data state before and after on a representative DBMS.

**Distinguish two attributes in addColumn**: **defaultValue** sets the column's schema default; whereas **value** may be used to populate values into existing rows according to the change type's behavior. These two mechanisms serve different goals and must be verified.

### 7.3. When the Column Already Exists

When you only need to alter the default configuration of an **existing column**, **addDefaultValue** is the direct choice. It keeps changeset intent focused and makes reviewing schema impact straightforward.

| Context | Typical Change Type | What to Verify |
|---|---|---|
| Initial table creation | **createTable** with column default | Default created properly, constraints consistent |
| Adding new column to populated table | **addColumn** with/without default | Existing-row state, locking, DDL cost |
| Adding default to existing column | **addDefaultValue** | Default applies to new INSERTs |
| Changing old default to new default | **addDefaultValue** or DBMS-appropriate sequence | Constraint replacement and rollback behavior |
| Removing default | **dropDefaultValue** | Application still writes valid data without default |

## 8. Defaults and Data Backfill: Two Goals Best Separated

Suppose the **customer** table already has millions of rows with **contact_channel** currently NULL. New requirements:

- New customers default to **EMAIL**.
- Existing rows with NULL must be updated to **EMAIL**.
- Once the application stabilizes, the column must disallow NULL.

These are three distinct goals: **setting a default**, **backfilling data**, and **tightening constraints**. Separating them controls update volume, release gating, and rollback safety.

### Step A — Set the Default for New Records

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-030-customer-channel-default"
      author: "platform"
      changes:
        - addDefaultValue:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(16)
            defaultValue: EMAIL
      rollback:
        - dropDefaultValue:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(16)
~~~

This step ensures INSERTs omitting contact_channel can receive **EMAIL**, yet **does not modify existing NULL rows**.

### Step B — Backfill Historical Data

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-031-customer-channel-backfill"
      author: "platform"
      changes:
        - update:
            tableName: customer
            columns:
              - column:
                  name: contact_channel
                  value: EMAIL
            where: contact_channel IS NULL
~~~

The WHERE clause avoids overwriting non-NULL values. However, on very large tables, a single UPDATE can cause locks, transaction log growth, and replication pressure. Consider a batched job or dedicated backfill plan with monitoring and verifiable results.

**You cannot safely auto-roll back a backfill merely by resetting every EMAIL back to NULL.** Some rows may already have been EMAIL prior to the migration or updated by the application afterward. To reverse accurately, you need snapshots or an audit trail of updated row keys.

### Step C — Apply NOT NULL Once Data and Application Are Ready

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-032-customer-channel-not-null"
      author: "platform"
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE contact_channel IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(16)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: contact_channel
            columnDataType: VARCHAR(16)
~~~

This step should run only after all write sources are compatible and the zero-NULL check is reliable at deployment time.

**Splitting into three changesets does not automatically create three separate releases.** If all three sit in the changelog and run in one **update** invocation, Liquibase executes them consecutively. For systems requiring application deployments between steps, use deliberate release plans, labels/contexts, or artifact scoping to pause at the right point.

## 9. Designing Rollback Around Pre-Migration State

True rollback means **restoring the state prior to the change**, not blindly running any inverse-looking operation.

| Forward Change | Prior State | Intentional Rollback |
|---|---|---|
| Add default **PENDING** | No default | **dropDefaultValue** |
| Change **PENDING** to **QUEUED** | Default **PENDING** | **addDefaultValue** with PENDING |
| Drop default **QUEUED** | Default **QUEUED** | **addDefaultValue** with QUEUED |
| Backfill NULL rows to EMAIL | Some rows NULL, some already EMAIL | Requires reconciliation data/snapshot; no safe automatic inverse |
| Add NOT NULL | Nullable column | **dropNotNullConstraint**, with compatibility checks |

Some change types support automatic rollback on certain Liquibase/DBMS versions, yet that never replaces reviewing real impact. Specifically, **dropDefaultValue** can erase knowledge of the prior value from the schema; without an explicit rollback declaration, never assume Liquibase knows the old default to restore it.

If a default-changing changeset has already been deployed to a shared environment, **never edit that old changeset** to alter its value. Instead, add a new changeset with a distinct ID clearly documenting the reason and rollback plan. Liquibase relies on **checksums** in **DATABASECHANGELOG** to detect edits to executed changesets.

### An Important DBMS-Specific Rollback Caveat

Databases may store defaults as constraints, expressions, or engine-specific metadata. Rolling back **addDefaultValue** may require knowing a default constraint name; rolling back **dropDefaultValue** may require reconstructing a properly typed expression. Always inspect rollback SQL and test against the target DBMS.

Rolling back a migration also does not guarantee older application builds are compatible with data written by newer builds. If the new app wrote **QUEUED** rows and you roll back the default to **PENDING**, existing QUEUED rows remain. Rollback procedures must assess schema, data, and application versions together.

## 10. Notable Differences Across DBMS Engines

There is no single ALTER DEFAULT syntax shared across all DBMS engines. Liquibase reduces the need to handwrite per-DBMS SQL, yet it does not eliminate the need for verification.

| DBMS | What to Watch When Changing Defaults |
|---|---|
| **PostgreSQL** | Typically **ALTER TABLE ... ALTER COLUMN ... SET DEFAULT / DROP DEFAULT**. Expressions may use CURRENT_TIMESTAMP or DBMS functions; check types and implicit casts |
| **MySQL/MariaDB** | ALTER behavior and default expressions depend on version, storage engine, and column type; **columnDataType** can be critical when Liquibase builds DDL |
| **Microsoft SQL Server** | Defaults are usually **default constraints**; pay attention to constraint names when replacing or dropping; one column cannot hold overlapping default constraints |
| **Oracle** | Supports defaults via engine-specific syntax; check DATE/TIMESTAMP, sequences, and expressions for compatibility |
| **H2 or other test databases** | Convenient for rapid checks, yet cannot replace testing on the production DBMS because DDL and data types can differ |

SQL Server example: when creating a default constraint on a column, assigning a stable name makes administration and rollback easier. Liquibase supports attributes such as **defaultValueConstraintName** in versions offering that capability. This is **not** an attribute you should expect to behave identically across all DBMS engines.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-040-invoice-status-default-mssql"
      author: "platform"
      dbms: mssql
      changes:
        - addDefaultValue:
            tableName: invoice
            columnName: status
            columnDataType: VARCHAR(24)
            defaultValue: PENDING
            defaultValueConstraintName: df_invoice_status
~~~

This example applies only to SQL Server and should only be used when your Liquibase runtime supports that attribute. If a project supports multiple DBMS engines, decide whether a portable changeset works or whether separate changesets filtered by **dbms** are required. Never copy SQL Server constraint syntax blindly to PostgreSQL.

With **defaultValueComputed**, supported expressions vary by DBMS and Liquibase version. Consult relevant documentation, inspect generated SQL, and test INSERT execution. An expression valid in a SELECT query is not guaranteed to be allowed by the DBMS as a column default.

## 11. How to Verify Defaults After Deployment

Verifying a default requires two kinds of evidence: updated **column metadata** and expected database **INSERT behavior**.

### 11.1. Checks Before Running the Migration

Use the exact changelog artifact and Liquibase version of the target environment:

~~~bash
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **validate** checks changelog structure and Liquibase-supported validation rules.
- **status --verbose** lists pending changesets.
- **update-sql** previews the SQL Liquibase plans to generate; helps spot DBMS-specific DDL differences, especially how default constraints are created or dropped.

These commands require connection URL, credentials, changelog, and context/label settings matching a test database. Flag names may differ slightly by version; never use production purely to experiment with DDL.

### 11.2. Checking Metadata After update

Use DBMS catalog queries, schema management tools, or a Liquibase **snapshot** report to confirm the column's active default. PostgreSQL example:

~~~sql
SELECT
    column_name,
    column_default,
    is_nullable,
    data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'invoice'
  AND column_name = 'status';
~~~

Confirm the result matches the expected value or expression. Note that catalog expressions may be normalized, cast-annotated, or reformatted by the DBMS; avoid overly brittle exact-string comparisons on formatted display text.

### 11.3. Verifying INSERT Behavior

On a test database:

1. Insert a row **omitting the column** that has the default.
2. Query it back to confirm the DBMS applied the expected default.
3. Insert a row **passing an explicit value**, confirming the explicit value is preserved.
4. If the column is nullable, test passing **explicit NULL** to observe actual rules.
5. After changing or dropping a default, repeat the relevant cases.
6. Confirm existing rows were not altered unintentionally.

Never run ad-hoc test INSERTs directly against production tables without an approved data and cleanup plan. For temporal columns and computed defaults, check timezones, precision, and when the database evaluates the expression.

### 11.4. Verifying Rollback

If the changeset declares a rollback, inspect the rollback SQL (using your CLI version's syntax) and test it on a separate database. Observe **default state before/after rollback** and check whether rows inserted while the new default was active still satisfy business rules.

A test proving only that the changelog parses cleanly does not prove rollback will execute or restore the prior value accurately.

## 12. Integrating Spring Boot and CI/CD

In Spring Boot applications, Liquibase can run at startup when enabled with a changelog on the classpath:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When the application opens a connection and executes migrations, Liquibase reconciles changesets against **DATABASECHANGELOG**. Therefore, default changes must be released as new changesets—never edit already-executed changesets to avoid checksum mismatches.

A safe release sequence for default changes:

1. **Audit write paths**: does the app/ORM omit the column so the DB applies the default, or always pass a value including NULL?
2. **Check compatibility**: if changing the default alters business semantics, can both old and new app versions read/handle the new value?
3. **Create a dedicated changeset**: clearly state before/after default states, preconditions, rollback, and target DBMS.
4. **Run validate/update-sql** against a suitable database or clone; review generated SQL.
5. **Run update** on a test environment carrying production-like history.
6. **Verify metadata and INSERT behavior** before promoting to the next environment.
7. **Record artifacts, commit, Liquibase version, and deployment output** for traceability.
8. **Deploy under control**: assign clear ownership to a migration job or app startup; avoid running conflicting Liquibase configs from multiple places.

If changing a default and normalizing legacy data together, separate them with distinct verification gates. Never alter defaults simultaneously with breaking app changes without a phased rollout plan.

**Important ORM reminder:** JPA/Hibernate, SQL builders, and bulk importers often include every column in generated INSERT statements. When they pass explicit values or NULL, the database default may never be triggered. Never inspect schema alone while ignoring the actual SQL emitted by the application.

## 13. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Default added yet legacy rows remain NULL | addDefaultValue is not a backfill | Write a separate data update migration and verify row counts |
| New INSERTs still store NULL | Application passes explicit NULL; column is nullable | Inspect actual SQL and NOT NULL rules |
| Changed default from PENDING to QUEUED yet app still creates PENDING | Application explicitly sends PENDING | Fix write-path configuration or default usage |
| ALTER fails on SQL Server | Old default constraint still exists or constraint name differs | Inspect catalog, generated SQL, and drop/add constraint plan |
| SQL passes on H2 yet fails on production | DBMS, driver, or default expression mismatch | Test on a production-equivalent DBMS |
| Used CURRENT_TIMESTAMP yet DB stores literal text | Used string literal instead of computed expression | Use computed attribute and inspect generated SQL |
| Rollback turns default into "no default" | Used dropDefaultValue in rollback of a default-replacement step | Restore pre-migration default with addDefaultValue |
| Changeset reports checksum mismatch | Executed changeset content was edited | Restore old changeset and append a new changeset |
| Dropping default causes app INSERT failures | Column is NOT NULL and client omits column | Deploy app supplying values before dropping default |
| Default added yet has no effect in one environment | Migration not applied or wrong schema/database | Verify URL, schema, DATABASECHANGELOG, and catalog |

Never fix errors by clearing checksums or hand-editing history rows without investigating root cause. Determine whether the issue lies in **changelog definition**, **deployment configuration**, **DBMS-supported SQL**, or **application INSERT statements**.

## 14. Step-by-Step Hands-On Exercise

Run on an isolated test database; match the target DBMS and Liquibase version if possible.

**Problem:** Table **invoice** has nullable column **status VARCHAR(24)** with no default. Assume existing rows already hold several distinct statuses.

**Phase 1 — Add Default**

- Create an **addDefaultValue** changeset with **PENDING**.
- Inspect SQL via **update-sql** and deploy to the test database.
- Insert an invoice omitting status and verify the result.
- Query pre-migration invoices and confirm they were not altered automatically.

**Phase 2 — Change Default**

- Create a new changeset with **QUEUED**, declaring a rollback restoring **PENDING**.
- Run the migration and insert a new invoice.
- Query earlier PENDING invoices and confirm they are still PENDING.
- Verify why application-level defaults can override this behavior.

**Phase 3 — Drop Default**

- Create a **dropDefaultValue** changeset whose rollback restores **QUEUED**.
- Run the migration; inspect column metadata to verify no default remains.
- Test an INSERT omitting status on the nullable table and observe the result.
- Repeat in a test-only variation where the column has NOT NULL to observe failure/validity conditions.

**Phase 4 — Rollback**

- Use your Liquibase version's rollback command on the test database to reverse the drop-default step.
- Confirm metadata returns to **QUEUED**, not **PENDING** or **no default**.
- Discuss why rows inserted while the QUEUED default was active do not automatically change to another value.

Success means the learner can independently explain **schema default values**, **actual stored row values**, and **application INSERT behavior**, rather than conflating all three.

## 15. Review Checklist for Default-Change Migrations

Before merging or running a migration, confirm:

- Identified the exact table, schema, column, data type, and current default state.
- Clarified whether the operation **adds**, **changes**, or **drops** a default; stated changeset purpose clearly.
- Used exactly one **defaultValue...** attribute matching the literal type or expression.
- Confirmed whether the default is a literal or a database-evaluated expression.
- Separated impact on new INSERTs from legacy rows and NULL values.
- If backfill or NOT NULL is needed, separated the plan and verified independently.
- Audited ORM/application behavior, especially explicit values or explicit NULL writes.
- Inspected generated SQL for the target DBMS and Liquibase version.
- For SQL Server, handled default constraints and constraint names per actual state.
- Prepared a rollback restoring **the exact pre-migration default**, not merely dropping defaults blindly.
- Tested both migration and rollback on a representative database, verifying metadata and INSERTs.
- Kept recorded changesets immutable, using new changesets for subsequent changes.

**Conclusion:** In Liquibase, **addDefaultValue** sets or updates a column's default value, while **dropDefaultValue** removes it. The core of safe migration is understanding that **a default is a schema rule for future writes**, not an automatic replacement for all NULLs or existing data. Whenever business rules change, document before/after states clearly, select the exact value type, inspect DBMS-specific SQL, design an accurate rollback, and coordinate application changes within your multi-environment deployment workflow.
