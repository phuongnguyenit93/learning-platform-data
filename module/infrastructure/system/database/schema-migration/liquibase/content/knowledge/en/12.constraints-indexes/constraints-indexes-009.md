# Naming Constraints and Indexes to Support Deployment and Rollback

In the **Constraints and Indexes** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, naming conventions for **constraints** and **indexes** are an integral part of migration design, not merely SQL formatting rules. When a changeset adds a primary key, foreign key, unique constraint, or index, the object name is referenced in deployment history, drop statements, preconditions, error logs, monitoring tools, and schema-drift resolution.

Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and `DATABASECHANGELOG`. Consistent naming makes migrations verifiable, easy to roll back, and reliable to deploy across development, staging, and production—whether executed via Spring Boot or CI/CD. Conversely, letting the DBMS auto-generate random names can make rollback statements or remediation steps hard to reuse across environments.

**Objective:** choose names that are stable, readable, within DBMS limits, collision-resistant, and precise enough for Liquibase change types to operate on the exact same object across multiple deployments.

## 1. Distinguishing Constraints and Indexes

These concepts frequently appear together yet are not identical:

| Object | Primary Role | Intentional Naming Example |
|---|---|---|
| Primary key (PK) | Uniquely identifies records, forbids NULL on key columns | `pk_customer_account` |
| Foreign key (FK) | Enforces referential relationships to target table/key | `fk_purchase_order_customer_account` |
| Unique constraint (UQ) | Prevents duplicate values across a column set | `uq_customer_account_email` |
| Check constraint (CK) | Enforces row-level data conditions, if supported by DBMS | `ck_purchase_order_total_nonnegative` |
| Default constraint | Supplies a default value; may be a named object on some DBMSs | `df_purchase_order_status` |
| Index (IX) | Access structure supporting queries, sorting, or joins | `ix_customer_account_status_created_at` |

PKs and UNIQUE constraints may be backed by internal indexes in the DBMS; FKs also commonly require matching indexes to avoid expensive scans or lock contention. However:

- **A unique constraint is not always equivalent to a unique index** in metadata APIs, management syntax, filter predicates, or DBMS representation.
- **An index is not a foreign key**: adding an index on `customer_id` does not check that `customer_id` references a valid customer.
- **An object name does not prove its definition**: `ix_customer_account_email` might exist without actually indexing the `email` column.

Naming conventions should reflect **object type and purpose**, rather than using one generic prefix for everything.

## 2. Why Names Matter to Liquibase

A changeset can create a foreign key with an explicit name:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-add-order-customer-fk"
      author: "team-db"
      changes:
        - addForeignKeyConstraint:
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableName: customer_account
            referencedColumnNames: id
            constraintName: fk_purchase_order_customer_account
~~~

Later, to drop the constraint, you must reference the exact object created:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-drop-order-customer-fk"
      author: "team-db"
      changes:
        - dropForeignKeyConstraint:
            baseTableName: purchase_order
            constraintName: fk_purchase_order_customer_account
~~~

If the DBMS auto-generates names, each environment can end up with a different generated name, especially if schemas were initialized across different script versions. A drop command relying on a guessed name can fail or target the wrong object.

Predictable names also help:

1. Reading FK/UNIQUE/PK violation errors in application logs.
2. Writing preconditions using deterministic names.
3. Auditing metadata across staging and production.
4. Writing explicit rollbacks that can be reviewed before execution.
5. Resolving collisions caused by creating duplicate indexes or constraints.
6. Keeping consistency between changelogs, application code, and operational runbooks.

Distinguish **database object names** from **changeset identity**. Liquibase identifies a changeset by the triple `ID`, `AUTHOR`, and `FILENAME`; constraint/index names belong to the change body. Changing an index name inside an already-executed changeset alters its checksum, though it does not change the changeset's identity key.

## 3. Recommended Naming Conventions

A simple, practical convention:

~~~text
pk_<table>
fk_<child-table>_<parent-table>            or fk_<child-table>_<fk-column>
uq_<table>_<column-list-or-business-key>
ck_<table>_<business-rule>
df_<table>_<column>                        if the DBMS uses named default constraints
ix_<table>_<column-list-or-purpose>
~~~

