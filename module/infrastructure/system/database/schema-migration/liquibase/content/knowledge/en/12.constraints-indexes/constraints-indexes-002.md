# Creating Foreign Keys and Controlling Violating Data in Liquibase

## 1. The Problem: Adding Constraints to a Database with Existing Data

A **foreign key (FK)** ensures that a referencing value in a child table matches a referenced key in a parent table, according to the rules enforced by the DBMS. In an order system, <code>customer_order.customer_id</code> references <code>customer.id</code>: an order associated with a customer must point to a real customer.

When a system is brand new and tables are empty, adding an FK can be relatively straightforward. However, in an already running database, there may exist:

- Orders carrying a <code>customer_id</code> that no longer exists in the customer table (*orphan records*).
- NULL values even though business rules require a customer.
- A parent column lacking an appropriate PRIMARY KEY/UNIQUE constraint, or incompatible data types between the two columns.
- Data differences across dev, staging, and production caused by legacy imports.
- Applications actively writing data during schema changes, causing pre-migration check results to quickly become stale.

**Adding an FK does not automatically fix violating records.** If the DBMS has to check existing data when creating the constraint, the migration can fail and leave a half-applied deployment depending on the DBMS's transactional capabilities. Therefore, the task is not merely writing <code>addForeignKeyConstraint</code>, but also **detecting, classifying, remediating, and preventing violating data from returning**.

This lesson is part of the **Constraints and Indexes** chapter in the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module helps you master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. The content focuses on safely adding FKs to real data rather than treating a successful changeset execution as sufficient proof of business correctness.

After this lesson, learners should know how to:

1. Design FKs based on the right tables, columns, target keys, and delete/update behaviors.
2. Use Liquibase to create and drop foreign keys via changesets with a clear history.
3. Write queries to detect orphan data and distinguish FK violations from NOT NULL violations.
4. Choose auditable data remediation approaches instead of arbitrarily deleting or modifying data.
5. Use preconditions, SQL previews, testing, and multi-step rollouts to reduce production risk.

## 2. Data Model and Referential Principles

Suppose there are two tables:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE customer_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    order_total DECIMAL(15, 2) NOT NULL
);
~~~

Without an FK, the database could contain rows like:

| customer_order.id | customer_id | Meaning |
|---|---|---|
| 101 | 10 | Valid if <code>customer.id = 10</code> exists |
| 102 | 999 | Violation if customer 999 does not exist |
| 103 | NULL | Does not violate a standard single-column FK, but may violate business rules |

When creating an FK from <code>customer_order.customer_id</code> to <code>customer.id</code>, the DBMS protects the referential relationship for DML operations within the constraint's scope. An FK does not mean every order is required to have a customer, because NULL eligibility is governed separately by a <code>NOT NULL</code> constraint on the child column.

### 2.1. Conditions for a Valid FK

Before writing a migration, verify:

| Condition | Verification Question |
|---|---|
| Tables/columns exist | Are the child table, child column, parent table, and referenced column in the right schema? |
| Referenced key | Does the parent column or column set have an appropriate primary key/unique key per DBMS requirements? |
| Data types | Are the type, size, signed/unsigned, collation, or comparison characteristics compatible? |
| Column count and order | Does a composite FK have the exact same column count and order matching the target key? |
| Existing data | Are there any child records referencing nonexistent values? |
| NULLs and business rules | Is NULL allowed? If not, add NOT NULL in a separate change once data is ready |
| Privileges | Is the migration account permitted to create constraints on the relevant tables/schemas? |
| DBMS | Are the FK type, update/delete actions, validation mode, and transactional behavior supported? |

In most relational designs, the referenced key must be a suitable PRIMARY KEY or UNIQUE constraint. Do not rely on DBMS-specific exceptions or extensions when deploying the same changelog across multiple database engines.

### 2.2. What Does an FK Protect and What Does It Not Protect?

An FK protects the existence of target values and the associated delete/update rules per the DBMS. An FK does **not** check:

- Whether the customer is still active or has a locked account.
- Whether the order belongs to the customer's correct organization/tenant, if the FK only references <code>customer_id</code>.
- Whether <code>customer_id</code> is required to be non-NULL.
- Whether legacy records have been semantically cleaned up rather than merely having valid references.

This is why FKs must be combined with proper key design, NOT NULL, unique constraints, check constraints, and business rules.

