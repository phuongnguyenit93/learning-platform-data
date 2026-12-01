# Semi Join and Anti Join Patterns with EXISTS

When writing SQL, you do not always want to retrieve data from **both tables**. Many requirements only ask about the **existence of a relationship**:

- Which customers **have placed at least one** order?
- Which customers **have no** orders yet?
- Which products **have ever appeared** in order items?
- Which orders **have no** line items?
- Which customers **have orders**, but **have no paid orders**?
- Which customers have purchased **every required product category**?

Writing `JOIN` followed by `DISTINCT` sometimes returns the right list of IDs, but it can generate many unnecessary intermediate rows. In particular, a one-to-many `JOIN` multiplies rows, leading to counting or aggregation errors when the question actually only needs to know "yes or no."

SQL provides two query constructs especially well suited for this:

- **`EXISTS`**: answers "does the subquery return **at least one row**?" — expressing a **semi join**.
- **`NOT EXISTS`**: answers "does the subquery return **zero rows**?" — expressing an **anti join**.

This lesson belongs to the **Joining Tables** chapter of Database SQL. The examples run in **PostgreSQL**, though the concepts of existence/non-existence and the `EXISTS`/`NOT EXISTS` operators are widely supported across SQL databases. Details regarding execution plans, indexes, `NULL` behavior, and tool syntax may vary between database management systems.

## 1. What Are Semi Join and Anti Join Patterns?

Suppose we have two tables:

```text
customers (left table)               orders (right table)
+-------------+-------+              +----------+-------------+
| customer_id | name  |              | order_id | customer_id |
+-------------+-------+              +----------+-------------+
| 1           | An    |              | 101      | 1           |
| 2           | Binh  |              | 102      | 1           |
| 3           | Chi   |              | 103      | 2           |
| 4           | Dung  |              +----------+-------------+
+-------------+-------+
```

If we `INNER JOIN` on `customer_id`:

```text
An  - 101
An  - 102
Binh - 103
```

A customer with two orders produces **two rows**. But if the question is "which customers have at least one order," the output only needs:

```text
An
Binh
```

This is a **left semi join**: it keeps only the left-side rows that have at least one matching row on the right side; it does not include right-side columns in the result and does not multiply left-side rows by the number of matches.

Conversely, "which customers have no orders" returns:

```text
Chi
Dung
```

This is a **left anti join**: it keeps only the left-side rows that have no matching rows at all on the right side.

### 1.1. Semantic Comparison

| Operation | Question | When is a left-side row kept? | Can left-side rows be multiplied by match count? |
| --- | --- | --- | --- |
| `INNER JOIN` | Combine matching row pairs | Has one or more matching pairs | **Yes** |
| `LEFT JOIN` | Keep all left rows and attach right rows when present | Always keeps left rows | **Yes** |
| **Semi join** / `EXISTS` | Is there at least one match? | Has ≥ 1 matching right row | **No** |
| **Anti join** / `NOT EXISTS` | Is there no match? | Has 0 matching right rows | **No** |

In PostgreSQL SQL, you usually **do not write** a literal `LEFT SEMI JOIN` or `LEFT ANTI JOIN` keyword in standard SQL queries. You use `EXISTS`/`NOT EXISTS` to express the semantics; the optimizer **may** transform them into *Semi Join* or *Anti Join* plan nodes.

Conceptual diagram:

```mermaid
flowchart TD
    A["Evaluate each row from the left table"] --> B{"Does at least one matching right row exist?"}
    B -- "Yes" --> C["EXISTS: keep left row"]
    B -- "No" --> D["EXISTS: discard left row"]
    B -- "Yes" --> E["NOT EXISTS: discard left row"]
    B -- "No" --> F["NOT EXISTS: keep left row"]
```

An important point: **"keeping a left row" does not mean duplicate records in the left table are deduplicated across all columns**. If the left table contains two distinct rows whose displayed values happen to be identical, `EXISTS` evaluates both and can return both. Non-multiplication simply means a single left row is not repeated merely because multiple right rows match it.

## 2. Setting Up a Verification Dataset

So that results can be verified by hand, let's create four PostgreSQL temporary tables: customers, orders, products, and order items.

### 2.1. Relationships

```mermaid
erDiagram
    demo_customers_exists ||--o{ demo_orders_exists : "places"
    demo_orders_exists ||--o{ demo_order_items_exists : "contains"
    demo_products_exists ||--o{ demo_order_items_exists : "appears_in"
    demo_customers_exists {
        integer customer_id PK
        text full_name
        text city
    }
    demo_orders_exists {
        integer order_id PK
        integer customer_id FK
        date ordered_on
        text status
        numeric amount
    }
    demo_products_exists {
        integer product_id PK
        text category
    }
    demo_order_items_exists {
        integer order_id PK,FK
        integer product_id PK,FK
        integer quantity
    }
```

Each customer can have multiple orders; each order can contain multiple product lines. Some customers **have no orders**, and one sample order **has no line items**, allowing us to accurately test anti join scenarios.

### 2.2. Creating Tables

```sql
CREATE TEMP TABLE demo_customers_exists (
    customer_id INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL,
    city        TEXT
);

CREATE TEMP TABLE demo_orders_exists (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers_exists(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled')),
    amount      NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);

CREATE TEMP TABLE demo_products_exists (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL
);

CREATE TEMP TABLE demo_order_items_exists (
    order_id   INTEGER NOT NULL
        REFERENCES demo_orders_exists(order_id),
    product_id INTEGER NOT NULL
        REFERENCES demo_products_exists(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
```

### 2.3. Inserting Data

```sql
INSERT INTO demo_customers_exists
    (customer_id, full_name, city)
VALUES
    (1, 'An',    'Ha Noi'),
    (2, 'Binh',  'TP HCM'),
    (3, 'Chi',   'Ha Noi'),
    (4, 'Dung',  NULL),
    (5, 'Em',    'TP HCM'),
    (6, 'Giang', 'Ha Noi');

INSERT INTO demo_orders_exists
    (order_id, customer_id, ordered_on, status, amount)
VALUES
    (101, 1, DATE '2025-05-02', 'paid',       150.00),
    (102, 1, DATE '2025-05-03', 'pending',     80.00),
    (103, 2, DATE '2025-05-04', 'cancelled',  200.00),
    (104, 2, DATE '2025-05-10', 'paid',       120.00),
    (105, 2, DATE '2025-06-01', 'paid',        90.00),
    (106, 3, DATE '2025-05-06', 'pending',     50.00),
    (107, 5, DATE '2025-05-12', 'paid',        60.00),
    (108, 5, DATE '2025-05-13', 'paid',        75.00),
    (109, 3, DATE '2025-05-15', 'pending',     10.00);

INSERT INTO demo_products_exists
    (product_id, product_name, category)
VALUES
    (10, 'Book A',  'Books'),
    (11, 'Book B',  'Books'),
    (12, 'Mouse',   'Tech'),
    (13, 'Keyboard','Tech'),
    (14, 'Book C',  'Books');

INSERT INTO demo_order_items_exists
    (order_id, product_id, quantity)
VALUES
    (101, 10, 1),
    (101, 12, 1),
    (102, 11, 1),
    (103, 12, 1),
    (104, 10, 1),
    (104, 11, 1),
    (105, 13, 1),
    (106, 10, 1),
    (107, 12, 1),
    (108, 10, 1);
```

The dataset is structured intentionally:

- Customer `1` has two orders, one of which is `paid`.
- Customer `2` has three orders: one `cancelled`, two `paid`; one paid order is in June.
- Customer `3` has two `pending` orders but **no paid orders**.
- Customers `4` and `6` **have no orders yet**.
- Customer `5` has two orders and **both are paid**.
- Order `109` exists but **has no line items**.
- Product `14` exists but **has never appeared in any order item**.