Examples:

~~~text
pk_customer_account
pk_purchase_order

fk_purchase_order_customer_account
fk_order_item_purchase_order

uq_customer_account_email
uq_inventory_item_sku_warehouse

ck_purchase_order_total_nonnegative

ix_customer_account_status_created_at
ix_purchase_order_customer_id
ix_purchase_order_unpaid_created_at
~~~

These prefixes are **project conventions**, not mandatory Liquibase syntax. Some organizations use `idx_` instead of `ix_`, `uk_` instead of `uq_`, or include schema codes. What matters most is picking one convention, applying it consistently, and documenting its meaning.

### Name by Relationship or by Column?

For FKs, `fk_purchase_order_customer_account` clearly shows child and parent tables. However, if `purchase_order` has two FKs pointing to `customer_account`—one for `buyer_id` and one for `approver_id`—the two constraint names collide. In such cases, describe the role or column:

~~~text
fk_purchase_order_buyer
fk_purchase_order_approver
~~~

Or:

~~~text
fk_purchase_order_buyer_id_customer_account
fk_purchase_order_approver_id_customer_account
~~~

A concise yet distinct name beats a wordy, repetitive name that remains ambiguous.

### Indexes by Columns or by Purpose?

For multi-column indexes, order is meaningful:

~~~text
ix_purchase_order_customer_id_created_at
ix_purchase_order_created_at_customer_id
~~~

These are **two distinct structures** optimized differently by the DBMS. Never treat them as equivalent. For partial indexes, functional indexes, or indexes tailored to a specific query pattern, a purpose-based name can be clearer—for example `ix_purchase_order_open_recent`—paired with documentation defining the expression and `WHERE` predicate.

## 4. Criteria for Sustainable Names

A good name should meet these criteria:

- **Stable:** never embed deployment timestamps, environment names, build numbers, or operator names.
- **Searchable:** starts with a prefix denoting object type plus relevant table/column context.
- **Distinguishable:** never creates colliding names within the DBMS naming scope.
- **Appropriately short:** stays within identifier length limits so the DBMS never truncates it.
- **Environment-independent:** the same artifact uses consistent logical names across dev, staging, and production.
- **Readable:** avoids special characters, spaces, emojis, and unnecessary quoted identifiers.
- **Secret-free:** never includes real customer IDs, tokens, passwords, or personal data in object names.
- **Organizationally consistent:** standardizes on lowercase `snake_case` or an equivalent convention.

Do not embed environment names in constraints when the same migration runs across independent databases. For example, `fk_purchase_order_customer_account_prod` is unnecessary when the database/schema itself represents the environment. If multiple tenants share one schema, you may need a naming strategy aligned with your tenant architecture and actual namespace scope.

## 5. DBMS Limits: Length, Casing, and Naming Scope

Naming rules must respect the target DBMS. Common issues include:

| Issue | Risk |
|---|---|
| Length limits | Name gets rejected, truncated, or loses its distinguishing suffix |
| Case sensitivity | Uppercase, lowercase, or quoted names may be resolved differently |
| Uniqueness scope | Index/constraint names may have to be unique per schema, table, or database depending on DBMS and object type |
| SQL keywords | Colliding with reserved keywords forces quoting or causes syntax errors |
| DBMS-generated names | Names can vary across environments or object creation paths |
| Unicode/byte rules | Limits may be measured in bytes rather than character counts |

For example, PostgreSQL typically caps identifiers at **63 bytes** under default configurations. MySQL has various identifier limits measured in characters, while Oracle has different limits across release generations and compatibility levels. Never design a convention around one fixed limit assuming all DBMSs match.

To reduce the risk of overly long names:

1. Drop filler words such as `the` or `table`.
2. Use agreed abbreviations for very long table names.
3. Keep distinguishing tokens intact if space permits.
4. If hash shortening is necessary, use a **deterministic** hashing scheme from the logical name and document the rule clearly.
5. Inspect the actual stored name in the target DBMS after running migrations.

