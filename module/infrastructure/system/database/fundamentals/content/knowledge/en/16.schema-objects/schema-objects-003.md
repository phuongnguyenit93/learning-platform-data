# Views: Encapsulating Queries and Update Limitations

A support center wants to give staff a list of **open tickets** showing ticket ID, customer name, subject, and priority. If every screen writes its own long `SELECT` joining multiple tables, it is easy for screen A to filter `status = 'open'` while screen B forgets that condition. We can **assign a name to a query** and reuse it as an object in the database schema: that object is a **view**.

However, an important question arises: if a user sees rows in a view, can they `UPDATE` or `DELETE` those rows? If they change a status from `open` to `resolved`, does the row disappear from the view? And how do you prevent an insert or update from producing a record that **violates the view's condition**?

This lesson belongs to the **Schema Objects** chapter of the **DATABASE_FUNDAMENTALS** module. Learners will connect `VIEW` to SQL fundamentals, table design, keys and integrity constraints, access control design, transactions, indexing, and data operations. The focus is on **properly encapsulating query logic and accurately understanding update limitations**, without treating a view as a data copy or an automatic security barrier.

## 1. What Is a View, and How Does It Differ from a Table?

An **ordinary view** is a schema object that stores a **query definition**. When a SQL statement references the view, the DBMS evaluates the result from the underlying source tables or views according to DBMS rules.

Conceptual example:

```text
Table customers --------┐
                        ├──> definition of v_ticket_overview
Table tickets ----------┘          |
                                   v
                         SELECT * FROM v_ticket_overview
                                   |
                                   v
                         Result set at query time
```

Concepts to distinguish:

| Object | What does it contain? | When underlying data changes |
| --- | --- | --- |
| **Table** | Data rows managed and stored by the DBMS. | Rows in the table itself change upon valid DML. |
| **Ordinary view** | Definition of a named query. | Reads typically reflect source data per the new query's snapshot and consistency rules. |
| **Materialized view** | Query results stored physically under its own mechanism. | Usually requires a refresh mechanism; may not immediately reflect source changes. |
| **Query / CTE** | A query expression scoped to one specific statement. | Does not automatically create a named view object reusable across statements. |

An **ordinary view does not inherently hold rows independent of the base tables**. A `SELECT` on a view can still cause the DBMS to read and process underlying source data. Therefore:

- `CREATE VIEW` does not mean copying all data into a new table.
- View results **can change** after source tables are updated.
- A view name provides a more stable query interface for applications, but does not automatically prevent all underlying schema changes.
- A view does not automatically make queries faster; performance depends on the definition and execution plan.

> First principle: **a view is a way to organize and expose a query**, not a data copy by default.

## 2. Sample Dataset for the Lesson

We use two tables: `customers` stores customers; `tickets` stores support tickets. One customer can create many tickets, and each ticket belongs to exactly one customer.

The main examples are written in **PostgreSQL**; many ideas apply to SQL in general, though view updatability, `WITH CHECK OPTION`, permissions, and DDL syntax can differ among PostgreSQL, MySQL, SQL Server, Oracle, and other systems.

### 2.1. Create the schema

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    customer_segment VARCHAR(20) NOT NULL
        CHECK (customer_segment IN ('retail', 'business'))
);

CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    subject VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open'
        CHECK (status IN
            ('open', 'in_progress', 'resolved', 'cancelled')),
    priority SMALLINT NOT NULL
        CHECK (priority BETWEEN 1 AND 3),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Key constraints:

1. `customer_id` and `ticket_id` are primary keys of their respective tables.
2. `tickets.customer_id` is a foreign key referencing a valid customer.
3. `status` has four accepted values and defaults to `open` when omitted.
4. `priority` accepts values from 1 to 3 only.
5. `created_at` is required; a default timestamp can be used when inserting a ticket.

### 2.2. Initial data

```sql
INSERT INTO customers
    (customer_id, customer_name, customer_segment)
VALUES
    (10, 'Lan', 'retail'),
    (20, 'Minh', 'business'),
    (30, 'Huy', 'retail'),
    (40, 'Hoa', 'retail');

INSERT INTO tickets
    (ticket_id, customer_id, subject, status, priority, created_at)
VALUES
    (101, 10, 'Không đăng nhập', 'open', 3,
     '2026-12-10 09:00:00'),
    (102, 20, 'Xuất hóa đơn', 'in_progress', 2,
     '2026-12-10 10:00:00'),
    (103, 10, 'Đổi địa chỉ', 'resolved', 1,
     '2026-12-09 15:00:00'),
    (104, 30, 'Giao hàng chậm', 'open', 2,
     '2026-12-12 08:15:00'),
    (105, 20, 'Hủy yêu cầu', 'cancelled', 1,
     '2026-12-08 13:00:00'),
    (106, 30, 'Chưa nhận hàng', 'open', 3,
     '2026-12-12 10:30:00');
```

| ticket_id | customer_id | status | priority |
| ---: | ---: | --- | ---: |
| 101 | 10 | open | 3 |
| 102 | 20 | in_progress | 2 |
| 103 | 10 | resolved | 1 |
| 104 | 30 | open | 2 |
| 105 | 20 | cancelled | 1 |
| 106 | 30 | open | 3 |

Customer `40 – Hoa` has no tickets yet. This helps us test views using `LEFT JOIN` and counting.

**Practice convention:** Each `UPDATE`, `DELETE`, or `INSERT` example in later sections is evaluated **independently against the initial dataset**, unless explicitly noted as sequential. If you run all mutating statements in sequence on the same database without resetting data, subsequent query results will differ.

