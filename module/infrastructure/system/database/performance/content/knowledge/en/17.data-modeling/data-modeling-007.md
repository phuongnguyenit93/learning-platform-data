# Data Constraints, Uniqueness Checks, and Write Operation Costs

Data constraints enforce business rules directly inside the database. `PRIMARY KEY` identifies each record, `UNIQUE` prevents duplicate key values, `FOREIGN KEY` guarantees referential relationships, `NOT NULL` requires a value to be present, and `CHECK` restricts values to a valid domain. These constraints ensure that every application writing to the same data source obeys a single, consistent set of rules.

Every constraint also carries a cost on `INSERT`, `UPDATE`, or `DELETE`. The DBMS must validate conditions, look up related keys, update indexes, write log records, and coordinate locks across concurrent transactions. Therefore, data modeling for `DATABASE_PERFORMANCE` must balance integrity against write throughput, latency, and scalability. Do not drop constraints for speed before measuring the actual bottleneck and establishing an equivalent safeguard.

## 1. Role of Constraints in a Data Model

A constraint describes a condition that data must satisfy. When a write statement violates a constraint, the DBMS rejects the operation—or defers validation until the designated check time if the constraint type and configuration allow it.

Common constraint types:

| Constraint | Rule Enforced | Example |
|---|---|---|
| `PRIMARY KEY` | Each row has a unique, non-NULL identifier | `orders.id` |
| `UNIQUE` | No two rows share the same key under comparison rules | `users.email` |
| `FOREIGN KEY` | Referenced value must exist in the parent table or be allowed NULL | `orders.customer_id` references `customers.id` |
| `NOT NULL` | Column must contain a value | `orders.created_at` |
| `CHECK` | Value or column combination must satisfy an expression | `quantity > 0` |
| `DEFAULT` | Supplies a value when the statement omits the column | `created_at` defaults to creation time |

`DEFAULT` is typically a column property rather than a validation constraint. It does not by itself prevent an application from writing an invalid value; `NOT NULL`, `CHECK`, or other constraints define valid conditions.

Constraints belong close to the authoritative data store. Validation in the UI or application tier remains valuable for early feedback, but cannot replace database-level enforcement when multiple services, batch jobs, and administrative processes write to the same tables.

## 2. PRIMARY KEY and UNIQUE

### 2.1. PRIMARY KEY

`PRIMARY KEY` uniquely identifies each row. A table can have only one primary key, though that key may span one or multiple columns.

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);
~~~

A primary key is typically backed by a unique index and simultaneously requires its key columns to be `NOT NULL`. DBMSs may organize physical row storage differently around the primary key; for instance, InnoDB uses a clustered primary key to organize rows, whereas PostgreSQL stores rows in a separate heap and maintains the index independently.

### 2.2. UNIQUE

`UNIQUE` guarantees that no two rows share the same key value according to the DBMS's comparison rules, collation, and data type:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
~~~

Constraints can cover multiple columns:

~~~sql
ALTER TABLE memberships
ADD CONSTRAINT uq_membership_tenant_user
UNIQUE (tenant_id, user_id);
~~~

In this example, the same user can have only one membership within a given tenant, while that user can still appear in other tenants. A multi-column `UNIQUE` protects uniqueness of the combination, without requiring each individual column to be unique.

### 2.3. Unique Constraints vs. Unique Indexes

Many DBMSs use a unique index to enforce a `UNIQUE` constraint. Both prevent duplicate values, yet their DDL semantics and manageability differ:

- A `UNIQUE` constraint expresses an integrity rule in the data model.
- A unique index is an access structure with a uniqueness property.
- Some engines allow a constraint to reuse an existing index or automatically create one.
- Certain features such as `INCLUDE` columns, expressions, filter predicates, or online build options are tied to indexes rather than constraints.

When the business rule is uniqueness, prefer declaring a constraint if the DBMS supports your exact requirement. When uniqueness applies only to a subset of rows or a normalized expression, a specialized unique index may be needed.