Example shortening:

~~~text
fk_purchase_order_customer_account_approver_id
→ fk_purchase_order_approver
~~~

Avoid having two different long names truncated by the DBMS to the exact same prefix string. Beyond length limits, inspect existing constraint/index names to avoid collisions within the DBMS's namespace.

## 6. Naming Primary Keys When Creating Tables

In YAML changelogs, name the PK via `primaryKeyName` inside column constraints:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer-account"
      author: "team-db"
      comment: "Create table and name primary key"
      changes:
        - createTable:
            schemaName: app
            tableName: customer_account
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customer_account
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: customer_account
~~~

**Important note:** a `dropTable` rollback is only safe for illustration on newly created tables containing no data that must be retained. Once a table accumulates real data, dropping the table destroys data and may fail due to FK dependencies. For production, evaluate restore or forward-fix approaches.

If adding a PK to an existing table, use `addPrimaryKey` and specify `constraintName`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-add-legacy-customer-pk"
      author: "team-db"
      changes:
        - addPrimaryKey:
            schemaName: app
            tableName: legacy_customer
            columnNames: id
            constraintName: pk_legacy_customer
      rollback:
        - dropPrimaryKey:
            schemaName: app
            tableName: legacy_customer
            constraintName: pk_legacy_customer
~~~

These two changesets illustrate **two separate scenarios**: creating a table with a PK, or adding a PK to an existing table. Never apply both to the same table in a way that attempts to create a primary key twice.

Before `addPrimaryKey`, verify the key column data has no NULLs and no duplicates; having a clean name never substitutes for valid data prerequisites.

## 7. Naming Unique Constraints and Distinguishing Unique Indexes

Example requiring each email to appear only once in `customer_account`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-unique-customer-email"
      author: "team-db"
      changes:
        - addUniqueConstraint:
            schemaName: app
            tableName: customer_account
            columnNames: email
            constraintName: uq_customer_account_email
      rollback:
        - dropUniqueConstraint:
            schemaName: app
            tableName: customer_account
            constraintName: uq_customer_account_email
~~~

A unique constraint is a data rule. In many DBMSs, it is implemented via an underlying index, yet managing it via **dropUniqueConstraint** differs from **dropIndex**; never swap the two change types carelessly.

If `email` can be NULL, how `UNIQUE` handles multiple NULLs depends on the DBMS and specific features/settings. If business rules require uniqueness on normalized emails (lowercased, trimmed), a constraint on the raw `email` column may not suffice. You may need data normalization rules or a DBMS-specific expression index, named to accurately reflect its goal.

Before adding the constraint, check for duplicate data:

~~~sql
SELECT email, COUNT(*) AS occurrences
FROM app.customer_account
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
~~~

This query illustrates finding duplicates; if email normalization is a business requirement, apply the exact same normalization during the check step. Never resolve an `addUniqueConstraint` error by deleting duplicate data without business approval.

## 8. Naming Foreign Keys Clearly by Relationship and Role

Suppose `purchase_order` has `customer_id` referencing `customer_account.id`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-004-add-order-customer-fk"
      author: "team-db"
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableSchemaName: app
            referencedTableName: customer_account
            referencedColumnNames: id
            constraintName: fk_purchase_order_customer_account
      rollback:
        - dropForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: purchase_order
            constraintName: fk_purchase_order_customer_account
~~~

In this change type:

- **baseTableName** is the table containing the foreign key column—the child table.
- **baseColumnNames** is the child table's FK column(s).
- **referencedTableName** is the referenced parent table.
- **referencedColumnNames** is the referenced target column(s).
- **constraintName** names the constraint so Liquibase can manage and drop it.

Never use an overly generic FK name like `fk_customer` if the database has multiple FKs involving `customer`. When a table has both `buyer_id` and `approver_id` pointing to `customer_account`, name each key according to its role.

Before applying an FK, inspect existing data. If `purchase_order.customer_id` holds a value absent from `customer_account.id`, adding the FK will fail even if the FK name is valid and metadata has no conflicts. Naming also does not substitute for deciding `ON DELETE` and `ON UPDATE`; choose referential actions matching business rules and DBMS support.