## 3. CREATE VIEW: Encapsulating a Query

Suppose the application frequently needs the list of open tickets. Instead of repeating the filter condition:

```sql
SELECT ticket_id, customer_id, subject, status, priority
FROM tickets
WHERE status = 'open';
```

we define a view:

```sql
CREATE VIEW v_open_tickets AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM tickets
WHERE status = 'open';
```

Then the application uses:

```sql
SELECT ticket_id, subject, priority
FROM v_open_tickets
ORDER BY priority DESC, ticket_id;
```

Result on the initial data:

| ticket_id | subject | priority |
| ---: | --- | ---: |
| 101 | Không đăng nhập | 3 |
| 106 | Chưa nhận hàng | 3 |
| 104 | Giao hàng chậm | 2 |

**Three things the view did:** assigned a name to the query, omitted columns not meant to be exposed by the view, and centralized the `status = 'open'` condition in one place for read queries to reuse.

### 3.1. Using a view as a relation in SELECT

A view is used in `FROM` much like a table:

```sql
SELECT
    customer_id,
    COUNT(*) AS open_ticket_count
FROM v_open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

| customer_id | open_ticket_count |
| ---: | ---: |
| 10 | 1 |
| 30 | 2 |

Customers 20 and 40 do not appear because the view result contains no `open` tickets for them. If you need **all customers including those with 0 open tickets**, you must start from the `customers` table and `LEFT JOIN`, or create another reporting view.

### 3.2. Views can be built on tables or other views

```sql
CREATE VIEW v_high_priority_open AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM v_open_tickets
WHERE priority = 3;
```

`v_high_priority_open` uses `v_open_tickets` as its input. On the initial dataset, it yields two tickets: **101 and 106**.

Stacking views enables reuse, but creating too many overlapping dependency layers forces maintainers to trace definitions to understand predicates, permissions, and query costs.

### 3.3. View names and column names are an application interface

Definition:

```sql
CREATE VIEW v_ticket_ids AS
SELECT
    ticket_id AS id,
    subject AS display_title
FROM tickets;
```

From there, clients can read:

```sql
SELECT id, display_title
FROM v_ticket_ids
ORDER BY id;
```

The aliases `AS id` and `AS display_title` are **column names in the view output**, not renames of the underlying columns `tickets.ticket_id` or `tickets.subject`. Use clear, stable column names and document change rules because applications may depend on them.

## 4. Multi-Table Views: Simplifying JOINs

The application wants to show the customer name alongside each ticket. Repeating the join across every screen makes it easy to join on the wrong key or omit a column.

```sql
CREATE VIEW v_ticket_overview AS
SELECT
    t.ticket_id,
    t.customer_id,
    c.customer_name,
    c.customer_segment,
    t.subject,
    t.status,
    t.priority,
    t.created_at
FROM tickets AS t
JOIN customers AS c
    ON c.customer_id = t.customer_id;
```

Read example:

```sql
SELECT
    ticket_id,
    customer_name,
    status,
    priority
FROM v_ticket_overview
WHERE customer_id = 10
ORDER BY ticket_id;
```

| ticket_id | customer_name | status | priority |
| ---: | --- | --- | ---: |
| 101 | Lan | open | 3 |
| 103 | Lan | resolved | 1 |

**Benefit:** Join logic on the customer key is centralized, giving readers a query interface closer to domain language.

**Limitation:** `v_ticket_overview` combines two tables using `JOIN`. In PostgreSQL, this kind of view is **not automatically updatable** under simple-view rules; being able to read from a view does not imply you can `UPDATE` or `INSERT` through it.

### 4.1. Aggregate views

To count tickets for **every customer**, including customers without tickets:

```sql
CREATE VIEW v_customer_ticket_counts AS
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(t.ticket_id) AS ticket_count,
    SUM(
        CASE WHEN t.status = 'open' THEN 1 ELSE 0 END
    ) AS open_ticket_count
FROM customers AS c
LEFT JOIN tickets AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name;
```

```sql
SELECT customer_id, customer_name,
       ticket_count, open_ticket_count
FROM v_customer_ticket_counts
ORDER BY customer_id;
```

| customer_id | customer_name | ticket_count | open_ticket_count |
| ---: | --- | ---: | ---: |
| 10 | Lan | 2 | 1 |
| 20 | Minh | 2 | 0 |
| 30 | Huy | 2 | 2 |
| 40 | Hoa | 0 | 0 |

Key points to note:

- `COUNT(t.ticket_id)` ignores the `NULL` row produced by `LEFT JOIN` for Hoa; `COUNT(*)` on the joined result would count **1** row for Hoa even though she has no actual tickets.
- `CASE WHEN ... THEN 1 ELSE 0 END` returns 0 when there is no ticket, so `SUM` for Hoa is 0.
- Views containing `GROUP BY` and aggregate functions generally **do not automatically allow updates through the view**.
- Changing a ticket's status can cause the view's numbers to **change when queried again**.

### 4.2. Views vs. precomputed reports

Querying `v_customer_ticket_counts` normally requires the DBMS to compute counts from the visible source rows. If these numbers are accessed very frequently over large datasets, consider indexes, query optimization, materialized views, or synchronized summary tables.

Never conclude that “because it is wrapped in a view, the report is guaranteed to run fast.”

## 5. Update Limitations: Which Views Are Updatable?

SQL allows certain DML operations **through a view**. When valid, an `INSERT`, `UPDATE`, or `DELETE` on an ordinary view can be translated by the DBMS into changes on the **base table**, rather than changing a separate data copy.

However, **not every view is automatically updatable**. Specific eligibility rules are **DBMS-dependent**.

### 5.1. Key PostgreSQL conditions

In PostgreSQL, a view is **automatically updatable** when its definition is sufficiently simple—typically:

- `FROM` references **exactly one** table or another automatically updatable view.
- There is no top-level `WITH`, `DISTINCT`, `GROUP BY`, `HAVING`, `LIMIT`, `OFFSET`, or set operations (union/intersect/except) at the query level.
- The `SELECT` list does not use aggregate functions, window functions, or set-returning functions within the applicable rules.
- An **output column** is automatically updatable only when it is a **simple reference to an updatable base column**, not a computed expression.

This simple view is a candidate:

```sql
CREATE VIEW v_open_tickets AS
SELECT ticket_id, customer_id, subject,
       status, priority, created_at
