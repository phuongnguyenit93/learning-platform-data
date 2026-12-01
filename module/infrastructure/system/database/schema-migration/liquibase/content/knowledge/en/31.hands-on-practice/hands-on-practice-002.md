# Designing an Order Schema Across Multiple Releases

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; and practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This hands-on practice builds an order schema across multiple release versions, from the initial model to adding status, currency, status change history, and a unique constraint.

The problem is designed the way a development team can apply it to a real project: each release adds one unit of capability, deployed changesets remain immutable, legacy data is transformed according to verifiable rules, and the application stays compatible during the transition phase. You will see how to organize changelogs, write YAML changesets, set preconditions, preview expected SQL, test upgrade paths, and verify state after each release.

Examples use PostgreSQL to illustrate data verification queries, while the changelog structure primarily uses Liquibase change types. When switching to another DBMS, verify data types, SQL syntax, locking behavior, and version-specific support.

## 1. Problem Statement and Design Decisions

An e-commerce service needs to manage customers, orders, and order line items. The initial application is already running in production. Across releases, business requirements evolve:

- **Release 1:** store customers, orders, and line items; an order has a total amount, creation timestamp, payment timestamp, and text shipping address.
- **Release 2:** require an order status and currency code to support fulfillment workflows and multi-currency reporting.
- **Release 3:** store status transition history to audit who changed an order and when.
- **Release 4:** enforce a unique order number across the entire table after resolving duplicate data from the legacy system.

Key decisions:

1. Each release adds new changesets; never modify changesets already executed in shared environments.
2. Each changeset has a stable ID, author, and path.
3. Separate structural changes from long-running data backfills.
4. Use preconditions to halt if data fails assumptions.
5. Transition the application using the expand–migrate–contract pattern to support rolling deployments.
6. Test both freshly provisioned databases and databases upgraded from previous releases.
7. Verify DATABASECHANGELOG alongside actual schema and data.

### Business Conventions in This Lab

- A customer can have multiple orders.
- An order has one or more line items.
- `orders.total_amount` is the order total, calculated by the application from line items using agreed rounding rules.
- `paid_at` may be NULL when an order has not been paid.
- In this historical data example, all legacy orders are confirmed to be in VND. If a real system has multiple currencies, never blindly backfill VND; retrieve currency from a trustworthy data source.
- Initial status is derived from `paid_at`: NULL becomes PENDING, and a non-null payment timestamp becomes PAID. This is an illustrative rule; real business domains may need to distinguish CANCELLED, REFUNDED, or other states.

If any of these assumptions do not hold for real data, update the transformation rules before running the migration.

## 2. Schema Roadmap Across Releases

| Release | Schema Changes | Data Changes | Application Compatibility |
|---|---|---|---|
| **1.0** | Create customer, orders, order_items, and basic foreign keys/indexes | Initial data setup | Application only uses foundational columns |
| **2.0-expand** | Add status and currency as nullable | Backfill not required in the same release | Old code still runs; new code can write new fields |
| **2.1-migrate** | Keep expanded structure | Backfill status/currency, verify data | Code performs dual-read/dual-write during transition |
| **2.2-contract** | Set NOT NULL and defaults after data meets criteria | No missing values remain | New code treats new fields as required |
| **3.0** | Add order_status_history and index | Record status transitions from feature activation onward | New code writes order and history in the same transaction |
| **4.0** | Add UNIQUE on order_no | Resolve duplicates before migration | Application ensures no duplicate order numbers are generated |

These release names are learning milestones, not a requirement to create separate Git branches. An organization may ship multiple changesets in a single application release or split them into smaller releases. What matters is controlling deployment order and schema compatibility.

Evolution diagram:

~~~text
R1.0: customer + orders + order_items
                 |
                 v
R2.0: EXPAND status + currency (nullable)
                 |
                 v
R2.1: MIGRATE legacy data + verify
                 |
                 v
R2.2: CONTRACT NOT NULL + default
                 |
                 v
R3.0: order_status_history
                 |
                 v
R4.0: UNIQUE(order_no)
~~~

## 3. Changelog Organization

Using a master changelog with release-ordered files helps reviewers see the migration sequence:

~~~text
src/main/resources/db/changelog/
  db.changelog-master.yaml
  changes/
    001-create-order-core.yaml
    010-add-order-status-currency.yaml
    011-backfill-order-status-currency.yaml
    012-constrain-order-status-currency.yaml
    020-create-order-status-history.yaml
    030-unique-order-number.yaml
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-order-core.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/010-add-order-status-currency.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/011-backfill-order-status-currency.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/012-constrain-order-status-currency.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-create-order-status-history.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/030-unique-order-number.yaml
      relativeToChangelogFile: true
~~~

Use explicit includes so execution order is easy to review. If using `includeAll`, understand the file sorting rules and avoid placing temporary files inside the scanned directory.

The file path is part of a changeset's identity. Once a migration has been deployed, do not move files arbitrarily. If restructuring is unavoidable, preserve an appropriate `logicalFilePath` and test against an existing DATABASECHANGELOG.

## 4. Release 1.0: Create the Initial Order Structure

The goal of the first release is to create three tables:

- `customer`: minimal customer information.
- `orders`: high-level order information.
- `order_items`: line items belonging to an order.

Example changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-order-core
      author: commerce-team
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
                  name: customer_code
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(160)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false

        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_no
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: total_amount
                  type: DECIMAL(18,2)
                  constraints:
                    nullable: false
              - column:
                  name: shipping_address
                  type: VARCHAR(500)
              - column:
                  name: paid_at
                  type: TIMESTAMP
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false

        - createTable:
            tableName: order_items
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: sku
                  type: VARCHAR(64)
                  constraints:
                    nullable: false
              - column:
                  name: quantity
                  type: INT
                  constraints:
                    nullable: false
              - column:
                  name: unit_price
                  type: DECIMAL(18,2)
                  constraints:
                    nullable: false

        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            constraintName: fk_orders_customer
            referencedTableName: customer
            referencedColumnNames: id

        - addForeignKeyConstraint:
            baseTableName: order_items
            baseColumnNames: order_id
            constraintName: fk_order_items_order
            referencedTableName: orders
            referencedColumnNames: id

        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_created
            columns:
              - column:
                  name: customer_id
              - column:
                  name: created_at

        - createIndex:
            tableName: order_items
            indexName: idx_order_items_order
            columns:
              - column:
                  name: order_id

      rollback:
        - dropTable:
            tableName: order_items
        - dropTable:
            tableName: orders
        - dropTable:
            tableName: customer
~~~

This example illustrates common data types and change types. When targeting a specific DBMS, verify how `autoIncrement`, `TIMESTAMP`, and `DECIMAL` are mapped by Liquibase. A table-dropping rollback deletes data, so use it only in test environments or under an approved recovery plan; never treat rolling back initial schema creation as harmless in production.

### Verification After Release 1.0

Confirm:

- All three tables exist in the right schema.
- PKs and FKs are created on the right columns.
- Indexes on customer/created_at and order_id exist.
- No unintended tables or constraints were created.
- The application can create customers, orders, and order items.
- `total_amount` is consistent with the sum of line items per business rules.

Example structure check using `information_schema` on PostgreSQL:

~~~sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('customer', 'orders', 'order_items')
ORDER BY table_name, ordinal_position;
~~~

## 5. Release 2.0-expand: Add Nullable status and currency

The new requirement states that every order needs a status and a currency code. Do not add NOT NULL immediately because existing rows lack these two fields and older application instances may still insert orders using the previous structure.

The first change only expands the schema:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-order-status-currency
      author: commerce-team
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
              - column:
                  name: currency
                  type: CHAR(3)
~~~

Both columns are added as nullable. At this stage:

- Old code that does not send status/currency can still insert orders.
- New code can start reading the new fields provided it handles NULLs.
- Mandatory constraints are not yet enabled.
- `paid_at` is not dropped and old structure is not altered.
- Not all data is assumed to have completed migration yet.

### Deploying Compatible Application Code

During the transition phase, the application can:

1. Read status if present; if NULL, temporarily derive it from paid_at.
2. Write the new status alongside paid_at according to the transition rules.
3. Write currency for new orders.
4. Avoid assuming all legacy orders already have status/currency.
5. Expose a metric counting records missing these fields to monitor backfill progress.

This avoids deploying code that depends on the new schema before the expansion migration has completed.

## 6. Release 2.1-migrate: Backfill Legacy Data

Once the new columns exist, legacy data must be migrated. Rules in this example:

- `paid_at IS NULL` → status = PENDING.
- `paid_at IS NOT NULL` → status = PAID.
- currency = VND only if it is confirmed that all historical data uses VND.