## 9. Naming Indexes by Column Order and Query Purpose

An index serving queries by status and creation timestamp:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-005-index-customer-status-created"
      author: "team-db"
      changes:
        - createIndex:
            schemaName: app
            tableName: customer_account
            indexName: ix_customer_account_status_created_at
            columns:
              - column:
                  name: status
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            schemaName: app
            tableName: customer_account
            indexName: ix_customer_account_status_created_at
~~~

This example assumes `created_at` already exists. If not, place this changeset after the column-creation migration and verify it in the changelog.

Column order inside an index is part of physical design: an index on `(status, created_at)` does not automatically replace `(created_at, status)` in all queries. Names should reflect column order so readers understand the intent accurately.

For functional indexes, partial indexes, covering indexes, or workload-specific indexes, a purpose-oriented name can be helpful, such as `ix_purchase_order_open_recent`. In that case, changelog comments or design docs must document the exact definition: expressions, filter predicates, sort directions, or `INCLUDE` columns.

Do not create an index solely because an FK or frequently filtered column exists. Evaluate data, actual queries, `EXPLAIN`/plans, selectivity, and write/maintenance overhead. Functionally redundant indexes waste storage and slow down `INSERT`/`UPDATE`/`DELETE`.

## 10. Other Constraints: CHECK and DEFAULT

Clear names also help business check constraints:

~~~text
ck_purchase_order_total_nonnegative
ck_customer_account_status_allowed
~~~

Conceptual SQL example on a DBMS supporting CHECK:

~~~sql
ALTER TABLE app.purchase_order
ADD CONSTRAINT ck_purchase_order_total_nonnegative
CHECK (total_amount >= 0);
~~~

Liquibase's structured CHECK change types and features can depend on version/edition; some teams use controlled SQL to create CHECK constraints. When custom SQL is required, use a changeset with a `dbms` condition and explicit rollback, such as `DROP CONSTRAINT` using exact DBMS syntax.

Some DBMSs—notably SQL Server—represent `DEFAULT` as a named constraint. There, explicit naming is a major advantage if a migration later needs to drop the default. However, do not assume every DBMS creates default constraints in the same model. Check catalog metadata and version docs before mandating a `df_` prefix across all engines.

Never name a CHECK constraint after an overly verbose SQL sentence. For instance, `ck_purchase_order_total_nonnegative` is far easier to read than `ck_purchase_order_total_amount_greater_than_or_equal_to_zero`, and avoids hitting length limits.

## 11. A Complete Migration Sequence and Rollback Order

Suppose `customer_account` and `purchase_order` already exist with suitable columns. A change sequence might be:

~~~text
01. Create/verify primary key on the referenced table
02. Clean data and add unique constraint
03. Create query-supporting indexes
04. Verify referential data, then add foreign key
~~~

When rolling back these changesets, the logical order usually needs to be reversed:

~~~text
04. Drop foreign key first
03. Drop index created by changeset
02. Drop unique constraint
01. Drop primary key only after confirming zero dependencies remain
~~~

Reason: DBMSs typically forbid dropping a key referenced by another FK. When altering key structures, dependencies must be resolved in proper order first.

Good names enable accurate rollbacks, **but do not resolve dependencies automatically**. For instance, `dropForeignKeyConstraint` needs the exact FK name; if rolling back a `createTable` migration on a table that already holds real data, `dropTable` remains unsafe regardless of how clean the FK/PK names are.

For changesets containing multiple changes, explicit rollbacks must reverse operations in a safe order and be tested on the target DBMS. Never assume every structural change has automatic rollback or full transactional DDL. If using SQL to build an index concurrently on PostgreSQL, transaction behavior and rollback must be handled separately.

## 12. Preconditions Verifying Object Names Before Creation

Liquibase supports preconditions such as `primaryKeyExists`, `foreignKeyConstraintExists`, `uniqueConstraintExists`, and `indexExists`. Use them to detect mismatches before executing changes.

