# Cleaning Up Data Following Foreign Key Relationships Without Deleting Out-of-Scope Data

Cleaning up test data in a database must guarantee two outcomes: deleting all records owned by the test run and preserving every shared record or record belonging to another run. Foreign key relationships can cause parent deletions to be rejected, trigger cascading deletes of child records, or erase related data. If cleanup deletes solely by table name or overly broad predicates, it can corrupt another test's data.

In test operations, data originates from multiple sources: fixtures, seed scripts, data factories, test runs, shared tenants, and baseline data. Every record needs a way to determine ownership and cleanup scope. The foreign key graph dictates valid deletion order; metadata such as Run ID determines which records are eligible for deletion. Both pieces of information must be combined before executing `DELETE` statements.

This article explains how to inventory foreign key relationships, identify records belonging to a run, detect out-of-scope references, plan deletions in dependency order, use transactions, and verify outcomes. SQL examples focus on PostgreSQL; syntax and transaction guarantees should be adapted to your project's DBMS.

## 1. Goals and Principles of Safe Cleanup

A safe cleanup process must achieve the following goals:

- Affect only records belonging to the specified Run ID, tenant, or namespace.
- Identify all child tables and tables referencing target records.
- Delete child records before parent records under standard foreign key constraints.
- Preserve shared data and data from other runs.
- Detect out-of-scope references before deleting.
- Execute inside a transaction where supported by the DBMS and scope.
- Support full rollback when pre-commit checks fail.
- Log planned counts, actual counts, Run ID, and cleanup status.
- Be safely re-runnable without accidentally deleting unrelated data.

The core principle is **data ownership determines which records may be deleted; foreign key relationships determine deletion order**. Never infer ownership merely because one record references another.

For example, an order belonging to Run A may reference a shared product catalog entry. Cleanup is allowed to delete Run A's order and order lines, but must not delete the product simply because the order referenced it.

## 2. Understanding Foreign Key Relationships

A foreign key (FK) ensures values in a child table reference a valid key in a parent table.

Example:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES orders(id)
);
~~~

In this example:

- `customers` is the parent table for `orders`.
- `orders` is the child of `customers` and simultaneously the parent of `order_items`.
- `order_items` is the child of `orders`.

Deleting a customer may be rejected by the database if orders still reference that customer. Deleting an order may be rejected if order items still reference that order.

With non-cascading FKs, the normal deletion order is:

~~~text
order_items
     |
     v
   orders
     |
     v
 customers
~~~

Arrows in the diagram indicate cleanup dependency order: delete child tables first, then parent tables. This is the reverse of data creation order.

## 3. Distinguishing Ownership from Reference Relationships

A record may reference data it does not own. Examples:

| Record | Owner | Deletable by Run ID? |
|---|---|---|
| Test-created order | Run A | Yes, if all scope checks pass |
| Order items for Run A's order | Run A | Yes |
| Test payment for Run A's order | Run A | Yes, per policy |
| Run A's dedicated customer fixture | Run A | Yes, if no out-of-scope references remain |
| Shared product catalog | Shared catalog | No |
| Currency reference data | Shared reference | No |
| Run B's order | Run B | No |
| Audit record under retention | Audit system | Not automatically; per dedicated policy |

Do not treat all linked data as test-owned data. Cleanup must distinguish:

- **Owned data:** created and managed by a specific run.
- **Shared data:** used by multiple runs or the system.
- **Referenced data:** merely referenced, not owned by the run.
- **Retained data:** must be preserved under audit or investigation policies.
- **Unknown ownership:** owner cannot be determined; halt or flag for verification.

When ownership is unclear, the safe choice is not deleting that record.

## 4. Attaching Metadata to Define Scope

A reliable approach is attaching ownership identifiers to test-created data. Metadata can include:

- `run_id`: unique identifier for a test run.
- `test_case_id`: test case that created the record.
- `environment_id`: test environment.
- `tenant_id` or `namespace_id`: isolation scope.
- `created_by`: factory, fixture, or service that created the data.
- `created_at` and `expires_at`: creation and expiration timestamps.
- `data_classification`: private, shared, or retained data.
- `cleanup_policy`: delete, reset, archive, or preserve.