For small databases, a SQL changeset can be used:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 011-backfill-order-status-currency
      author: commerce-team
      changes:
        - sql:
            sql: |
              UPDATE orders
              SET status = CASE
                  WHEN paid_at IS NULL THEN 'PENDING'
                  ELSE 'PAID'
              END
              WHERE status IS NULL;

        - sql:
            sql: |
              UPDATE orders
              SET currency = 'VND'
              WHERE currency IS NULL;
~~~

Do not run the currency backfill if the data spans multiple currencies or if there is no proof that every order is in VND. In that case, map from a reliable data source and halt if a valid currency cannot be determined.

### Why Does the WHERE Clause Matter?

`WHERE status IS NULL` makes the statement safe to re-run without overwriting a status already set by the application or an operator. This is a useful form of idempotency for simple backfills.

However, a changeset already recorded by Liquibase will not automatically re-run just because the SQL is idempotent. If a job is interrupted before the changeset records history, verify the actual state before retrying. Never edit DATABASECHANGELOG to force a re-run.

### For Large Tables, Do Not Backfill Everything in One Long Transaction

An UPDATE across millions of rows can produce a huge transaction, inflating WAL/redo, locks, and replication lag. For large tables, split it into a batch job featuring:

- Scoping by ID range or partition.
- Tunable batch size.
- Checkpointing for completed batches.
- Idempotent predicates.
- Retries with backoff.
- Metrics for remaining missing rows and throughput.
- Safe pause/resume controls.

Liquibase manages schema changes and can version-track data procedures; long-running backfill jobs may require a separate orchestrator. Clearly record the job version, release, scope, and postconditions before permitting the contract step.

## 7. Data Gate Before Applying NOT NULL

Before making both columns mandatory, run an assertion:

~~~sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE status IS NULL) AS missing_status,
    COUNT(*) FILTER (WHERE currency IS NULL) AS missing_currency
FROM orders;
~~~

In PostgreSQL, `FILTER` is valid syntax; other DBMSs can use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

Expectations:

- `missing_status = 0`.
- `missing_currency = 0`.
- Status values belong to the supported set of states.
- Currency is a valid code per business conventions.
- The new application no longer writes NULL during the verification window.

If any NULLs remain, do not proceed. Identify the affected records, check the data source, and run a controlled backfill again.

### Value Domain Check

You can check for statuses outside the allowed set:

~~~sql
SELECT COUNT(*) AS invalid_status_count
FROM orders
WHERE status NOT IN (
    'PENDING',
    'PAID',
    'CANCELLED',
    'REFUNDED'
);
~~~

Note that the query above does not count NULL because comparing against NULL yields UNKNOWN; therefore a separate NULL assertion is needed. If the business domain has other states, update the allowed set to match the actual state machine.

## 8. Release 2.2-contract: Apply NOT NULL and Defaults

Only after all data has been backfilled and code no longer writes NULLs should you enforce constraints. A precondition lets Liquibase halt if data is not ready.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 012-constrain-order-status-currency
      author: commerce-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM orders
              WHERE status IS NULL
                 OR currency IS NULL
      changes:
        - addNotNullConstraint:
            tableName: orders
            columnName: status
            columnDataType: VARCHAR(20)
        - addNotNullConstraint:
            tableName: orders
            columnName: currency
            columnDataType: CHAR(3)
~~~

Then add defaults for INSERT statements that omit values, if that is the desired business rule:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 013-default-order-status-currency
      author: commerce-team
      changes:
        - addDefaultValue:
            tableName: orders
            columnName: status
            columnDataType: VARCHAR(20)
            defaultValue: PENDING
        - addDefaultValue:
            tableName: orders
            columnName: currency
            columnDataType: CHAR(3)
            defaultValue: VND
~~~

Defaulting currency to VND is only valid in a single-currency model. Multi-currency systems should require the application to supply currency explicitly or resolve tenant/merchant defaults in the business layer.

Separating constraint and default changes into distinct changesets makes it easier to tell which step executed and handle failures. If a single changeset contains multiple DDL statements, rollback behavior depends on the DBMS and transaction semantics; never assume all DDL is atomic.

### Preconditions Do Not Replace Continuous Enforcement