## 3. NULL and UNIQUE Semantics

`NULL` represents an unknown or missing value in the model. `NULL` is not the same as an empty string, `0`, or a default value.

`UNIQUE` behavior with `NULL` differs across DBMSs:

- PostgreSQL by default treats `NULL`s as distinct in unique constraints/indexes, allowing multiple `NULL` rows. Newer PostgreSQL versions also support `NULLS NOT DISTINCT` to treat `NULL`s as equal in a unique index.
- MySQL allows multiple `NULL`s in a unique index.
- SQL Server typically allows only a single `NULL` in a single-column unique index; multi-column unique indexes apply rules across the entire key combination.
- Oracle allows `NULL`s in unique keys according to Oracle-specific semantics; verify single-column keys, composite keys, and rows where all key columns are `NULL`.

Do not rely on default engine behavior when the business rule states "every user has exactly one email and email is mandatory." A clearer model is:

~~~sql
email VARCHAR(320) NOT NULL,
CONSTRAINT uq_customers_email UNIQUE (email)
~~~

If `NULL` is permitted and carries business meaning, specify clearly how many `NULL` rows are allowed. When at most one unassigned row should exist, use the DBMS-specific syntax or an alternative verified data model.

### 3.1. Normalizing Before Checking Uniqueness

Emails, usernames, or business codes may require case-insensitive comparison, whitespace trimming, or Unicode normalization. `UNIQUE` only enforces uniqueness according to how the database compares values; it does not infer business rules automatically.

For example, `User@Example.test` and `user@example.test` may be treated as distinct under one collation yet equal under another. Align on the following:

- Normalize values in one authoritative place.
- Choose an appropriate collation or comparison expression.
- If necessary, store the normalized value separately and place `UNIQUE` on that column.
- Inspect historical data before adding the constraint.

Do not normalize in a way that destroys meaningful information or accidentally merges two valid identifiers.

## 4. FOREIGN KEY and Referential Integrity

`FOREIGN KEY` ensures that values in a child table reference a valid key in the parent table:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
~~~

When inserting or updating an `orders` row, the database must verify that `customer_id` references an existing `customers` row. When deleting or updating the key in `customers`, the database must check child rows and apply the declared referential action.

Common actions:

- `RESTRICT` or `NO ACTION`: reject the change if referencing child rows still exist, depending on engine semantics and check timing.
- `CASCADE`: propagate `DELETE` or key `UPDATE` to child rows according to declared rules.
- `SET NULL`: set the child row's foreign key to `NULL` when the parent row is deleted or the referenced key changes.
- `SET DEFAULT`: set a default value if supported by the DBMS and if that value satisfies all other constraints.

Do not pick `CASCADE` merely to reduce the number of SQL statements in the application. Deleting a single parent row could affect millions of child rows, creating a huge transaction, locking many pages, and generating massive log volume. Evaluate relationship cardinality, transaction duration, and recoverability.

### 4.1. Indexes on the Child Table

The referenced key in the parent table must be unique or satisfy the DBMS's eligibility rules. However, not every engine automatically creates an index on the `FOREIGN KEY` column in the child table.

| DBMS | Auto-creates child-side index on FK declaration |
|---|---|
| PostgreSQL | Does not auto-create; usually must be created explicitly |
| SQL Server | Does not auto-create; evaluate and create as needed |
| MySQL InnoDB | Requires a suitable index and may auto-create one if missing |
| Oracle Database | Does not auto-create; evaluate and create as needed |

Example:

~~~sql
CREATE INDEX ix_orders_customer_id
ON orders (customer_id);
~~~

A child-side index helps the database quickly locate referencing rows when checking, deleting, or updating parent rows. It also accelerates application queries filtering orders by customer. However, every additional index increases write cost on `orders`; review the workload and existing indexes to avoid redundancy.

## 5. CHECK and NOT NULL

### 5.1. NOT NULL

`NOT NULL` requires a column to have a value:

~~~sql
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
~~~

`NOT NULL` usually has very low validation cost compared to a lookup or index update, though it is still checked on every write touching that column. A `DEFAULT` value does not replace `NOT NULL`: if a statement explicitly passes `NULL`, `DEFAULT` is not automatically substituted.

### 5.2. CHECK

`CHECK` restricts valid values:

~~~sql
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_order_items_positive_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_order_items_nonnegative_price
        CHECK (unit_price >= 0)
);
~~~

`CHECK` can span multiple columns within the same row:

~~~sql
CHECK (discount_amount <= gross_amount)
~~~

Standard `CHECK` constraints are not used to validate rows in other tables or aggregate across multiple rows. If a rule must reference another table, consider `FOREIGN KEY`, unique constraints, transaction logic, or DBMS-specific features.

In SQL, `CHECK` typically rejects only when the expression evaluates to `FALSE`; an `UNKNOWN` result caused by `NULL` may be accepted. Therefore, if `quantity` must not be `NULL`, declare `NOT NULL` explicitly rather than relying solely on `CHECK (quantity > 0)`.

### 5.3. Cost of CHECK Constraints

Simple `CHECK` expressions like `quantity > 0` have minimal cost. Complex expressions invoking functions, type conversions, or repeated calculations can increase CPU overhead on every relevant `INSERT`/`UPDATE`.

Keep `CHECK` constraints:

- Expressing a clear business rule.
- Using deterministic expressions supported by the DBMS.
- Free of unnecessary expensive recomputations.
- Tested with `NULL` and boundary data types.

If the same rule is enforced in multiple layers, standardize the definition so the application, triggers, and constraints do not interpret it differently.

## 6. Checking Uniqueness Under Concurrent Writes

A common design mistake is checking for duplicates in the application with `SELECT` before issuing `INSERT`:

~~~sql
SELECT id
FROM users
WHERE email = :email;

-- If not found, INSERT.
INSERT INTO users (email)
VALUES (:email);
~~~

Two requests can run concurrently:

1. Transaction A checks and finds the email does not exist yet.
2. Transaction B also checks and does not see the email yet.
3. Both attempt to `INSERT`.

Without a `UNIQUE` constraint/index, both writes can succeed and create duplicate data. With a unique index, the database coordinates the conflict and allows only one transaction to create the unique value; the other must wait, receive a duplicate-key error, or handle the conflict according to engine semantics.

Therefore, `SELECT` before `INSERT` can only improve UX or avoid some redundant writes; it is not a uniqueness safeguard. A `UNIQUE` constraint/index is the true enforcement mechanism under concurrency.

### 6.1. Handling Duplicate Errors Properly

Applications must distinguish unique constraint violations from connection failures, timeouts, deadlocks, or other data errors. When two users try to register the same email simultaneously, you can return "email already in use" instead of treating every write failure as an internal system error.

Never catch and silently swallow all errors. Swallowing errors can mask other constraint violations or cause the application to report success when data was never saved.

### 6.2. Upsert

Upsert combines inserting with handling an already-existing key. Exact mechanics vary:

PostgreSQL:

~~~sql
INSERT INTO users (email, display_name)
VALUES (:email, :display_name)
ON CONFLICT (email)
DO UPDATE SET display_name = EXCLUDED.display_name;
~~~

MySQL:

~~~sql
INSERT INTO users (email, display_name)
VALUES (?, ?) AS incoming
ON DUPLICATE KEY UPDATE
    display_name = incoming.display_name;
~~~

SQL Server can use `UPDATE` followed by `INSERT` inside a transaction with appropriate locking, or another pattern verified against isolation levels and unique indexes. Oracle supports `MERGE`. Syntax and semantics vary by version; verify handling of multiple unique keys, triggers, affected-row counts, and deadlocks.

Upsert does not eliminate contention. If many requests update the same hot key simultaneously, they still serialize on each other. If every conflict executes an `UPDATE` even when values have not changed, the engine may still generate unnecessary log records, trigger executions, and index maintenance. Update only when values actually differ if that can be done safely.

