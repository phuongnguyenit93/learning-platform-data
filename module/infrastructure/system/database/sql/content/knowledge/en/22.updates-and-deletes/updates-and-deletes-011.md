# Soft Delete, Restoration, and Query Conditions for Active Data

In SQL, `DELETE FROM ...` is normally understood as **removing rows from a table**. Yet in many business systems, when a user clicks "Delete customer," "Move product to trash," or "Deactivate record," the organization still needs to retain the data for incident investigation, transaction reconciliation, undoing accidental actions, or legal retention requirements. In such cases, a common design is **soft delete**: **do not physically delete the row**, but update an attribute marking the row as **no longer active in regular queries**.

Example:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = 42
  AND deleted_at IS NULL;
```

Customer 42's row still exists in the table. A regular query displays only active customers using the predicate:

```sql
SELECT *
FROM customers
WHERE deleted_at IS NULL;
```

And the row can be restored by **clearing the soft-delete marker** if business rules permit:

```sql
UPDATE customers
SET deleted_at = NULL
WHERE customer_id = 42
  AND deleted_at IS NOT NULL;
```

However, those three statements **are not enough to design a safe system**. When there are multiple tenants, unique keys, child tables, JOINs, reports, search, caches, permissions, or concurrent edits, "hiding rows with `deleted_at`" must be enforced consistently. Restoration also does not always succeed: a former customer's email may now be in use by a new customer; a previously deleted product may no longer be authorized for sale; or a record deleted under legal request may **not be allowed** to be restored.

This lesson belongs to **Database SQL → Updates and Deletes**. We will build a self-contained **PostgreSQL** example, explain conditional soft-delete and restore patterns, uniqueness constraints for active data, impacts on `SELECT`, `JOIN`, aggregations, foreign keys, transactions, and security, and compare options across SQL Server, MySQL, SQLite, and Oracle.

> **Core principle:** "soft delete" is a **business state** stored via `UPDATE`; whereas "reading only active data" is a **query contract** that must be upheld consistently across the entire system. Keeping a row in the database does not mean that row is still treated as active.

## 1. Distinguishing Hard Delete, Soft Delete, and Deactivation

First, distinguish operations that look similar in the user interface.

| Operation | Data Still in Table? | Meaning | Restorability |
| --- | --- | --- | --- |
| **Hard delete** via `DELETE` | No row left in that table after commit | Removes row from the relation | Usually needs backups, audits, or other sources to reconstruct |
| **Soft delete** via `UPDATE` | Yes | Marks record outside the "active" set | Can revert state if constraints and policies permit |
| **Deactivation** (`is_active = false`) | Yes | Entity still exists, but a capability is paused | Can be re-enabled, not necessarily restoring from trash |
| **Archive / close record** (`archived_at`, `closed_at`) | Yes | Ends a business lifecycle or moves to archival state | Workflow-dependent; not always equivalent to soft delete |
| **Unpublish** (`published = false`) | Yes | Hidden publicly, yet administrators still manage normally | Re-enable public visibility |
| **Retention purge** (*purge*) | May be physically deleted | Removes expired data per policy | May no longer be recoverable |

For instance, an **issued invoice** usually should not be "deleted" simply by setting `deleted_at`: business rules may require cancellation/adjustment via a separate document. Likewise, disabling login (`disabled_at`) does not mean deleting the user profile (`deleted_at`).

**Do not apply soft delete mechanically to every table.** Before designing, answer: is the record truly considered deleted/inactive, or is it simply transitioning to another business state?

### 1.1. Illustrative Example

```text
customers

customer_id   name          deleted_at
----------    ----------    --------------------------
1             An            NULL
2             Bình          NULL
3             Chi           2026-10-09 13:00:00+07

SELECT * FROM customers;
  -> Sees all 3 rows.

SELECT * FROM customers WHERE deleted_at IS NULL;
  -> Sees only An and Bình.
```

Chi's row **has not vanished**, yet the default query rule treats Chi as **no longer active**.

## 2. Ways to Represent Soft-Delete State

Several schemas are common:

### 2.1. Boolean Flag `is_deleted`

```sql
CREATE TABLE example_products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

Querying active data:

```sql
SELECT *
FROM example_products
WHERE is_deleted = FALSE;
```

Pros: intuitive, simple filter. Cons: **does not tell when it was deleted** without another column; requires extra auditing to trace.

### 2.2. Timestamp `deleted_at`

```sql
CREATE TABLE example_products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    deleted_at TIMESTAMPTZ NULL
);
```

Convention:

- `deleted_at IS NULL`: record is **active**.
- `deleted_at IS NOT NULL`: record is **soft-deleted**.
- Non-NULL `deleted_at` records **when soft deletion happened**, useful for auditing and purging after retention expires.

In this lesson, we use `deleted_at` as the **primary source of state**. Do not maintain `is_deleted` and `deleted_at` side by side without an enforced consistency rule; if one says deleted while the other says active, queries return contradictory results.

### 2.3. Additional Columns

A real system may need:

```text
deleted_at        TIMESTAMPTZ NULL
deleted_by        TEXT NULL
delete_reason     TEXT NULL
updated_at        TIMESTAMPTZ NOT NULL
version           BIGINT NOT NULL
```

`deleted_by` records the acting user/system. `delete_reason` records the policy reason. `version` supports optimistic concurrency control. These columns **do not replace an immutable audit log**: upon restoration setting `deleted_at = NULL`, clearing `deleted_by`/`delete_reason` erases prior action history from the row itself.

### 2.4. Deletion Timestamp vs. Effective Window?

`deleted_at` usually represents **when the delete action occurred**. If business logic means "product expires starting 00:00 tomorrow," that may be a separate **effective_until** attribute:

```sql
WHERE effective_from <= :as_of
  AND (effective_until IS NULL OR effective_until > :as_of)
```

Never replace "scheduled expiration" with "soft deleted" if the system needs both concepts. This lesson focuses on **soft deletes and filtering non-deleted rows**; time-effective data needs its own validity predicates.

## 3. Self-Contained PostgreSQL Dataset

The example includes **customers** and **orders** across multiple tenants, with some soft-deleted customers and some soft-deleted orders. This clarifies the difference between parent-row state and child-row state.

In a PostgreSQL session, run:

```sql
CREATE TEMP TABLE demo_soft_customers (
    customer_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ NULL,
    deleted_by TEXT NULL,
    delete_reason TEXT NULL,
    CONSTRAINT uq_demo_soft_customer_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE UNIQUE INDEX uq_demo_soft_active_email
ON demo_soft_customers (
    tenant_id,
    lower(email)
)
WHERE deleted_at IS NULL;

CREATE TEMP TABLE demo_soft_orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PAID', 'PENDING', 'CANCELED')
    ),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    deleted_at TIMESTAMPTZ NULL,
    deleted_by TEXT NULL,
    CONSTRAINT fk_demo_soft_order_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES demo_soft_customers(tenant_id, customer_id)
);

INSERT INTO demo_soft_customers (
    customer_id, tenant_id, email, full_name,
    deleted_at, deleted_by, delete_reason
)
VALUES
    (1, 10, 'an@example.com',   'An',         NULL, NULL, NULL),
    (2, 10, 'binh@example.com', 'Bình',       NULL, NULL, NULL),
    (3, 10, 'chi@example.com',  'Chi',
        TIMESTAMPTZ '2026-10-09 13:00:00+07', 'ops-1', 'Requested profile hiding'),
    (4, 10, 'an@example.com',   'Old An record',
        TIMESTAMPTZ '2026-10-02 09:00:00+07', 'ops-2', 'Archived record'),
    (5, 20, 'an@example.com',   'An other tenant',
        NULL, NULL, NULL),
    (6, 10, 'dung@example.com', 'Dũng',      NULL, NULL, NULL),
    (7, 10, 'em@example.com',   'Em',
        TIMESTAMPTZ '2026-10-08 08:00:00+07', 'ops-1', 'Decommissioned'),
    (8, 10, 'hoa@example.com',  'Hoa',       NULL, NULL, NULL);

INSERT INTO demo_soft_orders (
    order_id, tenant_id, customer_id, status, amount,
    deleted_at, deleted_by
)
VALUES
    (1001, 10, 1, 'PAID',    120.00, NULL, NULL),
    (1002, 10, 1, 'PAID',     80.00,
        TIMESTAMPTZ '2026-10-10 09:00:00+07', 'ops-1'),
    (1003, 10, 2, 'PAID',    200.00, NULL, NULL),
    (1004, 10, 3, 'PAID',     90.00, NULL, NULL),
    (1005, 10, 4, 'PAID',     50.00, NULL, NULL),
    (1006, 20, 5, 'PAID',    300.00, NULL, NULL),
    (1007, 10, 6, 'PENDING',   0.00, NULL, NULL),
    (1008, 10, 7, 'PAID',     70.00,
        TIMESTAMPTZ '2026-10-09 08:00:00+07', 'ops-1'),
    (1009, 10, 6, 'PAID',    150.00, NULL, NULL),
    (1010, 10, 8, 'PAID',     60.00,
        TIMESTAMPTZ '2026-10-11 08:00:00+07', 'ops-2');
```