Preconditions are evaluated when Liquibase executes the changeset. After the changeset succeeds, a buggy application can still write invalid data if permissions or logic are unguarded. Database constraints and application-level validation are both needed to protect long-term integrity.

## 9. Release 3.0: Add Order Status History

The business needs to know what status an order transitioned from and to, who performed it, and when. Add the `order_status_history` table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-create-order-status-history
      author: commerce-team
      changes:
        - createTable:
            tableName: order_status_history
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: previous_status
                  type: VARCHAR(20)
              - column:
                  name: new_status
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
              - column:
                  name: changed_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
              - column:
                  name: changed_by
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
              - column:
                  name: change_source
                  type: VARCHAR(30)
                  constraints:
                    nullable: false

        - addForeignKeyConstraint:
            baseTableName: order_status_history
            baseColumnNames: order_id
            constraintName: fk_order_status_history_order
            referencedTableName: orders
            referencedColumnNames: id

        - createIndex:
            tableName: order_status_history
            indexName: idx_order_status_history_order_time
            columns:
              - column:
                  name: order_id
              - column:
                  name: changed_at
~~~

This table records status transitions after the feature is enabled. Do not fabricate historical transition logs for the past if the legacy system lacks a reliable event log. If a baseline record is needed, clearly set `change_source = 'BASELINE'` and record the baseline capture timestamp; never backdate that timestamp as an actual historical transition time.

### Write Order and History in the Same Application Transaction

When an order transitions from PENDING to PAID, the application should:

1. Read the current status and validate whether the transition is legal.
2. Update `orders.status`.
3. Insert one row into `order_status_history`.
4. Commit both in the same transaction.

If updating orders succeeds but writing history fails, the transaction must roll back so no state change occurs without an audit record. Optimistic locking or a conditional update on the old status can prevent two concurrent requests from racing on the same transition.

Conceptual SQL logic example:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE id = :order_id
  AND status = 'PENDING';

-- Only insert history if exactly one order was updated.
INSERT INTO order_status_history (
    order_id,
    previous_status,
    new_status,
    changed_at,
    changed_by,
    change_source
) VALUES (
    :order_id,
    'PENDING',
    'PAID',
    CURRENT_TIMESTAMP,
    :actor,
    'API'
);

COMMIT;
~~~

This illustrates the flow; the application must check the UPDATE row count before executing the INSERT and handle invalid transitions. Do not run this snippet directly as a Liquibase migration, as it is per-request business logic.

## 10. Release 4.0: Add UNIQUE Constraint for order_no

Initially `order_no` was only NOT NULL without a unique constraint. Once the unique order number requirement is approved, existing data must be checked first:

~~~sql
SELECT order_no, COUNT(*) AS occurrences
FROM orders
GROUP BY order_no
HAVING COUNT(*) > 1;
~~~

If rows are returned, determine whether duplicates are true duplicates, imported records, or order numbers reused per tenant/merchant. Never delete or rename codes without business rules and a reference-update plan.

Once duplicates are resolved, the changeset adds the unique constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-unique-order-number
      author: commerce-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                  SELECT order_no
                  FROM orders
                  GROUP BY order_no
                  HAVING COUNT(*) > 1
              ) AS duplicate_order_numbers
      changes:
        - addUniqueConstraint:
            tableName: orders
            columnNames: order_no
            constraintName: uk_orders_order_no
~~~

The precondition blocks the migration if duplicates still exist at runtime. However, between the check and constraint creation, the application could still create duplicates if uncoordinated. Before release, deploy unique number generation logic and control writers; the database constraint is the final line of defense.

On large tables, creating a unique constraint may require an index build and locks depending on the DBMS. Evaluate an online strategy specific to your database engine, table size, and SLA. Never assume `addUniqueConstraint` always runs non-blocking.

## 11. Managing Changeset Order and Dependencies

The include order reflects dependencies:

~~~text
001-create-order-core
        |
        v
010-add-order-status-currency
        |
        v
011-backfill-order-status-currency
        |
        v
012-constrain-order-status-currency
        |
        v
013-default-order-status-currency
        |
        v
020-create-order-status-history
        |
        v
030-unique-order-number
~~~

For example:

- 011 depends on columns created by 010.
- 012 depends on the backfill in 011 completing.
- 020 depends on the orders table and status column.
- 030 depends on cleaned order_no data.

Do not rely solely on numeric IDs to infer dependencies. Liquibase executes in the order changelogs are loaded, including includes and filters. Always review the master changelog after adding new files.