FROM tickets
WHERE status = 'open';
```

This definition was already created in section 3; the snippet above only **restates** it—do not run `CREATE VIEW` a second time with the same name.

Another example:

```sql
CREATE VIEW v_subject_uppercase AS
SELECT
    ticket_id,
    subject,
    UPPER(subject) AS subject_uppercase
FROM tickets;
```

In PostgreSQL, `subject_uppercase` is a **computed expression column** and cannot be automatically updated like a base column:

```sql
-- Invalid when relying solely on automatic updatability:
UPDATE v_subject_uppercase
SET subject_uppercase = 'TEN MOI'
WHERE ticket_id = 101;
```

Conversely, `subject` is referenced directly from the `tickets` table, so in principle it can be updated through this view if permissions and constraints permit.

### 5.2. View patterns that are normally read-only

| View type | Example | Status under standard PostgreSQL automatic rules |
| --- | --- | --- |
| Single table with `WHERE` filter | `v_open_tickets` | **Can be automatically updatable**. |
| Single table, direct columns + computed column | `v_subject_uppercase` | Only eligible base columns are automatically updatable. |
| Joining two tables with `JOIN` | `v_ticket_overview` | **Not automatically updatable** under simple view rules. |
| `GROUP BY` and `COUNT` | `v_customer_ticket_counts` | **Not automatically updatable**. |
| `DISTINCT` | View removing duplicate rows | **Not automatically updatable**. |
| `UNION` | View combining multiple sources | **Not automatically updatable**. |
| `ROW_NUMBER()` | View with window function in `SELECT` | **Not automatically updatable** under these rules. |

These limitations are not “universal truths for every product.” Some DBMSs allow partial updates to joined views under specific conditions; PostgreSQL can use **`INSTEAD OF` triggers or special rules** to define custom write handling for non-automatically-updatable views. Such mechanisms must be designed and tested separately.

### 5.3. You cannot automatically infer how to UPDATE an aggregate value

Example:

```text
customer_id = 30
ticket_count = 2
```

If a user wants to set `ticket_count = 3`, the DBMS cannot automatically decide:

- Which ticket should be inserted?
- For which customer, with what subject, and in what status?
- Should history events be logged or permissions checked?

That is a natural reason why views with `COUNT` do not automatically support updates: **aggregated results lack enough information to uniquely translate a write operation**.

## 6. UPDATE Through a Filtered View: Rows Can Disappear from the View

First examine `v_open_tickets` **without `WITH CHECK OPTION`**.

```sql
SELECT ticket_id, status
FROM v_open_tickets
WHERE ticket_id = 101;
```

On the initial dataset, the result is:

| ticket_id | status |
| ---: | --- |
| 101 | open |

Now update through the view:

```sql
UPDATE v_open_tickets
SET status = 'in_progress'
WHERE ticket_id = 101;
```

If privileges and constraints allow, PostgreSQL executes this update on the underlying `tickets` table.

Afterward:

```sql
SELECT ticket_id, status
FROM tickets
WHERE ticket_id = 101;
```

returns:

| ticket_id | status |
| ---: | --- |
| 101 | in_progress |

However:

```sql
SELECT ticket_id, status
FROM v_open_tickets
WHERE ticket_id = 101;
```

returns **0 rows**, because the view's predicate requires `status = 'open'`.

### 6.1. Why is this not a bug?

A view is a **query filtering data**, not a “table holding a fixed membership.” After `UPDATE`, the underlying row still exists, but **no longer satisfies the condition to appear in the view**.

This can be **intentional**: an agent moves a ticket from `open` to `in_progress`, so it disappears from the open-tickets queue.

However, in some scenarios an application wants to ensure that **no one can insert or update through the view to produce rows outside the view's predicate**. In that case, consider `WITH CHECK OPTION`.

## 7. WITH CHECK OPTION: Restricting INSERT and UPDATE Through a View

For automatically updatable views, `WITH CHECK OPTION` requires that rows **inserted or updated through the view** must satisfy the corresponding filter predicate after the operation.

Define a new view:

```sql
CREATE VIEW v_open_tickets_guarded AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM tickets
WHERE status = 'open'
WITH CHECK OPTION;
```

In PostgreSQL, `WITH CHECK OPTION` without an explicit type acts as `CASCADED` by default. Here, the view sits directly on one table with one filter predicate, so there is no practical difference between `LOCAL` and `CASCADED`.

### 7.1. UPDATE that makes a row invisible to the view: rejected

```sql
-- Demonstrates an operation rejected by CHECK OPTION:
UPDATE v_open_tickets_guarded
SET status = 'in_progress'
WHERE ticket_id = 101;
```

After the update, the row would have `status = 'in_progress'`, failing the view's `status = 'open'` condition. Therefore, `WITH CHECK OPTION` **rejects this update**; on the initial dataset, ticket 101 remains `open`.

### 7.2. UPDATE that still satisfies the condition: allowed

```sql
UPDATE v_open_tickets_guarded
SET priority = 2
WHERE ticket_id = 101;
```

Provided no other constraints/privileges block it, this operation is valid because `status` remains `open`; it only changes `priority` from 3 to 2.

### 7.3. INSERT through the view with valid values

```sql
INSERT INTO v_open_tickets_guarded (
    ticket_id, customer_id, subject,
    status, priority, created_at
)
VALUES (
    107, 10, 'Cần hỗ trợ đổi mật khẩu',
    'open', 2, TIMESTAMP '2026-12-13 09:00:00'
);
```

If ID 107 does not exist yet, all other conditions are valid, and permissions allow, PostgreSQL inserts **a row into the `tickets` table**. That row satisfies the view condition because `status = 'open'`.

### 7.4. INSERT creating an out-of-scope row: rejected

```sql
-- Demonstrates an operation rejected by CHECK OPTION:
INSERT INTO v_open_tickets_guarded (
    ticket_id, customer_id, subject,
    status, priority, created_at
)
VALUES (
    108, 10, 'Yêu cầu đã xong',
    'resolved', 2, TIMESTAMP '2026-12-13 09:05:00'
);
```

The `resolved` status is valid under the `tickets` table's `CHECK` constraint, yet **invalid for insertion through a view meant exclusively for open tickets**.

These are two distinct validation layers:

- `CHECK(status IN (...))` on the table protects the **set of valid statuses overall**.
- `WITH CHECK OPTION` on the view protects the **view membership condition when modifying through the view**.

### 7.5. CHECK OPTION does not make a view read-only

`WITH CHECK OPTION` **does not forbid all DML**. It permits changes that still satisfy the condition and does not automatically replace access control.

It also **does not protect `DELETE` operations**: deleting a visible row through the view can delete the corresponding row in the base table if the view allows it and permissions/constraints permit.

```sql
-- Caution: if valid, deletes source row ticket_id = 104.
DELETE FROM v_open_tickets_guarded
WHERE ticket_id = 104;
```

If business rules prohibit physical deletion of support tickets, use **permissions and business workflows** to prevent it rather than relying on `CHECK OPTION`.

## 8. LOCAL and CASCADED: Checking Conditions Across View Layers

The difference between `LOCAL` and `CASCADED` becomes clear when **one view is built on top of another view**.

Let's create a parent view filtering by status **without** `WITH CHECK OPTION`:

```sql
CREATE VIEW v_open_parent AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM tickets
WHERE status = 'open';
```

Then create two child views both filtering for priority 2 or higher:

```sql
CREATE VIEW v_priority_local AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM v_open_parent
WHERE priority >= 2
WITH LOCAL CHECK OPTION;