### 3.1. Meaning of the Sample Data

| customer_id | tenant_id | email | Status |
| ---: | ---: | --- | --- |
| 1 | 10 | an@example.com | Active |
| 2 | 10 | binh@example.com | Active |
| 3 | 10 | chi@example.com | Soft-deleted |
| 4 | 10 | an@example.com | Soft-deleted, **shares email with customer 1** |
| 5 | 20 | an@example.com | Active in **another tenant** |
| 6 | 10 | dung@example.com | Active |
| 7 | 10 | em@example.com | Soft-deleted |
| 8 | 10 | hoa@example.com | Active, has only a soft-deleted order |

In tenant 10:

- There are **7 customers** in the table: **4 active** (1, 2, 6, 8) and **3 soft-deleted** (3, 4, 7).
- There are **9 orders** in the orders table, of which **3 are soft-deleted** (1002, 1008, 1010).
- There are **6 non-soft-deleted orders** (1001, 1003, 1004, 1005, 1007, 1009), yet **2 of them belong to soft-deleted customers** (1004 for customer 3 and 1005 for customer 4).
- If a report takes only **non-soft-deleted orders of active customers**, there are **4 orders** (1001, 1003, 1007, 1009), including **3 PAID** totaling **470.00**.

Customer 8 (Hoa) has only soft-deleted order 1010: this is an important test case illustrating **where LEFT JOIN must place child conditions**.

**Execution note:** data-modifying examples below typically use `BEGIN ... ROLLBACK` to observe behavior without altering the base demo tables. If you manually `COMMIT` examples, row counts in subsequent queries will change accordingly.

## 4. Default Queries: Fetch Only Active Records

Core rule when using `deleted_at`:

```sql
SELECT
    customer_id,
    tenant_id,
    email,
    full_name
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;
```

Result:

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 6 | Dũng |
| 8 | Hoa |

`IS NULL` is the proper SQL predicate for checking non-soft-deleted status. **Do not write**:

```sql
WHERE deleted_at = NULL
```

In standard SQL, comparing with `=` to NULL evaluates to **UNKNOWN**, not TRUE. That condition fails to match rows with NULL `deleted_at` as beginners often expect.

### 4.1. Three Read Scopes Usually Needed

**Active list** for day-to-day business:

```sql
SELECT *
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL;
```

**Trash bin** for users authorized to restore:

```sql
SELECT
    customer_id, full_name, deleted_at, deleted_by, delete_reason
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NOT NULL
ORDER BY deleted_at DESC, customer_id;
```

**All records list**, including both active and soft-deleted, strictly for authorized audit/admin workflows:

```sql
SELECT
    customer_id, full_name, deleted_at
FROM demo_soft_customers
WHERE tenant_id = 10
ORDER BY customer_id;
```

Never name all three queries "get customers" in code without distinguishing them. Method names and permissions must state **default active, deleted-only, or all**.

### 4.2. Tenant and Soft Delete Are Two Independent Filters

The condition:

```sql
WHERE tenant_id = 10
  AND deleted_at IS NULL
```

carries two separate meanings:

- `tenant_id = 10`: defines **the data scope the caller is authorized to access**.
- `deleted_at IS NULL`: selects **active records within that scope**.

Adding `deleted_at IS NULL` while forgetting tenant exposes other tenants' customers. Filtering tenant while forgetting `deleted_at` surfaces hidden records. In multi-tenant APIs, tenant must come from **server-side authentication context**, never trusting client-supplied tenant values.

## 5. Soft Deleting via Conditional UPDATE

Operation pattern:

```sql
UPDATE demo_soft_customers
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = 'staff-42',
    delete_reason = 'User requested hiding',
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 2
  AND deleted_at IS NULL
RETURNING
    customer_id, full_name, deleted_at, deleted_by;
```

This is `UPDATE`, not `DELETE`. The predicate `deleted_at IS NULL` ensures **only currently active rows transition**.

### 5.1. Practicing Without Persisting Changes

```sql
BEGIN;

UPDATE demo_soft_customers
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = 'staff-42',
    delete_reason = 'Soft delete test',
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 2
  AND deleted_at IS NULL
RETURNING customer_id, full_name, deleted_at;

SELECT customer_id, full_name
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;

ROLLBACK;
```

Inside the transaction, after UPDATE, customer 2 **is no longer in the active list** for that transaction. `ROLLBACK` restores the initial state. In real operations, after verification and audit logging, use **COMMIT** instead of ROLLBACK.

### 5.2. Why Include the Status Condition in WHERE?

Suppose two concurrent requests try to delete the same customer:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = :id;
```

The second request can **overwrite the earlier deletion timestamp**, corrupting audit metadata. Using:

```sql
WHERE customer_id = :id
  AND deleted_at IS NULL
```

the first request marks the row deleted, and the second request affects **0 rows**. The application can treat 0 as "already deleted" or return a specific status per API contract; crucially, it **never silently overwrites the first deletion's metadata**.

### 5.3. Scoping UPDATE Properly

Dangerous command:

```sql
-- DO NOT run: missing WHERE, will mark every customer deleted!
UPDATE demo_soft_customers
SET deleted_at = CURRENT_TIMESTAMP;
```

With soft delete, forgetting WHERE does not erase rows physically, yet still makes **every customer vanish from active screens**, causing a major outage.

In production:

- Use primary or business keys **paired with tenant**.
- Check affected rows via `RETURNING` or driver row count.
- Enforce transactions and explicit UPDATE privileges.
- For bulk soft deletes, preview counts with SELECT and confirm per policy.

## 6. Restoring via UPDATE: It's Not Always Just SET NULL

Basic restore:

```sql
UPDATE demo_soft_customers
SET deleted_at = NULL,
    deleted_by = NULL,
    delete_reason = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 3
  AND deleted_at IS NOT NULL
RETURNING customer_id, full_name, deleted_at;
```

In the sample data, customer 3 (Chi) is deleted and no other active customer uses `chi@example.com`, so restoration can succeed.

Practice inside a transaction:

```sql
BEGIN;

UPDATE demo_soft_customers
SET deleted_at = NULL,
    deleted_by = NULL,
    delete_reason = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 3
  AND deleted_at IS NOT NULL
RETURNING customer_id, full_name, deleted_at;

SELECT customer_id, full_name
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;

ROLLBACK;
```

Before rolling back, the active list in tenant 10 temporarily holds **5 customers**. After ROLLBACK, it returns to **4**. For real restoration, run business checks first and COMMIT.

### 6.1. Do Not Lose Deletion History

Resetting `deleted_by` and `delete_reason` to NULL makes sense if those columns represent **current deletion state metadata only**. However, a serious audit trail records events:

```text
customer_id=3, action=SOFT_DELETE, actor=ops-1, at=...
customer_id=3, action=RESTORE, actor=staff-42, at=...
```

in a separate log table or immutable audit store per policy. If only `deleted_at` exists and restoration sets it to NULL, prior deletion history is **no longer traceable from the current row**.

### 6.2. Restoration Requires Authorization

A user permitted to **read** deleted records is not automatically permitted to **restore** them. A reviewer may inspect archived profiles for reconciliation without being allowed to reactivate them. Check restore permissions at the application and/or database layer alongside tenant, state, and business constraints.

## 7. UNIQUE Constraints with Soft-Deleted Data

This is one of the most common soft-delete challenges.

Suppose business rules state: **within the same tenant, no two active customers may share an email**. Once a customer is soft-deleted, that email may be reused by a new customer. Yet writing:

```sql
UNIQUE (tenant_id, email)
```

across the entire table keeps deleted rows under the constraint, **blocking email reuse**.

In PostgreSQL, we created a **unique partial index**:

```sql
CREATE UNIQUE INDEX uq_demo_soft_active_email
ON demo_soft_customers (
    tenant_id,
    lower(email)
)
WHERE deleted_at IS NULL;
```

Meaning:

- Only rows with `deleted_at IS NULL` participate in uniqueness.
- Uniqueness scope is `(tenant_id, lower(email))`.
- One email can have one **active** row and multiple **deleted** rows within the same tenant.
- The same email can be active in **two different tenants**.

In the sample data:

```text
tenant 10, customer 1, an@example.com, ACTIVE
tenant 10, customer 4, an@example.com, DELETED
tenant 20, customer 5, an@example.com, ACTIVE
```

These three rows do not violate the partial index.

### 7.1. Restoration Can Fail Due to UNIQUE

If restoring customer 4:

```sql
-- Example expected to trigger unique_violation in PostgreSQL:
UPDATE demo_soft_customers
SET deleted_at = NULL
WHERE tenant_id = 10
  AND customer_id = 4;