## 3. Creating Foreign Keys with addForeignKeyConstraint

Liquibase provides the <code>addForeignKeyConstraint</code> change type to describe an FK conceptually, allowing the tool to generate SQL corresponding to the target DBMS.

YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-order-customer-fk
      author: db-team
      changes:
        - addForeignKeyConstraint:
            baseTableName: customer_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_customer_order_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: customer_order
            constraintName: fk_customer_order_customer
~~~

Note the role of each attribute:

| Attribute | Meaning |
|---|---|
| <code>baseTableName</code> | Name of the child table containing the referencing column |
| <code>baseColumnNames</code> | Child column name or list of column names |
| <code>referencedTableName</code> | Name of the referenced parent table |
| <code>referencedColumnNames</code> | Column name or list of column names belonging to the target key |
| <code>constraintName</code> | FK name; should be meaningful and consistent across deployments |
| <code>baseTableSchemaName</code> | Schema of the child table when explicit qualification is needed |
| <code>referencedTableSchemaName</code> | Schema of the parent table when explicit qualification is needed |
| <code>onDelete</code>, <code>onUpdate</code> | Referential actions when the parent key is deleted or updated, if supported by the DBMS |
| <code>deferrable</code>, <code>initiallyDeferred</code> | Ability to defer constraint checking on DBMSs that support it |
| <code>validate</code> | Option to validate existing data, whose semantics and support depend on DBMS/version |

**Do not confuse the reference direction:** <code>base*</code> is always the side holding the foreign key; <code>referenced*</code> is the side holding the referenced key. Reversing them will alter integrity semantics or cause the DDL to fail.

In this example, <code>rollback</code> only drops the constraint. It **does not delete** child/parent records, does not undo prior data fixes, and does not guarantee reverting the application to its pre-release state.

### 3.1. Equivalent XML Example

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="001-add-order-customer-fk" author="db-team">
        <addForeignKeyConstraint
            baseTableName="customer_order"
            baseColumnNames="customer_id"
            referencedTableName="customer"
            referencedColumnNames="id"
            constraintName="fk_customer_order_customer"/>

        <rollback>
            <dropForeignKeyConstraint
                baseTableName="customer_order"
                constraintName="fk_customer_order_customer"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

Use an XSD schema compatible with your project's Liquibase version. These YAML and XML examples express the same concept; do not put two changesets with the same identifier into the same live changelog.

### 3.2. Key Names and Schemas Must Be Consistent

Name FKs using a convention such as <code>fk_[child_table]_[parent_table]</code> or a sufficiently short name that does not collide within the scope defined by the DBMS. Clear names make reading error logs, searching FKs in the catalog, writing rollbacks, and assessing impact much easier.

When tables reside in different schemas:

~~~yaml
changes:
  - addForeignKeyConstraint:
      baseTableSchemaName: sales
      baseTableName: customer_order
      baseColumnNames: customer_id
      referencedTableSchemaName: crm
      referencedTableName: customer
      referencedColumnNames: id
      constraintName: fk_order_crm_customer
~~~

This is an example snippet placed inside a <code>changeSet</code>, not a complete changelog. Cross-schema FKs can only be used if permitted by the DBMS, privileges, and deployment architecture. When cleaning data, queries must also specify the exact same schemas to avoid inspecting the wrong objects.

## 4. Detecting Orphan Child Records Before Adding an FK

The hardest part of migrations on live systems is usually **historical data**. Before adding the constraint, verify whether all non-NULL foreign key values currently have a corresponding parent.

### 4.1. Listing Orphan Records

SQL example applicable across the common syntax of many RDBMSs:

~~~sql
SELECT
    o.id AS order_id,
    o.customer_id
FROM customer_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL
ORDER BY o.id;
~~~

The query finds orders that have a <code>customer_id</code> with no customer carrying that matching ID. The condition <code>o.customer_id IS NOT NULL</code> is intentional: in a standard single-column FK, NULL is not a referential violation.

On a large table, do not blindly run a query fetching all rows directly during peak hours. Use statistics, pagination, or batched reporting; query optimization depends on the DBMS, indexes, and actual data.

### 4.2. Counting Violating Records

~~~sql
SELECT COUNT(*) AS orphan_count
FROM customer_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