Example:

~~~sql
CREATE TABLE test_orders (
    id BIGINT PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL,
    test_case_id VARCHAR(100) NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

If business tables cannot add a `run_id` column, use a separate ownership mapping table:

~~~sql
CREATE TABLE test_resource_ownership (
    run_id VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id VARCHAR(200) NOT NULL,
    owner_test_case_id VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, resource_type, resource_id)
);
~~~

A mapping table records ownership across diverse resource types without altering business schemas. However, mappings must be written in the same transaction or have a recovery mechanism if data creation succeeds while ownership recording fails. When mapping is missing, cleanup must not guess ownership from IDs or timestamps.

## 5. Inventorying Foreign Keys Before Writing DELETE Statements

Before deleting, determine which tables reference target tables, the constraint names, linked columns, and `ON DELETE` rules.

In PostgreSQL, query metadata from `information_schema`:

~~~sql
SELECT
    tc.table_schema,
    tc.table_name AS child_table,
    kcu.column_name AS child_column,
    ccu.table_schema AS parent_schema,
    ccu.table_name AS parent_table,
    ccu.column_name AS parent_column,
    rc.delete_rule,
    tc.constraint_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_catalog = kcu.constraint_catalog
 AND tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
  ON tc.constraint_catalog = ccu.constraint_catalog
 AND tc.constraint_schema = ccu.constraint_schema
 AND tc.constraint_name = ccu.constraint_name
JOIN information_schema.referential_constraints AS rc
  ON tc.constraint_catalog = rc.constraint_catalog
 AND tc.constraint_schema = rc.constraint_schema
 AND tc.constraint_name = rc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND ccu.table_schema = 'public'
  AND ccu.table_name IN ('orders', 'customers')
ORDER BY parent_table, child_table, tc.constraint_name;
~~~

This query lists FKs whose parent table belongs to the specified list in the `public` schema. Adjust schemas, metadata permissions, and table names to fit your actual system. For composite foreign keys, results span multiple rows per column pair; preserve exact column ordering within the constraint.

Do not inspect FKs in only one schema if your system spans multiple schemas or extensions. Check every table and constraint that might reference target data.

## 6. Understanding ON DELETE Actions

FKs can declare actions when a parent record is deleted:

| Action | Meaning | Cleanup Considerations |
|---|---|---|
| NO ACTION | Enforces constraint at its check time | Can be deferred if the constraint is deferrable |
| RESTRICT | Rejects parent deletion while child references exist | Typically requires deleting children first |
| CASCADE | Automatically deletes children when parent is deleted | Safe only when all child rows fall inside allowed scope |
| SET NULL | Sets FK column in child rows to NULL | Can modify out-of-scope data |
| SET DEFAULT | Sets FK column to its default value | Verify default is valid and business-safe |

Never enable or alter `ON DELETE CASCADE` just to simplify cleanup. Cascades can wipe records belonging to other runs or shared data if child tables mix record owners.

When an existing constraint uses `CASCADE`, account for all records deleted indirectly. Inspect the entire cascade tree and verify ownership of every affected row before deleting a parent.

## 7. Building the Dependency Graph and Deletion Order

Tables and FK relationships can be modeled as a directed graph. For each FK, draw an edge from child table to parent table representing cleanup order: children must be processed before parents.

Example:

~~~text
payments --------+
                 |
order_items -----+----> orders ----> customers
                 |
shipments -------+
                 
orders ----------> products (shared)
~~~

In this diagram, `payments`, `order_items`, and `shipments` must be handled before `orders`. `orders` may reference `customers` and `products`; however, `products` is shared data and must not be deleted per run.

Ordering workflow:

1. Identify tables holding run-owned data.
2. Find all FKs referencing those tables.
3. Traverse multi-level child tables recursively.
4. Classify child tables by ownership and retention rules.
5. Compute a topological ordering for acyclic portions of the graph.
6. Mark shared or external reference tables to preserve untouched.
7. Verify no unprocessed child tables remain before deleting a parent.

A single table can simultaneously be a child of one table and a parent of another. Analyze the entire graph, not just direct relationships.

## 8. Detecting Cycles in Foreign Key Relationships