```

customer 4 would become **active in tenant 10** with the same email as customer 1, violating `uq_demo_soft_active_email`. PostgreSQL **rejects the UPDATE** rather than arbitrarily picking one to overwrite.

**Never run this intentionally failing example inside a transaction containing subsequent operations** without error handling or savepoints: a SQL error puts a PostgreSQL transaction into aborted state until ROLLBACK.

### 7.2. Handling Conflicts During Restore

Depending on business rules, you can:

1. **Reject restore**, reporting that the email is currently used by an active record.
2. **Require an email change** before restoring, if login identity allows and ownership is verified.
3. **Merge profiles** via a dedicated workflow reconciling linked records; never auto-delete the active profile.
4. **Transfer email ownership** under controlled policy with auditing and security checks.

Never disable UNIQUE just to push the restore through, as that leaves two active records sharing a key that login/lookup queries cannot handle cleanly.

### 7.3. Why Putting `deleted_at` in UNIQUE Doesn't Cleanly Solve It

A seemingly clever constraint:

```sql
UNIQUE (tenant_id, email, deleted_at)
```

is not equivalent to "only one active email," because in many DBMSs (including standard PostgreSQL configuration), NULLs in UNIQUE have special semantics and **multiple rows with NULL `deleted_at` can still coexist**. Conversely, two deleted rows with different timestamps also form distinct tuples.

Use mechanisms truly matching your DBMS and state rules instead of tossing `deleted_at` into UNIQUE without checking NULL semantics.

## 8. Counting Data: COUNT(*) Does Not Exclude Deleted Rows Automatically

Total customer rows in tenant 10:

```sql
SELECT COUNT(*) AS all_customer_rows
FROM demo_soft_customers
WHERE tenant_id = 10;
-- 7
```

**Active** customers:

```sql
SELECT COUNT(*) AS active_customers
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL;
-- 4
```

Soft-deleted customers:

```sql
SELECT COUNT(*) AS deleted_customers
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NOT NULL;
-- 3
```

All three COUNTs are accurate for **their respective selected sets**. Mistakes happen not in COUNT itself, but when report authors forget to clarify what they are counting:

- All stored rows in the database?
- Active customers?
- Deleted customers in trash?
- Customers active at a historical point in time?

Never label all of them "total customers" without qualification.

### 8.1. GROUP BY State

PostgreSQL:

```sql
SELECT
    CASE
        WHEN deleted_at IS NULL THEN 'ACTIVE'
        ELSE 'SOFT_DELETED'
    END AS record_state,
    COUNT(*) AS customer_count
FROM demo_soft_customers
WHERE tenant_id = 10
GROUP BY
    CASE
        WHEN deleted_at IS NULL THEN 'ACTIVE'
        ELSE 'SOFT_DELETED'
    END
ORDER BY record_state;
```

Result: `ACTIVE = 4`, `SOFT_DELETED = 3`. This is a **state-governance report**, intentionally inspecting both deleted and active records—distinct from default operational lists showing active only.

## 9. JOINs: Decide Soft-Delete Filtering for Both Parent and Child Tables

Soft delete easily introduces bugs in JOIN queries. `JOIN` does not automatically know which table's `deleted_at` to filter.

### 9.1. JOIN Fetching Active Customers' Orders Without Filtering Active Orders

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.amount,
    o.deleted_at AS order_deleted_at
FROM demo_soft_customers AS c
JOIN demo_soft_orders AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id
WHERE c.tenant_id = 10
  AND c.deleted_at IS NULL
ORDER BY c.customer_id, o.order_id;
```

This returns soft-deleted order **1002** of customer 1 and **1010** of customer 8, because only **c** was filtered, not **o**.

For "only active orders of active customers," add:

```sql
AND o.deleted_at IS NULL
```

With an `INNER JOIN`, placing pure `o.deleted_at IS NULL` in `WHERE` vs. `ON` gives the same row set. With a **LEFT JOIN**, placement changes the outcome.

### 9.2. LEFT JOIN: Put Child Active Condition in ON

To list **all active customers**, even those without active orders, along with their active order counts:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS active_order_count,
    COALESCE(
        SUM(o.amount) FILTER (WHERE o.status = 'PAID'),
        0
    ) AS active_paid_amount
FROM demo_soft_customers AS c
LEFT JOIN demo_soft_orders AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id
   AND o.deleted_at IS NULL
WHERE c.tenant_id = 10
  AND c.deleted_at IS NULL
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result:

| customer_id | Customer | active_order_count | active_paid_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 1 | 120.00 |
| 2 | Bình | 1 | 200.00 |
| 6 | Dũng | 2 | 150.00 |
| 8 | Hoa | 0 | 0.00 |

**Why does Hoa still appear?** Putting `o.deleted_at IS NULL` inside `ON` disqualifies soft-deleted order 1010 from matching, yet `LEFT JOIN` still preserves **Hoa's customer row with NULL order columns**. `COUNT(o.order_id)` evaluates properly to 0, not 1.

### 9.3. Pitfall: Filtering Child in WHERE After LEFT JOIN

Look at:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM demo_soft_customers AS c
LEFT JOIN demo_soft_orders AS o
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id
WHERE c.tenant_id = 10
  AND c.deleted_at IS NULL
  AND o.deleted_at IS NULL;
```

For Hoa, the JOIN **found order 1010** (because ON checked only keys), yet that row has `o.deleted_at IS NOT NULL`, so WHERE drops it. SQL **does not recreate a NULL-padded row** after WHERE filters it out. Result: **Hoa disappears**, violating the requirement to keep all active customers.

Conversely, if a customer **has zero orders in the table**, LEFT JOIN produces a NULL-padded row where `o.deleted_at IS NULL` in WHERE is TRUE, so that customer still appears. That makes the bug **hard to spot** unless test data includes "only soft-deleted children."

**Safe pattern for preserving the parent table:** put child validity conditions inside `ON`, and parent validity conditions inside the outer `WHERE`.

### 9.4. COUNT(*) or COUNT(o.order_id)?

After a LEFT JOIN, an active customer with no active orders still has **one customer row** with NULL order columns. `COUNT(*)` returns 1. `COUNT(o.order_id)` counts only rows with non-NULL `order_id`, accurately counting **actual orders**.

```sql
COUNT(o.order_id)
```

differs from:

```sql
COUNT(*)
```

in this context. Never swap in `COUNT(*)` just to shorten the query.

## 10. Reporting Active Orders vs. Active Customers: Definitions Differ

In sample tenant 10:

```sql
-- A. Non-soft-deleted orders, regardless of whether customer is soft-deleted.
SELECT COUNT(*) AS active_order_rows
FROM demo_soft_orders
WHERE tenant_id = 10
  AND deleted_at IS NULL;
-- 6
```

Versus another requirement:

```sql
-- B. Only non-soft-deleted orders belonging to active customers.
SELECT COUNT(*) AS active_orders_of_active_customers
FROM demo_soft_orders AS o
JOIN demo_soft_customers AS c
    ON c.tenant_id = o.tenant_id
   AND c.customer_id = o.customer_id
WHERE o.tenant_id = 10
  AND o.deleted_at IS NULL
  AND c.deleted_at IS NULL;
