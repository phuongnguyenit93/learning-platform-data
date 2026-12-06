# Adding New Constraints When Legacy Data Does Not Conform

## 1. A Business-Valid Schema Change Can Still Fail to Deploy

A Java application once allowed orders without a customer, negative totals from test entries, and free-form statuses such as `ARCHIVED`. After operating for a while, the team decides to enforce new rules:

- Every order must have a valid customer.
- The total amount cannot be negative and cannot be null.
- Status must belong only to the set `NEW`, `PAID`, `CANCELLED`.
- Customer emails, when provided, must not duplicate after normalizing per business rules.

Designing constraints on an empty table is easy. Difficulty arises when **the table already holds historical data violating the rules** and the application continuously reads/writes. An `ALTER TABLE` command may immediately fail on bad legacy rows, hold table locks long, break old application writes, or create a window where two deployments interpret data differently.

In the **Data Evolution** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the objective is learning how to transition **a schema with live data** to **a stronger set of invariants** while preserving data, transactions, and operability. Examples use PostgreSQL and Java/JDBC; syntax, DDL locks, and online execution capabilities must be checked against the target DBMS/version.

> **Principle:** Never treat adding a constraint as an isolated single operation. It is a **process of transitioning data state and write contracts** comprising inventorying, blocking new errors, fixing legacy data, verifying, and only then finalizing the constraint.

## 2. What Do Constraints Protect, and Which Are Hard to Add?

| Constraint Type | Meaning | Legacy Data Commonly Causing Obstacles |
| --- | --- | --- |
| `NOT NULL` | Column requires a value | Rows containing `NULL` |
| `CHECK` | Boolean expression data must satisfy | Negative amounts, obsolete statuses, invalid multi-column relationships |
| `FOREIGN KEY` | Referenced value must have a matching parent record, unless null is permitted | **Orphan rows**: customer IDs already deleted or never existed |
| `UNIQUE` / unique index | Business key must not duplicate within the defined scope | Duplicate emails/order numbers, differing only by casing or whitespace |
| `PRIMARY KEY` | Unique and non-null identity | Missing or duplicate IDs |
| Exclusion constraint / specialized constraints | Prevents certain overlapping relations, e.g., booking time slots | Already overlapping intervals |

Not all constraints are created and verified identically. **PostgreSQL supports `NOT VALID` for `CHECK` and `FOREIGN KEY`**, allowing a constraint to be added without scanning to prove all old data is valid upfront. Afterward, `VALIDATE CONSTRAINT` checks historical data. Do not assume `UNIQUE` or `PRIMARY KEY` can be added using the exact same `NOT VALID` syntax.

An easily overlooked pitfall is **SQL three-valued logic**. With:

```sql
CHECK (total >= 0)
```

a value `total = NULL` evaluates to `UNKNOWN`, and PostgreSQL `CHECK` does not treat `UNKNOWN` as a violation. If the goal is **non-null and non-negative**, combine `NOT NULL` with `CHECK (total >= 0)`, or during transition use:

```sql
CHECK (total IS NOT NULL AND total >= 0)
```

Data rules must be stated precisely, not just written as expressions that look right at a glance.

## 3. Running Example: Legacy Table Containing Three Bad Data Patterns

The following SQL creates a **test dataset** on PostgreSQL. Table names start with `demo_` to avoid confusion with production data.

```sql
CREATE TABLE demo_customers (
    id BIGINT PRIMARY KEY,
    email TEXT
);

CREATE TABLE demo_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    status TEXT,
    total NUMERIC(12, 2)
);

INSERT INTO demo_customers(id, email) VALUES
    (1, 'alice@example.com'),
    (2, 'ALICE@example.com'),
    (3, NULL);

INSERT INTO demo_orders(id, customer_id, status, total) VALUES
    (101, 1,   'NEW',      100.00),
    (102, 999, 'ARCHIVED', -20.00),
    (103, NULL, NULL,         0.00),
    (104, 2,   'PAID',      30.00);
```

Existing problems:

1. Order `102` references `customer_id = 999`, yet customer `999` does not exist.
2. Order `102` has status `ARCHIVED` outside the new set and a negative total.
3. Order `103` has no customer and no status.
4. Emails of customers `1` and `2` differ in letter casing yet match under `lower(email)`.

If you immediately add a regular foreign key, `NOT NULL`, `CHECK`, or corresponding unique index, constraint creation will fail because of **existing data**. If this migration accidentally runs during service startup, the whole deployment may fail to start.

## 4. First Step: Inventory Using Measurable Queries

Before fixing data, know **how many bad rows exist**, which categories they fall into, and whether their causes can be traced. Do not just inspect a few sample rows.

### Rows Missing Information or Violating Conditions

```sql
SELECT id, customer_id, status, total
FROM demo_orders
WHERE customer_id IS NULL
   OR status IS NULL
   OR status NOT IN ('NEW', 'PAID', 'CANCELLED')
   OR total IS NULL
   OR total < 0
ORDER BY id;
```

### Rows Referencing Non-Existent Customers