Some schemas contain cyclic relationships:

~~~text
employees.manager_id -> employees.id
orders.invoice_id -> invoices.id
invoices.order_id -> orders.id
~~~

With cycles, a simple topological deletion order across all tables is impossible. Evaluate:

- Whether constraints are `DEFERRABLE`.
- Whether an optional relationship can be cleared or set to `NULL` first.
- Whether an intermediate state can break the cycle.
- Whether records can be grouped into strongly connected components.
- Whether a domain-specific deletion order is needed.

In PostgreSQL, `DEFERRABLE` constraints can be deferred until the end of a transaction if configured to allow it. Example:

~~~sql
BEGIN;
SET CONSTRAINTS ALL DEFERRED;

-- Operations ordered according to schema and data state.

COMMIT;
~~~

`SET CONSTRAINTS ALL DEFERRED` applies only to deferrable constraints. It does not make non-deferrable FKs deferrable and does not allow committing constraint-violating states. Verify actual DDL before relying on it.

Never arbitrarily disable constraints or triggers to bypass cycles. Doing so can leave orphan data or break integrity guarantees.

## 9. Identifying Target Records by Run ID

Deletion predicates should rely on stable ownership identifiers. For example, a test run with ID `RUN-2026-042`:

~~~sql
SELECT id, run_id, customer_id, created_at
FROM orders
WHERE run_id = :run_id;
~~~

`:run_id` is an illustrative placeholder; bind parameter syntax depends on your driver or framework. Always use parameter binding rather than concatenating SQL strings from inputs.

Avoid ambiguous predicates such as:

~~~sql
DELETE FROM orders
WHERE created_at < now() - interval '1 day';
~~~

Time-based conditions can delete orders belonging to other users or runs. Timestamps should only assist search and auditing, never replace ownership.

Similarly, avoid relying on record name prefixes as the sole filter if prefixes can collide or appear in other environments.

## 10. Detecting Out-of-Scope Child Records

Before deleting a parent, verify no child records outside the run reference it.

Suppose `payments` contains `order_id` and `run_id`. Verification query:

~~~sql
SELECT p.id, p.run_id, p.order_id
FROM payments AS p
JOIN orders AS o ON o.id = p.order_id
WHERE o.run_id = :run_id
  AND p.run_id IS DISTINCT FROM :run_id;
~~~

If this query returns rows, an order belongs to the target run while a payment referencing it belongs to another run or has unknown ownership. Halt cleanup and investigate instead of automatically deleting either record.

Check `order_items`, `shipments`, `refunds`, `audit_events`, and every other child table similarly. If a child table lacks `run_id`, use the ownership mapping table or verified business rules to determine deletion eligibility.

A single parent can be referenced by children owned by multiple runs. Never delete a parent simply because some children belonging to the target run were deleted.

## 11. Planning and Previewing Before Deletion

Cleanup should support a preview phase reporting:

- Run ID and environment.
- Tables expected to be affected.
- Target record count per table.
- Dependent child record counts.
- Records preserved due to shared ownership or retention.
- Out-of-scope references.
- Constraints configured with cascade or set null.
- Tables with undetermined ownership.

Example counting orders for a run:

~~~sql
SELECT run_id, COUNT(*) AS order_count
FROM orders
WHERE run_id = :run_id
GROUP BY run_id;
~~~

Example counting order items belonging to orders of the run:

~~~sql
SELECT COUNT(*) AS item_count
FROM order_items AS oi
JOIN orders AS o ON o.id = oi.order_id
WHERE o.run_id = :run_id
  AND oi.run_id = :run_id;
~~~

Previewing does not replace transactions and locking. Between preview and deletion, another transaction could insert a new referencing record. Enforce concurrency safeguards during execution.

## 12. Executing Cleanup Inside a Transaction

For small- to medium-sized deletions, transactions allow full rollback if any step fails. General sequence:

1. Begin transaction.
2. Identify and appropriately lock the target record set.
3. Check for out-of-scope references.
4. Delete child tables in dependency order.
5. Delete parent tables.
6. Delete dedicated fixtures if no references remain.
7. Verify remaining counts and invariants.
8. Commit if all checks pass; otherwise roll back.