In the sample dataset: there are **6 customers**, **9 orders**, **10 line items**, and **5 products**. The `paid` orders are `101, 104, 105, 107, 108`. The total `amount` of paid orders is `150 + 120 + 90 + 60 + 75 = 495`.

### 2.4. Customer–Order Reference Table

| Customer | Orders | Paid orders | Conclusion |
| --- | --- | --- | --- |
| 1 – An | 101, 102 | 101 | Has orders and has a paid order |
| 2 – Binh | 103, 104, 105 | 104, 105 | Has orders and has paid orders |
| 3 – Chi | 106, 109 | None | Has orders, no paid orders |
| 4 – Dung | None | None | No orders yet |
| 5 – Em | 107, 108 | 107, 108 | Has orders and has paid orders |
| 6 – Giang | None | None | No orders yet |

This table serves as the **manual verification key**. When reading each example, predict the `customer_id` set before looking at the SQL.

## 3. EXISTS: Semi Join to Ask "Is There at Least One?"

Requirement: **List customers who have placed at least one order, regardless of status**.

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| `customer_id` | `full_name` |
| ---: | --- |
| 1 | An |
| 2 | Binh |
| 3 | Chi |
| 5 | Em |

### 3.1. Reading the Query Row by Row on the Outer Table

In the query above:

- `c` is the **outer table**: the candidate set of 6 customers.
- `o` is the table in the subquery: used to check for orders.
- `o.customer_id = c.customer_id` is the **correlation predicate**: it connects the subquery to the customer currently being evaluated.
- `EXISTS (...)` returns `TRUE` if the subquery produces **at least one row**; otherwise it returns `FALSE`.
- `WHERE EXISTS (...)` keeps only the customers that evaluate to `TRUE`.

Truth table:

| Customer under evaluation | Matching orders by `customer_id` | `EXISTS` |
| --- | --- | --- |
| An (1) | 101, 102 | `TRUE` |
| Binh (2) | 103, 104, 105 | `TRUE` |
| Chi (3) | 106, 109 | `TRUE` |
| Dung (4) | None | `FALSE` |
| Em (5) | 107, 108 | `TRUE` |
| Giang (6) | None | `FALSE` |

**Each customer appears only once in the result**, because each row `c` is either returned or excluded, never duplicated by the number of orders.

### 3.2. Why Is SELECT 1 Commonly Written Inside EXISTS?

In the example:

```sql
EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
```

the literal value `1` **is not a test condition**. What matters is **whether a row exists or not**. In general, for a simple subquery:

```sql
EXISTS (SELECT 1 FROM ...)
```

and:

```sql
EXISTS (SELECT o.order_id FROM ...)
```

yield the same existence result if all other clauses are identical. `SELECT 1` clearly communicates that the query **does not care about column values from the right side**.

Not every complex subquery is invariant if you arbitrarily change the `SELECT` list: constructs such as `INTERSECT`, `EXCEPT`, or invalid expressions still follow their own rules. But for a simple correlated `EXISTS`, `SELECT 1` is an expressive and widely used idiom.

### 3.3. EXISTS Cares About Rows, Not Values Within a Row

```sql
SELECT
    EXISTS (SELECT NULL) AS one_null_row_exists,
    EXISTS (SELECT 1 WHERE FALSE) AS no_row_exists;
```

In PostgreSQL:

| Expression | Result |
| --- | --- |
| `EXISTS (SELECT NULL)` | `TRUE` |
| `EXISTS (SELECT 1 WHERE FALSE)` | `FALSE` |

In the first expression, the subquery returns **one row whose value is `NULL`**, so `EXISTS` is still `TRUE`. In the second expression, the subquery **returns zero rows**, so `EXISTS` is `FALSE`.

This is a fundamental difference compared to comparing `NULL` with `=` or `IN`.

## 4. How EXISTS Differs from INNER JOIN by Not Multiplying Rows

For the same requirement "customers who have placed an order," if you use `INNER JOIN`:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM demo_customers_exists AS c
JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **9 rows** because each order forms a joined pair:

| Customer | Order |
| --- | ---: |
| An | 101 |
| An | 102 |
| Binh | 103 |
| Binh | 104 |
| Binh | 105 |
| Chi | 106 |
| Chi | 109 |
| Em | 107 |
| Em | 108 |

If you only select the customer columns:

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id;
```

then An still appears twice, Binh three times, Chi twice, and Em twice.

Another way to write it is:

```sql
SELECT DISTINCT c.customer_id, c.full_name
FROM demo_customers_exists AS c
JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
```

This returns the 4 customers correctly on the sample data. However, logically it builds the set of matching pairs and then **deduplicates the result across the selected columns**. When you only need existence, `EXISTS` states the intent more directly and helps avoid counting bugs caused by one-to-many joins.

**Seeing `JOIN DISTINCT` is not automatically wrong.** If the business logic needs data from the right side or complex combination rules, `JOIN` can be appropriate. What you need to distinguish is whether **the goal is purely existence checking** or **retrieving individual row pairs**.

### 4.1. A Very Common Counting Mistake

```sql
-- Counts matched rows after JOIN: 9 orders.
SELECT COUNT(*) AS join_rows
FROM demo_customers_exists AS c
JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id;
```

The answer is **9**, not 4. To count customers with at least one order, you can use:

```sql
SELECT COUNT(*) AS customers_with_orders
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
);
-- 4
```

Or `COUNT(DISTINCT c.customer_id)` after a join if joining is genuinely required for another purpose. Before counting, always determine **what entity each row in the input set represents**.

### 4.2. The "Semi Join Preserves the Left Table's Grain" Principle

When the left table has **one row per customer** and you apply `WHERE EXISTS`, the result still has **at most one row per customer**. When the left table is `demo_orders_exists`, the result of `WHERE EXISTS` remains **one row per order**, not per product.

This mechanism is especially useful in one-to-many or many-to-many queries when a dashboard only needs to know whether the left-side entity participates in a relationship.

## 5. Adding Conditions Inside EXISTS: Which Kind of Relationship Exists?

Let's change the requirement from "has an order" to **"has at least one paid order"**:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

Result:

| `customer_id` | `full_name` | Paid orders serving as evidence |
| ---: | --- | --- |
| 1 | An | 101 |
| 2 | Binh | 104, 105 |
| 5 | Em | 107, 108 |

Now `Chi` is excluded despite having two orders, because both of those orders are `pending`.

**Conditions inside `EXISTS` define what counts as a "match."** If you replace `o.status = 'paid'` with `o.status = 'cancelled'`, only `Binh` remains.

### 5.1. Combining Conditions on the Outer Table and Inner Table

Question: **Which customers in Ha Noi have at least one paid order?**

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE c.city = 'Ha Noi'
  AND EXISTS (
      SELECT 1
      FROM demo_orders_exists AS o
      WHERE o.customer_id = c.customer_id
        AND o.status = 'paid'
  )
ORDER BY c.customer_id;
```

Only **An** is returned.

There are two layers of conditions:

- `c.city = 'Ha Noi'` applies to the **customer** in the outer table.
- `o.status = 'paid'` applies to the **orders** searched in the right table.

Together, the two conditions express "customers in Ha Noi **and** with evidence of a paid order."

### 5.2. Paid Orders Within a Time Window

