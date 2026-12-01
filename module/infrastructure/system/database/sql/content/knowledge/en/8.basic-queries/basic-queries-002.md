# Selecting Individual Columns, Aliasing, and Avoiding `SELECT *` Dependency

In SQL, `SELECT` determines **which expressions appear in the query result**. A statement can retrieve a single column, multiple columns, computed expressions, or aggregate results. When writing SQL for applications, **selecting the exact columns needed** and **assigning meaningful aliases** makes queries both semantically clear and stable in output for application code, APIs, or reports.

The `SELECT *` syntax is convenient when exploring a table, but it ties the query to the entire current column set. When columns are added to a table, data grows larger, or a table is joined with another, that dependency can increase data transfer, create duplicate column names, make result-reading code harder to control, and unintentionally expose unnecessary information.

This lesson explains how to select individual columns, alias columns and tables, qualify column names in JOINs, and intentionally design an **output contract**. The examples use **PostgreSQL**, but the core principles apply broadly across SQL and relational database management systems.

## 1. Column Selection Is Part of a Query's Meaning

Suppose the `customers` table has these columns:

| Column | Meaning |
| --- | --- |
| `customer_id` | Customer identifier |
| `full_name` | Full name |
| `email` | Email address |
| `phone` | Optional phone number |
| `created_at` | Record creation timestamp |
| `internal_note` | Note for internal staff only |

A customer list screen only needs **the ID, name, and registration timestamp**. Two queries can both return those three pieces of information, yet they establish different data contracts:

```sql
-- Retrieve all existing columns of the table.
SELECT *
FROM customers;

-- Select only the data the screen needs.
SELECT customer_id, full_name, created_at
FROM customers;
```

In the first query, the application layer receives `email`, `phone`, and `internal_note` as well, even though the UI does not display them. In the second query, the result has exactly the **three listed columns**, in the order written.

This brings three concrete benefits:

1. **Clarity of intent:** readers looking at the SELECT immediately see which fields the feature uses.
2. **Output stability:** adding new columns to the table does not automatically expand the number of columns returned by this query.
3. **Cost and data-scope control:** avoids fetching large or unnecessary columns, while reducing the risk of leaking internal data through query results.

A good SQL statement is not necessarily the shortest; it should precisely express **the input to filter** and **the output to return**.

### 1.1. What Is Projection?

In relational algebra, a **projection** selects the attributes of a relation. In SQL, the expression list after SELECT handles output column selection, for example:

```sql
SELECT customer_id, full_name
FROM customers;
```

However, SQL defaults to **bag semantics** (allowing multiple duplicate rows) in many queries. Thus, `SELECT full_name` can still return the same name multiple times; unlike pure set-theoretic projection, SQL only removes duplicate rows when `DISTINCT` or an equivalent rule is used.

```sql
-- May return multiple rows with the same full_name.
SELECT full_name
FROM customers;

-- Returns each full_name value once under DISTINCT semantics.
SELECT DISTINCT full_name
FROM customers;
```

**Selecting columns** and **deduplicating rows** are two separate decisions. Do not add DISTINCT merely to mask a wrong JOIN or flawed data design.

## 2. Self-Contained Example Environment

The following statements use PostgreSQL temporary tables so you can experiment independently within a single session:

```sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    internal_note TEXT NULL
);

CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELED')),
    created_at TIMESTAMPTZ NOT NULL
);

INSERT INTO demo_customers
    (customer_id, full_name, email, phone, created_at, internal_note)
VALUES
    (1, 'An',   'an@example.test',   '0901000001',
        TIMESTAMPTZ '2026-04-01 09:00:00+07', 'Priority customer'),
    (2, 'Binh', 'binh@example.test', NULL,
        TIMESTAMPTZ '2026-04-02 10:00:00+07', NULL),
    (3, 'Chi',  'chi@example.test',  '0901000003',
        TIMESTAMPTZ '2026-04-03 11:00:00+07', 'Internal use only');

INSERT INTO demo_orders
    (order_id, customer_id, total_amount, status, created_at)
VALUES
    (101, 1, 200000.00, 'PAID',
        TIMESTAMPTZ '2026-04-05 08:00:00+07'),
    (102, 1,  50000.00, 'PENDING',
        TIMESTAMPTZ '2026-04-06 13:00:00+07'),
    (103, 2,  75000.00, 'PAID',
        TIMESTAMPTZ '2026-04-07 14:00:00+07');
```

The sample data has three customers and three orders; customer **Chi** has no orders yet. Both tables have `customer_id` and `created_at` columns. That name overlap will help demonstrate why qualifying column sources is necessary when joining.