-- 4
```

Both **6** and **4** are right for their respective definitions. They differ because orders **1004 and 1005** are not soft-deleted, while their owning customers **are soft-deleted**.

### 10.1. Never Hide Historical Orders from Financial Reports by Default

A paid order still belongs in accounting reports **even if the customer profile was hidden from CRM**. If a revenue report accidentally injects `c.deleted_at IS NULL` by reusing an ORM "default scope," reported revenue drops without any actual refund.

Distinguish:

- **Active customer management UI**: filter active customers.
- **Active order list**: filter active orders per rules.
- **Recorded historical revenue**: rely on transaction/accounting status and adjustment policies rather than blindly dropping orders of archived customers.

**Soft-delete state is an attribute of one entity**, not an automatic override of every related entity's legal or financial standing.

### 10.2. Revenue Scope Depends on Requirements

In tenant 10, for **non-soft-deleted orders of active customers**, total `PAID` amount is:

```sql
SELECT COALESCE(SUM(o.amount), 0) AS paid_amount
FROM demo_soft_orders AS o
JOIN demo_soft_customers AS c
    ON c.tenant_id = o.tenant_id
   AND c.customer_id = o.customer_id
WHERE o.tenant_id = 10
  AND o.deleted_at IS NULL
  AND c.deleted_at IS NULL
  AND o.status = 'PAID';
-- 470.00
```

Without **filtering active customers**, total non-soft-deleted PAID orders in tenant 10 is **610.00**, adding 90.00 and 50.00 from the two archived customers. Which figure is right depends on the **metric definition**, not on forcing every table active-only.

## 11. Foreign Keys and Soft Delete: FKs Ignore deleted_at Automatically

The foreign key:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES demo_soft_customers(tenant_id, customer_id)
```

ensures each order references **a physically existing customer row** with that key pair. When a customer is soft-deleted:

```sql
UPDATE demo_soft_customers
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = 3;
```

the customer row **still exists**, so orders' foreign keys pointing to that customer remain valid.

### 11.1. `ON DELETE CASCADE` Does Not Run on Soft Delete

A foreign key with `ON DELETE CASCADE` triggers when the parent row undergoes a **physical DELETE** under DBMS-supported rules. Because soft delete is only `UPDATE deleted_at`, it **does not trigger the FK's ON DELETE CASCADE mechanism**.

If business rules require "soft-deleting a customer also soft-deletes child records," you must design this explicitly:

- A transaction updating both parent and children.
- Triggers or a service layer enforcing the policy.
- Default queries hiding children when the parent is inactive, **without actually altering child row states**.
- A dedicated relationship/retention management structure.

No single option fits every table. For example, **never automatically soft-delete payment transactions** merely because a customer requested hiding their profile; transactions may need to remain active under accounting policy.

### 11.2. Controlled Cascade Pattern

Suppose a product has a `customer_drafts` table holding draft data only, and policy allows soft-deleting all drafts along with the customer. A transaction can run:

```sql
BEGIN;

UPDATE customer_drafts
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = :actor_id
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND deleted_at IS NULL;

UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = :actor_id
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND deleted_at IS NULL;

COMMIT;
```

This is a **hypothetical placeholder table pattern**, not executable as-is against the demo tables (the `customer_drafts` table has not been created). A transaction ensures all updates commit or roll back together per DBMS mechanics.

If the application allows concurrent creation of new drafts, simply grouping two UPDATEs in a transaction **may not stop another request from inserting a new draft at the exact moment of deletion**. You must coordinate parent row locking, state verification in the child write transaction, and appropriate concurrency controls.

### 11.3. Do Not Blindly Restore All Child Rows

A child order or record may have been soft-deleted **earlier for an independent reason**. When restoring the parent, do not run:

```sql
-- Logically dangerous: restores every deleted child!
UPDATE child_records
SET deleted_at = NULL
WHERE parent_id = :id;
```

If you need to restore children deleted **as part of the same cascade operation**, store a **delete batch ID** or deletion-source metadata so only rows affected by that operation are restored, while verifying each business rule. Restoring a parent may require keeping individually deleted children untouched.

## 12. Choosing How to Filter Child Rows: ON, WHERE, EXISTS, and NOT EXISTS

Not every problem requires a JOIN to return child data.

### 12.1. Active Customers with at Least One Active Order

```sql
SELECT
    c.customer_id, c.full_name
FROM demo_soft_customers AS c
WHERE c.tenant_id = 10
  AND c.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM demo_soft_orders AS o
      WHERE o.tenant_id = c.tenant_id
        AND o.customer_id = c.customer_id
        AND o.deleted_at IS NULL
  )
ORDER BY c.customer_id;
```

In the sample dataset, the result is customers **1, 2, and 6**; customer 8 has only a deleted order, so it does not satisfy EXISTS. `EXISTS` checks whether **at least one** matching row exists without duplicating customer rows when they have multiple orders.

### 12.2. Active Customers with No Active Orders

```sql
SELECT
    c.customer_id, c.full_name
FROM demo_soft_customers AS c
WHERE c.tenant_id = 10
  AND c.deleted_at IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM demo_soft_orders AS o
      WHERE o.tenant_id = c.tenant_id
        AND o.customer_id = c.customer_id
        AND o.deleted_at IS NULL
  )
ORDER BY c.customer_id;
-- Hoa (customer_id = 8).
```

The condition `o.deleted_at IS NULL` must sit **inside EXISTS/NOT EXISTS** if the requirement considers only active orders. If forgotten, customer 8 is misclassified as "already having an order" because order 1010 still sits in the table despite being soft-deleted.

### 12.3. Do Not Carelessly Use `NOT IN` with NULLs

If a subquery uses `NOT IN` and can return NULL, SQL three-valued logic can yield unexpected results. For "no active order exists," `NOT EXISTS` with explicit relational keys is generally much safer and easier to control.

## 13. Views to Centralize Active-Read Rules

When many queries must repeat:

```sql
WHERE tenant_id = :tenant_id
  AND deleted_at IS NULL
```

developers can easily forget one predicate. One solution is creating an **active-only view**, for example in PostgreSQL:

```sql
CREATE TEMP VIEW demo_active_customers AS
SELECT
    customer_id,
    tenant_id,
    email,
    full_name,
    created_at,
    updated_at
FROM demo_soft_customers
WHERE deleted_at IS NULL;
```

Application query:

```sql
SELECT customer_id, full_name
FROM demo_active_customers
WHERE tenant_id = 10
ORDER BY customer_id;
```

Views make object names reflect **data scope**. However, a view **does not automatically enforce tenant isolation** if a user queries without a tenant filter. And if the application still holds direct SELECT permissions on the base table, it can still inadvertently read deleted records.

### 13.1. An Active View Is Not an Immutable History

A view defines a query reading current data. When rows are soft-deleted or restored, the view output changes. It does not store **who deleted a row** or **whether a row was active at an earlier point in time**. Historical requirements need dedicated audit/event logs or temporal data models.

### 13.2. View Naming and Administrative Scopes

You can organize clear separations:

```text
active_customers   -> active rows only
deleted_customers  -> soft-deleted rows only, restricted access
customers          -> base table, not used directly in routine business logic
```

Decisions on granting SELECT privileges on views, tables, schemas, and roles depend on the DBMS. Avoid creating an `all_customers` view and granting unnecessarily broad permissions.

## 14. ORMs and "Default Scopes" Are Not Enough as the Sole Guardrail

Many ORMs provide built-in soft-delete features that automatically append active filters to standard queries. While convenient, this carries risks:

- Raw SQL or stored procedures may **bypass the scope**.
- Complex JOINs/CTEs may filter only some tables rather than all.
- Admin workflows needing **deleted rows included** may require special bypass flags.
- Financial reports may need historical retention and must not silently hide all deleted records.
- Caches, search indexes, and data warehouses can fall out of sync without explicit updates.
- Bulk UPDATEs may skip entity callbacks/hooks that ORMs normally invoke per entity.

Therefore:

1. Define **read-scope policies** in a reusable data-access layer.
2. Audit raw SQL queries, reports, background jobs, and search pipelines.
3. Separate access paths for **active**, **deleted**, and **all with permission**.
4. Enforce **database constraints** for critical invariants such as uniqueness.
5. Never treat a default scope as a substitute for authentication or authorization.

ORM API names vary across frameworks and versions; the SQL principle remains that **state filters belong at the proper query layer**.

## 15. Optimizing Active Queries with Partial/Filtered Indexes

In a system with millions of deleted rows where most queries read only active records, indexes can be defined conditionally.

PostgreSQL:

```sql
CREATE INDEX idx_demo_soft_active_customers_tenant
ON demo_soft_customers (tenant_id, customer_id)
WHERE deleted_at IS NULL;
```

This index contains only rows matching the active predicate. It can serve:

```sql
SELECT customer_id, full_name
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;
```

Never assert that the optimizer will **always use** the index: on small tables, a sequential scan can be cheaper; on queries where the planner cannot prove predicate implication, the index may likewise be skipped.

### 15.1. Index for Active Orders

```sql
CREATE INDEX idx_demo_soft_active_orders_customer
ON demo_soft_orders (tenant_id, customer_id, order_id)
WHERE deleted_at IS NULL;
```

This index aligns structurally with queries searching active orders by tenant and customer. Still, data volume, selectivity, `ORDER BY`, and table statistics determine the actual plan.

### 15.2. Why Not Put `deleted_at` in Every Index Mechanically?

A regular index:

```sql
CREATE INDEX idx_example ON customers (deleted_at, tenant_id);
```

is not always better than a partial index for active queries, and can increase write overhead and storage size. Evaluate core query patterns first: active reads, trash reads, age-based purges, key lookups, time sorting, and email searches.

### 15.3. EXPLAIN for Active Queries

```sql
EXPLAIN
SELECT customer_id, email
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;
```

