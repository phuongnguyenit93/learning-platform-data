# Creating, Modifying, and Dropping Primary Keys

## 1. Objectives and Role in Migration Management

A **primary key** (abbreviated **PK**) uniquely identifies each row in a table. It is a foundational constraint in relational database design: a table can have multiple UNIQUE constraints, but only **one PRIMARY KEY constraint**, consisting of one or more columns. Columns participating in a primary key cannot contain NULL values, and the combination of key values must be unique.

This lesson belongs to the **Constraints and Indexes** chapter in the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The objective of the module is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. Within that scope, this lesson focuses on how to **create a primary key when creating a table, add a primary key to an existing table, change the primary key column set, and drop a primary key** using Liquibase.

After completing this lesson, you should be able to:

1. Understand how a PRIMARY KEY constraint differs from UNIQUE, NOT NULL, and a regular index.
2. Choose a single-column or composite primary key suitable for the data model.
3. Write Liquibase YAML changesets using **createTable**, **addPrimaryKey**, and **dropPrimaryKey**.
4. Inspect existing data before adding or changing a PK: NULLs, duplicate keys, FK relationships, and application dependencies.
5. Design a PK change migration sequence in a safe order, with a rollback or recovery plan.
6. Account for differences across PostgreSQL, MySQL, SQL Server, and Oracle, as well as impacts on indexes, table locks, and performance.
7. Verify migrations on dev/test before deploying to production via Spring Boot or CI/CD.

**Guiding principle:** declaring a primary key change is an operation that modifies the table's data contract, not merely changing a configuration line. If the PK is already referenced by foreign keys or used by the application as an identifier, a compatibility and data transition plan is required.

## 2. What Does a Primary Key Actually Guarantee?

A PRIMARY KEY constraint comprises two logical properties:

- **Uniqueness:** no two rows can have the same PK value. For a composite PK, the combination of all columns must be unique; individual columns do not necessarily have to be unique.
- **Non-NULL:** every column belonging to the PK must have a value in every row.

For example, the `customers` table has the primary key `customer_id`:

| customer_id | customer_name |
|---|---|
| 101 | Minh |
| 102 | Lan |
| 103 | Nam |

The value `customer_id = 102` cannot appear in another row, and `customer_id` cannot be NULL.

For example, the composite primary key of the `order_items` table is **(order_id, line_no)**:

| order_id | line_no | product_code |
|---|---|---|
| 5001 | 1 | P001 |
| 5001 | 2 | P002 |
| 5002 | 1 | P005 |

`order_id` can repeat, and `line_no` can also repeat, but the pair `(order_id, line_no)` must be unique. The pair `(5001, 2)` cannot appear twice.

### 2.1. How PRIMARY KEY Differs from UNIQUE, NOT NULL, and INDEX

| Component | Primary Role | Can It Replace a PK? |
|---|---|---|
| PRIMARY KEY | Identifies rows, guarantees uniqueness and non-NULL | Is itself the table's primary key constraint |
| UNIQUE | Prevents duplicate values or combinations | Not automatically a PK; NULL handling policies vary by DBMS |
| NOT NULL | Prohibits NULL values in a column | Does not guarantee uniqueness |
| INDEX | Speeds up access and may support constraints | A regular index does not automatically establish PRIMARY KEY semantics |
| FOREIGN KEY | Enforces referential integrity between tables | Depends on the referenced key, not the child table's PK |

In many DBMSs, creating a PRIMARY KEY simultaneously creates or uses a unique index structure to enforce the constraint. **Do not assume “PK = a regular index”.** Metadata, foreign key eligibility rules, and drop-PK behavior are parts of the constraint itself, while the specific index implementation depends on the database engine.

### 2.2. Natural Keys and Surrogate Keys

A **natural key** carries business meaning, such as a country code or a long-term stable identifier. A **surrogate key** is a technical identifier such as a `BIGINT` generated from a sequence/identity or a `UUID`.

| Option | Advantages | Risks/Considerations |
|---|---|---|
| BIGINT/identity | Compact size, typically efficient indexing, easy to reference | Requires an ID generation strategy; distributed generation and synchronization can be complex |
| UUID | Can be generated in a distributed manner, less reliance on a central allocator | Larger index size; UUID type and distribution characteristics affect performance |
| Business code | Easy to understand, avoids certain ID mappings | Business data may change; values may be long or rule-dependent |
| Composite key | Naturally expresses multi-part relationships | Wider referencing FKs; queries and APIs can become more complex |

Do not change a PK design solely to optimize a single query. You must consider foreign keys, identifier stability, index storage footprint, and the application contract.

## 3. How Does Liquibase Manage Primary Keys?

Liquibase expresses schema changes using a **changelog** containing multiple **changesets**. Each changeset is identified by **id**, **author**, and changelog path (or a configured logical file path). The tool reconciles changes against the **DATABASECHANGELOG** history table and uses checksums to detect modifications to the contents of already-applied changesets.

Key change types covered in this lesson:

| Change type / attribute | Purpose | When to use |
|---|---|---|
| createTable with column.constraints.primaryKey | Creates a table and declares the PK directly in the column definition | New tables |
| addPrimaryKey | Adds a PK to an existing table | Data and structure already meet prerequisites |
| dropPrimaryKey | Removes an existing PK from a table | Changing key models, handling dependencies in a controlled manner |
| addNotNullConstraint | Adds NOT NULL when preparing columns outside the PK | Normalizing data before changing keys |
| addUniqueConstraint / createIndex | Prepares or protects uniqueness per design | Not automatically equivalent to creating a PK |
| addForeignKeyConstraint / dropForeignKeyConstraint | Manages referential relationships | When changing a PK affects FKs |

**Primary key names** should follow a consistent naming convention, such as `pk_customers`, `pk_orders`, `pk_order_items`. Explicit constraint names make inspecting metadata, troubleshooting errors, and writing rollbacks much easier than relying on DBMS auto-generated names.

The following examples use **Liquibase YAML changelogs** and prefer PostgreSQL to illustrate verification SQL. DBMS names, schemas, and versions are illustrative only; verify that your actual Liquibase version and database engine support the change types before using them in production.

## 4. Creating a Primary Key at Table Creation Time

### 4.1. createTable with a Single-Column PK

A new table should generally declare its PK directly inside the `createTable` changeset so there is never a phase where the table lacks an identifier.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customers
      author: platform-team
      changes:
        - createTable:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customers
                    nullable: false
              - column:
                  name: customer_name
                  type: VARCHAR(150)
                  constraints:
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
      rollback:
        - dropTable:
            schemaName: app
            tableName: customers
~~~

**Example prerequisites:** the `app` schema already exists, the table name is not yet in use, the migration account has `CREATE TABLE` privileges, and the data types are supported by the DBMS.

Explanation:

- **primaryKey: true** declares the `customer_id` column as part of the PRIMARY KEY.
- **primaryKeyName** names the constraint. Different DBMSs have different naming/length rules.
- **nullable: false** states the intent explicitly; a PK itself already requires non-NULL.
- **rollback dropTable** is only appropriate when dropping the newly created table and its data is genuinely permitted. Once the application has data, rolling back with `dropTable` can destroy data and is not a safe default.

**A PK does not auto-generate IDs.** Declaring `primaryKey: true` on `BIGINT` does not make the column auto-incrementing. If you need identity/sequence/auto-increment behavior, you must configure it separately according to what the DBMS and Liquibase support, and then test the value-generation mechanism.

### 4.2. Creating a Composite Primary Key at Table Creation Time

When each line item is identified by `order_id` and `line_no`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-order-items
      author: platform-team
      changes:
        - createTable:
            schemaName: app
            tableName: order_items
            columns:
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_order_items
                    nullable: false
              - column:
                  name: line_no
                  type: INT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_order_items
                    nullable: false
              - column:
                  name: product_code
                  type: VARCHAR(50)
                  constraints:
                    nullable: false
              - column:
                  name: quantity
                  type: INT
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: order_items
~~~

Both columns are marked **primaryKey: true** to form a composite PK; setting the same **primaryKeyName** indicates that this is a single logical constraint. Inspect the SQL generated by Liquibase for your exact DBMS and Liquibase version. If the tool or DBMS does not handle it as expected, you can structure the change as `createTable` followed by `addPrimaryKey` with **columnNames: order_id,line_no**.

**A composite key does not enforce other business invariants.** For example, ensuring `quantity` is greater than 0 is not enforced by a PRIMARY KEY; that requires a CHECK constraint and separate business validation.

## 5. Adding a PRIMARY KEY to an Existing Table

Legacy tables may lack a PK due to historical design choices or data imported without constraints. Adding a PK requires a sequence of steps:

1. Identify the target column(s) for the key.
2. Check for NULL values.
3. Check for duplicates across the entire key.
4. Check whether the table already has another PK and check any referencing FKs.
5. Estimate index impact, lock duration, and write traffic.
6. Run the `addPrimaryKey` changeset in a representative test environment.
7. Deploy to production only with a recovery plan and post-deployment verification.

### 5.1. Checking for NULLs

For the `app.orders` table with column `order_id`, PostgreSQL query:

~~~sql
SELECT COUNT(*) AS null_key_rows
FROM app.orders
WHERE order_id IS NULL;
~~~

To add a PK, this value must be **0**. If NULL values exist, clean up or backfill identifiers before adding the constraint.

### 5.2. Checking for Duplicate Keys

~~~sql
SELECT order_id, COUNT(*) AS occurrences
FROM app.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

This query lists duplicated keys. On large tables, `GROUP BY` can consume significant I/O and memory; evaluate execution time, data statistics, and existing indexes. If you only need a single count for a precondition:

~~~sql
SELECT COUNT(*)
FROM (
    SELECT order_id
    FROM app.orders
    GROUP BY order_id
    HAVING COUNT(*) > 1
) AS duplicated_keys;
~~~

To add a PK, the result must be **0**.