If the result is 0, no violations of the form "non-NULL child key without a parent" were detected at **query execution time**. This is a necessary signal, but not sufficient to conclude that the constraint will be created successfully: there could still be data type errors, privilege issues, missing target keys, wrong schema names, or concurrent writes.

Also distinguish this from:

~~~sql
SELECT COUNT(*) AS missing_customer_count
FROM customer_order
WHERE customer_id IS NULL;
~~~

The second query checks NULLs against business rules, **not FK violations**. If every order must have a customer, remediate the NULLs and add <code>NOT NULL</code> in a planned change.

### 4.3. A Data Classification Example

Suppose the <code>customer</code> table has IDs 10 and 20; the <code>customer_order</code> table contains:

| order_id | customer_id | Check Result |
|---|---|---|
| 501 | 10 | Valid |
| 502 | 20 | Valid |
| 503 | 999 | Orphan |
| 504 | NULL | Does not violate single-column FK; requires business evaluation |
| 505 | 10 | Valid |

Before creating the FK, a decision must be made on how to handle record 503. Do not arbitrarily overwrite it to <code>customer_id = 10</code> simply because ID 10 exists: doing so can turn a technical violation into incorrect business information.

## 5. Strategies for Handling Violating Data

There is no single "cleanup" SQL statement that works for every system. The choice depends on the root cause of the discrepancy and auditability requirements.

| Strategy | When Is It Appropriate? | What Must Be Verified |
|---|---|---|
| **Restore or insert missing parent records** | The customer is real, but master data is missing due to a migration/conversion | Reliable data source exists; do not fabricate fake records just to satisfy the FK |
| **Remap referencing keys** | <code>customer_id</code> was mapped incorrectly during import | Mapping has verified evidence; avoid assigning to the wrong customer |
| **Set child key to NULL** | The relationship is optional and no valid parent can be determined | Business approves, column is nullable, application handles NULL |
| **Archive then delete child records** | Data is obsolete and deletion is permitted by policy | Approval process, archiving, audit trail, recoverability |
| **Quarantine anomalous data for manual handling** | Relationship is critical, but insufficient evidence exists to fix yet | Reporting, owner, deadline, and deployment-blocking mechanism if needed |
| **Multi-phase rollout** | Large table or writes cannot be stopped for long | Design prevents new violations and validates after backfill |

### 5.1. Controlled Update Example

Suppose an approved mapping table indicates that customer 999 is actually 20. Once business evidence and the corresponding record are confirmed, a data change can specifically update it:

~~~sql
-- Illustrated in a test environment; requires appropriate transaction, backup, and audit logging.
UPDATE customer_order
SET customer_id = 20
WHERE customer_id = 999;
~~~

The statement above is **not a universal cleanup rule**. In production, scope the updated row set, check record counts before/after, establish safe re-run conditions, and record the data source used for reconciliation.

### 5.2. Do Not "Fix" Data by Disabling Constraints

Some DBMSs allow temporarily disabling foreign key checks or adding constraints in an unvalidated state. This can be a controlled data-transition tool, but **is not a complete way to guarantee referential integrity**.

If the constraint remains unvalidated against historical data, the system can still contain orphan records after the deployment reports success. Reports must clearly distinguish:

- Whether the FK is declared and enabled.
- Whether the FK validates new data writes.
- Whether historical data has been fully validated.

Do not report "clean data" if only an unvalidated constraint has been added.

## 6. Using Preconditions to Block Migration When Orphan Data Exists

Liquibase supports <code>preConditions</code> on changesets. We can use <code>sqlCheck</code> to check the orphan record count before running <code>addForeignKeyConstraint</code>.

Complete YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-validate-and-add-order-customer-fk
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_order
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer_order
            columnName: customer_id
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_order o
              LEFT JOIN customer c
                ON c.id = o.customer_id
              WHERE o.customer_id IS NOT NULL
                AND c.id IS NULL
      changes:
        - addForeignKeyConstraint:
            baseTableName: customer_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_customer_order_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: customer_order
            constraintName: fk_customer_order_customer
~~~

Explanation:

1. <code>tableExists</code> confirms both tables exist in the target schema scope.
2. <code>columnExists</code> confirms the child column exists.
3. <code>sqlCheck</code> expects the result string <code>"0"</code>, meaning no orphan records exist at check time.
4. <code>onFail: HALT</code> instructs Liquibase to stop if the check fails.
5. <code>onError: HALT</code> instructs Liquibase to stop on evaluation errors, such as unreadable data or query errors.
6. Only then does the FK creation operation proceed.