Example creating an index when the table exists and no index with that name exists yet:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-006-index-order-customer-id"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: purchase_order
            - columnExists:
                schemaName: app
                tableName: purchase_order
                columnName: customer_id
            - not:
                - indexExists:
                    schemaName: app
                    tableName: purchase_order
                    indexName: ix_purchase_order_customer_id
      changes:
        - createIndex:
            schemaName: app
            tableName: purchase_order
            indexName: ix_purchase_order_customer_id
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropIndex:
            schemaName: app
            tableName: purchase_order
            indexName: ix_purchase_order_customer_id
~~~

This precondition checks **existence by name only**. It does not confirm that an existing index with that name has the right columns or definition. If an index already exists, `onFail: HALT` forces operators to investigate discrepancies instead of skipping blindly.

Using `onFail: MARK_RAN` causes Liquibase to record `EXECTYPE=MARK_RAN` without running `createIndex`. Use it only with proof that the existing index is **genuinely equivalent** to what the changeset intends to create. Never use `MARK_RAN` to bypass an uninvestigated name collision.

With `primaryKeyExists` and `foreignKeyConstraintExists`, depending on the change type and DBMS, attributes like `primaryKeyName`, `foreignKeyName`, `foreignKeyTableName`, and `schemaName` must be specified accurately. Beyond names, verify key definitions and data via metadata or custom SQL when risk is high.

## 13. Renaming Already-Deployed Constraints or Indexes

Renaming an index/constraint **is not the same as renaming a changeset**. Once recorded in `DATABASECHANGELOG`, never edit the `id`, `author`, or body of an old changeset to change `ix_customer_status` to `ix_customer_account_status`.

The proper process is a **new changeset**, for example:

1. Verify the old object exists in the expected schema/table.
2. Check whether the DBMS supports direct renaming or requires drop/recreate.
3. Assess lock impact, data volume, and transaction behavior.
4. Create a new changeset describing the rename, with a matching rollback.
5. Confirm applications/jobs do not reference the old name in DDL or metadata checks.

Some DBMSs offer SQL to rename indexes or constraints, though syntax and support vary. When using engine-specific SQL:

~~~sql
-- PostgreSQL illustration; do not use verbatim on other DBMSs.
ALTER INDEX app.ix_customer_status
RENAME TO ix_customer_account_status;
~~~

In this example, ensure the target object is an independent index eligible for renaming under that syntax. For constraint-backing indexes, renaming the index can behave differently from renaming the constraint itself. Inspect catalog metadata beforehand.

If forced to drop and recreate an index, never treat that as a pure rename. It can trigger large table scans, hold locks, or incur major resource costs. For unique constraints and FKs, dropping and recreating also opens a window without enforcement, risking invalid writes if the application remains active.

**Rename rollbacks** must use exact before/after names and existence checks. Never edit names directly inside `DATABASECHANGELOG`: that table tracks changeset identity, not a manually editable catalog of index/constraint names.

## 14. Behavior When Renaming Tables or Columns

Suppose table `customer` is renamed to `customer_account`. Original constraints were named `pk_customer` and `uq_customer_email`.

The DBMS may preserve original constraint names, update internal dependencies automatically, or apply engine-specific renaming rules. Never assume all PKs, FKs, and indexes automatically rename themselves to match new conventions.

There are two valid options:

- **Keep the legacy technical name** if it does not hinder deployment, operations, or compliance. Names can reflect history; renaming is not mandatory solely because a table was renamed.
- **Create dedicated rename changesets** after evaluating dependencies and DBMS syntax. When doing so, distinguish constraint names from backing index names.

Do not introduce risky migrations merely for "prettier" names. Naming exists to support **operations, verification, and rollback**, not to force every object name to mirror current table names at all times.

When renaming column `email` to `primary_email`, `uq_customer_account_email` may remain logically clear. Consider renaming only if the old name genuinely causes confusion or violates standards, and thoroughly evaluate impacts on SQL/scripts outside Liquibase.

## 15. Querying Metadata to Reconcile Names

The examples below target **PostgreSQL** using read-only queries. They are not portable SQL across every DBMS.