### 5.3. Writing an addPrimaryKey Changeset with Data Checks

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-orders-primary-key
      author: platform-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - not:
            - primaryKeyExists:
                schemaName: app
                tableName: orders
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders
              WHERE order_id IS NULL
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                  SELECT order_id
                  FROM app.orders
                  GROUP BY order_id
                  HAVING COUNT(*) > 1
              ) AS duplicated_keys
      changes:
        - addPrimaryKey:
            schemaName: app
            tableName: orders
            columnNames: order_id
            constraintName: pk_orders
      rollback:
        - dropPrimaryKey:
            schemaName: app
            tableName: orders
            constraintName: pk_orders
~~~

**Key points to understand:**

- **primaryKeyExists** confirms the table does not already have a PK; if one exists, the `HALT` policy requires investigation rather than automatically dropping or replacing the old PK.
- The two **sqlCheck** conditions verify there are no NULLs and no duplicates.
- **addPrimaryKey** adds the constraint with an explicit name.
- **rollback dropPrimaryKey** can remove the constraint if truly necessary, though it does not automatically undo all effects on relationships and the application.

The example assumes PostgreSQL with the `app.orders` table, columns/parameters as described, and an account with DDL privileges. Liquibase generates SQL appropriate for the supported DBMS; verify the `update-sql` output and test in practice.

**Important note:** a precondition returning 0 does not provide absolute protection against another transaction inserting duplicate/NULL rows between the check time and the moment the DBMS enforces the constraint. The final rule is still enforced by the DBMS when `addPrimaryKey` executes. For systems under continuous writes, you need a deployment strategy to control concurrent writes or account for the possibility of command failure.

### 5.4. When Should NOT NULL Be Added Separately?

Some DBMSs or PK creation operations automatically enforce NOT NULL on the key column(s). However, if data conversion is complex or you need a controlled nullable state transition before creating the PK, you can use **addNotNullConstraint** in a separate changeset.

Do not blindly apply NOT NULL before cleaning up legacy data. Adding NOT NULL, creating the PK, and deploying application code together must be tested in the right sequence to avoid older application instances still creating rows without identifiers.

## 6. Adding a Composite Primary Key to an Existing Table

Suppose `app.order_items` has two columns `order_id` and `line_no` without a PK yet. The checks must evaluate the **key pair**, not each column individually.

### 6.1. Checking for NULL in Any Component

~~~sql
SELECT COUNT(*) AS null_component_rows
FROM app.order_items
WHERE order_id IS NULL
   OR line_no IS NULL;
~~~

Even a single column of a composite PK being NULL is invalid.

### 6.2. Checking for Duplicate Combinations

~~~sql
SELECT order_id, line_no, COUNT(*) AS occurrences
FROM app.order_items
GROUP BY order_id, line_no
HAVING COUNT(*) > 1;
~~~

Sometimes `order_id` repeating many times is valid business behavior; what must be eliminated is only **duplicate pairs**.

### 6.3. addPrimaryKey for Multiple Columns

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-add-order-items-pk
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: order_items
        - not:
            - primaryKeyExists:
                schemaName: app
                tableName: order_items
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.order_items
              WHERE order_id IS NULL OR line_no IS NULL
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                  SELECT order_id, line_no
                  FROM app.order_items
                  GROUP BY order_id, line_no
                  HAVING COUNT(*) > 1
              ) AS duplicated_pairs
      changes:
        - addPrimaryKey:
            schemaName: app
            tableName: order_items
            columnNames: order_id,line_no
            constraintName: pk_order_items
      rollback:
        - dropPrimaryKey:
            schemaName: app
            tableName: order_items
            constraintName: pk_order_items
~~~

The column order **order_id,line_no** is part of composite PK design: while the uniqueness of `(A,B)` and `(B,A)` is logically equivalent, column order affects how the index is built and query efficiency. Choose the order based on actual queries and referential relationships, not simply the column order in the table definition.

## 7. Dropping a Primary Key with dropPrimaryKey

Sometimes a PK must be removed due to changing the identification model. Liquibase provides the **dropPrimaryKey** change type:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-drop-legacy-primary-key
      author: platform-team
      preConditions:
        - onFail: HALT
        - primaryKeyExists:
            schemaName: app
            tableName: legacy_codes
      changes:
        - dropPrimaryKey:
            schemaName: app
            tableName: legacy_codes
            constraintName: pk_legacy_codes
      rollback:
        - addPrimaryKey:
            schemaName: app
            tableName: legacy_codes
            columnNames: legacy_code
            constraintName: pk_legacy_codes
~~~

This is a **standalone example** for the `app.legacy_codes` table, assuming the table has PK `pk_legacy_codes` on `legacy_code` and no foreign keys or dependent objects blocking deletion. When practicing on a specific DBMS, confirm that the `constraintName` attribute is supported as expected.

**Do not treat dropPrimaryKey as a harmless cleanup step.** Removing a PK can:

- Remove unique identification guarantees if no other UNIQUE constraint exists.
- Affect referencing FKs.
- Alter or drop the index used to enforce the PK, depending on the DBMS.
- Impact query plans, joins, ORMs, and ID-based `UPDATE`/`DELETE` behavior.
- Leave the table without a primary key if a replacement key is not created within a safe workflow.