In PostgreSQL, `EXPLAIN` shows the **estimated plan**. In an appropriate test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, email
FROM demo_soft_customers
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY customer_id;
```

`EXPLAIN ANALYZE` actually executes the SELECT query and reports row counts, timings, and buffer usage. The demo table holds only a handful of rows, which is insufficient to benchmark indexes for multi-million-row systems.

## 16. Comparing Active-Unique Constraints Across DBMSs

**Common requirement:** no two **active** customers may share an email within the same tenant; deleted customers do not block new emails, while restores must detect conflicts.

### 16.1. PostgreSQL: Unique Partial Index

```sql
CREATE UNIQUE INDEX uq_customers_active_email
ON customers (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

This is the standard PostgreSQL pattern. For emails, `lower(email)` is just one example of a comparison rule; systems may require dedicated normalization/collation rules and domain-specific email policies.

### 16.2. SQL Server: Unique Filtered Index

```sql
CREATE UNIQUE INDEX uq_customers_active_email
ON dbo.customers (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
```

SQL Server provides **filtered indexes**; the syntax above assumes `normalized_email` is stored or validly computed per the application schema. Case-insensitivity also depends on collation or normalization rules. Do not blindly copy PostgreSQL's `lower(email)` expression-index syntax into SQL Server without checking indexed/computed column requirements.

### 16.3. SQLite: Partial Index

SQLite supports partial indexes in supporting versions:

```sql
CREATE UNIQUE INDEX uq_customers_active_email
ON customers (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

SQLite commonly stores timestamps as strings or numbers depending on schema; ensure `deleted_at` stores true **SQL NULL** when active, not `'NULL'` or `''`.

### 16.4. MySQL: Generated Column and UNIQUE

MySQL does not support unique filtered indexes using PostgreSQL syntax. A common approach is a **generated column** returning NULL for deleted rows paired with a UNIQUE index (since MySQL UNIQUE allows multiple NULL values as desired):

```sql
-- MySQL 8.x, pattern for existing tables and columns.
ALTER TABLE customers
ADD COLUMN active_email VARCHAR(255)
    GENERATED ALWAYS AS (
        CASE
            WHEN deleted_at IS NULL THEN LOWER(email)
            ELSE NULL
        END
    ) STORED,
ADD UNIQUE KEY uq_customers_active_email (
    tenant_id, active_email
);
```

When active, `active_email` holds the normalized email. When deleted, it becomes NULL and does not block another active email. This pattern assumes `tenant_id NOT NULL` and that emails fit the generated column's length/charset/collation. Test carefully with long emails, Unicode, charsets, collations, and your specific MySQL/MariaDB version.

### 16.5. Oracle: Function-Based Unique Index

On Oracle versions supporting the corresponding expression syntax, you can index an expression that yields NULL for deleted rows:

```sql
CREATE UNIQUE INDEX uq_customers_active_email
ON customers (
    CASE WHEN deleted_at IS NULL THEN tenant_id END,
    CASE WHEN deleted_at IS NULL THEN LOWER(email) END
);
```

The goal is for only active rows to produce non-NULL key pairs. Oracle has distinct rules for empty strings/NULLs, collations, and expression indexes; verify against your actual schema and version. If any key component can be NULL, verify UNIQUE semantics rather than assuming PostgreSQL behavior.

**Cross-system takeaway:** active state is expressed by a predicate, while **only one active key** must be enforced at the database layer using whatever mechanism the DBMS actually supports.

## 17. Concurrency Contention: Two Operations on the Same Row

Suppose two requests run nearly concurrently:

```text
Request A: Soft DELETE customer 2
Request B: RESTORE customer 2
```

Or:

```text
Request A: RESTORE customer 4 (email an@example.com)
Request B: CREATE new customer with the same email
```

If logic is merely:

```text
SELECT to check no conflict
UPDATE/INSERT
```

then **between the SELECT and UPDATE/INSERT**, another transaction can modify the data. This is a *check-then-act race* bug.

### 17.1. Conditional Atomic UPDATE

PostgreSQL:

```sql
UPDATE demo_soft_customers
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = 'staff-42',
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 2
  AND deleted_at IS NULL
RETURNING customer_id, deleted_at;
```

An UPDATE statement executes atomically under database transaction rules. If the row was already soft-deleted before condition evaluation and execution, it will no longer be updated as an active row. The application must inspect **the affected row count**.

### 17.2. Unique Index Is the Final Line of Defense

Two requests may both see an available email in earlier SELECTs. A **unique index** is the database layer that preserves the invariant "no two active records share an email" under proper concurrency. Applications must translate **unique-violation** errors into domain responses rather than treating all errors as opaque system failures.

In PostgreSQL, unique violations typically raise SQLSTATE **23505**. When catching errors in application code, inspect the exact constraint/index name instead of assuming every 23505 error means "email already in use."

### 17.3. Optimistic Locking with a Version Column

A production table may add:

```sql
version BIGINT NOT NULL DEFAULT 0
```

When updating:

```sql
-- Pattern using a version column on a hypothetical business table.
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
  AND deleted_at IS NULL
  AND version = :expected_version;
```

If 0 rows update, the application checks whether the record was deleted, its version changed, the ID does not exist, or access is denied. Versioning helps when one user opens an edit form while someone else soft-deletes the record, preventing stale edits from overwriting newer state.

### 17.4. Avoid Accidentally Updating Archived Rows

A name-edit command:

```sql
UPDATE demo_soft_customers
SET full_name = 'New name'
WHERE tenant_id = 10
  AND customer_id = 3;
```

can modify a **soft-deleted row**. If business rules allow editing active records only, add:

```sql
AND deleted_at IS NULL
```

Not only SELECT queries need state filters; **routine UPDATEs** also need active conditions to avoid mutating archived data unintentionally.

## 18. Restoring with Business-Rule Validation

Beyond checking email uniqueness, restoring may require checking:

- The record has not exceeded its allowed restoration window.
- Both tenant and actor still hold restore permissions.
- The parent/organization account is still active.
- Identifiers, phone numbers, usernames, or slugs have not been reassigned.
- Legal status does not prohibit restoration.
- All required references remain intact for active usage.
- No purge/anonymization event has stripped required data.

Pseudo-workflow pattern:

```text
BEGIN
  Lock or conditionally update the record to restore
  Verify tenant + permissions + deadline + parent status
  Verify business constraints
  UPDATE deleted_at = NULL
  Let unique/FK/check constraints enforce consistency
  Write audit entry within appropriate transaction
COMMIT

If conflict: ROLLBACK and return an appropriate reason
```

### 18.1. Restoration Time Window Constraints

If policy permits restoration within **30 days** of deletion:

```sql
UPDATE demo_soft_customers
SET deleted_at = NULL,
    deleted_by = NULL,
    delete_reason = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 10
  AND customer_id = 3
  AND deleted_at IS NOT NULL
  AND deleted_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
RETURNING customer_id;
```

This is a **conditional pattern**. Sample data records `deleted_at` in October 2026, so running on a different current date produces date-dependent results. If policy defines an exact UTC interval, define "30 days" units and timezone explicitly.

Do not casually use `CURRENT_DATE - deleted_at` when policy specifies **30 × 24 hours**; calendar dates and exact elapsed durations can diverge across DST transitions.

### 18.2. Do Not Miswrite NULL Predicates

```sql
WHERE deleted_at != NULL
```

does not mean "currently deleted." You must write:

```sql
WHERE deleted_at IS NOT NULL
```

With timestamp-based soft deletes, `IS NULL` and `IS NOT NULL` appear throughout read, soft-delete, and restore queries.

## 19. APIs and State Semantics

A service might expose:

```text
GET    /customers              -> active list
GET    /customers/{id}         -> single active customer
DELETE /customers/{id}         -> soft delete if permitted
POST   /customers/{id}/restore -> conditional restore
GET    /customers/trash        -> deleted list for authorized roles
```

This is an illustrative design, not a mandatory protocol.

### 19.1. GET on a Deleted Record

A query:

```sql
SELECT customer_id, full_name
FROM demo_soft_customers
WHERE tenant_id = 10
  AND customer_id = 3
  AND deleted_at IS NULL;
```

returns **0 rows** because customer 3 is archived, even though the row remains in the database. An API may return **404** to avoid leaking existence of hidden records, or **410 Gone** if contract and authorization allow disclosing deleted status. Never assume all soft-delete APIs must return identical HTTP statuses.

### 19.2. Repeated DELETE

If a first soft DELETE succeeds, a second request may match 0 rows due to the active predicate. Some APIs return 204 meaning "target is already inactive," while others return a different status. Crucially, **repeated calls must not overwrite the original deletion timestamp or actor**, and the behavior must be documented.

### 19.3. Restore Must Be Authorized Separately

Do not turn a restore endpoint into "UPDATE deleted_at NULL for any client-provided id." Enforce authorization, tenant checks, lifecycle status, UNIQUE checks, auditing, and sensitive-data restoration policies. Otherwise, a user could unhide data deliberately suppressed for administrative reasons.

## 20. Change Logging and Preserving History

Soft delete retains the current row, yet **does not automatically record every state transition**.

Suppose a record undergoes:

```text
2026-10-01: CREATE customer 3
2026-10-09: SOFT_DELETE customer 3
2026-10-12: RESTORE customer 3
2026-11-02: SOFT_DELETE customer 3
```

If only `deleted_at` is stored, by period end the table only reflects the **current deletion** on Nov 02. The earlier two transitions are gone from the row itself.

### 20.1. Audit Event Model

A dedicated table can log:

```text
customer_audit_events
  event_id
  tenant_id
  customer_id
  action           -- CREATED, SOFT_DELETED, RESTORED, UPDATED
  actor_id
  occurred_at
  request_id
  old_state
  new_state
  reason
```

Performing soft delete and audit insertion in the same transaction prevents state changes from committing without business audit logs. Design retention, audit data security, and tamper/deletion protections accordingly; audit logs may contain sensitive data and must not be broadly readable.

### 20.2. Auditing Differs from Event Sourcing

Auditing records **operation history** for traceability; event sourcing uses events as the authoritative source from which state is materialized under a defined model. Adding an audit table alongside `deleted_at` does not automatically make a system event-sourced. Nor should you claim exact past-state reconstruction if the audit log does not capture every impactful mutation.

### 20.3. Do Not Use `deleted_at` to Reconstruct Arbitrary Points in Time

An "as of" query such as:

```sql
WHERE created_at <= :as_of
  AND (deleted_at IS NULL OR deleted_at > :as_of)
```

can only approximate point-in-time state in a model with **no restores, no history edits, and matching `created_at`/`deleted_at` semantics**. If a row was deleted, restored, and deleted again, a single `deleted_at` column lacks sufficient history to know whether it was active at every prior moment.

When exact **historical as-of queries** are needed, use versioned/temporal tables, full change logs, or an explicit `valid_from`/`valid_to` model rather than inferring from current soft-delete state.

## 21. Time-Based Reporting Metrics: Miscounting from Current State

Suppose a report asks:

> "How many customers were active on Oct 01?"

Running today:

```sql
SELECT COUNT(*)
FROM customers
WHERE created_at <= TIMESTAMPTZ '2026-10-02 00:00:00+07'
  AND deleted_at IS NULL;
```

counts "customers created before the cutoff **and still active at query execution time**," not necessarily those active **on Oct 01**. A customer active throughout October but deleted in November gets excluded by this query.

For accurate historical reporting, systems may need:

- Daily active count snapshots;
- Versioned lifecycle tables;
- Complete `CREATE/DELETE/RESTORE` event logs to reconstruct state;
- Temporal tables if supported and configured in the DBMS.

Never let a **current-list** `deleted_at IS NULL` filter leak into every **historical report**. That is a common business bug when sharing repositories or ORM default scopes.

## 22. Impact on Search, Caching, and Sync Pipelines

In modern systems, customer data lives outside SQL tables as well:

```text
Database (source of truth)
    |
    +--> Cache / Redis
    +--> Search index
    +--> Data warehouse
    +--> Event consumers / CRM / email service
```

When `deleted_at` changes from NULL to a timestamp, subsequent DB SELECTs hide the row properly. Yet if caches are not invalidated or search indexes lag behind, users still see stale data.

### 22.1. Emitting State-Change Events

An architecture may publish:

```text
CustomerSoftDeleted {
  tenant_id,
  customer_id,
  deleted_at,
  version
}

CustomerRestored {
  tenant_id,
  customer_id,
  restored_at,
  version
}
```

Consumers use version/idempotency keys to update search and caches in order. If a RESTORE event follows a DELETE yet network reordering delivers RESTORE first, missing version/checkpoint checks can leave search indexes showing the wrong state.

### 22.2. Soft Delete vs. CDC Tombstones

In Change Data Capture (CDC), a *tombstone* often represents **removing a key from a stream or compacted log**. Soft delete, by contrast, is a **column UPDATE** in a SQL table. The two are not automatically identical: a CDC pipeline emits an UPDATE to `deleted_at`, not a physical DELETE event. Explicit CDC transformation rules are required if downstream consumers should treat soft deletes as removals.

### 22.3. Error Notifications and Sensitive Data

Do not include full archived rows, emails, or delete reasons in messages where downstream consumers do not need them. Events should carry only required keys and metadata, protected with access control. "Retained for restoration" is not justification for broad read access to sensitive soft-deleted data.

## 23. Hard Delete, Retention, and Legal Deletion Requests

**Soft delete does not remove data from a system.** If an individual requests personal data erasure under policy or legal mandate, simply setting `deleted_at` leaves data intact in databases, backups, caches, logs, and warehouses. Soft delete **does not satisfy** actual erasure or anonymization obligations on its own.

A system may distinguish:

1. **Immediate soft delete:** users stop seeing or using the row.
2. **Restore window:** e.g., 30-day trash bin if permitted.
3. **Purge/anonymization:** after retention expires or upon valid legal basis, physically delete or scrub identifying fields per policy.
4. **Replica handling:** caches, search, analytics, archives, and backups handled per schedule, recoverability, and retention duties.

### 23.1. Do Not Recklessly Hard-Delete While FKs Exist

In our sample dataset, customer 3 is referenced by order 1004. Because the FK is active, `DELETE FROM demo_soft_customers WHERE customer_id=3` may be **blocked** due to child references. That protects data integrity—it is not an error to fix by hastily "disabling FKs."

When purging, determine:

- Should transactions be kept while **anonymizing customer identity**?
- May child rows be deleted?
- Do regulations require retaining vouchers/records?
- Which keys must remain for reconciliation?
- How does deletion affect data copies and audit history?

Never apply `ON DELETE CASCADE` broadly just to "clean up" without understanding business constraints.

### 23.2. Previewing Eligible Rows Before Purge

PostgreSQL:

```sql
SELECT
    tenant_id,
    customer_id,
    deleted_at
FROM demo_soft_customers
WHERE deleted_at IS NOT NULL
  AND deleted_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
ORDER BY deleted_at, customer_id;
```

This **previews** rows eligible under a hypothetical 90-day policy. Do not blindly proceed to physical DELETE based solely on age: check legal holds, FKs, backups, permissions, and approval workflows. Purge executions require independent auditing and reconciliation.

### 23.3. Retention Differs from Restoration Window

"Restorable for 30 days" does not imply "physically purged at exactly 30 days." Transaction records may need longer retention for accounting compliance; conversely, a valid erasure request may require faster processing under applicable law. Both timelines must come from policy and legal requirements, not guesses from trash-bin UI labels.

## 24. Migration: Adding Soft Delete to an Existing Table

Suppose an application previously had only:

```text
customers(customer_id, tenant_id, email, full_name)
```

and now needs soft delete. A migration must consider:

### 24.1. Adding a Nullable Column

PostgreSQL:

```sql
ALTER TABLE customers
ADD COLUMN deleted_at TIMESTAMPTZ NULL;
```

Existing rows receive NULL `deleted_at`, meaning active by convention. This is typically natural when historical rows represent active records.

### 24.2. Converting Uniqueness

If the table enforces unique `(tenant_id,email)` across **all rows**, adding a partial index **does not drop the old unique constraint**. While the old constraint stays active, emails used by deleted rows still cannot be reused.

Perform a controlled migration:

1. Assess existing data and email normalization rules.
2. Create the new active unique index appropriately and verify conflicts.
3. Convert or drop the table-wide constraint **only when** no longer required by business rules.
4. Review impacts on FKs, UPSERT/ON CONFLICT statements, and constraint-dependent SQL.
5. Maintain a rollback plan and avoid any window lacking database-level uniqueness protection.

Never drop the old unique constraint before replacement enforcement is live under concurrent writes. Online rollout steps depend on table size, version, and DBMS locking behavior.

### 24.3. Updating Every Read/Write Path

Inventory:

- List, detail, and search SELECT queries.
- JOINs, reports, and dashboards.
- Routine UPDATE and DELETE operations.
- Admin and restore APIs.
- Caches, search, warehouse pipelines, and exports.
- Sync jobs, emailers, and notification workers.
- Child records and FK/cascade rules.

A migration that only adds `deleted_at` without updating default queries leaves users **still seeing soft-deleted rows**.

### 24.4. Phased Rollout Process

You can deploy in stages:

```text
New schema (deleted_at)
       |
       v
Active-aware read paths
       |
       v
Soft-delete / restore write paths
       |
       v
Uniqueness constraints & permissions
       |
       v
Cache / index / report sync
       |
       v
Monitor row counts & errors
```

Exact sequencing depends on architecture, zero-downtime needs, and multi-version service rollouts. When old and new application versions run concurrently, prevent older instances from executing hard DELETEs while newer instances expect soft deletes.

## 25. DBMS Support and Syntax Comparison

Principles of `UPDATE`, `IS NULL`, `IS NOT NULL`, transactions, and JOINs apply broadly across SQL, while optimization and constraint features vary.

| DBMS | Common Timestamp Type | Active Uniqueness | Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `TIMESTAMPTZ` | Unique partial index `WHERE deleted_at IS NULL` | `UPDATE ... RETURNING`; partial indexes; `FILTER` in aggregates |
| **SQL Server** | `datetime2`/`datetimeoffset` | Unique filtered index | `UPDATE ... OUTPUT` instead of RETURNING; different date/time syntax |
| **MySQL 8.x** | `DATETIME`/`TIMESTAMP` | Commonly generated column + UNIQUE | No PostgreSQL-style filtered index; watch `CURRENT_TIMESTAMP` and timezones |
| **SQLite** | TEXT/REAL/INTEGER by convention | Partial index in supporting versions | `RETURNING` in newer versions; schema dictates date/time storage |
| **Oracle Database** | `TIMESTAMP WITH TIME ZONE` or related types | Function-based unique index possible | Distinct empty-string/NULL rules and updated-row returning syntax |

### 25.1. SQL Server Soft Delete and Restore

T-SQL example on a hypothetical `dbo.customers` table:

```sql
UPDATE dbo.customers
SET deleted_at = SYSUTCDATETIME(),
    deleted_by = @actor_id
OUTPUT INSERTED.customer_id, INSERTED.deleted_at
WHERE tenant_id = @tenant_id
  AND customer_id = @customer_id
  AND deleted_at IS NULL;
```

`OUTPUT INSERTED` retrieves post-UPDATE values in T-SQL. Do not copy PostgreSQL's `RETURNING` syntax verbatim into SQL Server.

Restore:

```sql
UPDATE dbo.customers
SET deleted_at = NULL,
    deleted_by = NULL
WHERE tenant_id = @tenant_id
  AND customer_id = @customer_id
  AND deleted_at IS NOT NULL;
```

Success still depends on the unique filtered index and business conditions.

### 25.2. MySQL Soft Delete

In MySQL 8.x:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND deleted_at IS NULL;
```

`?` placeholders illustrate prepared-statement parameters; applications should never concatenate IDs directly into SQL. For `TIMESTAMP`/`DATETIME` columns, standardize UTC storage and timezone interpretation. Do not assume MySQL supports `UPDATE ... RETURNING` like PostgreSQL.

### 25.3. SQLite Soft Delete

If `deleted_at` is stored as ISO 8601 strings:

```sql
UPDATE customers
SET deleted_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE customer_id = ?
  AND deleted_at IS NULL;
```

This is a SQLite pattern, not PostgreSQL `TIMESTAMPTZ`. Maintain a consistent representation for time comparisons and avoid storing `'NULL'` instead of SQL NULL.

### 25.4. Oracle and Systems with Temporal/History Features

Oracle offers flashback/timestamp features and history options depending on version; SQL Server provides system-versioned temporal tables where supported. These help answer **historical state queries**, yet **do not replace default soft deletes** or eliminate the need for active filters. If combining temporal tables and soft deletes, clearly separate current state from `AS OF` historical state and configure history retention appropriately.

## 26. Common Pitfalls When Designing Soft Delete

| Mistake or Misconception | Why It's Wrong | How to Fix It |
| --- | --- | --- |
| `WHERE deleted_at = NULL` | Comparing NULL with `=` never evaluates to TRUE | Use `IS NULL` |
| `WHERE deleted_at != NULL` for trash | Not a valid non-NULL test | Use `IS NOT NULL` |
| Forgetting WHERE in soft-delete UPDATE | Marks entire table deleted | Include key + tenant + active state in WHERE; verify row count |
| Filtering active customers without active orders | Exposes soft-deleted orders | Define state rules per table |
| Putting `o.deleted_at IS NULL` in WHERE after LEFT JOIN | Customers with only deleted orders disappear | Put child predicates in `ON` |
| Using COUNT(*) after LEFT JOIN to count orders | NULL-padded customer row gets counted | Use `COUNT(o.order_id)` |
| Using UNIQUE(tenant,email,deleted_at) for active uniqueness | NULL in UNIQUE has special semantics | Use proper partial/filtered/generated unique index |
| Assuming restore always succeeds because row exists | Can hit email, code, or workflow conflicts | Validate constraints and handle conflicts |
| Restoring all child rows when restoring parent | Reinstates independently deleted records | Track batch/source metadata and follow policy |
| Expecting FK ON DELETE CASCADE to soft-delete children | Soft delete is UPDATE, not DELETE | Design explicit cascade logic if needed |
| Expecting soft delete to block child creation on archived parents | FKs check physical existence only | Validate parent active state when creating children |
| Checking uniqueness via SELECT before INSERT only | Race condition across concurrent transactions | Enforce invariants with a unique index |
| Relying on ORM default scope as full access control | Raw SQL/jobs can bypass scopes | Enforce server/DB permissions, tenant filters, and audits |
| Dropping deleted customers' orders from financial reports | CRM profile state differs from accounting revenue | Define separate KPI and retention rules |
| Assuming `deleted_at` captures full state history | Restores overwrite prior deletion state | Use audit logs or temporal models |
| Treating soft delete as legal data deletion | Bytes remain in DB and replicas | Implement proper purge/anonymization workflows |
| Updating only the DB is enough | Caches/search/warehouse hold stale copies | Publish events and invalidate replicas |
| Always indexing `deleted_at` is optimal | Depends on queries, skew, and engine | Measure plans with EXPLAIN |
| Assuming every `deleted_at IS NULL` row is "valid" | Other suspension/expiration states may apply | Combine required business predicates |
| Assuming restore replays all past side effects | May resend emails/orders/transactions | Define restore side effects explicitly |
| Assuming "30-day trash" equals "purged after 30 days" | Retention and restore windows may differ | Define each policy explicitly |

## 27. Hands-On Exercises

Exercises use `demo_soft_customers` and `demo_soft_orders` created in Section 3. Test state-modifying commands inside **transactions ending in ROLLBACK** to preserve the dataset for subsequent exercises.

### Exercise 1 — Filtering Active Customers

Write a query returning `customer_id`, `full_name`, and `email` for tenant 10 where `deleted_at IS NULL`. Why are there **4 rows**? Then query the trash bin (`IS NOT NULL`) and confirm **3 rows**.

### Exercise 2 — Why Is `= NULL` Wrong?

Compare:

```sql
WHERE deleted_at = NULL
```

with:

```sql
WHERE deleted_at IS NULL
```

Explain how SQL three-valued logic (TRUE/FALSE/UNKNOWN) makes the two predicates behave differently.

### Exercise 3 — Controlled Soft Delete

Inside a transaction, soft-delete customer 2 using UPDATE setting `deleted_at`, `deleted_by`, `delete_reason`, and `updated_at`, scoped by tenant and active status. Use `RETURNING` to verify the updated row. Re-run the exact same UPDATE: why does the second execution affect **0 rows**?

### Exercise 4 — Restoring Customer Chi

Inside a transaction, restore customer 3 by setting `deleted_at = NULL` only if currently deleted. Verify active customers in tenant 10 change from **4 to 5** inside the transaction. Use `ROLLBACK` to return to 4.

### Exercise 5 — Email Conflict on Restore

Why does restoring customer 4 violate the unique partial index even though customer 4 physically exists? State two valid resolution options and explain why disabling UNIQUE "just to make it work" is unsafe.

### Exercise 6 — Counting Active/Deleted Customers

Write one query using conditional aggregation or `FILTER` (PostgreSQL) returning `all_customers = 7`, `active_customers = 4`, and `deleted_customers = 3` for tenant 10. Distinguish total physical rows from active count.

### Exercise 7 — LEFT JOIN with a Customer Having Only Deleted Orders

LEFT JOIN customers with orders, filtering active customers in WHERE and active orders **in ON**, GROUP BY customer, and compute `COUNT(o.order_id)`. Why does Hoa still appear with **0 active orders**?

### Exercise 8 — Misplaced Predicate

Move `o.deleted_at IS NULL` from ON down to WHERE in Exercise 7's query. Does Hoa still appear? Why doesn't SQL re-create a NULL-padded child row after WHERE removes it?

### Exercise 9 — Which Revenue Counts?

Write two queries:

1. Total PAID of **non-soft-deleted orders** in tenant 10, regardless of whether customers are active.
2. Total PAID of **non-soft-deleted orders belonging to active customers** in tenant 10.

The results are **610.00** and **470.00**, respectively. Explain what distinct business questions each figure answers.

### Exercise 10 — EXISTS and NOT EXISTS

List active customers with at least one active order using EXISTS. Then list active customers **with no active orders** using NOT EXISTS. Which set contains Hoa? If you forget to filter order state in the subquery, how does the output change?

### Exercise 11 — FKs and Cascades

Customer 3 is soft-deleted while order 1004 remains active. Does that violate the FK? If the FK is defined with `ON DELETE CASCADE`, does soft-deleting customer 3 automatically soft-delete order 1004? Explain why.

### Exercise 12 — Batch Child Restoration

A customer has two notes: note A was deleted separately the day before, and note B was soft-deleted when deleting the customer. When restoring the customer, should both A and B be restored or only B? Design metadata to identify which notes belonged to the cascade action.

### Exercise 13 — Partial Index and Filtered Index

Write a unique index on `(tenant_id, lower(email)) WHERE deleted_at IS NULL` in PostgreSQL. Identify SQL Server's equivalent tool, MySQL's generated-column workaround, and why putting a nullable `deleted_at` column directly in UNIQUE is insufficient.

### Exercise 14 — Multi-Tenant Rules

Customer 1 in tenant 10 and customer 5 in tenant 20 share `an@example.com`. Should this be blocked if uniqueness is per-tenant? If a soft-delete/restore request passes `customer_id` without a tenant filter, what risk arises?

### Exercise 15 — Updating Active Customers

Write an UPDATE renaming customer 2 conditioned on `tenant_id`, `customer_id`, and `deleted_at IS NULL`. If someone else just soft-deleted this customer, why should the edit request not update an archived row?

### Exercise 16 — Time-Bounded Restoration

Design an UPDATE restoring only customers soft-deleted within the **last 30 days**. Explain why timezone-aware timestamps and `deleted_at IS NOT NULL` matter. What happens if the email conflicts with a unique index?

### Exercise 17 — Point-in-Time Historical Reporting

A customer was active on Oct 01, soft-deleted on Nov 01, and restored on Nov 10. Is the current `deleted_at` column enough to determine whether they were active on Nov 05? Propose an audit-event or temporal model to answer this.

### Exercise 18 — Caches and Search Indexes

The DB set `deleted_at`, yet search results still show the old profile. What sync/invalidation steps are missing? If restore and delete events arrive out of order at a consumer, how do version numbers resolve it?

### Exercise 19 — Retention and Hard Delete

A profile has been soft-deleted for over 90 days yet still has linked orders. List pre-purge checks covering legal holds, FKs, archival rules, anonymization, backups, and audits. Why can't you always run `DELETE FROM customers WHERE deleted_at < ...`?

### Exercise 20 — End-to-End System Design

A multi-tenant application manages customers, orders, and product catalogs. Customers can be hidden and restored, PAID orders require historical reconciliation, and archived products cannot be newly ordered. Design:

1. Which state columns fit each table?
2. Active predicates in `SELECT`, `JOIN`, `UPDATE`, `INSERT`, and APIs?
3. Which unique keys apply only to active rows?
4. Which child records soft-delete with parents and which must be preserved?
5. Policies for restoration, auditing, concurrency, and purging?

Explain why the entire business model cannot rely solely on appending `WHERE deleted_at IS NULL` to every query.

## 28. Implementation Mental Model

```text
                   CURRENT RECORD
                         |
                         v
                  User requests
                "Delete" or "Hide"
                         |
                         v
           Auth + permissions + tenant
                         |
                         v
                Conditional UPDATE
              WHERE deleted_at IS NULL
                         |
                         v
               deleted_at is non-NULL
                         |
             +-----------+-----------+
             |                       |
             v                       v
       Routine READ          Admin / trash READ
    deleted_at IS NULL     deleted_at IS NOT NULL
             |                       |
             v                       v
      Record not shown      Visible if authorized
                                     |
                                     v
                           Restore requested?
                                     |
                                     v
                        Verify state, permissions,
                         unique, FK, and policy
                                     |
                         +-----------+-----------+
                         |                       |
                       Valid                  Conflict
                         |                       |
                         v                       v
                  UPDATE deleted_at=NULL    Reject / resolve
                         |
                         v
                      Audit + sync

        When retention/purge period arrives:
        evaluate policy + child data + replicas,
        never confuse soft delete with hard delete.
```

### 28.1. Three Questions Before Every Query

When writing SQL involving soft deletes, ask:

1. **What does "active" mean for a row in this table?** Just `deleted_at IS NULL`, or also status, effective dates, tenant, and permissions?
2. **Do joined tables share the same rule?** Should historical orders stay visible when a customer is archived? In a LEFT JOIN, do child conditions belong in ON or WHERE?
3. **Is the goal current state or historical state?** Today's active list, recorded transactions, or state as of a past date?

These three questions prevent both "under-filtering" that leaks deleted records and "over-filtering" that distorts reports.

## 29. Conclusion

**Soft delete** uses `UPDATE` to mark a record inactive, most commonly via `deleted_at`. **Restoration** returns a row to active status with `deleted_at = NULL`, only when permissions, state, unique keys, and business constraints still permit it. A row remaining physically in a table does not prove it is valid to display, modify, or reuse.

Active queries require **`deleted_at IS NULL` in the right place on the right tables**; trash queries require `IS NOT NULL`. With `LEFT JOIN`, place child filters in `ON` whenever all parent rows must be retained. Foreign keys never cascade soft deletes automatically; active uniqueness usually needs partial/filtered indexes or DBMS-specific equivalents. Transactions, conditional updates, concurrency controls, and auditing keep operations predictable.

Ultimately, **soft delete does not replace physical deletion, history tracking, authorization, or data-protection compliance**. A reliable SQL design explicitly defines which records are **active**, when they can be **restored**, which related records **remain usable**, and which data must eventually be **anonymized or purged per policy**. Only when those rules hold consistently from tables and queries through APIs and downstream sync does soft delete become a safe operational mechanism rather than just a timestamp column.