## 7. Write Costs from Constraints and Indexes

A single `INSERT` operation may need to perform multiple steps:

1. Validate data types, `NOT NULL`, and `CHECK`.
2. Check unique keys to prevent duplicates.
3. Check `FOREIGN KEY`s and verify parent keys exist.
4. Write the row into storage structures.
5. Insert entries into every associated index.
6. Write WAL/redo logs or equivalent log records.
7. Acquire and hold locks needed to protect the change.
8. Update statistics or auxiliary structures per engine behavior.

`DELETE` must remove entries from indexes and check references from child tables. `UPDATE` on an indexed key column may require deleting the old entry and inserting a new entry; `UPDATE` on non-indexed columns can be cheaper, depending on engine and row organization.

### 7.1. Write Amplification

Write amplification occurs when a single logical application change generates multiple physical writes or log records at the storage layer. One inserted row can create entries across many indexes; each entry can cause page splits, dirty pages, and log records.

If a table has many overlapping indexes, write cost rises even though no single query uses all of them. Thus, accelerating reads by adding indexes must be balanced against write throughput and storage footprint.

Factors that increase write cost:

- Many indexes on the same table.
- Wide keys, multi-column keys, or large-valued columns.
- Key distributions that concentrate inserts into one leaf-page region.
- Frequent `UPDATE`s on indexed columns.
- Complex `CHECK` expressions or `FK`s requiring extensive lookups.
- `CASCADE` actions touching large child row sets.
- Unique checks on hot keys with heavy transaction contention.
- Long-running write transactions committing many changes at once.

### 7.2. Page Splits and Hot Keys

In a B-tree, inserting keys into the middle of the tree or a full page can trigger a page split. Splits generate extra writes, log records, and structural index modifications. Monotonically increasing keys can reduce mid-tree splits, yet concentrate inserts onto the trailing page, causing latch/lock contention on a hotspot in some engines and workloads.

No single key pattern is automatically optimal for every workload. Inspect insert distributions, page splits, latch waits, lock waits, and specific index structures before changing key ordering or ID generation strategies.

## 8. Write Cost and Behavior by Constraint Type

| Constraint Type | INSERT | UPDATE | DELETE |
|---|---|---|---|
| `PRIMARY KEY` | Check uniqueness and non-NULL; add index entry | Check new key and update index | Remove index entry |
| `UNIQUE` | Check duplicates; may wait on concurrent transactions with same key | Check new value and update index | Remove index entry |
| `FOREIGN KEY` | Look up parent key | Re-check if foreign key changes | Check child rows when deleting parent row |
| `NOT NULL` | Check column is non-NULL | Check if column is updated | No relational delete check |
| `CHECK` | Evaluate expression on new row | Re-evaluate when referenced columns change | Typically no need to evaluate deleted row |
| `DEFAULT` | Compute value if column is omitted | Applies only per statement/update syntax | Not applicable |

This is a generalized model. Engines may optimize away certain checks when relevant columns are unchanged, or defer checks based on constraint mode. Actual cost also depends on indexes, caching, transactions, isolation level, and concurrency.

## 9. Deferrable Constraints and Check Timing

Some DBMSs allow deferring constraint checks until the end of the transaction. For example, PostgreSQL supports declaring certain `UNIQUE`, `FOREIGN KEY`, and eligible constraints as `DEFERRABLE`:

~~~sql
CREATE TABLE account_links (
    id BIGINT PRIMARY KEY,
    account_code VARCHAR(40),
    CONSTRAINT uq_account_code
        UNIQUE (account_code)
        DEFERRABLE INITIALLY DEFERRED
);
~~~

Within a transaction, the application can temporarily pass through a violating state and restore validity before `COMMIT`. This is useful for certain key-swapping operations or multi-step relational updates.