**Important limitation:** the precondition above does not verify every prerequisite for an FK: it has not confirmed the parent table's unique/primary key, data type compatibility, or constraint creation privileges. Moreover, between when <code>sqlCheck</code> runs and when the DBMS applies the constraint, an application transaction may insert new violating data. Therefore, do not treat <code>sqlCheck</code> as a race-condition prevention mechanism.

For multi-schema systems, specify <code>schemaName</code> in preconditions and explicit schema names in the corresponding SQL, while setting matching <code>baseTableSchemaName</code>/<code>referencedTableSchemaName</code> in the change. Avoid situations where a precondition reads schema A while the change modifies schema B.

### 6.1. Why Choose HALT Instead of MARK_RAN?

<code>MARK_RAN</code> can record a changeset as processed without executing its change within supported scopes. In an FK migration, using `MARK_RAN` merely because orphan data still exists can make Liquibase history appear as though the constraint was deployed, while the actual database still lacks the FK.

If data must be fixed first, <code>HALT</code> is the safer choice: stop the pipeline, clean the data following the approved process, re-check, and then deploy. Do not manually edit <code>DATABASECHANGELOG</code> to bypass a precondition.

## 7. Choosing ON DELETE and ON UPDATE

A foreign key does not only validate inserts/updates on child records; it also determines what happens when the referenced key in the parent table is deleted or updated.

| Referential Action | General Meaning | Risks to Consider |
|---|---|---|
| <code>NO ACTION</code> | Disallows operations violating the constraint at the time the DBMS checks it | May differ from <code>RESTRICT</code> when the DBMS supports deferrable constraints |
| <code>RESTRICT</code> | Blocks parent update/delete while disallowed references still exist | Not all DBMSs use identical syntax |
| <code>CASCADE</code> | Deletes/updates related child records when the parent is deleted/updated | Can cause cascading deletion of critical data |
| <code>SET NULL</code> | Sets the child FK value to NULL | Appropriate only if the column and business rules allow NULL |
| <code>SET DEFAULT</code> | Assigns a default value to the FK column | The default value must still satisfy the FK; support depends on DBMS |

For example, if a customer is deleted while orders must be preserved for accounting requirements, <code>ON DELETE CASCADE</code> is usually a dangerous choice. You can use a delete-blocking behavior or implement soft delete at the business layer. Conversely, for a child table that is purely dependent detail of a parent table, `CASCADE` may be appropriate after evaluation.

Configuration example:

~~~yaml
changes:
  - addForeignKeyConstraint:
      baseTableName: customer_order
      baseColumnNames: customer_id
      referencedTableName: customer
      referencedColumnNames: id
      constraintName: fk_customer_order_customer
      onDelete: RESTRICT
~~~

This YAML snippet goes inside a <code>changeSet</code>. Verify that Liquibase and the target DBMS support the chosen value, especially when multiple environments use different database engines. If <code>onDelete</code>/<code>onUpdate</code> are omitted, know your DBMS's default behavior; do not assume every DBMS has the exact same default behavior.

### 7.1. Deferrable Does Not Mean Skipping Validation

Some DBMSs (such as PostgreSQL) support deferring constraint checks until the end of a transaction when properly configured. Liquibase has attributes such as <code>deferrable</code> and <code>initiallyDeferred</code>, though **not every DBMS supports them**.

Deferred checking can be useful for a transaction that updates multiple tables in an order that temporarily violates the relationship and then restores validity before commit. It **does not** permanently legitimize violating data and does not replace cleaning up legacy data.

## 8. Composite Foreign Keys and NULL Rules

In a multi-tenant system, referencing only <code>customer_id</code> may not suffice to guarantee that an order belongs to the right tenant. When the parent table has an appropriate unique key on the pair <code>(tenant_id, id)</code>, a composite FK can be created:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-tenant-aware-fk
      author: db-team
      changes:
        - addForeignKeyConstraint:
            baseTableName: customer_order
            baseColumnNames: tenant_id, customer_id
            referencedTableName: customer
            referencedColumnNames: tenant_id, id
            constraintName: fk_order_customer_same_tenant
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: customer_order
            constraintName: fk_order_customer_same_tenant
~~~