Question: **Which customers have at least one paid order in May 2025?**

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
      AND o.ordered_on >= DATE '2025-05-01'
      AND o.ordered_on <  DATE '2025-06-01'
)
ORDER BY c.customer_id;
```

Answer: **An, Binh, Em**. Binh has order `104` in May; Binh's order `105` is in June, but having **one** qualifying order is enough.

A half-open time range filter (`>= start` and `< next_start`) works cleanly even if the application later changes `DATE` to `TIMESTAMP` with fractional seconds. If reporting depends on a specific time zone, define day boundaries according to the business time zone.

### 5.3. Multi-Column Correlation Predicates

Suppose data is multi-tenant, and `customer_id` is only unique **within each tenant**. Then checking whether an order exists for the right customer must match on **both `tenant_id` and `customer_id`**:

```sql
-- Conceptual example, assuming both tables have tenant_id.
SELECT c.tenant_id, c.customer_id
FROM tenant_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM tenant_orders AS o
    WHERE o.tenant_id = c.tenant_id
      AND o.customer_id = c.customer_id
      AND o.status = 'paid'
);
```

The `tenant_customers`/`tenant_orders` tables here are **conceptual examples** and do not exist in the temporary dataset. Omitting the tenant condition could match orders belonging to a customer with the same ID in another tenant, causing data corruption and potential security risks.

## 6. NOT EXISTS: Anti Join to Find Unmatched Entities

Requirement: **Customers who have no orders at all**.

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| `customer_id` | `full_name` |
| ---: | --- |
| 4 | Dung |
| 6 | Giang |

`NOT EXISTS` returns `TRUE` when the subquery **produces zero matching rows** for the customer under evaluation.

A truth table:

| Customer | Has orders? | `EXISTS` | `NOT EXISTS` |
| --- | --- | --- | --- |
| An | Yes | `TRUE` | `FALSE` |
| Binh | Yes | `TRUE` | `FALSE` |
| Chi | Yes | `TRUE` | `FALSE` |
| Dung | No | `FALSE` | `TRUE` |
| Em | Yes | `TRUE` | `FALSE` |
| Giang | No | `FALSE` | `TRUE` |

### 6.1. "Has No Orders" vs. "Has No Paid Orders"

These are two different business questions.

**Has no orders at all:**

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
-- 4, 6
```

**Has no paid orders:**

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
-- 3, 4, 6
```

`Chi` is included in the second query because Chi has orders, yet none of them satisfy `status = 'paid'`. Dung and Giang are still included because they have no orders at all.

The phrase "has no" must always be paired with **the relationship type and conditions** being excluded. Knowing only that a customer has no paid orders does not let you conclude that the customer has never placed an order.

### 6.2. Has Orders, but Has No Paid Orders

More precise requirement: **Customers who have placed at least one order, but have never paid for any order**.

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS any_o
    WHERE any_o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS paid_o
    WHERE paid_o.customer_id = c.customer_id
      AND paid_o.status = 'paid'
)
ORDER BY c.customer_id;
```

Only **Chi (3)** is returned.

This query combines:

- A semi join: **has at least one order**.
- An anti join: **has no paid orders**.

If you omit the first `EXISTS`, customers with no orders at all (Dung, Giang) are also included. This is an important logical pitfall when expressing "has activity, but has no activity of type X."

### 6.3. Finding Orders with No Line Items

Switch the left table from customers to orders:

```sql
SELECT o.order_id, o.customer_id, o.status
FROM demo_orders_exists AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.order_id = o.order_id
)
ORDER BY o.order_id;
```

The result is **order 109** — an order that has been created without any line items yet.

This is a classic data-quality check pattern: "parent record exists, but has no child records."

### 6.4. Finding Products Never Used

```sql
SELECT p.product_id, p.product_name
FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

Result: **Book C (product_id = 14)**.

Note that this query checks whether a product has appeared in **any** order line item, regardless of whether the order was paid. If the requirement is "products that have never appeared in a paid order," you must add a `JOIN` from `order_items` to `orders` and the status condition **inside** the subquery.

## 7. LEFT JOIN ... IS NULL: Another Way to Express an Anti Join

Many learners already know how to find "no related record" using `LEFT JOIN` and `IS NULL`:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM demo_customers_exists AS c
LEFT JOIN demo_orders_exists AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

On the sample dataset, the result is **Dung and Giang**, the same as `NOT EXISTS`.

### 7.1. Why Must You Check a Non-Nullable Column on the Right Side?

In `demo_orders_exists`, `order_id` is the `PRIMARY KEY`, so it is guaranteed **never `NULL`** on a real row. If `o.order_id IS NULL` after the `LEFT JOIN`, that signals no order row matched and the right-side columns are the `NULL`-extended row from the outer join.

If you instead check a **nullable** column from the right table, such as `o.optional_note IS NULL` in another schema, you could keep rows that **actually matched but happened to have an empty note**. In that case, it is no longer a true anti join.

Therefore, when using the `LEFT JOIN ... IS NULL` pattern, pick a right-side column guaranteed **not to be `NULL` on a matched row** — usually the primary key.

### 7.2. Filtering in ON vs. Filtering in WHERE

To find customers **with no paid orders**, the correct `LEFT JOIN` form is:

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
LEFT JOIN demo_orders_exists AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
-- 3, 4, 6
```

The condition `o.status = 'paid'` is placed in `ON`, meaning an order counts as a **match** only if it belongs to the customer and is paid.

The following query is **not equivalent**:

```sql
-- Wrong for "customers with no paid orders":
SELECT c.customer_id
FROM demo_customers_exists AS c
LEFT JOIN demo_orders_exists AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
  AND o.order_id IS NULL;
```

After such a join, a row cannot simultaneously have `o.status = 'paid'` and `o.order_id IS NULL` to satisfy the intended goal. Putting a right-side row filter in `WHERE` also drops unmatched left rows because comparisons against `NULL` evaluate to `UNKNOWN`.

The `NOT EXISTS` pattern is often easier to read:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
```

Every condition defining what makes a right-side row "count as a match" stays grouped together inside the subquery.

### 7.3. Do EXISTS and LEFT JOIN Anti Always Run at the Same Speed?

No. Both may be transformed by the optimizer into similar plans in simple cases, but actual cost depends on the DBMS, indexes, statistics, selectivity, `ON`/`WHERE` structure, and other conditions.

Choose `NOT EXISTS` when it expresses the requirement most clearly; then measure performance via the execution plan. Avoid absolute rules like "`LEFT JOIN IS NULL` is always faster" or "`NOT EXISTS` is always faster."

## 8. EXISTS, IN, and Especially the NOT IN Trap with NULL

When no `NULL` values interfere, "customers with orders" can also be expressed with `IN`:

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM demo_orders_exists AS o
)
ORDER BY c.customer_id;
-- 1, 2, 3, 5
```

In this example, `orders.customer_id` is declared `NOT NULL` and `customers.customer_id` is a `PRIMARY KEY`, so `IN` accurately expresses set membership.

### 8.1. NOT IN Has a Three-Valued Logic Trap

An anti join is often written concisely as:

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM demo_orders_exists AS o
)
ORDER BY c.customer_id;
-- 4, 6 with the current schema
```

On **this sample schema**, the query works because `o.customer_id` can never be `NULL`. But if the subquery can return even one `NULL`, behavior changes drastically.

Standalone example:

```sql
SELECT
    2 NOT IN (1, NULL) AS missing_but_unknown,
    1 NOT IN (1, NULL) AS known_match_is_false;
```

In PostgreSQL:

| Expression | Value |
| --- | --- |
| `2 NOT IN (1, NULL)` | `NULL` / `UNKNOWN` |
| `1 NOT IN (1, NULL)` | `FALSE` |

Why is `2 NOT IN (1, NULL)` not `TRUE`? Logically it must assert `2 <> 1` **and** `2 <> NULL`. The second part evaluates to `UNKNOWN`, so the whole expression cannot assert `TRUE`.

In `WHERE`, both `FALSE` and `UNKNOWN` are filtered out. As soon as a single `NULL` comes back from the subquery, rows that "are not in the set" **disappear from the result**.

### 8.2. Demonstrating the NULL Trap on a Synthetic Subset

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1), (NULL::integer)
)
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE c.customer_id NOT IN (
    SELECT customer_id FROM imported_customer_ids
)
ORDER BY c.customer_id;
```