Avoid having the same file included twice through both explicit `include` and `includeAll`. Check `contexts`/`labels`/`dbms` to ensure required changesets are selected in the right environments.

## 12. Changeset Immutability and Checksums

Once a changeset has run in a shared database, do not modify its content to reflect a new design. For example, do not edit `001-create-order-core` to add the status column after production has already run 001.

If you edit an old changeset:

- The checksum may no longer match DATABASECHANGELOG.
- Already-migrated environments and fresh environments may process the same changelog differently.
- Reconstructing schemas of older releases becomes difficult.
- Rollbacks and audits become hard to explain.

The right approach is to create a new changeset with a new ID. Released changelogs are migration history; subsequent changes must be represented as new steps.

A changeset's identity consists of ID, author, and changelog path (which may be affected by `logicalFilePath`). When backporting the same migration to another branch, keep the identity and contents intact if Liquibase should recognize it as the same change.

Do not use `clear-checksums` or directly edit `MD5SUM` to mask unexplained differences. Checksum mismatches must be investigated across files, paths, versions, and deployment history.

## 13. Testing Two Paths: Fresh Database and Existing Database

A multi-release migration design must test at least two paths:

### Path A: Completely Fresh Database

Provision an empty database and run the full master changelog up to the latest release. Confirm:

- All tables and constraints are created.
- Changesets are recorded in order.
- The final schema matches the design.
- The application starts up and completes order workflows.

### Path B: Upgrading from an Earlier Release

Provision a database using changelogs up to release 1.0, load representative data, then run releases 2.0, 2.1, 2.2, 3.0, and 4.0. Confirm:

- Status/currency backfills follow the rules.
- No legacy data is lost.
- Constraints are added only when preconditions pass.
- The history table works for new transitions.
- Duplicate `order_no` values are caught before the unique constraint.
- The application remains compatible during the transition phase.

Testing only on an empty database misses many legacy data bugs. Testing only an upgrade on a production snapshot does not prove fresh installation works either.

## 14. Verification Workflow with Liquibase CLI

With the master changelog configured, the basic workflow is:

~~~shell
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

After reviewing the SQL and confirming the target:

~~~shell
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

Exact syntax may vary depending on CLI installation, properties files, and Liquibase version. Each environment must use its approved URL, schema, credentials, and contexts/labels.

After `update`, reconcile DATABASECHANGELOG, schema metadata, and data assertions. `validate` checks changelog structure; `status` shows pending changesets; `update-sql` lets you review expected SQL. None of these commands replaces data verification and application behavior testing.

## 15. Inspecting DATABASECHANGELOG by Release

Example on PostgreSQL when metadata lives in `public`:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Each release should have an expected list of changesets. For example, after release 2.2, confirm changesets 001, 010, 011, 012, and 013 are recorded; changesets 020/030 may still be pending if unreleased.

Do not merely count rows. Verify exact ID/author/path/checksum and execution type. A changeset marked `MARK_RAN` does not mean its DDL executed; inspect preconditions and actual schema state.

If the same module deploys across multiple databases or tenants, verify each unit individually. Never use a single shared DATABASECHANGELOG to assume every tenant has reached a release.

## 16. Final Data Verification for the Order Schema

After release 4.0, key assertions include:

### No Missing status/currency

~~~sql
SELECT COUNT(*) AS invalid_order_metadata
FROM orders
WHERE status IS NULL
   OR currency IS NULL;
~~~

Expected result is 0.

### Status Within Allowed Set

~~~sql
SELECT status, COUNT(*)
FROM orders
GROUP BY status
ORDER BY status;
~~~

Compare the values against the business state machine. If an unlisted status appears, determine whether it is a valid new state or corrupted data.

### No Duplicate Order Numbers

~~~sql
SELECT order_no, COUNT(*)
FROM orders
GROUP BY order_no
HAVING COUNT(*) > 1;
~~~

Expect zero rows after the unique constraint is created.

### No Orphan Order Items

~~~sql
SELECT COUNT(*) AS orphan_items
FROM order_items oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL;
~~~

Expected result is 0.

### Consistent Total Amount

An assertion can compare `total_amount` with the sum of `quantity × unit_price` in `order_items`. Agree on rounding rules, currency, and taxes/fees before using the query as a criterion. Do not compare decimals using arbitrary rounding rules.

