
# Verifying Constraints, Indexes, and Data After Migration

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. A changeset finishing successfully only confirms that Liquibase completed execution according to the state it recorded. To know whether the database genuinely meets requirements, you must verify constraints, indexes, and data after migration.

This lesson in the **Testing** chapter guides you through building a post-migration verification suite. Topics include defining invariants, verifying primary keys, foreign keys, unique constraints, check constraints, and nullability, verifying index existence and validity, reconciling pre/post data, querying PostgreSQL/MySQL/SQL Server catalogs, inspecting execution plans, detecting partial migrations, and integrating these checks into CI/CD. The goal is to catch cases where a changeset succeeds yet the schema lacks constraints, an index is unusable, or data no longer satisfies business rules.

The scope of this lesson is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Must We Verify After Migration?

A migration can exit with code 0 and still fail to satisfy application requirements:

- A changeset creates a foreign key, yet the constraint has not been validated against existing rows.
- A unique index fails to build due to duplicate data, or is left in an invalid state.
- A new column exists, yet the backfill did not finish.
- `NOT NULL` is applied, yet data for a specific tenant still contains `NULL`.
- An index with the same name exists, yet has the wrong columns or column order.
- A changeset was marked `MARK_RAN`, so its SQL never ran.
- DDL succeeds, yet the application cannot use it because privileges, schema, or datatypes differ from expectations.
- A data migration updates too few rows due to an incorrect filter, batch checkpoint, or `WHERE` condition.

Therefore, post-migration verification must inspect the **actual state inside the database**. Liquibase history, schema catalogs, data, and query behavior are distinct sources of evidence; combine them to sign off on a release.

## 2. Distinguishing Changelog Checks from Post-Migration Database Verification

Commands and checks have different scopes:

| Check | What It Confirms | What It Does Not Prove |
|---|---|---|
| `liquibase validate` | Changelog parses cleanly and passes structural/checksum checks | Actual constraints, indexes, and data are right |
| `liquibase status` | Pending changesets for current target and filters | Executed changesets produced valid business outcomes |
| `liquibase update-sql` | SQL expected to run during `update` | SQL executed cleanly or data satisfies invariants |
| `DATABASECHANGELOG` | Liquibase recorded the changeset and execution type | Objects/data did not drift afterward |
| DBMS catalog | Current constraint/index definitions and states | Current data satisfies all rules |
| Data assertions | Data invariants verified at check time | Query performance meets targets under all loads |
| Application smoke test | Application executes representative flows | All data and every query are accurate |

Never use a single command to replace the whole test suite. A strong release gate combines `validate`, `update`, history checks, catalog assertions, data assertions, and smoke tests.

## 3. Define Invariants Before Writing Verification Queries

An **invariant** is a condition that must always hold true for the schema or data after migration. Express invariants as testable statements.

Example for an `order` table:

- Every order has a unique primary key.
- `customer_id`, when non-null, references an existing customer.
- `order_number` is unique within each tenant.
- `total_amount` is non-negative.
- `status` belongs strictly to the valid value set.
- `created_at` is never `NULL`.
- The index supporting tenant/status lookups has the right column order and is usable.
- After backfill, every legacy row has a valid `currency_code`.

Each invariant should specify:

1. Business description.
2. Table/tenant/partition scope.
3. Verification query or metadata check.
4. Expected result.
5. Severity when violated.
6. Owner responsible for deciding to proceed, halt, or recover.

Do not start by writing dozens of SQL queries and then asking what they prove. Start from acceptance conditions, then pick the right measurement.

## 4. Layers of Post-Migration Verification

A complete verification suite typically spans six layers:

1. **History:** expected target changesets recorded with the intended `EXECTYPE`.
2. **Structure:** tables, columns, data types, defaults, schemas, and objects exist accurately.
3. **Constraints:** primary keys, foreign keys, unique, check, and nullability constraints are created, enabled, and validated/trusted as required.
4. **Indexes:** indexes have the right name, scope, column order, uniqueness, filter, and are usable by the optimizer.
5. **Data:** row counts, duplicates, orphans, `NULL`s, value domains, relationships, and aggregates satisfy invariants.
6. **Behavior/performance:** the application queries properly; execution plans and latency stay within thresholds.

Not every migration needs every check at identical depth. However, any change affecting data or constraints needs corresponding assertions before the release is considered done.

## 5. Verifying Primary Keys and Uniqueness

Primary keys ensure every row has a unique, non-null identifier under DBMS semantics. After a migration creates or alters a primary key, verify both metadata and data.

Find duplicates on the intended key:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS duplicate_count
FROM customer
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Expected result: zero rows. For composite primary keys, `GROUP BY` must include every column in the key.

Check for `NULL`s:

~~~sql
SELECT COUNT(*) AS null_key_count
FROM customer
WHERE customer_id IS NULL;
~~~

Expected result: `0`. For composite keys, check each component per constraint definition.

Do not verify only the constraint name. Confirm the bound columns, column order for composite keys, exact schema/table, and that the DBMS actively enforces the constraint.

## 6. Verifying Foreign Keys and Orphaned Rows

Foreign keys enforce referential integrity between child and parent tables. Prior to adding an FK, legacy data may already hold orphaned rows.

Example checking orders referencing non-existent customers:

~~~sql
SELECT
    o.id,
    o.customer_id
FROM orders AS o
LEFT JOIN customer AS c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

To count all orphans:

~~~sql
SELECT COUNT(*) AS orphan_count
FROM orders AS o
LEFT JOIN customer AS c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

Expected result: `0` when business rules require every non-null `customer_id` to exist.

For tenant-aware relationships, joins must include `tenant_id` if the foreign key spans `(tenant_id, customer_id)`. Omitting `tenant_id` from the join can mask cross-tenant leaks or misreport orphans.

Also check `ON DELETE`/`ON UPDATE` actions such as `CASCADE`, `RESTRICT`, or `SET NULL`. A constraint existing with the wrong referential action can still cause data loss or domain errors.

## 7. Verifying Unique Constraints and Duplicate Data

Before creating a unique constraint/index, search for duplicates along the exact business key.

Example where `email_normalized` must be unique per tenant:

~~~sql
SELECT
    tenant_id,
    email_normalized,
    COUNT(*) AS duplicate_count
FROM customer
WHERE email_normalized IS NOT NULL
GROUP BY tenant_id, email_normalized
HAVING COUNT(*) > 1;
~~~

If the uniqueness rule is filtered—such as applying only to non-soft-deleted rows—the check query must mirror the exact predicate:

~~~sql
SELECT tenant_id, email_normalized, COUNT(*) AS duplicate_count
FROM customer
WHERE deleted_at IS NULL
  AND email_normalized IS NOT NULL
GROUP BY tenant_id, email_normalized
HAVING COUNT(*) > 1;
~~~

Unique indexes can handle `NULL` values differently across DBMS engines. Some engines permit multiple `NULL`s in a unique index; filtered/partial indexes alter scope. Check the exact DBMS and physical definition.

Never arbitrarily delete duplicates by keeping a random row. Establish business rules for merging, referencing keys, auditing, and related records before cleaning data.

## 8. Verifying `NOT NULL` and Value Domains

When a migration converts a nullable column to `NOT NULL`, check before and after:

~~~sql
SELECT COUNT(*) AS missing_status
FROM customer
WHERE status IS NULL;
~~~

The count must be `0` before the constraint is applied unless defaults or backfills handle existing rows.

Check the value distribution:

~~~sql
SELECT status, COUNT(*) AS row_count
FROM customer
GROUP BY status
ORDER BY status;
~~~

If allowed values are `ACTIVE`, `SUSPENDED`, and `CLOSED`, query for out-of-domain values:

~~~sql
SELECT COUNT(*) AS invalid_status_count
FROM customer
WHERE status IS NULL
   OR status NOT IN ('ACTIVE', 'SUSPENDED', 'CLOSED');
~~~

The condition may differ if `NULL` is valid during a transition phase. Express exact business semantics; never add `NULL` to the allowed set or coerce defaults merely to pass a test.

## 9. Verifying `CHECK` Constraints

`CHECK` constraints typically express row-level predicates, such as quantity > 0, non-negative totals, end date not earlier than start date, or status within an allowed set.

Example data assertion:

~~~sql
SELECT COUNT(*) AS invalid_amount_count
FROM invoice
WHERE total_amount < 0;
~~~

Example migration creating a `CHECK` constraint via SQL in Liquibase:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-invoice-amount-check
      author: billing-team
      changes:
        - sql:
            sql: |
              ALTER TABLE invoice
              ADD CONSTRAINT chk_invoice_total_nonnegative
              CHECK (total_amount >= 0)
~~~

DDL syntax and constraint validation options differ by DBMS. Some engines permit adding constraints without validating existing rows; behavior and support vary by version. After `update`, inspect enabled/validated/trusted status and run independent data assertions.

Remember that `CHECK` evaluates `NULL` under three-valued logic; `total_amount >= 0` does not necessarily forbid `NULL`. If a value is mandatory, add a separate `NOT NULL` constraint.

## 10. Verifying Indexes: Name Existence Is Insufficient

An index can exist yet still violate requirements. Verify these properties:

- Database/schema/table containing the index.
- Index name and enabled/valid/ready status.
- Unique vs. non-unique.
- Column order inside the index.
- `ASC`/`DESC` and collation if relevant.
- Included columns (where supported by DBMS).
- Filtered/partial index predicate.
- Expression/functional index definition.
- Index method/type, such as B-tree, hash, or full-text.
- Partition/index alignment.
- Constraints depending on the index.

Example query requiring an index:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC;
~~~

An index on `(tenant_id, status, created_at)` may suit this query better than an index on `created_at` alone, though selectivity, DBMS behavior, cardinality, and execution plans must be evaluated. Never conclude correctness merely from the index name or a catalog row existing.

## 11. Checking Whether an Index Is Usable

An index can appear in catalogs yet go unused by the optimizer due to invalid/disabled state, stale statistics, predicate mismatches, or unsuitable queries.

States to watch for:

- Index is valid and ready to serve queries.
- Index build is currently in progress.
- Index build failed, leaving an unusable object.
- Index is disabled or hypothetical.
- Index exists but the query planner ignores it.
- Index lacks statistics or does not match query predicates.

Specifically in PostgreSQL, `CREATE INDEX CONCURRENTLY` can leave an invalid index if it fails. Check `pg_index.indisvalid` and `indisready`, not just `pg_indexes`.

In SQL Server, indexes can be disabled. In MySQL, inspect index metadata and engine status properly; do not infer usability solely from `CARDINALITY`, which is an estimate.

## 12. Checking Column Order and Index Definition

Example composite index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
~~~

This index has a specific column ordering. `(status, tenant_id, created_at)` is not equivalent across all queries. B-trees typically leverage matching prefix predicates effectively, though actual efficiency depends on the DBMS and query planner.

During post-migration verification, match index definitions against the changelog and query workload:

- Does the leading column match common filter predicates?
- Does column order match requirements?
- Is uniqueness needed?
- Is a predicate needed to index only active rows?
- Is an expression index needed for lowercase/normalized values?
- Are included columns needed to cover queries?
- Are partition-specific indexes verified?

If an index backs a constraint, verify the linked constraint as well. Never drop and recreate an index merely over a naming mismatch without verifying its definition and dependencies.

## 13. Verifying Data After Backfill

Data migrations alter values across existing rows. Verify both coverage and content.