The result has **0 rows**, even though intuitively you wanted every customer other than `1`. Customers unequal to `1` still get compared to `NULL`, yielding `UNKNOWN`.

Meanwhile:

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1), (NULL::integer)
)
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM imported_customer_ids AS x
    WHERE x.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

The result is **2, 3, 4, 5, 6**, because the row where `x.customer_id IS NULL` does not satisfy equality with any non-`NULL` customer key, so it **does not count as a matching row**.

### 8.3. NOT EXISTS Does Not Automatically Treat NULL as Equal to NULL

One detail to watch: `NOT EXISTS` avoids letting a `NULL` in the subquery set poison the entire `NOT IN`, yet **the correlation predicate inside it still follows normal SQL logic**.

If both key columns are nullable and the business requirement wants **two `NULL`s to count as a match**, the condition:

```sql
WHERE inner_key = outer_key
```

does not match two `NULL`s. In PostgreSQL, you can use:

```sql
WHERE inner_key IS NOT DISTINCT FROM outer_key
```

to express equality that treats `NULL` as matching `NULL`. Only use this if it matches the actual business semantics; in typical primary-key/foreign-key relationships, primary keys are non-null, so good schema design avoids this issue.

### 8.4. When Is IN/NOT IN a Reasonable Choice?

- `IN` fits membership checks well, especially when the subquery returns one column and `NULL` rules are clear.
- `EXISTS` is usually clearer when correlating on **multiple columns** or using complex match conditions.
- `NOT EXISTS` is generally a safe, easy-to-explain anti join when data may contain `NULL`.
- `NOT IN` can be correct and concise when **both the left value and the right set are guaranteed non-`NULL`** — rely on schema constraints or explicit filters, not just the coincidence that current data lacks `NULL`s.

Not every rewrite between `IN` and `EXISTS` preserves semantics in the presence of `NULL`s, complex expressions, or multi-column subqueries. Prioritize correctness first, then verify.

## 9. Correlated Subqueries: Understand the Condition Before Performance

A subquery is called **correlated** when it references values from the outer query.

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
);
```

`c.customer_id` inside the subquery is a value from the outer table. To reason about the result, you can **mentally model** the subquery checking matching orders for each customer and returning `TRUE`/`FALSE`.

However, that is a **logical mental model for reading SQL**, not a guarantee that the database physically executes the subquery once per customer. PostgreSQL and other DBMSs can *decorrelate* the predicate into a semi join using hash, merge, or nested loop strategies depending on the plan.

### 9.1. An Uncorrelated Subquery Is a Global Question

Example:

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.status = 'paid'
)
ORDER BY c.customer_id;
```

There is no `o.customer_id = c.customer_id` here. The subquery only asks: **Does at least one paid order exist anywhere in the entire system?**

With our sample data, the answer is **yes**, so **all 6 customers** are returned. This is a very common bug caused by forgetting the correlation predicate.

If there were zero paid orders in the whole table, the query above would return **0 customers**, regardless of what orders individual customers placed.

### 9.2. Not Every Condition Inside EXISTS Is a Correlation Predicate

```sql
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id  -- correlation
      AND o.status = 'paid'               -- inner row filter
)
```

Only the predicate linking to `c.customer_id` depends on the outer row. `o.status = 'paid'` is a filter on the candidate orders found. Reading the subquery this way helps spot cases where you wrote filters but forgot to link back to the right customer.

### 9.3. Aliases and Name Scoping

When both tables have a `customer_id` column, always use explicit aliases:

```sql
WHERE o.customer_id = c.customer_id
```

Do not write an ambiguous or broken condition like:

```sql
-- Unintended bug: inner column compared to itself.
WHERE o.customer_id = o.customer_id
```

This evaluates to true for every row where `o.customer_id` is non-`NULL`, without tying orders to the outer customer. As a result, `EXISTS` effectively turns into a global check and returns the wrong customer set.

Even when the SQL compiles without syntax errors, an alias typo can cause an anti join to return all rows or zero rows.

## 10. Multi-Table EXISTS: Conditional Relationship Existence

Requirement: **Which customers have at least one `paid` order containing a product in the `Books` category?**

The relationship path traverses three tables on the right side:

```text
customer
   ↓ has a paid order
order
   ↓ has a line item
order_item
   ↓ product has category Books
product
```