Never commit merely because `DELETE` statements raised no error. Confirm affected row counts match expectations and no unintended target data remains.

## 13. PostgreSQL Cleanup Example by Run ID

Suppose the schema has:

- `orders(run_id, customer_id, id)`
- `order_items(run_id, order_id, id)`
- `payments(run_id, order_id, id)`
- `customers(run_id, id)`

`customers` may be shared; only customers matching `run_id` with no remaining order references are eligible for deletion. The example below illustrates building a candidate set and deleting in order. Adjust table names, columns, and data types to match your schema.

~~~sql
BEGIN;

SET LOCAL lock_timeout = '3s';

CREATE TEMP TABLE candidate_orders (
    id BIGINT PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL
) ON COMMIT DROP;

INSERT INTO candidate_orders (id, run_id)
SELECT id, run_id
FROM orders
WHERE run_id = :run_id;

-- Lock parents to coordinate with concurrent referencing operations.
SELECT o.id
FROM orders AS o
JOIN candidate_orders AS c ON c.id = o.id
FOR UPDATE OF o;

-- Abort transaction if any child has another or unknown owner.
DO $cleanup_guard$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM payments AS p
        JOIN candidate_orders AS c ON c.id = p.order_id
        WHERE p.run_id IS DISTINCT FROM c.run_id
    ) THEN
        RAISE EXCEPTION 'Payment ownership conflict; rollback cleanup';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM order_items AS oi
        JOIN candidate_orders AS c ON c.id = oi.order_id
        WHERE oi.run_id IS DISTINCT FROM c.run_id
    ) THEN
        RAISE EXCEPTION 'Order item ownership conflict; rollback cleanup';
    END IF;
END;
$cleanup_guard$;

DELETE FROM payments AS p
USING candidate_orders AS c
WHERE p.order_id = c.id
  AND p.run_id = c.run_id;

DELETE FROM order_items AS oi
USING candidate_orders AS c
WHERE oi.order_id = c.id
  AND oi.run_id = c.run_id;

DELETE FROM orders AS o
USING candidate_orders AS c
WHERE o.id = c.id
  AND o.run_id = c.run_id;

-- Delete customers owned by the run only when no orders still reference them.
DELETE FROM customers AS cu
WHERE cu.run_id = :run_id
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = cu.id
  );

-- Check remaining target records before commit.
SELECT COUNT(*) AS remaining_orders
FROM orders
WHERE run_id = :run_id;

-- Caller must verify remaining_orders = 0 before COMMIT.

COMMIT;
~~~

This is an illustrative pattern, not a drop-in script for every schema. The `DO` block intentionally raises an exception when detecting a child owned by another run or with unknown ownership; the transaction enters an error state and the caller must roll back. The caller must also check `remaining_orders` equals zero before `COMMIT`; this guard can be moved into a stored procedure or orchestration code to prevent committing while target data remains.

The example lists only two child tables. Before using, inventory every FK referencing `orders`, including tables in other schemas, audit tables, or auxiliary tables without `run_id`, and add corresponding checks into the transaction.

`customers` are deleted only when matching `run_id` and having zero remaining order references. If `customers` are shared data or lack reliable ownership metadata, omit the customer `DELETE` step.

The example locks target `orders` rows before inspecting children. Re-evaluate the locking strategy based on isolation levels, FK types, and how writers create children in your actual system. Later sections detail concurrency limits to consider.

## 14. Do Not Rely on Cascades Instead of Ownership Checks

`ON DELETE CASCADE` can help when every child strictly shares the parent's lifecycle. In test systems, however, child tables sometimes mix records across runs, audits, or other business workflows.

For example, if deleting a customer cascades to delete all its orders, and some orders belong to Run B or shared test fixtures, Run A's cleanup can destroy out-of-scope data.

Before relying on cascades:

- List every constraint configured with `ON DELETE CASCADE`.
- Estimate indirect row deletion counts.
- Verify ownership of every affected row.
- Identify audit or retained data tables.
- Inspect triggers emitting side effects.
- Test on isolated data and verify row counts.
- Document cascades explicitly in cleanup reports.

When child table ownership is heterogeneous, use explicit scoped `DELETE` statements or redesign the schema so ownership is explicitly represented.