Example adding `currency_code` and backfilling:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN currency_code IS NULL THEN 1 ELSE 0 END) AS missing_currency,
    SUM(CASE WHEN currency_code NOT IN ('VND', 'USD', 'EUR')
             THEN 1 ELSE 0 END) AS invalid_currency
FROM invoice;
~~~

Define expected outcomes beforehand. If `NULL` is valid for a specific invoice category, branch the query by business rule rather than applying a blanket filter.

Inspect representative data samples across large/small tenants, old/new rows, boundary cases, and recently updated rows. Never inspect only the first few rows and assume the entire backfill succeeded.

## 14. Reconciling Pre/Post Counts and Aggregates

When a migration transforms data, reconcile:

- Total rows in scope.
- Rows transformed.
- Rows skipped by condition.
- Failed rows or rows requiring manual remediation.
- Monetary totals, quantities, or business aggregates.
- Unique keys and referential counts.
- Row counts by status/tenant/partition.

Example:

~~~sql
SELECT
    tenant_id,
    status,
    COUNT(*) AS row_count,
    SUM(total_amount) AS total_amount
FROM invoice
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

Comparing before/after snapshots must account for concurrent business writes. If the application keeps writing data, total row counts can legitimately shift. Use watermarks, snapshots, transaction boundaries, or fixed datasets so comparisons remain meaningful.

Never compare floating-point monetary sums using strict equality if the DBMS or type introduces rounding error; use appropriate `DECIMAL` types and defined tolerances where necessary.

## 15. Verifying Relationships and Multi-Table Consistency

A migration may modify multiple related tables. Inspecting each table in isolation is insufficient to prove relational integrity.

For example, migrating from `customer_id` to `customer_key`:

- Every legacy customer has a corresponding mapping.
- No two customers receive the same `customer_key` if the key must be unique.
- Every order with a valid `customer_id` gets mapped.
- No order is reassigned to a different customer.
- Total order counts match before and after.
- Unmappable rows are captured in a dedicated handling list.

Query to detect unmapped orders:

~~~sql
SELECT COUNT(*) AS unmapped_orders
FROM orders
WHERE customer_id IS NOT NULL
  AND customer_key IS NULL;
~~~

Query to check mappings pointing to non-existent customers:

~~~sql
SELECT COUNT(*) AS invalid_customer_keys
FROM orders AS o
LEFT JOIN customer AS c
    ON c.customer_key = o.customer_key
WHERE o.customer_key IS NOT NULL
  AND c.customer_key IS NULL;
~~~

A relational invariant must verify mapping accuracy, not merely that the new column is non-null.

## 16. Checking Data by Tenant and Partition

An aggregate query can hide failures affecting a single tenant or small partition. For instance, 99.9% of data may be backfilled while one tenant still holds millions of unprocessed rows.

Group checks by tenant/customer segment, creation date or time range, partition/shard, business status, data ingestion source, and application version that wrote the rows.

Example:

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS total_rows,
    SUM(CASE WHEN email_normalized IS NULL THEN 1 ELSE 0 END) AS missing_rows
FROM customer
GROUP BY tenant_id
HAVING SUM(CASE WHEN email_normalized IS NULL THEN 1 ELSE 0 END) > 0;
~~~

An empty result set may be a prerequisite before enforcing `NOT NULL` or switching read paths. If any tenant is exempted, document and approve that exception explicitly rather than silently filtering it out.

## 17. PostgreSQL: Inspecting Constraints in the Catalog

PostgreSQL stores constraints in `pg_constraint`. Reference query:

~~~sql
SELECT
    conname,
    contype,
    convalidated,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'public.orders'::regclass
ORDER BY conname;
~~~

Common constraint types:

- `p`: primary key.
- `f`: foreign key.
- `u`: unique.
- `c`: check.
- `x`: exclusion constraint.

`convalidated` indicates whether the constraint has been validated against existing data. A foreign key or check constraint added with `NOT VALID` enforces new writes without scanning all historical rows yet. When a release requires existing rows to be valid too, verify `convalidated` matches expectations.