CREATE VIEW v_priority_cascaded AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM v_open_parent
WHERE priority >= 2
WITH CASCADED CHECK OPTION;
```

### 8.1. Meaning of LOCAL

In PostgreSQL, `WITH LOCAL CHECK OPTION` checks the condition defined **directly on the current view**, along with conditions on underlying views **if those underlying views themselves have CHECK OPTION**.

Here, `v_open_parent` **has no CHECK OPTION**, so for `v_priority_local`, the condition directly enforced by LOCAL is:

```text
priority >= 2
```

If we test on the initial dataset:

```sql
-- Standalone example against initial dataset:
UPDATE v_priority_local
SET status = 'in_progress'
WHERE ticket_id = 101;
```

After the update, the row still has `priority = 3`, so it satisfies the **child view's LOCAL condition**. The parent view's `status = 'open'` condition has no CHECK OPTION, so the update **can succeed** and row 101 will disappear from both views when queried again.

**LOCAL does not mean ignoring conditions on every parent view:** a parent view that has its own `WITH CHECK OPTION` still enforces checks. You must inspect the entire actual chain of views.

### 8.2. Meaning of CASCADED

`WITH CASCADED CHECK OPTION` requires checking the condition on the current view **and all updatable views underneath it**, even if an underlying view did not declare `CHECK OPTION` itself, within the limits of supported mechanisms.

Test independently on the original dataset:

```sql
-- Standalone example; do not run after the LOCAL update above
-- without restoring ticket 101 status = 'open'.
UPDATE v_priority_cascaded
SET status = 'in_progress'
WHERE ticket_id = 101;
```

The intended row has `priority = 3` but `status = 'in_progress'`. It satisfies the child condition `priority >= 2` but **fails** the parent condition `status = 'open'`. Therefore, the operation is **rejected by CASCADED CHECK OPTION**.

### 8.3. Comparison table

| Scenario on original data | `v_priority_local` | `v_priority_cascaded` |
| --- | --- | --- |
| Change `priority` from 3 to 2, keep `open` | Allowed per example conditions. | Allowed. |
| Change `priority` from 3 to 1 | Rejected: no longer `priority >= 2`. | Rejected. |
| Change `status` from `open` to `in_progress`, keep `priority = 3` | Can be allowed because parent has no CHECK OPTION. | Rejected for violating parent condition. |
| Insert `status = 'open'`, `priority = 3`, valid new ID | Allowed per constraints. | Allowed. |

**Scope:** These examples describe **automatically updatable PostgreSQL views**. For views handled by alternative triggers/rules or other DBMSs, CHECK OPTION support and behavior can differ; do not copy this conclusion while ignoring the platform in use.

## 9. Read via View, Write via Table: A Safe Design Choice

A useful architectural pattern is:

```mermaid
flowchart TD
    A["Application reads data"] --> B["View: v_ticket_overview"]
    B --> C["Table tickets"]
    B --> D["Table customers"]
    E["Application wants to update ticket"] --> F["Business service"]
    F --> G["Check permissions and state"]
    G --> H["UPDATE tickets WHERE ticket_id, version, ..."]
    H --> C