Deferrable does not mean skipping validation; the database still validates before commit. Nor is it supported identically across all DBMSs. SQL Server and MySQL do not offer the same deferrable constraint model as PostgreSQL. Use only when genuinely needed and after understanding its impact on commit-time errors, transactions, and update plans.

## 10. Indexes Supporting FOREIGN KEY Checks and CASCADE

When deleting a customer, the database must check whether any orders reference that customer. If `orders.customer_id` lacks an index, the engine may have to scan the large `orders` table to find matching rows. On a table with tens of millions of orders, deleting or updating a parent key can take a long time and hold locks excessively.

An index:

~~~sql
CREATE INDEX ix_orders_customer_id
ON orders (customer_id);
~~~

speeds up both referential integrity checks and queries filtering by `customer_id`. If a composite index already starts with `customer_id`, a separate single-column index may be redundant; review index prefixes and workloads before adding one.

`CASCADE` can cause one parent operation to trigger massive child operations. Measure affected row counts, log volume, lock duration, and replication lag. For large-scale deletions, a controlled batch job is sometimes easier to operate than a massive `CASCADE` transaction, provided referential integrity is preserved throughout.

## 11. Conditional Constraints and Business Uniqueness

Sometimes uniqueness is required only within a subset—for example, emails must be unique only among active accounts:

~~~sql
CREATE UNIQUE INDEX ux_users_active_email
ON users (email)
WHERE deleted_at IS NULL;
~~~

This is a PostgreSQL example. SQL Server supports filtered unique indexes with an equivalent predicate. MySQL lacks native `WHERE`-based partial unique indexes; you can model this using a generated column or another version-appropriate design. Oracle can use function-based unique indexes with conditional expressions.

When using partial/filtered unique indexes, ensure all queries and writes share the exact definition of the protected row set. If an account transitions from deleted back to active, the `UPDATE` may collide with an email currently used by another active account and must be rejected.

Do not use soft deletes to bypass uniqueness without defining restoration rules. If restoring an old account that shares an email with a newer account, the system must clearly specify which account retains the email and how conflicts are resolved.

## 12. Adding Constraints to Populated Tables

Adding `UNIQUE`, `CHECK`, or `FOREIGN KEY` to a large table may require scanning data, building an index, and acquiring DDL locks. Before deploying, verify whether existing data complies with the rule.

### 12.1. Finding Duplicates Before Adding UNIQUE

Example:

~~~sql
SELECT email, COUNT(*) AS duplicate_count
FROM users
GROUP BY email
HAVING COUNT(*) > 1;
~~~

If `NULL`s, collations, or normalization rules apply, the check query must mirror the exact intended uniqueness rule. Do not compare raw strings if the index will use a different collation or expression.

### 12.2. Finding Orphans Before Adding FOREIGN KEY

~~~sql
SELECT o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

The output lists referencing values that lack a parent row. Resolve orphaned data per business rules before adding the FK.

### 12.3. Finding Rows Violating CHECK

~~~sql
SELECT id, quantity
FROM order_items
WHERE quantity <= 0
   OR quantity IS NULL;
~~~

The check query should include `NULL` if the column will become `NOT NULL`. A `CHECK (quantity > 0)` constraint may not reject `UNKNOWN` from `NULL`, so check separately.

### 12.4. Avoiding the Gap Between Validation and Constraint Creation

If the application continues writing while you run duplicate-check queries, a new duplicate row can arrive after the check and before the constraint is created. Deployment must include a write-blocking window, proper locking, online/concurrent index or constraint creation, or build-error handling depending on engine capabilities.

Never treat a pre-check query as a final guarantee. A constraint protects data only after it is created and validated. Migration plans must account for concurrency, DDL locks, build duration, rollback, and retries.

## 13. Bulk Loads and Constraint Management

Bulk loading data can incur substantial overhead from indexes and constraints. Some engines offer bulk-load modes, deferred validation, or post-load index creation. However, disabling constraints or bypassing checks can let bad data enter the system and leave an unprotected window.

If optimizing bulk loads:

1. Determine whether data can be loaded into a separate staging table.
2. Validate formats, `NULL`s, duplicates, and references in staging.
3. Load in batches with appropriate transaction sizes.
4. Create or validate indexes/constraints using engine-supported options.
5. Run queries to catch violating rows before merging into the main table.
6. Promote data only after integrity checks succeed.
7. Record load duration, log volume, replication lag, and index build time.

Do not use duplicate-ignoring modes or disable FKs as a default workaround. If an invalid row is skipped, log the row, reason, and business disposition; never drop data silently.

## 14. Measuring Write Operation Costs

To assess whether a constraint or index degrades write throughput, measure the workload before and after the change under comparable conditions.

Metrics to track:

- `INSERT`/`UPDATE`/`DELETE` throughput per second.
- p50, p95, and p99 write latencies.
- Unique/FK/CHECK error rates and legitimate conflict rates.
- Lock waits, deadlocks, latch waits, or related wait events.
- CPU, logical reads, physical reads, and write I/O.
- WAL/redo log volume, checkpoints, and replication lag.
- Index sizes, page splits, and cache utilization.
- Commit duration and transaction sizes.
- Index build, reindex, vacuum/purge, or related maintenance times.

### 14.1. Controlled Benchmarking

Build a representative workload:

- `INSERT` new rows with realistic key distributions.
- `UPDATE` non-indexed columns.
- `UPDATE` columns inside unique/index keys.
- Operations that move rows into or out of filtered/partial indexes.
- `DELETE` parent rows that have many child rows.
- Concurrent transactions writing to the same key or key region.
- Batched bulk loads.

Run both warm-cache scenarios and realistic concurrent loads. Keep datasets, client counts, transaction sizes, and configurations identical for comparison. Do not draw conclusions from a single isolated `INSERT` on an idle server.

### 14.2. Distinguishing Business Errors from Contention

A unique violation can be an expected business outcome when two requests concurrently attempt to create the same identifier. Lock timeouts or deadlocks are transaction coordination issues. Do not lump everything together as "the database is slow."

Log the error class, constraint name, wait duration, and involved transactions. Retries are appropriate only for transient errors like deadlocks or serialization failures; retrying a duplicate-key error usually will not make an `INSERT` succeed if the record already exists. Upsert or conflict responses must follow business semantics.

## 15. Example Account Table Design

Requirements:

- Each account has a unique `id`.
- Email is mandatory and unique among active accounts.
- Status must belong to a defined set of values.
- Every order must reference an existing customer.
- Item quantity in an order must be greater than 0.

An illustrative design for PostgreSQL:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    status VARCHAR(20) NOT NULL,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_customers_status
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED'))
);

CREATE UNIQUE INDEX ux_customers_active_email
ON customers (lower(email))
WHERE deleted_at IS NULL;

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE INDEX ix_orders_customer_id
ON orders (customer_id);

CREATE TABLE order_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

Points to evaluate:

1. The primary key establishes a unique row identifier.
2. Email is `NOT NULL`; the unique partial index enforces uniqueness on the normalized email of non-soft-deleted rows.
3. `CHECK` protects valid status values; `NOT NULL` prevents missing status.
4. FK `orders.customer_id` prevents orders from referencing non-existent customers.
5. Index `orders.customer_id` speeds up child lookups during integrity checks and customer order queries.
6. `CHECK (quantity > 0)` combined with `NOT NULL` disallows missing or non-positive quantities.
7. Each index adds write cost; measure order volume, soft-delete rate, status change frequency, and actual queries before keeping every index.

The DDL above illustrates PostgreSQL; identity columns, `TIMESTAMPTZ`, partial indexes, and `lower(email)` expressions must be adapted for other DBMSs. If email rules are case-insensitive, ensure normalization and collation match application logic.

## 16. Process for Designing and Optimizing Constraints