The rollback in this example **can only re-add the old PK if the data remains non-NULL/non-duplicate and dependencies do not conflict**. If the application has already allowed new rows that violate those conditions, the rollback can fail.

### 7.1. What If the PK Is Referenced by Foreign Keys?

An FK typically references a PK or a unique key permitted by the DBMS. If an FK depends on the PK being dropped, many DBMSs will reject `DROP CONSTRAINT` unless the referential relationship is handled first.

On PostgreSQL, **do not automatically add CASCADE** just to "make it run", because `CASCADE` can drop dependent constraints beyond your intended scope. The proper approach is to list all FKs, sequence the FK changes/migrations, and verify the entire dependency path.

A real-world primary key change design often requires **dropForeignKeyConstraint**, **addForeignKeyConstraint**, and possibly backfilling FK columns in child tables. This is a data transition and application contract problem, not merely changing one table's PK.

## 8. What Types of Primary Key Changes Exist?

The phrase "changing a primary key" can mean several different things. Do not apply a one-size-fits-all approach:

| Requirement | Example | Approach |
|---|---|---|
| Rename constraint, keep key columns | pk_old → pk_orders | Use the constraint rename operation supported by the DBMS, or a reviewed migration; avoid unnecessary drop/add |
| Change key column data type | INT → BIGINT | Check FKs of the same type, lock level, and type conversion capability; the logical PK may stay the same |
| Switch from single key to composite key | id → (order_id, line_no) | Prepare data, FKs, indexes, and application code; swap constraints in order |
| Switch from natural key to surrogate | customer_code → customer_id | Add ID, backfill, migrate FKs, update relationships, and create the new PK in phases |
| Change column order in a composite PK | (a,b) → (b,a) | Inspect query plans and indexes; evaluate whether changing the PK is needed or adding a secondary index suffices |
| Move key across schemas/databases | orders.id to a new identifier in another system | Cross-service data migration and synchronization problem, not a single changeset |

**Liquibase does not have a universal "modifyPrimaryKey" operation that guarantees safe changes for every PK type.** Changing the PK column set usually requires organizing preparation steps, dropping the old constraint, and creating the new constraint while handling related FKs and data. If you only need to optimize a query, adding a secondary index is sometimes more sensible than changing the PK.

## 9. Example Strategy for Switching from a Single PK to a Composite PK

Suppose `app.order_items` currently uses PK **order_item_id**, but new business requirements call for **(order_id, line_no)**. Do not immediately drop the old PK and add the new PK in production.

### 9.1. Verify Assumptions

First, verify:

1. Every row has non-NULL `order_id` and `line_no`.
2. The `(order_id, line_no)` pair has no duplicates in the current data.
3. All code reading/writing `order_item_id` has been identified.
4. Child tables using `order_item_id` as an FK have been listed.
5. There is a plan to migrate references or maintain the legacy identifier during the compatibility phase.
6. New data written during deployment still obeys the new key's constraints.

### 9.2. Expand Phase

Do not break the old PK immediately. First:

- Add the `line_no` column if it does not already exist, initially following a strategy compatible with legacy data.
- Backfill missing values from verified source data.
- Add `NOT NULL` once all rows are valid.
- Add **UNIQUE(order_id, line_no)** to protect the new key invariant during the parallel phase.
- Release application versions capable of reading/writing both the old identifier and the new key, if required by the architecture.

A unique constraint does not turn that pair into a PK, but it verifies uniqueness before changing the primary constraint. Ensure the DBMS's NULL handling meets requirements; without `NOT NULL`, `UNIQUE` alone may not prevent every case that must be prevented.

### 9.3. Migrate Phase

Update all referencing tables and application code. If `shipment_items` has an FK pointing to `order_items(order_item_id)`, you cannot simply change the PK on `order_items` and ignore `shipment_items`. You may need to add `order_id`/`line_no` to the child table, backfill from the old relationship, verify completeness, and add the new FK.

Test all read/write flows, running both old and new application versions concurrently if production uses rolling deployments. Only proceed to the final step when nothing still depends on the old PK.

### 9.4. Contract Phase

After verification:

1. Confirm old FKs have been migrated or removed according to plan.
2. Confirm data is non-NULL and free of duplicates on the new key.
3. Execute `dropPrimaryKey` for the old constraint.
4. Execute `addPrimaryKey` for `(order_id,line_no)`.
5. Recreate/verify new FKs and supporting indexes.
6. Verify performance, ORM mappings, APIs, and integrated systems.
7. Only drop the `order_item_id` column if you are certain it is no longer used and have a data plan.

The final drop/add can be grouped into a transactional changeset on DBMSs that support transactional DDL, **but never assume every DBMS guarantees atomic DDL in the same way**. On PostgreSQL, many DDL statements can run inside a transaction, though table locks and dependencies can still block or fail. On MySQL, different implicit commit / DDL behaviors require separate evaluation.

### 9.5. Minimal Contract Step Example

