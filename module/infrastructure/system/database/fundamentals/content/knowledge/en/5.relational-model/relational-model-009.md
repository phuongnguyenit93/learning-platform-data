# Distinguishing Base Tables, Derived Tables, and Query Results

When working with SQL, we constantly see cells of data arranged into rows and columns. However, **the exact same tabular appearance on screen can represent very different objects**: a real table storing data in the database, a temporary logical table formed inside a query, or a set of rows just returned to an application.

Distinguishing these concepts helps learners answer accurately: **where is the data stored, how long does it exist, who manages it, can it be updated, and when underlying data changes, does the result change accordingly?**

This lesson belongs to the **Relational Model** chapter of **DATABASE_FUNDAMENTALS**. It connects concepts of tables, keys, and integrity constraints with core SQL, while laying the groundwork for normalization, transactions, concurrent access, indexes, and choosing, connecting, and operating a database management system (DBMS). Examples use **PostgreSQL** syntax so they can be run and observed; other DBMSs may differ in syntax or updatability of views and materialized views.

## 1. Three Concepts You Must Be Able to Identify

### 1.1. Base Table

A **base table** is a table defined in the database schema, having a name, columns, data types, and usually constraints. The table's rows are managed by the DBMS inside database storage. A base table is a data source that many queries can read or modify.

For example, `customers` stores customers; `orders` stores orders. They can be created via `CREATE TABLE` and manipulated via `INSERT`, `SELECT`, `UPDATE`, and `DELETE`.

> "Base" describes the **type of data object**, not a claim that the table is an original raw source or was never populated from a query. A table created with `CREATE TABLE ... AS SELECT` still becomes an independent stored table once the command finishes.

Base tables typically persist across multiple sessions until intentionally dropped or altered. Some DBMSs also have **temporary base tables**: these are still table objects that store data, yet their lifetime is scoped to a session or transaction. Therefore, do not define "base table" simply as "a table that lasts forever."

### 1.2. Derived Table

In the **specific SQL sense**, a *derived table* is a `SELECT` subquery placed inside a `FROM` clause so the outer query can use it as a source of rows and columns.

```sql
SELECT d.order_id, d.total_amount
FROM (
    SELECT order_id, SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
) AS d
WHERE d.total_amount >= 150000;
```

In the example above, the row set temporarily named `d` is **derived** by grouping line items and summing them; the outer query filters that row set.

Key characteristics to remember:

- Can include filtering, column projection, joins, grouping, aggregations, and calculations.
- Used **within the scope of the SQL statement containing it**; it does not create a permanent table named `d` in the schema.
- The name `d` is an **alias** for referencing columns like `d.total_amount`.
- The DBMS may optimize, merge, or execute intermediate steps as it sees fit; **do not assume it always materializes a separate physical copy in memory or on disk**.
- A subquery in `FROM` can derive from one or more base tables, views, or other query expressions.

In relational theory, the phrase "derived relation" has a broader meaning: a relation defined from other relations via relational operations. In practical SQL, distinguish that broad sense from **the specific syntax `FROM (SELECT ...) AS alias`**. A view also represents a derived query, yet is not called a "derived table" in the same syntactic sense across all documentation.

### 1.3. Query Result / Result Set

A **query result** is the rows and columns produced or returned by a `SELECT` command to the caller—such as a database GUI client, driver, or application API.

```sql
SELECT order_id, status
FROM orders
WHERE status = 'paid'
ORDER BY order_id;
```

An SQL tool typically renders results in a grid identical to a base table, yet this grid **does not mean the DBMS just created a new stored table**. The result exists for the lifecycle of the query and driver/application mechanisms: it can be streamed, buffered, displayed, or copied into application memory. Those execution choices do not turn it into a named table object in the schema.

A derived table is an **intermediate input** to an enclosing query; a query result is the **observed output** of an executed query. The same `SELECT` expression can serve to produce a derived table if placed inside `FROM`, or produce the final result if sent directly to the DBMS.

### 1.4. Diagram of Relationships Between Objects