```sql
SELECT o.id, o.customer_id
FROM demo_orders AS o
LEFT JOIN demo_customers AS c
       ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL
ORDER BY o.id;
```

`NULL` in `customer_id` violates the mandatory-customer policy, whereas a **non-null value with no matching customer** violates the foreign key. Count both conditions separately because recovery methods may differ.

### Duplicate Emails Under Chosen Normalization

```sql
SELECT lower(btrim(email)) AS normalized_email,
       COUNT(*) AS duplicates,
       array_agg(id ORDER BY id) AS customer_ids
FROM demo_customers
WHERE email IS NOT NULL
  AND btrim(email) <> ''
GROUP BY lower(btrim(email))
HAVING COUNT(*) > 1
ORDER BY duplicates DESC, normalized_email;
```

The `lower(btrim(email))` function is only an **example normalization rule**, not the universally right email-identity algorithm for every system. Casing, Unicode, whitespace, collation, and account policies must be defined by business rules before merging or deduplicating.

### Pre-Migration Report

Record row counts per error type, total rows, affected keys, and query timestamp. Some rows can violate **multiple rules simultaneously**, so summing counts across groups does not necessarily equal the distinct number of rows needing fixes.

If the table is actively receiving writes, inventory results are only a **point-in-time snapshot**. Subsequent new writes can introduce more bad data unless blocked; therefore, a single pre-scan is not proof a migration will succeed during real deployment.

## 5. Define Legacy Data Remediation Policy Before Running `UPDATE`

Not all invalid data has a single right fix. For instance, order `102` referencing customer `999` could be:

- A data-entry mistake whose reconciliation info confirms the right customer is `1`.
- An accidentally deleted customer needing restoration.
- An order from a legacy system needing attachment to a special customer record per policy.
- A test record that should not exist in production, removable only through an approved procedure.

**Never blindly attach every orphan order to a "default customer"** just to pass a foreign key if that corrupts ownership, invoices, or transaction history. Likewise, never blindly change negative totals to 0 on real financial data without reconciliation.

A decision table prevents reckless fixes:

| Legacy Error | Potentially Valid Options | What Requires Approval/Reconciliation |
| --- | --- | --- |
| Non-existent `customer_id` | Restore customer, remap from source data, quarantine record | Ownership and business history |
| `customer_id IS NULL` | Trace customer from order reference; supply accurate link | Never guess from similar names/emails |
| `status` outside new set | Map legacy status to new status or add a valid business status | Meaning of each status in workflow |
| `total < 0` | Split into refund/credit, fix entry error, retain distinct business structure | Ledger, tax, payment reconciliation |
| Duplicate emails | Controlled account merge, select verified new contact email | Access permissions and data belonging to each account |

For the **single test dataset** in section 3, assuming sample fix decisions were verified, we can illustrate:

```sql
-- ONLY for demo data after verifying corresponding fixes.
UPDATE demo_orders
SET customer_id = 1, status = 'NEW', total = 0.00
WHERE id = 102;

UPDATE demo_orders
SET customer_id = 1, status = 'NEW'
WHERE id = 103;

UPDATE demo_customers
SET email = 'bob@example.com'
WHERE id = 2;
```

This is **not a production cleanup script**. On real data, require reliable source mappings, audit logs, expected update counts, verification capability, and a recovery plan if mappings are wrong.

## 6. Strategy: Expand → Block Bad Writes → Backfill → Validate → Contract

A multi-phase roadmap avoids halting the entire system:

```mermaid
flowchart TD
    A["Inventory old data, classify errors"] --> B["Agree on invariants + rollback plan"]
    B --> C["Deploy compatible app, stop producing new errors"]
    C --> D["Add CHECK / FK NOT VALID if suitable"]
    D --> E["Batched backfill, audit and reconciliation"]
    E --> F["VALIDATE CONSTRAINT, build unique index"]
    F --> G["Enable NOT NULL / final constraints"]
    G --> H["Observe, remove old write paths, clean temporary structures"]
```

| Phase | Legacy Data | New Writes | Stage-Transition Criterion |
| --- | --- | --- | --- |
| **Inventory/design** | May still be invalid | May still create errors unless blocked | Scope report and remediation policy ready |
| **Expand** | Not yet fully fixed | New app accepts intermediate schema | Suitable write path exists and old version stays compatible |
| **Block bad writes** | Bad legacy rows still exist | `NOT VALID` constraint starts checking new writes, or authoritative write mechanism does | New errors stop occurring |
| **Backfill** | Fixed in batches | Writes proceed under new rules | Legacy violation count drops to 0 |
| **Validate** | Checked across whole DB | Continues being checked by constraints | Validation/index build succeeds |
| **Contract** | Only valid data remains | All app versions understand new contract | `NOT NULL` can be enabled; old paths simplified |

The exact order can vary. For example, not every system tolerates adding `CHECK NOT VALID` immediately if old workers frequently **UPDATE unfixed legacy rows**: PostgreSQL checks constraints on the updated row and may reject it even if the worker only intended to modify another column. Therefore test old-app compatibility and choose cleanup or write-path migration ordering thoughtfully rather than mechanically applying a fixed sequence.