This is a change description; it assumes both tables have the corresponding columns and the parent table has an appropriate target key. **Column order is critical**: the first column of the child table matches the first column of the target key, and the second column matches the second.

In many DBMSs, a composite FK follows a default rule equivalent to <code>MATCH SIMPLE</code>: certain NULL values on the child side can exempt the row from full referential validation. Some DBMSs support <code>MATCH FULL</code> with different NULL rules, but you should not assume all Liquibase versions/DBMSs support them identically.

Therefore, if both <code>tenant_id</code> and <code>customer_id</code> must be populated, enforce NULL rules separately and build violating-data detection queries aligned with your DBMS's NULL semantics.

### 8.1. Checking Orphan Data for a Composite Key

Suppose both child columns are required to be NOT NULL. Verification query:

~~~sql
SELECT
    o.id,
    o.tenant_id,
    o.customer_id
FROM customer_order o
LEFT JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE c.id IS NULL;
~~~

If child columns allow NULL, separate the NULL rule into its own check; the query above may list rows with NULLs that the default FK would not consider a violation. Do not conflate "no parent" query results with constraint violation definitions without fully accounting for NULL semantics.

## 9. Validating Legacy Data and Phased Deployment Strategies

On large tables, validating all data when adding a constraint can consume significant resources or hold locks long enough to impact the application. DBMSs offer different strategies and levels of support.

### 9.1. Two Deployment Approaches

**Approach A — Clean data first, then add an immediately validated FK**

1. Inventory the count of violating records.
2. Remediate data errors per business workflow.
3. Prevent new violating data via application logic or controlled write pipelines.
4. Run preconditions and create the FK in an appropriate deployment window.
5. Verify the FK exists, is in a valid state, and the application operates normally.

This approach yields a simpler final state, though it may require scanning a very large table during constraint creation.

**Approach B — Enable protection for new data, then validate legacy data**

Some DBMSs support adding an FK without validating all historical data upfront, while still enforcing the constraint on new data operations. Afterward, the team cleans up legacy data and instructs the DBMS to validate the constraint.

Liquibase's <code>validate</code> option on <code>addForeignKeyConstraint</code> has **semantics and support levels dependent on DBMS/version**. Do not assume <code>validate: false</code> generates exact syntax equivalent to <code>NOT VALID</code> across all DBMSs or all integration tools.

### 9.2. PostgreSQL-Specific Example: NOT VALID and VALIDATE CONSTRAINT

PostgreSQL supports a phased workflow at the SQL level:

~~~sql
-- Phase 1: create the FK without checking all existing rows.
ALTER TABLE customer_order
ADD CONSTRAINT fk_customer_order_customer
FOREIGN KEY (customer_id)
REFERENCES customer (id)
NOT VALID;

-- Phase 2: after remediating violating data, validate existing rows.
ALTER TABLE customer_order
VALIDATE CONSTRAINT fk_customer_order_customer;
~~~

This is PostgreSQL syntax, **not portable SQL for MySQL, Oracle, or SQL Server**. With a <code>NOT VALID</code> FK in PostgreSQL, the new constraint is generally enforced for subsequent write operations while full validation of existing data is deferred. This workflow is useful for large tables, but you must measure the actual duration, locking, and cost of each phase.

If DBMS-specific operations must be included in Liquibase, use SQL changesets with DBMS conditions and explicit rollbacks. Distinguish clearly:

- "FK created but unvalidated" is an **intermediate state**, not completion of the data goal.
- "FK validated" is what proves data within the check scope has been verified by the DBMS at that point.
- If orphan records still remain, `VALIDATE` can fail and require a follow-up data remediation step.

Do not treat receiving a successful exit code in Phase 1 as proof that the entire migration is complete.

### 9.3. Avoiding Race Conditions Between Checking and Deployment

Suppose the orphan count query returns 0 at 10:00:00, but another application writes <code>customer_id=999</code> at 10:00:01 before the FK is created. The migration can still fail due to the newly introduced violating data.

Ways to reduce risk:

- Update write logic and APIs before deploying the FK, especially in import or sync jobs.
- Use transactions, locks, or DBMS mechanisms suited to table size and SLA; avoid recklessly locking large tables.
- Consider the <code>NOT VALID</code> followed by later validation strategy when supported by the DBMS.
- Run checks close to constraint application time, then re-verify the DBMS constraint state.
- Assign only one migration job responsible for deployment, avoiding multiple competing pipelines.