```

In this pattern:

1. Views encapsulate joins and display columns.
2. Business services execute conditional `UPDATE`/`DELETE` on the **base tables** or through a controlled API.
3. Primary and foreign keys protect identity/references; additional business constraints control state, permissions, and concurrency.
4. The application re-reads the view to fetch updated data after changes are confirmed.

**There is no requirement to perform updates through views.** Often, using views **exclusively for reading** is easier to control, especially for multi-table and reporting views.

### 9.1. Why row counts still matter

Example service handling ticket 101:

```sql
UPDATE tickets
SET status = 'in_progress'
WHERE ticket_id = 101
  AND status = 'open';
```

If one row matches, the operation transitions the exact ticket's status. If no row matches, a **0-row** result may mean the ticket already changed status or does not exist. The service must check affected row counts, operation permissions, and error policies.

Views do not solve concurrent update problems. When multiple users edit concurrently, you may need a `version` column, optimistic version checks, locking, or an appropriate transaction isolation level.

## 10. Views and Security: Useful, Not Magic

A view can **expose only specific columns or rows**, so it is often used to simplify read interfaces. However, you must distinguish between:

- **Result filtering**: the `WHERE` clause in the view.
- **Object privileges**: who has `SELECT`, `INSERT`, `UPDATE`, or `DELETE` on the view/table.
- **Row/tenant authorization**: who can view/edit each specific record.
- **Identity and action authorization**: knowing a ticket ID does not prove permission to access the ticket.

### 10.1. Grant read-only privileges when only reading is needed

PostgreSQL example, assuming an administrator has created the `support_reader` role and granted necessary schema privileges:

```sql
GRANT SELECT ON v_ticket_overview TO support_reader;
```

`GRANT SELECT` only grants **read permission** on the named view; it **does not** grant update/delete privileges through that view. However, before declaring a role strictly read-only, check **other privileges the role received directly or via role membership**, permissions on base tables, and the DBMS's authorization model.

**Never assume that creating a view and running `GRANT SELECT` automatically protects all sensitive data.** Someone with direct read access to the underlying table via another path can bypass the view.

### 10.2. PostgreSQL: view owner and security_invoker

In PostgreSQL, permission checks for reading tables underlying a view default to using the **view owner**, unless the view is configured with **`security_invoker`**, supported since PostgreSQL 15.

Example specific to PostgreSQL versions supporting this option:

```sql
CREATE VIEW v_open_tickets_invoker
WITH (security_invoker = true) AS
SELECT ticket_id, customer_id, subject,
       status, priority, created_at
FROM tickets
WHERE status = 'open';
```

With `security_invoker = true`, permissions on underlying tables and applicable row-level security policies are evaluated according to the **invoker** under PostgreSQL rules; the caller may need appropriate `SELECT` privileges on the source table, so this option **does not automatically replace** the owner-based permission model.

Other DBMSs and versions have different *definer/invoker* models; do not infer everything from the name of one option.

### 10.3. A customer-filtered view does not create a tenant boundary by itself

Example view:

```sql
CREATE VIEW v_customer_10_tickets AS
SELECT ticket_id, customer_id, subject, status
FROM tickets
WHERE customer_id = 10;
```

This view returns only customer 10's tickets **when queried through the view**. Yet nothing in the view name proves the application authenticated the user as customer 10. If a client can still `SELECT` directly from `tickets` or query a broader view, this filter alone may not provide sufficient protection.

For multi-tenant systems, you need a policy **enforced at the appropriate layer**, potentially combining database permissions, row-level security, backend authorization, and parameterization. If using an updatable view to restrict row-level DML, also consider `WITH CHECK OPTION` or equivalents, bearing in mind that **CHECK OPTION is not an authentication or authorization system**.

### 10.4. Security barrier does not guarantee absolute safety

PostgreSQL offers the advanced `security_barrier` option for views, affecting certain predicate pushdown/optimization transformations when a view serves as a security boundary. This option has specific effects and can trade off performance.

Do not treat `security_barrier`, `security_invoker`, or a standalone `WHERE` clause as a substitute for system-wide authorization design and verification.

## 11. Views, Indexes, and Materialized Views

### 11.1. Ordinary views do not have “their own indexes” the way tables do

`v_open_tickets` is a query definition. In PostgreSQL, you cannot simply create a B-tree index directly on an ordinary view as you do on a physical data table.

Instead, evaluate indexes on the underlying source tables, for example:

```sql
CREATE INDEX idx_tickets_status_priority_id
ON tickets(status, priority DESC, ticket_id);
```

This index may help certain queries filtering by `status` and sorting by `priority DESC, ticket_id`. It also incurs storage and write costs; for small tables or different queries, the DBMS may choose a different execution plan.

**Never claim that `CREATE VIEW` automatically generates suitable indexes or caches a pre-sorted result.** To verify performance, inspect the execution plan with DBMS tools such as `EXPLAIN`.

### 11.2. Ordinary views do not guarantee row order

```sql
SELECT ticket_id, priority
FROM v_open_tickets;
```

Without an `ORDER BY` in the outermost query, returned row order is **not guaranteed**. Even if a view definition contains an ordering permitted by the DBMS, consuming applications should specify `ORDER BY` in the outer query whenever a strict ordering contract is required.

This follows the same principle as `SELECT` on a table: **an identifier is not a display position**.

### 11.3. Materialized views store results

PostgreSQL example:

```sql
CREATE MATERIALIZED VIEW mv_ticket_counts AS
SELECT status, COUNT(*) AS ticket_count
FROM tickets
GROUP BY status;
```

This creates an object storing the aggregated result. When the `tickets` table changes, counts in the materialized view **do not update immediately** just because rows were inserted, updated, or deleted in the source table.

To refresh in PostgreSQL:

```sql
REFRESH MATERIALIZED VIEW mv_ticket_counts;
```

After a successful refresh, the result reflects a recomputation under the DBMS's consistency/locking rules. Between refreshes, the data can be **stale**.

### 11.4. Comparing the three options

| Option | Strengths | Limitations to manage |
| --- | --- | --- |
| Ordinary view | Reuses query logic, always references current source data at read time. | Query can incur cost on every read; limited updatability. |
| Materialized view | Faster reads for certain reports because results are stored. | Requires refresh and accepts staleness; adds storage and maintenance workflows. |
| Application/ETL-managed summary table | Full control over structure, refresh schedule, and analytical data. | Must keep in sync, audit, and handle pipeline failures. |

In PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` has extra prerequisites, including an eligible **unique index** on the materialized view and requiring the object to already be populated; you cannot simply add `CONCURRENTLY` to every refresh statement.