**The purpose of `NOT VALID` is not "allowing all bad data to keep being written".** It allows skipping the **validation scan of existing data at constraint-creation time**, while new INSERTs/UPDATEs obey that constraint.

## 7. Adding `CHECK` with `NOT VALID` in PostgreSQL

We want every row to have non-null, non-negative totals; valid non-null statuses; and non-null customers.

On the **uncleaned** demo table, add `CHECK` constraints:

```sql
ALTER TABLE demo_orders
ADD CONSTRAINT ck_demo_orders_total_valid
CHECK (total IS NOT NULL AND total >= 0) NOT VALID;

ALTER TABLE demo_orders
ADD CONSTRAINT ck_demo_orders_status_valid
CHECK (
    status IS NOT NULL
    AND status IN ('NEW', 'PAID', 'CANCELLED')
) NOT VALID;

ALTER TABLE demo_orders
ADD CONSTRAINT ck_demo_orders_customer_present
CHECK (customer_id IS NOT NULL) NOT VALID;
```

Old rows 102 and 103 remain in the table after adding the constraints because PostgreSQL **has not verified all historical data yet**. However, any new `INSERT` or `UPDATE` producing a violating row is rejected by the DB. When updating a bad legacy row, ensure **the row after UPDATE satisfies every active CHECK**, or plan transition ordering before deploying constraints.

### Validate After Data Is Fixed

After backfill, run:

```sql
ALTER TABLE demo_orders VALIDATE CONSTRAINT ck_demo_orders_total_valid;
ALTER TABLE demo_orders VALIDATE CONSTRAINT ck_demo_orders_status_valid;
ALTER TABLE demo_orders VALIDATE CONSTRAINT ck_demo_orders_customer_present;
```

If any bad rows remain, the corresponding validate statement **fails** and the constraint stays unvalidated. Fix the data or clarify policy; never "ignore the error" and assume the table meets the new contract.

In PostgreSQL, `CHECK` validation may scan the table. It usually uses a less restrictive lock mode than some direct structural changes and may allow concurrent writes, yet **it is neither free nor completely lockless**. I/O load, CPU, lock waits, and PostgreSQL version must still be assessed on large tables.

### Checking Validation Status

```sql
SELECT conname, contype, convalidated
FROM pg_constraint
WHERE conrelid = 'demo_orders'::regclass
ORDER BY conname;
```

`convalidated = false` indicates the constraint has not been verified across all historical data. Do not treat "the constraint name appears in the catalog" as proof every row is valid.

## 8. Adding `FOREIGN KEY` While Orphan Rows Exist

Running directly:

```sql
ALTER TABLE demo_orders
ADD CONSTRAINT fk_demo_orders_customer
FOREIGN KEY (customer_id)
REFERENCES demo_customers(id);
```

forces the database to check old data and hit `customer_id = 999` with no matching parent record. In PostgreSQL you can use:

```sql
ALTER TABLE demo_orders
ADD CONSTRAINT fk_demo_orders_customer
FOREIGN KEY (customer_id)
REFERENCES demo_customers(id)
NOT VALID;
```

Thus adding the constraint **does not require resolving all orphans before the DDL statement**. New writes must still obey the constraint. Once old data is fixed:

```sql
ALTER TABLE demo_orders
VALIDATE CONSTRAINT fk_demo_orders_customer;
```

A standard foreign key permits `NULL` in the referencing column unless a separate `NOT NULL` exists. Therefore **validating an FK does not prove every order has a customer**; `CHECK (customer_id IS NOT NULL)` or `NOT NULL` is still required.

Note on the referenced table: `demo_customers(id)` must have an appropriate unique/primary key for the FK to reference. Conversely, PostgreSQL **does not automatically create an index on `demo_orders.customer_id` just because an FK was added**; on large tables, an index on the referencing side is often helpful for joins and parent updates/deletes, though workload and write overhead must be evaluated.

Example:

```sql
-- PostgreSQL: run separately outside an explicit transaction block.
CREATE INDEX CONCURRENTLY ix_demo_orders_customer_id
ON demo_orders(customer_id);
```

An index does not fix orphans. It only makes queries and certain relationship checks/maintenance more efficient.

## 9. Enabling `NOT NULL` When the Table Previously Held `NULL`

Switching directly:

```sql
ALTER TABLE demo_orders
ALTER COLUMN customer_id SET NOT NULL;
```

fails if null rows remain, and on large tables can require substantial data checks and DDL locks.

A sensible path on PostgreSQL:

1. Align on the non-null rule and update applications not to write new nulls.
2. Add `CHECK (customer_id IS NOT NULL) NOT VALID` to block bad write paths, after assessing compatibility with legacy UPDATEs.
3. Backfill null rows using **verified** data.
4. Run `VALIDATE CONSTRAINT` for that non-null CHECK.
5. Alter columns to `NOT NULL` at an appropriate time and keep/drop temporary CHECKs per plan.