```mermaid
flowchart TD
    A["Base table: customers"] --> D["SELECT / JOIN / GROUP BY expression"]
    B["Base table: orders"] --> D
    C["Base table: order_items"] --> D
    D --> E["Derived table d in FROM"]
    E --> F["Outer SELECT statement"]
    F --> G["Query result returned to application"]
    D -. "Stores definition" .-> V["VIEW"]
    D -. "Stores result at refresh time" .-> M["MATERIALIZED VIEW"]
```

The arrows represent the **logical lineage of data**, not a claim that every query executes sequentially through these physical steps. The query optimizer may choose a different execution plan while preserving the semantics guaranteed by SQL and the DBMS.

## 2. Running Example: Customers and Book Orders

Suppose a bookstore system needs to store customers, products, orders, and line items. Each order belongs to one customer; an order can contain multiple products; purchase quantities must be positive and unit prices locked at purchase time must be non-negative.

### 2.1. Creating the Base Tables

The commands below are for an empty PostgreSQL practice environment without four identically named tables.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL
);

CREATE TABLE products (
    product_id   BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Where:

- `customers.customer_id` and `orders.order_id` are **primary keys** identifying each row.
- `orders.customer_id` is a **foreign key** referencing an existing customer.
- The composite primary key `(order_id, product_id)` of `order_items` specifies one line per product per order. If business rules need multiple lines for the same product, the key design must change.
- `CHECK` and `NOT NULL` reject certain invalid values; they do not automatically enforce all cross-table or transactional business rules.

This is an example of a **suitably normalized relational model**: customers and products have their own tables, while order line items carry the locked-in `unit_price` to preserve historical meaning independently of current list prices.

### 2.2. Loading a Small Dataset

```sql
INSERT INTO customers (customer_id, full_name) VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi');

INSERT INTO products (product_id, product_name) VALUES
    (10, 'Sách SQL'),
    (11, 'Sổ tay');

INSERT INTO orders (order_id, customer_id, ordered_on, status) VALUES
    (101, 1, DATE '2026-12-01', 'paid'),
    (102, 1, DATE '2026-12-03', 'pending'),
    (103, 2, DATE '2026-12-03', 'paid');

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (101, 10, 2, 100000.00),
    (101, 11, 1,  50000.00),
    (102, 11, 3,  50000.00),
    (103, 10, 1, 100000.00);
```

Order summary:

| `order_id` | Customer | `status` | Total from line items |
| --- | --- | --- | ---: |
| 101 | An | `paid` | 250.000 |
| 102 | An | `pending` | 150.000 |
| 103 | Bình | `paid` | 100.000 |

The totals are computed from `quantity × unit_price`. These are **computed values**, not a pre-stored column in `orders`.

## 3. Reading a Base Table Still Produces a Query Result

Consider the statement:

```sql
SELECT order_id, customer_id, status
FROM orders
ORDER BY order_id;
```

Result:

| `order_id` | `customer_id` | `status` |
| ---: | ---: | --- |
| 101 | 1 | paid |
| 102 | 1 | pending |
| 103 | 2 | paid |

Distinguish two objects:

1. **`orders`** remains the base table declared and stored in the DBMS.
2. The three rows on screen are the **result of the `SELECT` statement** drawn from `orders`; they include only the requested columns.

If `status` is dropped from the `SELECT` list, the result no longer includes the status column, even though `orders.status` still exists in the base table. Likewise, adding `WHERE` to select only paid orders yields fewer rows without deleting the other orders from the table.

Thus, **querying directly from a base table does not turn the query result into a base table**. This is a fundamental distinction when viewing data through an SQL administration tool.

## 4. Derived Table: Placing a Query Inside `FROM`

New requirement: "Compute each order's total, then keep only orders with total 150,000 or more."

### 4.1. Subquery Creating a Derived Table

```sql
SELECT
    totals.order_id,
    totals.total_amount
FROM (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM order_items AS oi
    GROUP BY oi.order_id
) AS totals
WHERE totals.total_amount >= 150000
ORDER BY totals.order_id;
```

The part inside `FROM (...) AS totals` forms a logical derived table containing:

| `order_id` | `total_amount` |
| ---: | ---: |
| 101 | 250.000 |
| 102 | 150.000 |
| 103 | 100.000 |

The outer query applies `WHERE totals.total_amount >= 150000` and therefore returns:

| `order_id` | `total_amount` |
| ---: | ---: |
| 101 | 250.000 |
| 102 | 150.000 |

Observe the two roles:

- `totals` is a **temporary name representing the subquery's result** within the running statement.
- The final two rows are the **result of the entire query**, sent to the client.

There is no `CREATE TABLE totals`; running a standalone `SELECT * FROM totals` afterward will not find a `totals` table unless a real object with the same name was created separately.

### 4.2. Derived Tables Can Combine Multiple Tables

Requirement: "Display customer name, order ID, and total amount of paid orders."

```sql
SELECT
    c.full_name,
    d.order_id,
    d.total_amount
FROM customers AS c
JOIN (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
) AS d
    ON d.customer_id = c.customer_id
ORDER BY d.order_id;
```

Expected result:

| `full_name` | `order_id` | `total_amount` |
| --- | ---: | ---: |
| An | 101 | 250.000 |
| Bình | 103 | 100.000 |

Logical steps:

1. Filter orders with `status = 'paid'`.
2. Join with line items on `order_id`.
3. Group by order and customer, computing `SUM` as `total_amount`.
4. Join derived table `d` with `customers` to retrieve names.
5. Return columns and sort as requested by the client.

Even though we interpret this step-by-step, PostgreSQL may **merge or push down operations** during optimization. Do not infer from the syntax that the subquery must finish executing, be saved as a physical table, and only then begin the outer query.

### 4.3. Conditions and Column Scope

A derived table exposes to the outer query **only the columns output by the subquery**. In the example above, the outer query can use `d.order_id`, `d.customer_id`, and `d.total_amount`; it cannot use `d.ordered_on` unless the subquery selected that column.

Column aliases set with `AS` make referencing easier. Always give an alias to a derived table even if certain DBMS versions permit omitting it in some cases. The alias exists only within the **statement scope** and does not become a table name in the schema.

If a subquery has `GROUP BY`, understand which columns are valid in `SELECT`. Non-grouped columns generally must appear inside aggregate expressions or be determined by the DBMS as functionally dependent per its supported rules. For instance, select `order_id` and total amount, not an arbitrary product name within the same order group.

## 5. CTE: Naming an Intermediate Expression Within One Statement

A **Common Table Expression (CTE)** is declared with `WITH`. It makes intermediate expressions easier to read and reference within the scope of an SQL statement according to DBMS syntax.

For example, the `JOIN` query for paid order totals can be written as:

```sql
WITH paid_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.full_name,
    p.order_id,
    p.total_amount
FROM paid_totals AS p
JOIN customers AS c ON c.customer_id = p.customer_id
ORDER BY p.order_id;
```

The result is still two rows: An / 101 / 250,000 and Bình / 103 / 100,000.

Compared with a derived table in `FROM`:

| Syntax | Naming | Scope | Typical role |
| --- | --- | --- | --- |
| `FROM (SELECT ...) AS d` | Alias `d` right after subquery | The query containing `FROM` | Use sub-result as a row source for further filtering, joining, aggregating |
| `WITH d AS (SELECT ...) ...` | CTE name `d` at start of statement | The corresponding `WITH` statement | Break complex queries into readable logical steps, referenceable per DBMS rules |

**A CTE does not automatically create a base table or a temporary table persisting across multiple SQL statements.** In PostgreSQL, the optimizer may inline or materialize a CTE depending on conditions and execution choices. The word "materialize" in an **execution plan** also does not mean it created a persistent `MATERIALIZED VIEW` in the schema.

CTEs also have a recursive form (`WITH RECURSIVE`), used for problems like hierarchies, though that is a separate topic; understanding recursive CTEs is not necessary to distinguish the three concepts of this lesson.

## 6. View: Stores a Query Definition, Usually Not Result Rows

A **standard view** is a named object in the schema created from a query definition. It provides a reusable read interface across many SQL statements, often useful for centralizing joins, calculations, or column lists.

```sql
CREATE VIEW paid_order_totals AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, o.customer_id;
```

Later, another query can read from it:

```sql
SELECT
    c.full_name,
    v.order_id,
    v.total_amount
FROM paid_order_totals AS v
JOIN customers AS c
    ON c.customer_id = v.customer_id
ORDER BY v.order_id;
```

In PostgreSQL, **a standard view stores its definition**; when querying the view, the system evaluates data against the state visible to the query/transaction at execution time. It does not maintain a separate complete table of totals updated after every change.

### How Do Views and Derived Tables Differ?

- A **derived table** is a subquery in the `FROM` clause of **one statement**; its alias does not exist after the statement finishes.
- A **view** is an object **created and named in the schema**, callable by many statements until dropped or altered.
- Both represent data **derived by a query**; they differ in **declaration, name scope, and reusability**.
- A view is not synonymous with a base table because it usually **has no independently stored set of rows**. Still, the view name resides in the DBMS object catalog.
- Access permissions through views and security semantics depend on configuration/DBMS; do not assume merely creating a view automatically hides all sensitive data.

### Can Views Be Updated?

Saying "all views are read-only" is wrong. **Some simple views are updatable**, such as a view selecting columns from a single table under specific conditions; exact rules depend on the DBMS.

Conversely, `paid_order_totals` contains `SUM`, `JOIN`, and `GROUP BY`; on PostgreSQL, it **does not automatically support direct updates** like a normal base table. A statement such as:

```sql
-- Not a valid direct update operation on this
-- aggregated view under PostgreSQL's automatic mechanism:
UPDATE paid_order_totals
SET total_amount = 999999
WHERE order_id = 101;
```

does not turn a sum expression into an arbitrary value written back into `order_items` rows. To modify the recorded quantity or price of a line item, update the **base table** under appropriate transactions and business rules. In some systems supporting triggers/rules, writes through a view can be custom-defined, though semantics must be handled explicitly.

## 7. Materialized View: Stores Computed Results at a Point in Time

A **materialized view** differs from a standard view in that the DBMS **stores the computed data** of the query. This can speed up aggregate queries, though data refreshes and storage costs must be managed.

In PostgreSQL:

```sql
CREATE MATERIALIZED VIEW paid_order_totals_mv AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, o.customer_id
WITH DATA;
```

Right after creation with the sample data, `paid_order_totals_mv` holds results corresponding to orders 101 and 103.

```sql
SELECT order_id, customer_id, total_amount
FROM paid_order_totals_mv
ORDER BY order_id;
```

If order 102 is later updated to `paid` in the base table, reading the **standard view** accounts for the new record per the query's snapshot. Yet `paid_order_totals_mv` on PostgreSQL still holds **the result from the most recent refresh**, until you run:

```sql
REFRESH MATERIALIZED VIEW paid_order_totals_mv;
```

Once the refresh completes and sees committed changes, the materialized view data can include order 102 with total 150,000. Refresh mechanisms, update timing, lock management, concurrent query allowance, and incremental refresh capabilities **differ across DBMSs**; never assume every materialized view stays automatically synchronized after each `INSERT`/`UPDATE`.

### So Is a Materialized View a Base Table?

A materialized view **stores physical rows**, yet it remains a **distinct object type with query-maintained data semantics**. Do not equate it with a base table merely because both occupy storage space. Depending on the DBMS, materialized views may support indexes and specialized refresh options.

Normal base tables are modified via direct data manipulation operations and their constraints; materialized views are typically updated through **refresh/maintenance mechanisms** supported by the DBMS. Inspecting system catalogs or update policies requires checking the actual object type.

## 8. `CREATE TABLE AS SELECT`: A Query That Creates a New Base Table

A common point of confusion: *is a table created from a query result still a base table?* Yes, if the command actually **creates a table object that stores data independently**.

PostgreSQL example:

```sql
CREATE TABLE paid_order_snapshot AS
SELECT
    order_id,
    customer_id,
    total_amount
FROM paid_order_totals;
```

After this statement:

- `paid_order_snapshot` is a **stored, named table** in the schema.
- Its initial data originates from **a `SELECT` result**.
- Subsequent updates to `orders` or `order_items` **do not automatically refresh** `paid_order_snapshot`.
- You can `INSERT`/`UPDATE`/`DELETE` on the new table subject to permissions and defined constraints.
- `CREATE TABLE ... AS SELECT` in PostgreSQL **does not automatically copy all keys, foreign keys, indexes, or constraints from the source**. When using it for business data, proactively verify and add them.

Therefore, distinguish **data origin** from **created object type**. A `SELECT` statement by itself does not persist a table; `CREATE TABLE ... AS SELECT` is a table-creation command that stores the result as of execution time.

### Temporary Tables (`TEMP TABLE`) Are Another Distinct Object

Example:

```sql
CREATE TEMP TABLE paid_order_work AS
SELECT *
FROM paid_order_totals;

SELECT * FROM paid_order_work;
```

`paid_order_work` is stored as a **named temporary table** and can be queried by subsequent statements within the session/transaction scope per DBMS rules. It is **not the same as a derived table**, because a derived table is scoped to a single query; nor is it a CTE, even though all three are commonly used for intermediate data.

**Practice environment note:** the `CREATE VIEW`, `CREATE MATERIALIZED VIEW`, `CREATE TABLE AS`, and `CREATE TEMP TABLE` commands above all create named objects. When re-running the entire script on the same schema without dropping old objects, `CREATE` may report that the object already exists. That is normal behavior, unrelated to the nature of derived tables.

## 9. Summary Comparison Table

| Feature | Base table | Derived table in `FROM` | `SELECT` result | Standard view | Materialized view |
| --- | --- | --- | --- | --- | --- |
| **Example** | `orders` | `FROM (...) AS d` | Rows returned to client | `paid_order_totals` | `paid_order_totals_mv` |
| **Named object in schema?** | Yes | No; alias is local only | No, unless saved by another command | Yes | Yes |
| **Stores its own data?** | Yes, per DBMS storage | Not a persistent table; may have physical intermediate data at runtime | Not a persistent table; client/engine may buffer | Usually stores definition only | Yes, stores computed result |
| **Lifetime scope** | Table lifecycle; temp table exception exists | The SQL statement containing it | Execution lifetime and client result lifecycle | Until view is altered/dropped | Until altered/dropped or refreshed per DBMS |
| **How data changes** | Controlled `INSERT`, `UPDATE`, `DELETE` | Modify sources and re-run query; not an independent write target | Re-run query; editing client copy does not alter DB | Via sources; some simple views are updatable | Via supported refresh/maintenance |
| **Freshness on read** | Per visible transaction/snapshot state | Evaluated during query execution | Accurate as of the query execution that produced it | Per source state visible to the view query | As of last refresh; can be stale |
| **Keys/constraints** | Can declare PK, FK, `CHECK`… | No independent PK/FK on alias | Carries no enforceable table constraints | Depends on DBMS; do not assume all constraints carry over | Depends on DBMS; not equivalent to all base table constraints |
| **Primary purpose** | Store and protect business data | Structure a query into intermediate steps | Answer an application question | Reuse a query definition | Pre-store expensive results for faster reads |

**Key distinguishing axes:** whether an object has a **name stored in the schema** or is just a **row set of a single execution**; whether it **has its own stored data** or only a **query definition**; and **by what mechanism it is refreshed**.

## 10. Are SQL Results and Mathematical Relations Completely Identical?

In the **theoretical relational model**, a relation is understood as a **set of tuples**. Sets have no completely duplicate records and no natural order. Practical SQL has several differences to keep in mind:

1. Normal `SELECT` can return **duplicate rows** (bag/multiset semantics).
2. SQL has **`NULL`**, creating three-valued logic semantics in many comparisons.
3. Never assume **row order** without `ORDER BY` on the **outermost query returning the result**.
4. SQL adds aggregate expressions, window functions, data types, and concrete execution mechanisms.

### 10.1. Example of Duplicate Records

The `order_items` table in the sample dataset contains `product_id` 10 in two orders and 11 in two orders. The query:

```sql
SELECT product_id
FROM order_items
ORDER BY product_id;
```

returns four rows:

```text
10
10
11
11
```

If a list of unique product IDs is needed:

```sql
SELECT DISTINCT product_id
FROM order_items
ORDER BY product_id;
```

the result leaves only 10 and 11. **`DISTINCT` applies across the selected columns/expressions**, not always the source table's primary key.

### 10.2. Example of Ordering

```sql
SELECT order_id
FROM orders;
```

There is no guarantee this returns 101, 102, 103 in that order. Even if several runs look identical, a new index, a new execution plan, or changed row counts can alter the result order.

To get "the two newest orders," write explicit sort criteria and add a tie-breaker key if needed:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

The result on sample data is order 103, then 102, since both share date Dec 03 and are sorted by `order_id DESC`. **`ORDER BY` placed inside a subquery or view definition does not automatically guarantee the final order of an outer `SELECT`**; write `ORDER BY` where results are returned to the client.

### 10.3. Example of `NULL`

Suppose another table has a `shipped_at` column allowing `NULL` when an order has not shipped yet. Use:

```sql
WHERE shipped_at IS NULL
```

instead of `shipped_at = NULL`, because standard comparisons with `NULL` yield `UNKNOWN` rather than `TRUE`. This applies whether data comes from a base table, derived table, or view.

These differences explain why you should not completely equate a theoretical "relation" with the "result grid" shown by an SQL tool.

## 11. Freshness and Transactions: Results Do Not Live on the Same Clock

Suppose a user is viewing totals of paid orders:

- **Base table `orders`** holds each order's current state per transactions and DBMS rules.
- **Derived table** is evaluated as part of a new query; its expression draws from the source rows that query is allowed to see.
- **Standard view** is likewise re-evaluated against sources under the visibility rules of the SQL statement/transaction, aside from specific caches/optimizations that do not alter guaranteed observational semantics.
- **Materialized view** can reflect data from an earlier refresh time.
- **A result set already returned to an application** does not update itself on screen merely because another transaction just committed; seeing the new state requires re-querying or an explicit UI refresh mechanism.

A safe transaction-verification experiment: after creating the view, execute in a PostgreSQL session:

```sql
BEGIN;

UPDATE orders
SET status = 'paid'
WHERE order_id = 102;

-- This statement, in the same transaction, sees the change it wrote itself.
SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;

ROLLBACK;
```

While the transaction is open, querying the view from the **same transaction** will include order 102 / 150,000 (assuming sample line items were unchanged). After `ROLLBACK`, `orders` status reverts to `pending` for order 102. Querying the view outside the transaction after rollback returns the original two paid orders.

This experiment **does not prove all other transactions see uncommitted updates**. Other transactions are governed by isolation levels, snapshots, and DBMS semantics.

### When Multiple Users Query Concurrently

In PostgreSQL under `READ COMMITTED`, two separate `SELECT` statements can observe different snapshots if another transaction commits between the two reads. Under stricter isolation like `REPEATABLE READ`, the same transaction has different snapshot guarantees. Therefore, saying "a view always shows the latest state" is shorthand that must be qualified by **the data snapshot the query is permitted to see**.

For materialized views, **refresh lag** exists alongside transaction isolation. When designing an order system, do not rely on an unrefreshed materialized report to decide live stock availability or payment status at transaction time.

## 12. Indexes, Optimization, and Execution Cost

A derived table or view may look like a table because we `SELECT` from it, yet performance does not automatically match querying a pre-stored table.

### 12.1. Derived Queries Often Leverage Source Table Indexes

The per-order total query in the example accesses `orders` and `order_items`. Primary keys `orders(order_id)` and `order_items(order_id, product_id)` in PostgreSQL are backed by indexes suitable for key checks; `order_items`'s composite key index can assist accessing line items by the leading `order_id` prefix depending on the plan.

Example to inspect the plan:

```sql
EXPLAIN
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id;
```

`EXPLAIN` shows the **planned execution strategy**; it may include sequential scans, index scans, hash joins, or hash aggregates depending on row counts and statistics. With only a few rows, a sequential scan can be the best choice. Never add indexes based solely on a theoretical diagram without measuring real queries.

### 12.2. Views Are Not a Performance Cache by Default

A standard view helps reuse SQL, yet **does not automatically save the cost of computing `SUM` or `JOIN`**. The optimizer can transform the view definition and enclosing query to pick a suitable plan.

Materialized views reduce recomputation on read at the cost of **storage space and refresh overhead**. If metrics must be fresh per transaction, maintenance cost or staleness may make them unsuitable.

### 12.3. Derivation Structure in a Query Does Not Dictate the Entire Physical Plan

The DBMS can:

- Push filter conditions down closer to source tables.
- Reorder joins in semantically valid ways.
- Use temporary memory or temp files for grouping/sorting when necessary.
- Choose to inline or materialize an intermediate expression based on optimizer rules/options.

A "materialize" step in `EXPLAIN` is a **runtime execution detail for one run**, not turning alias `d` into a base table usable by other SQL statements.

## 13. Which Object Should You Use for Each Need?

| Need | Starting choice | Reason |
| --- | --- | --- |
| Store orders, customers, line items, and constraints | **Base table** | Must persist business data, define keys, enforce integrity, and update via transactions |
| Split a `SELECT` into two short logical steps | **Derived table in `FROM`** | Use an intermediate result directly inside one SQL statement without creating an object |
| Express multi-step complex queries readably | **CTE** | Name query stages; no need for an independently stored table |
| Many APIs need the same calculation or column projection | **View** | Reusable definition managed inside the schema |
| Expensive aggregate reports tolerating refresh lag | **Materialized view** or suitable aggregation system | Pre-stores results for fast reads, with an explicit refresh policy |
| Save a result snapshot for point-in-time reconciliation/analysis | **`CREATE TABLE AS SELECT`**, snapshot table, or managed storage | Independent dataset; must understand constraint and freshness limits |
| Transform temporary data across multiple SQL statements in one session | **Temporary table** when needed | Holds intermediate rows across statements within DBMS-permitted lifecycle scope |
| Send paid order list to UI | **`SELECT` result** | No new table needed; application receives required rows |

When choosing a tool, ask: **does it need to be persisted or computed transiently? reuse the definition or reuse the result? how fresh must the data be? and where do constraints/transactions live?**

## 14. Common Confusions

| Wrong statement | What to understand |
| --- | --- |
| "Any row/column grid you see is a base table." | SQL tools display result sets like tables, yet they are not stored objects in the schema. |
| "`FROM (SELECT ...) AS d` creates table `d` in the database." | `d` is a statement-scoped alias; the DBMS can optimize without creating a persistent physical table. |
| "A CTE is a temporary table." | A CTE is a named query structure; a temporary table is a table object with a DBMS-managed lifecycle. |
| "Views and materialized views are the same." | Standard views store definitions; materialized views store results from a computation/refresh cycle. |
| "Creating a view makes every SQL query faster." | Views are not a physical cache by default; queries still execute against source data. |
| "A table created with `CREATE TABLE AS SELECT` stays synced with the source." | The new table is independent; staying in sync requires dedicated update logic or jobs. |
| "A table created from a query always inherits primary/foreign keys." | With `CREATE TABLE AS` in PostgreSQL, constraints and indexes are not automatically copied in full from the source. |
| "Without `ORDER BY`, results always follow the primary key." | SQL promises no order if the result-returning query omits `ORDER BY`. |
| "`SELECT` cannot contain duplicate rows because a relation is a set." | SQL returns duplicate rows by default; `DISTINCT` deduplicates across selected columns. |
| "Any view can be updated with `UPDATE`." | Updatability depends on view structure and DBMS; aggregated views generally cannot be directly updated automatically. |
| "Repeating the same query always yields the exact same result." | Other transactions may commit between reads; understand snapshots/isolation as well as sorting rules. |
| "Using a materialized view to check real-time inventory is safe." | Materialized data can be stale; transactional business decisions need appropriately consistent sources. |

## 15. Hands-On Verification Exercises

Use the exact four tables and data from Section 2; run them sequentially, then explain **which object is being created** and **which rows are the query result**.

**Exercise 1 – Reading a base table.**

```sql
SELECT order_id, status
FROM orders
ORDER BY order_id;
```

Questions: How many rows does `orders` have? Does the `SELECT` result become a new table? If only `order_id` is selected, is the `status` column deleted from the base table?

**Exercise 2 – Creating a derived table in `FROM`.**

```sql
SELECT t.order_id, t.total_amount
FROM (
    SELECT order_id, SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
) AS t
WHERE t.total_amount > 100000
ORDER BY t.order_id;
```

Predict the output, then run it. Question: can alias `t` still be used in another `SELECT` statement afterward?

**Exercise 3 – Replacing the derived table with a CTE.**

Rewrite Exercise 2 as `WITH order_totals AS (...) SELECT ...`. Compare row counts and values with Exercise 2. If results differ, check the condition `> 100000` so you do not confuse it with `>= 100000`.

**Exercise 4 – Comparing a view and a query result.**

Create the view `paid_order_totals` as in Section 6. Run:

```sql
SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;
```

Does the view have a name in the schema? Are the two rows returned to the client a physically stored `paid_order_totals` table?

**Exercise 5 – Observing changes across a transaction.**

Create `paid_order_totals_mv` as in Section 7, then run:

```sql
BEGIN;

UPDATE orders
SET status = 'paid'
WHERE order_id = 102;

SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;

SELECT order_id, total_amount
FROM paid_order_totals_mv
ORDER BY order_id;

ROLLBACK;
```

Predict why the standard view sees order 102 inside the same transaction, whereas the previously created materialized view does not yet include order 102. After rollback, query the view again and check order 102's status.

**Exercise 6 – Self-explaining the objects.**

Fill in the table:

| Name or expression | Object type | Exists after statement? | Data changes when source changes? |
| --- | --- | --- | --- |
| `orders` | ? | ? | ? |
| `FROM (SELECT ...) AS t` | ? | ? | ? |
| `WITH order_totals AS (...)` | ? | ? | ? |
| `paid_order_totals` | ? | ? | ? |
| `paid_order_totals_mv` | ? | ? | ? |
| `paid_order_snapshot` | ? | ? | ? |
| Displayed rows of `SELECT` | ? | ? | ? |

### Suggested Answers for Self-Comparison

- Exercise 1: `orders` has 3 rows. The `SELECT` result has 3 rows but creates no new table. Omitting a column from `SELECT` only changes returned columns.
- Exercise 2: totals greater than 100,000 belong to orders **101 = 250,000** and **102 = 150,000**; order 103 is exactly 100,000 so it does not satisfy `>`. `t` does not exist after the SQL statement.
- Exercise 3: A CTE with the same condition yields the same result as Exercise 2; a CTE is not saved as a schema object.
- Exercise 4: A view is a named object; in PostgreSQL, standard views store the query definition, whereas the two displayed rows are the result of that read execution.
- Exercise 5: Standard views reflect uncommitted writes made by **the reading transaction itself**; the unrefreshed materialized view still reflects its prior computation. Rollback restores `orders.status` of order 102 to `pending`.
- Exercise 6: Base table is named and stores data; derived table/CTE have local names; view stores definition; materialized view stores result at refresh time; snapshot table stores independently; result set is the output of one execution.

## 16. Things to Remember

1. A **base table** has a schema and data rows managed by the DBMS. Keys, data types, constraints, and transactions protect how business data is stored and modified.
2. A **derived table in `FROM`** is a way to use a subquery's result as an intermediate data source for a larger query. Its alias does not become a stored object.
3. A **query result** is the rows and columns generated when executing `SELECT` and returned to the client; merely viewing a result does not create a base table.
4. Both **CTEs** and **views** help organize queries, yet a CTE is scoped to a single statement whereas a view is named in the schema and reusable.
5. A **materialized view** holds computed data that must be refreshed; **`CREATE TABLE AS SELECT`** creates a table with independent data; a **temporary table** is a table with a limited lifetime.
6. What is observed depends on the **SQL statement, transaction snapshot, data sources, and refresh mechanisms**. SQL results can also contain duplicate rows, `NULL`, and no guaranteed order without `ORDER BY`.

Whenever encountering an unfamiliar name or data grid, ask: **is it an object stored in the schema, an intermediate expression, or the output of a query?** Then ask: **where does it get its data, how long does it exist, and what is responsible for refreshing or updating it?** Answering those questions is the foundation for designing accurate SQL, optimizing with evidence, and avoiding confusion between stored data and data computed on read.