Specify the schema/table inside `regclass` appropriately for the target database. Catalog queries require metadata read privileges.

## 18. PostgreSQL: Inspecting Indexes and Validity State

List index definitions:

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
~~~

Check internal state:

~~~sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    i.indisunique,
    i.indisvalid,
    i.indisready
FROM pg_index AS i
JOIN pg_class AS idx
    ON idx.oid = i.indexrelid
JOIN pg_class AS tbl
    ON tbl.oid = i.indrelid
JOIN pg_namespace AS ns
    ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'public'
  AND tbl.relname = 'orders'
ORDER BY idx.relname;
~~~

For concurrently created indexes, inspect `indisvalid` and `indisready`. If the build failed, an index may persist in an invalid state. Never check only the index name.

Catalog columns can evolve across PostgreSQL versions; verify against your running DBMS documentation before packaging queries across multiple major versions.

## 19. MySQL: Inspecting Constraint and Index Metadata

Constraints can be inspected via `information_schema.table_constraints`:

~~~sql
SELECT
    constraint_name,
    constraint_type,
    table_name
FROM information_schema.table_constraints
WHERE constraint_schema = DATABASE()
  AND table_name = 'orders'
ORDER BY constraint_name;
~~~

Inspect key columns:

~~~sql
SELECT
    constraint_name,
    column_name,
    ordinal_position,
    referenced_table_name,
    referenced_column_name
FROM information_schema.key_column_usage
WHERE table_schema = DATABASE()
  AND table_name = 'orders'
ORDER BY constraint_name, ordinal_position;
~~~

Inspect indexes:

~~~sql
SELECT
    index_name,
    non_unique,
    seq_in_index,
    column_name,
    collation,
    sub_part,
    index_type
FROM information_schema.statistics
WHERE table_schema = DATABASE()
  AND table_name = 'orders'
ORDER BY index_name, seq_in_index;
~~~

`NON_UNIQUE=0` indicates a unique index. `SEQ_IN_INDEX` verifies column order. Representation of functional indexes, expressions, and newer features depends on the MySQL/MariaDB version.

Do not use `CARDINALITY` in `statistics` as proof of uniqueness or exact row counts; it is an estimated statistic. Verify real data using `GROUP BY`/`HAVING` when needed.

## 20. SQL Server: Inspecting Constraints and Indexes

Constraints can be viewed via catalog views:

~~~sql
SELECT
    name,
    type_desc,
    is_disabled,
    is_not_trusted
FROM sys.check_constraints
WHERE parent_object_id = OBJECT_ID(N'dbo.orders');
~~~

Foreign keys:

~~~sql
SELECT
    name,
    is_disabled,
    is_not_trusted,
    delete_referential_action_desc,
    update_referential_action_desc
FROM sys.foreign_keys
WHERE parent_object_id = OBJECT_ID(N'dbo.orders');
~~~

Indexes:

~~~sql
SELECT
    i.name,
    i.type_desc,
    i.is_unique,
    i.is_disabled,
    i.has_filter,
    i.filter_definition
FROM sys.indexes AS i
WHERE i.object_id = OBJECT_ID(N'dbo.orders')
  AND i.index_id > 0;
~~~

`is_disabled=1` indicates the index or constraint is disabled for its respective object type. `is_not_trusted=1` on a constraint means SQL Server does not trust that all existing rows were validated against the constraint. Also inspect `sys.index_columns` to verify key columns, ordering, and included columns.

Catalog queries require suitable privileges and exact schema/object names. Do not reuse the exact same catalog query across PostgreSQL, MySQL, and SQL Server.

## 21. Liquibase Preconditions and Post-Checks Are Two Separate Layers

Preconditions check requirements before a changeset executes. Example requiring `orders` to exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 011-add-order-status-index
      author: order-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
~~~

This precondition does not prove the resulting index is valid or improves query plans. Post-checks must run after `update`.