## 3. Selecting One Column, Multiple Columns, and Expressions

### 3.1. Selecting a Single Column

```sql
SELECT full_name
FROM demo_customers
ORDER BY customer_id;
```

Result:

| full_name |
| --- |
| An |
| Binh |
| Chi |

Even though `customer_id` appears in `ORDER BY`, the query still returns only the `full_name` column. In simple queries, PostgreSQL allows sorting by a source column that does not appear in the SELECT list, provided no other rule such as DISTINCT restricts it.

### 3.2. Selecting Multiple Columns as Needed

```sql
SELECT customer_id, full_name, email
FROM demo_customers
ORDER BY customer_id;
```

Result:

| customer_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.test |
| 2 | Binh | binh@example.test |
| 3 | Chi | chi@example.test |

**The order in the SELECT list** determines output column order; **ORDER BY** determines row order. These two orders are independent:

```sql
SELECT email, customer_id, full_name
FROM demo_customers
ORDER BY full_name DESC;
```

The query returns columns in the order `email`, `customer_id`, `full_name`, while rows are sorted by `full_name` descending. Without `ORDER BY`, SQL makes no guarantee on row order, even when SELECT includes the primary key.

### 3.3. SELECT Can Contain Expressions, Not Just Column Names

```sql
SELECT
    order_id,
    total_amount,
    total_amount * 0.10 AS estimated_tax,
    total_amount * 1.10 AS estimated_total
FROM demo_orders
ORDER BY order_id;
```

The two columns `estimated_tax` and `estimated_total` are computed at query time. They **are not persisted as physical columns** on `demo_orders`. The 10% rate is purely illustrative and does not represent tax policy in all scenarios; real tax calculations require specific computation and rounding rules.

A SELECT expression can be arithmetic, a function, `CASE`, string concatenation, or an aggregate result:

```sql
SELECT
    customer_id,
    full_name,
    CASE
        WHEN phone IS NULL THEN 'No phone number'
        ELSE 'Phone number provided'
    END AS phone_status
FROM demo_customers
ORDER BY customer_id;
```

Aliasing lets consumers understand `phone_status` as a derived column, rather than receiving a long expression header or an unreadable auto-generated name.

## 4. Column Aliases with AS: Output Names, Not Source Names

An **alias** names a column or expression **in the output of the current SELECT block**:

```sql
SELECT
    customer_id AS id,
    full_name AS customer_name,
    created_at AS registered_at
FROM demo_customers;
```

The output has columns `id`, `customer_name`, `registered_at`; the underlying table column names remain `customer_id`, `full_name`, `created_at`. **AS does not rename table columns** and executes no DDL command.

In many DBMSs, the AS keyword can be omitted when defining an alias:

```sql
SELECT customer_id id, full_name customer_name
FROM demo_customers;
```

However, writing `AS` explicitly is generally easier to read, especially with long expressions. Good naming conveys **the meaning of the value** or **the output contract** expected by the consumer layer:

```sql
SELECT
    customer_id AS customer_id,
    full_name AS customer_name,
    created_at AS customer_registered_at
FROM demo_customers;
```

If the original name is already clear, renaming it is not required. `customer_id AS customer_id` is valid but usually redundant; only alias when you want a consistent output naming convention or need to avoid collisions.

### 4.1. Aliasing Expressions Is a Good Habit

```sql
SELECT
    customer_id,
    COALESCE(phone, '(not provided)') AS display_phone,
    UPPER(full_name) AS uppercase_name
FROM demo_customers
ORDER BY customer_id;
```

Without AS, the DBMS may generate a default name based on the function or expression. Such names are less stable for data-reading code and fail to convey product semantics like an intentional alias.

Aggregate example:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_order_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Naming them `order_count` and `total_order_amount` distinguishes order counts from monetary totals. Avoid naming both generically as `total`, which causes confusion when mapping to DTOs or APIs.

### 4.2. Alias Names, Casing, and Double Quotes

In PostgreSQL, **unquoted** identifiers are typically folded to lowercase:

```sql
SELECT full_name AS customerName
FROM demo_customers;
-- PostgreSQL output column name is typically customername.
```

If you want to preserve casing or include spaces in the name:

```sql
SELECT
    full_name AS "customerName",
    created_at AS "Registration Date"
FROM demo_customers;
```

Double quotes `"` here denote an **identifier** (column/alias name), unlike single quotes `'` which denote a **string value**. However, aliases with spaces or mixed casing force outer queries, ORMs, and reporting tools to quote consistently. For long-lived SQL, `snake_case` conventions like `customer_name` and `registered_at` are usually more practical.