```sql
-- Only after ck_demo_orders_customer_present is VALIDATEd.
ALTER TABLE demo_orders ALTER COLUMN customer_id SET NOT NULL;
ALTER TABLE demo_orders ALTER COLUMN status SET NOT NULL;
ALTER TABLE demo_orders ALTER COLUMN total SET NOT NULL;
```

These three example commands rely on the CHECKs validated in section 7. Some PostgreSQL versions can use a validated CHECK to skip rescanning the entire table during `SET NOT NULL`, yet **DDL still acquires appropriate locks** and exact behavior depends on version/proof expressions. Do not promote this trick as "completely zero-lock".

Once a column has `NOT NULL`, consider removing the `IS NOT NULL`-only CHECK if no reason remains to keep it, while **never accidentally deleting business rules** such as `total >= 0` or valid status sets. Inspect the schema and migration before dropping.

## 10. `UNIQUE` Is a Different Problem: Detect Duplicates and Build Indexes Concurrently

Unlike `CHECK` and `FOREIGN KEY`, PostgreSQL does not support an identical "add `UNIQUE NOT VALID` then validate" pattern. On large tables needing to avoid long write blocks, one option is **`CREATE UNIQUE INDEX CONCURRENTLY`** after cleaning data and blocking new duplicate generation.

Business rule example: emails, **when present and non-empty**, must be unique by `lower(btrim(email))` in the demo table.

### Check Duplicates First

```sql
SELECT lower(btrim(email)) AS normalized_email,
       COUNT(*) AS count_rows
FROM demo_customers
WHERE email IS NOT NULL
  AND btrim(email) <> ''
GROUP BY lower(btrim(email))
HAVING COUNT(*) > 1;
```

If results remain, resolve per business policy (keep verified email, controlled account merge, etc.). **Do not automatically append numeric suffixes** to real emails just to pass a unique constraint; that can corrupt identities, notifications, or access control.

### Create a Unique Index Online in PostgreSQL

```sql
-- Run once duplicate data is resolved
-- and new write paths can no longer produce duplicates.
CREATE UNIQUE INDEX CONCURRENTLY uq_demo_customers_email_normalized
ON demo_customers (lower(btrim(email)))
WHERE email IS NOT NULL
  AND btrim(email) <> '';
```

This is a **predicated unique expression index**: it blocks non-empty emails with matching normalized values; `NULL` and whitespace-only strings **are excluded from this index's uniqueness scope**. If email is required to be valid and non-null, add separate non-null/non-blank rules.

Constraints to remember:

- PostgreSQL's `CREATE INDEX CONCURRENTLY` **cannot run inside an explicit transaction block**. The migration tool must configure this step outside transactions.
- The command can take time, consume significant resources, and wait on long transactions; "CONCURRENTLY" **does not mean zero workload impact**.
- If a new duplicate write occurs while the index builds, the build can fail. Prevent duplicate creation across authoritative write paths rather than relying on a single prior scan.
- When concurrent unique index creation fails, PostgreSQL may leave an **invalid index**. Inspect catalogs and clean up properly before retrying; during certain phases a building index may already participate in uniqueness checks.
- An expression or partial unique index like the one above **cannot simply be turned into a table `UNIQUE` constraint via `ADD CONSTRAINT ... USING INDEX`**. A unique index can still enforce the chosen data rule on its own; if a table constraint is strictly required under another structure, design suitable columns/keys.

Check index status:

```sql
SELECT cls.relname AS index_name,
       idx.indisvalid,
       idx.indisready
FROM pg_index AS idx
JOIN pg_class AS cls ON cls.oid = idx.indexrelid
WHERE cls.relname = 'uq_demo_customers_email_normalized';
```

If the index is invalid, do not treat the migration as successful. Investigate the error and plan a `DROP INDEX CONCURRENTLY` and rebuild in an appropriate window; coordinate these steps with change management and prevent the app from assuming uniqueness is enforced while the index is unready.

## 11. Blocking New Bad Data: Old App Versions Are Part of the Problem

Suppose the new service validates `status` in `NEW/PAID/CANCELLED`, yet an old batch job still sends `ARCHIVED`. After adding `CHECK`, the old batch job hits constraint errors. If the job retries infinitely, the system can overload and fall behind on processing.

**Deploying validation in one new API alone is not enough** when multiple write paths exist:

- REST APIs and instances undergoing rolling deployment.
- Message queue consumers, schedulers, CSV imports, ETL jobs.
- Operational scripts and actions from admin tools.
- Stored procedures, triggers, or other services writing to the same table.

Before enabling constraints, inventory **every writer** that could be affected. During overlapping version deployments, the intermediate schema must accept valid writes from both old and new versions, or you must have a clear traffic-cutover/feature-flag/legacy-drain plan.