You can use `sqlCheck` to block a migration if data does not yet satisfy prerequisites:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 012-enforce-customer-status
      author: customer-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE status IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: status
            columnDataType: varchar(20)
~~~

SQL syntax, quoting, and data types must match the DBMS. Preconditions run before the changeset; if they pass, Liquibase executes the change. Post-checks on constraints and data remain necessary afterward because concurrent writes, triggers, or other behaviors may occur during rollout.

## 22. Checking `DATABASECHANGELOG` After `update`

Once the migration job succeeds, verify the expected changesets are recorded on the right target:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
WHERE ID IN (
    '010-add-invoice-amount-check',
    '011-add-order-status-index',
    '012-enforce-customer-status'
)
ORDER BY ORDEREXECUTED;
~~~

Compare results against the release manifest and changelog revision. `EXECTYPE` may be `EXECUTED`, `MARK_RAN`, or `RERAN` depending on the scenario. If a changeset shows `MARK_RAN`, post-checks must prove the corresponding object/data actually exists as required.

`DATABASECHANGELOG` only proves Liquibase recorded the changeset. It does not replace catalog inspections and data assertions.

## 23. Verifying Index Performance via Execution Plans

An existing index does not guarantee queries use it. After migration, capture execution plans for critical queries and compare against baselines:

- PostgreSQL: `EXPLAIN` and, when safe, `EXPLAIN (ANALYZE, BUFFERS)`.
- MySQL: `EXPLAIN`; some versions support `EXPLAIN ANALYZE`.
- SQL Server: actual execution plans or appropriate plan inspection tools.

`EXPLAIN ANALYZE` executes the query; never run it carelessly on statements with side effects or extremely heavy queries in production. Actual plans may require representative datasets and parameters.

Inspect scan type and selected index, estimated vs. actual rows, join strategy/order, sort/hash spills, logical/physical reads, predicate pushdown, buffer usage, and p50/p95/p99 latency under realistic workloads.

The optimizer may legitimately pick a sequential/table scan if a table is small or most rows match. Do not treat skipping an index as a bug if the execution plan and performance remain healthy.

## 24. Checking Indexes for Unintended Side Effects

Indexes speed up reads while increasing write, storage, and maintenance costs. After adding an index, observe:

- `INSERT`/`UPDATE`/`DELETE` latencies.
- CPU, I/O, and storage consumption.
- Lock waits and replication lag.
- Build duration and workload impact.
- Whether the new index duplicates an existing index.
- Whether queries actually use the index in the workload.

An index similar to an existing one with different column order may be helpful or redundant depending on workload. Do not drop the old index immediately after creating a new one without monitoring and verifying all dependent queries.

For large indexes, online/concurrent build options are DBMS-specific. For example, PostgreSQL `CREATE INDEX CONCURRENTLY` has specific transaction restrictions; a Liquibase changeset may need `runInTransaction: false` for that SQL. Test failure behavior and verify there are no invalid indexes if a build fails.

## 25. Transactions, Concurrent Writes, and Race Conditions During Verification

A data check can pass and then be violated before a constraint is applied if the application continues writing concurrently.

Example:

1. Query confirms zero duplicate emails.
2. Application inserts two customers with the same email.
3. Liquibase begins creating the unique constraint.
4. Migration fails due to the newly introduced duplicate.

Mitigations:

- Rely on constraints so the DBMS serves as the final safeguard.
- Temporarily gate writers or deploy compatible code first.
- Use transactions/locking appropriate to the DBMS.
- Structure migrations with expand–migrate–contract.
- Re-run data assertions right before tightening constraints.
- Where the DBMS supports unvalidated constraints, add according to plan and validate afterward.
- Monitor for races during backfill and rollout.

A passing `SELECT` check offers no guarantee that the condition remains true when DDL executes. Design ordering and locking around actual DBMS semantics.

## 26. Verifying Batched and Checkpointed Migrations