Avoid overly generic aliases or names that collide with SQL keywords. Meaningful, stable names matter more than short ones. If JSON needs camelCase keys, the application layer can map from SQL aliases or use quoted aliases per an agreed contract.

### 4.3. Avoiding Duplicate Output Column Names

SQL can produce a result set with **two columns sharing the same label**, depending on the query:

```sql
SELECT
    customer_id AS id,
    customer_id + 1000 AS id
FROM demo_customers;
```

The output can contain two columns both labeled `id`. Code reading a ResultSet by name or an object-mapping tool may not know which column to pick; some libraries pick the first, while others behave differently or raise an error.

Give them distinct names:

```sql
SELECT
    customer_id AS customer_id,
    customer_id + 1000 AS external_display_id
FROM demo_customers;
```

Especially in JOINs, avoid naming multiple keys `id`. Output column names are part of the data interface between SQL and its consumers.

## 5. Table Aliases and Qualified Column Names

When joining, multiple tables can share the same column names. In the sample data, both `demo_customers` and `demo_orders` have `customer_id` and `created_at`.

```sql
-- Unclear which table created_at comes from:
SELECT customer_id, created_at
FROM demo_customers
JOIN demo_orders
    ON demo_customers.customer_id = demo_orders.customer_id;
```

In PostgreSQL, this query fails with an **ambiguous column** error because both tables supply `customer_id` and `created_at`.

Add table aliases:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.created_at AS order_created_at
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

`c` is an alias for `demo_customers`, and `o` is an alias for `demo_orders`. The dot in `c.customer_id` indicates the column belongs to source `c`, **not part of the column name itself**.

Some readable naming conventions:

- For short queries with two clear tables, `c`/`o` are common aliases.
- With multiple sources having similar names, `customer`, `billing_order`, or `shipping_order` can be clearer than single letters.
- Output column aliases should describe their content, such as `customer_created_at` and `order_created_at`, to avoid two timestamps sharing the same name.

In PostgreSQL, once a table is aliased as `AS c`, the alias becomes its primary reference in that query block; you cannot continue referencing the original name `demo_customers.customer_id` in the same block as if no alias existed.

### 5.1. Distinguishing Table Aliases from Column Aliases

```sql
SELECT
    c.full_name AS customer_name
FROM demo_customers AS c;
```

- `AS c` names the **table source** so it can be referenced as `c.full_name`.
- `AS customer_name` names the **output column** for the expression `c.full_name`.

Aliasing a table does not rename output columns; aliasing a column does not rename the table or the stored database column.

### 5.2. The More Tables Joined, the Easier SELECT * Causes Confusion

```sql
-- Can return both customer_id and both created_at columns:
SELECT *
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id;
```

In the result, the column names `customer_id` and `created_at` can appear **twice**. They belong to two different tables, but looking only at labels in a mapping tool may fail to distinguish them. Moreover, the query drags `email`, `phone`, `internal_note`, `status`, etc. into a result that the UI may not need.

Shape the output intentionally:

```sql
SELECT
    c.customer_id,
    c.full_name AS customer_name,
    o.order_id,
    o.total_amount AS order_amount,
    o.status AS order_status,
    o.created_at AS order_created_at
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

The result has six clearly distinguished columns. **Not every JOIN keeps row count equal to customer count:** customer An has two orders and appears twice in the INNER JOIN result; that is the correct result of a one-to-many relationship, not a SELECT bug.

### 5.3. `table_alias.*` Is a Middle Ground That Still Depends on Schema

```sql
SELECT c.*, o.order_id, o.total_amount
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id;
```

`c.*` expands to **all current columns of source `c`**. It avoids pulling every column from `o`, yet still carries all customer columns—including `internal_note`—and remains exposed if `demo_customers` adds columns. Therefore, `c.*` is only suitable when you genuinely intend to retrieve every column of that source.

## 6. Where Can a SELECT Alias Be Used?

A key point in SQL syntax and semantics: SELECT output expressions are logically evaluated **after** FROM and WHERE, so a SELECT alias cannot by default be used directly in the same block's WHERE clause.

```sql
-- Invalid in PostgreSQL:
SELECT
    total_amount * 1.10 AS estimated_total
FROM demo_orders
WHERE estimated_total >= 100000;
```

At the WHERE step, `estimated_total` is not yet a source column. There are two valid ways to express this.

**Approach 1 — repeat the expression:**

```sql
SELECT
    order_id,
    total_amount * 1.10 AS estimated_total