Use for illustration only when **all dependencies have been resolved**, the table contains valid data, and the PK switch has been rehearsed:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 006-switch-order-items-primary-key
      author: platform-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - primaryKeyExists:
            schemaName: app
            tableName: order_items
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.order_items
              WHERE order_id IS NULL OR line_no IS NULL
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                  SELECT order_id, line_no
                  FROM app.order_items
                  GROUP BY order_id, line_no
                  HAVING COUNT(*) > 1
              ) AS duplicated_pairs
      changes:
        - dropPrimaryKey:
            schemaName: app
            tableName: order_items
            constraintName: pk_order_items_id
        - addPrimaryKey:
            schemaName: app
            tableName: order_items
            columnNames: order_id,line_no
            constraintName: pk_order_items
      rollback:
        - dropPrimaryKey:
            schemaName: app
            tableName: order_items
            constraintName: pk_order_items
        - addPrimaryKey:
            schemaName: app
            tableName: order_items
            columnNames: order_item_id
            constraintName: pk_order_items_id
~~~

The `primaryKeyExists` precondition here only checks whether **a** PK exists; it does not fully verify that the existing PK is specifically `pk_order_items_id`. For a production workflow, verify the current PK name and column set via DBMS metadata or a separate preflight check before dropping. The rollback only reflects swapping the constraint and does not restore FKs, application code, or data converted outside this changeset.

## 10. Inspecting Primary Keys and Foreign Keys with PostgreSQL SQL

### 10.1. Listing a Table's PK

~~~sql
SELECT
    c.conname AS constraint_name,
    pg_get_constraintdef(c.oid) AS constraint_definition
FROM pg_constraint AS c
JOIN pg_class AS t ON t.oid = c.conrelid
JOIN pg_namespace AS n ON n.oid = t.relnamespace
WHERE n.nspname = 'app'
  AND t.relname = 'order_items'
  AND c.contype = 'p';
~~~

The result shows the constraint name and the defined PK columns. If no rows are returned, the table currently has no PK according to the queried metadata. This SQL query is PostgreSQL-specific.

### 10.2. Finding FKs Referencing a Table

~~~sql
SELECT
    c.conname AS foreign_key_name,
    c.conrelid::regclass AS referencing_table,
    pg_get_constraintdef(c.oid) AS foreign_key_definition
FROM pg_constraint AS c
WHERE c.contype = 'f'
  AND c.confrelid = 'app.order_items'::regclass
ORDER BY c.conrelid, c.conname;
~~~

This is an example of a **read-only** query to inspect dependencies. In a multi-schema system, ensure appropriate metadata permissions and also check other dependencies such as views, triggers, jobs, or ORMs. The absence of direct FKs does not guarantee that no application still uses the old key column.

### 10.3. Checking the Current PK from Liquibase

Liquibase provides the **primaryKeyExists** precondition, usually used with `tableName` and `schemaName`; depending on the version and DBMS, a PK name may also be specified. However, for complex PK-change migrations, supplement it with a dedicated read-only metadata query to confirm the **exact constraint and exact column set** rather than merely concluding "the table has a PK."

Preconditions can incur metadata snapshot overhead; test their performance on an actual database and distinguish between *check failed* and *evaluation error*.

## 11. PK and INDEX: Internal Mechanisms by DBMS

Creating a PRIMARY KEY usually impacts index structures:

- **PostgreSQL:** a PK is enforced using a unique B-tree index. Adding a PK may require scanning the table, building the index, and acquiring an appropriate lock; when dropping the constraint, the index tied to the constraint may also be removed.
- **MySQL/InnoDB:** the PK is directly tied to the clustered index structure and how rows are physically organized. Changing the PK on a large table can be very expensive, potentially requiring a table rebuild or data copy depending on the version and DDL algorithm.
- **SQL Server:** a PRIMARY KEY can use either a clustered or nonclustered index depending on configuration; do not assume every PK is clustered.
- **Oracle:** a PK can be enforced by a created or reused index according to the corresponding policy and syntax.

These descriptions outline general behavior; locking conditions, runtime, and online DDL capabilities depend on the DBMS version, table size, number of indexes/FKs, workload, and specific parameters. Liquibase does not make a DDL operation "online" or lock-free just because it is declared in YAML.

### 11.1. Questions to Ask for Large Tables

1. How many rows does the table have, what is its total size, and what is the current write rate?
2. Is there already an eligible index or unique constraint to back the new PK?
3. Does the DBMS offer a way to build the index with reduced disruption?
4. Will changing the PK rebuild the clustered index or the entire table?
5. How many FKs, triggers, or applications depend on the key?
6. Are there sufficient free disk space, I/O capacity, and deployment time?
7. Can the DDL be rolled back in a transaction, or is a restore plan required?
8. Is a maintenance window, lock timeout limit, or multi-phase deployment strategy needed?

In PostgreSQL, some low-disruption strategies build a unique index first and then attach it to a PK using specific SQL and conditions; **CREATE INDEX CONCURRENTLY** cannot be treated like standard transactional DDL. Do not use this optimization technique without testing it on your exact PostgreSQL and Liquibase versions. For other database engines, consult their specific online DDL documentation.

## 12. Preconditions to Guard Before and After Key Changes

**Preconditions** express mandatory assumptions; failed checks or evaluation errors should be handled explicitly.