On large tables, backfills may run in batches. Verify:

- Every batch records a clear checkpoint.
- No key ranges or partitions are skipped.
- Retries do not mis-update already completed rows.
- New rows arriving during backfill are handled.
- Recorded progress matches actual row counts.
- Execution can resume after a process restart.
- Transactions stay short enough to avoid lock contention, WAL/undo bloat, or replication lag.

Example progress check:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN normalized_value IS NOT NULL THEN 1 ELSE 0 END) AS completed_rows,
    SUM(CASE WHEN normalized_value IS NULL THEN 1 ELSE 0 END) AS remaining_rows
FROM customer;
~~~

If the migration targets a subset, use the exact same predicate as the backfill job. Never compare `completed_rows + remaining_rows` against the entire table when certain rows are excluded by business rules.

## 27. Using Controlled Test Data and Fixtures

Test datasets should include:

- Typical valid cases.
- `NULL`/empty values where permitted.
- Boundary values and large values.
- Intentional duplicates or orphans to test constraints.
- Unicode, collations, and special characters.
- Multiple tenants/partitions.
- Historical data in older formats.
- New rows written concurrently during migration phases.

Never copy production data containing PII/secrets into test environments without protection and anonymization workflows. Keep fixtures compact for unit/integration tests; use synthetic datasets with near-realistic distributions for performance/rehearsal tests.

After seeding fixtures, verify tests cannot accidentally target a production database. Use distinct target aliases and dedicated test accounts.

## 28. Post-Migration Verification Pipeline

A pipeline can be organized into stages:

~~~text
Build changelog artifact
        |
        v
Validate + status + SQL preview
        |
        v
Apply migration to disposable DB
        |
        v
Check Liquibase history
        |
        v
Check constraints + indexes
        |
        v
Run data invariants
        |
        v
Run query-plan/performance checks
        |
        v
Run application smoke tests
        |
        v
Publish test evidence / approve promotion
~~~

Each step must return a clear exit code. If critical data invariants fail, the pipeline must fail and block promotion. For thresholded performance checks, compare using matching DBMS/version, dataset, and configuration.

Avoid scanning massive production tables during every deployment if the cost is prohibitive. Choose lightweight/targeted checks for production and deep checks on clones/rehearsals; essential safety invariants must still be verified at the target before tightening constraints.

## 29. Classifying Post-Migration Verification Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Foreign key creation fails | Orphaned rows or incompatible types/collations | Locate orphans; verify mappings and schemas on both sides |
| Unique constraint fails | Duplicates on business key | Classify, merge, or clean data per rules |
| `NOT NULL` fails | Incomplete backfill or old writer still writing `NULL` | Drain old writers, re-backfill, inspect races |
| `CHECK` fails | Legacy data violates domain | Classify exceptions and align on rules |
| Index exists yet queries stay slow | Bad definition/order/filter or stale statistics | Inspect execution plan and workload |
| PostgreSQL index invalid | Concurrent build failed | Inspect `pg_index`, clean up invalid index per runbook |
| SQL Server constraint not trusted | Legacy rows not validated | Verify and validate per DBMS procedure |
| `DATABASECHANGELOG` has row yet object missing | `MARK_RAN`, drift, or out-of-band change | Compare `EXECTYPE`, catalog, and actual state |
| Changeset succeeds yet data missing | Filter/batch/checkpoint/transaction bug | Reconcile watermarks, row counts, and invariants |
| Staging passes, production fails | Different dataset/DBMS/version/concurrency | Rehearse with representative data and config |

Never delete history or force-mark changesets to turn the pipeline green. Identify root causes and build a reviewable forward-fix or recovery plan.

## 30. Hands-On Exercise: Adding a Foreign Key and Index with Post-Verification

Run on a disposable database, never production.

### Context

The `orders` table has `customer_id`, and `customer` has `id`. The system needs to guarantee every order references a valid customer and speed up queries filtering by tenant/status.