Do not confuse these capabilities with “indexed views” in some other DBMSs, where syntax and operational constraints differ significantly.

## 12. Altering View Definitions and Managing Dependencies

Applications can depend on a view's column names and data types. Therefore, changing a view is also a **schema interface change**.

### 12.1. CREATE OR REPLACE VIEW

PostgreSQL example, adding an `is_urgent` column at the end of a view:

```sql
CREATE OR REPLACE VIEW v_ticket_overview AS
SELECT
    t.ticket_id,
    t.customer_id,
    c.customer_name,
    c.customer_segment,
    t.subject,
    t.status,
    t.priority,
    t.created_at,
    (t.priority = 3) AS is_urgent
FROM tickets AS t
JOIN customers AS c
    ON c.customer_id = t.customer_id;
```

In PostgreSQL, `CREATE OR REPLACE VIEW` has restrictions: existing view columns must preserve the **same names, order, and data types**; new columns can be appended at the end within supported limits.

Do not arbitrarily rename/remove columns used by applications or alter column order and types without a migration plan and dependency checks.

### 12.2. Views depend on tables and other views

Example dependency chain:

```mermaid
flowchart LR
    A["tickets"] --> B["v_open_tickets"]
    B --> C["v_high_priority_open"]
    A --> D["v_ticket_overview"]
    E["customers"] --> D
    A --> F["v_customer_ticket_counts"]
    E --> F
```

When a source column changes type, is renamed, or is dropped, dependent views may need updates. DBMSs typically track schema object dependencies and may block changes that break other definitions.

Operations like `DROP ... CASCADE` can drop dependent objects, but **this carries the risk of losing schema objects**; never use it as a “quick fix for dependency errors” in production without assessing scope.

### 12.3. DROP VIEW

```sql
-- Use only after confirming the object is no longer needed.
DROP VIEW v_ticket_ids;
```

This drops the **view definition** `v_ticket_ids`; it does not directly delete rows from the `tickets` table. However, an application or another view referencing it will be affected; check dependencies and permissions before making changes.

### 12.4. Avoid arbitrary SELECT * in long-lived contracts

`CREATE VIEW v_all_tickets AS SELECT * FROM tickets` may be convenient while learning, but in production systems consider listing **explicit column names**. This tells maintainers exactly which columns are exposed and reduces unintended breakage when source tables change.

Whether `*` is expanded at definition time or how views respond to new source columns varies across DBMSs; do not assume a view will automatically adjust its column contract as desired.

## 13. Views vs. CTEs, Subqueries, Functions, and APIs

A requirement can be solved in several ways. No single option is optimal for every scenario.

### 13.1. CTE for logic used in a single statement

```sql
WITH open_tickets AS (
    SELECT ticket_id, customer_id, priority
    FROM tickets
    WHERE status = 'open'
)
SELECT customer_id, COUNT(*) AS open_count
FROM open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

The `open_tickets` CTE is an expression **scoped to a single query**. It does not create a named view callable from other SQL statements.

### 13.2. View for a repeatedly used read interface

```sql
SELECT customer_id, COUNT(*) AS open_count
FROM v_open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

If multiple reports and applications share the definition of “open ticket,” a view provides a central point to avoid duplicating expressions.

### 13.3. Functions or APIs for operations with complex write logic

When a “close ticket” workflow requires:

- Checking staff authorization to handle the ticket.
- Verifying current status and version.
- Updating the ticket.
- Recording a history event in the same transaction.
- Returning detailed success/conflict results.

a carefully designed function/stored procedure or API service is clearer than granting `UPDATE` directly through a view.

Views help **read data in a desired shape**; they do not execute multi-step write workflows on their own.

## 14. Common Errors and Misconceptions