Example before adding a PK:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      schemaName: app
      tableName: orders
  - not:
      - primaryKeyExists:
          schemaName: app
          tableName: orders
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*) FROM app.orders WHERE order_id IS NULL
~~~

However, preconditions **do not replace** DBMS constraint enforcement and are not a barrier against concurrent changes outside Liquibase. For example, a process outside Liquibase can still modify the table. Always verify actual results after `update`.

When a precondition detects that the table already has another PK or duplicate data, the safe choice is **HALT** and investigate. Do not use **MARK_RAN** to record the changeset as executed if the new PK does not actually exist; doing so causes the `DATABASECHANGELOG` history to diverge from the real schema.

## 13. Pay Attention to Checksums and Change History

Each Liquibase changeset is recorded in **DATABASECHANGELOG** after being applied. Teams should not edit the contents of an `addPrimaryKey` or `dropPrimaryKey` changeset that has already run in an environment and reuse the same `id`/`author` to perform a different change.

For example: changeset `003-add-orders-primary-key` was already deployed for `order_id` on dev, and later you want to change it to `(order_id,store_id)`. Do not edit `columnNames` inside the historical changeset itself; the checksum may mismatch, and more importantly, dev already has a different schema state than databases that have not run it yet.

A better approach is:

1. Keep the historical changeset intact.
2. Write new changesets to prepare columns and data.
3. Write new migrations to handle related FKs/indexes.
4. Write a changeset to swap the PK in a verified sequence.
5. Test on a database with real history, not just a completely empty database.

**runOnChange** is more suited for replaceable definitions such as views/functions, not as a default tool for refreshing constraint-breaking DDL. **runAlways** should certainly never be used to repeatedly add/drop a PK on every update.

Manually deleting or editing `DATABASECHANGELOG` to "make Liquibase re-run" can cause duplicate constraint errors, missing constraints, or unexpected destructive operations. If schema drift is observed, investigate the root cause and choose a controlled reconciliation migration.

## 14. Rollback: What Can Be Restored and What Cannot?

Writing a rollback for a PK change is not as simple as reversing the order of add/drop.

| Forward Change | Structural Rollback That Can Be Described | Conditions/Risks |
|---|---|---|
| Create table with PK | dropTable | Drops table and data; usually unsafe after the table is in use |
| addPrimaryKey | dropPrimaryKey | May affect FKs and indexes; application may expect PK to exist |
| dropPrimaryKey | addPrimaryKey with old columns | Data must still be unique and non-NULL; FKs/app must be compatible |
| Switch PK A to B | Drop PK B then add PK A | Does not handle FKs, data, and application code; may be infeasible |
| Change key column type | Change type back to old | May overflow/lose data or be incompatible with foreign keys |

**Structural rollback** is different from **data recovery**. If, while the old PK was removed, the application wrote rows with duplicate or NULL identifiers, re-adding the old PK can fail. If the old key column has already been dropped, a constraint-only rollback cannot restore the column's values.

For production, you need a **recovery plan** including a valid backup point, DBMS restore capability, and a forward-fix strategy. Certain PK-change migrations should be treated as data-irreversible forward steps past a specific deployment milestone.

### 14.1. A Good Rollback Should Clearly State

- The schema/data state that the rollback accepts.
- What data could be lost or require a restore.
- Which FKs and indexes must be restored.
- Which application version can run after the rollback.
- The "point of no return" if new data becomes incompatible.
- How to verify before and after rollback.

If a safe automated rollback cannot be created, state why clearly in the release documentation and prepare a restore/forward-fix plan instead of writing a dangerous drop command just to fill in the rollback field.

## 15. Integration with Java, Spring Boot, and ORMs

In the Java ecosystem, entity classes typically use identifier fields, such as JPA **@Id** or **@EmbeddedId/@IdClass** for composite keys. Changing a primary key in the database may require updating mappings and repository logic:

- Changing `BIGINT` to `UUID` affects the ID data type in Java as well as requests/responses.
- Switching from a single PK to a composite PK affects `equals`/`hashCode`, API URLs, caching, and referencing keys.
- Some update/delete logic may use the old ID directly; changing the PK before the application adapts causes errors.
- Foreign keys on other tables and lazy-loading behavior may need updating.
- Migrations must precede or accompany application deployments in a compatible order.

If Spring Boot runs Liquibase automatically and multiple replicas start simultaneously, the `DATABASECHANGELOGLOCK` mechanism coordinates update runs, but it does not replace a release plan. For high-risk PK changes, running Liquibase through a **dedicated CI/CD job** generally provides better control and observability, depending on organizational architecture.

**Avoid having two conflicting automated schema management sources.** For instance, do not let an ORM's auto-DDL mechanism modify tables differently while Liquibase is the primary schema management source. Standardize the schema migration workflow for production environments.

## 16. CI/CD Workflow for PK Changes

A verified deployment workflow can follow these steps:

1. **Design:** decide on the new key, data types, column order, business key impact, FKs, and ORM impact.
2. **Data preflight:** check NULLs, duplicates, FKs, and current PK metadata.
3. **Changelog review:** changeset `id`/`author`, generated SQL, rollback, and DBMS-specific notes.
4. **Validate:** use Liquibase to validate changelog structure.
5. **Preview:** generate SQL with `update-sql` and inspect the corresponding `ALTER TABLE`, `CREATE INDEX`, and `DROP CONSTRAINT` statements.
6. **Dev/test:** run on a database with data and history resembling production, not only an empty database.
7. **Operational assessment:** measure runtime, lock impact, disk/I/O, transaction log growth, and rollback feasibility.
8. **Pre-production verification:** correct JDBC URL, schema, migration user, permissions, backup, and approval gate.
9. **Deploy:** run via a single job with clear ownership; monitor logs and DBMS errors.
10. **Post-verification:** confirm actual constraints, row counts, FK integrity, read/write functionality, and the `DATABASECHANGELOG` table.

Example commands:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

After inspection and deployment approval:

~~~bash
liquibase --defaults-file=liquibase.properties update
~~~

Do not place passwords in changelogs, committed SQL scripts, or logs. Connection targets and secrets for dev/test/production must be managed separately. You can keep the same changelog while supplying environment parameters through controlled runtime configuration.

## 17. Post-Migration Verification with SQL

After running Liquibase, verify the actual PK metadata rather than relying solely on the exit code.

### 17.1. Inspecting Constraints in PostgreSQL

~~~sql
SELECT
    c.conname,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint AS c
JOIN pg_class AS t ON t.oid = c.conrelid
JOIN pg_namespace AS n ON n.oid = t.relnamespace
WHERE n.nspname = 'app'
  AND t.relname = 'orders'
  AND c.contype = 'p';
~~~

The result must show the expected constraint name and column set. If no rows are returned, the table has no PK according to the queried metadata, or you are connected to the wrong schema/database.

### 17.2. Checking Data and Relationships

Once the PK is enforced, the DBMS guarantees uniqueness and non-NULL for the PK columns on accepted writes. Still, run relevant business checks: did the total row count change unexpectedly, are FKs valid, and do application queries still use the key column properly?

Example with PK `order_id`:

~~~sql
SELECT COUNT(*) AS total_rows
FROM app.orders;
~~~

And test a read query using an exact ID from the test dataset. If a prior backfill/deduplication migration ran, compare before/after row counts against the approved plan. Do not treat `addPrimaryKey` succeeding as proof that a prior data-cleanup step caused no data loss.

### 17.3. Checking Liquibase History

Depending on the metadata schema and how the DBMS handles table identifiers, inspect the row in `DATABASECHANGELOG` matching the changeset `id`/`author`:

~~~sql
SELECT id, author, filename, exectype, dateexecuted, md5sum
FROM databasechangelog
WHERE id = '003-add-orders-primary-key'
  AND author = 'platform-team';
~~~

This example follows PostgreSQL, where unquoted default table names are typically stored/matched case-insensitively. If Liquibase places its history table in another schema, query that exact schema. Never edit the history table directly to mask a missing PK error.

## 18. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| addPrimaryKey reports duplicate data | Identifier values are not yet unique | Check duplicates and process data with approval |
| addPrimaryKey reports NULLs not allowed | Rows contain NULL in one or more PK columns | Perform valid backfill and re-check before applying constraint |
| Table already has a PRIMARY KEY | Wrong table selected or PK replacement not planned | Check metadata; do not reflexively drop the old PK |
| dropPrimaryKey is rejected | FKs or other dependencies use the PK | List FKs, plan relationship migration, avoid arbitrary CASCADE |
| Liquibase reports checksum mismatch | Edited a previously deployed PK changeset | Restore historical changeset; create a new changeset for subsequent changes |
| Rollback of old addPrimaryKey fails | New data is no longer unique/non-NULL or FKs are not restored | Evaluate restore or forward-fix options |
| Changing PK takes too long | Large table, index/table rebuild, write locks | Benchmark on representative test data; evaluate online DDL and maintenance window |
| Adding PK succeeds but application fails | ORM/API/FKs still reference the old key | Use expand–migrate–contract and test compatible versions |
| Index unexpectedly disappears after dropping PK | Index tied to constraint was removed by DBMS | Inspect index metadata and plan recreating needed indexes |
| PK targets wrong schema | Incorrect defaultSchemaName/schemaName or JDBC URL | Verify target DB, current schema, SQL preview, and metadata |
| Composite key uses wrong column order | Incorrect columnNames order or mismatched index expectations | Verify PK definition and query performance |
| Two-step migration leaves table without PK too long | Drop/add split across uncontrolled phases | Organize a short, verified transition, transactional when DBMS supports it |

Errors cannot always be fixed by dropping constraints, editing metadata, or using `MARK_RAN`. Distinguish between issues in **schema**, **data**, **dependencies**, **permissions**, **DBMS version**, and **Liquibase history**.

## 19. Hands-On Exercise: From a Table Without a PK to a Composite PK

**Context:** a `lab.order_items` table contains imported data with `order_id`, `line_no`, `product_code`, and `quantity`, but has no primary key yet.