FROM demo_orders
WHERE total_amount * 1.10 >= 100000
ORDER BY order_id;
```

**Approach 2 — use a subquery or CTE to expose the output column to an outer block:**

```sql
WITH order_totals AS (
    SELECT
        order_id,
        total_amount * 1.10 AS estimated_total
    FROM demo_orders
)
SELECT
    order_id,
    estimated_total
FROM order_totals
WHERE estimated_total >= 100000
ORDER BY order_id;
```

In the outer SELECT block, `estimated_total` is already a column supplied by the `order_totals` source, so WHERE can validly reference it.

### 6.1. ORDER BY Can Use Output Aliases

```sql
SELECT
    customer_id,
    SUM(total_amount) AS total_spending
FROM demo_orders
GROUP BY customer_id
ORDER BY total_spending DESC, customer_id;
```

PostgreSQL allows ORDER BY to use the `total_spending` alias from SELECT. Thus, aliasing computed expressions improves readability and avoids duplicating long expressions in ORDER BY.

GROUP BY and HAVING have varying alias-referencing rules across DBMSs; for instance, PostgreSQL may allow output aliases in certain GROUP BY forms, but does not support referencing arbitrary aggregate aliases in HAVING as many expect. The clear, portable way to write aggregate conditions is:

```sql
SELECT customer_id, SUM(total_amount) AS total_spending
FROM demo_orders
GROUP BY customer_id
HAVING SUM(total_amount) >= 100000
ORDER BY total_spending DESC;
```

Do not assume "if an alias exists in SELECT, it can be used in every clause." Understand the scope and rules of each query block.

### 6.2. Avoid Column Ordinal Numbers in ORDER BY

PostgreSQL and some other systems support:

```sql
SELECT customer_id, total_amount
FROM demo_orders
ORDER BY 2 DESC;
```

`2` refers to the second column position in SELECT, i.e. `total_amount`. However, if you swap the two output columns, the ORDER BY remains valid and **silently changes meaning**. In long-lived SQL, `ORDER BY total_amount DESC` or `ORDER BY order_total DESC` is much easier to maintain.

## 7. Why Does SELECT * Create Fragile Dependencies?

`*` is syntax instructing the DBMS to expand the column list of the sources in the query. It does not mean "select the columns the program needs." Below are the dependency risks to watch out for.

### 7.1. Schema Changes Automatically Alter Output

Initially:

```sql
SELECT *
FROM demo_customers;
```

The query returns six columns as defined in the temporary table. If a later migration adds a column:

```sql
ALTER TABLE demo_customers
ADD COLUMN customer_tier TEXT;
```

From the next execution onward in the same session, a direct `SELECT * FROM demo_customers` can return `customer_tier` as well. Meanwhile:

```sql
SELECT customer_id, full_name, created_at
FROM demo_customers;
```

still returns the exact three specified columns. **The result contract does not expand** merely because a column was added to the source table.

Note: this applies to a direct SELECT. Objects like **views** have DBMS-specific rules for recording result structure at creation and alteration time; do not assume a view containing `SELECT *` will always auto-expand when the base table adds columns.

### 7.2. Positional Column Mapping Becomes Brittle

An application or export pipeline sometimes reads columns by position 1, 2, 3 instead of by name:

```text
Originally expected result:
1 = customer_id
2 = full_name
3 = created_at

Actual SELECT * result:
1 = customer_id
2 = full_name
3 = email
4 = phone
5 = created_at
6 = internal_note
```

If code assumes the third column is `created_at`, `SELECT *` breaks even before the schema changes. When new columns are added, positional mapping can shift depending on the specific schema operation. An explicit SELECT list paired with mapping by **column name** reduces risk.

### 7.3. INSERT ... SELECT * Can Misalign Column Order

Suppose two tables have the same number of columns in a different order:

```sql
CREATE TEMP TABLE demo_export_source (
    customer_id INTEGER,
    full_name TEXT,
    email TEXT
);

CREATE TEMP TABLE demo_export_target (
    customer_id INTEGER,
    email TEXT,
    full_name TEXT
);
```

If written as:

```sql
-- Prone to logic bugs: positions 2 and 3 in the two tables have different meanings.
INSERT INTO demo_export_target
SELECT * FROM demo_export_source;
```

Because column counts and data types are compatible, the DBMS will not necessarily raise an error, yet email and full name get copied into the **wrong columns**. Always specify both target and source column lists explicitly:

```sql
INSERT INTO demo_export_target
    (customer_id, email, full_name)