### Listing Constraints

~~~sql
SELECT
    tc.table_schema,
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type
FROM information_schema.table_constraints AS tc
WHERE tc.table_schema = 'app'
  AND tc.table_name IN ('customer_account', 'purchase_order')
ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name;
~~~

### Inspecting Indexes and Definitions

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'app'
  AND tablename IN ('customer_account', 'purchase_order')
ORDER BY tablename, indexname;
~~~

### Checking a Foreign Key by Name

~~~sql
SELECT
    con.conname AS constraint_name,
    con.conrelid::regclass AS table_name,
    con.confrelid::regclass AS referenced_table,
    pg_get_constraintdef(con.oid) AS definition
FROM pg_constraint AS con
WHERE con.contype = 'f'
  AND con.conname = 'fk_purchase_order_customer_account';
~~~

From these results, verify **name, source table, referenced table, columns, and definition**. Seeing `constraint_name` alone is insufficient to prove the relationship matches intent.

On MySQL, SQL Server, or Oracle, query the catalogs or `information_schema`/metadata views supported by that DBMS. Migration account privileges can affect metadata visibility; if an object does not appear, distinguish between the object genuinely not existing and lacking query permissions.

## 16. Controlling Names Across Schemas, Tenants, and Environments

A changelog deployed across multiple environments typically uses the same logical object names:

~~~text
development: app_dev.ix_customer_account_status_created_at
staging:     app_stage.ix_customer_account_status_created_at
production:  app.ix_customer_account_status_created_at
~~~

Each database/schema acts as an independent scope per the actual architecture. Index names remain consistent, while `schemaName` or JDBC URL is supplied through Liquibase/Spring Boot/CI/CD configuration.

Example using a changelog parameter for schema:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-007-index-status-by-environment"
      author: "team-db"
      changes:
        - createIndex:
            schemaName: "${appSchema}"
            tableName: customer_account
            indexName: ix_customer_account_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            schemaName: "${appSchema}"
            tableName: customer_account
            indexName: ix_customer_account_status
~~~

In both `update` and `rollback`, pass the **exact same `appSchema` value** used when that environment was deployed. Passing a different `appSchema` during rollback causes Liquibase to look in the wrong schema. Record non-sensitive parameter values in release logs.

Choosing different schemas does not alter changeset identification rules; each target database maintains its own `DATABASECHANGELOG`. Never arbitrarily modify `id`, `author`, or constraint names in one environment just to "distinguish" production.

In shared-schema multi-tenant models, index or constraint names may need tenant scoping if separate physical objects are created per tenant. However, if tenant is simply a data column in a shared table, you normally do not create new constraints/indexes per tenant; business rules and partitioning/indexing strategies must be designed accordingly.

## 17. Impact on Applications, ORMs, and Operations

Not every constraint name appears in Java code, yet names can still create dependencies:

- Hibernate/JPA can generate DDL from annotations; prevent auto-DDL from competing with Liquibase in production.
- Some applications map errors by `constraintName`, e.g., translating `uq_customer_account_email` violations into "Email is already in use."
- Native SQL, stored procedures, or DBA maintenance jobs may reference constraint/index names explicitly.
- APM/log alerts may watch for specific index or constraint names.
- Schema diff/migration tools may report drift if object names diverge despite similar definitions.
- Performance reports may reference index names from `EXPLAIN` or system catalogs.

Example JPA unique constraint declaration:

~~~java
@Entity
@Table(
    name = "customer_account",
    schema = "app",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_customer_account_email",
        columnNames = {"email"}
    )
)
public class CustomerAccount {
    @Id
    private Long id;

    @Column(nullable = false)
    private String email;
}
~~~

This annotation illustrates name alignment in the mapping layer; the authoritative schema source for production must still be clearly assigned. When Liquibase owns migrations, ensure Hibernate does not unexpectedly create a differently named unique constraint.

When renaming constraints, check how drivers and frameworks surface errors. Some DBMSs include the constraint name in error messages, while others return error codes or inconsistent messages. Avoid building business logic solely around message strings that can change between versions.