| Risk | Deployment Symptom | Mitigation |
| --- | --- | --- |
| Old writer produces invalid status | Spike in SQLSTATE `23514` | Deploy compatible writers first; monitor errors per service |
| Job edits another field on bad legacy row | `UPDATE` rejected by `CHECK NOT VALID` | Clean rows first, adjust write paths, or schedule appropriately |
| Two requests concurrently create duplicate normalized emails | Unique index build fails or one request is rejected | Coordinate identity at write point and handle conflicts cleanly |
| Rolling deploy reads/writes differing schemas | Missing-column, bad-enum, or payload errors | Expand first; support both forms during transition |
| Backfill contends with business transactions | Lock waits, deadlocks, or overwritten data | Small batches, versioned conditions, conflict checks |

**Database constraints are the final line of defense**, yet proper rollout does not mean halting all writes instantly. Choose timing and enforcement mechanisms so the app keeps operating throughout the migration.

## 12. Batched Backfill: Large Datasets with Concurrent Writes

On multi-million-row tables, a single `UPDATE` transaction touching all rows holds locks long, produces massive WAL, stresses replication, increases bloat, and complicates recovery. Design **small, checkpointed, safely rerunnable batches**.

### Separate Detection from Fix Decisions

Example query fetching a batch of bad legacy rows to **investigate** and lock during processing:

```sql
BEGIN;

SELECT o.id, o.customer_id, o.status, o.total
FROM demo_orders AS o
WHERE o.customer_id IS NULL
   OR o.status IS NULL
   OR o.status NOT IN ('NEW', 'PAID', 'CANCELLED')
   OR o.total IS NULL
   OR o.total < 0
   OR (
       o.customer_id IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM demo_customers AS c
           WHERE c.id = o.customer_id
       )
   )
ORDER BY o.id
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- Look up fix decisions from a trusted data source.
-- UPDATE each verified row inside this same transaction.
COMMIT;
```

`SKIP LOCKED` helps parallel backfill workers avoid waiting on rows locked by other workers, yet returns a batch that is **not a complete consistent snapshot of all bad data**; it is a batch-claiming mechanism, not an accurate total violation counter. Repeat until final verification scans show zero remaining violations.

Never hold a transaction open for minutes waiting for human approval. On real data, prepare a **confirmed remediation decision table** beforehand and execute fast batched backfills inside transactions. Track per batch: rows selected, rows updated, rows failed, and reasons.

### Update Only When State Still Matches

Suppose fixing one legacy status has been approved:

```sql
UPDATE demo_orders
SET status = 'CANCELLED'
WHERE id = :order_id
  AND status = 'ARCHIVED';
```

The `AND status = 'ARCHIVED'` condition avoids overwriting a status already modified by another application while the batch ran. For multi-field updates, use `version`, compare original state, or lock within transactions to prevent **lost updates**. Record affected row counts; `0` may mean the row was already fixed or input no longer matches—do not retry infinitely.

**Warning with `CHECK NOT VALID`:** if the same row still violates another CHECK, an `UPDATE` fixing only `status` can still be rejected. **Fix all violating columns in the same UPDATE** or sequence constraint additions and backfills compatibly.

### Idempotency of Backfills

Rerunning a batch must not duplicate side effects. For instance:

- Do not send emails every time a row is reprocessed.
- Do not create extra orders when only fixing a customer link.
- Do not adjust totals by additive increments on every retry.
- Store mapping audits and processing checkpoints to verify old→new transitions.

Do not report success merely because all batches threw no errors. **Rescan all invariants** or have the DB validate constraints to prove zero violations remain.

## 13. DDL Impact on Locks and Availability

An "online migration" plan can still stall an application if DDL waits on a lock and blocks subsequent requests behind it. The following table summarizes PostgreSQL tendencies; **exact lock levels depend on command and version**.

| Operation | Operational Risk | Mitigation |
| --- | --- | --- |
| `ADD CHECK ... NOT VALID` | Needs DDL lock for metadata update; may wait behind long transactions | Short command, lock timeout, audit old writers |
| `VALIDATE CONSTRAINT` | Scans data; causes I/O, CPU, lock waits even if concurrent DML usually proceeds | Schedule appropriately, monitor resources |
| `ALTER COLUMN SET NOT NULL` | May scan table and acquire strong lock; depends on proven CHECK and version | Validate CHECK first, benchmark on production-like data |
| `CREATE UNIQUE INDEX CONCURRENTLY` | Multiple scans, write contention, can leave invalid index | Check duplicates, eliminate bad writers, monitor build |
| Multi-row backfill | WAL, bloat, replica lag, row locks | Small batches, rate limiting, checkpoints |
| `DROP` old structures | Breaks running app versions | Contract only after all readers/writers switched |

Example lock wait timeout for a short DDL step:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';

ALTER TABLE demo_orders
ADD CONSTRAINT ck_demo_orders_id_positive
CHECK (id > 0) NOT VALID;