A clear way to write it:

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    JOIN demo_order_items_exists AS oi
        ON oi.order_id = o.order_id
    JOIN demo_products_exists AS p
        ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
      AND p.category = 'Books'
)
ORDER BY c.customer_id;
```

Result: **An, Binh, Em**.

Evidence:

- An: paid order `101` contains `Book A`.
- Binh: paid order `104` contains `Book A` and `Book B`.
- Em: paid order `108` contains `Book A`.
- Chi has a Books item in order `106`, but that order is `pending`, so Chi **does not qualify**.

Here, using `JOIN` **inside `EXISTS`** is completely appropriate: it checks whether **at least one order–item–product combination satisfies the criteria**. The outer query still returns each customer at most once.

### 10.1. What If Tech Products Are Requested Instead?

Change the condition:

```sql
AND p.category = 'Tech'
```

Result: **An, Binh, Em**, across all time:

- An: order `101` has Mouse.
- Binh: June paid order `105` has Keyboard.
- Em: order `107` has Mouse.

If only **May** is considered, add the date range condition on `o`:

```sql
AND o.ordered_on >= DATE '2025-05-01'
AND o.ordered_on <  DATE '2025-06-01'
```

Then only **An and Em** have a paid order in May containing a Tech product.

For relationship-existence questions, you must constrain **the same relationship chain** — which order, which period, which status, and which product.

### 10.2. Avoid Splitting Into Two EXISTS When Requiring the Same Order

Suppose the requirement is "customers who have a paid order containing a Tech product." This requires **the same single order** to be both paid and contain Tech.

If you write one `EXISTS` checking that the customer has a paid order, and a separate independent `EXISTS` checking that the customer has an order with Tech:

```sql
-- Not equivalent to "the same order is both paid and contains Tech".
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
AND EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    JOIN demo_order_items_exists AS oi
      ON oi.order_id = o.order_id
    JOIN demo_products_exists AS p
      ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND p.category = 'Tech'
);
```

The two conditions can be satisfied by **two different orders**. On some sample datasets the result might coincidentally match, yet the query structure **does not enforce** "same order."

Whenever a question requires **the same intermediate entity**, place all related conditions inside **a single `EXISTS` sharing the same order alias** or correlate on that intermediate key.

## 11. Semi Joins and Anti Joins at Different Entity Levels

The `EXISTS` pattern is not limited to going from customers to orders. You can choose the left table according to the "entity to return":

| Entity returned | Relationship checked | Question |
| --- | --- | --- |
| Customer | Orders | Which customers have orders? |
| Customer | Paid orders | Which customers have no paid orders? |
| Order | Order items | Which orders have at least one line item? |
| Order | Order items | Which orders have no line items? |
| Product | Order items | Which products have been bought or included in an order? |
| Product | Items in paid orders | Which products have never appeared in a paid order? |

### 11.1. Orders with at Least One Line Item

```sql
SELECT o.order_id, o.status
FROM demo_orders_exists AS o
WHERE EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.order_id = o.order_id
)
ORDER BY o.order_id;
```

The result includes every order **except `109`**, 8 orders in total.

### 11.2. Products That Have Never Appeared in a Paid Order

```sql
SELECT p.product_id, p.product_name
FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    JOIN demo_orders_exists AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status = 'paid'
)
ORDER BY p.product_id;
```

Result: **Book C (14)**.

Explanation:

- Book B appears in pending order `102` and paid order `104` → thus **Book B actually does have a paid order**, so it is **not** returned.
- Book C has never appeared in any order → returned.
- Mouse appears in paid orders `101` and `107` → not returned.
- Keyboard appears in paid order `105` → not returned.
- Book A appears in multiple paid orders → not returned.

Therefore **the exact result is only Book C (14)**. Book B illustrates why you must check the order status rather than seeing one pending order appearance and concluding "never sold in a paid order."

### 11.3. "Ever" vs. "Within a Specific Month"

A product may have appeared in a paid order over the year, yet not in **May**. For Keyboard (`product_id = 13`), the only paid order containing it is `105` in June.

```sql
SELECT p.product_id, p.product_name
FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    JOIN demo_orders_exists AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status = 'paid'
      AND o.ordered_on >= DATE '2025-05-01'
      AND o.ordered_on <  DATE '2025-06-01'
)
ORDER BY p.product_id;
```

Result: **Keyboard (13)** and **Book C (14)**. Those are the two products with no line items in a paid May order.

## 12. Multi-Level Negation: Expressing "All" with Nested NOT EXISTS

`EXISTS` expresses "**there is at least one**," while `NOT EXISTS` expresses "**there is none**." You can express "**every required item has a match**" by negating the existence of a counterexample:

> A customer bought **every required product category** when **there does not exist any required category that the customer failed to buy**.

This pattern is commonly called **relational division**, and it is very useful for requirements like "has all," "completed every," or "was granted every required."

### 12.1. The Required Set

Consider two required categories: `Books` and `Tech`. In this example, "bought" means having at least one **paid order in May 2025** containing a product in that category.

```sql
WITH required_categories(category) AS (
    VALUES ('Books'::text), ('Tech'::text)
)
SELECT category
FROM required_categories
ORDER BY category;
```

### 12.2. Double NOT EXISTS SQL Query

```sql
WITH required_categories(category) AS (
    VALUES ('Books'::text), ('Tech'::text)
)
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_categories AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM demo_orders_exists AS o
        JOIN demo_order_items_exists AS oi
          ON oi.order_id = o.order_id
        JOIN demo_products_exists AS p
          ON p.product_id = oi.product_id
        WHERE o.customer_id = c.customer_id
          AND o.status = 'paid'
          AND o.ordered_on >= DATE '2025-05-01'
          AND o.ordered_on <  DATE '2025-06-01'
          AND p.category = r.category
    )
)
ORDER BY c.customer_id;
```

The result is **An (1)** and **Em (5)**.

### 12.3. Reading From Inside Out

For a given customer `c` and category `r`:

1. The inner check (under the inner `NOT EXISTS`) checks whether a paid May order exists containing a product in category `r`.
2. The middle `NOT EXISTS` returns `TRUE` if **the customer is missing category `r`**.
3. The query over `required_categories` looks for **any missing required category**.
4. The outer `NOT EXISTS` keeps the customer when **no missing category exists**.

Evaluation table:

| Customer | Has paid Books in May? | Has paid Tech in May? | Has both? |
| --- | --- | --- | --- |
| An | Yes (101) | Yes (101) | Yes |
| Binh | Yes (104) | No (Tech paid is in June) | No |
| Chi | No | No | No |
| Dung | No | No | No |
| Em | Yes (108) | Yes (107) | Yes |
| Giang | No | No | No |

### 12.4. The Empty Requirement Set Trap

If `required_categories` **has zero rows**, the outer `NOT EXISTS (SELECT ... FROM required_categories ...)` returns `TRUE` for **every customer**. This follows the logical rule *vacuous truth* (every element of an empty set satisfies a condition).

If the business rule requires that "the required set must not be empty," add a check that at least one requirement row exists:

```sql
WITH required_categories(category) AS (
    VALUES ('Books'::text), ('Tech'::text)
)
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM required_categories
)
AND NOT EXISTS (
    SELECT 1
    FROM required_categories AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM demo_orders_exists AS o
        JOIN demo_order_items_exists AS oi
          ON oi.order_id = o.order_id
        JOIN demo_products_exists AS p
          ON p.product_id = oi.product_id
        WHERE o.customer_id = c.customer_id
          AND o.status = 'paid'
          AND o.ordered_on >= DATE '2025-05-01'
          AND o.ordered_on <  DATE '2025-06-01'
          AND p.category = r.category
    )
)
ORDER BY c.customer_id;
```

`EXISTS (SELECT ... FROM required_categories)` ensures at least one requirement is defined, while the double `NOT EXISTS` ensures none of those requirements is missing.

## 13. EXISTS and Aggregates: "Has Any Row" vs. "Meets a Count Threshold"

### 13.1. Finding Customers with at Least One Paid Order

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
);
```

This only asks "is there ≥ 1," without counting exact totals.

### 13.2. Finding Customers with at Least Two Paid Orders

When a requirement specifies a quantity threshold, `EXISTS` can be combined with `GROUP BY` and `HAVING`:

```sql
SELECT c.customer_id, c.full_name
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 2
)
ORDER BY c.customer_id;
```

The result is **Binh (2)** and **Em (5)**, as each has two paid orders. An has only one paid order.

Another approach is pre-aggregating:

```sql
WITH paid_counts AS (
    SELECT customer_id, COUNT(*) AS paid_count
    FROM demo_orders_exists
    WHERE status = 'paid'
    GROUP BY customer_id
)
SELECT c.customer_id, c.full_name, pc.paid_count
FROM demo_customers_exists AS c
JOIN paid_counts AS pc
  ON pc.customer_id = c.customer_id
WHERE pc.paid_count >= 2
ORDER BY c.customer_id;
```

`JOIN` with a pre-aggregated set is appropriate if **you also need to return `paid_count`** per customer. `EXISTS` fits when you only need the threshold check.

### 13.3. The EXISTS(SELECT COUNT(*)) Without GROUP BY/HAVING Trap

The following query looks like it asks "has at least one order," but it is **logically wrong**:

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT COUNT(*)
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
);
```

An aggregate query `SELECT COUNT(*)` **without `GROUP BY`** normally returns **one row** even when zero source rows match, with value `0`. Because of that, `EXISTS` sees **one result row** and returns `TRUE` for all six customers.

If you want "has an order," do not put `COUNT(*)` in the subquery's `SELECT` list just for `EXISTS` to inspect. Use:

```sql
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
```

If you want "at least two," use `GROUP BY ... HAVING COUNT(*) >= 2` or an explicit aggregate query.

## 14. EXISTS in SELECT: Boolean Flags Instead of Filtering Rows

`EXISTS` is not restricted to `WHERE`. PostgreSQL lets you put Boolean expressions directly in the `SELECT` list:

```sql
SELECT
    c.customer_id,
    c.full_name,
    EXISTS (
        SELECT 1
        FROM demo_orders_exists AS o
        WHERE o.customer_id = c.customer_id
    ) AS has_any_order,
    EXISTS (
        SELECT 1
        FROM demo_orders_exists AS o
        WHERE o.customer_id = c.customer_id
          AND o.status = 'paid'
    ) AS has_paid_order