## 18. Indexes on Large Tables and Low-Disruption Deployments

Clean index names simplify removal/recovery, **but do not determine** whether building an index holds long table locks. On large databases, evaluate:

1. Row count and data size.
2. Write rate and lock duration.
3. DBMS online/concurrent index creation support.
4. Temporary disk space and replication lag.
5. Timeouts and transaction limits.
6. How to abort or resume if an index build fails partway.

Some DBMSs support online/concurrent index builds with specialized syntax. For example, PostgreSQL offers `CREATE INDEX CONCURRENTLY`, which imposes specific transaction constraints; merely naming an index `ix_` does not automatically make it safe.

When using engine-specific SQL instead of Liquibase's generic `createIndex`, author an explicit changeset with the matching `dbms` filter, handle `runInTransaction` deliberately, and inspect partially built index states per DBMS. Rollbacks must also use compatible syntax and verify the index exists and is valid before dropping.

Never claim index rollbacks are risk-free: `dropIndex` can cause sudden query performance degradation, especially once the application relies on the new query plan.

## 19. Rollback and Recovery After Mid-Deployment Failures

A release failure scenario:

1. `addUniqueConstraint` succeeds.
2. `createIndex` fails due to insufficient disk space.
3. `addForeignKeyConstraint` has not run yet.

Depending on the DBMS and DDL transaction behavior, the database may have persisted partial changes. Inspect `DATABASECHANGELOG` and actual schema state to know what was applied, rather than relying solely on the pipeline exit code.

When operations live in separate changesets:

- They have independent history checkpoints.
- You can clearly identify which changesets recorded `EXECTYPE=EXECUTED` or other states.
- It is easier to forward-fix with a new changeset after resolving the root cause.
- Rollbacks can be scoped precisely, while still evaluating dependencies.

If multiple operations live in a single changeset and DDL is not transactionally atomic, recovery becomes more complex. In that case, inventory actual objects using their **standardized names** before retrying or forward-fixing.

Never edit `DATABASECHANGELOG` directly to make the system "look applied." Never use `clear-checksums` or `MARK_RAN` as a default response to errors; verify exact object definitions and redesign migrations if needed.

## 20. Verified CI/CD Workflow

A sound release workflow will:

1. Read the changelog and verify PK/FK/UQ/IX names follow conventions.
2. Run `validate` to check syntax and validity within Liquibase's capabilities.
3. Run `status --verbose` to see which changesets are pending on the target database.
4. Generate `update-sql` and review **object names**, schemas, tables/columns, data actions, and locks.
5. Run metadata queries to compare existing objects before applying changes.
6. Confirm data meets prerequisites before adding PK/UQ/FK constraints.
7. Run `update` inside a migration job with appropriate privileges during the release window.
8. Reconcile `DATABASECHANGELOG`, metadata, and application checks post-deployment.
9. Archive reviewed SQL evidence and approvals without logging secrets.
10. Promote the exact tested changelog unchanged between staging and production.

Example CLI commands once connection and changelog settings are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
# After SQL review and approval:
liquibase update
liquibase history
~~~

The `DATABASECHANGELOG` table tracks changeset history by `ID`, `AUTHOR`, `FILENAME`, `EXECTYPE`, `MD5SUM`, and other fields; it **does not replace** the DBMS's own index/constraint metadata catalogs. After `update`, inspect both Liquibase history and physical constraint/index definitions.

In Spring Boot, `spring.liquibase.change-log` specifies the root changelog. If multiple application instances run concurrently, `DATABASECHANGELOGLOCK` coordinates Liquibase runners, but does not replace managing DDL, locks, and traffic at the database layer.

## 21. Hands-On Scenario: Standardizing Names and Rollback

**Exercise:** A PostgreSQL test database has `app.customer_account(id, email, status, created_at)` and `app.purchase_order(id, customer_id)`. Requirements:

- `customer_account` has PK named `pk_customer_account`.
- `email` has UNIQUE named `uq_customer_account_email`.
- Index on `status` and `created_at` named `ix_customer_account_status_created_at`.
- FK from `purchase_order.customer_id` to `customer_account.id` named `fk_purchase_order_customer_account`.