1. **Document business rules:** which identifiers must be unique, which columns are mandatory, which relationships must hold, and valid value domains.
2. **Choose where to enforce:** use `PK`, `UNIQUE`, `FK`, `NOT NULL`, or `CHECK` whenever the rule can be expressed directly in the database.
3. **Define NULL semantics:** decide whether `NULL` is permitted and how uniqueness should behave with `NULL`.
4. **Verify data types and collations:** ensure key comparisons reflect business rules accurately.
5. **Design supporting indexes:** evaluate unique keys, child-side FKs, read queries, and existing indexes.
6. **Audit existing data:** check for duplicates, orphans, `NULL`s, and `CHECK`-violating rows.
7. **Plan migrations:** review DDL locks, online/concurrent builds, transactions, replication, and rollback paths.
8. **Measure write baseline:** throughput, latency, log volume, lock waits, deadlocks, and index sizes.
9. **Test concurrency:** two transactions writing the same unique key, parent-key updates, cascades, and upserts.
10. **Re-measure after changes:** use the same workload, dataset, and concurrency levels.
11. **Verify integrity:** test both valid and invalid operations, confirming the database rejects violations.
12. **Monitor operations:** track conflicts, logs, index growth, locks, and replication lag.

## 17. Common Mistakes

- **Checking uniqueness only in the application:** two concurrent transactions can still insert duplicates.
- **Dropping UNIQUE to avoid write errors:** duplicate data can spread to downstream tables and reports.
- **Omitting NOT NULL alongside CHECK:** `UNKNOWN` from `NULL` may pass a `CHECK` constraint.
- **Assuming all DBMSs handle NULL in UNIQUE identically:** engine behaviors differ.
- **Omitting child-side indexes for FKs:** parent integrity checks and deletes may scan large child tables.
- **Creating redundant indexes:** increases write amplification without meaningful read gains.
- **Including too many columns in a unique key:** widens keys, increases costs, and can alter uniqueness semantics.
- **Using CASCADE for massive deletes without measuring:** transactions can hold locks and generate logs for too long.
- **Treating SELECT-then-INSERT as atomic:** race conditions remain without constraints or proper locking.
- **Assuming upserts have no contention:** concurrent requests hitting the same key still serialize.
- **Disabling constraints during bulk loads without re-validating:** bad data can slip into production tables.
- **Adding constraints to large tables without checking DDL locks:** migrations can disrupt live traffic.
- **Measuring only SELECT latency:** ignoring `INSERT`, `UPDATE`, `DELETE`, and log overhead.

## 18. Constraints and Write-Cost Checklist

- [ ] Primary key uniquely identifies every row and is `NOT NULL`.
- [ ] `UNIQUE` reflects the exact business scope and comparison rules.
- [ ] `NULL` semantics of unique keys have been verified on the target DBMS.
- [ ] `NOT NULL` is declared for mandatory columns.
- [ ] `CHECK` has clear expressions and has been tested with `NULL` cases.
- [ ] `FOREIGN KEY` protects parent-child table relationships.
- [ ] Child-side FK indexes and existing indexes have been evaluated.
- [ ] `RESTRICT`/`NO ACTION`/`CASCADE`/`SET NULL` actions are chosen deliberately.
- [ ] Race conditions under concurrent writes to the same key have been tested.
- [ ] Upserts and duplicate handling distinguish business errors from transient errors.
- [ ] Index count, index sizes, write amplification, and page splits have been measured.
- [ ] Throughput, p95/p99 latency, log volume, and lock waits have been measured.
- [ ] Historical data was audited before adding constraints.
- [ ] Migrations include plans for DDL locks, index builds, rollbacks, and replication.
- [ ] Bulk loads include data validation before promoting into main tables.
- [ ] Representative read, write, and concurrency workloads have been tested.

Constraints serve as guardrails protecting data model integrity, while unique indexes and supporting indexes also serve access paths. They carry validation, update, logging, and transaction-coordination costs on every write. Good design starts from explicit business rules, selects the right constraints and indexes, and measures both write latency and data protection under concurrent load.