FROM demo_customers_exists AS c
ORDER BY c.customer_id;
```

Result:

| Customer | `has_any_order` | `has_paid_order` |
| --- | --- | --- |
| An | `TRUE` | `TRUE` |
| Binh | `TRUE` | `TRUE` |
| Chi | `TRUE` | `FALSE` |
| Dung | `FALSE` | `FALSE` |
| Em | `TRUE` | `TRUE` |
| Giang | `FALSE` | `FALSE` |

This query **keeps all six customers** and adds yes/no flags. It works well when a UI screen displays the full customer list along with "has ordered" and "has paid order" statuses.

### 14.1. Using CASE for Labeling

```sql
SELECT
    c.customer_id,
    c.full_name,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM demo_orders_exists AS o
            WHERE o.customer_id = c.customer_id
              AND o.status = 'paid'
        ) THEN 'has_paid_order'
        WHEN EXISTS (
            SELECT 1
            FROM demo_orders_exists AS o
            WHERE o.customer_id = c.customer_id
        ) THEN 'only_unpaid_or_cancelled'
        ELSE 'no_orders'
    END AS order_state
FROM demo_customers_exists AS c
ORDER BY c.customer_id;
```

Result:

| Customer | `order_state` |
| --- | --- |
| An | has_paid_order |
| Binh | has_paid_order |
| Chi | only_unpaid_or_cancelled |
| Dung | no_orders |
| Em | has_paid_order |
| Giang | no_orders |

The order of `CASE` branches matters: a customer with a paid order also has an order in general, so you must test the **more specific** condition first if you want the corresponding label.

In SQL Server, `EXISTS` expressions are typically placed in `CASE WHEN EXISTS (...) THEN 1 ELSE 0 END` rather than assuming a SQL Boolean value can be selected directly as in PostgreSQL.

## 15. EXISTS in UPDATE and DELETE: Acting on Related Conditions

Semi join and anti join patterns are also useful when **updating or deleting** rows based on the existence of related rows. The examples below are **safe demonstrations inside a transaction with `ROLLBACK`**, leaving the temporary dataset unchanged.

### 15.1. Updating a Reporting Flag for Customers with Paid Orders

Suppose an application wants to store a flag column:

```sql
ALTER TABLE demo_customers_exists
ADD COLUMN has_paid_history BOOLEAN NOT NULL DEFAULT FALSE;

BEGIN;

UPDATE demo_customers_exists AS c
SET has_paid_history = TRUE
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
);

SELECT customer_id, has_paid_history
FROM demo_customers_exists
ORDER BY customer_id;

ROLLBACK;
```

Inside the transaction, customers `1, 2, 5` are updated to `TRUE`. After `ROLLBACK`, the column still exists because `ALTER TABLE` ran **before** the transaction; the flag changes from `UPDATE` are undone.

Persisting derived flags can cause **stale data bugs** when orders later change status, are deleted, or are added. If it can be computed quickly from source data, consider using `EXISTS` at query time instead of maintaining duplicate flags. If a stored flag is required for optimization, you must design a synchronization mechanism.

### 15.2. Deleting Data Based on Missing Relationships

Suppose a staging table holds temporary records. You might want to delete records no longer referenced by a child table using `NOT EXISTS`, though real operations must account for FKs and business rules.

Example on sample products:

```sql
BEGIN;

DELETE FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.product_id = p.product_id
)
RETURNING p.product_id, p.product_name;

ROLLBACK;
```

Inside the transaction, the result returns **Book C (14)**. `ROLLBACK` undoes the delete so the sample data remains available for study.

**Warning:** A `DELETE ... WHERE NOT EXISTS` statement does not by itself guarantee safety under all concurrent write races from other sessions. `FOREIGN KEY` constraints and transactions are the structural safeguard; business deletion rules may require additional checks and synchronization.

## 16. Performance: Why Does EXISTS Often Express Existence Checks Efficiently?

An `EXISTS` query only needs to determine whether **at least one row satisfies the condition**, without returning every matching right-side row. As an optimization opportunity, the engine can avoid scanning additional matching rows once existence is established.

However, this does not mean PostgreSQL **always** runs the subquery row by row and short-circuits on the first match. The optimizer can rewrite it into a semi join plan using a hash table on the right side or other techniques, depending on predicates and statistics.

### 16.1. Plan Nodes You Might Encounter

When running PostgreSQL `EXPLAIN`:

```sql
EXPLAIN
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
);
```

You may see plan nodes such as:

- `Nested Loop Semi Join`.
- `Hash Semi Join`.
- `Merge Semi Join`.
- A `SubPlan` or another plan if the predicate cannot be decorrelated equivalently.

With `NOT EXISTS`, you may see `Hash Anti Join` or `Nested Loop Anti Join`. Exact node choices depend on version, query shape, statistics, and data volume.

**Semantics do not depend on plan names:** the same valid SQL query can be executed via multiple plans while returning the exact same row set.

### 16.2. Which Indexes Usually Help?

The basic correlation predicate:

```sql
WHERE o.customer_id = c.customer_id
  AND o.status = 'paid'
```

suggests an index on the **inner table** covering the lookup columns:

```sql
CREATE INDEX idx_demo_orders_customer_status
ON demo_orders_exists (customer_id, status);
```

If you frequently look up a customer's paid orders within a date range:

```sql
CREATE INDEX idx_demo_orders_customer_status_date
ON demo_orders_exists (customer_id, status, ordered_on);
```

For workloads predominantly checking `paid`, PostgreSQL also supports partial indexes:

```sql
CREATE INDEX idx_demo_orders_paid_customer
ON demo_orders_exists (customer_id)
WHERE status = 'paid';
```

A partial index only stores `paid` rows matching its declared predicate. Query predicates must align with it so the optimizer can prove usability; prepared statements and parameterized predicates can affect whether the planner can prove the predicate matches the index.

On a dataset with only a handful of rows, a `Seq Scan` can be faster than using an index. That is not proof that the index "doesn't work"; evaluate indexes against realistic data sizes and distributions.

### 16.3. Multi-Table Join Paths Need Indexes on the Relevant Keys

For a path from customer → order → order item → product:

- `orders(customer_id, status, ordered_on)` helps filter orders by customer.
- `order_items(order_id, product_id)` already has an index from its composite primary key in this example, supporting lookups by `order_id`.
- `products(product_id)` has a primary key index.
- If queries often start from `category` or filter products by category, an index on `products(category)` may help depending on size and selectivity.

No single index is optimal for every `EXISTS` query. Inspect the **correlation predicates**, actual join path, and execution plan.

### 16.4. Measuring Plans with EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
);
```

`EXPLAIN ANALYZE` actually executes the query; here the query is read-only. For `UPDATE`/`DELETE` statements, `EXPLAIN ANALYZE` will also execute the modification, so never run it carelessly on production data.

When analyzing output, look at input row counts, returned rows, loop counts, scan/index costs, statistics accuracy, and duplicate checks. **Never treat rewriting `EXISTS` into `JOIN DISTINCT` as an "optimization" without measuring on real data.**

## 17. Correlation, NULLs, and Asymmetric Conditions

### 17.1. Comparisons Inside EXISTS Still Follow Three-Valued SQL Logic

If the condition:

```sql
WHERE o.customer_id = c.customer_id
```

encounters `NULL` on either side, equality evaluates to `UNKNOWN`, which is rejected by the inner `WHERE`. The outer `EXISTS` then only checks whether the subquery returned **any rows passing the condition**; it does not turn `UNKNOWN` into a match.

### 17.2. NOT EXISTS and Range Conditions