Follow these steps:

1. **Read existing metadata.** Check PK, UNIQUE, indexes, and FKs on both tables; note any names deviating from convention.
2. **Check data.** Confirm `id` has no NULLs/duplicates, `email` satisfies `UNIQUE`, and all `customer_id` values have valid parent references.
3. **Write independent changesets** for missing objects; declare explicit `constraintName`/`indexName` values.
4. **Add appropriate preconditions**, preferring `HALT` if a name already exists with an unverified definition.
5. **Declare exact rollback change types**: `dropPrimaryKey`, `dropUniqueConstraint`, `dropIndex`, `dropForeignKeyConstraint`. Test rollback only on objects created by this migration with no remaining dependencies.
6. **Run `validate` and `update-sql`**; verify exact object/schema names before `update`.
7. **Test `update`** on a recoverable test database.
8. **Compare metadata** afterward: names, tables, columns, definitions, and data state.
9. **Inspect `DATABASECHANGELOG`**, noting executed changesets.
10. **Test rollback** on a test copy, verifying that FKs are dropped before referenced keys.
11. **Deploy through staging** with the same changelog and confirm object names remain unchanged as expected.

### Self-Check Questions

- If an FK is created without `constraintName`, can you drop it by guessing `fk_purchase_order_customer_account`? **No.** You must know the actual name generated by the DBMS.
- If an index with the same name already exists, is it guaranteed to have the right columns and order? **No.** Inspect its actual definition.
- Should you edit an already-executed changeset to rename `uq_customer_email` to `uq_customer_account_email`? **No.** Write a new changeset, handling DBMS behavior and history properly.
- Are unique constraints and unique indexes the exact same object in every DBMS? **No.** They may relate in enforcement yet differ in model and management APIs.
- Does an FK rollback always restore data safely? **No.** Dropping an FK removes referential protection, and recreating an FK can fail if data changed meanwhile.
- Does standard naming replace verifying production with `update-sql`? **No.** Names are only one part of a migration requiring review.

## 22. Constraint and Index Naming Review Checklist

- [ ] Distinguished PK, FK, UNIQUE, CHECK, DEFAULT, and indexes clearly.
- [ ] Each object category uses the project's prefix convention.
- [ ] Names convey sufficient table, column, or relationship-role context.
- [ ] Multiple FKs serving different roles to the same parent table have distinct names.
- [ ] Names fit within target DBMS length limits and namespaces.
- [ ] No unintended auto-generated names appear in new migrations.
- [ ] Declared `primaryKeyName`, `constraintName`, or `indexName` matching the change type.
- [ ] Rollbacks use the exact object names and matching change types.
- [ ] Checked dependency ordering when adding/dropping FKs, PKs, and UNIQUE constraints.
- [ ] Confirmed data does not violate constraints about to be added.
- [ ] Indexes do not duplicate functionality and have exact column order/expressions/predicates.
- [ ] Preconditions are used properly, with no `MARK_RAN` before verifying definitions.
- [ ] No already-executed changesets were edited to rename objects.
- [ ] Constraint/index renames are authored as new migrations when genuinely needed.
- [ ] Audited dependencies across ORMs, native SQL, log/error mappings, and operational jobs.
- [ ] Evaluated DDL locks, index build cost, and rollback plans.
- [ ] Ran `validate`, `status`, `update-sql`, and inspected DBMS metadata.
- [ ] Inspected `DATABASECHANGELOG` and verified physical objects after deployment.
- [ ] Same artifact/changelog promoted across environments, with schema values explicitly managed.

**Conclusion:** stable constraint and index names let Liquibase target objects accurately, enable verifiable rollbacks, and speed up incident investigation. An effective convention combines object-type prefixes, business roles, naming scopes, and DBMS limits. Yet good names alone are not enough: you must still check data, dependency order, actual definitions, table locking risk, and `DATABASECHANGELOG` state. Applied consistently across changelogs and Spring Boot/CI/CD pipelines, teams reduce deployment risk and strengthen controlled recoverability.