### Step 1 — Pre-Migration Data Check

Run orphan, `NULL`, and business-key duplicate queries. Record counts and exceptions on the fixture. If orphans exist, do not proceed to adding the FK until remediated per policy.

### Step 2 — Add Changesets

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-add-orders-customer-fk
      author: order-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
        - tableExists:
            tableName: customer
      changes:
        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_orders_customer
  - changeSet:
      id: 021-add-orders-tenant-status-index
      author: order-team
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_tenant_status
            columns:
              - column:
                  name: tenant_id
              - column:
                  name: status
~~~

This example assumes tables live in the matching default schema and `customer.id` has a primary/unique key. In real projects, specify schema/catalog as needed, confirm type compatibility, and consider changeset ordering relative to data.

### Step 3 — Run Migration and Verify History

Run `validate`, `status`, `updateSQL`, review, and then `update` on the test database. Query `DATABASECHANGELOG` to confirm both changesets are recorded with the expected `EXECTYPE`.

### Step 4 — Post-Verify Constraints and Indexes

Query DBMS catalogs to confirm the foreign key points to the right table/column, the index uses `(tenant_id, status)` order, and valid/enabled states match requirements. Re-run orphan and duplicate queries.

### Step 5 — Verify Behavior and Performance

Attempt to insert an order referencing a non-existent customer; the DBMS must reject the operation via the constraint. Run representative query workloads and inspect execution plans. Compare latency and read/write costs against baseline.

### Step 6 — Simulate Failure

On a separate fixture, insert an orphan row and run the migration to observe failure. Verify the pipeline halts, history is not falsely marked, and anomalous data is reported. Fix the data per rules and re-run on a disposable database; never manually edit history.

## 31. Post-Migration Acceptance Checklist

- [ ] Business invariants and expected outcomes defined before execution.
- [ ] Target, DBMS/version, database, and schema verified.
- [ ] `DATABASECHANGELOG` records exact changesets and `EXECTYPE`.
- [ ] Tables, columns, data types, defaults, and nullability verified.
- [ ] Primary keys include all columns in order with zero duplicates/`NULL`s.
- [ ] Foreign keys target exact tables/columns with no unauthorized orphans.
- [ ] Unique constraints/indexes match business keys and predicates.
- [ ] `CHECK` constraints enabled and validated/trusted as required.
- [ ] Indexes match required name/scope/column order/uniqueness/filter/include/expression.
- [ ] Indexes sit in valid/ready/enabled state per DBMS.
- [ ] Backfilled data satisfies row count, `NULL`, duplicate, range, and relational invariants.
- [ ] Checked per tenant/partition/time range so local failures are not masked.
- [ ] Counts/aggregates reconciled against snapshots or watermarks.
- [ ] Concurrent writes and race conditions evaluated before tightening constraints.
- [ ] Execution plans and critical query performance stay within thresholds.
- [ ] Locks, transactions, replication lag, and index build costs evaluated.
- [ ] Pre-changeset preconditions distinguished from post-migration verification.
- [ ] Production checks use appropriate read privileges without heavy full scans.
- [ ] Pipeline fails whenever mandatory invariants fail.
- [ ] Tested on disposable/cloned database using fixtures with edge cases.
- [ ] Logs, release ID, target, revision, results, and owner retained per assertion.
- [ ] Plans prepared for partial failures, forward fixes, and data/schema rollbacks.

**Key takeaway:** Post-migration verification must validate **structure, constraint/index state, and actual data**. A row in `DATABASECHANGELOG` or an index sharing the expected name does not prove the database is right. Define invariants up front, inspect metadata in your exact DBMS catalogs, run orphan/duplicate/`NULL` checks, and slice data checks by tenant/partition. Next, evaluate execution plans and application behavior. Wire mandatory assertions into CI/CD and block promotion on failure; this turns a Liquibase `update` into verifiable proof that the database is ready for production.