Consider the question: "Customers with no paid orders **in May**."

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
      AND o.ordered_on >= DATE '2025-05-01'
      AND o.ordered_on <  DATE '2025-06-01'
)
ORDER BY c.customer_id;
```

Result: **3, 4, 6**.

Binh's June paid order does not matter because Binh **already has** paid order `104` in May. If Binh only had the June order and nothing in May, Binh would be included despite having a paid order in another period.

Always place **the entire exclusion criteria** inside the same subquery. "Has no orders" and "has no orders matching the time window" are two different scopes.

### 17.3. Existence Checks Reflect Only Visible Committed State

In a DBMS with transactions and snapshot isolation, a `NOT EXISTS` query returns results based on the data **the statement is permitted to see** at its snapshot/isolation level. If another session just created an order without committing yet, the query might not see it.

Once the other transaction commits, re-running the exact same SQL can return a different set. This is normal multi-session behavior, not non-determinism in `NOT EXISTS`.

## 18. NOT EXISTS Does Not Replace Unique Constraints Under Concurrent Writes

A dangerous design mistake is using `NOT EXISTS` to decide whether to insert a new row and **assuming that check prevents two concurrent sessions from inserting duplicates**.

Suppose there is a subscription table:

```sql
CREATE TEMP TABLE demo_subscriptions (
    customer_id INTEGER NOT NULL,
    newsletter_id INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (customer_id, newsletter_id)
);
```

An application might attempt:

```sql
INSERT INTO demo_subscriptions (customer_id, newsletter_id)
SELECT 1, 10
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_subscriptions AS s
    WHERE s.customer_id = 1
      AND s.newsletter_id = 10
);
```

In a **single session**, this inserts only if `(1, 10)` does not exist yet. But two concurrent transactions can both observe "does not exist" and both attempt to insert. Only the **primary key constraint** reliably prevents duplicate data at the database level in this scenario.

PostgreSQL supports constraint-backed idempotent inserts:

```sql
INSERT INTO demo_subscriptions (customer_id, newsletter_id)
VALUES (1, 10)
ON CONFLICT (customer_id, newsletter_id) DO NOTHING;
```

`ON CONFLICT DO NOTHING` relies on the unique/primary key constraint to handle write contention rather than just a prior read check. For more complex business workflows, appropriate transactions, locks, or isolation levels may be needed.

**Separate the two goals:**

- `NOT EXISTS` in `SELECT`: find entities lacking a relationship in currently visible data.
- Rule "never store two rows with the same key" on write: requires `UNIQUE`/`PRIMARY KEY` and contention-safe write handling.

## 19. Semi Joins in Applications and Data Security

### 19.1. Permission Checks Based on Relationship Existence

An application may check whether the current user belongs to a group authorized to access a resource:

```sql
-- Conceptual example, assuming resources and memberships tables exist.
SELECT r.resource_id, r.title
FROM resources AS r
WHERE EXISTS (
    SELECT 1
    FROM memberships AS m
    WHERE m.resource_id = r.resource_id
      AND m.user_id = $1
      AND m.active = TRUE
);
```

`$1` is an authenticated, safely bound user parameter. `resources`/`memberships` are illustrative tables and do not exist in the temporary dataset.

The correlation predicate `m.resource_id = r.resource_id` is critical: omitting it could let **any membership** grant access to **every resource**.

Still, `EXISTS` is only part of authorization. In multi-tenant systems, enforce tenant scoping and appropriate security policies across relevant layers; never rely on a minimal example to cover complete access control.

### 19.2. Avoid Exposing Sensitive Rows When Only an Existence Flag Is Needed

When you only need to know whether a customer has a paid order, `EXISTS` lets you return customer IDs or existence flags without returning detailed order columns. This helps avoid unnecessary data in results, though it does not replace access control rules on the tables the query is allowed to read.

### 19.3. Java/JDBC with PreparedStatement

Example finding customers with orders of a parameterized status:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class CustomerQuery {
    public void printCustomersWithOrderStatus(
            Connection connection,
            String status
    ) throws SQLException {

        String sql = """
            SELECT c.customer_id, c.full_name
            FROM demo_customers_exists AS c
            WHERE EXISTS (
                SELECT 1
                FROM demo_orders_exists AS o
                WHERE o.customer_id = c.customer_id
                  AND o.status = ?
            )
            ORDER BY c.customer_id
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, status);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.printf(
                        "%d: %s%n",
                        rows.getInt("customer_id"),
                        rows.getString("full_name")
                    );
                }
            }
        }
    }
}
```

If called with `status = "paid"` on the same PostgreSQL session containing the temporary tables, the output is An, Binh, and Em. Temporary tables exist only within **the connection that created them**, so real applications should use permanent tables/schemas or ensure the query runs on the practice connection.

Prepared statements prevent concatenating raw user input directly into SQL. They do not guarantee that the status value is valid: the application still needs to validate parameters according to its business contract.

## 20. How SQL Databases Handle EXISTS/NOT EXISTS

`EXISTS` and `NOT EXISTS` are standard constructs across relational database systems. Differences mainly lie in **optimization strategies**, surrounding syntax, and supporting features:

| DBMS | Notes |
| --- | --- |
| **PostgreSQL** | Supports correlated subqueries, `EXISTS`/`NOT EXISTS`, and may show `Semi Join`/`Anti Join` nodes in `EXPLAIN`; offers `IS NOT DISTINCT FROM` for `NULL`-safe comparison. |
| **SQL Server** | Uses `EXISTS`/`NOT EXISTS` in `WHERE`, `CASE`; execution plans can use semi join/anti join operators. Update syntax and row-limiting syntax differ from PostgreSQL. |
| **MySQL** | Supports `EXISTS`/`NOT EXISTS`; the optimizer may use semijoin/antijoin strategies depending on version, predicates, and query structure. |
| **Oracle Database** | Supports `EXISTS`/`NOT EXISTS` and related optimizer transformations; read consistency and `NULL` handling should be evaluated under Oracle semantics. |
| **SQLite** | Supports correlated subqueries with `EXISTS`/`NOT EXISTS`; plans can be inspected with `EXPLAIN QUERY PLAN`, with different index/optimizer choices than PostgreSQL. |

A basic pattern translates quite directly:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

However, **do not** copy PostgreSQL-specific syntax such as `IS NOT DISTINCT FROM`, `RETURNING`, `DATE '...'`, or `EXPLAIN (ANALYZE, BUFFERS)` blindly to another DBMS without checking actual support.

The `NOT IN` `NULL` trap stems from three-valued SQL logic and requires attention across many DBMSs; even if each optimizer has its own strategies, a query that returns the **wrong business meaning** does not become right merely by running faster.

## 21. Common Mistakes and Fixes

| Wrong or misleading pattern | Cause | How to fix / clarify |
| --- | --- | --- |
| Using `JOIN` then `COUNT(*)` to count customers with orders | Each order creates a row after join | `COUNT(*)` over customers with `WHERE EXISTS`, or intentional `COUNT(DISTINCT customer_id)` |
| `EXISTS` missing `o.customer_id = c.customer_id` | Performs a global check instead of per-customer relationship | Add the correlation predicate on the right keys |
| `NOT EXISTS` missing `status='paid'` filter when asking "no paid orders" | Excludes customers with any order at all | Put all predicates defining the excluded relationship inside the subquery |
| `NOT IN` on a set that can contain `NULL` | Three-valued logic turns non-matches into `UNKNOWN` | Prefer `NOT EXISTS` or prove the subquery set is non-`NULL` |
| `LEFT JOIN ... WHERE nullable_column IS NULL` | May keep matched rows whose column happens to be `NULL` | Check a column guaranteed `NOT NULL` on matched rows, or use `NOT EXISTS` |
| Putting `o.status='paid'` in `WHERE` when writing an anti join | Filter accidentally drops `NULL`-extended rows | Put it in `ON` or use `NOT EXISTS` |
| `EXISTS(SELECT COUNT(*) ...)` | `COUNT(*)` without `GROUP BY` returns one row even on an empty set | Use `EXISTS(SELECT 1 ...)` or `HAVING` when a threshold is needed |
| Using two separate `EXISTS` when requiring the same order to satisfy two traits | Two traits could be satisfied by two different orders | Combine conditions into one subquery sharing the same order alias |
| Assuming `EXISTS` physically runs once per left row | Confusing logical model with optimizer execution plan | Use `EXPLAIN` to inspect the actual plan |
| Relying solely on `NOT EXISTS` to block concurrent duplicate inserts | Two transactions can both see non-existence at once | Use `UNIQUE`/`PRIMARY KEY` constraints and atomic write handling |
| Adding `LIMIT 1` inside every `EXISTS` to "optimize" | `EXISTS` already only checks for at least one row; the optimizer handles it | Keep queries clear and measure performance when needed |
| Interpreting `EXISTS(SELECT NULL)` as `FALSE` | `EXISTS` checks for **rows**, not non-NULL values | One row containing `NULL` still makes `EXISTS` return `TRUE` |