| Misconception or error | Correct understanding |
| --- | --- |
| “A view is a table that copies data.” | Ordinary views mainly store a query definition; materialized views store results under their own mechanism. |
| “Creating a view makes queries guaranteed faster.” | The DBMS still executes the query logic; optimize sources, plans, and indexes. |
| “Views with `WHERE` are read-only.” | Single-table views with filter conditions **can be automatically updatable** in PostgreSQL. |
| “Every view is updatable.” | Views with `JOIN`, `GROUP BY`, or `DISTINCT` are generally not automatically updatable in PostgreSQL. |
| “A computed column `UPPER(subject)` can be updated like a base column.” | Expression columns are not automatically updatable base columns. |
| “UPDATE through a view modifies a separate copy.” | Valid updates through a simple view modify rows in the **underlying base table**. |
| “A row disappearing from a view after UPDATE means it was deleted.” | The row may simply no longer satisfy the view's `WHERE` condition. |
| “`WITH CHECK OPTION` forbids DELETE too.” | It validates rows **inserted/updated** against the view condition, not deletions. |
| “LOCAL always ignores all parent view conditions.” | Conditions on parent views that also have CHECK OPTION are still checked; understand the view chain. |
| “CASCADED checks only the child view.” | CASCADED checks the child condition and underlying view layers within supported mechanisms. |
| “Being able to SELECT through a view means you can update through it.” | `SELECT` privileges differ from `UPDATE`/`DELETE`; the view may also be non-updatable. |
| “A customer-filtered view is enough to isolate tenants.” | Requires authentication, authorization, row-level policies, and controlling other access paths. |
| “GRANT on a view guarantees the role has no access to base tables.” | Check all effective granted permissions and the DBMS permission model. |
| “Views guarantee sorted results.” | Consuming queries should use an outermost `ORDER BY`. |
| “Materialized views reflect every change immediately.” | Usually requires refreshing; data can be stale between refreshes. |
| “DROP VIEW deletes source table data.” | Normally it removes only the **view object**, not source table rows directly. |
| “CREATE OR REPLACE VIEW allows arbitrary column changes.” | Subject to column contract and dependency limits, varying by DBMS. |

## 15. Practical Exercises with Solutions

The exercises below use the **initial dataset from section 2**, unless stated otherwise. When practicing write commands, use a test database and consider wrapping in a transaction that can be rolled back with `ROLLBACK`.

### Exercise 1 — Create a view showing only high-priority tickets

Write SQL to create a view `v_urgent_tickets` containing `ticket_id`, `subject`, and `priority` for tickets with `priority = 3`.

**Answer:**

```sql
CREATE VIEW v_urgent_tickets AS
SELECT ticket_id, subject, priority
FROM tickets
WHERE priority = 3;
```

On the initial dataset, this view includes **101 and 106**. Because the filter only checks `priority`, tickets in other statuses can also appear if they have priority 3.

### Exercise 2 — Read from a view instead of a table

Write a query against `v_open_tickets` returning ID and priority of open tickets, highest priority first; on ties, smaller ID first.

**Answer:**

```sql
SELECT ticket_id, priority
FROM v_open_tickets
ORDER BY priority DESC, ticket_id ASC;
```

Result by ID: **101, 106, 104**.

### Exercise 3 — Results change when the source table changes

Ticket 104 in the base table changes from `open` to `resolved`. Does `v_open_tickets` still contain 104?

**Answer:** **No**, once the source change is persisted and the read query observes the new state. The view has `status = 'open'`, not a fixed stored list.

### Exercise 4 — Distinguishing ordinary views and materialized views

After an `INSERT` into `tickets`, will a report using an ordinary view and a report using an unrefreshed materialized view necessarily show the same data?

**Answer:** **Not necessarily.** An ordinary view reads current source state according to query consistency rules; a materialized view typically reflects only data from the most recent refresh.

### Exercise 5 — Is a JOIN view automatically updatable?

Why doesn't `v_ticket_overview`, which joins `tickets` and `customers`, automatically allow all `UPDATE` operations through the view in PostgreSQL?

**Answer:** Two-table views do not satisfy PostgreSQL's **automatically updatable simple view** rules. To support updates, you must design direct writes to base tables or an appropriate `INSTEAD OF` trigger/rule mechanism, along with permission and constraint checks.

### Exercise 6 — Computed columns

`v_subject_uppercase` returns `subject_uppercase = UPPER(subject)`. Can `subject_uppercase` be updated automatically via `UPDATE` through the view under standard rules?

**Answer:** **No.** It is a computed expression column, not a simple reference to a base column. To change the subject, update the base `subject` column via a valid write path.

### Exercise 7 — UPDATE through a filtered view without CHECK OPTION

Ticket 101 is initially `open`. Run `UPDATE v_open_tickets SET status = 'in_progress' WHERE ticket_id = 101`. Is row 101 deleted from the base table?

**Answer:** **No.** If permitted, the base row remains with status `in_progress`; it simply stops appearing in the view filtering for `open` tickets.

### Exercise 8 — UPDATE through a view with CHECK OPTION

Repeat Exercise 7 against `v_open_tickets_guarded`, which has `WITH CHECK OPTION`. What happens?

**Answer:** **Rejected**, because `in_progress` after the update violates the view's `status = 'open'` condition. In the base data, ticket 101 remains `open`.

### Exercise 9 — INSERT through a view

Determine whether a row with `ticket_id = 107`, `status = 'open'`, `priority = 2`, `customer_id = 10` can be inserted through `v_open_tickets_guarded`, assuming valid subject/timestamp and unused ID.