**Goal:** set the composite PK `(order_id,line_no)`, verify no data loss, and test rollback in a learning environment.

Steps:

1. Create a dedicated **lab** database/schema; do not use production.
2. Insert valid sample data and intentionally add a few rows missing `order_id` or with duplicate key pairs to observe errors.
3. Run the two NULL and duplicate check queries from Section 6; record the results.
4. Clean up the violating test data so the queries return 0. Do not apply automated deletion to real data.
5. Write an `addPrimaryKey` changeset with `HALT` preconditions and the name `pk_order_items`.
6. Run `validate`, `status`, and `update-sql` on the `lab` database; verify `columnNames`.
7. Run `update` and inspect PostgreSQL PK metadata.
8. Attempt to `INSERT` a duplicate key pair or a NULL value; the DBMS must reject it.
9. Test rollback on a `lab` copy only when no dependent FKs exist; verify the exact constraint is removed.
10. Re-add the PK when data is valid; then intentionally introduce a violating record to observe the PK-addition command fail.

**Expected outcome:** learners demonstrate the uniqueness and `NOT NULL` properties of a composite key, understand why existing data must be normalized beforehand, and do not confuse a "successful" Liquibase run with production data rollback capability.

## 20. Reasoning Scenarios

### Scenario A — Table Has One Million Rows, Many Missing Keys

The team wants to add a PK immediately with one changeset. The check query shows 15,000 rows have `order_id` as NULL.

**Analysis:** do not use `MARK_RAN` or add the PK expecting the DBMS to handle it automatically. Define an ID allocation rule, perform non-duplicating backfill, measure update cost, and retest on a representative dataset. Add the PK only once the data invariant is met.

### Scenario B — Wanting to Change the Primary Key to Optimize One Query

The application has PK `customers.customer_id` but frequently searches by `email`. Someone proposes changing the PK to `email`.

**Analysis:** usually you should evaluate `UNIQUE(email)` and an appropriate index first rather than changing the PK. Emails can change, may have case-normalization issues, and `customer_id` is already used by many components. Changing the PK can break FKs and application contracts just to optimize a single query.

### Scenario C — PostgreSQL Rejects Dropping PK Because of an FK

The `payments.order_id` table references `orders(order_id)`, and a changeset tries to drop the PK on `orders`.

**Analysis:** evaluate the referential relationship and design the new FK first. Do not blindly add `CASCADE` without knowing which constraints will be dropped. Use a multi-phase migration or migrate FKs according to plan.

### Scenario D — Rollback After the Application Has Written New Keys

The `order_items` PK was switched from `order_item_id` to `(order_id,line_no)`. The new application continues creating data using the new identifier and stops populating `order_item_id`.

**Analysis:** a simple rollback by dropping the new PK and re-adding the old PK may fail because `order_item_id` is NULL or duplicated. Determine the point of no return, prepare old ID backfill or use a forward-fix/restore approach, and coordinate application versions.

## 21. Pre-Production Checklist

- [ ] I have a clear reason for choosing a single-column or composite PK, not just for a single query.
- [ ] All PK columns are non-NULL and key combinations have no duplicates in real data.
- [ ] I have checked existing PKs, constraint names, and dependent FKs.
- [ ] The names and column order in `columnNames` are intentional.
- [ ] I know which index the DBMS will create/use, the table lock impact, and estimated runtime based on measurements.
- [ ] The changelog has stable `id`/`author` values, without modifying already-deployed changesets.
- [ ] Preconditions use `HALT` for unmet or indeterminate states.
- [ ] I have tested the migration on data with sufficiently representative history and scale.
- [ ] I have reviewed the SQL generated by Liquibase and verified the target database/schema.
- [ ] All FKs, ORM mappings, and APIs depending on the old ID have a transition plan.
- [ ] I understand what rollback will do to data, FKs, and indexes; a restore/forward-fix plan is ready if needed.
- [ ] Valid backup, deployment window, migration permissions, and clear job ownership are in place.
- [ ] After `update`, PK metadata, data, and `DATABASECHANGELOG` are verified.
- [ ] `runAlways`/`runOnChange` or manual history edits are not used to force re-running PK DDL.

## 22. Conclusion

Creating, modifying, and dropping primary keys with Liquibase requires coordinating **data constraints**, **identifier design**, **indexes**, **foreign keys**, **migration history**, and **database operations**. For new tables, declaring the PK directly inside `createTable` is usually the clearest choice. For tables with existing data, `addPrimaryKey` should only run after checking NULLs, duplicate keys, and dependencies. When a PK change is required, the **expand–migrate–contract** strategy helps minimize breaking the application or referential integrity. `dropPrimaryKey` must always be evaluated for its impact on FKs and indexes.

Within the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the `createTable`, `addPrimaryKey`, and `dropPrimaryKey` change types must be paired with **appropriate preconditions**, **historically immutable changelogs and checksums**, **clearly bounded rollbacks**, and a **dev/test verification and production approval workflow** via Spring Boot or CI/CD. A PK migration is considered reliable not merely when it executes, but when it protects data identity, preserves application compatibility, and has a prepared incident recovery path.