Preconditions are an important safeguard, but **they are not a cross-writer transactional synchronization mechanism**.

## 10. Foreign Keys and Indexes: Related but Not Identical

FKs and indexes serve different purposes:

- **FK:** guarantees valid referential relationships per DBMS rules.
- **Index:** helps the DBMS search, join, check, or update data more efficiently in certain scenarios.

The referenced key on the parent table typically needs to be backed by an appropriate PRIMARY KEY/UNIQUE constraint. Meanwhile, **an index on the child-side FK column is not always auto-generated** when adding a constraint. For example, PostgreSQL does not automatically create an index on the child column just because an FK exists; other DBMSs have varying requirements/behaviors for automatic index creation.

For queries finding orders by customer or parent delete/update operations, an index on <code>customer_order.customer_id</code> is often worth considering:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-index-order-customer
      author: db-team
      changes:
        - createIndex:
            tableName: customer_order
            indexName: idx_customer_order_customer_id
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropIndex:
            tableName: customer_order
            indexName: idx_customer_order_customer_id
~~~

Indexes carry storage and write overhead, so evaluate them using query plans, data volume, and operational requirements. In PostgreSQL, concurrent index creation (<code>CREATE INDEX CONCURRENTLY</code>) has special transaction rules; do not assume the <code>createIndex</code> change type automatically uses a non-blocking write-safe build method.

### 10.1. Ordering Index and FK Creation

On large tables, you may need to create supporting indexes first and then add the FK. However, the optimal order depends on the DBMS, constraint type, and system load. A sound plan checks:

- The parent already has a unique/PK key and valid index structure.
- Whether a separate index should be created for the child column.
- The cost of backfill and orphan scanning.
- Lock hold duration when creating the index/FK.
- Retry handling if the job is interrupted.

Do not create an index blindly out of habit; nor should you omit a child-side index when queries or parent operations risk severe slowdowns.

## 11. Preconditions to Check Constraint State

In real migrations, distinguish among three scenarios:

1. Table/column is not yet eligible — must `HALT` and fix the schema or data.
2. The exact required FK already exists — perhaps the release was already applied or a change happened outside Liquibase; reconcile history.
3. An FK already exists with the wrong columns, wrong <code>ON DELETE</code>, or wrong schema — do not treat it as valid merely because the name matches.

Liquibase includes preconditions such as <code>foreignKeyConstraintExists</code>, but **checking existence by name alone does not prove the FK definition matches requirements**.

Example illustrating a precondition checking that the FK does not yet exist:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - not:
      - foreignKeyConstraintExists:
          foreignKeyName: fk_customer_order_customer
          foreignKeyTableName: customer_order
~~~

This is a YAML snippet used inside a changeset, not a complete changelog. Attribute names and condition support should be validated with your running Liquibase version.

If the FK already exists due to manual intervention, instead of immediately using <code>MARK_RAN</code>, inspect the actual definition via the DBMS catalog, identify the change owner, and decide how to synchronize history according to governance procedures.

## 12. Impact on Spring Boot, CI/CD, and Multiple Environments

### 12.1. Spring Boot

A Spring Boot application can trigger Liquibase at startup if the corresponding configuration is enabled. Adding an FK can cause an application currently writing violating data to throw errors as soon as the constraint takes effect.

Therefore, prepare in sequence:

1. Audit all write paths to <code>customer_order</code>, including APIs, batch imports, background jobs, and external integrations.
2. Deploy compatible application code first to prevent writing new orphan records.
3. Clean legacy data or use a phased rollout mechanism supported by the DBMS.
4. Deploy the FK through a single controlled migration path.
5. Monitor constraint errors and application query results after deployment.

If CI/CD runs dedicated migrations, evaluate whether to disable Liquibase auto-run in production application instances to avoid duplicate execution mechanisms. The <code>DATABASECHANGELOGLOCK</code> lock table coordinates Liquibase processes, but it does not stop applications from writing business-violating data before the FK is applied.

### 12.2. Recommended CI/CD Pipeline

| Phase | Evidence to Collect |
|---|---|
| Preparation | Release ID, changelog artifact, DBMS/driver version, target schema |
| Assessment | Orphan count, NULLs, data types, unique/PK keys, parent/child row counts |
| Data Remediation | Business decision, reviewed scripts, before/after results, backup/audit |
| Validate | Liquibase validate, preconditions, and changeset status |
| Preview | Add FK SQL, rollback SQL, privileges, estimated lock duration |
| Test | Run on representative DBMS/version and dataset |
| Deploy | Single deployment job, with parameters and artifacts unchanged from the review step |
| Verify | FK has exact definition/validation state, zero orphans, application healthy |