**Answer:** **Yes, it can**, if privileges and other constraints permit. The inserted row satisfies the view predicate, the customer foreign key exists, and priority is within the valid range.

### Exercise 10 — DELETE and CHECK OPTION

A developer says, “Because of `WITH CHECK OPTION`, `DELETE FROM v_open_tickets_guarded WHERE ticket_id = 104` cannot delete the ticket.” Is that statement correct?

**Answer:** **Incorrect.** `CHECK OPTION` restricts `INSERT`/`UPDATE` through the view based on membership conditions; it does not block `DELETE`. If the view allows deletion, permissions are sufficient, and FK/constraints permit, source row 104 can be deleted.

### Exercise 11 — Distinguishing LOCAL and CASCADED

`v_open_parent` filters `status = 'open'` and **has no CHECK OPTION**. Child views filter `priority >= 2`. If ticket 101's `status` is updated to `in_progress` while keeping `priority = 3`, which check mode rejects the operation in the example?

**Answer:** `WITH CASCADED CHECK OPTION` on the child view rejects it because the parent condition is violated. `WITH LOCAL CHECK OPTION` only checks the direct child condition and any CHECK OPTIONs declared at lower layers, so in this setup the update can be accepted.

### Exercise 12 — Counting customers with no tickets

Why does `v_customer_ticket_counts` use `COUNT(t.ticket_id)` after `LEFT JOIN` instead of `COUNT(*)`?

**Answer:** Because customer Hoa with no tickets still produces a `LEFT JOIN` result row with `NULL` values in `t` columns. `COUNT(*)` would count that row as 1; `COUNT(t.ticket_id)` counts only actual non-null ticket IDs, giving Hoa **0** tickets.

### Exercise 13 — SELECT and UPDATE privileges

A role is granted only `GRANT SELECT ON v_ticket_overview` and has no update permission through the view. Can we conclude the role has no write permissions on any other database object?

**Answer:** **No.** You must inspect privileges granted directly, through other groups/roles, and on other objects. A `SELECT` grant on one view proves nothing about database-wide permissions.

### Exercise 14 — Views with customer data

An application creates `v_customer_10_tickets` with `WHERE customer_id = 10`. Why can't this view definition alone serve as proof that the caller is definitely customer 10?

**Answer:** Because the view predicate only restricts **rows returned through the view**. Caller identity must be authenticated, per-customer/tenant permissions enforced, other data access paths restricted, and DML controlled; a view name replaces none of these security steps.

### Exercise 15 — Choosing VIEW or CTE

A `status = 'open'` filter expression is used by ten different reports. Which object should be considered? What if the logic is used only once inside a complex query?

**Answer hint:** For widely shared logic, a **named view** centralizes the definition and manages the read interface. For one-off logic, a **CTE** improves readability without adding schema objects. Evaluate permissions, dependencies, and execution costs.

## 16. Checklist for Designing a View in a Real Project

1. **Identify purpose and domain:** what does the view return, for whom, and is it read-only or also writable?
2. **Choose clear names and explicit column lists:** which columns belong to the application contract, and are any sensitive?
3. **Verify join keys:** if using `JOIN`, are keys correct; could it multiply rows for one entity?
4. **Check filter predicates and `NULL`:** could the view accidentally drop needed rows? Does a `WHERE` on a `LEFT JOIN` alter semantics?
5. **Distinguish sets and duplicates:** is `DISTINCT` or `GROUP BY` needed? Would deduplication mask a join bug?
6. **If updates are intended:** does the view meet DBMS updatability rules; which columns are truly writable?
7. **If `WHERE` and writes are present:** is `WITH CHECK OPTION`, `LOCAL`, or `CASCADED` needed?
8. **If read-only is intended:** are permissions granted properly and direct write paths to base tables checked?
9. **Evaluate security:** check view owner, invoker privileges, RLS, tenants, and other accessible views.
10. **Evaluate performance:** identify common queries, base table indexes, and execution plans; is a materialized view needed?
11. **Consider consistency:** what point-in-time/snapshot do view results reflect; is materialized staleness acceptable?
12. **Manage schema changes:** which tables does the view depend on, who uses which column names, and what migrations/tests are needed?
13. **Test edge cases:** empty tables, customers with zero tickets, status transitions, `NULL`, two roles with different privileges, constraint-rejected DML.
14. **Have an operational plan:** know who owns the view definition, monitor performance, revoke obsolete grants, and update documentation when logic changes.

## Key Takeaways

**An ordinary view is a named query saved in the schema.** It helps reuse `SELECT` logic, hide `JOIN` complexity, and provide a tailored data shape for consumers. **It does not inherently store rows like a table, does not automatically guarantee performance or authorization, and does not guarantee output ordering if the consuming query lacks `ORDER BY`.**

**Updatability through a view is conditional.** In PostgreSQL, simple single-table views can automatically support `INSERT`, `UPDATE`, and `DELETE`; views with `JOIN`, aggregation, or `DISTINCT` are usually not automatically updatable. For filtered views, `WITH CHECK OPTION` prevents `INSERT`/`UPDATE` from creating rows outside the condition; `LOCAL` and `CASCADED` differ when views are stacked across layers, though **never use CHECK OPTION as a substitute for access control or business validation**.

When designing a system, clearly decide **whether a view is for reading or writing**, which constraints are enforced by base tables, which authorization policies apply, and whether results need materialization for speed. A good view is not just a cleaner `SELECT` — it is a **data interface with clearly defined semantics, update scope, and operational ownership**.