## 15. Soft Delete vs. Hard Delete

Two common deletion patterns exist:

- **Soft delete:** updates status flags like `deleted_at`, `is_deleted`, or lifecycle state.
- **Hard delete:** physically removes records from tables.

Soft delete preserves records for investigation, auditing, or recovery, though it complicates queries and unique constraints. FKs normally remain active since rows are not physically removed. Hard delete frees data outright but requires handling all dependent relationships.

In test environments, soft delete can be used when preserving failure evidence. However, define retention rules and a subsequent purge step. Never treat soft delete as complete cleanup if retained records still consume resources or affect later tests.

When using soft delete, verify:

- Application queries filter out deleted records.
- Unique constraints account for `deleted_at`.
- Whether FKs may still reference soft-deleted records.
- Whether restoration causes data conflicts.
- Whether the eventual purge follows FK ordering.

## 16. Distinguishing DELETE, TRUNCATE, and DROP

| Statement | Scope | Risks for Test Cleanup |
|---|---|---|
| `DELETE` | Deletes rows matching a predicate | Easily scoped by Run ID and transaction |
| `TRUNCATE` | Deletes all rows in a table; can affect multiple tables with `CASCADE` | Easily exceeds scope; unsafe when tables are shared across runs |
| `DROP TABLE` | Destroys table structure and data | Destructive schema change; not routine row cleanup |

Never use `TRUNCATE ... CASCADE` to clean up a single Run ID inside shared tables. PostgreSQL `TRUNCATE` operates at table scope and has no `WHERE` clause to restrict by Run ID. Use it only in dedicated databases or schemas fully owned by one test run with zero other consumers.

`DROP TABLE` is appropriate only when tearing down ephemeral schemas/databases created exclusively for a run, respecting environment lifecycle and ownership rules.

## 17. Transaction Isolation and Race Conditions

Transactions do not automatically eliminate every race condition. Another test run could insert a child record while cleanup is inspecting and deleting a parent.

Consider:

- Transaction isolation level.
- Row locks on parents and children.
- Consistent locking order to reduce deadlocks.
- Mechanisms blocking new writers from entering a namespace being cleaned up.
- Foreign key enforcement across all transactions.
- Bounded retries on deadlocks or serialization failures.
- Lock and statement timeouts.

In PostgreSQL, `SELECT ... FOR UPDATE` locks selected rows, yet locking a parent does not always block all concurrent child inserts under every scenario and isolation level. Exact behavior depends on FK implementation and transaction concurrency. Use advisory locks keyed by Run ID or run lifecycle states to coordinate workers.

A practical workflow transitions the run to `CLEANING` state, blocks new writers for that run, and then locks and deletes target records. Writers should check run state before writing.

## 18. Handling Deadlocks and Mid-Cleanup Failures

If a cleanup transaction encounters a deadlock, lock timeout, or constraint error:

1. Halt the current transaction.
2. Perform a full rollback.
3. Log Run ID, table, constraint, and failing statement.
4. Identify the competing transaction or worker.
5. Review locking order and deletion order.
6. Retry only when the error is recoverable and cleanup is idempotent.
7. Cap retry attempts and apply backoff.
8. Verify data state before the next run starts.

Never continue executing remaining statements after a critical cleanup step fails. Never bypass FK errors by disabling constraints without a subsequent integrity verification workflow.

If part of the data was removed outside the transaction (for instance, in another system or separate job), emit a cleanup report with `PARTIAL` status to coordinate controlled recovery or resumption.

## 19. Handling Multi-Level Data and Tables Without Run ID

Some business tables lack a `run_id` column, especially legacy or shared tables. Alternatives include:

- Ownership mapping table keyed by resource type and resource ID.
- Dedicated namespace or tenant per run.
- Parent table representing the test session, with child records referencing session ID.
- Factories recording an inventory of created IDs.
- Dedicated database/schema per run.
- Transaction-scoped fixtures when all operations stay within one database transaction.

If relying solely on an ID list in logs, verify inventory completeness and integrity. When record creation succeeds but inventory recording fails, records can become orphaned. Address this by writing data and ownership mappings inside the same transaction or maintaining a reconcilable resource registry.