## 22. Practice Exercises with Answers

Use the `demo_customers_exists`, `demo_orders_exists`, `demo_products_exists`, and `demo_order_items_exists` dataset created in Section 2. Before running each query, write down your expected list of IDs.

### Exercise 1 — Customers with at Least One Order

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** `1, 2, 3, 5`. Customers 4 and 6 have no orders yet.

### Exercise 2 — Customers with No Orders

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** `4, 6`.

### Exercise 3 — Customers with No Paid Orders

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

**Answer:** `3, 4, 6`. Customer Chi has two pending orders but no paid orders.

### Exercise 4 — Customers Who Have Orders, but No Paid Orders

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

**Answer:** Only `3` (Chi). The first condition excludes customers with no orders at all.

### Exercise 5 — Orders with No Line Items

```sql
SELECT o.order_id
FROM demo_orders_exists AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.order_id = o.order_id
);
```

**Answer:** `109`.

### Exercise 6 — Products Never Included in Any Order

```sql
SELECT p.product_id
FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

**Answer:** `14`.

### Exercise 7 — Products Not Included in Any Paid Order in May

```sql
SELECT p.product_id
FROM demo_products_exists AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_order_items_exists AS oi
    JOIN demo_orders_exists AS o
      ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status = 'paid'
      AND o.ordered_on >= DATE '2025-05-01'
      AND o.ordered_on <  DATE '2025-06-01'
)
ORDER BY p.product_id;
```

**Answer:** `13, 14`. Keyboard only appeared in a paid order in June; Book C has never appeared at all.

### Exercise 8 — Why Does JOIN Count 9 Instead of 4?

```sql
SELECT COUNT(*)
FROM demo_customers_exists AS c
JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id;
```

**Answer:** The query counts **9 customer–order pairs**, not distinct customers with orders. An `EXISTS` semi join preserves one row per customer, so it counts **4 customers**.

### Exercise 9 — Does EXISTS(SELECT COUNT(*)) Check for Orders?

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT COUNT(*)
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** This returns **all six customers** in PostgreSQL because `COUNT(*)` without `GROUP BY` always returns one row, even when the count is 0. To check for orders, use `EXISTS (SELECT 1 ... WHERE ...)`.

### Exercise 10 — The NOT IN Trap

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE c.customer_id NOT IN (
    SELECT x.customer_id
    FROM (VALUES (1), (NULL::integer))
        AS x(customer_id)
)
ORDER BY c.customer_id;
```

**Answer:** Returns zero rows. IDs other than 1 evaluate to `UNKNOWN` because the right set contains `NULL`. Replace with `NOT EXISTS` using the proper correlation predicate to get `2, 3, 4, 5, 6`.

### Exercise 11 — Customers with at Least Two Paid Orders

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 2
)
ORDER BY c.customer_id;
```

**Answer:** `2, 5`.

### Exercise 12 — Customers Who Bought Both Books and Tech in May

Use the required set `('Books'), ('Tech')` and double `NOT EXISTS` as shown in Section 12.

**Answer:** `1, 5`. An bought both categories in paid order `101`; Em bought Tech in order `107` and Books in order `108`. Binh bought Tech in June, so Binh does not qualify when the window is May.

### Exercise 13 — Three Customer Order States

Write a query classifying customers into:

- `has_paid_order`.
- `has_orders_but_none_paid`.
- `no_orders`.

**Suggested answer:**

```sql
SELECT
    c.customer_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM demo_orders_exists AS o
            WHERE o.customer_id = c.customer_id
              AND o.status = 'paid'
        ) THEN 'has_paid_order'
        WHEN EXISTS (
            SELECT 1
            FROM demo_orders_exists AS o
            WHERE o.customer_id = c.customer_id
        ) THEN 'has_orders_but_none_paid'
        ELSE 'no_orders'
    END AS customer_order_state
FROM demo_customers_exists AS c
ORDER BY c.customer_id;
```

**Answer:** `1, 2, 5` are in paid state; `3` has orders but none paid; `4, 6` have no orders.

### Exercise 14 — Demonstrating a Subquery Missing Correlation

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders_exists AS o
    WHERE o.status = 'paid'
)
ORDER BY c.customer_id;
```

**Answer:** Returns all six customers because paid orders exist globally in the system. Missing `o.customer_id = c.customer_id` means the query fails to check orders per customer.

### Exercise 15 — Writing an Anti Join Yourself with LEFT JOIN

Write a query to find customers with no paid orders using `LEFT JOIN ... IS NULL`.

**Answer:**

```sql
SELECT c.customer_id
FROM demo_customers_exists AS c
LEFT JOIN demo_orders_exists AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Result: `3, 4, 6`. `o.order_id` is chosen for the `NULL` check because as a primary key it cannot be `NULL` in a real order row.

## 23. Reasoning Process for Relationship Existence Queries

When given a business question about "has had," "has not had," "has X but not Y," "has never," or "every," walk through these steps in order:

1. **Identify the entity to return:** customer, order, product, or line item? This becomes the outer/left table in your model.
2. **Identify the relationship to test:** which table or chain of tables provides the relevant evidence?
3. **Write the correlation predicate on the right keys:** link inner rows to outer rows using the appropriate keys; in multi-tenant schemas, include full scope keys.
4. **Define a "matching row" precisely:** status, date window, product category, access permissions, and other criteria must all apply together.
5. **Choose `EXISTS` or `NOT EXISTS`:** keep entities with at least one piece of evidence, or keep entities with none?
6. **If you need "has X but not Y,"** combine `EXISTS` and `NOT EXISTS` conditions; do not overlook entities that have no data at all.
7. **If you need "meets every requirement,"** use the "no missing requirement exists" pattern with double `NOT EXISTS`, and decide how an empty requirement set should behave.
8. **If `NULL` values are possible,** avoid swapping an anti join to `NOT IN` without checking three-valued logic; verify whether the correlation uses `=` or requires `NULL`-safe comparison.
9. **If you need counts greater than one,** consider `GROUP BY`/`HAVING` or pre-aggregation; plain `EXISTS` only tests presence or absence.
10. **If the query gates data writes,** do not treat `NOT EXISTS` as a substitute for `UNIQUE`/`PRIMARY KEY` under concurrency.
11. **Verify with test data covering 0, 1, and multiple child rows:** a customer with no orders, a customer with one order, a customer with multiple orders, and a customer with non-qualifying statuses.
12. **Optimize only after semantics are right:** check `EXPLAIN`, indexes on correlation keys, and filter predicates; never assume one form is always fastest.

The core takeaway is that **`EXISTS` and `NOT EXISTS` select outer-table rows based on relationship existence rather than generating row pairs like regular `JOIN`s**. Once you understand correlation predicates, match scope, `NULL` logic, and output grain, you can write semi join and anti join queries that are clear in intent, free of accidental row multiplication, and easy to verify.