SELECT
    customer_id,
    email,
    full_name
FROM demo_export_source;
```

This is one of the real-world ways `SELECT *` causes severe data bugs: **the SQL runs without error, yet produces wrong data**.

### 7.4. UNION and Source-Dependent Column Counts

```sql
-- Both branches must have the same number of columns and compatible types.
SELECT customer_id, full_name
FROM demo_customers
UNION ALL
SELECT customer_id, full_name
FROM demo_customers;
```

If both branches use `SELECT *` on different tables, adding a column to one table breaks the UNION query due to mismatched column counts. Even if column counts still match, **changing column order or meaning** can combine mismatched data. Writing explicit column lists in the same order across all branches preserves the set operation's contract.

### 7.5. Duplicate Column Names Cause Misreads in Applications

`SELECT *` across two tables both having `id`, `status`, or `created_at` frequently yields duplicate labels. A library mapping a ResultSet to objects/JSON by name may lose data or pick an unintended column. Therefore, assign clear, source-specific aliases like `customer_created_at`, `order_created_at`, `customer_id`, `order_id`.

## 8. How Does SELECT * Affect Performance?

Not every `SELECT *` query is slow. On small tables, tables with few columns, or features that genuinely need the full row, the difference can be negligible. However, **cost grows with the width of data actually read, processed, transferred, and held on the consumer side**.

### 8.1. Transferring More Data

Suppose a table has 100,000 rows, a screen only needs `customer_id` and `full_name`, and the table also stores a JSON column with detailed history, long descriptions, or private notes. `SELECT *` forces the driver, network, application process memory, and JSON serializer to handle far more bytes than needed.

An intuitive formula:

```text
Data transferred ≈ row count × average size of returned columns
```

This is only an estimation model. Actual size is also affected by protocol overhead, NULLs, text encoding, compression, how the DBMS stores large fields (e.g., out-of-line storage), and how the driver reads results. Still, the principle of **not fetching unused fields** remains valuable.

### 8.2. Missing Out on an Index-Only Scan Plan

Suppose a screen looks up a customer by email and returns ID and name:

```sql
SELECT customer_id, full_name
FROM demo_customers
WHERE email = 'an@example.test';
```

In PostgreSQL, with an appropriate index, a query needing only columns present in the index **can** execute as an *index-only scan* when row visibility allows. For example, a covering index may be considered for this access pattern:

```sql
CREATE INDEX idx_demo_customers_email_cover
ON demo_customers (email)
INCLUDE (customer_id, full_name);
```

If `SELECT *` is used instead, the output also demands `phone`, `created_at`, `internal_note`, and any newly added columns. That index does not cover all those columns, so the DBMS may have to visit the heap table to fetch the missing data. However, writing an explicit column list does not guarantee the DBMS picks an index-only scan: the plan still depends on statistics, table size, selectivity, tuple visibility, and estimated cost.

**Do not create indexes just to avoid SELECT * on a small table.** Index selection should be based on actual queries, read/write workload, and measurements.

### 8.3. Large Data and Sensitive Columns

Columns containing long text, binary data, or large JSON payloads increase bandwidth and memory usage when selected. Moreover, a column like `internal_note` may be inappropriate for a public API even if the database account has read privileges on it.

Explicit column selection reflects the **principle of data minimization** and reduces the chance of accidentally exposing internal fields. Even so, it **does not replace** access control: you still need proper database permissions, API authorization checks, and restrictions on serializing sensitive fields in the application layer.

### 8.4. Optimization Requires Measurement, Not Slogans

You can inspect the plan in PostgreSQL:

```sql
EXPLAIN
SELECT customer_id, full_name
FROM demo_customers
WHERE email = 'an@example.test';
```

In an appropriate environment, `EXPLAIN (ANALYZE, BUFFERS)` **actually runs the SELECT query** and records timing, row counts, and buffers accessed. Measure against data with representative scale and distribution. On a tiny temp table of a few rows, PostgreSQL choosing a Seq Scan over an index does not prove the index is useless on a real table of millions of rows.

The goal here is to identify **where extra columns actually consume resources**, rather than assuming every query using `*` is equally bad.

## 9. Output Contracts for APIs, JDBC, and Reports

An application query rarely exists in isolation. Its result is received by a driver, mapped into an object/DTO, serialized to JSON, or fed into a report table. Therefore, **the names, types, order, and semantics of returned columns** should be treated as a contract between SQL and consuming code.

### 9.1. Designing SELECT Around DTO Needs

Suppose an order management screen needs:

```text
OrderListItem
├── orderId
├── customerName
├── orderTotal
└── orderCreatedAt
```

The query can return those exact four fields with meaningful column names:

```sql
SELECT
    o.order_id AS order_id,
    c.full_name AS customer_name,
    o.total_amount AS order_total,
    o.created_at AS order_created_at