Example checks with the Liquibase CLI (verify syntax per version):

~~~bash
liquibase --defaults-file=./liquibase-staging.properties validate
liquibase --defaults-file=./liquibase-staging.properties status --verbose
liquibase --defaults-file=./liquibase-staging.properties update-sql
~~~

<code>validate</code> checks the changelog within the tool's scope; <code>status</code> compares changesets against history; <code>update-sql</code> enables SQL review. **None of these three commands replaces checking violating data, privileges, locks, application impact, and post-deployment FK status.**

### 12.3. Different Environments Have Different Data

Zero orphan records in staging does not prove production is clean. Never rely solely on an empty test database to validate an FK migration. Evaluate representative data samples, violation statistics, and remediation plans in each environment.

When using parameterized schemas, inspect effective values and actual rendered SQL after substitution; never let a precondition read a table in the default schema while the FK is created in another schema.

## 13. Rollback, Recovery, and Failure Recovery

### 13.1. Dropping an FK Does Not Revert Data

Basic rollback:

~~~yaml
rollback:
  - dropForeignKeyConstraint:
      baseTableName: customer_order
      constraintName: fk_customer_order_customer
~~~

This is a rollback snippet inside a changeset. Dropping an FK typically only removes the constraint; it does not:

- Restore records deleted during cleanup.
- Restore `customer_id` values modified during backfill.
- Revert the application to an older version.
- Undo cascading actions that occurred while the FK was active.

Therefore, data remediation must have its own rollback/forward-fix plan and backup. Data changes that cannot be undone via simple inversion must be documented as a release risk.

### 13.2. When Adding an FK Fails

Recommended actions:

1. Preserve the error code, Liquibase logs, generated SQL, and transaction state.
2. Check whether the FK exists and how far it was validated; do not infer solely from the exit code.
3. Identify the root cause: orphans, incompatible types, privileges, missing parent key, wrong schema, or unsupported DBMS option.
4. Do not edit already-released changesets or delete the history table to "retry and push it through."
5. Fix the root cause, re-check data, and choose a retry or new changeset based on the actual database state.

On some DBMSs, DDL may commit independently or not roll back completely with the application transaction. Thus, after a failure, **inspect the actual state of the DBMS** rather than assuming the entire migration was rolled back.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Creating FK reports referential violation | Orders still have customer_id without a parent | Use anti-join/COUNT; remediate orphans via approved process |
| FK succeeds but NULL rows still exist | FK does not imply NOT NULL | Review business rules, backfill, and add NOT NULL when appropriate |
| Table/column not found error | Wrong schema, name, casing, or parameter | Check catalog, SQL preview, and physical names |
| FK cannot be created due to target key | Parent table lacks suitable PRIMARY KEY/UNIQUE | Design target key, resolve duplicates, create unique constraint |
| Type incompatibility error | Different type, width, signed/unsigned, or collation | Align types via a separate verified migration |
| Composite FK still allows rows with one NULL column | Composite FK NULL rules per DBMS | Add NOT NULL or choose an appropriate constraint design |
| Deleting customer fails | FK blocks deletion while orders exist | Adjust business workflow; do not blindly switch to CASCADE |
| Deleting parent cascades and loses many child rows | ON DELETE CASCADE chosen for wrong target | Review retention, backup, rollback, and deletion policies |
| Pipeline halts at precondition | Violating data or evaluation error | Distinguish onFail vs onError; inspect SQL count and privileges |
| FK validates on staging, fails in production | Data/volume discrepancy across environments | Assess each environment; do not infer from empty tests |
| New orphans appear after preview | Concurrent writer inserts data before DDL | Adjust write paths, appropriate locks/transactions, staged rollout |
| Adding FK slows down application | Missing child-side index, locks during DDL/validation | Inspect query plans, measure locks, consider index/phasing |
| Deployment reports success yet violating legacy data remains | Constraint did not validate historical data | Check DBMS validation status; schedule VALIDATE |
| Rollback drops FK but data does not recover | Rollback only drops the constraint | Maintain backup/restore or forward-fix for data cleanup |