Assertions must run within the proper schema/tenant scope and be planned to avoid excessive load on production.

## 17. Application Compatibility Across Release Phases

A schema may exist in an intermediate state during a rolling deployment. For example:

| Phase | Schema | Old Application | New Application |
|---|---|---|---|
| Before 2.0 | No status/currency yet | Operational | Not deployed yet |
| After 2.0-expand | Both columns nullable | Still operational | Can read NULL and start dual-writing |
| During 2.1 | Backfill running | Must avoid writing incompatible data | Dual-read/dual-write |
| After 2.2-contract | Both columns NOT NULL | Only works if always providing values or with proper defaults | Operates on new schema |
| After 3.0 | History table exists | May not write history if feature is off | Writes status and history atomically |

Do not apply NOT NULL while old instances can still write NULL, unless defaults and semantics are proven valid. For breaking changes, use expand–migrate–contract and wait for all legacy consumers to retire before contracting.

Feature flags can help shift traffic, but they do not replace schema and data checks. Enabling a feature for a tenant that lacks the migration will cause runtime errors.

## 18. Rollback and Forward-Fix for Multi-Release Schemas

Rollback must be evaluated per changeset and newly generated data.

| Change | Reversibility | Risk |
|---|---|---|
| Create new table | Can drop table | Loss of data generated after release |
| Add nullable column | Can drop column | Loss of values written by application |
| Backfill status/currency | Can be hard to reverse | Prior values lost if not preserved |
| Apply NOT NULL | Can drop constraint | Does not fix invalid data |
| Create history table | Can drop table | Loss of audit history |
| Add unique constraint | Can drop constraint | May allow new duplicates |

If the new application has already written data to new columns, rolling back by dropping columns loses data. If the history table is already used for auditing, do not drop it simply because application code rolls back. A forward-fix is usually safer: create a new changeset to adjust schema or data while preserving newly created information.

Never edit an old changeset to "undo" a release. Create a new changeset for the next action, unless experimenting on an isolated, unreleased database.

## 19. Integrating with Spring Boot and Release Pipelines

In Spring Boot, Liquibase can run on application startup or via a dedicated CI/CD job. In production with multiple replicas, establish a clear single migration owner.

If the pipeline runs migrations separately, illustrative configuration:

~~~yaml
spring:
  liquibase:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
~~~

The application does not auto-run migrations in this profile; the pipeline owns executing updates. `ddl-auto: validate` only verifies Hibernate mappings and does not replace Liquibase validation or postflight SQL checks.

A release pipeline might look like:

~~~text
Build changelog artifact
        |
        v
Validate + test from empty database
        |
        v
Test upgrade from old release with data
        |
        v
Review update-sql + approval
        |
        v
Preflight target / backup / data
        |
        v
Liquibase update
        |
        v
Postflight history + schema + data
        |
        v
Deploy/enable application
        |
        v
Smoke test + observation
        |
        v
Record release evidence
~~~

With database-per-tenant or schema-per-tenant, a registry must track the state of each unit. Do not mark an entire release successful when only a canary tenant has passed.

## 20. Release-by-Release Practice Exercises

You can perform these exercises on a dedicated PostgreSQL learning database. Never run destructive commands in production.

### Exercise A — Release 1.0

1. Create the master changelog and changeset 001.
2. Run update on an empty database.
3. Verify the three tables, PKs, FKs, and indexes.
4. Create a customer, an order, and two order items.
5. Verify `total_amount` matches line item data.

Expected outcome: foundational schema builds from scratch and relational data is valid.

### Exercise B — Release 2.0/2.1

1. Add nullable status/currency.
2. Deploy code capable of reading NULL and dual-writing.
3. Seed legacy data with both NULL and non-NULL `paid_at`.
4. Run the backfill.
5. Verify status is mapped accurately.
6. Run assertions for NULLs and currency.

Expected outcome: all legacy orders receive appropriate values according to the agreed transformation rules.

### Exercise C — Release 2.2

1. Intentionally leave one order's status NULL in a test database.
2. Run the changeset containing `sqlCheck`.
3. Confirm Liquibase HALTs and the changeset is not recorded as succeeded.
4. Fix the test data.
5. Re-run after verifying state.
6. Verify NOT NULL and defaults.

Expected outcome: precondition blocks the constraint when data does not qualify.

### Exercise D — Release 3.0