Never infer ownership from consecutive IDs, nearby creation timestamps, or names containing "test". Such clues do not prove a record belongs to a specific run.

## 20. Protecting Shared Data and Audit Data

Certain tables must be preserved even when linked to tests:

- Shared reference data.
- Accounts or tenants used across multiple suites.
- Audit logs under retention.
- Events or messages retained for investigation.
- Records referenced by other tests.
- Data created by external systems.
- Data preserved due to a filed defect.

Cleanup policies should explicitly specify which tables may be deleted, which are reset-only, which must be archived, and which must remain untouched. If audit triggers exist, `DELETE` statements may generate new audit records; understand how those triggers behave and whether new audit records fall under cleanup retention.

Never delete audit records to hide cleanup activity. Cleanup evidence should show who or which job ran it, Run ID, timestamps, counts, and outcomes.

## 21. Idempotency and Re-Runnability of Cleanup

Cleanup must be idempotent: re-running it for the same Run ID after completion must neither alter another run's data nor throw unnecessary errors.

To achieve this:

- Every `DELETE` has explicit scope predicates.
- Avoid table-wide wipe commands.
- Record run status before and after cleanup.
- Verify remaining resources before committing.
- Handle cases where records were already deleted.
- Never delete parents when out-of-scope children still exist.
- Store deleted row count summaries.
- Use transactions or recoverable checkpoints.
- Never silently widen scope when inventory is missing.

If cleanup runs a second time and zero records remain for the Run ID, report `NO_OP` or `ALREADY_CLEAN`; do not treat that as an error. If records of unknown ownership remain, report `PARTIAL` or `BLOCKED` for investigation.

## 22. Batch Cleanup for Large Datasets

With millions of rows, deleting inside a single huge transaction can cause prolonged locks, heavy WAL growth, replication lag, or impact other workloads. Split deletions into batches using stable keys or timestamps while preserving scope predicates.

PostgreSQL example deleting child rows in batches against candidate parents:

~~~sql
WITH batch AS (
    SELECT oi.id
    FROM order_items AS oi
    JOIN candidate_orders AS c ON c.id = oi.order_id
    WHERE oi.run_id = :run_id
    ORDER BY oi.id
    LIMIT 500
)
DELETE FROM order_items AS oi
USING batch
WHERE oi.id = batch.id;
~~~

Repeat until zero rows remain. Verify every batch touches only the Run ID's data and maintains a checkpoint to resume after failure.

Batch cleanup may not be atomic across the entire dataset. Use lifecycle states such as `CLEANING`, `PARTIAL`, and `CLEANED` alongside per-batch reports. Do not let other tests reuse the namespace until cleanup finishes or an explicit disposition is made.

## 23. Post-Cleanup Verification

After deletion, confirm:

- No records matching the Run ID remain in target tables.
- No FK orphans exist.
- Shared/reference data remains intact.
- Other runs' records were untouched.
- Audit/retention policies were honored.
- Triggers and side effects produced no unexpected records.
- Connections and transactions are closed.
- Run metadata reflects accurate cleanup status.

Example orphan check on `order_items`:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items AS oi
LEFT JOIN orders AS o ON o.id = oi.order_id
WHERE o.id IS NULL;
~~~

When FKs are enabled and data is managed properly, this query typically returns zero rows. However, some systems disable constraints or load data outside normal controls; orphan checks catch those anomalies.

Count check by Run ID:

~~~sql
SELECT COUNT(*) AS remaining
FROM orders
WHERE run_id = :run_id;
~~~

Do not verify only that target counts equal zero. Spot-check IDs from other runs or shared fixtures to confirm they remain intact.

## 24. Example Cleanup Report

A cleanup report can contain:

~~~yaml
cleanup:
  run_id: RUN-2026-042
  environment_id: integration-03
  started_at: "2026-12-11T04:00:00Z"
  completed_at: "2026-12-11T04:00:08Z"
  status: CLEANED

  tables:
    payments:
      candidate: 12
      deleted: 12
    order_items:
      candidate: 34
      deleted: 34
    orders:
      candidate: 12
      deleted: 12
    customers:
      candidate: 3
      deleted: 2
      preserved: 1

  checks:
    external_references: PASS
    foreign_key_integrity: PASS
    shared_data_preserved: PASS
    other_run_data_preserved: PASS

  preserved:
    - resource_type: customer
      resource_id: C-SHARED-01
      reason: referenced_by_other_run