## 15. Verified Hands-On Exercises

### Exercise A — From a Table Without an FK to a Valid Schema

On a learning database, perform:

1. Create the two tables <code>customer</code> and <code>customer_order</code> as in Section 2.
2. Insert customers with IDs 10, 20 and orders referencing 10, 20, 999.
3. Run the orphan query from Section 4; confirm ID 999 is found.
4. Try the changeset with <code>sqlCheck</code> and <code>onFail: HALT</code>; confirm the migration stops.
5. Choose an evidence-based fix for 999 in the test data, then re-run the orphan count query.
6. Once the count is 0, run the FK creation changeset and inspect constraint metadata.
7. Attempt to `INSERT` an order with a nonexistent `customer_id`; the DBMS must reject it if the FK is enabled and enforced.
8. Attempt to `INSERT` with `customer_id` NULL; observe the difference between FK and NOT NULL.
9. Review the rollback SQL, execute rollback on the test database, and confirm only the constraint is removed.

It is neither necessary nor advisable to manipulate <code>DATABASECHANGELOG</code> directly to reproduce cases; use a fresh test database or follow proper reset/rollback procedures.

### Exercise B — Testing ON DELETE Behavior

Suppose a customer has three orders. Predict the result of deleting the customer under each option beforehand:

| FK action | Prediction to Verify |
|---|---|
| No action declared | DBMS may block deletion by default; verify per engine |
| <code>RESTRICT</code> | Deletion is blocked while referencing orders remain |
| <code>CASCADE</code> | Dependent orders may be deleted along with the parent |
| <code>SET NULL</code> | `customer_id` on orders may become NULL if the column allows it |

Test each option **in an isolated database** with reproducible data. Do not use `DELETE` to practice on real systems.

### Exercise C — Composite Key tenant_id and customer_id

Design the customer table with unique key <code>(tenant_id, id)</code>, and the order table with both <code>tenant_id</code> and <code>customer_id</code>. Do the following:

- Create an order belonging to tenant A whose customer belongs to tenant B.
- Demonstrate that an FK referencing only <code>customer_id</code> fails to catch the tenant semantic error.
- Write a composite FK with the right column order and a query to detect mismatched relationships.
- Check NULL cases and decide whether NOT NULL is required.

The goal is to understand that **the design of the referenced key determines constraint strength**; a valid FK does not automatically protect every business domain rule.

## 16. Pre-Production FK Checklist

- [ ] Parent and child tables match the exact target database/schema, physical names, and data types.
- [ ] Parent key is an appropriate PRIMARY KEY/UNIQUE with no blocking duplicates.
- [ ] Child column NULL rules align with business requirements.
- [ ] Orphan count has been checked on the exact target environment with recorded evidence.
- [ ] Violating data is classified and business owners have approved remediation.
- [ ] No fake parent records created or child records deleted merely to make the FK pass.
- [ ] Application write paths, batch imports, and external integrations no longer produce new orphans.
- [ ] Child-side indexes and FK creation/validation costs have been evaluated.
- [ ] <code>onDelete</code>, <code>onUpdate</code>, deferrable options, and DBMS behavior are clearly understood.
- [ ] Preconditions use `HALT` when mandatory assumptions fail; no arbitrary `MARK_RAN`.
- [ ] If adding an FK in an unvalidated state, the validation step and timing are clearly scheduled.
- [ ] Changelog has been validated, status checked, SQL previewed, and tested with representative data.
- [ ] Constraint rollback plan, data backup, and forward-fix path are ready.
- [ ] Parameters and artifacts remain unchanged between preview and update.
- [ ] Post-deployment, FK definition, validation status, data, and application errors are verified.

## 17. Key Takeaways

A foreign key is a database-enforced referential integrity mechanism; Liquibase helps declare and manage FK deployment history via verifiable changesets. What determines migration quality is not only the <code>addForeignKeyConstraint</code> syntax, but **existing data state, target key correctness, NULL rules, ON DELETE/ON UPDATE behavior, validation capability, and rollback planning**.

A reliable workflow is: **design relationships → inventory orphans/NULLs → remediate data with evidence → block new errors → preconditions and SQL review → create FK → verify constraint status → monitor application**. This workflow makes Liquibase schema migrations repeatable, traceable, and safer to deploy across environments, including when integrated with Spring Boot or CI/CD.