FROM demo_orders AS o
JOIN demo_customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.created_at DESC, o.order_id DESC;
```

The output excludes `email`, `phone`, `internal_note`, and other columns unrelated to this feature. The application layer can map `order_id` to `orderId` and `customer_name` to `customerName` by convention.

### 9.2. Example Reading by Name in Java/JDBC

This example uses explicit SQL and reads `ResultSet` by column label:

```java
String sql = """
    SELECT
        o.order_id AS order_id,
        c.full_name AS customer_name,
        o.total_amount AS order_total,
        o.created_at AS order_created_at
    FROM demo_orders AS o
    JOIN demo_customers AS c
        ON c.customer_id = o.customer_id
    WHERE o.status = ?
    ORDER BY o.created_at DESC, o.order_id DESC
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            String customerName = rs.getString("customer_name");
            BigDecimal orderTotal = rs.getBigDecimal("order_total");
            OffsetDateTime createdAt =
                    rs.getObject("order_created_at", OffsetDateTime.class);

            // Use the read values to construct the application DTO.
        }
    }
}
```

This snippet assumes an existing `Connection connection` and the necessary imports for JDBC, `BigDecimal`, and `OffsetDateTime`. Whether a specific driver supports mapping `TIMESTAMPTZ` to `OffsetDateTime` should be verified for the driver/version in use; this is an illustrative read pattern, not a standalone program.

The advantage of `rs.getLong("order_id")` over `rs.getLong(1)` is that the code **does not depend on column position** in the SELECT list. Still, if an alias is renamed or multiple columns share the same label, reading by name can still fail. Thus, avoid arbitrarily renaming output aliases while consumers rely on them.

**Using the `?` placeholder for filter values** provides safe parameter binding; never concatenate user input directly into SQL strings. Dynamic column names in SELECT/ORDER BY cannot be substituted with value placeholders the same way; if the application allows selecting columns or sort orders, map them through an allowlist of permitted identifiers.

### 9.3. SELECT * Easily Leaks Internal Contracts

If an API uses `SELECT *` and auto-serializes entities to JSON, adding an `internal_note` column to the database can cause unintended data exposure if mapping layers lack safeguards. A DTO layer explicitly declaring which fields the API may expose reduces this risk. However, **security must be enforced independently of how SELECT is written**; unauthorized users must not gain access merely by changing a query or calling another endpoint.

## 10. Selecting Columns in Aggregate Queries

The SELECT list also determines the granularity of a report. For paid order revenue:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_total
FROM demo_orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
```

The result has one row per customer appearing in the paid group. You cannot arbitrarily add `order_id` to SELECT without aggregating it or adding it to GROUP BY (except in cases where the DBMS recognizes a valid functional dependency), because each customer group may span multiple order IDs:

```sql
-- Invalid in standard aggregation:
SELECT customer_id, order_id, SUM(total_amount)
FROM demo_orders
GROUP BY customer_id;
```

Column selection therefore relates to **result granularity**: does each row represent an order, a customer, or an aggregate group? Adding more columns can force changes to GROUP BY and produce more rows in the report than intended.

### 10.1. Preserving Customers Without Orders via LEFT JOIN

```sql
SELECT
    c.customer_id,
    c.full_name AS customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_order_amount
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

With this sample, Chi appears despite having no orders. `COUNT(o.order_id)` is 0 for Chi, whereas `COUNT(*)` would count the NULL-extended row from LEFT JOIN and yield 1. `COALESCE(SUM(...), 0)` represents a zero total when no orders exist; that rule fits this order-total report example, though NULL should not be blindly replaced with 0 in every problem.

Aliases `order_count` and `total_order_amount` state the metric type clearly, preventing confusion between two aggregate columns named `count` or `sum`.

### 10.2. Choosing Output Columns in CTEs and Subqueries

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        total_amount
    FROM demo_orders
    WHERE status = 'PAID'
)
SELECT
    customer_id,
    SUM(total_amount) AS paid_total
FROM paid_orders
GROUP BY customer_id;
```

The CTE carries only the three columns actually needed for downstream processing. Writing `SELECT *` in both the CTE and the outer query propagates source-schema coupling across multiple layers. In pipelines with multiple CTEs or views, **explicitly naming columns at each boundary** makes data flow easy to trace and schema changes safer.

## 11. When Is SELECT * Still Reasonable?

`SELECT *` is not invalid syntax. Its appropriateness depends on the context:

| Situation | Assessment |
| --- | --- |
| Quick table exploration in a dev environment | Can use `SELECT * ... LIMIT ...` to inspect available data; mind permissions and sensitive columns |
| Application query returning a fixed DTO/API | Prefer an explicit column list to preserve the contract |
| Joining multiple tables with overlapping column names | Select and alias each column individually |
| Export/import across tables or different systems | List target and source columns explicitly to avoid order mismatches |
| Multi-stage reporting with GROUP BY/CTE/views | Specify output columns and expressions clearly |
| Internal inspection tool genuinely needing the full row | Can use `*` intentionally, with appropriate row limits and permissions |
| `COUNT(*)` | **Recommended for counting rows**; `*` here does not mean fetching every column to the application |
| `EXISTS (SELECT 1 ...)` | `SELECT 1` clearly expresses an existence check; in many DBMSs, the SELECT list inside EXISTS does not determine returned data |

`COUNT(*)` and `SELECT *` are two distinct things:

```sql
-- Returns a single row-count value.
SELECT COUNT(*)
FROM demo_orders;

-- Returns all columns of every row.
SELECT *
FROM demo_orders;
```

`COUNT(*)` does not force the database to transmit every column value of every row to the client. Similarly, `EXISTS` checks whether matching rows exist without exporting the subquery's columns:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

In this example, `SELECT 1` clarifies that the subquery exists solely to check for order presence, requiring no column from `demo_orders` as output. PostgreSQL generally ignores the target-list expression values inside EXISTS, though special expressions such as set-returning functions can be exceptions; `SELECT 1` is simple and readable.

## 12. Workflow for Writing Clear SELECT Queries for a New Feature

When building a data-reading feature, you can follow this workflow:

1. **Define the grain of a single result row:** one customer, one order, one order line, or one aggregate group?
2. **List the fields the consumer genuinely needs:** name, ID, timestamp, quantity, status; identify any restricted fields.
3. **Choose source tables and JOIN relationships:** check which table owns overlapping column names; use clear table aliases.
4. **Write an explicit SELECT:** pick each column or expression, qualify with prefixes when needed, and assign meaningful, stable aliases.
5. **Apply appropriate WHERE, GROUP BY, and HAVING:** ensure row and group correctness; do not add arbitrary columns that alter aggregation granularity.
6. **Specify ORDER BY and row limits if needed:** row order differs from column order; pagination requires a stable tie-breaker key.
7. **Map results by expected name and type:** the JDBC/ORM/API layer uses a DTO with a clear column contract rather than relying on implicit order.
8. **Measure resources at scale:** inspect returned column/row counts, payload size, execution plan, and transfer cost.

### Reference Query Template

```sql
SELECT
    o.order_id AS order_id,
    c.full_name AS customer_name,
    o.status AS order_status,
    o.total_amount AS order_total,
    o.created_at AS order_created_at
FROM demo_orders AS o
JOIN demo_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 20;
```

This query explicitly declares **5 result columns**, the source of each column, the filter condition, and the row ordering. If `customer_tier` is added to the customers table, or `internal_review_note` is added to the orders table, this query will not automatically expose them.

## 13. Common Mistakes and Misconceptions

| Pattern or Assumption | Problem | How to Handle |
| --- | --- | --- |
| "`SELECT *` is always faster because it takes fewer characters" | SQL character count does not dictate data volume or execution plan | Select only needed columns; measure when optimizing |
| "`SELECT *` is always slow" | Small tables or cases needing the whole row may show little difference | Evaluate by data volume and purpose |
| "Adding alias `AS x` renames the table column" | An alias is only an output label within the query scope | Use ALTER TABLE when you truly intend to change the schema |
| `SELECT created_at` after joining two tables that both have it | Unqualified column source causes an ambiguous column error | Use `c.created_at` or `o.created_at` |
| `SELECT c.*, o.*` for a DTO with fixed field names | Duplicate column names and unexpected extra columns | List columns and assign unique aliases |
| Using a SELECT alias in the same-level WHERE | The alias is not yet part of WHERE's source | Repeat the expression or use a subquery/CTE |
| Using `ORDER BY 2` in long-lived code | Reordering SELECT columns silently changes the sort column | Use column names or aliases |
| `INSERT target SELECT * FROM source` when structures are "almost identical" | Maps columns positionally, risking silent column swaps | Explicitly list both target and source columns |
| Treating `COUNT(*)` like `SELECT *` | The two constructs serve completely different purposes | Use `COUNT(*)` to count rows |
| Fetching all columns and assuming the API filtering fields is enough security | Sensitive data can still appear in logs, serialization, or memory | Select minimal columns and enforce proper authorization |
| Relying only on an `id` column from a JOIN result | Unclear which table `id` came from | Alias clearly as `customer_id`, `order_id` |
| Adding DISTINCT to eliminate JOIN duplicates | Masks granularity bugs or broken JOIN conditions | Inspect relationships and intended data grain |

## 14. Practice Exercises

These exercises use the two tables `demo_customers` and `demo_orders` from section 2.

### Exercise 1 — Select Exact Columns

The customer management screen requires: customer ID, full name, and creation date; no email, phone number, or internal note. Write a SELECT returning only those three columns, using `ORDER BY customer_id`. Explain why `SELECT *` fails to express this contract accurately.

Hint:

```sql
SELECT customer_id, full_name, created_at
FROM demo_customers
ORDER BY customer_id;
```

### Exercise 2 — Alias an Expression

Write a SELECT returning `order_id`, `total_amount`, and a column `estimated_amount_with_fee` equal to `total_amount * 1.05`. Explain whether an alias modifies table data, and why a descriptive name is preferable to an auto-generated expression name.

### Exercise 3 — Distinguish Overlapping Column Names After JOIN

JOIN `demo_customers` with `demo_orders` and return exactly: `customer_id`, `customer_name`, `order_id`, `customer_created_at`, `order_created_at`. Which aliases are needed so both timestamps clearly show their source? If SELECT were replaced with `SELECT *`, what extra columns would appear and which labels could collide?

### Exercise 4 — Aliases in WHERE

Predict why the following query is invalid in PostgreSQL:

```sql
SELECT total_amount * 1.10 AS estimated_total
FROM demo_orders
WHERE estimated_total >= 100000;
```

Rewrite one version by repeating the expression and one version using a CTE so the outer SELECT's WHERE can reference the alias.

### Exercise 5 — Schema Evolution

Suppose a migration adds `loyalty_rank INTEGER` to the customers table, and later adds an internal column `risk_comment TEXT`. Compare the output of:

```sql
SELECT *
FROM demo_customers;

SELECT customer_id, full_name
FROM demo_customers;
```

In which case does the API receive unrequested columns? What other data controls beyond the SELECT list are still required?

### Exercise 6 — Aggregating at the Right Granularity

Write a query showing one row per customer with `customer_id`, `customer_name`, `order_count`, and `total_amount`. Include customers with zero orders. Why should `COUNT(o.order_id)` be used instead of `COUNT(*)` in a LEFT JOIN? How would adding `o.order_id` directly to SELECT alter the meaning of GROUP BY?

### Exercise 7 — Positional Data Import and Export

Given a source table ordered `(customer_id, full_name, email)` and a target table ordered `(customer_id, email, full_name)`, both trailing columns being text. Why is `INSERT INTO target SELECT * FROM source` dangerous? Rewrite it using explicit column lists on both sides.

### Exercise 8 — The Star Is Not Always to Be Avoided

Distinguish the meaning of these three statements:

```sql
SELECT * FROM demo_orders;

SELECT COUNT(*) FROM demo_orders;

SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Which statement returns every column of every order? Which returns only the row count? Which returns only customer IDs with at least one order? Why does avoiding `SELECT *` in application code not mean avoiding `COUNT(*)`?

## 15. Core Knowledge Summary

An application-facing SELECT can be pictured as an **output data contract**:

```text
Business requirement / DTO
        ↓
Choose proper sources and JOIN conditions
        ↓
SELECT c.column, o.column, expression AS meaningful_alias
        ↓
Filter, group, sort, and paginate accurately
        ↓
ResultSet / DTO / report receives the exact specified columns
```

`SELECT *` pulls columns according to the current source structure, creating coupling to schema changes and bringing along unneeded columns or colliding names in JOINs. An **explicit column list** with **meaningful aliases** lets readers determine the output directly from the SQL, keeps the database-to-application interface stable, and opens opportunities to reduce transferred data.

There is no need to avoid the asterisk mechanically: `COUNT(*)` is the natural way to count rows, and `SELECT *` can be helpful during ad-hoc data exploration. In long-lived queries built for specific features, **select the fields you actually need, assign stable output names, and never rely on implicit column order or column sets**.