COMMIT;
```

This is a **separate illustrative constraint** demonstrating how to bound lock waits. It does not replace the business constraints in earlier sections. If the lock is not acquired in time, the command fails and the transaction must roll back; deployment tooling should report clearly instead of silently continuing.

Do not set overly short timeouts mechanically: lock timeout must match load, service objectives, and deployment schedules. `statement_timeout`, validation runtime, and lock timeout are distinct limits. Monitor active transactions, lock waits, index build progress, throughput, WAL, and replica lag during migrations.

## 14. Java/JDBC Layer When New Constraints Take Effect

Application validation gives user-friendly errors, yet **never replaces database constraints** under concurrency or alternate write paths. Example repository inserting valid orders into the new schema:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(
            long orderId, long customerId, String status, BigDecimal total)
            throws SQLException {
        if (orderId <= 0 || customerId <= 0 || total == null
                || total.signum() < 0
                || !("NEW".equals(status) || "PAID".equals(status)
                || "CANCELLED".equals(status))) {
            throw new IllegalArgumentException("Invalid order data");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO demo_orders " +
                    "(id, customer_id, status, total) VALUES (?, ?, ?, ?)")) {
                statement.setLong(1, orderId);
                statement.setLong(2, customerId);
                statement.setString(3, status);
                statement.setBigDecimal(4, total);
                statement.executeUpdate();
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

The snippet validates inputs in Java, binds values via `PreparedStatement`, and rolls back on failure. Still, it can receive DB errors:

| PostgreSQL SQLSTATE | Situation | Handling Rule |
| --- | --- | --- |
| `23502` | `NOT NULL` violation | Find write path omitting field; usually fix input or code |
| `23514` | `CHECK` violation | Inspect constraint name, cross-check business invariant |
| `23503` | `FOREIGN KEY` violation | Parent missing, concurrently deleted, or wrong scope |
| `23505` | `UNIQUE` violation | Distinguish same-intent retry from business key collision |
| `40001` | Serialization failure | Retry **entire transaction**, re-read conditions |
| `40P01` | Deadlock | Handle victim rollback, bounded retry |

A `23505` does not mean "the request succeeded". Especially with unique emails, identify **which constraint/index rejected it**, whether two customers are the same person or distinct intents, and return appropriate errors. Never swallow SQL errors to make a rollout look "smooth".

If the connection drops **during commit**, the outcome may be unknown to the caller; rolling back in `catch` cannot undo an already completed commit. Critical creation APIs should use **stable operation IDs**, unique business keys, and idempotent lookup/retry when needed rather than blindly issuing new writes.

### What Must Spring and ORMs Watch Out For?

With JPA/Hibernate, validation may run in Java while real constraint checks happen at **flush/commit**. Exceptions may be translated to `DataIntegrityViolationException` or another class depending on the stack. For diagnostics, inspect the SQLSTATE/vendor code, constraint name, and transaction outcome—do not only catch errors immediately around `repository.save()`.

Rolling deployments must also check mapper/entity versions: an old app version sending `NULL` or a retired status will fail once constraints take effect. That signals the app is no longer schema-compatible, not a reason to drop the constraint upon first error.

## 15. Migration Tools: Clarifying Transaction Boundaries

Flyway, Liquibase, or equivalent tools manage schema versions and ensure scripts run in order. However, **placing a risky DDL command in a migration file does not make it safe**.

Steps should be split into small, observable migrations:

```text
V1__create_legacy_tables.sql              (already existed historically)
V2__add_check_and_fk_not_valid.sql         (enable checks on new writes)
V3__prepare_backfill_mapping.sql           (if reconciliation data table needed)
Job: controlled-backfill                  (checkpointed batch job)
V4__validate_existing_constraints.sql     (only once data passes)
V5__create_email_unique_index.sql          (non-transactional CONCURRENTLY)
V6__set_required_columns_not_null.sql      (after validation)
V7__remove_deprecated_write_paths.sql      (after old apps have stopped)
```

This is an **illustrative work breakdown**, not mandatory filenames. For PostgreSQL:

- `CREATE INDEX CONCURRENTLY` cannot run inside an explicit transaction block. Configure this accordingly in your migration tool, such as isolating non-transactional migrations if supported by the tool/version.
- Some other DDL operations roll back if a transaction fails; never generalize that **all schema operations on every DBMS** are transactional.
- Never let startup migrations backfill millions of rows and hold locks for hours. Separate rate-limited, monitored jobs from the startup path when needed.
- Never edit migration contents already run in other environments; use new migrations to adjust under version control.
- Document which steps **can roll back to the old schema** and which altered business data irreversibly and require backup restoration.

A migration failing midway, especially outside a transaction, must have its actual DB state diagnosed before retrying. Never assume the entire script always rolled back cleanly to the starting state.

## 16. Rollback and Recovery Plans Are More Than `DROP CONSTRAINT`

If widespread errors occur after rollout due to legacy writers, options include:

1. Pause legacy write paths or toggle a feature flag blocking invalid values.
2. Switch to an app version compatible with the new constraints.
3. If temporarily relaxing a rule is genuinely required, assess consequences and apply an **approved** constraint-altering migration rather than hastily dropping constraints.
4. Reconcile modified records: schema rollback **does not restore backfilled emails, totals, or customer IDs**.
5. When data mappings were wrong, use audits/sources of truth or rehearsed data recovery procedures.

A `DROP CONSTRAINT` may let old apps write again, yet also permits **new bad data** to enter. If backfills altered status semantics or customer links, reverting to old code may misinterpret the new data. Hence "application rollback" and "data rollback" are distinct decisions.

Before deployment, ensure backups/PITR meet requirements, check restore permissions, restore duration, and reconciliation for valid writes occurring **after** the backup point. Never restore all of production solely because a new constraint failed, as doing so can lose recent transactions.

## 17. Testing in a Production-Like Environment

Useful migration tests do not merely run scripts on empty tables. Reproduce **dirty data and active writer versions**.

### Scenario A — `CHECK` with Legacy Data

1. Seed `demo_orders` with negative row `102` and status `ARCHIVED`.
2. Add `CHECK ... NOT VALID`; verify DDL succeeds despite bad legacy rows.
3. Attempt a new `INSERT` with `total=-1`; must be rejected.
4. Attempt updating a legacy row touching only an unrelated column; verify how the new constraint impacts legacy writes.
5. Perform valid backfill and run `VALIDATE CONSTRAINT`; verify `convalidated=true`.

### Scenario B — Foreign Key and Nulls

1. Insert an orphan with `customer_id=999` and an order with `customer_id=NULL`.
2. Add FK `NOT VALID`; verify INSERT referencing a non-existent customer is rejected.
3. After fixing the orphan, validate the FK.
4. Confirm the null order is still allowed by FK alone and rejected only once corresponding CHECK/NOT NULL exists.

### Scenario C — Unique Email

1. Insert duplicate emails under `lower(btrim(...))`.
2. Run the check query; duplicates must be detected.
3. In a test environment, attempt building the unique index to observe the failure and inspect remaining index state.
4. Fix demo data via verified mappings, clean up the invalid index per procedure, and rebuild.
5. Send two concurrent INSERT/UPDATE calls producing the same normalized email; only one succeeds under the unique index.

### Scenario D — Backfill Under Live Traffic

1. Seed a large table with a fraction of bad rows, enable read/write workloads of **both old and new versions if overlap exists**.
2. Run batched backfill with rate limits.
3. Measure lock wait, p95/p99 latency, WAL, replica lag, deadlocks, and connection pool usage.
4. Crash a worker mid-batch; restart and verify idempotency.
5. Once the job finishes, rescan invariants and validate DB constraints; do not rely solely on batch completion counts.

### Scenario E — Rollback and Application Error Handling

1. Verify JDBC/JPA properly maps `23502/23503/23505/23514` errors.
2. If a transaction updates multiple tables and hits a constraint violation, confirm **the entire transaction rolls back**.
3. Confirm the system does not infinitely retry a malformed-data request.
4. Test rolling deploy with old app versions to catch incompatible writers.
5. Practice controlled schema rollback and reconciliation of modified data.

Tests must run against the **target DBMS/version**, not just an in-memory database with similar syntax. Locking and online DDL behavior vary across PostgreSQL, MySQL, SQL Server, and managed platforms.

## 18. Observing During and After Rollout

A migration dashboard should track:

| Metric | Meaning | Action Trigger |
| --- | --- | --- |
| Violating rows per invariant | Is backfill progressing toward completion? | Not decreasing, increasing again, or lacking remediation policy |
| `pg_constraint.convalidated` | Has the constraint checked old data? | Constraint exists yet stays unvalidated |
| `pg_index.indisvalid` | Is the unique index usable as planned? | Index invalid after failed build |
| SQLSTATE `23502/23503/23505/23514` by service | Which writer still sends bad data? | Sharp spike after enabling constraint |
| Lock wait, deadlock, DDL wait | Is migration hurting availability? | DDL holding/waiting on long locks |
| WAL throughput, replication lag | How much replication load does backfill cause? | Replicas falling behind or storage filling rapidly |
| Batch size, batch latency, checkpoint | Is the job advancing and resumable? | Stuck on same group of rows or retrying infinitely |
| Mapping/audit reconciliation | Is fixed data business-accurate? | Orders assigned to wrong customer or totals mismatch source ledger |

**Technical success** is a validated constraint or valid unique index; **business success** also requires every record to have been handled **with accurate meaning**. Never equate the two.

## 19. Common Mistakes

1. **Running `ALTER COLUMN SET NOT NULL` immediately on a table with nulls.** It will fail and can hurt availability if scanning/waiting long.
2. **Assuming `CHECK (x > 0)` automatically forbids `NULL`.** `CHECK` expressions evaluating to UNKNOWN do not violate the constraint.
3. **Thinking `NOT VALID` permits writing new bad data.** PostgreSQL still checks subsequent INSERTs/UPDATEs.
4. **Fixing only one field on a legacy row violating multiple CHECKs.** The UPDATE may still be rejected because other fields remain invalid.
5. **Using `NOT VALID` for every constraint.** `UNIQUE`/`PRIMARY KEY` need different strategies; syntax cannot be applied blindly.
6. **Creating a unique index before deduplicating or blocking duplicate writers.** The build can fail, leaving an invalid index.
7. **Treating a unique expression/partial index as a normal table `UNIQUE` constraint.** Scope and constraint attachment capabilities may differ.
8. **Assigning a default customer to orphans automatically.** Data passes the FK yet corrupts ownership and history.
9. **Changing negative totals to 0 automatically.** Can erase refunds/credits or skew financial figures.
10. **Testing migrations only on empty databases.** Fails to test legacy data or production load.
11. **Failing to check old writers in rolling deployments.** New constraints break consumers or batch jobs.
12. **Putting the entire backfill in one huge transaction.** Increases locks, WAL, bloat, replica lag, and complicates recovery.
13. **Treating `CREATE INDEX CONCURRENTLY` as lockless/impact-free.** It still consumes resources, acquires locks, and has failure states to handle.
14. **Treating finished validation as proof data was fixed business-accurately.** Constraints only prove technical predicates.
15. **Dropping constraints to "roll back" and forgetting backfilled data.** Schema rollback does not undo committed row fixes.

## 20. Self-Check Exercises

**Question 1.** Table `payments` has `amount = NULL` and `amount = -1`. The team adds `CHECK (amount >= 0)` and concludes both nulls and negatives are blocked. Is this conclusion right?

**Question 2.** On PostgreSQL, `orders` has orphan rows. The team wants to block new orphans before historical cleanup finishes. What mechanism can help?

**Question 3.** After adding `CHECK (total >= 0) NOT VALID`, a worker updates `updated_at` on a legacy row where `total=-5` and gets rejected. Is this a database bug ignoring `NOT VALID`?

**Question 4.** A table has 50,000 duplicate emails after normalization. Should you create `UNIQUE INDEX CONCURRENTLY` and assume the system automatically deletes extra rows?

**Question 5.** Why must all writers be checked instead of deploying validation only in the main API before enabling constraints?

**Question 6.** `FOREIGN KEY` validated successfully, yet orders without customers still exist. Is that possible, and what constraint is missing?

**Question 7.** The backfill job reports "100% batches processed", yet violation-detection queries still return rows. Can the migration be marked complete?

**Question 8.** Concurrent unique index creation failed mid-run. Can deployment proceed assuming uniqueness is enforced since the index object exists by name?

**Question 9.** A Java service retries infinitely after `23514`, treating it as transient. What retry policy is better?

**Question 10.** A migration changed `status='ARCHIVED'` to `CANCELLED` using a wrong mapping. Running `DROP CONSTRAINT` afterward rolls back the schema. Does this restore each order's original status?

**Question 11.** Why do validating `CHECK`/`FOREIGN KEY` and creating a unique index all require checking locking, WAL, and replica lag on large tables?

**Question 12.** After enabling new constraints, an old consumer still running on one pod writes `NULL` into `status`. Should we drop the constraint or how should compatibility be handled?

**Suggested Answers:**

1. **No.** `CHECK (amount >= 0)` permits `NULL`; add explicit `NOT NULL` or `amount IS NOT NULL`.
2. Add `FOREIGN KEY ... NOT VALID`, then fix orphans and run `VALIDATE CONSTRAINT` once data passes, provided write-path compatibility was assessed.
3. **No.** `NOT VALID` skips scanning old rows when adding the constraint, yet new UPDATEs must still satisfy the constraint; fix all bad fields or adjust sequencing.
4. **No.** Verify identities and resolve duplicates per business policy; unique indexes do not auto-clean old data.
5. Because jobs, consumers, old versions, or scripts can keep generating bad data and get rejected by constraints.
6. **Yes.** FKs permit nulls unless the referencing column is `NOT NULL`; a separate non-null CHECK/`NOT NULL` is needed.
7. **Not yet.** Full data rescans and DB validation must PASS; job checkpoints do not replace invariant proof.
8. **No.** Inspect `indisvalid`, diagnose build failure, clean up the invalid index, and rebuild per procedure.
9. `23514` is typically a `CHECK` data error; fix input/rules or inspect constraint names rather than retrying the same payload infinitely.
10. **No.** DDL rollback does not undo committed `UPDATE`s; source audits/mappings or recovery and reconciliation procedures are needed.
11. Because validation must read/check data, index builds scan and coordinate with writes, and backfills produce WAL; all can raise latency and impact availability.
12. First fix/redeploy the old writer to be compatible. Relax constraints only after assessing impact and following an approved plan.

## Conclusion

Adding constraints when historical data does not conform is a **stateful data evolution problem**, not just `ALTER TABLE` syntax. In PostgreSQL, `CHECK` and `FOREIGN KEY NOT VALID` let you start enforcing rules on new writes before verifying all historical data; `VALIDATE CONSTRAINT` proves historical data conforms; `NOT NULL` and `UNIQUE` require tailored plans matching each operation's conditions and online capabilities.

In **DATA_PERSISTENCE_FUNDAMENTALS**, a safe roadmap combines **data inventory, business-accurate backfill decisions, compatible deployments, database constraints, exact transactions and retries, load/lock monitoring, and recovery testing**. Never sacrifice data meaning merely for a "clean" schema; a constraint has value only when it accurately expresses and protects real application invariants across both historical state and future writes.