1. Create the history table.
2. Write application logic updating order and history in the same transaction.
3. Test transitioning PENDING → PAID.
4. Intentionally cause the history insert to fail in a test database.
5. Confirm the orders update also rolls back.
6. Verify history order and contents.

Expected outcome: no order status changes without a corresponding history event.

### Exercise E — Release 4.0

1. Create two orders with duplicate `order_no` in a test database before adding the constraint.
2. Run the changeset with the precondition.
3. Confirm the migration halts.
4. Resolve duplicates per business rules.
5. Re-run and verify the unique constraint.
6. Attempt a duplicate INSERT and confirm the database rejects it.

Expected outcome: the unique constraint is created only after data satisfies the condition.

## 21. Lab Acceptance Criteria

The lab is considered complete when:

**Changelog**

- Master changelog includes files in the right order.
- Each changeset has a stable ID/author.
- Old changesets are not modified after deployment.
- Preconditions halt properly when data fails checks.
- DBMS-specific SQL is scoped and tested appropriately.

**Schema**

- customer, orders, order_items, and history table match definitions.
- PK/FK/index/unique constraints are accurate.
- status/currency reach final release nullability/default settings.
- No out-of-scope objects exist from incorrect includes/filters.

**Data**

- Status backfill from `paid_at` follows rules.
- Currency is populated from a reliable source.
- No unexpected NULLs or duplicates remain.
- No orphan order items exist.
- Totals are consistent under rounding rules.

**Operations**

- Update from an empty database succeeds.
- Upgrade from an earlier release with data succeeds.
- DATABASECHANGELOG/checksums match.
- Rollback/forward-fix is evaluated by data impact.
- Application remains compatible across expand/migrate/contract phases.
- Evidence and test results are stored with the release.

## 22. Common Errors and Remediation

| Error | Cause | Remediation |
|---|---|---|
| Adding NOT NULL fails | NULL rows remain or a writer still inserts NULL | Halt, backfill, and control writers first |
| Legacy currency filled incorrectly | False assumption that all orders were VND | Pull from authoritative currency source; avoid overwriting data |
| Backfill runs too long | Full-table update in one large transaction | Switch to checkpointed batches |
| History mismatches order status | Both operations not in the same transaction | Write order and event atomically in the application |
| Unique constraint fails | Duplicate `order_no` exists | Classify and resolve duplicates first |
| Checksum mismatch | Executed changeset edited or path changed | Restore content/identity and create a new changeset |
| Changeset did not run | Missing master changelog include or excluded by filter | Check root changelog, context/label/dbms |
| Rollback loses data | Dropping column/table that already holds new data | Prefer forward-fix or planned restore |
| Environment schema differs | Migration skipped or hotfix not backported | Reconcile DATABASECHANGELOG and schema per environment |
| App fails during rolling deploy | Contracted before old code was retired | Deploy expand, switch consumers, then contract |

## 23. Order Schema Release Checklist

- [ ] Customer/orders/order_items data model reviewed.
- [ ] Rules for total amount, status, and currency defined.
- [ ] Master changelog includes files in order without duplicates.
- [ ] Deployed changesets kept immutable.
- [ ] Release 2.0 adds nullable columns before backfill.
- [ ] Status/currency backfill has clear data source and conditions.
- [ ] Large tables use batches/checkpoints instead of long transactions.
- [ ] Precondition checks for NULLs before NOT NULL.
- [ ] Application compatible throughout transition phase.
- [ ] History table does not fabricate historical events.
- [ ] Order update and history insert share one application transaction.
- [ ] Duplicate `order_no` resolved before unique constraint.
- [ ] Tested from empty database and from earlier release with data.
- [ ] `update-sql` and target identity reviewed.
- [ ] DATABASECHANGELOG/checksums verified after update.
- [ ] Schema/data postflight passed.
- [ ] Rollback/forward-fix and backup/PITR evaluated.
- [ ] Release evidence and per-environment status recorded.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, designing an order schema across multiple releases combines data modeling, immutable changelogs, preconditions, backfills, checksums, history tracking, and operations. Each release should deliver a small, verifiable step forward; the application must remain compatible during transitions; legacy data must be migrated from trustworthy sources; and constraints should only be enforced once postconditions hold. By testing both fresh installs and upgrades over legacy data, teams can safely ship and maintain an auditable order schema across many application versions.