~~~

This is illustrative data. Real reports should capture job ID, actor, commit or script version, transaction outcome, and log links. Never store sensitive payloads in reports.

When records are preserved, document the reason and owner. `CLEANED` applies only when every in-scope resource has been processed per policy; if in-scope records remain unprocessed, use `PARTIAL` or an equivalent status.

## 25. Pre-, During-, and Post-Cleanup Checklist

~~~markdown
# Foreign-key-aware test data cleanup checklist

## Scope and ownership
- [ ] Run ID, tenant, or namespace is identified
- [ ] Every target record has an owner or ownership mapping
- [ ] Shared, referenced, retained, and unknown data are classified
- [ ] Timestamps or ID prefixes are never used as sole ownership proof

## Foreign-key inventory
- [ ] FKs inventoried across all relevant schemas
- [ ] Child/parent relationships and delete rules identified
- [ ] Composite FKs and constraint cycles checked
- [ ] Cascades, triggers, and audit side effects checked
- [ ] Child-before-parent deletion order planned

## Before delete
- [ ] Per-table row counts previewed
- [ ] Out-of-scope child references checked
- [ ] Shared and other-run data identified
- [ ] Locks or mechanisms blocking new writers in place
- [ ] SQL uses bind parameters and explicit scope conditions

## Execution
- [ ] Transaction or batch checkpoints defined
- [ ] FK, deadlock, and timeout errors have rollback handling
- [ ] Errors are never ignored and constraints are never arbitrarily disabled
- [ ] TRUNCATE/DROP are never used on shared tables
- [ ] Cascades are controlled according to ownership

## After cleanup
- [ ] Zero target records remain for the Run ID
- [ ] Zero FK orphans exist
- [ ] Shared and other-run data remain intact
- [ ] Audit and retained data preserved per policy
- [ ] Cleanup report includes counts, owners, timestamps, and status
- [ ] Cleanup is safe to re-run
~~~

Checklists must be tailored to your project's engine, schema, and data policies. For multi-database systems or message-broker side effects, add non-transactional verification steps.

## 26. Maintaining Cleanup Quality in CI/CD

Cleanup should be a managed stage of the test run lifecycle. Pipelines should:

- Generate a unique Run ID and attach ownership metadata during seeding.
- Persist an inventory of created resources.
- Block new writers once a run enters cleanup state.
- Compute deletion order from the inventoried dependency graph.
- Check for out-of-scope references before deleting.
- Execute cleanup in transactions or checkpointed batches.
- Write cleanup reports and run integrity checks.
- Run orphan sweepers for leftover resources, deleting only once ownership is verified.
- Preserve data flagged by defects or retention policies.
- Alert on `PARTIAL`, `BLOCKED`, or anomalous row counts.

Operational metrics can include cleanup duration, row counts per table, cleanup success rate, discovered orphans, FK conflict counts, rollback counts, preserved record counts, and incidents affecting other runs.

Whenever schemas change, update inventories and cleanup tests alongside migrations. Adding a new FK can break legacy cleanup workflows or invalidate deletion order. CI should include checks detecting new child tables missing from the cleanup plan.

## 27. Concluding Principles

Safe foreign-key-aware cleanup combines two layers of control: accurate ownership identification and adherence to the dependency graph. Run IDs or ownership mappings restrict which records can be touched. FK inventories identify children, parents, cascades, constraint cycles, and deletion order. Previews, transactions, locks, rollbacks, and post-checks catch anomalies before out-of-scope data is harmed.

Never delete a record simply because it is linked to test data. Shared, retained, external, or unknown-owner records must be preserved until justified. Never use cascade, truncate, or drop as shortcuts for cleaning shared tables.

Maintain the control chain **Run ID -> ownership inventory -> FK graph -> external-reference check -> delete plan -> transaction/batch -> integrity verification -> cleanup report**. When this chain is automated and traceable, test environments stay clean while preserving shared data and data from other runs.
